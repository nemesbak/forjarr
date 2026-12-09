"""Level HEVC exagerado en archivos ya hechos: AMF (y conversores viejos) escribían 5.2 hasta en 1080p y teles Android con
decodificador hasta 5.1 rechazan el archivo. Se reescribe solo la etiqueta (remux con hevc_metadata, sin recodificar),
se comprueba que pistas y duración siguen iguales y se cambia el archivo de golpe."""
import os
import shutil
import subprocess

from . import encoders
from .common import ffmpeg_bin
from .estadisticas import huella

# Máximo bitrate (kbps, tier Main) de cada level: si el archivo lo supera se sube de level
KBPS = {123: 20000, 126: 20000, 150: 25000, 153: 40000, 156: 60000, 180: 60000, 183: 120000, 186: 240000}
ORDEN = [n for *_, n in encoders.NIVELES_HEVC]


def _video(info):
    return next(((i, s) for i, s in enumerate(info.get("streams") or []) if s.get("codec_type") == "video"
                 and not (s.get("disposition") or {}).get("attached_pic")), (None, {}))


def justo(info):
    """El level que le corresponde por imagen, ritmo y bitrate."""
    _, v = _video(info)
    n = encoders.nivel_hevc(v.get("width"), v.get("height"), encoders._fps(v))
    kbps = int((info.get("format") or {}).get("bit_rate") or 0) // 1000
    while kbps > KBPS.get(n, 10 ** 9) and n != ORDEN[-1]:
        n = ORDEN[ORDEN.index(n) + 1]
    return n


def sobra(info):
    """Level que habría que poner, o None si el archivo ya está bien (o no es un caso seguro de tocar)."""
    i, v = _video(info)
    if v.get("codec_name") != "hevc" or (v.get("height") or 0) > 1088 or (v.get("width") or 0) > 1920:
        return None
    if any(k in (d.get("side_data_type") or "") for k in ("DOVI", "Dolby") for d in v.get("side_data_list") or []):
        return None
    # no se baja de 5.1: es lo que aceptan las teles con problemas y deja margen a picos de bitrate y fotogramas de
    # referencia que la media del contenedor no ve (un 4.1 demasiado justo puede dar tirones en decodificadores estrictos)
    n = max(justo(info), 153, key=ORDEN.index)
    return n if int(v.get("level") or 0) > n else None


def arreglar(ruta, info, n):
    """Remux con el level nuevo junto al original; solo si cuadra se sustituye (mismo disco: rename atómico)."""
    i, _ = _video(info)
    tmp = ruta + ".forjarr-nivel.part"
    try:
        r = subprocess.run([ffmpeg_bin("ffmpeg"), "-v", "error", "-nostdin", "-y", "-i", ruta, "-map", "0", "-c", "copy",
                            "-map_metadata", "0", "-map_chapters", "0", f"-bsf:{i}", f"hevc_metadata=level={n}",
                            "-f", "matroska", tmp], capture_output=True, text=True, timeout=3600)
        if r.returncode:
            raise RuntimeError((r.stderr or "ffmpeg").strip()[-200:])
        nuevo = encoders.probe(tmp)
        if huella(nuevo) != huella(info) or int(_video(nuevo)[1].get("level") or 0) != n:
            raise RuntimeError("tras el remux no cuadra")
        st = os.stat(ruta)
        shutil.copymode(ruta, tmp)
        if hasattr(os, "chown"):                       # Windows no tiene dueños: solo en Linux
            try:
                os.chown(tmp, st.st_uid, st.st_gid)
            except OSError:
                pass
        os.replace(tmp, ruta)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
