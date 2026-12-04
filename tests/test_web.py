"""Pruebas de la web: traducciones completas y sin claves usadas que falten."""
import json
import os
import re
import unittest

RAIZ = os.path.join(os.path.dirname(__file__), "..", "forjarr")


def cargar(lang):
    with open(os.path.join(RAIZ, "i18n", f"{lang}.json"), encoding="utf-8") as f:
        return json.load(f)


class TestTraducciones(unittest.TestCase):
    def test_mismas_claves_en_los_dos_idiomas(self):
        es, en = cargar("es"), cargar("en")
        self.assertEqual(sorted(set(es) - set(en)), [], "faltan en inglés")
        self.assertEqual(sorted(set(en) - set(es)), [], "faltan en castellano")

    def test_mismos_huecos(self):
        es, en = cargar("es"), cargar("en")
        hueco = re.compile(r"\{(\w+)\}")
        for k in es:
            self.assertEqual(set(hueco.findall(es[k])), set(hueco.findall(en.get(k, ""))), k)

    def test_claves_usadas_en_la_web_existen(self):
        es = cargar("es")
        with open(os.path.join(RAIZ, "web", "app.js"), encoding="utf-8") as f:
            js = f.read()
        usadas = set(re.findall(r'\bt\("([a-z_0-9]+\.[a-z_0-9.]+)"', js))
        faltan = sorted(k for k in usadas if k not in es and not k.endswith("_"))      # «paso.g_» + algo: prefijos
        self.assertEqual(faltan, [])
