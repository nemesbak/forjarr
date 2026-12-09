"""Stick T2E07: el audio castellano iba en bloque al final del MKV y Pixelito (ExoPlayer) daba DirectPlayError.
Forjarr detecta el original así, lo intercala al convertir (dos entradas) y rechaza una salida sin intercalar."""
import os
import shutil
import subprocess
import tempfile
import unittest

from forjarr import encoders as e


class Comando(unittest.TestCase):
    def p(self, **x):
        return {"streams": [{"index": 0, "codec_type": "video", "codec_name": "h264", "width": 1280, "height": 720},
                            {"index": 1, "codec_type": "audio", "codec_name": "ac3", "channels": 6}],
                "format": {"duration": "100"}, **x}

    def test_doble_entrada_si_va_en_bloque(self):
        cmd = e.comando("a.mkv", "b.mkv", self.p(_desintercalado=True), "hevc", "cpu", {}, "pipe:1")[0]
        self.assertEqual(cmd.count("-i"), 2)
        self.assertIn("1:1", cmd)
        self.assertIn("-max_interleave_delta", cmd)

    def test_unir_trozos_intercala(self):
        """Star Wars VII: 14 trozos unidos con el audio del original salieron con el audio en bloque."""
        cmd = e.comando("a.mkv", "b.mkv", self.p(), "hevc", "cpu", {}, "pipe:1", unir="lista.txt")[0]
        self.assertIn("-max_interleave_delta", cmd)

    def test_normal_una_entrada(self):
        cmd = e.comando("a.mkv", "b.mkv", self.p(), "hevc", "cpu", {}, "pipe:1")[0]
        self.assertEqual(cmd.count("-i"), 1)


@unittest.skipUnless(shutil.which("ffmpeg"), "sin ffmpeg")
class Real(unittest.TestCase):
    def test_bien_intercalado_pasa(self):
        d = tempfile.mkdtemp()
        v, a, bien = (os.path.join(d, x) for x in ("v.mkv", "a.mka", "bien.mkv"))
        run = lambda *x: subprocess.run(["ffmpeg", "-v", "error", "-y", *x], check=True)
        run("-f", "lavfi", "-i", "testsrc2=d=20:s=1280x720:r=24", "-c:v", "libx264", "-b:v", "60M", "-preset", "ultrafast", v)
        run("-f", "lavfi", "-i", "sine=d=20", "-c:a", "ac3", a)
        run("-i", v, "-i", a, "-map", "0", "-map", "1", "-c", "copy", bien)
        self.assertLess(e.desintercalado(bien), e.INTERCALADO_MB)
        shutil.rmtree(d)


@unittest.skipUnless(shutil.which("ffmpeg"), "sin ffmpeg")
class Arreglar(unittest.TestCase):
    def test_intercalar_deja_pistas_y_duracion(self):
        from forjarr import nivel
        d = tempfile.mkdtemp()
        a = os.path.join(d, "a.mkv")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=d=3:s=640x360:r=24", "-f", "lavfi",
                        "-i", "sine=d=3", "-c:v", "libx264", "-c:a", "ac3", "-metadata:s:a:0", "language=spa", a], check=True)
        info = e.probe(a)
        nivel.arreglar(a, info, None, intercalar=True)
        despues = e.probe(a)
        self.assertEqual([s["codec_type"] for s in despues["streams"]], ["video", "audio"])
        self.assertEqual(despues["streams"][1]["tags"].get("language"), "spa")
        self.assertEqual(os.listdir(d), ["a.mkv"])
        shutil.rmtree(d)



@unittest.skipUnless(shutil.which("ffmpeg"), "sin ffmpeg")
class Intercalar(unittest.TestCase):
    def test_remux_deja_pistas_y_no_deja_restos(self):
        d = tempfile.mkdtemp()
        a = os.path.join(d, "a.mkv")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=d=3:s=640x360:r=24", "-f", "lavfi",
                        "-i", "sine=d=3", "-c:v", "libx264", "-c:a", "ac3", "-metadata:s:a:0", "language=spa", a], check=True)
        self.assertTrue(e.intercalar(a))
        despues = e.probe(a)
        self.assertEqual([s["codec_type"] for s in despues["streams"]], ["video", "audio"])
        self.assertEqual(despues["streams"][1]["tags"].get("language"), "spa")
        self.assertEqual(os.listdir(d), ["a.mkv"])
        shutil.rmtree(d)

    def test_si_falla_el_original_se_queda(self):
        d = tempfile.mkdtemp()
        a = os.path.join(d, "a.mkv")
        with open(a, "wb") as fh:
            fh.write(b"no es un video")
        self.assertFalse(e.intercalar(a))
        with open(a, "rb") as fh:
            self.assertEqual(fh.read(), b"no es un video")
        self.assertEqual(os.listdir(d), ["a.mkv"])
        shutil.rmtree(d)


if __name__ == "__main__":
    unittest.main()
