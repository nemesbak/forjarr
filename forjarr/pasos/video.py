"""Pasos de vídeo: filtros que se añaden a la cadena de ffmpeg."""

VERSION = "1.0.0"
RUIDO = {"suave": "hqdn3d=1.5:1.5:4:4", "medio": "hqdn3d=3:2.5:6:5", "fuerte": "hqdn3d=5:4:8:7"}


def _desentrelazar(x, ctx):
    return ["bwdif=mode=send_frame:parity=auto:deint=interlaced"]      # solo toca los fotogramas entrelazados


def _ruido(x, ctx):
    return [RUIDO.get(x.get("nivel") or "suave", RUIDO["suave"])]


def _fps(x, ctx):
    n = float(x.get("fps") or 0)
    return [f"fps=fps='min(source_fps,{n:g})'"] if n > 0 else []


def _filtro(x, ctx):
    v = (x.get("valor") or "").strip()
    return [v] if v else []


PASOS = [
    {"id": "desentrelazar", "grupo": "video", "opciones": [], "video": _desentrelazar},
    {"id": "ruido", "grupo": "video", "opciones": [["nivel", "sel", ["suave", "medio", "fuerte"]]], "video": _ruido},
    {"id": "fps_max", "grupo": "video", "opciones": [["fps", "num", 30]], "video": _fps},
    {"id": "filtro", "grupo": "video", "repetible": True, "avanzado": True, "opciones": [["valor", "txt", ""]], "video": _filtro},
]
