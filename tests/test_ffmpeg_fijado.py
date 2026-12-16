import os
import tempfile
import unittest
import unittest.mock as mock

from forjarr import node


class FfmpegFijado(unittest.TestCase):
    def test_con_ffmpeg_fijado_no_baja_otro(self):
        """Con FFMPEG definida, detectar() solo usa ese: el nodo bajaba cada semana un ffmpeg que nunca usaba (2026-12-16)."""
        d = tempfile.mkdtemp()
        with mock.patch.dict(os.environ, {"FORJARR_CONFIG": d, "FFMPEG": "C:/ffmpeg/bin/ffmpeg.exe"}), \
                mock.patch.object(node, "ES_WINDOWS", True), \
                mock.patch.object(node, "ultima_ffmpeg_windows") as ultima:
            n = node.Nodo(servidor="http://x", nid="t", token="t", nombre="t")
            n.revisar_ffmpeg(forzar=True)
        ultima.assert_not_called()


if __name__ == "__main__":
    unittest.main()
