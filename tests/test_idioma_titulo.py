"""Pistas «und»: el idioma sale del título si lo dice; si no, el elegido en el paso."""
import unittest

from forjarr.pasos import audio


def pista(titulo, lang="und"):
    return {"codec_type": "audio", "tags": {"language": lang, "title": titulo}}


class Titulo(unittest.TestCase):
    def test_por_titulo(self):
        self.assertEqual(audio.por_titulo(pista("Castellano DD 5.1")), "spa")
        self.assertEqual(audio.por_titulo(pista("English [VO]")), "eng")
        self.assertEqual(audio.por_titulo(pista("Japonés")), "jpn")
        self.assertIsNone(audio.por_titulo(pista("Comentarios del director")))
        self.assertIsNone(audio.por_titulo(pista("Espectacular")))        # «esp» solo como palabra suelta

    def test_paso(self):
        ctx = {"audios": [pista("English"), pista("Pista 2"), pista("Castellano", "spa")]}
        out = audio._sin_idioma({"idioma": "es"}, ctx)
        self.assertEqual(out, ["-metadata:s:a:0", "language=eng", "-metadata:s:a:1", "language=spa"])


class Revision(unittest.TestCase):
    def test_palabras_normales_no_son_idioma(self):
        from forjarr.pasos.audio import por_titulo
        self.assertIsNone(por_titulo({"tags": {"title": "Comentarios por el director"}}))
        self.assertEqual(por_titulo({"tags": {"title": "English (con comentarios en castellano)"}}), "eng")


if __name__ == "__main__":
    unittest.main()
