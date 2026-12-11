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


def arreglar(ruta, info, n=None, intercalar=False):
    """Remux (level nuevo y/o audio intercalado) junto al original; solo si cuadra se sustituye (mismo disco: rename
    atómico). intercalar: el archivo se abre dos veces (vídeo de una entrada, lo demás de otra) para que el muxer
    reparta el audio a lo largo del archivo."""
    i, _ = _video(info)
    tmp = ruta + ".forjarr-nivel.part"
    if intercalar:      # salida: primero los vídeos de la entrada 0, luego todo lo demás de la 1 (mismo orden que antes)
        vids = [s["index"] for s in info.get("streams") or [] if s.get("codec_type") == "video"]
        mapa = ["-i", ruta, "-map", "0:v", "-map", "1", "-map", "-1:v", "-map_metadata", "1", "-map_chapters", "1",
                "-max_interleave_delta", "0"]
        k = vids.index(i)
    else:
        mapa, k = ["-map", "0", "-map_metadata", "0", "-map_chapters", "0"], i
    bsf = [f"-bsf:{k}", f"hevc_metadata=level={n}"] if n else []
    try:
        r = subprocess.run([ffmpeg_bin("ffmpeg"), "-v", "error", "-nostdin", "-y", "-i", ruta] + mapa + ["-c", "copy"] + bsf
                           + ["-f", "matroska", tmp], capture_output=True, text=True, timeout=3600)
        if r.returncode:
            raise RuntimeError((r.stderr or "ffmpeg").strip()[-200:])
        nuevo = encoders.probe(tmp)
        hn, hi = huella(nuevo), huella(info)
        if intercalar:      # mismas pistas y duración aunque los vídeos pasen delante
            iguales = sorted(hn[0], key=str) == sorted(hi[0], key=str) and hn[1] == hi[1]
        else:
            iguales = hn == hi
        if not iguales or (n and int(_video(nuevo)[1].get("level") or 0) != n):
            raise RuntimeError("tras el remux no cuadra")
        if intercalar and encoders.desintercalado(tmp) > encoders.INTERCALADO_MB:
            raise RuntimeError("sigue sin intercalar")
        st = os.stat(ruta)
        shutil.copymode(ruta, tmp)
        if hasattr(os, "chown"):                       # Windows no tiene dueños: solo en Linux
            try:
                os.chown(tmp, st.st_uid, st.st_gid)
            except OSError:
                pass  # mejor esfuerzo: si no se puede, se sigue sin ello
        os.replace(tmp, ruta)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
