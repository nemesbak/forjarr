"""Genera modulos/indice.json con la versión y la firma de cada módulo de pasos (forjarr/pasos/*.py).
Los servidores lo leen una vez al día y se instalan solos lo que tenga versión mayor.
    python herramientas/indice_modulos.py           # lo escribe
    python herramientas/indice_modulos.py --mirar   # falla si no está al día (lo usa comprobar.py)"""
import pathlib
import hashlib
import json
import os
import re
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASOS = os.path.join(RAIZ, "forjarr", "pasos")
SALIDA = os.path.join(RAIZ, "modulos", "indice.json")
URL = "https://raw.githubusercontent.com/nemesbak/forjarr/main/forjarr/pasos/{}"


def indice():
    out = []
    for f in sorted(os.listdir(PASOS)):
        if not f.endswith(".py") or f.startswith("_"):
            continue
        datos = pathlib.Path(PASOS, f).read_bytes().replace(b"\r\n", b"\n")
        v = re.search(rb'^VERSION = "([\d.]+)"', datos, re.M)
        a = re.search(rb"^API = (\d+)", datos, re.M)
        out.append({"id": f[:-3], "version": v.group(1).decode() if v else "0", "api": int(a.group(1)) if a else 1,
                    "sha256": hashlib.sha256(datos).hexdigest(), "url": URL.format(f)})
    return out


if __name__ == "__main__":
    nuevo = json.dumps(indice(), indent=1) + "\n"
    if "--mirar" in sys.argv:
        viejo = pathlib.Path(SALIDA).read_text(encoding="utf-8") if os.path.exists(SALIDA) else ""
        if viejo != nuevo:
            sys.exit("modulos/indice.json no está al día: python herramientas/indice_modulos.py "
                     "(y si cambiaste un módulo, súbele la VERSION)")
    else:
        pathlib.Path(SALIDA).write_text(nuevo, encoding="utf-8", newline="\n")
        print("escrito", SALIDA)
