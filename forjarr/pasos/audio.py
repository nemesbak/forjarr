"""Pasos de audio: quitar, elegir, ordenar, convertir y añadir pistas. Las reglas de formato están en encoders."""
import re

from .. import encoders as E

VERSION = "1.3.2"

VOL = ["", "normalizado", "nocturno"]
# para «solo si falta»: si se pide EAC3, un AC3 ya vale (lo reproduce todo lo que reproduce EAC3). Al revés no:
# quien pide AC3 suele tener un amplificador o un navegador que no entiende EAC3
IGUALES = {"eac3": {"ac3", "eac3"}}


def _quitar(audios, x, ctx):
    """Nunca deja el vídeo sin audio. «codecs» (texto) es de las reglas antiguas."""
    q = {c.strip().lower() for c in str(x.get("codecs") or "").split(",") if c.strip()}
    fs = set(x.get("formatos") or [])
    r = [s for s in audios if not (E._codec_audio(s) & q) and E.formato_audio(s) not in fs]
    return r or audios


def _uno_por_idioma(audios, x, ctx):
    return E.uno_por_idioma(audios)


def _ordenar(audios, x, ctx):
    return E.ordenar_audio(audios, x.get("idioma") or "es")


def _convertir(x, s, ctx):
    return x if E.coincide(x, s) else None


def _anadir(x, ctx):
    nuevo = x.get("formatos") or x.get("idioma") or x.get("criterio")
    src = E._elegir_audio(ctx["todos"], ctx["audios"], x if nuevo else (x.get("de") or "primera"))
    if src is None:
        return []
    a = x.get("a") or "aac"
    origen = src.get("channels") or 2
    if int(x.get("canales") or 0) > origen:     # nunca más canales que el original: un «5.1» sacado de un estéreo engaña
        x = dict(x, canales=str(origen))
    if x.get("si_falta", True) and x.get("criterio") is not None:     # «solo si no hay ya una así» (como Tdarr)
        ch = int(x.get("canales") or 0) or min(origen, E.AUDIO_MAX_CANALES.get(a, 8))
        if any(f in IGUALES.get(a, {a}) and (not x.get("idioma") or lg in E.idiomas(x["idioma"])) and c >= ch for f, lg, c in ctx["salen"]):
            return []
    return [{"de": src, "regla": x, "titulo": x.get("titulo") or E.nombre_audio(x, src)}]


def _estereo(x, ctx):
    a = ctx["audios"]
    if not a or (a[0].get("channels") or 2) <= 2:
        return []
    return [{"de": a[0], "regla": {"a": "aac", "canales": "2", "kbps": int(x.get("kbps") or 192), "forzar": True}, "titulo": "Estéreo"}]


def _disp(n, k):
    return [y for i in range(n) for y in (f"-disposition:a:{i}", "default" if i == k else "0")]


def _ordenar_final(x, ctx):
    """Tras «idioma primero», la primera pista es la principal (salvo que otro paso diga cuál)."""
    if any(y.get("id") == "idioma_defecto" and y.get("on", True) for y in ctx["perfil"].get("extras") or []):
        return []
    return _disp(len(ctx["audios"]), 0) if ctx["audios"] else []


def _defecto(x, ctx):
    quiere = E.idiomas(x.get("idioma") or "es")
    k = next((i for i, s in enumerate(ctx["audios"]) if E._lang(s) in quiere), None)
    return [] if k is None else _disp(len(ctx["audios"]), k)


# idioma deducido del título de la pista (como «Set Language From Title» de FileFlows): «Castellano», «English [VO]»…
_TITULO = [(re.compile(r, re.I), c) for r, c in (
    (r"(?<![a-z])(castellano|espa[nñ]ol|spanish|latino|esp|spa)(?![a-z])", "spa"), (r"(?<![a-z])(english|ingl[eé]s|eng)(?![a-z])", "eng"),
    (r"(?<![a-z])(japanese|japon[eé]s|jpn|jap)(?![a-z])", "jpn"), (r"(?<![a-z])(french|franc[eé]s|fre|fra)(?![a-z])", "fre"),
    (r"(?<![a-z])(italian|italiano|ita)(?![a-z])", "ita"), (r"(?<![a-z])(german|alem[aá]n|deutsch|ger|deu)(?![a-z])", "ger"),
    (r"(?<![a-z])(portuguese|portugu[eé]s)(?![a-z])", "por"), (r"(?<![a-z])(catal[aà]n?)(?![a-z])", "cat"),
    (r"(?<![a-z])(korean|coreano|kor)(?![a-z])", "kor"), (r"(?<![a-z])(chinese|chino|zho)(?![a-z])", "chi"))]
