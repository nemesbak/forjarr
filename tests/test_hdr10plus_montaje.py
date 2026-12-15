"""HDR10+ en AV1: el vídeo con los metadatos se vuelve a montar con mkvmerge aunque no haya Dolby Vision
(ffmpeg se colgaba con La guerra de las galaxias 4K); sin mkvmerge, ffmpeg."""
import os
import tempfile
import types
import unittest
import unittest.mock as mock

from forjarr import dovi
from forjarr.pasos import hdr10plus as h


class Montaje(unittest.TestCase):
    def correr(self, mkvmerge):
        d = tempfile.mkdtemp()
        out = os.path.join(d, "a.mkv")
        open(out, "wb").close()
        proc = types.SimpleNamespace(stdout=None, stderr=types.SimpleNamespace(read=lambda: b""), wait=lambda: 0)
        herr = mock.MagicMock(side_effect=dovi.FaltaHerramienta("mkvmerge")) if not mkvmerge else mock.MagicMock(return_value=mkvmerge)
        with mock.patch.object(h, "codec_de", side_effect=["hevc", "av1"]), \
                mock.patch.object(h, "extraer", return_value=[b"x"] * 10), \
                mock.patch.object(h, "obu_t35", return_value=b"o"), \
                mock.patch.object(h, "inyectar", return_value=(10, 10, 0)), \
                mock.patch.object(h, "con_dv", return_value=False), \
                mock.patch.object(h, "fps", return_value="24000/1001"), \
                mock.patch.object(h.subprocess, "Popen", return_value=proc), \
                mock.patch.object(h.subprocess, "run", return_value=types.SimpleNamespace(returncode=0, stderr="")) as run, \
                mock.patch.object(h.os, "replace"), mock.patch.object(dovi, "herramienta", herr):
            h.aplicar("src.mkv", out, "ffmpeg", "ffprobe", log=lambda *_: None)
        return run.call_args[0][0]

    def test_sin_dv_usa_mkvmerge(self):
        self.assertEqual(self.correr("/usr/bin/mkvmerge")[0], "/usr/bin/mkvmerge")

    def test_sin_mkvmerge_usa_ffmpeg(self):
        self.assertEqual(self.correr(None)[0], "ffmpeg")


if __name__ == "__main__":
    unittest.main()
