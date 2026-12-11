"""No se reparte un archivo si en su disco no cabe el convertido (como «Auto pause nodes if cache full» de Tdarr)."""
import os
import tempfile
import unittest
import unittest.mock as mock
from collections import namedtuple

os.environ.setdefault("FORJARR_CONFIG", tempfile.mkdtemp(prefix="forjarr-test-"))
from forjarr import server

U = namedtuple("U", "total used free")


class Sitio(unittest.TestCase):
    def test_sitio(self):
        with mock.patch.object(server.shutil, "disk_usage", return_value=U(0, 0, 30e9)):
            self.assertTrue(server.hay_sitio("/m/a.mkv", 5e9))
            self.assertFalse(server.hay_sitio("/m/a.mkv", 15e9))
        with mock.patch.object(server.shutil, "disk_usage", side_effect=OSError):
            self.assertTrue(server.hay_sitio("/m/a.mkv", 5e9))


class Copia(unittest.TestCase):
    def test_copia_diaria_y_se_quedan_siete(self):
        server.preparar()
        d = os.path.join(server.config_dir(), "copias")
        os.makedirs(d, exist_ok=True)
        for i in range(9):
            open(os.path.join(d, f"forjarr-2000010{i}.db"), "w").close()
        server.copia_bd()
        quedan = sorted(os.listdir(d))
        self.assertEqual(len(quedan), 7)
        self.assertNotIn("forjarr-20000101.db", quedan)
        self.assertGreater(os.path.getsize(os.path.join(d, quedan[-1])), 0)


if __name__ == "__main__":
    unittest.main()
