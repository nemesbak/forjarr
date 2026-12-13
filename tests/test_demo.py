"""La demo de GitHub Pages se genera con el código real: si cambia la web o la API, esto avisa antes de publicarla rota."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

from forjarr.common import idiomas

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Demo(unittest.TestCase):
    def test_genera(self):
        sal = os.path.join(tempfile.mkdtemp(), "site")
        subprocess.run([sys.executable, os.path.join(RAIZ, "demo", "generar.py"), sal], check=True, capture_output=True)
        with open(os.path.join(sal, "datos.json"), encoding="utf-8") as f:
            d = json.load(f)
        for k in ("sesion", "estado", "bibliotecas", "perfiles", "nodos", "pasos", "plugins", "ajustes", "archivos"):
            self.assertTrue(d[k], k)
        self.assertEqual(d["ajustes"]["papelera"], "")          # por defecto, sin papelera
        with open(os.path.join(sal, "index.html"), encoding="utf-8") as f:
            self.assertIn('src="demo.js"', f.read())
        with open(os.path.join(sal, "i18n", "index.json"), encoding="utf-8") as f:
            lenguas = json.load(f)
        self.assertEqual(lenguas, idiomas())
        for lengua in lenguas:
            self.assertTrue(os.path.isfile(os.path.join(sal, "i18n", lengua["codigo"] + ".json")))


if __name__ == "__main__":
    unittest.main()
