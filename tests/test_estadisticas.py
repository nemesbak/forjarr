"""Estadísticas viejas de mkvmerge en MKV ya convertidos: se detectan y se borran sin tocar pistas ni duración."""
import os
import shutil
import subprocess
import tempfile
import unittest

from forjarr import encoders, estadisticas as es

CON = {"streams": [{"codec_type": "video", "codec_name": "hevc", "tags": {"BPS-eng": "5144363", "DURATION": "00:24:40"}},
                   {"codec_type": "audio", "codec_name": "aac", "tags": {"language": "jpn"}}],
       "format": {"duration": "1480.02"}}


class Detectar(unittest.TestCase):
    def test_viejas(self):
        self.assertTrue(es.viejas(CON))
        self.assertFalse(es.viejas({"streams": [{"tags": {"DURATION": "1", "language": "spa"}}]}))
        self.assertFalse(es.viejas({}))

    def test_huella_ignora_etiquetas(self):
        sin = {"streams": [dict(s, tags={}) for s in CON["streams"]], "format": {"duration": "1480.4"}}
        self.assertEqual(es.huella(CON), es.huella(sin))


@unittest.skipUnless(shutil.which("mkvpropedit") and shutil.which("mkvmerge") and shutil.which("ffmpeg"), "sin mkvtoolnix")
class Real(unittest.TestCase):
    def test_borra_bps_y_deja_las_pistas(self):
        d = tempfile.mkdtemp()
        a, b = os.path.join(d, "a.mkv"), os.path.join(d, "b.mkv")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=d=3", "-f", "lavfi", "-i", "sine=d=3",
                        "-c:v", "libx264", "-c:a", "aac", a], check=True)
        subprocess.run(["mkvmerge", "-q", "-o", b, a], check=True)          # mkvmerge pone BPS/NUMBER_OF_BYTES
        antes = encoders.probe(b)
        self.assertTrue(es.viejas(antes))
        es.borrar(b)
        despues = encoders.probe(b)
        self.assertFalse(es.viejas(despues))
        self.assertEqual(es.huella(antes), es.huella(despues))
        shutil.rmtree(d)


if __name__ == "__main__":
    unittest.main()
