"""Etiquetas de estadísticas viejas en MKV ya convertidos (BPS, NUMBER_OF_BYTES… que puso mkvmerge al original).
Emby y Jellyfin se fían de ellas: enseñan el bitrate de antes y recodifican de más a quien tiene límite. Se borran con
mkvpropedit, que solo reescribe la cabecera (ni recodifica ni mueve pistas, menos de un segundo por archivo)."""
import shutil
import subprocess

from .encoders import ESTADISTICAS


def disponible():
    return bool(shutil.which("mkvpropedit"))


def viejas(info):
    """¿Alguna pista lleva estadísticas? info = salida de encoders.probe()."""
    return any(ESTADISTICAS.match(k) for s in info.get("streams") or [] for k in (s.get("tags") or {}))


def huella(info):
    """Lo que no puede cambiar al tocar la cabecera: pistas (tipo, códec) y duración al segundo."""
    return ([(s.get("codec_type"), s.get("codec_name")) for s in info.get("streams") or []],
            round(float((info.get("format") or {}).get("duration") or 0)))


def borrar(ruta):
    r = subprocess.run(["mkvpropedit", "--quiet", ruta, "--delete-track-statistics-tags"],
                       capture_output=True, text=True, timeout=600)
    if r.returncode not in (0, 1):                 # 1 = avisos (p. ej. etiqueta ya ausente): no es fallo
        raise RuntimeError((r.stderr or r.stdout or "mkvpropedit").strip()[-200:])
