"""Otros pasos: título del archivo y opciones de ffmpeg a mano."""
import shlex

VERSION = "1.0.0"


def _sin_titulo(x, ctx):
    return ["-metadata", "title="]


def _ffmpeg(x, ctx):
    try:
        return shlex.split(x.get("valor") or "")
    except ValueError:
        return []


PASOS = [
    {"id": "sin_titulo", "grupo": "otros", "opciones": [], "final": _sin_titulo},
    {"id": "ffmpeg", "grupo": "otros", "repetible": True, "avanzado": True, "opciones": [["valor", "txt", ""]], "final": _ffmpeg},
]
