"""Módulos de pasos al día, cada uno por su cuenta (sin actualizar Forjarr entero).

El repositorio publica modulos/indice.json: [{"id": "audio", "version": "1.1.0", "api": 1, "sha256": "…", "url": "…"}].
Una vez al día el servidor lo lee y, para cada módulo con versión mayor que la que usa:
  1. lo descarga y comprueba su sha256,
  2. lo prueba aparte (que cargue, que sus fichas estén bien y que genere comandos de ffmpeg con sus opciones),
  3. lo instala en /config/pasos guardando el anterior en /config/pasos/.anterior,
  4. los nodos lo reciben con el resto del código (cambia la huella → se actualizan solos).
Si después fallan 3 conversiones seguidas de perfiles que usan ese módulo, vuelve solo a la versión anterior y esa
versión queda vetada (no se reinstala). Todo queda en el registro de eventos.
"""
import hashlib
import json
import os
import re
import shutil
import time
import urllib.request

from . import pasos
from .common import config_dir, dentro, log

INDICE = os.environ.get("FORJARR_MODULOS") or "https://raw.githubusercontent.com/nemesbak/forjarr/main/modulos/indice.json"
FALLOS_PARA_VOLVER = 3


def carpeta():
    d = os.path.join(config_dir(), "pasos")
    os.makedirs(os.path.join(d, ".anterior"), exist_ok=True)
    return d


