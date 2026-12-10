import unittest

from forjarr import server


class EsperaDias(unittest.TestCase):
    def test_sin_dias_no_espera(self):
        self.assertFalse(server.espera_dias({}, 0, ahora=100))

    def test_recien_llegado_espera(self):
        prf = {"condiciones": {"min_dias": 14}}
        self.assertTrue(server.espera_dias(prf, 1_000_000, ahora=1_000_000 + 13 * 86400))

    def test_pasados_los_dias_ya_va(self):
        prf = {"condiciones": {"min_dias": 14}}
        self.assertFalse(server.espera_dias(prf, 1_000_000, ahora=1_000_000 + 15 * 86400))

    def test_valor_vacio_de_la_web(self):
        self.assertFalse(server.espera_dias({"condiciones": {"min_dias": ""}}, 0, ahora=100))


if __name__ == "__main__":
    unittest.main()
