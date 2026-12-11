"""Emby / Jellyfin / Plex: avisa del archivo cambiado (sin reescanear la biblioteca entera) y, si se quiere,
congela los nodos que «ceden» mientras el servidor está convirtiendo vídeo para alguien."""
import os

from forjarr.plugins._http import pedir, q

PLUGIN = {
    "id": "servidor_multimedia", "tipo": "integracion",
    "nombre": {"es": "Emby / Jellyfin / Plex", "en": "Emby / Jellyfin / Plex"},
    "desc": {"es": "Avisa del archivo nuevo al servidor y cede la máquina cuando alguien está viendo algo transcodificado.",
             "en": "Tells the server about the new file and yields while someone is watching a transcoded stream."},
    "opciones": [
        {"k": "emby_url", "tipo": "texto", "def": "", "label": {"es": "URL de Emby", "en": "Emby URL"}},
        {"k": "emby_key", "tipo": "clave", "def": "", "label": {"es": "API key de Emby", "en": "Emby API key"}},
        {"k": "jellyfin_url", "tipo": "texto", "def": "", "label": {"es": "URL de Jellyfin", "en": "Jellyfin URL"}},
        {"k": "jellyfin_key", "tipo": "clave", "def": "", "label": {"es": "API key de Jellyfin", "en": "Jellyfin API key"}},
        {"k": "plex_url", "tipo": "texto", "def": "", "label": {"es": "URL de Plex", "en": "Plex URL"}},
        {"k": "plex_token", "tipo": "clave", "def": "", "label": {"es": "Token de Plex", "en": "Plex token"}},
        {"k": "mapa", "tipo": "lista", "def": "",
         "label": {"es": "Rutas distintas (ruta en Forjarr=ruta en el servidor)", "en": "Path mappings (Forjarr path=server path)"}},
        {"k": "emby_mapa", "tipo": "lista", "def": "",
         "label": {"es": "Rutas distintas solo para Emby", "en": "Path mappings for Emby only"}},
        {"k": "jellyfin_mapa", "tipo": "lista", "def": "",
         "label": {"es": "Rutas distintas solo para Jellyfin", "en": "Path mappings for Jellyfin only"}},
        {"k": "plex_mapa", "tipo": "lista", "def": "",
         "label": {"es": "Rutas distintas solo para Plex", "en": "Path mappings for Plex only"}},
        {"k": "ceder", "tipo": "bool", "def": True,
         "label": {"es": "Congelar mientras alguien ve algo transcodificado", "en": "Pause while someone watches a transcode"}},
        {"k": "ceder_viendo", "tipo": "num", "def": 0,
         "label": {"es": "Congelar también con tantas personas viendo algo (0 = no)",
                   "en": "Also pause with this many people watching (0 = off)"}},
    ],
}


def _mapa(p, opts, servidor=None):
    for par in str((servidor and opts.get(f"{servidor}_mapa")) or opts.get("mapa") or "").split(","):
        if "=" in par:
            a, b = (x.strip().rstrip("/") for x in par.split("=", 1))
            if p.startswith(a + "/"):
                return b + p[len(a):]
    return p


def _mb(opts):
    for n in ("emby", "jellyfin"):
        url, key = (opts.get(f"{n}_url") or "").rstrip("/"), opts.get(f"{n}_key")
        if url and key:
            # Jellyfin 12 solo acepta la cabecera Authorization
            yield n, url, {"Authorization": f'MediaBrowser Token="{key}"', "X-Emby-Token": key}


def despues_de_cambiar(ctx, opts):
    for n, url, cab in _mb(opts):
        viejo, nuevo = _mapa(ctx["viejo"], opts, n), _mapa(ctx["nuevo"], opts, n)
        if viejo != nuevo:
            ups = [{"Path": nuevo, "UpdateType": "Created"}, {"Path": viejo, "UpdateType": "Deleted"}]
        else:
            ups = [{"Path": nuevo, "UpdateType": "Modified"}]
        try:
            pedir(f"{url}/Library/Media/Updated", "POST", {"Updates": ups}, cab)
        except Exception as e:
            print(f"servidor_multimedia {n}: {e}")
    url, tok = (opts.get("plex_url") or "").rstrip("/"), opts.get("plex_token")
    nuevo = _mapa(ctx["nuevo"], opts, "plex")
    if url and tok:
        h = {"X-Plex-Token": tok, "Accept": "application/json"}
        secs = pedir(f"{url}/library/sections", cabeceras=h)["MediaContainer"].get("Directory", [])
        carpeta = os.path.dirname(nuevo)
        for s in secs:
            if any(carpeta.startswith(l["path"].rstrip("/") + "/") for l in s.get("Location", [])):
                pedir(f"{url}/library/sections/{s['key']}/refresh?path={q(carpeta)}", cabeceras=h)


def ocupado(opts):
    if not opts.get("ceder", True):
        return None
    tope, viendo = int(opts.get("ceder_viendo") or 0), 0
    for n, url, cab in _mb(opts):
        try:
            for s in pedir(f"{url}/Sessions", cabeceras=cab, timeout=8) or []:
                if not s.get("NowPlayingItem"):
                    continue
                viendo += 1
                ti = s.get("TranscodingInfo")
                if ti and not ti.get("IsVideoDirect", True):
                    return f"{n}: {s.get('UserName', '?')} viendo algo transcodificado"
        except Exception:
            pass  # mejor esfuerzo: si no se puede, se sigue sin ello
    if tope and viendo >= tope:      # muchas a la vez leen del disco y tiran de red aunque no se transcodifique
        return f"{viendo} personas viendo algo"
    url, tok = (opts.get("plex_url") or "").rstrip("/"), opts.get("plex_token")
    if url and tok:
        try:
            d = pedir(f"{url}/status/sessions", cabeceras={"X-Plex-Token": tok, "Accept": "application/json"}, timeout=8)
            for m in (d.get("MediaContainer") or {}).get("Metadata", []):
                ts = m.get("TranscodeSession") or {}
                if ts.get("videoDecision") == "transcode":
                    return f"plex: {(m.get('User') or {}).get('title', '?')} viendo algo transcodificado"
        except Exception:
            pass  # mejor esfuerzo: si no se puede, se sigue sin ello
    return None
