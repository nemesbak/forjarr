import os
import shutil
import tempfile
import unittest
from unittest import mock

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


if __name__ == "__main__":
    unittest.main()
