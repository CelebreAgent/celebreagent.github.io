import json, unittest
from scripts.audio_sync import manifest
from scripts.build import audio_controls, back_to_top
from scripts.prepare import Blocked

class AudioSyncTests(unittest.TestCase):
    def test_manifest(self):
        day='2026-12-13';digest='a'*64
        self.assertEqual(manifest(json.dumps({day:digest})),{day:digest})
        for item in ({},{'bad':'a'*64},{day:'../x'},[]):
            with self.assertRaises((Blocked,ValueError,TypeError)):
                manifest(json.dumps(item))
    def test_optional_controls(self):
        self.assertEqual(audio_controls(None),'')
        self.assertNotIn('audio-float',back_to_top(5))
        self.assertIn('id="audio-float"',back_to_top(5,'2026-12-13'))
        self.assertIn('preload="none" src="/assets/audio/2026-12-13.mp3"',audio_controls('2026-12-13'))
        self.assertNotIn('autoplay',audio_controls('2026-12-13'))
