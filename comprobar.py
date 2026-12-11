"""Todas las comprobaciones de Forjarr en un solo comando (las mismas que hace GitHub antes de publicar la imagen).

    python comprobar.py
"""
import shutil
import subprocess
import sys

PASOS = [
    ("Revisor de código (ruff)", [sys.executable, "-m", "ruff", "check", "forjarr", "tests", "herramientas", "comprobar.py"]),
    ("Pruebas", [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"]),
    ("Índice de módulos al día", [sys.executable, "herramientas/indice_modulos.py", "--mirar"]),
    ("Compila todo el Python", [sys.executable, "-m", "compileall", "-q", "forjarr"]),
]
if shutil.which("node"):
    PASOS.append(("Sintaxis de la web", ["node", "--check", "forjarr/web/app.js"]))
if shutil.which("npx"):   # lo mismo que GitHub: variables sin definir, código muerto… (la primera vez descarga ESLint)
    PASOS.append(("Revisor de la web (ESLint)", [shutil.which("npx"), "--yes", "eslint@9", "forjarr/web/app.js", "forjarr/web/sw.js"]))

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
mal = 0
for nombre, cmd in PASOS:
    r = subprocess.run(cmd, capture_output=True, text=True)
    print(("✔ " if r.returncode == 0 else "✘ ") + nombre)
    if r.returncode:
        mal += 1
        print((r.stdout + r.stderr).strip()[-3000:])
sys.exit(1 if mal else 0)
