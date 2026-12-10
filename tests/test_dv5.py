"""Dolby Vision perfil 5 no lleva HDR10 debajo: quitando el DV (lo que hace la conversión a AV1) los colores salen
morados/verdes y el VMAF no lo nota porque compara contra la misma capa. Se aparta con su motivo."""
import unittest

from forjarr import encoders as e
from forjarr import server


def probe(perfil):
    v = {"codec_type": "video", "codec_name": "hevc", "width": 3840, "height": 2160, "color_transfer": "smpte2084",
         "side_data_list": [{"side_data_type": "DOVI configuration record", "dv_profile": perfil}]}
    return {"streams": [v, {"codec_type": "audio", "codec_name": "eac3"}], "format": {"duration": "100"}}


class DV5(unittest.TestCase):
    def test_perfil_5_se_salta(self):
        inf = e.resumen(probe(5), 10**10)
        self.assertEqual(inf["dv_perfil"], 5)
        self.assertEqual(server.decidir({}, "x.mkv", inf, {})[0], "saltado")

    def test_perfil_8_sigue(self):
        inf = e.resumen(probe(8), 10**10)
        self.assertEqual(inf["dv_perfil"], 8)
        self.assertNotEqual(server.decidir({"filtros": "[]"}, "x.mkv", inf, {"codec": "av1", "motores": ["cpu"]})[0], "saltado")


if __name__ == "__main__":
    unittest.main()
