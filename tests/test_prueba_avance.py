"""La prueba con muestras avisa de su avance: la tarjeta se quedaba en «probando 0 %» 20 minutos (2026-12-12)."""
import os
import unittest
from unittest import mock

from forjarr import encoders as e


class Avance(unittest.TestCase):
    def test_avisa_tras_cada_muestra(self):
        p = {"streams": [{"codec_type": "video", "index": 0, "width": 1920, "height": 1080}],
             "format": {"duration": "3600"}}
        vistos = []
        ok = mock.Mock(returncode=0, stderr="")
        with mock.patch.object(e, "run", return_value=ok), mock.patch.object(e, "vmaf_par", return_value=95.0), \
                mock.patch.object(os.path, "getsize", return_value=1000), mock.patch.object(e, "bytes_audio", return_value=0):
            e.prueba("x.mkv", p, 10 ** 9, "hevc", "cpu", {}, os.path.join(os.path.dirname(__file__), "_tmp_prueba"),
                     avance=vistos.append)
        self.assertEqual([round(x, 2) for x in vistos], [0.33, 0.67, 1.0])


if __name__ == "__main__":
    unittest.main()
