from pathlib import Path
import unittest
import wave


ROOT = Path(__file__).resolve().parents[1]
SFX = ROOT / "sfxdir"


class SoundTests(unittest.TestCase):
    def test_bundled_audio_is_readable(self):
        files = list((SFX / "skylight").glob("*.wav"))
        self.assertEqual(len(files), 21)
        for path in files:
            with wave.open(str(path)) as audio:
                self.assertTrue(audio.readframes(1), path)
