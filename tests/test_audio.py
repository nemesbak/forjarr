"""Pruebas de las reglas de audio (sin ffmpeg): qué opciones salen para cada pista."""
import unittest

from forjarr import encoders as e

DTSHD = {"codec_name": "dts", "profile": "DTS-HD MA", "channels": 8, "tags": {"language": "spa"}}
EAC3 = {"codec_name": "eac3", "channels": 6, "tags": {"language": "eng"}}
AC3 = {"codec_name": "ac3", "channels": 6, "tags": {"language": "spa"}}


class TestAudio(unittest.TestCase):
    def test_copiar(self):
        self.assertEqual(e.args_audio(0, EAC3, None), ["-c:a:0", "copy"])
        self.assertEqual(e.args_audio(0, EAC3, {"a": "copiar"}), ["-c:a:0", "copy"])

    def test_nucleo_dts_sin_perdida(self):
        self.assertEqual(e.args_audio(1, DTSHD, {"a": "nucleo"}), ["-c:a:1", "copy", "-bsf:a:1", "dca_core"])
        self.assertEqual(e.args_audio(1, AC3, {"a": "nucleo"}), ["-c:a:1", "copy"])

    def test_ya_en_ese_formato_no_se_toca(self):
        self.assertEqual(e.args_audio(0, AC3, {"a": "ac3"}), ["-c:a:0", "copy"])

    def test_eac3_a_ac3(self):
        r = e.args_audio(0, EAC3, {"a": "ac3"})
        self.assertEqual(r[:2], ["-c:a:0", "ac3"])
        self.assertIn("640k", r)

    def test_ac3_limita_canales(self):
        r = e.args_audio(0, DTSHD, {"a": "ac3"})
        self.assertEqual(r[r.index("-ac:a:0") + 1], "6")          # AC3 no pasa de 5.1

    def test_aac_estereo(self):
        r = e.args_audio(2, EAC3, {"a": "aac", "canales": 2, "kbps": 160})
        self.assertEqual(r, ["-c:a:2", "aac", "-ac:a:2", "2", "-b:a:2", "160k"])

    def test_toca_por_codec_o_idioma(self):
        self.assertTrue(e._toca("", EAC3))
        self.assertTrue(e._toca("dts", DTSHD))
        self.assertTrue(e._toca("dts-hd", DTSHD))
        self.assertFalse(e._toca("truehd", DTSHD))

    def test_elegir(self):
        self.assertIs(e._elegir_audio([EAC3, DTSHD], [EAC3, DTSHD], "mejor"), DTSHD)
        self.assertIs(e._elegir_audio([EAC3, DTSHD], [EAC3], "primera"), EAC3)

    def test_quitar_nunca_deja_sin_audio(self):
        prf = {"extras": [{"id": "audio_quitar", "codecs": "dts, eac3"}]}
        self.assertEqual(e.quitar_audio([DTSHD, EAC3, AC3], prf), [AC3])
        self.assertEqual(e.quitar_audio([DTSHD], prf), [DTSHD])

    def test_nombre(self):
        self.assertEqual(e.nombre_audio({"a": "aac", "canales": 2}, EAC3), "AAC 2.0")
        self.assertEqual(e.nombre_audio({"a": "ac3"}, DTSHD), "AC3 5.1")


class TestElegirFfmpeg(unittest.TestCase):
    N = "ffmpeg version 9.0.2 Copyright"
    V = "ffmpeg version n8.1.2-50-g1a748fe2cd-20260905 Copyright"

    def test_version(self):
        self.assertEqual(e.version_ffmpeg(self.V), (8, 1, 2))
        self.assertEqual(e.version_ffmpeg(self.N), (9, 0, 2))
        self.assertEqual(e.version_ffmpeg("ffmpeg version N-12345-gabc"), (999,))

    def test_nuevo_si_no_pierde_nada(self):
        p = [("viejo", {"ffmpeg": self.V, "codecs": {"hevc": ["nvenc", "cpu"]}}), ("nuevo", {"ffmpeg": self.N, "codecs": {"hevc": ["nvenc", "cpu"]}})]
        self.assertEqual(e.elegir_ffmpeg(p), (1, []))

    def test_antiguo_si_el_nuevo_pierde_la_grafica(self):
        p = [(None, {"ffmpeg": self.N, "codecs": {"hevc": ["cpu"]}}), ("/opt/ff8", {"ffmpeg": self.V, "codecs": {"hevc": ["nvenc", "cpu"]}})]
        self.assertEqual(e.elegir_ffmpeg(p), (1, ["nvenc"]))

    def test_cpu_no_cuenta(self):
        p = [(None, {"ffmpeg": self.V, "codecs": {"av1": ["cpu"]}}), ("x", {"ffmpeg": self.N, "codecs": {"av1": []}})]
        self.assertEqual(e.elegir_ffmpeg(p)[0], 1)
