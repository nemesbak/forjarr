"""Ajustes fusionados: lo que antes pedía dos campos ahora se decide con uno, sin cambiar lo que hace."""
import json
import os
import tempfile
import unittest
import unittest.mock as mock

from forjarr import db


class Papelera(unittest.TestCase):
    def _bd(self, antes):
        d = tempfile.mkdtemp()
        with mock.patch.object(db, "ruta_db", return_value=os.path.join(d, "f.db")):
            db._local.c = None
            c = db.db()
            c.execute("CREATE TABLE ajustes(k TEXT PRIMARY KEY, v TEXT)")
            for k, v in antes.items():
                c.execute("INSERT INTO ajustes VALUES(?,?)", (k, json.dumps(v)))
            db.preparar()
            r = db.ajustes()
            c.close()
            db._local.c = None
        return r

    def test_borrar_con_carpeta_escrita_no_la_usa(self):
        r = self._bd({"original": "borrar", "papelera": "/p"})
        self.assertEqual(r["papelera"], "")
        self.assertNotIn("original", r)

    def test_papelera_sigue(self):
        self.assertEqual(self._bd({"original": "papelera", "papelera": "/p"})["papelera"], "/p")

    def test_perfil_o_base(self):
        d = tempfile.mkdtemp()
        with mock.patch.object(db, "ruta_db", return_value=os.path.join(d, "f.db")):
            db._local.c = None
            db.preparar()
            self.assertEqual(db.perfil_o_base(999)["nombre"], db.PERFILES[0]["nombre"])
            db.db().close()
            db._local.c = None


if __name__ == "__main__":
    unittest.main()
