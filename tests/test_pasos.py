"""Los pasos del perfil: catálogo para la web y comandos de ffmpeg congelados (si cambia uno sin querer, falla).
Para aceptar un cambio buscado: python -m tests.test_pasos --guardar"""
import pathlib
import json
import os
import sys
import unittest

from forjarr import encoders as e
from forjarr import pasos

AQUI = os.path.dirname(__file__)
FIJOS = os.path.join(AQUI, "datos", "comandos.json")
TIPOS = {"sel", "num", "txt", "idi", "fmt", "sfmt", "bool"}


def generar():
    viejo, e.ffmpeg_bin = e.ffmpeg_bin, lambda: "ffmpeg"
    try:
        A = lambda i, c, ch, l, **k: dict({"index": i, "codec_type": "audio", "codec_name": c, "channels": ch, "tags": {"language": l}}, **k)
        P = {"streams": [{"index": 0, "codec_type": "video", "codec_name": "h264", "width": 1920, "height": 1080, "pix_fmt": "yuv420p"},
                         A(1, "truehd", 8, "spa"), A(2, "ac3", 6, "spa"), A(3, "dts", 8, "eng", profile="DTS-HD MA"), A(4, "aac", 2, "jpn"),
                         {"index": 5, "codec_type": "subtitle", "codec_name": "subrip", "tags": {"language": "spa"}}], "format": {"duration": "100", "size": "1000", "bit_rate": "8000000"}}
        X = lambda **k: dict(k, on=True)
        casos = {
         "nada": [], "video": [X(id="desentrelazar"), X(id="ruido", nivel="medio"), X(id="fps_max", fps=30), X(id="filtro", valor="scale=1280:-2")],
         "otros": [X(id="sin_titulo"), X(id="ffmpeg", valor="-metadata comment=hola")],
         "quitar_viejo": [X(id="audio_quitar", codecs="truehd, dts")],
         "quitar": [X(id="audio_quitar", formatos=["truehd"])],
         "uno_orden": [X(id="audio_uno_por_idioma"), X(id="audio_ordenar", idioma="en")],
         "orden_y_defecto": [X(id="audio_ordenar", idioma="en"), X(id="idioma_defecto", idioma="ja")],
         "convertir": [X(id="audio_convertir", formatos=["truehd", "dts-hd"], a="eac3"), X(id="audio_convertir", de="", a="aac", canales="2")],
         "convertir_viejo": [X(id="audio_convertir", de="dts", a="nucleo")],
         "anadir": [X(id="audio_anadir", idioma="es", criterio="mejor", formatos=[], a="ac3", canales="6", si_falta=True),
                    X(id="audio_anadir", idioma="en", criterio="mejor", formatos=[], a="aac", canales="2", volumen="nocturno", si_falta=False)],
         "anadir_viejo": [X(id="audio_anadir", de="eng", a="ac3", canales="6")],
         "estereo": [X(id="estereo", kbps=160)],
        }
        out = {}
        for k, ex in casos.items():
            for cont in ("mkv", "mp4"):
                pf = {"codec": "hevc", "bits10": True, "contenedor": cont, "audio": "copiar", "extras": ex}
                out[k + "/" + cont] = e.comando("in.mkv", "out." + cont, P, "hevc", "cpu", pf, "pipe:1")
        return out
    finally:
        e.ffmpeg_bin = viejo


class TestPasos(unittest.TestCase):
    def test_comandos_iguales(self):
        fijos = json.loads(pathlib.Path(FIJOS).read_text(encoding="utf-8"))
        for k, v in generar().items():
            with self.subTest(k):
                self.assertEqual(json.loads(json.dumps(v)), fijos[k])

    def test_catalogo(self):
        es = json.loads(pathlib.Path(AQUI, "..", "forjarr", "i18n", "es.json").read_text(encoding="utf-8"))
        c = pasos.catalogo()
        for f in c["pasos"]:
            self.assertIn(f["grupo"], ("audio", "subs", "video", "otros"))
            self.assertIn("paso." + f["id"], es)
            self.assertIn("paso." + f["id"] + "_ayuda", es)
            for k, tp, _ in f["opciones"]:
                self.assertIn(tp, TIPOS)
                self.assertIn("paso.o_" + k, es)
            json.dumps(f)            # sin funciones dentro: la web lo recibe tal cual
        ids = {f["id"] for f in c["pasos"]}
        for k, r in c["recetas"].items():
            self.assertIn(r["id"], ids)
            self.assertIn("receta." + k, es)

    def test_paso_desconocido_se_ignora(self):
        self.assertEqual(e.filtros_extra({"extras": [{"id": "no_existe", "on": True}]}), [])


if __name__ == "__main__":
    if "--guardar" in sys.argv:
        pathlib.Path(FIJOS).write_text(json.dumps(generar(), ensure_ascii=False, indent=0), encoding="utf-8")
        print("guardado", FIJOS)
    else:
        unittest.main()