# sin «por», «cat», «chi»: son palabras normales («Comentarios por el director»)


def por_titulo(s):
    t = (s.get("tags") or {}).get("title") or ""
    hay = [(m.start(), c) for r, c in _TITULO for m in [r.search(t)] if m]
    return min(hay)[1] if hay else None          # el primero que aparece en el título


def _sin_idioma(x, ctx):
    """Pistas sin idioma («und»): el del título si lo dice («Castellano», «English»…); si no, el elegido.
    Emby/Jellyfin eligen mal el audio cuando no lo saben."""
    cod = (E._IDIOMAS.get(x.get("idioma") or "es") or x.get("idioma") or "spa").split()[0]
    out = []
    for i, s in enumerate(ctx["audios"]):
        if E._lang(s) in E._SIN_IDIOMA:
            out += [f"-metadata:s:a:{i}", f"language={por_titulo(s) or cod}"]
    if x.get("subs"):
        for i, s in enumerate(ctx.get("subs") or []):
            if E._lang(s) in E._SIN_IDIOMA:
                out += [f"-metadata:s:s:{i}", f"language={por_titulo(s) or cod}"]
    return out


PASOS = [
    {"id": "audio_anadir", "grupo": "audio", "repetible": True, "anadir": _anadir,
     "opciones": [["idioma", "idi", "es"], ["formatos", "fmt", []], ["criterio", "sel", ["mejor", "primera"]],
                  ["a", "sel", ["ac3", "eac3", "aac", "opus", "flac"]], ["canales", "sel", ["6", "2", "", "8"]],
                  ["kbps", "num", ""], ["volumen", "sel", VOL], ["si_falta", "bool", True]]},
    {"id": "audio_convertir", "grupo": "audio", "repetible": True, "regla": _convertir,
     "opciones": [["formatos", "fmt", []], ["idioma", "idi", ""], ["a", "sel", ["ac3", "eac3", "aac", "opus", "flac", "nucleo", "copiar"]],
                  ["canales", "sel", ["", "2", "6", "8"]], ["kbps", "num", ""], ["volumen", "sel", VOL]]},
    {"id": "audio_quitar", "grupo": "audio", "opciones": [["formatos", "fmt", []]], "pistas": _quitar},
    {"id": "audio_uno_por_idioma", "grupo": "audio", "opciones": [], "pistas": _uno_por_idioma},
    {"id": "audio_ordenar", "grupo": "audio", "opciones": [["idioma", "idi", "es"]], "pistas": _ordenar, "final": _ordenar_final},
    {"id": "idioma_defecto", "grupo": "audio", "opciones": [["idioma", "idi", "es"]], "final": _defecto},
    {"id": "idioma_sin", "grupo": "audio", "opciones": [["idioma", "idi", "es"], ["subs", "bool", False]], "final": _sin_idioma},
    {"id": "estereo", "grupo": "audio", "opciones": [["kbps", "num", 192]], "anadir": _estereo},
]

RECETAS = {
    "ac3_es": {"id": "audio_anadir", "idioma": "es", "criterio": "mejor", "formatos": [], "a": "ac3", "canales": "6", "kbps": "", "volumen": "", "si_falta": True},
    "estereo_es": {"id": "audio_anadir", "idioma": "es", "criterio": "mejor", "formatos": [], "a": "aac", "canales": "2", "kbps": "", "volumen": "normalizado", "si_falta": True},
    "nucleo": {"id": "audio_convertir", "formatos": ["dts-hd"], "idioma": "", "a": "nucleo", "canales": "", "kbps": "", "volumen": ""},
    "ligero": {"id": "audio_convertir", "formatos": ["truehd", "dts-hd", "flac", "pcm"], "idioma": "", "a": "eac3", "canales": "", "kbps": "", "volumen": ""},
    "limpio": {"id": "audio_uno_por_idioma"},
    # solo DTS/TrueHD: muchas teles no los decodifican y el servidor tiene que transcodificar el audio
    "compatible": {"id": "audio_anadir", "idioma": "", "criterio": "mejor", "formatos": ["dts", "dts-hd", "truehd"], "a": "eac3",
                   "canales": "", "kbps": "", "volumen": "", "si_falta": True},
}
