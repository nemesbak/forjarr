"""Forjarr — piezas compartidas por el servidor y los nodos."""
import contextlib
import json
import os
import re
import sys
import time

VERSION = "1.3.1"
AQUI = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(AQUI, "web")
I18N = os.path.join(AQUI, "i18n")
HTTP_PORT = int(os.environ.get("FORJARR_PORT", "8108"))
DISCOVERY_PORT = int(os.environ.get("FORJARR_DISCOVERY_PORT", "8109"))
ES_WINDOWS = sys.platform.startswith("win")
_huella = None


# + todos los .py de forjarr/pasos (los pasos del perfil también se ejecutan en los nodos)
NODO_PY = ("__init__.py", "__main__.py", "common.py", "discovery.py", "encoders.py", "node.py", "veredicto.py")


def huella():
    """Firma del código (.py del paquete, sin fijarse en los saltos de línea): si la del nodo no es la del
    servidor, el nodo tiene otra versión y se actualiza solo desde el propio servidor. Cuentan también los módulos de
    pasos instalados aparte (en el servidor, en la configuración; en el nodo, en pasos/extra)."""
    global _huella
    if _huella is None:
        import hashlib
        fich = {}
        for raiz, dirs, fichs in os.walk(AQUI):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            sub = os.path.relpath(raiz, AQUI).replace(os.sep, "/")
            for f in fichs:
                if (sub == "." and f in NODO_PY) or (sub in ("pasos", "pasos/extra") and f.endswith(".py")):
                    fich[(f if sub == "." else sub + "/" + f)] = os.path.join(raiz, f)
        ext = os.path.join(config_dir(), "pasos")
        if os.path.isdir(ext) and not os.path.isdir(os.path.join(AQUI, "pasos", "extra")):
            for f in os.listdir(ext):
                if f.endswith(".py") and not f.startswith((".", "_")):
                    fich["pasos/extra/" + f] = os.path.join(ext, f)
        h = hashlib.sha1(usedforsecurity=False)   # huella de versión, no seguridad
        for rel in sorted(fich):
            h.update(rel.encode() + b"\0" + leer(fich[rel], True).replace(b"\r\n", b"\n"))
        _huella = h.hexdigest()[:10]
    return _huella

if ES_WINDOWS:          # la consola de Windows (cp1252) revienta con «→», emojis, etc.
    for _s in (sys.stdout, sys.stderr):
        with contextlib.suppress(AttributeError, ValueError):  # mejor esfuerzo: si no se puede, se sigue sin ello
            _s.reconfigure(encoding="utf-8", errors="replace")

    # Todo en segundo plano: en Windows cada ffmpeg/ffprobe/nvidia-smi abriría su propia ventana de consola.
    # Se añade CREATE_NO_WINDOW a cualquier proceso que lance Forjarr (también subprocess.run, que usa Popen).
    import subprocess as _sp
    _NO_VENTANA = 0x08000000
    _popen_init = _sp.Popen.__init__

    def _popen_sin_ventana(self, *a, **kw):
        kw["creationflags"] = kw.get("creationflags", 0) | _NO_VENTANA
        return _popen_init(self, *a, **kw)

    _sp.Popen.__init__ = _popen_sin_ventana

VIDEO_EXT = {".mkv", ".mp4", ".m4v", ".avi", ".mov", ".ts", ".m2ts", ".wmv", ".mpg", ".mpeg", ".webm", ".flv"}

_dic = {}


def idioma():
    return (os.environ.get("FORJARR_LANG") or "es")[:2].lower()


def leer(ruta, binario=False):
    """Lee un archivo entero y lo cierra (texto UTF-8 o bytes)."""
    with open(ruta, "rb" if binario else "r", **({} if binario else {"encoding": "utf-8", "errors": "replace"})) as f:
        return f.read()


def dentro(base, *partes):
    """Une rutas y comprueba que el resultado sigue dentro de base (nada de «..» ni rutas absolutas colándose)."""
    base = os.path.realpath(base)
    r = os.path.realpath(os.path.join(base, *partes))
    if r != base and not r.startswith(base + os.sep):
        raise ValueError(f"ruta fuera de {base}")
    return r


def idiomas():
    """Los idiomas de la web: un archivo i18n/<código>.json cada uno. Para añadir uno basta con soltar el archivo
    (con la clave «idioma.nombre»); no hay que tocar código."""
    r = []
    for f in sorted(os.listdir(I18N)):
        if f.endswith(".json") and f != "index.json":
            try:
                with open(os.path.join(I18N, f), encoding="utf-8") as fh:
                    r.append({"codigo": f[:-5], "nombre": json.load(fh).get("idioma.nombre") or f[:-5].upper()})
            except (OSError, ValueError):
                continue
    return r


def t(clave, lang=None, **kw):
    """Texto traducido (i18n/<lang>.json, clave «a.b.c»). Si falta, castellano; si falta también, la clave."""
    lang = lang or idioma()
    for l in (lang, "es"):
        if l not in _dic:
            try:
                with open(os.path.join(I18N, f"{l}.json"), encoding="utf-8") as f:
                    _dic[l] = json.load(f)
            except OSError:
                _dic[l] = {}
        v = _dic[l].get(clave)
        if v:
            try:
                return v.format(**kw)
            except (KeyError, IndexError):
                return v
    return clave


def log(*a):
    linea = " ".join([time.strftime("%Y-%m-%d %H:%M:%S")] + [str(x) for x in a])
    if sys.stdout is None:            # pythonw (Windows, sin ventana): al archivo
        try:
            f = os.path.join(config_dir(), "forjarr.log")
            if os.path.exists(f) and os.path.getsize(f) > 5e6:
                os.replace(f, f + ".1")
            with open(f, "a", encoding="utf-8") as fh:
                fh.write(linea + "\n")
        except OSError:
            pass  # mejor esfuerzo: si no se puede, se sigue sin ello
        return
    print(linea, flush=True)


def gb(b):
    return f"{(b or 0) / 1e9:.2f} GB"


def limpio(s, n=40):
    return re.sub(r"[^A-Za-z0-9_.-]", "", str(s or ""))[:n]


def config_dir():
    d = os.environ.get("FORJARR_CONFIG")
    if not d:
        if os.path.isdir("/config"):
            d = "/config"
        elif ES_WINDOWS:
            d = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "Forjarr")
        else:
            d = os.path.expanduser("~/.config/forjarr")
    os.makedirs(d, exist_ok=True)
    return d


# La imagen Docker lleva dos ffmpeg: el nuevo (en el PATH) y uno antiguo en FFMPEG_ANTIGUO para gráficas con drivers que
# el nuevo ya no admite. encoders.detectar() prueba los dos al arrancar y elige con usar_ffmpeg().
FFMPEG_ANTIGUO = "/opt/ff8"
_ff = {"dir": None}


def usar_ffmpeg(carpeta):
    _ff["dir"] = carpeta


def ffmpeg_bin(nombre="ffmpeg"):
    """FFMPEG / FFPROBE en el entorno; si no, el elegido al arrancar; si no, el del PATH."""
    return os.environ.get(nombre.upper()) or (os.path.join(_ff["dir"], nombre) if _ff["dir"] else nombre)
