"""Más códecs y contenedores: VP9 (solo procesador, Intel y VAAPI) y MOV (familia MP4)."""
import unittest

from forjarr import encoders as e
from forjarr import server


class Vp9(unittest.TestCase):
    def test_argumentos_cpu(self):
        _, a = e.video_args("vp9", "cpu", {"bits10": True}, {"height": 1080, "width": 1920})
        self.assertEqual(a[a.index("-c:v") + 1], "libvpx-vp9")
        self.assertIn("-row-mt", a)
        self.assertEqual(a[a.index("-crf") + 1], "31")

    def test_sin_nvidia_ni_amd(self):
        self.assertNotIn(("vp9", "nvenc"), e.ENCODER)
        self.assertNotIn(("vp9", "amf"), e.ENCODER)
        self.assertIn("vp9", e.CODECS)

    def test_ya_en_vp9_o_av1_no_se_toca(self):
        self.assertEqual(server.MODERNOS["vp9"], {"vp9", "av1"})


class Mov(unittest.TestCase):
    def test_audio_que_no_cabe_pasa_a_eac3(self):
        r = e.cabe({"a": "copiar"}, {"codec_name": "truehd", "profile": ""}, "mov")
        self.assertEqual(r["a"], "eac3")


class AudioResto(unittest.TestCase):
    def test_lo_de_antes_igual(self):
        self.assertIsNone(e.audio_resto({}))
        self.assertEqual(e.audio_resto({"audio": "aac"}), {"a": "aac", "kbps": 192})
        self.assertEqual(e.audio_resto({"audio": "opus"}), {"a": "opus"})

    def test_eac3_estereo_con_kbps(self):
        r = e.audio_resto({"audio": "eac3", "audio_canales": 2, "audio_kbps": 448})
        self.assertEqual(r, {"a": "eac3", "kbps": 448, "canales": "2"})
        a = e.args_audio(0, {"codec_name": "truehd", "channels": 8}, r)
        self.assertEqual(a[a.index("-ac:a:0") + 1], "2")

    def test_nucleo_dts(self):
        a = e.args_audio(0, {"codec_name": "dts", "profile": "DTS-HD MA"}, e.audio_resto({"audio": "nucleo"}))
        self.assertIn("dca_core", a)


if __name__ == "__main__":
    unittest.main()
