"""LGH07 : contrôle de la compilation et de la version servie, sans écriture distante."""
from hashlib import sha256
from html.parser import HTMLParser
from html import escape
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request
import argparse, json, re
from scripts.prepare import need, Blocked, iso
from scripts.thumbs import validate_thumb
from scripts.teachings import load_teachings

ORIGIN = 'https://celebreagent.github.io'
POLICY = 'https://docs.github.com/fr/site-policy'
CONTACT = 'https://tally.so/embed/jeBxZR?alignLeft=1&hideTitle=1&transparentBackground=1'
CONTACT_FALLBACK = 'https://tally.so/r/jeBxZR'
SOCIAL_LINKS = ('https://www.instagram.com/celebreagent/', 'https://x.com/celebreagent')
LIKES_ORIGIN = 'https://lgh-likes.celebreagent.workers.dev'
BASE_FILES = {'index.html','zone-archives.html','zone-informations.html','manifest.webmanifest','release.json','robots.txt','.nojekyll','service-worker.js','assets/general.css','assets/general.webp','assets/icon-180.png','assets/icon-192.png','assets/icon-512.png','assets/pwa.js','assets/likes.js','assets/reading.js','assets/logo-feuillet.png'}

TEST_FILES = {'assets/test-lecture.html','assets/test-lecture.css','assets/test-lecture.js'}

NAV_LOGO_PATH = '/assets/logo-feuillet.png'
NAV_LOGO_SHA = '2118e5e2cc78eb4b7546aa372b1e5f3fdadc33fc709442d1ba052cb6030b852c'
NAV_PATHS = ['/','/zone-archives.html','/assets/mots-croises.html','/zone-informations.html']
CROSSWORD_FILES = {'assets/mots-croises.html','assets/mots-croises.css','assets/mots-croises.js','assets/mots-croises-editions.js'}

class Links(HTMLParser):
    def __init__(self, contact_allowed=False):
        super().__init__(convert_charrefs=True); self.links=[]; self.nav=[]; self.in_nav=False; self.in_footer=False; self.contact_allowed=contact_allowed; self.contact_links=0; self.fallback_links=0; self.social_links=[]; self.header_social_links=[]; self.in_header=False; self.in_main=False
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        need(tag not in {'form','object','embed','base'},'élément HTML interdit')
        if tag=='iframe':
            need(self.contact_allowed and not self.in_nav and not self.in_footer and a.get('src')==CONTACT and 'srcdoc' not in a,'cadre de contact interdit')
        need(not any(k in a for k in ('formaction','formmethod','formtarget','formenctype')),'substitution de formulaire interdite')
        need(not any(k.startswith('on') or k=='srcset' for k in a),'attribut HTML interdit')
        if tag=='header': self.in_header=True
        if tag=='main': self.in_main=True
        if tag=='nav': self.in_nav=True
        if tag=='footer': self.in_footer=True
        for k in ('href','src','action','poster'):
            if k in a:
                if a[k]==POLICY:need(tag=='a' and k=='href' and self.in_footer,'lien externe hors du pied de page')
                if a[k]==CONTACT:
                    need(tag=='iframe' and k=='src' and self.contact_allowed,'destination de contact interdite')
                    self.contact_links+=1
                if a[k]==CONTACT_FALLBACK:
                    need(tag=='a' and k=='href' and self.contact_allowed and not self.in_nav and not self.in_footer,'lien de contact interdit')
                    self.fallback_links+=1
                if a[k] in SOCIAL_LINKS:
                    need(tag=='a' and k=='href' and (self.in_header or (self.contact_allowed and self.in_main)) and not self.in_nav and not self.in_footer and 'noreferrer' in a.get('rel','').split(),'lien social interdit')
                    if self.in_header:
                        need(bool(a.get('aria-label')),'libellé accessible du lien social absent')
                        self.header_social_links.append(a[k])
                    else:self.social_links.append(a[k])
                self.links.append(a[k]);
                if tag=='a' and k=='href' and self.in_nav:self.nav.append(a[k])
    def handle_endtag(self,tag):
        if tag=='header':self.in_header=False
        if tag=='main':self.in_main=False
        if tag=='nav':self.in_nav=False
        if tag=='footer':self.in_footer=False

