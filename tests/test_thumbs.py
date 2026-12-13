import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from scripts.build import ROOT
from scripts.prepare import Blocked
from scripts.thumbs import dimensions, require_thumb

class ThumbTest(unittest.TestCase):
    def test_existing_thumbnails(self):
        for day in ('2026-12-09','2026-12-10','2026-12-11','2026-12-12'):
            self.assertEqual(dimensions(require_thumb(ROOT,day).read_bytes()),(192,240))

    def test_missing_and_invalid(self):
        with TemporaryDirectory() as td:
            root=Path(td)
            self.assertRaises(Blocked,require_thumb,root,'2026-12-13')
            p=root/'assets'/'archive-thumbs'/'2026-12-13.webp'
            p.parent.mkdir(parents=True)
            p.write_bytes(b'not a WebP')
            self.assertRaises(Blocked,require_thumb,root,'2026-12-13')
            data=require_thumb(ROOT,'2026-12-12').read_bytes()
            p.write_bytes(data)
            self.assertEqual(require_thumb(root,'2026-12-13'),p)
            p.write_bytes(data[:-1])
            self.assertRaises(Blocked,require_thumb,root,'2026-12-13')

    def test_wrong_dimensions(self):
        # Conteneur VP8L factice avec dimensions déclarées de 1 x 1.
        chunk=b'VP8L'+(5).to_bytes(4,'little')+b'\x2f\x00\x00\x00\x00\x00'
        data=b'RIFF'+(len(chunk)+4).to_bytes(4,'little')+b'WEBP'+chunk
        with TemporaryDirectory() as td:
            root=Path(td);p=root/'assets'/'archive-thumbs'/'2026-12-13.webp'
            p.parent.mkdir(parents=True);p.write_bytes(data)
            self.assertRaises(Blocked,require_thumb,root,'2026-12-13')
