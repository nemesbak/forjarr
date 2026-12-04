"""Pasos de subtítulos: quitar por formato, idioma primero y principal (con preferencia por los forzados)."""
from .. import encoders as E

VERSION = "1.0.0"
# nombre corto -> códecs de ffprobe
FORMATOS = {"srt": {"subrip"}, "ass": {"ass", "ssa"}, "pgs": {"hdmv_pgs_subtitle"}, "vobsub": {"dvd_subtitle"},
            "vtt": {"webvtt"}, "mov_text": {"mov_text"}}


def formato(s):
    c = s.get("codec_name") or ""
    return next((k for k, v in FORMATOS.items() if c in v), c)


def forzado(s):
    t = ((s.get("tags") or {}).get("title") or "").lower()
    return bool((s.get("disposition") or {}).get("forced")) or "forz" in t or "forced" in t


def _quitar(subs, x, ctx):
    fs = set(x.get("formatos") or [])
    return [s for s in subs if formato(s) not in fs]


def _sin_forzados(subs, x, ctx):
    return [s for s in subs if not forzado(s)]


def _ordenar(subs, x, ctx):
    quiere = E.idiomas(x.get("idioma") or "es")
    pref = x.get("forzados", True)
    return sorted(subs, key=lambda s: (0 if E._lang(s) in quiere else 1, 0 if forzado(s) == pref else 1))


def _ordenar_final(x, ctx):
    """El primero tras ordenar queda como principal (si es del idioma), el resto no."""
    subs = ctx.get("subs") or []
    if not subs:
        return []
    k = 0 if E._lang(subs[0]) in E.idiomas(x.get("idioma") or "es") else -1
    return [y for i in range(len(subs)) for y in (f"-disposition:s:{i}", ("default+forced" if forzado(subs[i]) else "default") if i == k else "0")]


def _ninguno_principal(x, ctx):
    return [y for i in range(len(ctx.get("subs") or [])) for y in (f"-disposition:s:{i}", "0")]


PASOS = [
    {"id": "subs_ordenar", "grupo": "subs", "opciones": [["idioma", "idi", "es"], ["forzados", "bool", True]], "subs": _ordenar, "final": _ordenar_final},
    {"id": "subs_quitar", "grupo": "subs", "opciones": [["formatos", "sfmt", []]], "subs": _quitar},
    {"id": "subs_sin_forzados", "grupo": "subs", "opciones": [], "subs": _sin_forzados},
    {"id": "subs_ninguno", "grupo": "subs", "opciones": [], "final": _ninguno_principal},
]

RECETAS = {
    "subs_es": {"id": "subs_ordenar", "idioma": "es", "forzados": True},
    "subs_texto": {"id": "subs_quitar", "formatos": ["pgs", "vobsub"]},
}
