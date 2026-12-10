"""Sonarr / Radarr: tras cambiar un archivo, reescanea la serie o la peli y le pasa los datos del original
(grupo de la release e indexerFlags). Sin esto, Radarr ve un archivo «nuevo» sin freeleech y lo puede «mejorar»
volviendo a bajar el H.264."""
import time

from forjarr.plugins._http import pedir

PLUGIN = {
    "id": "arr", "tipo": "integracion",
    "nombre": {"es": "Sonarr / Radarr", "en": "Sonarr / Radarr"},
    "desc": {"es": "Reescanea la serie o peli tras cambiar el archivo y hereda grupo e indexerFlags del original.",
             "en": "Rescans the series or movie after replacing the file and keeps the original's group and indexer flags."},
    "opciones": [
        {"k": "sonarr_url", "tipo": "texto", "def": "", "label": {"es": "URL de Sonarr", "en": "Sonarr URL"}},
        {"k": "sonarr_key", "tipo": "clave", "def": "", "label": {"es": "API key de Sonarr", "en": "Sonarr API key"}},
        {"k": "radarr_url", "tipo": "texto", "def": "", "label": {"es": "URL de Radarr", "en": "Radarr URL"}},
        {"k": "radarr_key", "tipo": "clave", "def": "", "label": {"es": "API key de Radarr", "en": "Radarr API key"}},
        {"k": "sonarr2_url", "tipo": "texto", "def": "", "label": {"es": "URL de un 2.º Sonarr (p. ej. 4K)", "en": "Second Sonarr URL (e.g. 4K)"}},
        {"k": "sonarr2_key", "tipo": "clave", "def": "", "label": {"es": "API key del 2.º Sonarr", "en": "Second Sonarr API key"}},
        {"k": "radarr2_url", "tipo": "texto", "def": "", "label": {"es": "URL de un 2.º Radarr (p. ej. 4K)", "en": "Second Radarr URL (e.g. 4K)"}},
        {"k": "radarr2_key", "tipo": "clave", "def": "", "label": {"es": "API key del 2.º Radarr", "en": "Second Radarr API key"}},
        {"k": "mapa", "tipo": "lista", "def": "",
         "label": {"es": "Rutas distintas (ruta en *arr=ruta en Forjarr, separadas por comas)",
                   "en": "Path mappings (*arr path=Forjarr path, comma separated)"}},
        {"k": "heredar", "tipo": "bool", "def": True, "label": {"es": "Heredar grupo e indexerFlags", "en": "Keep group and indexer flags"}},
        {"k": "renombrar", "tipo": "bool", "def": False,
         "label": {"es": "Renombrar con el formato de Sonarr/Radarr (el códec del nombre pasa a ser el nuevo)",
                   "en": "Rename with Sonarr/Radarr naming (the codec in the name becomes the new one)"}},
    ],
}

_cache = {}


def _mapas(opts):
    out = []
    for par in str(opts.get("mapa") or "").split(","):
        if "=" in par:
            a, b = par.split("=", 1)
            out.append((a.strip().rstrip("/"), b.strip().rstrip("/")))
    return out


def _a_forjarr(p, opts):
    for a, b in _mapas(opts):
        if p.startswith(a + "/") or p == a:
            return b + p[len(a):]
    return p


def _apps(opts):
    for app, ruta, cosa in (("sonarr", "series", "episodefile"), ("radarr", "movie", "moviefile")):
        for k in (app, app + "2"):                  # el 2.º: la instancia 4K de quien tenga dos
            url, key = (opts.get(f"{k}_url") or "").rstrip("/"), opts.get(f"{k}_key")
            if url and key:
                yield app, url, {"X-Api-Key": key}, ruta, cosa


def _dueno(ruta, opts):
    """(app, url, cab, cosa, id del elemento) de la serie/peli que contiene la ruta."""
    mejor = None
    for app, url, cab, coleccion, cosa in _apps(opts):
        c = _cache.get(url)
        if not c or time.time() - c[0] > 600:
            c = (time.time(), pedir(f"{url}/api/v3/{coleccion}", cabeceras=cab, timeout=120))
            _cache[url] = c
        for x in c[1] or []:
            p = _a_forjarr((x.get("path") or "").rstrip("/"), opts)
            if p and ruta.startswith(p + "/") and (not mejor or len(p) > mejor[5]):
                mejor = (app, url, cab, cosa, x["id"], len(p))
    return mejor


