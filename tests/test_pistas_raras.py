"""Capitana Marvel (DTS:X, ffmpeg no lo conoce) fallaba en cada intento con «Invalid argument»; dos Arrow con vídeo
cifrado («encv») quedaban en error «sin vídeo». Ahora se apartan con su motivo. Y la portada se descodifica: copiarla
obligaba a ffmpeg a leer el archivo entero (más de 5 min por la red)."""
import unittest
from unittest import mock

from forjarr import encoders as e
from forjarr import server


def probe(*extra):
    return {"streams": [{"codec_type": "video", "codec_name": "h264", "width": 1920, "height": 1080}, *extra],
            "format": {"duration": "100"}}


class Raras(unittest.TestCase):
    def test_dtsx(self):
        inf = e.resumen(probe({"codec_type": "audio", "codec_tag_string": "dtsx"}), 10**9)
        self.assertEqual(inf["raras"], ["dtsx"])
        self.assertEqual(server.decidir({}, "x.mkv", inf, {})[0], "saltado")

    def test_video_cifrado(self):
        p = {"streams": [{"codec_type": "video", "codec_name": "unknown", "codec_tag_string": "encv"}], "format": {}}
        self.assertEqual(server.decidir({}, "x.mkv", e.resumen(p, 1), {})[0], "saltado")

    def test_normal(self):
        self.assertEqual(e.resumen(probe({"codec_type": "audio", "codec_name": "eac3"}), 10**9)["raras"], [])


class Portada(unittest.TestCase):
    def test_no_copia(self):
        p = {"streams": [{"index": 3, "codec_type": "video", "codec_name": "png", "disposition": {"attached_pic": 1}}]}
        with mock.patch.object(e, "run") as r:
            r.return_value = mock.Mock(returncode=1)
            e.sacar_portadas("a.mkv", p, "/tmp")
        self.assertNotIn("copy", r.call_args[0][0])


if __name__ == "__main__":
    unittest.main()