def check_nav_logo(page):
    logo = '<img class="nav-icon" src="'+NAV_LOGO_PATH+'" width="24" height="24" alt="" aria-hidden="true">'
    need(page.count(logo)==1 and bool(re.search(r'<nav\b[^>]*>[^<]*<a href="/"(?: aria-current="page")?>'+re.escape(logo)+r'<span>Zone Grise</span></a>',page)),'logo Zone Grise absent ou déplacé')

def inspect_site(folder,sha,dates,preview=True):
    folder=Path(folder); dates=list(dates)
    need(bool(re.fullmatch(r'[a-f0-9]{40}',sha)),'SHA invalide')
    need(len(dates)==len(set(dates)) and dates==sorted(dates,reverse=True),'dates inattendues')
    for day in dates:iso(day)
    files={p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file()}
    need(not any(p.is_symlink() for p in folder.rglob('*')),'lien symbolique interdit')
    expected=BASE_FILES|{f'archives/{d}.html' for d in dates}
    thumbs=files & {f'assets/archive-thumbs/{d}.webp' for d in dates}
    expected |= thumbs
    audios=files & {f'assets/audio/{d}.mp3' for d in dates}
    expected |= audios
    for audio in audios:
        p=folder/audio
        need(0<p.stat().st_size<=12*1024*1024,'taille audio invalide')
        with p.open('rb') as stream: prefix=stream.read(3)
        need(prefix==b'ID3' or (len(prefix)==3 and prefix[0]==255 and prefix[1]&224==224),'signature MP3 invalide')
    for thumb in thumbs:validate_thumb(folder/thumb)
    if files & TEST_FILES:
        expected |= TEST_FILES
    expected |= CROSSWORD_FILES
    need(files==expected,'fichiers compilés inattendus ou manquants')
    need(sha256((folder/NAV_LOGO_PATH.lstrip('/')).read_bytes()).hexdigest()==NAV_LOGO_SHA,'logo Célèbre Agent divergent')
    release=json.loads((folder/'release.json').read_text(encoding='utf-8'))
    need(release=={'sha':sha,'latest':dates[0] if dates else None,'count':len(dates),'preview':preview},'release incohérente')
    manifest=json.loads((folder/'manifest.webmanifest').read_text(encoding='utf-8'))
    need(manifest.get('start_url')=='/' and manifest.get('scope')=='/' and manifest.get('display')=='standalone','manifest inattendu')
    need({i.get('src') for i in manifest.get('icons',[])}=={'/assets/icon-192.png','/assets/icon-512.png'},'icônes inattendues')
    css_url='/assets/general.css?v='+sha256((folder/'assets/general.css').read_bytes()).hexdigest()[:16]
    likes_url='/assets/likes.js?v='+sha256((folder/'assets/likes.js').read_bytes()).hexdigest()[:16]
    reading_url='/assets/reading.js?v='+sha256((folder/'assets/reading.js').read_bytes()).hexdigest()[:16]
    catalog_url='/assets/mots-croises-editions.js?v='+sha256((folder/'assets/mots-croises-editions.js').read_bytes()).hexdigest()[:16]
    for path in sorted(files):
        if not path.endswith('.html'):continue
        if path=='assets/mots-croises.html':
            page=(folder/path).read_text(encoding='utf-8')
            parser=Links(); parser.feed(page)
            need('content="noindex, nofollow"' in page and "connect-src 'none'" in page and "form-action 'none'" in page,'isolation mots croisés absente')
            need(parser.nav==NAV_PATHS and parser.links==['/assets/mots-croises.css?v=4',catalog_url,'/assets/mots-croises.js?v=3','/assets/general.webp']+NAV_PATHS[:1]+[NAV_LOGO_PATH]+NAV_PATHS[1:],'liens mots croisés inattendus')
            check_nav_logo(page)
            need(page.count('aria-current="page"')==1 and 'href="/assets/mots-croises.html" aria-current="page"' in page,'zone croisée active absente')
            need(not re.search(r'data-like-day|data-archive-like-day|tally\.so|service-worker',page),'interaction mots croisés inattendue')
            continue
        if path=='assets/test-lecture.html':
            page=(folder/path).read_text(encoding='utf-8')
            parser=Links(); parser.feed(page)
            need('content="noindex, nofollow"' in page and "connect-src 'none'" in page and "form-action 'none'" in page,'isolation essai lecture absente')
            need(not parser.nav and parser.links==['/assets/general.css','/assets/test-lecture.css?v=2','/assets/test-lecture.js?v=2','#contenu','/assets/general.webp'],'liens essai lecture inattendus')
            need(not re.search(r'data-like-day|data-archive-like-day|tally\.so|service-worker',page),'interaction essai lecture inattendue')
            continue
        contact_allowed=not preview and path=='zone-informations.html'
        page=(folder/path).read_text(encoding='utf-8'); parser=Links(contact_allowed); parser.feed(page)
        need(parser.contact_links==int(contact_allowed) and parser.fallback_links==int(contact_allowed),'contact inattendu ou manquant')
        need(parser.header_social_links==([] if preview else list(SOCIAL_LINKS)),'liens sociaux de l’en-tête inattendus ou manquants')
        install_link = 'href="/zone-informations.html#installation-smartphone"'
        need(page.count(install_link)==int(not preview),'raccourci installation absent ou dupliqué')
        need(page.split('</header>',1)[0].count(install_link)==int(not preview),'raccourci installation hors en-tête')
        need(page.count('id="installation-smartphone"')==int(contact_allowed),'ancre installation absente ou dupliquée')
        need(parser.social_links==(list(SOCIAL_LINKS) if contact_allowed else []),'liens sociaux inattendus ou manquants')
        need("form-action 'none'" in page and 'formsubmit.co' not in page.lower() and ('frame-src https://tally.so' in page)==contact_allowed,'politique CSP contact inattendue')
        audio_day=dates[0] if dates and path=='index.html' else Path(path).stem if path.startswith('archives/') else None
        has_audio=bool(audio_day and f'assets/audio/{audio_day}.mp3' in audios)
        need(re.findall(r'<audio id="discourse-audio" preload="none" src="([^"]+)"></audio>',page)==([f'/assets/audio/{audio_day}.mp3'] if has_audio else []),'audio de page divergent')
        for marker in ('id="audio-toggle"','id="audio-float"','id="audio-controls"'):
            need(page.count(marker)==int(has_audio),'commande audio inattendue')
        like_day=dates[0] if not preview and dates and path=='index.html' else Path(path).stem if not preview and path.startswith('archives/') else None
        markers=re.findall(r'data-like-day="([^"]+)"',page)
        need(markers==([like_day] if like_day else []),'date du compteur inattendue')
        archive_counts=not preview and path=='zone-archives.html'
        need(re.findall(r'data-archive-like-day="([^"]+)"',page)==(dates if archive_counts else []),'compteurs archives divergents')
        likes_enabled=bool(like_day or archive_counts)
        need(page.count(f'<script src="{likes_url}" defer></script>')==int(likes_enabled),'script compteur inattendu')
        need((f"connect-src 'self' {LIKES_ORIGIN};" in page)==likes_enabled,'politique CSP compteur inattendue')
        need(parser.nav==NAV_PATHS,'navigation inattendue')
        check_nav_logo(page)
        need(page.count(f'<link rel="stylesheet" href="{css_url}">')==1,'version CSS absente ou divergente')
        need(page.count(f'<script src="{reading_url}"></script>')==1,'script lecture absent ou divergent')
        need(('content="noindex, nofollow"' in page)==preview,'indexation inattendue')
        for link in parser.links:
            if link in (css_url,reading_url) or (likes_enabled and link==likes_url) or link==POLICY or (contact_allowed and link in (CONTACT,CONTACT_FALLBACK)) or (not preview and link in SOCIAL_LINKS):continue
            u=urlsplit(link)
            need(not u.scheme and not u.netloc and not u.query and ('\\' not in link),'lien externe ou invalide')
            if not u.path:continue
            need(u.path.startswith('/') and '..' not in u.path.split('/'),'lien local invalide')
            target=u.path.lstrip('/') or 'index.html'; need(target in files,'lien local cassé')
    listing=(folder/'zone-archives.html').read_text(encoding='utf-8')
    need(not re.search(r'archive-views|archive-discourses|class="archive-list"|class="archive-thumb"',listing),'ancienne liste ou onglets archives présents')
    need(not re.findall(r'href="/archives/(\d{4}-\d{2}-\d{2})\.html"',listing),'ancienne liste archives présente')
    teachings=load_teachings()
    teaching_dates=[d for d in dates if d in teachings]
    need(preview or teaching_dates==dates,'enseignement validé absent d’une édition publique')
    need(re.findall(r'class="teaching-title" href="/archives/(\d{4}-\d{2}-\d{2})\.html#contenu"',listing)==teaching_dates,'enseignements divergents')
    need(re.findall(r'<p class="teaching-message">(.*?)</p>',listing)==[escape(teachings[d]) for d in teaching_dates],'messages essentiels divergents')
    need(not re.findall(r'src="/assets/archive-thumbs/(\d{4}-\d{2}-\d{2})\.webp"',listing),'vignettes affichées dans la liste des enseignements')
    reactions=re.findall(r'<tr><td><time datetime="(\d{4}-\d{2}-\d{2})">.*?<p class="teaching-message">.*?</p><span class="archive-reaction teaching-reaction" data-archive-like-day="(\d{4}-\d{2}-\d{2})">.*?</span></span></td></tr>',listing)
    need(reactions==([] if preview else [(d,d) for d in teaching_dates]),'compteur mal placé ou divergent sous un enseignement')
    for day in dates:
        need(f'datetime="{day}"' in (folder/f'archives/{day}.html').read_text(encoding='utf-8'),'date archive divergente')
    if dates:need(f'datetime="{dates[0]}"' in (folder/'index.html').read_text(encoding='utf-8'),'accueil divergent')
    need(('Disallow: /' in (folder/'robots.txt').read_text())==preview,'robots.txt inattendu')
    return {path:sha256((folder/path).read_bytes()).hexdigest() for path in sorted(files)}

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def fetch_public(path):
    # URL immuable, aucune redirection, aucune authentification, pas de paramètres privés.
    route='/' if path=='index.html' else '/'+path
    with build_opener(NoRedirect()).open(Request(ORIGIN+route,headers={'Accept-Encoding':'identity','Cache-Control':'no-cache'}),timeout=15) as response:
        need(response.status==200,'HTTP non conforme')
        data=response.read(12*1024*1024+1);need(len(data)<=12*1024*1024,'réponse trop volumineuse');return data

def verify_served(folder,sha,dates,fetch=fetch_public):
    """Après déploiement autorisé seulement : comparaison de chaque fichier servi."""
    expected=inspect_site(folder,sha,dates,preview=False)
    # .nojekyll est un marqueur de compilation, pas nécessairement servi.
    for path,digest in expected.items():
        if path=='.nojekyll':continue
        need(sha256(fetch(path)).hexdigest()==digest,'version servie divergente : '+path)
    return {'sha':sha,'dates':list(dates),'verified':True}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--site',type=Path,required=True);p.add_argument('--sha',required=True);p.add_argument('--dates',nargs='*',default=[]);a=p.parse_args()
    print(f'{len(inspect_site(a.site,a.sha,a.dates))} fichiers vérifiés ; aucune requête publique.')
