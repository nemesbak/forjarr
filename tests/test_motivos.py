"""Los motivos guardados en castellano se ven traducidos (antes, con la web en inglés salían en castellano)."""
import re
import unittest

from forjarr import motivos

# textos tal como los escriben node.py, server.py y veredicto.py
REALES = {
    "duración distinta (2581 s vs 2700 s)": "the result's length doesn't match the original (2581 s vs 2700 s)",
    "recortar: duración 2581 s, se esperaban 2700 s": "the result's length doesn't match the original (2581 s vs 2700 s)",
    "pistas distintas (audio 1/2, subs 0/3)": "the result is missing audio or subtitle tracks",
    "fotogramas 1000 vs 1200": "frames missing in the result (1000 vs 1200)",
    "entrega incompleta": "the file transfer was incomplete; it will be retried",
    "atascado 30 min en 42 %": "stuck for 30 min at 42 %: handed to another machine",
    "cambiar: la biblioteca ya no existe": "the file no longer exists",
    "revisar: el convertido ya no está": "the file no longer exists",
    "nvenc: calidad baja (VMAF 84.2 < 87)": "NVIDIA: low quality: VMAF 84.2, minimum 87",
    "no compensa (92%)": "not worth it: ended up at 92 % of the original",
    "cpu: ffmpeg timed out after 7200 seconds": "Processor: took too long (over 120 min)",
}


class TestMotivos(unittest.TestCase):
    def test_se_traducen(self):
        for guardado, esperado in REALES.items():
            self.assertEqual(motivos.traducir(guardado, "en"), esperado, guardado)

    def test_desconocido_tal_cual(self):
        self.assertEqual(motivos.traducir("algo raro", "en"), "algo raro")

    def test_evento_en_castellano_no_cambia(self):
        for guardado in REALES:
            self.assertEqual(motivos.para_evento(guardado, "es"), guardado)

    def test_evento_conserva_detalle_de_ffmpeg(self):
        m = "no se descodifica bien: [hevc] corrupt frame"
        self.assertEqual(motivos.para_evento(m, "en"), "the result doesn't decode cleanly: [hevc] corrupt frame")
        self.assertEqual(motivos.para_evento("Permission denied: /x.mkv", "en"), "Permission denied: /x.mkv")

    def test_patrones_validos_en_javascript(self):
        for patron, _clave, nombres in motivos.TABLA:
            self.assertNotIn("(?P", patron)
            self.assertNotIn("(?i", patron)
            self.assertEqual(re.compile(patron).groups, len(nombres), patron)


if __name__ == "__main__":
    unittest.main()
