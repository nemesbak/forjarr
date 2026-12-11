import os
import shutil
import tempfile
import unittest
import unittest.mock as mock

from forjarr import server


class Enlazados(unittest.TestCase):
    def test_saltar_si_tiene_enlace_duro(self):
        d = tempfile.mkdtemp()
        a = os.path.join(d, "a.mkv")
        open(a, "wb").close()
        os.link(a, os.path.join(d, "b.mkv"))
        prf = {"condiciones": {"saltar_enlazados": True}}
        with mock.patch.object(server, "t", side_effect=lambda k, *a, **kw: k), mock.patch.object(server, "L", return_value="es"):
            self.assertEqual(server.condiciones(a, {"size": 1}, prf), "motivo.cond_enlazado")
            self.assertIsNone(server.condiciones(a, {"size": 1}, {"condiciones": {}}))
        shutil.rmtree(d)


class Suelto(unittest.TestCase):
    def test_enlazado_ahora(self):
        d = tempfile.mkdtemp()
        a = os.path.join(d, "a.mkv")
        open(a, "wb").close()
        self.assertFalse(server.enlazado_ahora(a))
        os.link(a, os.path.join(d, "b.mkv"))
        self.assertTrue(server.enlazado_ahora(a))
        os.remove(os.path.join(d, "b.mkv"))
        self.assertFalse(server.enlazado_ahora(a))
        shutil.rmtree(d)


if __name__ == "__main__":
    unittest.main()
