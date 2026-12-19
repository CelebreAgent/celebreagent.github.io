import json, unittest, re
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from scripts.build import ROOT, build
from scripts.release_check import inspect_site, verify_served, Blocked
from scripts.rehearse import rehearse
from scripts.public_candidate import build_candidate

SHA='a'*40
class ReleaseTest(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory(dir=ROOT);self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.src=self.root/'input';self.src.mkdir();self.out=self.root/'output'
        self.day='2020-01-01';(self.src/(self.day+'.json')).write_text(json.dumps({'date':self.day,'title':'Fictif','movements':[['mot '*140] for _ in range(3)]}))
        teaching={'2020-01-01':'Une réflexion fictive sur la souveraineté.', '2019-12-31':'Une autre réflexion fictive sur la liberté.'}
        for module in ('scripts.build','scripts.release_check'):
            mock=patch(module+'.load_teachings',return_value=teaching);mock.start();self.addCleanup(mock.stop)
        build(self.out,self.src,SHA)
    def check(self):return inspect_site(self.out,SHA,[self.day])
    def test_valid(self):self.assertIn('archives/'+self.day+'.html',self.check())
    def test_crossword_common_menu_and_isolation(self):
        from scripts.build import navigation
        from scripts.release_check import NAV_PATHS, Links
        for path,active in [('index.html','Zone Grise'),('zone-archives.html','Zone Archives'),('zone-informations.html','Zone Informations'),('assets/mots-croises.html','Zone Croisée')]:
            page=(self.out/path).read_text()
            parser=Links();parser.feed(page)
            self.assertEqual(parser.nav,NAV_PATHS)
            self.assertIn(navigation(active),page)
            self.assertEqual(page.count('aria-current="page"'),1)
        p=self.out/'assets/mots-croises.html'
        self.assertIn("connect-src 'none'",p.read_text())
        self.assertIn('id="edition-picker"',p.read_text())
        self.assertIn('"date":"2026-12-13"',(self.out/'assets/mots-croises-editions.js').read_text())
        self.assertIn('assets/mots-croises.html',self.check())
        p.write_text(p.read_text().replace('href="/zone-archives.html"','href="https://example.org/"'))
        self.assertRaises(Blocked,self.check)
    def test_official_zone_grise_logo(self):
        for path in ('index.html','zone-archives.html','zone-informations.html','assets/mots-croises.html','archives/'+self.day+'.html'):
            page=(self.out/path).read_text()
            self.assertEqual(page.count('src="/assets/logo-feuillet.png"'),1)
        (self.out/'assets/logo-feuillet.png').write_bytes(b'invalid logo')
        self.assertRaises(Blocked,self.check)
    def test_extra_file(self):
        (self.out/'secret.txt').write_text('fixture');self.assertRaises(Blocked,self.check)
    def test_wrong_sha(self):self.assertRaises(Blocked,inspect_site,self.out,'b'*40,[self.day])
    def test_external_link(self):
        p=self.out/'index.html';p.write_text(re.sub(r'href="/assets/general\.css\?v=[0-9a-f]{16}"','href="https://example.org/"',p.read_text()));self.assertRaises(Blocked,self.check)
    def test_css_version_matches_content(self):
        from hashlib import sha256
        version=sha256((self.out/'assets/general.css').read_bytes()).hexdigest()[:16]
        for p in self.out.rglob('*.html'):
            if p.relative_to(self.out).as_posix() in ('assets/test-lecture.html','assets/mots-croises.html'):continue
            self.assertIn(f'href="/assets/general.css?v={version}"',p.read_text())
        p=self.out/'assets/general.css';p.write_text(p.read_text()+'\n/* changed */')
        self.assertRaises(Blocked,self.check)
    def test_unrelated_query_still_blocked(self):
        p=self.out/'index.html';p.write_text(p.read_text().replace('href="/manifest.webmanifest"','href="/manifest.webmanifest?v=1"'))
        self.assertRaises(Blocked,self.check)
    def test_missing_archive(self):
        (self.out/f'archives/{self.day}.html').unlink();self.assertRaises(Blocked,self.check)
    def test_rehearsal(self):rehearse(SHA)
    def approval(self):
        return {'opening_approved':True,'lgh10_closed':True,'rights_checked':True,'host_name':'Hébergeur fictif','host_address':'Adresse fictive','reply_channel':'Canal fictif','approved_dates':[self.day]}
    def test_public_candidate_lgh10_informative(self):
        a=self.approval();a['lgh10_closed']=False
        build_candidate(self.out,self.src,SHA,a)
        self.assertNotIn('Prévisualisation privée',(self.out/'zone-informations.html').read_text())
    def test_public_information_and_icons(self):
        build_candidate(self.out,self.src,SHA,self.approval())
        page=(self.out/'zone-informations.html').read_text()
        for needle in ('iPhone (Safari)','Android (Chrome)','Sur l’écran d’accueil','CGU et confidentialité de GitHub'):
            self.assertIn(needle,page)
        self.assertNotIn('adresses IP',page);self.assertEqual(page.count('class="nav-icon"'),4)
        self.assertNotIn('Mentions légales',page)
        expected='<footer>Fiction parodique, rédigée avec l’intelligence artificielle. Éditeur non professionnel. Aucun compte lecteur ni mesure d’audience. Hébergement : GitHub, Inc. Droit de réponse auprès de l’hébergeur. <a href="https://docs.github.com/fr/site-policy" rel="noreferrer">CGU et confidentialité de GitHub</a>.</footer>'
        for path in self.out.rglob('*.html'):
            if path.relative_to(self.out).as_posix() in ('assets/test-lecture.html','assets/mots-croises.html'):continue
            html=path.read_text(); self.assertEqual(html.count(expected),1)
            self.assertNotIn('Éditeur non professionnel',html.split('</main>',1)[0])
        self.assertNotIn('Adresse fictive',page)
        p=self.out/'index.html';p.write_text(re.sub(r'href="/assets/general\.css\?v=[0-9a-f]{16}"','href="https://docs.github.com/fr/site-policy"',p.read_text()))
        self.assertRaises(Blocked,inspect_site,self.out,SHA,[self.day],False)
    def test_contact_public_information_only(self):
        from html import escape
        from scripts.release_check import CONTACT, CONTACT_FALLBACK
        build_candidate(self.out,self.src,SHA,self.approval())
        info=(self.out/'zone-informations.html').read_text()
        self.assertIn('src="'+escape(CONTACT)+'"',info)
        self.assertIn('href="'+CONTACT_FALLBACK+'"',info)
        self.assertIn('frame-src https://tally.so',info)
        self.assertNotIn('formsubmit.co',info)
        for p in self.out.rglob('*.html'):
            self.assertNotIn('<form ',p.read_text())
            self.assertEqual(p.read_text().count('<iframe '),int(p.name=='zone-informations.html'))
    def test_social_links_common_header_and_information(self):
        from scripts.release_check import SOCIAL_LINKS
        build_candidate(self.out,self.src,SHA,self.approval())
        for p in self.out.rglob('*.html'):
            html=p.read_text()
            for url in SOCIAL_LINKS:
                self.assertEqual(html.count('href="'+url+'" rel="noreferrer"'),int(p.name=='zone-informations.html')+int(p.relative_to(self.out).as_posix() not in ('assets/test-lecture.html','assets/mots-croises.html')))
                if p.relative_to(self.out).as_posix() not in ('assets/test-lecture.html','assets/mots-croises.html'):
                    self.assertIn('href="'+url+'" rel="noreferrer" aria-label=',html.split('</header>',1)[0])
        p=self.out/'index.html';p.write_text(p.read_text().replace('</main>',f'<a href="{SOCIAL_LINKS[0]}" rel="noreferrer">Instagram</a></main>'))
        self.assertRaises(Blocked,inspect_site,self.out,SHA,[self.day],False)
    def test_smartphone_install_shortcut(self):
        build_candidate(self.out,self.src,SHA,self.approval())
        link='href="/zone-informations.html#installation-smartphone"'
        for path in ('index.html','zone-archives.html','zone-informations.html',f'archives/{self.day}.html'):
            html=(self.out/path).read_text()
            self.assertEqual(html.count(link),1)
            self.assertIn(link,html.split('</header>',1)[0])
            self.assertIn('aria-label="Installer Le Général sur votre smartphone"',html)
        info=self.out/'zone-informations.html'
        self.assertIn('<details class="info-section" id="installation-smartphone"><summary>Le Général sur votre smartphone</summary>',info.read_text())
        info.write_text(info.read_text().replace('id="installation-smartphone"','id="incorrect"'))
        self.assertRaises(Blocked,inspect_site,self.out,SHA,[self.day],False)
    def test_information_sections_closed_and_ordered(self):
        build_candidate(self.out,self.src,SHA,self.approval())
        page=(self.out/'zone-informations.html').read_text()
        self.assertEqual(re.findall(r'<details class="info-section" id="([^"]+)">',page),['mot-du-fondateur','a-propos','colonel-octet','installation-smartphone','social-title','contact'])
        self.assertEqual(page.count('<details '),6)
        self.assertEqual(page.count('</details>'),6)
        self.assertEqual(page.count('<summary>'),6)
        self.assertIn('Engagé à ma manière, chers compatriotes.',page)
        self.assertIn('<p><strong>Le fondateur</strong></p>',page)
        self.assertNotIn('Engagé à ma manière, chers compatriotes.',(self.out/'index.html').read_text())

    def test_public_back_to_top_on_discourses_only(self):
        build_candidate(self.out,self.src,SHA,self.approval())
        for p in self.out.rglob('*.html'):
            self.assertEqual(p.read_text().count('id="back-to-top"'),int(p.name in ('index.html',self.day+'.html')))

    def test_common_masthead_identical(self):
        build_candidate(self.out,self.src,SHA,self.approval())
        pages=['index.html','zone-archives.html','zone-informations.html',f'archives/{self.day}.html']
        mastheads=[(self.out/p).read_text().split('<div class="masthead masthead--social">',1)[1].split('<div class="identity">',1)[0] for p in pages]
        self.assertTrue(all(m==mastheads[0] for m in mastheads))
    def test_navigation_revalidates(self):
        self.assertIn("fetch(event.request, {cache: 'no-cache'})",(self.out/'service-worker.js').read_text())
        self.assertIn("updateViaCache: 'none'",(self.out/'assets/pwa.js').read_text())
    def test_social_links_no_external_resource(self):
        from scripts.release_check import SOCIAL_LINKS
        build_candidate(self.out,self.src,SHA,self.approval())
        p=self.out/'zone-informations.html';p.write_text(p.read_text().replace('href="'+SOCIAL_LINKS[0]+'"','href="'+SOCIAL_LINKS[0]+'?tracking=1"'))
        self.assertRaises(Blocked,inspect_site,self.out,SHA,[self.day],False)
    def test_contact_other_destination_blocked(self):
        from html import escape
        from scripts.release_check import CONTACT
        build_candidate(self.out,self.src,SHA,self.approval())
        p=self.out/'zone-informations.html';p.write_text(p.read_text().replace(escape(CONTACT),'https://example.org/'))
        self.assertRaises(Blocked,inspect_site,self.out,SHA,[self.day],False)
    def test_contact_elsewhere_blocked(self):
        from html import escape
        from scripts.release_check import CONTACT
        build_candidate(self.out,self.src,SHA,self.approval())
        p=self.out/'index.html';p.write_text(p.read_text().replace('</main>',f'<iframe src="{escape(CONTACT)}"></iframe></main>'))
        self.assertRaises(Blocked,inspect_site,self.out,SHA,[self.day],False)
    def test_likes_public_editions_only(self):
        from scripts.release_check import LIKES_ORIGIN
        build_candidate(self.out,self.src,SHA,self.approval())
        for p in self.out.rglob('*.html'):
            html=p.read_text()
            expected=p.name in ('index.html',self.day+'.html')
            self.assertEqual(html.count(f'data-like-day="{self.day}"'),int(expected))
            self.assertEqual(html.count(f'data-archive-like-day="{self.day}"'),int(p.name=='zone-archives.html'))
            self.assertEqual(LIKES_ORIGIN in html,expected or p.name=='zone-archives.html')
            self.assertEqual('/assets/likes.js?v=' in html,expected or p.name=='zone-archives.html')
            if expected:self.assertIn('Bien dit, mon Général !',html)
        p=self.out/'index.html';p.write_text(p.read_text().replace('data-like-day="'+self.day+'"','data-like-day="2020-01-02"'))
        self.assertRaises(Blocked,inspect_site,self.out,SHA,[self.day],False)
    def test_archive_thumbnails_local_and_optional(self):
        from shutil import copyfile
        thumb_dir=self.out/'assets'/'archive-thumbs'
        thumb_dir.mkdir(exist_ok=True)
        thumb=thumb_dir/(self.day+'.webp')
        copyfile(ROOT/'assets'/'archive-thumbs'/'2026-12-09.webp',thumb)
        p=self.out/'zone-archives.html'
        html=p.read_text()
        self.assertNotIn('class="archive-thumb"',html)
        self.assertIn(f'assets/archive-thumbs/{self.day}.webp',self.check())
        p.write_text(html.replace(f'<a class="teaching-title" href="/archives/{self.day}.html#contenu">',f'<img class="archive-thumb" src="/assets/archive-thumbs/{self.day}.webp"><a class="teaching-title" href="/archives/{self.day}.html#contenu">'))
        self.assertRaises(Blocked,self.check)
        p.write_text(html)
        thumb.unlink()
        self.assertNotIn(f'assets/archive-thumbs/{self.day}.webp',self.check())
    def test_archive_counters_order(self):
        older='2019-12-31'
        (self.src/(older+'.json')).write_text(json.dumps({'date':older,'title':'Autre','movements':[['mot '*140] for _ in range(3)]}))
        approval=self.approval();approval['approved_dates']=[self.day,older]
        build_candidate(self.out,self.src,SHA,approval)
        p=self.out/'zone-archives.html';html=p.read_text()
        self.assertEqual(re.findall(r'data-archive-like-day="([^"]+)"',html),[self.day,older])
        self.assertNotIn('class="like-button"',html)
        self.assertNotIn('archive-views',html)
        self.assertNotIn('archive-discourses',html)
        self.assertEqual(html.count('<p class="teaching-message">'),2)
        self.assertRegex(html,r'</p><span class="archive-reaction teaching-reaction" data-archive-like-day="2020-01-01"')
        p.write_text(html.replace('data-archive-like-day="'+older+'"','data-archive-like-day="'+self.day+'"'))
        self.assertRaises(Blocked,inspect_site,self.out,SHA,[self.day,older],False)
    def test_public_teaching_required(self):
        with patch('scripts.build.load_teachings',return_value={}):
            self.assertRaises(Blocked,build_candidate,self.out,self.src,SHA,self.approval())
    def test_likes_absent_preview(self):
        for p in self.out.rglob('*.html'):
            self.assertNotIn('data-like-day',p.read_text())
            self.assertNotIn('data-archive-like-day',p.read_text())
    def test_public_candidate_blocked(self):
        for k in ('opening_approved','rights_checked'):
            a=self.approval();a[k]=False;self.assertRaises(Blocked,build_candidate,self.out,self.src,SHA,a)
    def test_public_candidate_verify_simulated(self):
        build_candidate(self.out,self.src,SHA,self.approval())
        fetch=lambda path:(self.out/path).read_bytes()
        self.assertTrue(verify_served(self.out,SHA,[self.day],fetch)['verified'])
        self.assertRaises(Blocked,verify_served,self.out,SHA,[self.day],lambda path: b'wrong' if path=='release.json' else fetch(path))
    def test_public_date_gate(self):
        a=self.approval();a['approved_dates']=[];self.assertRaises(Blocked,build_candidate,self.out,self.src,SHA,a)
    def test_preview_not_public(self):self.assertRaises(Blocked,verify_served,self.out,SHA,[self.day],lambda path: self.fail('network'))

if __name__=='__main__':unittest.main()
