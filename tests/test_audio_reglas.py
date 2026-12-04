"""Reglas de audio nuevas: elegir la mejor pista de un idioma, «solo si falta», uno por idioma, ordenar y volumen."""
import unittest

from forjarr import encoders as e

ES_HD = {"index": 1, "codec_type": "audio", "codec_name": "dts", "profile": "DTS-HD MA", "channels": 8, "tags": {"language": "spa"}}
EN_TH = {"index": 2, "codec_type": "audio", "codec_name": "truehd", "channels": 8, "tags": {"language": "eng"}}
ES_AC3 = {"index": 3, "codec_type": "audio", "codec_name": "ac3", "channels": 6, "bit_rate": "448000", "tags": {"language": "spa"}}
ES_20 = {"index": 4, "codec_type": "audio", "codec_name": "aac", "channels": 2, "tags": {"language": "spa", "title": "Comentarios"}}
TODOS = [ES_HD, EN_TH, ES_AC3, ES_20]
P = {"streams": [{"index": 0, "codec_type": "video", "codec_name": "hevc", "width": 1920, "height": 1080}] + TODOS,
     "format": {"duration": "100"}}


def cmd(extras):
    perfil = {"codec": "hevc", "contenedor": "mkv", "audio": "copiar", "extras": [dict(x, on=True) for x in extras]}
    return e.comando("in.mkv", "out.mkv", P, "hevc", "cpu", perfil, "pipe:1")[0]


class TestElegir(unittest.TestCase):
    def test_mejor_castellana(self):
        self.assertIs(e._elegir_audio(TODOS, TODOS, {"idioma": "es", "criterio": "mejor"}), ES_HD)

    def test_formato_e_idioma(self):
        self.assertIs(e._elegir_audio(TODOS, TODOS, {"formatos": ["ac3"], "idioma": "es", "criterio": "mejor"}), ES_AC3)
        self.assertIsNone(e._elegir_audio(TODOS, TODOS, {"idioma": "fr", "criterio": "mejor"}))

    def test_antiguo_sigue_igual(self):
        self.assertIs(e._elegir_audio(TODOS, TODOS, "eng"), EN_TH)
        self.assertIs(e._elegir_audio(TODOS, TODOS, "primera"), ES_HD)

    def test_formato(self):
        self.assertEqual(e.formato_audio(ES_HD), "dts-hd")
        self.assertEqual(e.formato_audio({"codec_name": "pcm_s24le"}), "pcm")


class TestComando(unittest.TestCase):
    def test_ac3_de_la_mejor_castellana(self):
        c = " ".join(cmd([{"id": "audio_anadir", "idioma": "es", "criterio": "mejor", "a": "ac3", "canales": "6", "si_falta": False}]))
        self.assertIn("-map 0:1 -c:a:4 ac3 -ac:a:4 6", c)
        self.assertIn("title=AC3 5.1", c)

    def test_si_falta_no_duplica(self):
        # ya hay un AC3 5.1 castellano: no se añade otro
        c = cmd([{"id": "audio_anadir", "idioma": "es", "criterio": "mejor", "a": "ac3", "canales": "6", "si_falta": True}])
        self.assertNotIn("-c:a:4", c)

    def test_si_falta_añade_cuando_falta(self):
        c = cmd([{"id": "audio_quitar", "formatos": ["ac3"]},
                 {"id": "audio_anadir", "idioma": "es", "criterio": "mejor", "a": "ac3", "canales": "6", "si_falta": True}])
        self.assertIn("-c:a:3", c)

    def test_uno_por_idioma(self):
        self.assertEqual(e.uno_por_idioma(TODOS), [ES_HD, EN_TH])

    def test_ordenar_y_por_defecto(self):
        c = " ".join(cmd([{"id": "audio_ordenar", "idioma": "en"}]))
        self.assertLess(c.index("-map 0:2"), c.index("-map 0:1"))
        self.assertIn("-disposition:a:0 default", c)

    def test_convertir_por_formato(self):
        c = " ".join(cmd([{"id": "audio_convertir", "formatos": ["truehd"], "a": "eac3"}]))
        self.assertIn("-c:a:1 eac3", c)
        self.assertIn("-c:a:0 copy", c)

    def test_volumen(self):
        r = e.args_audio(0, ES_AC3, {"a": "aac", "canales": "2", "volumen": "nocturno"})
        self.assertIn("-filter:a:0", r)
        self.assertIn("loudnorm", r[r.index("-filter:a:0") + 1])
        # ya en ese formato pero con volumen: hay que recodificar
        self.assertNotEqual(e.args_audio(0, ES_AC3, {"a": "ac3", "volumen": "normalizado"})[1], "copy")


if __name__ == "__main__":
    unittest.main()
