"""Escaneo: no coger archivos que Sonarr/Radarr aún están escribiendo (Tdarr/Unmanic lo tienen)."""
import os
import unittest

from forjarr import server


class Reciente(unittest.TestCase):
    def test_diez_minutos(self):
        st = os.stat_result((0,) * 8 + (1000.0, 0))      # st_mtime = 1000
        self.assertTrue(server.reciente(st, 1000 + 60))
        self.assertFalse(server.reciente(st, 1000 + 11 * 60))


class Despierto(unittest.TestCase):
    def test_no_falla_en_ningun_sistema(self):
        from forjarr import node
        node.despierto(True)
        node.despierto(False)


if __name__ == "__main__":
    unittest.main()
