import json, unittest, tempfile
from pathlib import Path
from scripts.build import ROOT
from scripts.crosswords import validate, load_crosswords, catalog

class CrosswordTest(unittest.TestCase):
    def setUp(self):
        self.path=ROOT/'assets'/'crosswords'/'2026-12-13.json'
        self.puzzle=json.loads(self.path.read_text())
    def test_first_grid(self):
        self.assertEqual(len(validate(self.puzzle,'2026-12-13')['entries']),13)
    def test_invalid_overlap(self):
        self.puzzle['entries'][0]['row']=0
        with self.assertRaises(ValueError):validate(self.puzzle,'2026-12-13')
    def test_history(self):
        from datetime import date,timedelta
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            older=json.loads(json.dumps(self.puzzle))
            older['date']='2026-12-06';older['number']=1
            older['sources']=[(date.fromisoformat(s)-timedelta(days=7)).isoformat() for s in older['sources']]
            for e in older['entries']:e['source']=(date.fromisoformat(e['source'])-timedelta(days=7)).isoformat()
            self.puzzle['number']=2
            (folder/self.path.name).write_text(json.dumps(self.puzzle))
            (folder/'2026-12-06.json').write_text(json.dumps(older))
            self.assertEqual([x['date'] for x in load_crosswords(folder)],['2026-12-13','2026-12-06'])
            self.assertIn('2026-12-06',catalog(folder))
