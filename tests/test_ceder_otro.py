"""Una conversión congelada demasiado rato (gente viendo, un juego) se pasa a otro equipo libre."""
import time
import unittest
import unittest.mock as mock

from forjarr import node


def trabajo(cfg):
    t = node.Trabajo.__new__(node.Trabajo)
    t.n = mock.Mock(cfg=cfg)
    return t


class CederAOtro(unittest.TestCase):
    def test_tras_el_tope_se_cede(self):
        t = trabajo({"ceder_max_min": 30})
        self.assertFalse(t._ceder_ya("3 personas viendo algo", time.time() - 29 * 60))
        self.assertTrue(t._ceder_ya("3 personas viendo algo", time.time() - 31 * 60))

    def test_por_defecto_30_min(self):
        self.assertTrue(trabajo({})._ceder_ya("juego abierto", time.time() - 31 * 60))

    def test_cero_es_esperar_siempre(self):
        self.assertFalse(trabajo({"ceder_max_min": 0})._ceder_ya("juego abierto", time.time() - 99 * 3600))

    def test_pausa_general_no_se_cede(self):
        self.assertFalse(trabajo({"ceder_max_min": 1})._ceder_ya("pausa general", time.time() - 3600))


if __name__ == "__main__":
    unittest.main()
