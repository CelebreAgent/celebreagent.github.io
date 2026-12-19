import json, tempfile, unittest
from datetime import date
from pathlib import Path
from scripts.build import load_editions, article, build, ROOT

class BuildTest(unittest.TestCase):
    def example(self,day='2026-12-09'):
        return {'date':day,'title':'Test <script>','movements':[['mot '*140+'<b>'] for _ in range(3)]}
    def test_validation(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);e=self.example();f=p/'2026-12-09.json';f.write_text(json.dumps(e))
            self.assertEqual(len(load_editions(p,date(2026,12,11))),1)
            self.assertIn('&lt;script&gt;',article(e));self.assertNotIn('<script>',article(e))
            with self.assertRaises(ValueError):load_editions(p,date(2026,12,8))
            e['private']='non';f.write_text(json.dumps(e))
            with self.assertRaises(ValueError):load_editions(p,date(2026,12,11))
    def test_build(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as d:
            p=Path(d);src=p/'input';src.mkdir();out=p/'output'
            for day in ('2026-12-08','2026-12-09'):(src/f'{day}.json').write_text(json.dumps(self.example(day)))
            self.assertEqual(build(out,src),2)
            r=json.loads((out/'release.json').read_text());self.assertEqual(r['latest'],'2026-12-09');self.assertEqual(r['count'],2)
            self.assertTrue((out/'archives/2026-12-08.html').is_file());self.assertIn('/archives/2026-12-09.html#contenu',(out/'zone-archives.html').read_text())
            listing=(out/'zone-archives.html').read_text()
            self.assertNotIn('archive-views',listing);self.assertNotIn('archive-discourses',listing)
            self.assertIn('Rechercher un enseignement',listing)
    def test_reading_controls_preserve_article(self):
        from scripts.build import render, reading_minutes
        from hashlib import sha256
        e=self.example()
        html=render(e['title'],article(e),'Zone Grise',reading_minutes(e))
        self.assertIn(article(e),html)
        self.assertIn('3 min de lecture',html)
        self.assertIn('id="reading-progress"',html)
        self.assertIn('id="reading-theme"',html)
        self.assertEqual(html.count('<article>'),1)
        version=sha256((ROOT/'assets/reading.js').read_bytes()).hexdigest()[:16]
        self.assertIn(f'/assets/reading.js?v={version}',html)
        listing=render('Archives','<h1>Archives</h1>','Zone Archives')
        self.assertIn('id="reading-theme"',listing)
        self.assertNotIn('id="reading-smaller"',listing)

    def test_back_to_top_only_on_discourses(self):
        from scripts.build import render, reading_minutes
        e=self.example()
        html=render(e['title'],article(e),'Zone Grise',reading_minutes(e))
        self.assertEqual(html.count('id="back-to-top"'),1)
        self.assertIn('aria-label="Retour en haut de page" title="Retour en haut de page" hidden',html)
        for zone in ('Zone Grise','Zone Archives','Zone Croisée','Zone Informations'):
            self.assertNotIn('id="back-to-top"',render(zone,'<h1>Test</h1>',zone))
        js=(ROOT/'assets/reading.js').read_text(encoding='utf-8')
        css=(ROOT/'assets/general.css').read_text(encoding='utf-8')
        self.assertIn('window.scrollTo(0, 0)',js)
        self.assertIn('topButton.hidden = window.scrollY < Math.max(240, window.innerHeight * 0.65)',js)
        self.assertIn('.back-to-top[hidden]{display:none}',css)

    def test_retracted_portrait_has_explicit_paint_guard(self):
        css=(ROOT/'assets/general.css').read_text(encoding='utf-8')
        js=(ROOT/'assets/reading.js').read_text(encoding='utf-8')
        self.assertIn('header[data-portrait-retracted] .hero{visibility:hidden;opacity:0}',css)
        self.assertIn("header.toggleAttribute('data-portrait-retracted', retracted)",js)
        self.assertIn('imageBounds.bottom <= identityBounds.bottom + 1',js)
        self.assertIn("window.addEventListener('pageshow', syncPortrait)",js)

    def test_empty(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as d:
            p=Path(d);src=p/'input';src.mkdir();out=p/'output';self.assertEqual(build(out,src),0)
            self.assertIn('première chronique publique',(out/'index.html').read_text())

if __name__=='__main__':unittest.main()
