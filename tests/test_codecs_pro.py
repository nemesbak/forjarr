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


if __name__ == "__main__":
    unittest.main()
