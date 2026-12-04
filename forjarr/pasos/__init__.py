"""Pasos del perfil: cada paso es un módulo pequeño con su ficha y sus funciones, y la conversión los recorre por etapas.

Un archivo de esta carpeta declara PASOS (lista de fichas) y, opcionalmente, RECETAS. Cada ficha:

    {"id": "audio_anadir", "grupo": "audio", "repetible": True,
     "opciones": [["idioma", "idi", "es"], ["a", "sel", ["ac3", "aac"]], ...],   # tipos: sel num txt idi fmt bool
     "video": f, "pistas": f, "regla": f, "anadir": f, "final": f}              # etapas (todas opcionales)

Etapas, en este orden y, dentro de cada una, en el orden de los pasos del perfil:
    video(x, ctx)          -> [filtros de vídeo]
    pistas(audios, x, ctx) -> audios (quitar, quedarse con una por idioma, ordenar…)
    regla(x, s, ctx)       -> regla de conversión para la pista s, o None (gana la primera que responde)
    anadir(x, ctx)         -> [{"de": pista, "regla": {...}, "titulo": "..."}] pistas nuevas
    final(x, ctx)          -> [opciones de ffmpeg] al final del comando
ctx: {"perfil", "todos" (pistas de audio del original), "audios" (las que quedan), "salen" [(formato, idioma, canales)]}

Los textos van en i18n (paso.<id>, paso.<id>_ayuda, paso.o_<opción>, paso.v_<valor>).
"""
from . import audio, otros, video

MODULOS = (audio, video, otros)
ETAPAS = ("video", "pistas", "regla", "anadir", "final")


def todos():
    """{id: ficha} en el orden en que se ofrecen."""
    return {f["id"]: f for m in MODULOS for f in m.PASOS}


def recetas():
    return {k: v for m in MODULOS for k, v in getattr(m, "RECETAS", {}).items()}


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
    return {"pasos": [{k: v for k, v in f.items() if k not in ETAPAS} for f in todos().values()], "recetas": recetas()}
