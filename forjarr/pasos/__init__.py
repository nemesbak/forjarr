"""Pasos del perfil: cada paso es un módulo pequeño con su ficha y sus funciones, y la conversión los recorre por etapas.

Un archivo de esta carpeta declara PASOS (lista de fichas) y, opcionalmente, RECETAS. Cada ficha:

    {"id": "audio_anadir", "grupo": "audio", "repetible": True,
     "opciones": [["idioma", "idi", "es"], ["a", "sel", ["ac3", "aac"]], ...],   # tipos: sel num txt idi fmt bool
     "video": f, "pistas": f, "regla": f, "anadir": f, "final": f}              # etapas (todas opcionales)

Etapas, en este orden y, dentro de cada una, en el orden de los pasos del perfil:
    video(x, ctx)          -> [filtros de vídeo]
    pistas(audios, x, ctx) -> audios (quitar, quedarse con una por idioma, ordenar…)
    subs(subs, x, ctx)     -> subtítulos (quitar por formato, ordenar…)
    regla(x, s, ctx)       -> regla de conversión para la pista s, o None (gana la primera que responde)
    anadir(x, ctx)         -> [{"de": pista, "regla": {...}, "titulo": "..."}] pistas nuevas
    final(x, ctx)          -> [opciones de ffmpeg] al final del comando
    tras(x, ctx)           -> en el nodo, con el archivo ya convertido y antes de comprobarlo (p. ej. meter el HDR10+).
                              ctx: {"perfil", "src", "out", "log"}. Devuelve un texto para el registro; si lanza, la
                              conversión falla y el original se queda. No se llama para los trozos de un reparto en equipo.
    archivo(x, ctx)        -> en el servidor, antes de sustituir el original: archivos aparte (p. ej. .srt).
                              ctx: {"viejo", "nuevo", "perfil"}. Si falla, se apunta y la conversión sigue.
ctx: {"perfil", "subs" (los que quedan), "todos" (pistas de audio del original), "audios" (las que quedan), "salen" [(formato, idioma, canales)]}

Los textos van en i18n (paso.<id>, paso.<id>_ayuda, paso.o_<opción>, paso.v_<valor>).
"""
import importlib.util
import os

from . import audio, hdr10plus, otros, subtitulos, video

API = 1                     # versión de esta interfaz: un módulo que pida más no se carga
SERIE = (audio, subtitulos, video, hdr10plus, otros)
ETAPAS = ("video", "pistas", "subs", "regla", "anadir", "final", "tras", "archivo")
_cache = {}


def version(m):
    return tuple(int(x) for x in str(getattr(m, "VERSION", "0") or "0").split(".") if x.isdigit())


def carpetas():
    """Dónde hay módulos instalados aparte de los de serie: la de la configuración (servidor) y pasos/extra
    (la que reciben los nodos con el código del servidor)."""
    from ..common import config_dir
    return [os.path.join(os.path.dirname(__file__), "extra"), os.path.join(config_dir(), "pasos")]


def cargar_archivo(ruta, nombre=None):
    """Importa un módulo de pasos desde un archivo, como parte del paquete (sus «from .. import» funcionan)."""
    nombre = nombre or os.path.basename(ruta)[:-3]
    spec = importlib.util.spec_from_file_location(f"{__name__}._{nombre}", ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def modulos():
    """Los de serie, sustituidos por uno instalado con el mismo nombre si es de versión mayor, más los nuevos."""
    out = {m.__name__.rsplit(".", 1)[-1]: m for m in SERIE}
    for d in carpetas():
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if not f.endswith(".py") or f.startswith(("_", ".")):
                continue
            ruta, k = os.path.join(d, f), f[:-3]
            try:
                mt = os.path.getmtime(ruta)
                if _cache.get(ruta, (None,))[0] != mt:
                    _cache[ruta] = (mt, cargar_archivo(ruta, k))
                m = _cache[ruta][1]
                if getattr(m, "API", 1) <= API and (k not in out or version(m) > version(out[k])):
                    out[k] = m
            except Exception as e:
                from ..common import log
                log(f"módulo de pasos {f} con error: {e}")
    return out


MODULOS = SERIE


def todos():
    """{id: ficha} en el orden en que se ofrecen."""
    return {f["id"]: dict(f, modulo=k) for k, m in modulos().items() for f in m.PASOS}


def recetas():
    return {k: v for m in modulos().values() for k, v in getattr(m, "RECETAS", {}).items()}


def activos(perfil, etapa):
    """[(paso del perfil, función)] de una etapa, en el orden del perfil."""
    fichas = todos()
    out = []
    for x in perfil.get("extras") or []:
        if isinstance(x, dict) and x.get("on", True) and callable((fichas.get(x.get("id")) or {}).get(etapa)):
            out.append((x, fichas[x["id"]][etapa]))
    return out


def catalogo():
    """Lo que necesita la web para pintar el editor: fichas sin funciones, grupos y recetas."""
    return {"pasos": [{k: v for k, v in f.items() if k not in ETAPAS} for f in todos().values()], "recetas": recetas(),
            "modulos": [{"id": k, "version": ".".join(map(str, version(m))) or "0", "origen": "serie" if m in SERIE else "instalado"}
                        for k, m in modulos().items()]}
