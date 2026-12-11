"""Módulos de pasos al día: se prueban antes de instalarse, los rotos se rechazan y tras 3 fallos se vuelve atrás."""
import hashlib
import json
import os
import pathlib
import shutil
import tempfile
import unittest

BUENO = '''"""Prueba."""
VERSION = "9.0.0"


def _f(x, ctx):
    return ["hqdn3d"]


PASOS = [{"id": "prueba_ruido", "grupo": "video", "opciones": [["nivel", "sel", ["a", "b"]]], "video": _f}]
'''
ROTO_CARGA = 'VERSION = "9.0.0"\nraise RuntimeError("roto")\n'
ROTO_ETAPA = BUENO.replace('return ["hqdn3d"]', 'return 1 / 0')
OTRA_API = BUENO.replace('VERSION = "9.0.0"', 'VERSION = "9.0.0"\nAPI = 99')


class TestModulos(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.viejo = os.environ.get("FORJARR_CONFIG")
        os.environ["FORJARR_CONFIG"] = self.dir
        from forjarr import modulos, pasos
        self.m, self.p = modulos, pasos
        self.avisos = []
        modulos._cambio = lambda: None

    def tearDown(self):
        if self.viejo is None:
            os.environ.pop("FORJARR_CONFIG", None)
        else:
            os.environ["FORJARR_CONFIG"] = self.viejo
        shutil.rmtree(self.dir, ignore_errors=True)

    def _fich(self, txt):
        f = os.path.join(self.dir, "m.py")
        pathlib.Path(f).write_text(txt, encoding="utf-8")
        return f

    def test_probar(self):
        self.assertIsNone(self.m.probar(self._fich(BUENO), "prueba"))
        self.assertIn("no carga", self.m.probar(self._fich(ROTO_CARGA), "prueba"))
        self.assertIn("ZeroDivisionError", self.m.probar(self._fich(ROTO_ETAPA), "prueba"))
        self.assertIn("interfaz", self.m.probar(self._fich(OTRA_API), "prueba"))

    def test_serie_pasa_la_prueba(self):
        raiz = pathlib.Path(self.p.__file__).parent
        for f in ("audio.py", "subtitulos.py", "video.py", "otros.py"):
            self.assertIsNone(self.m.probar(str(raiz / f), f[:-3]), f)

    def test_instalar_cargar_y_volver_tras_fallos(self):
        self.assertIsNone(self.m.instalar("prueba", BUENO.encode(), "9.0.0", self.avisos.append))
        self.assertIn("prueba_ruido", self.p.todos())
        for _ in range(2):
            self.m.resultado(["prueba_ruido"], False, self.avisos.append)
        self.assertIn("prueba_ruido", self.p.todos())
        self.m.resultado(["prueba_ruido"], False, self.avisos.append)        # tercero: vuelve atrás
        self.assertNotIn("prueba_ruido", self.p.todos())
        self.assertIn("9.0.0", self.m._estado()["vetados"]["prueba"])

    def test_un_acierto_pone_a_cero(self):
        self.m.instalar("prueba", BUENO.encode(), "9.0.0", self.avisos.append)
        for ok in (False, False, True, False, False):
            self.m.resultado(["prueba_ruido"], ok, self.avisos.append)
        self.assertIn("prueba_ruido", self.p.todos())

    def test_roto_no_se_instala(self):
        self.assertIsNotNone(self.m.instalar("prueba", ROTO_ETAPA.encode(), "9.0.0", self.avisos.append))
        self.assertNotIn("prueba_ruido", self.p.todos())

    def test_revisar_con_indice(self):
        f = self._fich(BUENO)
        sha = hashlib.sha256(pathlib.Path(f).read_bytes()).hexdigest()
        url = pathlib.Path(f).as_uri()
        self.m.ESQUEMAS = ("https://", "file://")
        self.addCleanup(setattr, self.m, "ESQUEMAS", ("https://",))
        r = self.m.revisar(self.avisos.append, [{"id": "prueba", "version": "9.0.0", "api": 1, "sha256": sha, "url": url},
                                                {"id": "otro", "version": "9.0.0", "sha256": "x", "url": url},
                                                {"id": "audio", "version": "0.1.0", "sha256": sha, "url": url}])
        self.assertEqual([(a, c) for a, _, c in r], [("prueba", "ok"), ("otro", "la descarga no coincide con su firma")])
        self.assertEqual(self.m.revisar(self.avisos.append, [{"id": "prueba", "version": "9.0.0", "sha256": sha, "url": url}]), [])

    def test_url_no_valida(self):
        self.assertIn("https", self.m.desde_url("http://x/a.py"))
        self.assertIn(".py", self.m.desde_url("https://x/README.md"))
        self.assertIn("de serie", self.m.desde_url("https://x/audio.py"))

    def test_catalogo_dice_versiones(self):
        c = self.p.catalogo()
        self.assertTrue(all(m["version"] for m in c["modulos"]))
        json.dumps(c)


if __name__ == "__main__":
    unittest.main()
