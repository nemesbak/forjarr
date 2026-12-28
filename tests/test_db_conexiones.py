"""Las conexiones de hilos que ya terminaron se cierran (antes se acumulaban: miles de archivos abiertos y GB de memoria)."""
import os
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("FORJARR_CONFIG", tempfile.mkdtemp())

from forjarr import db as dbm


class ConexionesTest(unittest.TestCase):
    def test_hilos_terminados_no_dejan_conexiones(self):
        dbm.db()
        for _ in range(50):
            h = threading.Thread(target=lambda: dbm.db().execute("SELECT 1").fetchone())
            h.start()
            h.join()
        dbm.cerrar_muertas()
        vivas = [h for h in dbm._abiertas if h.is_alive()]
        self.assertEqual(len(dbm._abiertas), len(vivas))
        self.assertLessEqual(len(dbm._abiertas), 2)


if __name__ == "__main__":
    unittest.main()