def _estado():
    try:
        with open(os.path.join(carpeta(), ".estado.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _guardar(est):
    with open(os.path.join(carpeta(), ".estado.json"), "w", encoding="utf-8") as f:
        json.dump(est, f, ensure_ascii=False, indent=1)


def ver(txt):
    return tuple(int(x) for x in str(txt or "0").split(".") if x.isdigit())


def probar(ruta, mid):
    """None si el módulo vale; si no, el motivo. Se carga aparte: un módulo roto nunca llega a usarse."""
    from . import encoders as e
    try:
        m = pasos.cargar_archivo(ruta, "prueba_" + str(int(time.time() * 1000)))
    except Exception as x:
        return f"no carga: {x}"
    if getattr(m, "API", 1) > pasos.API:
        return f"pide la interfaz {m.API} y esta versión de Forjarr tiene la {pasos.API}"
    fichas = getattr(m, "PASOS", None)
    if not isinstance(fichas, list) or not fichas:
        return "no declara PASOS"
    a = lambda i, c, ch, lg: {"index": i, "codec_type": "audio", "codec_name": c, "channels": ch, "tags": {"language": lg}}
    p = {"streams": [{"index": 0, "codec_type": "video", "codec_name": "h264", "width": 1920, "height": 1080, "pix_fmt": "yuv420p"},
                     a(1, "truehd", 8, "spa"), a(2, "ac3", 6, "eng"), a(3, "aac", 2, "jpn")], "format": {"duration": "60", "size": "1", "bit_rate": "1"}}
    for f in fichas:
        if not isinstance(f, dict) or not f.get("id") or f.get("grupo") not in ("audio", "subs", "video", "otros"):
            return f"ficha mal formada: {f!r:.80}"
        x = {"id": f["id"], "on": True}
        for k, tp, d in f.get("opciones") or []:
            x[k] = d[0] if tp == "sel" else d
        etapas = {k: f[k] for k in pasos.ETAPAS if callable(f.get(k))}
        ctx = {"perfil": {"extras": [x]}, "todos": list(p["streams"][1:]), "audios": p["streams"][1:], "salen": [], "subs": []}
        try:
            for k, fn in etapas.items():
                if k == "archivo":         # lee y escribe archivos de verdad: aquí solo se comprueba que existe
                    continue
                r = (fn(x, ctx) if k in ("video", "anadir", "final") else fn(list(ctx["audios"]), x, ctx) if k in ("pistas", "subs")
                     else fn(x, ctx["audios"][0], ctx))
                if k in ("video", "final") and not all(isinstance(y, str) for y in r):
                    return f"{f['id']}.{k} no devuelve una lista de textos"
            # y el comando completo con el módulo puesto en lugar del de serie
            viejo = pasos.modulos
            pasos.modulos = lambda viejo=viejo: dict(viejo(), **{mid: m})
            try:
                perfil = {"codec": "hevc", "bits10": True, "contenedor": "mkv", "audio": "copiar", "extras": [x]}
                cmd = e.comando("in.mkv", "out.mkv", p, "hevc", "cpu", perfil, "pipe:1")[0]
            finally:
                pasos.modulos = viejo
            if not all(isinstance(y, str) for y in cmd):
                return f"{f['id']}: el comando lleva algo que no es texto"
        except Exception as z:
            return f"{f['id']}: {type(z).__name__}: {z}"
    return None


ESQUEMAS = ("https://",)      # de dónde se aceptan módulos del índice (las pruebas añaden file://)


def instalar(mid, datos, version, avisar=print):
    """Prueba e instala un módulo (bytes). Devuelve None o el motivo del rechazo."""
    if not re.fullmatch(r"[a-z0-9_]{1,40}", mid or ""):     # viene del índice remoto: nunca una ruta
        return "identificador de módulo no válido"
    d = carpeta()
    tmp = os.path.join(d, f".{mid}.nuevo.py")
    with open(tmp, "wb") as f:
        f.write(datos)
    motivo = probar(tmp, mid)
    if motivo:
        os.remove(tmp)
        return motivo
    dest = os.path.join(d, mid + ".py")
    if os.path.exists(dest):
        shutil.copy2(dest, os.path.join(d, ".anterior", mid + ".py"))
    os.replace(tmp, dest)
    est = _estado()
    est.setdefault("instalados", {})[mid] = {"version": version, "fecha": time.time(), "fallos": 0}
    _guardar(est)
    _cambio()
    avisar(f"módulo {mid} {version} instalado y probado")
    return None


def volver(mid, motivo, avisar=print):
    """Vuelve a la versión anterior (o a la de serie) y veta la que falló."""
    d = carpeta()
    est = _estado()
    malo = (est.get("instalados") or {}).get(mid, {}).get("version")
    ant = dentro(d, ".anterior", mid + ".py")
    dest = dentro(d, mid + ".py")
    if os.path.exists(ant):
        os.replace(ant, dest)
    elif os.path.exists(dest):
        os.remove(dest)
    if malo:
        est.setdefault("vetados", {}).setdefault(mid, []).append(malo)
    est.get("instalados", {}).pop(mid, None)
    _guardar(est)
    _cambio()
    avisar(f"módulo {mid} {malo or ''}: {motivo}; vuelvo a la versión anterior")


def _cambio():
    """Un módulo cambió: los nodos deben recibirlo (nueva huella y nuevo zip)."""
    from . import common, server
    common._huella = None
    server._zip = None


def revisar(avisar=print, indice=None):
    """Lee el índice e instala lo que haya nuevo. Devuelve [(id, versión, resultado)]."""
    if indice is None:
        q = urllib.request.Request(INDICE, headers={"User-Agent": "Forjarr"})
        with urllib.request.urlopen(q, timeout=30) as r:
            indice = json.load(r)
    usados = {k: ".".join(map(str, pasos.version(m))) for k, m in pasos.modulos().items()}
    vetados = _estado().get("vetados") or {}
    hecho = []
    for x in indice:
        mid, v = x.get("id"), x.get("version")
        if not mid or not v or ver(v) <= ver(usados.get(mid)) or v in vetados.get(mid, []) or int(x.get("api") or 1) > pasos.API:
            continue
        if not str(x.get("url") or "").startswith(ESQUEMAS) or not re.fullmatch(r"[a-z0-9_]{1,40}", mid):
            continue
        try:
            q = urllib.request.Request(x["url"], headers={"User-Agent": "Forjarr"})
            with urllib.request.urlopen(q, timeout=60) as r:
                datos = r.read()
            if hashlib.sha256(datos).hexdigest() != x.get("sha256"):
                res = "la descarga no coincide con su firma"
            else:
                res = instalar(mid, datos, v, avisar) or "ok"
        except Exception as e:
            res = f"no se pudo descargar: {e}"
        if res != "ok":
            avisar(f"módulo {mid} {v} rechazado: {res}")
        hecho.append((mid, v, res))
    return hecho


def resultado(ids, ok, avisar=print):
    """Tras cada conversión: cuenta fallos seguidos de los módulos instalados que usaron sus pasos (ids)."""
    if not ids:
        return
    est = _estado()
    inst = est.get("instalados") or {}
    if not inst:
        return
    fichas = pasos.todos()
    usa = {(fichas.get(i) or {}).get("modulo") for i in ids}
    cambio = False
    for mid in list(inst):
        if mid not in usa:
            continue
        inst[mid]["fallos"] = 0 if ok else inst[mid].get("fallos", 0) + 1
        cambio = True
        if inst[mid]["fallos"] >= FALLOS_PARA_VOLVER:
            _guardar(est)
            volver(mid, f"{FALLOS_PARA_VOLVER} conversiones seguidas fallaron", avisar)
            est = _estado()
            cambio = False
    if cambio:
        _guardar(est)


def listar():
    """Para la web: cada módulo con su versión, de dónde viene, cuántos pasos trae y si se puede volver atrás."""
    d, est = carpeta(), _estado()
    out = []
    for k, m in pasos.modulos().items():
        out.append({"id": k, "version": ".".join(map(str, pasos.version(m))) or "0", "origen": "serie" if m in pasos.SERIE else "instalado",
                    "pasos": [f["id"] for f in m.PASOS], "anterior": os.path.exists(os.path.join(d, ".anterior", k + ".py")),
                    "desc": (m.__doc__ or "").strip().split("\n")[0], "vetados": (est.get("vetados") or {}).get(k, [])})
    return out


def desde_url(url, avisar=print):
    """Instala un módulo de otra persona desde una dirección (https). Se prueba igual que los oficiales."""
    import re
    if not re.match(r"https://", url or ""):
        return "la dirección debe empezar por https://"
    if not url.split("?")[0].endswith(".py"):
        return "la dirección debe acabar en .py"
    mid = re.sub(r"[^a-z0-9_]", "_", os.path.basename(url.split("?")[0]).lower().removesuffix(".py"))
    if not mid or mid in ("audio", "subtitulos", "video", "otros") or mid.startswith("_"):
        return "nombre de archivo no válido (no puede llamarse como uno de serie)"
    q = urllib.request.Request(url, headers={"User-Agent": "Forjarr"})
    with urllib.request.urlopen(q, timeout=60) as r:
        datos = r.read(512 * 1024)
    v = re.search(rb'^VERSION = "([\d.]+)"', datos, re.M)
    return instalar(mid, datos, v.group(1).decode() if v else "0", avisar)


def bucle(avisar):
    """Una vez al día. FORJARR_MODULOS=no lo apaga."""
    if (os.environ.get("FORJARR_MODULOS") or "").lower() == "no":
        return
    time.sleep(120)
    while True:
        try:
            revisar(avisar)
        except Exception as e:
            log(f"módulos al día: {e}")
        time.sleep(86400)
