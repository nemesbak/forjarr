"""Añadir un idioma = soltar i18n/<código>.json. La web los lista sola desde /i18n/index.json."""
import pathlib
import json
import os
import re
import unittest

from forjarr import common

APP = os.path.join(os.path.dirname(common.I18N), "web", "app.js")


class Idiomas(unittest.TestCase):
    def test_lista_es_y_en_con_nombre(self):
        cods = {x["codigo"]: x["nombre"] for x in common.idiomas()}
        self.assertEqual(cods.get("es"), "Español")
        self.assertEqual(cods.get("en"), "English")

    def test_mismas_claves_en_todos(self):
        dic = {}
        for f in os.listdir(common.I18N):
            if f.endswith(".json"):
                with open(os.path.join(common.I18N, f), encoding="utf-8") as fh:
                    dic[f] = set(json.load(fh))
        base = dic["es.json"]
        for f, k in dic.items():
            self.assertEqual(sorted(base - k), [], f"faltan en {f}")

    def test_motivos_de_la_cola_traducidos(self):
        js = pathlib.Path(APP).read_text(encoding="utf-8")
        usadas = set(re.findall(r'"(mot\.[a-z_]+)"', js))
        with open(os.path.join(common.I18N, "en.json"), encoding="utf-8") as fh:
            en = json.load(fh)
        self.assertTrue(usadas)
        self.assertEqual(sorted(usadas - set(en)), [])


if __name__ == "__main__":
    unittest.main()
