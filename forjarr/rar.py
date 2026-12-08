"""Películas y capítulos que llegan en .rar (una parte o «nombre.partN.rar»): se descomprimen en su carpeta con unar
(libre, abre RAR5 y volúmenes). Se saca a una carpeta oculta («.forjarr-rar-…», que el escaneo no mira) y solo el vídeo
pasa al sitio final cuando todo ha ido bien: nunca queda un vídeo a medias con su nombre de verdad."""
import os
import re
import shutil
import subprocess

from .common import VIDEO_EXT

PARTE = re.compile(r"^(?P<base>.+?)\.part(?P<n>\d+)\.rar$", re.I)
VIEJO = re.compile(r"^(?P<base>.+?)\.r(?P<n>\d\d)$", re.I)         # estilo antiguo: nombre.rar + nombre.r00, .r01…
fallidos = {}                                                       # primer volumen -> mtime con el que falló


def juegos(nombres):
    """{primer volumen: [todos sus volúmenes]} de una lista de nombres de archivo de una misma carpeta."""
    g = {}
    for f in nombres:
        m = PARTE.match(f)
        if m:
            g.setdefault(("p", m["base"]), []).append((int(m["n"]), f))
        elif f.lower().endswith(".rar"):
            g.setdefault(("v", f[:-4]), []).append((-1, f))
        elif VIEJO.match(f):
            g.setdefault(("v", VIEJO.match(f)["base"]), []).append((int(VIEJO.match(f)["n"]), f))
    out = {}
    for (tipo, _), vols in g.items():
        vols.sort()
        primero = vols[0][1]
        if tipo == "p" and vols[0][0] != 1:
            continue                       # falta la parte 1: aún no se puede empezar
        if tipo == "v" and not primero.lower().endswith(".rar"):
            continue                       # .r00 sueltos sin su .rar
        out[primero] = [f for _, f in vols]
    return out


def completo(primero):
    """lsar -t lee todos los volúmenes y comprueba las sumas: falla si falta una parte o alguna está a medias."""
    try:
        return subprocess.run(["lsar", "-t", primero], capture_output=True, timeout=3600).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def descomprimir(carpeta, primero, vols, borrar=True, log=print):
    """Devuelve las rutas de los vídeos sacados ([] si no había o falló; el .rar se queda tal cual si falla)."""
    ruta = os.path.join(carpeta, primero)
    clave = os.path.getmtime(ruta)
    if fallidos.get(ruta) == clave or not completo(ruta):
        fallidos[ruta] = clave
        return []
    tmp = os.path.join(carpeta, ".forjarr-rar-" + re.sub(r"\W+", "_", primero)[:60])
    shutil.rmtree(tmp, ignore_errors=True)
    try:
        r = subprocess.run(["unar", "-q", "-f", "-D", "-o", tmp, ruta], capture_output=True, text=True, timeout=6 * 3600)
        if r.returncode != 0:
            raise RuntimeError((r.stderr or r.stdout or "unar").strip()[-200:])
        videos = []
        for raiz, _, fichs in os.walk(tmp):
            for f in fichs:
                if os.path.splitext(f)[1].lower() in VIDEO_EXT and "sample" not in f.lower():
                    destino = os.path.join(carpeta, f)
                    if os.path.exists(destino):
                        raise RuntimeError(f"ya existe {f}")
                    videos.append((os.path.join(raiz, f), destino))
        if not videos:
            raise RuntimeError("no trae ningún vídeo")
        for a, b in videos:
            os.replace(a, b)
    except Exception as e:
        fallidos[ruta] = clave
        log(f"rar {primero}: {e}")
        return []
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if borrar:
        for v in vols:
            try:
                os.remove(os.path.join(carpeta, v))
            except OSError as e:
                log(f"rar {v}: {e}")
    return [b for _, b in videos]