# nombre de Sonarr/Radarr -> código ISO 639-1 (los que más salen; el resto, sin saber -> no se quita ningún audio)
ISO = {"english": "en", "spanish": "es", "japanese": "ja", "korean": "ko", "french": "fr", "german": "de",
       "italian": "it", "portuguese": "pt", "chinese": "zh", "russian": "ru", "danish": "da", "swedish": "sv",
       "norwegian": "no", "finnish": "fi", "dutch": "nl", "polish": "pl", "turkish": "tr", "hindi": "hi",
       "thai": "th", "catalan": "ca", "greek": "el", "hebrew": "he", "arabic": "ar", "icelandic": "is",
       "czech": "cs", "hungarian": "hu", "romanian": "ro", "ukrainian": "uk", "indonesian": "id", "tagalog": "tl",
       "persian": "fa", "vietnamese": "vi", "malay": "ms", "tamil": "ta", "telugu": "te", "flemish": "nl"}


def idioma_original(ruta, opts):
    """Código ISO del idioma original de la serie o peli que contiene la ruta, o "" si no se sabe."""
    d = _dueno(ruta, opts)
    if not d:
        return ""
    for x in (_cache.get(d[1]) or (0, []))[1] or []:
        if x.get("id") == d[4]:
            return ISO.get(((x.get("originalLanguage") or {}).get("name") or "").lower(), "")
    return ""


def _archivos(d):
    app, url, cab, cosa, iid = d[:5]
    campo = "seriesId" if app == "sonarr" else "movieId"
    return pedir(f"{url}/api/v3/{cosa}?{campo}={iid}", cabeceras=cab, timeout=60) or []


def antes_de_cambiar(ctx, opts):
    d = _dueno(ctx["viejo"], opts)
    if not d:
        return
    ctx["datos"]["arr"] = {"d": d[:5]}
    for f in _archivos(d):
        if _a_forjarr(f.get("path") or "", opts) == ctx["viejo"]:
            ctx["datos"]["arr"].update(flags=f.get("indexerFlags"), grupo=f.get("releaseGroup"))


def despues_de_cambiar(ctx, opts):
    a = ctx["datos"].get("arr")
    if not a:
        return
    app, url, cab, cosa, iid = a["d"]
    if app == "sonarr":
        pedir(f"{url}/api/v3/command", "POST", {"name": "RescanSeries", "seriesId": iid}, cab)
    else:
        pedir(f"{url}/api/v3/command", "POST", {"name": "RescanMovie", "movieId": iid}, cab)
    heredar = opts.get("heredar", True) and (a.get("flags") is not None or a.get("grupo"))
    if not heredar and not opts.get("renombrar"):
        return
    for _ in range(30):            # el reescaneo tarda unos segundos
        time.sleep(4)
        for f in _archivos(a["d"]):
            if _a_forjarr(f.get("path") or "", opts) == ctx["nuevo"]:
                if heredar:
                    if a.get("flags") is not None:
                        f["indexerFlags"] = a["flags"]
                    if a.get("grupo"):
                        f["releaseGroup"] = a["grupo"]
                    pedir(f"{url}/api/v3/{cosa}/{f['id']}", "PUT", f, cab)
                if opts.get("renombrar"):
                    _renombrar(ctx, opts, a["d"], f["id"])
                return


def _renombrar(ctx, opts, d, fid):
    """RenameFiles del propio *arr; Forjarr apunta la ruta nueva en ctx["renombrado"] para no perder el historial."""
    app, url, cab, cosa, iid = d
    campo = "seriesId" if app == "sonarr" else "movieId"
    pedir(f"{url}/api/v3/command", "POST", {"name": "RenameFiles", campo: iid, "files": [fid]}, cab)
    for _ in range(15):
        time.sleep(4)
        f = pedir(f"{url}/api/v3/{cosa}/{fid}", cabeceras=cab, timeout=30) or {}
        p = _a_forjarr(f.get("path") or "", opts)
        if p and p != ctx["nuevo"]:
            ctx["renombrado"] = p
            return
