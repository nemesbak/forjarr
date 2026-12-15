"""Un fallo del entorno (permisos, disco, archivo que no está) no se repite en CPU ni se explica como «calidad»."""
import unittest

from forjarr import veredicto

PRF = {"motores": ["nvenc", "cpu"], "a_cpu_si_falla": True}


class FalloEntorno(unittest.TestCase):
    def test_permiso_no_va_a_cpu(self):
        self.assertIsNone(veredicto.tras_fallo(PRF, "nvenc", 'Failed to open progress URL "/tmp/forjarr/1.prog": Permission denied'))
        self.assertIsNone(veredicto.tras_fallo(PRF, "amf", "[WinError 2] El sistema no puede encontrar el archivo"))

    def test_fallo_de_la_gpu_si_va_a_cpu(self):
        r = veredicto.tras_fallo(PRF, "nvenc", "OpenEncodeSessionEx failed: out of memory")
        self.assertEqual(r["estado"], "solo_cpu")


if __name__ == "__main__":
    unittest.main()
