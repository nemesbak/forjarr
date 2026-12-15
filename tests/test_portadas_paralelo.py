"""Dos conversiones a la vez sacan la carátula a la misma carpeta temporal: cada una con su nombre (antes
«portada-0-cover.png» para las dos, y la primera en acabar borraba la de la otra: The Devil's Plan)."""
import os
import shutil
import tempfile
import unittest
import unittest.mock as mock

from forjarr import encoders

P = {"streams": [{"index": 5, "codec_type": "video", "codec_name": "png", "disposition": {"attached_pic": 1},
                  "tags": {"filename": "cover.png", "mimetype": "image/png"}}]}


def falso_run(cmd, timeout=None):
    ruta = cmd[cmd.index(next(a for a in cmd if a.startswith("-dump_attachment"))) + 1]
    with open(ruta, "wb") as f:
        f.write(b"png")


class PortadasParalelo(unittest.TestCase):
    def test_cada_trabajo_su_archivo(self):
        d = tempfile.mkdtemp()
        try:
            with mock.patch.object(encoders, "run", side_effect=falso_run):
                a = encoders.sacar_portadas("a.mkv", P, d, prefijo="1-")[0]["ruta"]
                b = encoders.sacar_portadas("b.mkv", P, d, prefijo="2-")[0]["ruta"]
            self.assertNotEqual(a, b)
            os.remove(a)                       # el primero acaba y limpia lo suyo
            self.assertTrue(os.path.isfile(b))
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
