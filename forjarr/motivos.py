"""Motivos de fallo o de salto, legibles en el idioma de quien mira.

Los motivos se guardan en la base de datos tal cual salen (en castellano o el texto de ffmpeg): así la ficha conserva
el detalle. Esta tabla los convierte en una frase corta traducida. Es la única copia: el servidor la usa en eventos y
avisos, y la web la recibe en /api/sesion y la aplica en la cola y la ficha.

Cada entrada: (patrón, clave i18n, nombres de los grupos). Los patrones valen igual en Python y en JavaScript
(nada de (?P<..>) ni de banderas en línea); se comparan sin distinguir mayúsculas.
"""
import re

from .common import t

TABLA = [
    # veredictos (veredicto.py)
    (r"no compensa: iba a ~(\d+)%", "mot.ritmo", ["p"]),
    (r"prueba, ~(\d+)%", "mot.prueba_grande", ["p"]),
    (r"prueba,? (?:con )?VMAF ([\d.]+)", "mot.prueba_vmaf", ["v"]),
    (r"VMAF ([\d.]+) < ([\d.]+)", "mot.vmaf_bajo", ["v", "n"]),
    (r"no compensa \((\d+)%\)", "mot.grande", ["p"]),
    # comprobaciones del nodo y del servidor
    (r"duración distinta \((\d+) s vs (\d+) s\)", "mot.duracion", ["a", "b"]),
    (r"duración (\d+) s, se esperaban (\d+) s", "mot.duracion", ["a", "b"]),
    (r"pistas distintas", "mot.pistas", []),
    (r"fotogramas (\d+) vs (\d+)", "mot.fotogramas", ["a", "b"]),
    (r"audio sin intercalar", "mot.intercalar", []),
    (r"no se descodifica bien", "mot.descodifica", []),
    (r"ffmpeg colgado", "mot.colgado", []),
    (r"atascado (\d+) min en (\d+) %", "mot.atascado", ["m", "p"]),
    (r"entrega incompleta|descarga incompleta", "mot.entrega", []),
    (r"^subida: ", "mot.subida", []),
    (r"cedido a otro equipo", "mot.cedido", []),
    (r"Dolby Vision en AV1", "mot.dv_av1", []),
    (r"ya no existe|ya no está", "mot.no_existe", []),
    (r"^(?:metadatos|Dolby Vision|HDR10\+): ", "mot.metadatos", []),
    # errores de ffmpeg y del sistema
    (r"Invalid data found when processing input", "mot.datos_rotos", []),
    (r"timed out after (\d+) seconds", "mot.tarde", ["s"]),
    (r"No space left on device", "mot.sin_espacio", []),
    (r"Permission denied", "mot.permiso", []),
    (r"No such file", "mot.no_existe", []),
    (r"out of memory|Cannot allocate memory", "mot.memoria", []),
    (r"Conversion failed|returned non-zero exit status|Task finished with error", "mot.ffmpeg", []),
]
_RE = [(re.compile(p, re.I), k, n) for p, k, n in TABLA]
_MOTOR = re.compile(r"^(nvenc|amf|qsv|vaapi|cpu): ")


def traducir(motivo, lang=None):
    """Frase corta en el idioma pedido; si ningún patrón encaja, el motivo tal cual."""
    m = str(motivo or "")
    mo = _MOTOR.match(m)
    quien = t("motor." + mo.group(1), lang) + ": " if mo else ""
    for rx, clave, nombres in _RE:
        x = rx.search(m)
        if x:
            kw = dict(zip(nombres, x.groups()))
            if "s" in kw:                       # segundos de ffmpeg → minutos
                kw = {"m": round(int(kw.pop("s")) / 60)}
            return quien + t(clave, lang, **kw)
    return m


_CORTE = [k for _, k, _ in TABLA].index("mot.datos_rotos")       # lo de antes lo escribe Forjarr en castellano
PROPIOS = {k for _, k, _ in TABLA[:_CORTE]}
CON_DETALLE = {"mot.descodifica", "mot.subida", "mot.metadatos"}


def para_evento(motivo, lang):
    """Para eventos y avisos, donde no hay ficha que mirar: solo se traducen los textos propios (en castellano);
    los de ffmpeg o del sistema ya vienen en inglés y con detalle. En castellano, tal cual."""
    m = str(motivo or "")
    if lang == "es":
        return m
    for rx, clave, _ in _RE:
        if rx.search(m):
            if clave not in PROPIOS:
                return m
            corto = traducir(m, lang)
            return f"{corto}: {m.split(': ', 1)[1]}" if clave in CON_DETALLE and ": " in m else corto
    return m


def para_web():
    """La tabla para la web: [patrón, clave, nombres]."""
    return [[p, k, n] for p, k, n in TABLA]
