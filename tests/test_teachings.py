import tempfile, unittest
from pathlib import Path
from scripts.teachings import load_teachings, write_teaching, render_teachings
from scripts.build import MONTHS
from scripts.prepare import parse_document
from test_prepare import example, TODAY

class TeachingsTests(unittest.TestCase):
    def test_only_published_editions_rendered(self):
        e = {'date':'2026-12-09','title':'Titre & essai'}
        values = {'2026-12-09':'Une leçon de liberté et de vigilance.', '2026-12-10':'Ne doit pas apparaître dans les archives.'}
        html = render_teachings([e], values, MONTHS)
        self.assertIn('Titre &amp; essai',html)
        self.assertIn('/archives/2026-12-09.html#contenu',html)
        self.assertNotIn('Ne doit pas apparaître',html)

    def test_teaching_immutable_and_private_guard(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'teachings.json'
            m = 'Une leçon de liberté et de vigilance.'
            self.assertTrue(write_teaching(path,'2026-12-09',m))
            self.assertFalse(write_teaching(path,'2026-12-09',m))
            with self.assertRaises(ValueError):
                write_teaching(path,'2026-12-09','Une autre pensée pour la même date.')
            with self.assertRaises(ValueError):
                write_teaching(path,'2026-12-10','Des informations sur https://drive.google.com.')
            self.assertEqual(load_teachings(path),{'2026-12-09':m})

    def test_document_metadata_does_not_change_discourse(self):
        text = example('2026-12-11')
        m = 'Une leçon de liberté et de vigilance.'
        old, _ = parse_document(text,'2026-12-11',TODAY)
        new, report = parse_document(text.replace('Texte final','Message essentiel : '+m+'\nTexte final'),'2026-12-11',TODAY)
        self.assertEqual(old,new)
        self.assertEqual(report['teaching'],m)
