"""Sin límites: el original tiene 140642 paquetes pero solo 140635 se descodifican; el convertido (140635) es correcto
y se rechazaba por «fotogramas 140635 vs 140642»."""
import unittest
import unittest.mock as mock

from forjarr import encoders as e


class Fotogramas(unittest.TestCase):
    def comprobar(self, pa, pb, dec):
        with mock.patch.object(e, "paquetes", side_effect=[pa, pb]), mock.patch.object(e, "descodificados", return_value=dec):
            return e.cuadran_fotogramas("src", "out")[0]

    def test_paquetes_que_no_se_descodifican(self):
        self.assertTrue(self.comprobar(140642, 140635, 140635))

    def test_faltan_de_verdad(self):
        self.assertFalse(self.comprobar(140642, 140000, 140635))

    def test_iguales_no_descodifica(self):
        with mock.patch.object(e, "paquetes", side_effect=[100, 101]), mock.patch.object(e, "descodificados") as d:
            self.assertTrue(e.cuadran_fotogramas("a", "b")[0])
            d.assert_not_called()


if __name__ == "__main__":
    unittest.main()
