"""Receta «compatible»: una pista EAC3 solo cuando el archivo no tiene ya AC3/EAC3 (p. ej. solo DTS o TrueHD)."""
import unittest

from forjarr.pasos import audio

DTS = {"index": 1, "codec_type": "audio", "codec_name": "dts", "profile": "DTS-HD MA", "channels": 6, "tags": {"language": "spa"}}
R = audio.RECETAS["compatible"]


class Compatible(unittest.TestCase):
    def anadir(self, salen):
        return audio._anadir(R, {"todos": [DTS], "audios": [DTS], "salen": salen})

    def test_solo_dts_anade(self):
        self.assertEqual(len(self.anadir([("dts-hd", "spa", 6)])), 1)

    def test_con_ac3_no(self):
        self.assertEqual(self.anadir([("dts-hd", "spa", 6), ("ac3", "spa", 6)]), [])


if __name__ == "__main__":
    unittest.main()
