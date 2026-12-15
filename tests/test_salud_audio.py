"""Con solo_video, los avisos del audio copiado del original (que ffmpeg descodifica al abrir) no cuentan como daño."""
import types
import unittest
import unittest.mock as mock

from forjarr import encoders

INFO = {"streams": [{"codec_type": "video", "codec_name": "hevc"}, {"codec_type": "audio", "codec_name": "eac3"}]}
AUDIO = "[eac3 @ 0x55] expacc 125 is out-of-range\n[eac3 @ 0x55] error decoding the audio block\n"


class SaludAudio(unittest.TestCase):
    def salud(self, stderr, solo_video=True):
        with mock.patch.object(encoders, "probe", return_value=INFO), \
                mock.patch.object(encoders, "run", return_value=types.SimpleNamespace(returncode=0, stderr=stderr)):
            return encoders.salud("x.mkv", 30, solo_video=solo_video)

    def test_audio_no_cuenta_con_solo_video(self):
        self.assertTrue(self.salud(AUDIO)[0])

    def test_audio_cuenta_sin_solo_video(self):
        self.assertFalse(self.salud(AUDIO, solo_video=False)[0])

    def test_video_si_cuenta(self):
        self.assertFalse(self.salud("[hevc @ 0x1] Could not find ref with POC 3\n")[0])


if __name__ == "__main__":
    unittest.main()
