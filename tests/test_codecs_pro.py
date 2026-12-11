"""Códecs de edición, archivo y aparatos antiguos (ProRes, DNxHR, FFV1, MPEG-2), TS y agrandar.
Cada uno se prueba con ffmpeg de verdad: si sus parámetros no valen, falla aquí y no en la biblioteca."""
import os
import shutil
import subprocess
import tempfile
import unittest

from forjarr import encoders as e
from forjarr import veredicto

SRC = {"height": 360, "width": 640, "fps": 24}


class Argumentos(unittest.TestCase):
    def test_prores_hq_por_defecto(self):
        vf, a = e.video_args("prores", "cpu", {}, SRC)
        self.assertEqual(a[a.index("-profile:v") + 1], "3")
        self.assertIn("yuv422p10le", vf[1])

    def test_prores_4444(self):
        vf, _ = e.video_args("prores", "cpu", {"variante": "4444"}, SRC)
        self.assertIn("yuva444p10le", vf[1])

    def test_dnxhr_variante(self):
        _, a = e.video_args("dnxhr", "cpu", {"variante": "hqx"}, SRC)
        self.assertEqual(a[a.index("-profile:v") + 1], "dnxhr_hqx")

    def test_variante_que_no_es_de_ese_codec(self):
        _, a = e.video_args("dnxhr", "cpu", {"variante": "4444xq"}, SRC)
        self.assertEqual(a[a.index("-profile:v") + 1], "dnxhr_hq")

    def test_agrandar_solo_si_se_pide(self):
        vf, _ = e.video_args("hevc", "cpu", {"max_alto": 720}, SRC)
        self.assertNotIn("scale", " ".join(vf))
        vf, _ = e.video_args("hevc", "cpu", {"max_alto": 720, "agrandar": True}, SRC)
        self.assertIn("scale=-2:720:flags=lanczos", vf[1])


class Bitrate(unittest.TestCase):
    def test_cpu_sin_crf(self):
        _, a = e.video_args("hevc", "cpu", {"modo": "bitrate", "kbps": 8000}, SRC)
        self.assertNotIn("-crf", a)
        self.assertEqual(a[a.index("-b:v") + 1], "8000k")
        self.assertEqual(a[a.index("-maxrate") + 1], "12000k")

    def test_nvenc_quita_cq_y_b0(self):
        _, a = e.video_args("hevc", "nvenc", {"modo": "bitrate", "kbps": 5000}, SRC)
        self.assertNotIn("-cq", a)
        self.assertEqual(a.count("-b:v"), 1)

    def test_amf_y_vaapi_cambian_de_modo(self):
        _, a = e.video_args("hevc", "amf", {"modo": "bitrate", "kbps": 5000}, SRC)
        self.assertEqual(a[a.index("-rc") + 1], "vbr_peak")
        self.assertNotIn("-qp_i", a)
        _, a = e.video_args("hevc", "vaapi", {"modo": "bitrate", "kbps": 5000}, SRC)
        self.assertEqual(a[a.index("-rc_mode") + 1], "VBR")

    def test_sin_modo_igual_que_antes(self):
        _, a = e.video_args("hevc", "cpu", {}, SRC)
        self.assertIn("-crf", a)


class Encajar(unittest.TestCase):
    def test_4_3_en_16_9_con_bandas(self):
        f, w, h = e.encajar(1440, 1080, "16:9")
        self.assertEqual((w, h), (1920, 1080))
        self.assertTrue(f.startswith("pad=1920:1080"))

    def test_recortar(self):
        f, w, h = e.encajar(1920, 1080, "4:3", "recortar")
        self.assertEqual((f, w, h), ("crop=1440:1080", 1440, 1080))

    def test_ya_tiene_la_proporcion(self):
        self.assertEqual(e.encajar(1920, 1080, "16:9")[0], "")

    def test_la_referencia_del_vmaf_tambien(self):
        prf = {"extras": [{"id": "encajar", "aspecto": "16:9", "modo": "bandas"}]}
        f, w, h = e.ajuste_referencia(prf, {"width": 1440, "height": 1080})
        self.assertIn("pad=1920:1080", f)
        self.assertEqual((w, h), (1920, 1080))


class SinAhorro(unittest.TestCase):
    def test_ni_tope_ni_vmaf(self):
        self.assertGreater(veredicto.tope({"codec": "prores", "max_ratio": 0.85}), 10)
        self.assertEqual(veredicto.minimo({"codec": "ffv1", "vmaf_gpu": 90, "vmaf_cpu": 90}, "cpu"), 0)
        self.assertIsNone(veredicto.final({"codec": "dnxhr", "max_ratio": 0.85}, "cpu", 100, 900, None, 1))

    def test_los_demas_igual_que_antes(self):
        self.assertEqual(veredicto.tope({"codec": "hevc", "max_ratio": 0.85}), 0.85)


@unittest.skipUnless(shutil.which("ffmpeg"), "sin ffmpeg")
class DeVerdad(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def _codificar(self, codec, ext, perfil=None):
        vf, a = e.video_args(codec, "cpu", perfil or {}, SRC)
        out = os.path.join(self.d, "a." + ext)
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=d=1:s=640x360:r=24",
                            "-f", "lavfi", "-i", "sine=d=1", "-shortest"] + vf + a + ["-c:a", "aac", out], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-500:])
        self.assertEqual(e.resumen(e.probe(out))["codec"], {"prores": "prores", "dnxhr": "dnxhd", "ffv1": "ffv1", "mpeg2": "mpeg2video"}[codec])

    def test_prores_mov(self):
        self._codificar("prores", "mov")

    def test_dnxhr_mov(self):
        self._codificar("dnxhr", "mov", {"variante": "sq"})

    def test_ffv1_mkv(self):
        self._codificar("ffv1", "mkv")

    def test_mpeg2_ts(self):
        self._codificar("mpeg2", "ts")

    def test_bitrate_y_bandas(self):
        prf = {"modo": "bitrate", "kbps": 1500, "bits10": False, "extras": [{"id": "encajar", "aspecto": "1:1", "modo": "bandas"}]}
        vf, a = e.video_args("h264", "cpu", prf, SRC)
        out = os.path.join(self.d, "b.mkv")
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=d=1:s=640x360:r=24"] + vf + a + [out],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-500:])
        inf = e.resumen(e.probe(out))
        self.assertEqual((inf["width"], inf["height"]), (640, 640))


if __name__ == "__main__":
    unittest.main()
