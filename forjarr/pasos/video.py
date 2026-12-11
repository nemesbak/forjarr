"""Pasos de vídeo: filtros que se añaden a la cadena de ffmpeg."""
from .. import encoders as E

VERSION = "1.2.0"
RUIDO = {"suave": "hqdn3d=1.5:1.5:4:4", "medio": "hqdn3d=3:2.5:6:5", "fuerte": "hqdn3d=5:4:8:7"}


def _desentrelazar(x, ctx):
    return ["bwdif=mode=send_frame:parity=auto:deint=interlaced"]      # solo toca los fotogramas entrelazados


def _ruido(x, ctx):
    return [RUIDO.get(x.get("nivel") or "suave", RUIDO["suave"])]


def _fps(x, ctx):
    n = float(x.get("fps") or 0)
    return [f"fps=fps='min(source_fps,{n:g})'"] if n > 0 else []


def _recortar(x, ctx):
    return [ctx["perfil"].get("_recorte") or ""]   # medido por el nodo antes de convertir (E.detectar_bandas)


def _sdr(x, ctx):
    return [E.tonemap(x.get("metodo"))] if (ctx.get("info") or {}).get("hdr") else []


def _fps_fijo(x, ctx):
    n = float(x.get("fps") or 0)
    return [f"fps={n:g}"] if n > 0 else []


def _encajar(x, ctx):
    inf = ctx.get("info") or {}
    w, h = inf.get("width") or 0, inf.get("height") or 0
    rc = ctx["perfil"].get("_recorte") if E.paso_activo(ctx["perfil"], "recortar") else ""
    if rc:                                  # después de quitar las bandas negras, la proporción es la del recorte
        w, h = (int(v) for v in rc[5:].split(":")[:2])
    return [E.encajar(w, h, x.get("aspecto"), x.get("modo"))[0]]


def _filtro(x, ctx):
    v = (x.get("valor") or "").strip()
    return [v] if v else []


PASOS = [
    {"id": "recortar", "grupo": "video", "opciones": [], "video": _recortar},
    {"id": "sdr", "grupo": "video", "opciones": [["metodo", "sel", list(E.TONOS)]], "video": _sdr},
    {"id": "desentrelazar", "grupo": "video", "opciones": [], "video": _desentrelazar},
    {"id": "ruido", "grupo": "video", "opciones": [["nivel", "sel", ["suave", "medio", "fuerte"]]], "video": _ruido},
    {"id": "fps_max", "grupo": "video", "opciones": [["fps", "num", 30]], "video": _fps},
    {"id": "fps_fijo", "grupo": "video", "opciones": [["fps", "num", 25]], "video": _fps_fijo},
    {"id": "encajar", "grupo": "video", "opciones": [["aspecto", "sel", list(E.ASPECTOS)], ["modo", "sel", ["bandas", "recortar"]]], "video": _encajar},
    {"id": "filtro", "grupo": "video", "repetible": True, "avanzado": True, "opciones": [["valor", "txt", ""]], "video": _filtro},
]
