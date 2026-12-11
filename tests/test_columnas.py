"""cola.marcar/hecho meten los NOMBRES de columna en el SQL: solo se aceptan los de la lista cerrada."""
import os
import tempfile
import unittest
import unittest.mock as mock

from forjarr import cola, db


class Columnas(unittest.TestCase):
    def test_rechaza_nombres_raros(self):
        for mala in ("estado=1;--", "no_existe", "motivo OR 1"):
            with self.assertRaises(ValueError):
                cola._columnas({mala: 1})

    def test_acepta_las_de_siempre(self):
        cola._columnas({"motivo": "x", "nodo": None, "vmaf": 90, "espera": None, "revisar": 0})

    def test_la_lista_existe_en_la_tabla(self):
        d = tempfile.mkdtemp()
        with mock.patch.object(db, "ruta_db", return_value=os.path.join(d, "f.db")):
            db._local.c = None
            db.preparar()
            reales = {r[1] for r in db.db().execute("PRAGMA table_info(archivos)")}
            db.db().close()
            db._local.c = None
        self.assertEqual(sorted(cola.COLUMNAS - reales), [])


class Dentro(unittest.TestCase):
    def test_no_se_sale(self):
        from forjarr.common import dentro
        d = tempfile.mkdtemp()
        self.assertTrue(dentro(d, "a.mkv").endswith("a.mkv"))
        for malo in ("../x.mkv", "/etc/passwd", "sub/../../x"):
            with self.assertRaises(ValueError):
                dentro(d, malo)


class ModuloRemoto(unittest.TestCase):
    def test_id_con_ruta_rechazado(self):
        from forjarr import modulos
        with mock.patch.object(modulos, "carpeta", side_effect=AssertionError("no debe llegar a escribir")):
            self.assertIn("no válido", modulos.instalar("../../etc/x", b"", "1.0"))


if __name__ == "__main__":
    unittest.main()
