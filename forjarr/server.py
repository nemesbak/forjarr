"""Servidor de Forjarr: bibliotecas, cola, nodos, plugins, interfaz web y API."""
import hashlib
import ipaddress
import socket
import subprocess
import http.cookies
import json
import mimetypes
import os
import re
import secrets
import shutil
import tempfile
import sys
import threading
import time
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import cola, discovery, dovi, editor, encoders, modulos, motivos, plugins, rar, veredicto
from . import estadisticas as bps
from . import nivel as niv
from .common import AQUI, HTTP_PORT, I18N, VERSION, VIDEO_EXT, WEB, config_dir, dentro, ffmpeg_bin, gb, huella, idiomas, leer, log, t
from .db import NODO_CFG, ahora, ajuste, ajustes, db, perfil, perfil_o_base, poner, preparar
import contextlib

estado_srv = {"freno": None, "escaneando": {}, "salud": {}, "repasar": {}}   # repasar: bid -> cuándo volver a mirar lo reciente
nodos_vivo = {}      # nid -> {"drenando": bool, "auto": bool} según su último latido
actualizar_ya = set()  # nodos a los que se ha pedido actualizar aunque corten conversiones
sesiones = {}
PARTE = cola.PARTE


def L():
    return ajuste("idioma") or "es"


# ───────────────────────── eventos y plugins ─────────────────────────
def plugin_cfg(pid, mods=None):
    mods = mods or plugins.cargar()
    m = mods.get(pid)
    if not m:
        return False, {}
    r = db().execute("SELECT activo, opts FROM plugins WHERE id=?", (pid,)).fetchone()
    opts = plugins.opciones_por_defecto(m)
    if r:
        opts.update(json.loads(r["opts"] or "{}"))
    activo = bool(r["activo"]) if r else m.PLUGIN.get("tipo") == "filtro" and pid in ("filtro_hdr",)
    return activo, opts


def activos(gancho):
    mods = plugins.cargar()
    for pid, m in mods.items():
        if gancho in m.PLUGIN["ganchos"]:
            ok, opts = plugin_cfg(pid, mods)
            if ok:
                yield m, opts


def evento(tipo, texto, nodo="", datos=None):
    db().execute("INSERT INTO eventos(fecha,nodo,tipo,texto) VALUES(?,?,?,?)", (ahora(), nodo, tipo, texto[:800]))
    log(f"[{tipo}] {nodo} {texto}")

    def avisar():
        for m, opts in activos("aviso"):
            plugins.llamar(m, "aviso", tipo, texto, datos or {}, opts)
    threading.Thread(target=avisar, daemon=True).start()


# ───────────────────────── escaneo ─────────────────────────
# un archivo que ya está en un códec igual o mejor que el del perfil no se toca (un AV1 nunca se pasa a HEVC)
MODERNOS = {"hevc": {"hevc", "av1"}, "av1": {"av1"}, "h264": {"h264", "hevc", "av1"}, "vp9": {"vp9", "av1"}}
SUBS_EXT = (".srt", ".ass", ".ssa", ".sub", ".idx", ".vtt", ".sup")


def subtitulos_externos(viejo, nuevo):
    """Renombra los subtítulos sueltos (Peli.es.srt, Peli.forced.ass…) para que sigan al vídeo con su nombre nuevo."""
    base_v, base_n = os.path.splitext(viejo)[0], os.path.splitext(nuevo)[0]
    if base_v == base_n:
        return 0
    carpeta, pref = os.path.dirname(viejo), os.path.basename(base_v) + "."
    movidos = 0
    for f in os.listdir(carpeta):
        if f.startswith(pref) and f.lower().endswith(SUBS_EXT):
            destino = os.path.join(carpeta, os.path.basename(base_n) + "." + f[len(pref):])
            if not os.path.exists(destino):
                os.replace(os.path.join(carpeta, f), destino)
                movidos += 1
    return movidos


# HEVC «gordo»: ya está en el códec del perfil pero con un bitrate que sobra para su resolución. Se recomprime con la
# misma comprobación de calidad (VMAF) y de ahorro: si no compensa o pierde calidad, se conserva el original.
GORDO_KBPS = ((600, 1800), (800, 3000), (1200, 5000))


def gordo(inf, prf):
    lim = prf.get("recomprimir", True)
    if not lim or inf.get("codec") != prf.get("codec") or inf.get("hdr") or inf.get("dv") or prf.get("codec") in encoders.PROFESIONALES:
        return False
    alto = inf.get("height") or 0
    tope = next((k for h, k in GORDO_KBPS if alto <= h), None)
    if isinstance(lim, dict):
        tope = lim.get(str(alto >= 900 and 1080 or alto >= 600 and 720 or 576), tope)
    return bool(tope) and (inf.get("kbps") or 0) > tope


def perfil_solo_audio(prf):
    """El mismo perfil sin recodificar y solo con sus «añadir pista… si falta»: para lo que ya está en el códec elegido."""
    extras = [x for x in prf.get("extras") or [] if x.get("id") == "audio_anadir" and x.get("on", True) and x.get("si_falta", True)]
    return dict(prf, codec="copiar", contenedor="mkv", audio="copiar", audio_canales="", audio_kbps=0, idiomas_audio="", idiomas_subs="",
                quitar_comentarios=False, quitar_subs=False, conservar_nombre=True, extras=extras)


def falta_audio(ruta, prf, p=None):
    """¿Le falta alguna pista de las que añade el perfil? Solo MKV: los demás contenedores perderían pistas al copiar."""
    if not prf.get("completar_audio") or not ruta.lower().endswith(".mkv"):
        return False
    prf = perfil_solo_audio(prf)
    if not prf["extras"]:
        return False
    p = p or encoders.probe(ruta)
    hay = sum(1 for s in p.get("streams", []) if s.get("codec_type") == "audio")
    return hay > 0 and encoders.comando(ruta, "x", p, "copiar", "cpu", prf, "x")[2] > hay


def condiciones(ruta, inf, prf):
    """«Cuándo se usa» del perfil: si el archivo no cumple, se ignora con el motivo dicho claro."""
    c = prf.get("condiciones") or {}
    gb_ = (inf.get("size") or 0) / 1e9
    if float(c.get("min_gb") or 0) and gb_ < float(c["min_gb"]):
        return t("motivo.cond_gb", L(), gb=f"{gb_:.1f}", min=c["min_gb"])
    if int(c.get("min_kbps") or 0) and (inf.get("kbps") or 0) < int(c["min_kbps"]):
        return t("motivo.cond_kbps", L(), kbps=inf.get("kbps") or 0, min=c["min_kbps"])
    alto = inf.get("height") or 0
    if int(c.get("min_alto") or 0) and alto < int(c["min_alto"]):
        return t("motivo.cond_alto", L(), alto=alto)
    if int(c.get("max_alto_src") or 0) and alto > int(c["max_alto_src"]):
        return t("motivo.cond_alto", L(), alto=alto)
    for pal in [x.strip().lower() for x in str(c.get("excluir") or "").split(",") if x.strip()]:
        if pal in ruta.lower():
            return t("motivo.cond_texto", L(), txt=pal)
    if c.get("saltar_enlazados"):          # enlace duro con una descarga que siembra: convertirlo duplicaría el espacio
        try:
            if os.stat(ruta).st_nlink > 1:
                return t("motivo.cond_enlazado", L())
        except OSError:
            pass  # mejor esfuerzo: si no se puede, se sigue sin ello
    if c.get("solo_codecs"):
        quiere = {x.strip().lower() for x in str(c["solo_codecs"]).split(",") if x.strip()}
        if quiere and (inf.get("codec") or "").lower() not in quiere:
            return t("motivo.cond_codec", L(), codec=(inf.get("codec") or "?").upper())
    return None


def solo_audio(f):
    return bool(json.loads(f["info"] or "{}").get("solo_audio"))


def decidir(bib, ruta, inf, prf, p=None):
    """(estado, motivo). Deja en inf["solo_audio"] si lo que toca es añadir el audio que falta sin recodificar el vídeo."""
    inf.pop("solo_audio", None)
    if not inf.get("codec") and not inf.get("raras"):
        return "error", "sin vídeo"
    if inf.get("dv_perfil") == 5 and not encoders.conserva_dv(prf):   # sin HDR10 debajo: sin su DV saldría morado/verde
        return "saltado", t("motivo.dv5", L())
    cond = inf.get("codec") and condiciones(ruta, inf, prf)
    if cond:
        return "ignorado", cond
    if prf.get("codec") not in ("copiar", None) and inf.get("codec") in MODERNOS.get(prf["codec"], {prf["codec"]}) and not gordo(inf, prf) \
            and not (inf.get("hdr") and encoders.paso_activo(prf, "sdr")):     # pasar a SDR también es trabajo
        try:
            falta = not inf.get("raras") and falta_audio(ruta, prf, p)
        except Exception as e:
            return "error", str(e)[:300]
        if not falta:
            return "ignorado", t("motivo.ya_esta", L(), codec=inf["codec"].upper())
        inf["solo_audio"] = True
        return "pendiente", None
    if inf.get("raras"):                       # ffmpeg no las conoce: el original se queda tal cual, sin reintentar
        return "saltado", t("motivo.pista_rara", L(), pistas=", ".join(inf["raras"]))
    if prf.get("codec") == "copiar":          # sin recodificar: solo si el perfil cambiaría algo (pistas, contenedor…)
        try:
            if not encoders.remux_cambia(p or encoders.probe(ruta), prf, ruta):
                return "ignorado", t("motivo.ya_como_pide", L())
        except Exception as e:
            return "error", str(e)[:300]
    for pid in json.loads(bib["filtros"] or "[]"):
        mods = plugins.cargar()
        m = mods.get(pid)
        if not m or "filtro" not in m.PLUGIN["ganchos"]:
            continue
        if pid == "filtro_hdr" and inf.get("hdr") and encoders.paso_activo(prf, "sdr"):
            continue                   # se pasa a SDR desde la capa HDR10: el Dolby Vision ya no importa
        if prf.get("codec") == "copiar" and m.PLUGIN.get("solo_recodificar"):
            continue                   # Dolby Vision, bitrate…: solo importan si se recodifica el vídeo
        _, opts = plugin_cfg(pid, mods)
        motivo = plugins.llamar(m, "filtro", ruta, inf, opts)
        if motivo:
            return "ignorado", motivo
    return "pendiente", None


RECIENTE_S = 10 * 60


def reciente(st, ahora_s=None):
    """Tocado hace menos de 10 min: Sonarr/Radarr o una copia pueden estar escribiéndolo todavía."""
    return (ahora_s or time.time()) - st.st_mtime < RECIENTE_S


def descomprimir_rar(carpeta, fichs):
    """Ajuste «descomprimir»: los .rar completos y quietos de la carpeta se abren ahí mismo. Devuelve los vídeos nuevos."""
    if not ajuste("descomprimir") or not any(f.lower().endswith(".rar") for f in fichs):
        return []
    nuevos = []
    for primero, vols in rar.juegos(fichs).items():
        try:
            if any(reciente(os.stat(os.path.join(carpeta, v))) for v in vols):
                continue                    # aún bajando o copiándose
        except OSError:
            continue
        hechos = rar.descomprimir(carpeta, primero, vols, borrar=bool(ajuste("rar_borrar")), log=log)
        if hechos:
            evento("escaneo", t("ev.rar", L(), nombre=primero, n=len(hechos)))
        nuevos += [os.path.basename(v) for v in hechos]
    return nuevos


def carpeta_con_algo(ruta):
    """True si la carpeta se puede leer y tiene algo dentro (aunque no sean vídeos)."""
    try:
        with os.scandir(ruta) as it:
            return any(not e.name.startswith(".") for e in it)
    except OSError:
        return False


def escanear(bid):
    c = db()
    bib = c.execute("SELECT * FROM bibliotecas WHERE id=?", (bid,)).fetchone()
    if not bib or estado_srv["escaneando"].get(bid):
        return
    prf = perfil_o_base(bib["perfil"])
    estado_srv["escaneando"][bid] = {"vistos": 0, "nuevos": 0}
    c.execute("UPDATE bibliotecas SET escaneando=1 WHERE id=?", (bid,))
    try:
        conocidos = {r["ruta"]: (r["mtime"], r["size"], r["estado"], r["motivo"]) for r in
                     c.execute("SELECT ruta, mtime, size, estado, motivo FROM archivos WHERE biblioteca=?", (bid,))}
        enlazado = t("motivo.cond_enlazado", L())
        vistos = set()
        nuevos = 0
        for raiz, dirs, fichs in os.walk(bib["ruta"]):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            fichs = list(fichs) + descomprimir_rar(raiz, fichs)
            for f in fichs:
                if os.path.splitext(f)[1].lower() not in VIDEO_EXT or f.startswith(".forjarr-"):
                    continue
                ruta = os.path.join(raiz, f)
                vistos.add(ruta)
                estado_srv["escaneando"][bid]["vistos"] = len(vistos)
                try:
                    st = os.stat(ruta)
                except OSError:
                    continue
                if reciente(st):
                    estado_srv["repasar"][bid] = min(estado_srv["repasar"].get(bid) or 9e18, st.st_mtime + RECIENTE_S + 60)
                    continue                    # aún se está copiando o importando: la próxima pasada lo coge
                k = conocidos.get(ruta)
                suelto = k and k[2] == "ignorado" and k[3] == enlazado and st.st_nlink == 1   # ya no siembra: se decide otra vez
                if k and not suelto and abs((k[0] or 0) - st.st_mtime) < 2 and (k[2] == "hecho" or k[1] == st.st_size):
                    continue
                if k and k[2] in ("en_curso", "cambiando"):
                    continue
                alta(c, bib, ruta, prf, st)
                nuevos += 1
                estado_srv["escaneando"][bid]["nuevos"] = nuevos
        if not vistos and len(conocidos) >= 10 and not carpeta_con_algo(bib["ruta"]):
            # carpeta de red caída o montaje vacío: no se olvida la biblioteca entera (ajustes de sueltos, prioridades…)
            # (si se lee y tiene otras cosas, p. ej. un LEEME, está vacía de vídeos a propósito)
            raise RuntimeError(t("ev.escaneo_vacio", L()))
        for ruta, (_, _, est, _) in conocidos.items():
            if ruta not in vistos and est in ("pendiente", "ignorado", "error", "saltado"):
                c.execute("DELETE FROM archivos WHERE ruta=?", (ruta,))
        c.execute("UPDATE bibliotecas SET escaneada=? WHERE id=?", (ahora(), bid))
        if nuevos:
            evento("escaneo", t("ev.escaneo", L(), nombre=bib["nombre"], n=len(vistos), nuevos=nuevos))
    except Exception as e:
        traceback.print_exc()
        evento("error", t("ev.escaneo_error", bib=bib["nombre"], e=e))
    finally:
        estado_srv["escaneando"].pop(bid, None)
        c.execute("UPDATE bibliotecas SET escaneando=0 WHERE id=?", (bid,))


CALIDAD_PASO = {"maxima": -6, "alta": -3, "normal": 0, "pequeno": 3, "minimo": 6}   # sobre el valor del perfil (más bajo = mejor)


def perfil_archivo(prf, aj):
    """El perfil con las opciones propias de un archivo (sueltos): códec, calidad, resolución, motor y «convertir siempre»."""
    if not aj:
        return prf
    if isinstance(aj, str):
        try:
            aj = json.loads(aj)
        except ValueError:
            return prf
    p = json.loads(json.dumps(prf))
    if aj.get("codec") in encoders.CALIDAD:
        p["codec"] = aj["codec"]
    paso = CALIDAD_PASO.get(aj.get("calidad"), 0)
    if (aj.get("codec") in encoders.CALIDAD or paso) and p["codec"] in encoders.CALIDAD:
        base = encoders.CALIDAD[p["codec"]]
        propia = (p.get("calidad") or {}) if p["codec"] == prf.get("codec") else {}
        p["calidad"] = {m: max(1, int(propia.get(m, base[m])) + paso) for m in base}
    if aj.get("alto") is not None and str(aj["alto"]).isdigit():
        p["max_alto"] = int(aj["alto"])
    m = aj.get("motor")
    if m == "gpu":
        p["motores"] = [x for x in (p.get("motores") or encoders.ENGINES) if x in encoders.GPU_ENGINES] or list(encoders.GPU_ENGINES)
    elif m in encoders.ENGINES:
        p["motores"] = [m]
    if aj.get("siempre"):
        p.update(max_ratio=9.99, vmaf_cpu=0, vmaf_gpu=0, prueba=False)
    return p


def alta(c, bib, ruta, prf, st=None, prioridad=None, ajustes=None):
    """Mete (o actualiza) un archivo en la cola: ffprobe + decidir. Devuelve su id."""
    st = st or os.stat(ruta)
    try:
        p = encoders.probe(ruta)
        inf = encoders.resumen(p, st.st_size)
        inf["size"] = st.st_size
        est, motivo = decidir(bib, ruta, inf, perfil_archivo(prf, ajustes), p)
        if est == "ignorado" and (ajustes or {}).get("siempre"):
            est, motivo = "pendiente", None
    except Exception as e:
        inf, est, motivo = {}, "error", str(e)[:300]
    c.execute("""INSERT INTO archivos(biblioteca,ruta,size,mtime,codec,ancho,alto,dur,kbps,info,estado,motivo,fecha,prioridad,ajustes)
                 VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(ruta) DO UPDATE SET biblioteca=excluded.biblioteca,
                 size=excluded.size, mtime=excluded.mtime, codec=excluded.codec, ancho=excluded.ancho, alto=excluded.alto,
                 dur=excluded.dur, kbps=excluded.kbps, info=excluded.info, estado=excluded.estado, motivo=excluded.motivo,
                 intentos=0, solo_cpu=0, nuevo=NULL, vmaf=NULL, prioridad=MAX(archivos.prioridad, excluded.prioridad),
                 ajustes=COALESCE(excluded.ajustes, archivos.ajustes)""",
              (bib["id"], ruta, st.st_size, st.st_mtime, inf.get("codec"), inf.get("width"), inf.get("height"),
               inf.get("dur"), inf.get("kbps"), json.dumps(inf), est, motivo, ahora(), prioridad or 0,
               json.dumps(ajustes) if ajustes else None))
    return c.execute("SELECT id FROM archivos WHERE ruta=?", (ruta,)).fetchone()[0]


# ── Archivos sueltos: se arrastran a la web, se convierten antes que nada y se descargan
SUELTOS = "__sueltos__"


def carpeta_sueltos():
    d = ajuste("carpeta_sueltos") or os.path.join(config_dir(), "sueltos")
    os.makedirs(d, exist_ok=True)
    return d


def bib_sueltos():
    """La biblioteca interna de los archivos sueltos (se crea sola; su perfil se cambia en Bibliotecas)."""
    c = db()
    d = carpeta_sueltos()
    b = c.execute("SELECT * FROM bibliotecas WHERE nombre=?", (SUELTOS,)).fetchone()
    if not b:
        c.execute("INSERT INTO bibliotecas(nombre,ruta,perfil,activa,cada_min,filtros,prioridad) VALUES(?,?,?,?,?,?,?)",
                  (SUELTOS, d, 1, 1, 0, "[]", 100))      # activa (se reparte) pero sin escaneos (cada_min = 0)
        b = c.execute("SELECT * FROM bibliotecas WHERE nombre=?", (SUELTOS,)).fetchone()
    elif b["ruta"] != d or not b["activa"]:
        c.execute("UPDATE bibliotecas SET ruta=?, activa=1 WHERE id=?", (d, b["id"]))
        b = c.execute("SELECT * FROM bibliotecas WHERE id=?", (b["id"],)).fetchone()
    return b


def nombre_seguro(n):
    n = os.path.basename(str(n or "").replace("\\", "/")).strip().lstrip(".")
    n = re.sub(r'[\x00-\x1f<>:"/\\|?*]', "_", n)[:200]
    return n or "video.mkv"


def sueltos_lista():
    b = bib_sueltos()
    filas = [dict(r) for r in db().execute("""SELECT id, ruta, size, codec, alto, dur, estado, motivo, motor, nodo, fecha, nuevo, vmaf, seg,
        original, ajustes FROM archivos WHERE biblioteca=? ORDER BY id DESC LIMIT 200""", (b["id"],))]
    for f in filas:
        v = cola.vivo(f["id"])
        if v:
            f["pct"], f["fase"], f["nombre_nodo"] = v.get("pct"), v.get("fase"), v.get("nombre_nodo")
    return {"perfil": b["perfil"], "carpeta": b["ruta"], "filas": filas}


def suelto_borrar(fid):
    c = db()
    b = bib_sueltos()
    f = c.execute("SELECT ruta, estado, original FROM archivos WHERE id=? AND biblioteca=?", (fid, b["id"])).fetchone()
    if not f or f["estado"] in ("en_curso", "cambiando"):
        return {"error": "en_curso"}
    base = os.path.realpath(b["ruta"])
    for r in (f["ruta"], f["original"]):
        if r and os.path.realpath(r).startswith(base + os.sep):
            with contextlib.suppress(OSError):  # mejor esfuerzo: si no se puede, se sigue sin ello
                os.remove(r)
            dd = os.path.dirname(r)
            if os.path.realpath(dd) != base:
                shutil.rmtree(dd, ignore_errors=True)   # cada suelto vive en su propia subcarpeta (con sus .srt, si los hay)
    c.execute("DELETE FROM archivos WHERE id=?", (fid,))
    return {"ok": True}


def comprobar_salud(bid, a_fondo=False, todo=False):
    """Comprobación de salud (como la de Tdarr): ¿cada vídeo se descodifica sin errores? Uno a uno, en segundo plano."""
    c = db()
    bib = c.execute("SELECT nombre FROM bibliotecas WHERE id=?", (bid,)).fetchone()
    if not bib or estado_srv["salud"].get(bid):
        return
    w = "" if todo else " AND (salud IS NULL OR salud_fecha < datetime(mtime, 'unixepoch', 'localtime'))"
    filas = c.execute(f"SELECT id, ruta, dur FROM archivos WHERE biblioteca=? AND estado NOT IN ('en_curso','cambiando'){w} "
                      "ORDER BY ruta", (bid,)).fetchall()
    est = estado_srv["salud"][bid] = {"total": len(filas), "hechos": 0, "mal": 0, "parar": False}
    try:
        for f in filas:
            if est["parar"]:
                break
            if not os.path.exists(f["ruta"]):
                est["hechos"] += 1
                continue
            try:
                ok, msg = encoders.salud(f["ruta"], f["dur"], rapido=not a_fondo)
            except Exception as e:          # p. ej. se pasó de tiempo
                ok, msg = False, str(e)[-300:]
            c.execute("UPDATE archivos SET salud=?, salud_msg=?, salud_fecha=? WHERE id=?",
                      ("ok" if ok else "mal", msg or None, ahora(), f["id"]))
            est["hechos"] += 1
            est["mal"] += 0 if ok else 1
        evento("error" if est["mal"] else "info", t("ev.salud", L(), nombre=bib["nombre"], n=est["hechos"], mal=est["mal"]))
    except Exception as e:
        traceback.print_exc()
        evento("error", t("ev.salud_error", bib=bib["nombre"], e=e))
    finally:
        estado_srv["salud"].pop(bid, None)


def estadisticas(bid):
    """Cómo es la biblioteca: códecs, resoluciones, contenedores, HDR, salud y lo que lleva ahorrado."""
    c = db()
    filas = c.execute("SELECT ruta, size, nuevo, codec, alto, info, estado, salud, salud_msg FROM archivos WHERE biblioteca=?",
                      (bid,)).fetchall()
    def cuenta(clave):
        d = {}
        for f in filas:
            k = clave(f)
            x = d.setdefault(k, {"n": 0, "gb": 0})
            x["n"] += 1
            x["gb"] += (f["nuevo"] if f["estado"] == "hecho" and f["nuevo"] else f["size"] or 0) / 1e9
        return sorted(({"k": k, **v} for k, v in d.items()), key=lambda x: -x["n"])
    def res(f):
        i = json.loads(f["info"] or "{}")
        a = f["alto"] or i.get("height") or i.get("alto") or 0
        return "2160p" if a > 1600 else "1080p" if a > 900 else "720p" if a > 600 else "SD" if a else "?"
    def hdr(f):
        i = json.loads(f["info"] or "{}")
        return "Dolby Vision" if i.get("dv") else "HDR" if i.get("hdr") else "SDR"
    hechos = [f for f in filas if f["estado"] == "hecho" and f["nuevo"]]
    return {"total": len(filas), "gb": sum((f["nuevo"] if f in hechos else f["size"] or 0) for f in filas) / 1e9,
            "ahorro_gb": sum(f["size"] - f["nuevo"] for f in hechos) / 1e9,
            "codec": cuenta(lambda f: (f["codec"] or "?").upper()), "resolucion": cuenta(res),
            "contenedor": cuenta(lambda f: os.path.splitext(f["ruta"])[1].lower().lstrip(".") or "?"), "hdr": cuenta(hdr),
            "salud": cuenta(lambda f: f["salud"] or "sin"),
            "rotos": [{"ruta": f["ruta"], "msg": f["salud_msg"]} for f in filas if f["salud"] == "mal"][:200],
            "forzados": [f["ruta"] for f in filas if json.loads(f["info"] or "{}").get("forzado_img")][:200],
            "comprobando": estado_srv["salud"].get(bid)}


def reconsiderar(bid):
    """Tras cambiar perfil o filtros: lo ignorado/pendiente se vuelve a decidir sin volver a pasar ffprobe."""
    c = db()
    bib = c.execute("SELECT * FROM bibliotecas WHERE id=?", (bid,)).fetchone()
    prf = perfil_o_base(bib["perfil"])
    for r in c.execute("SELECT id, ruta, info FROM archivos WHERE biblioteca=? AND estado IN ('pendiente','ignorado')", (bid,)).fetchall():
        inf = json.loads(r["info"] or "{}")
        est, motivo = decidir(bib, r["ruta"], inf, prf)
        c.execute("UPDATE archivos SET estado=?, motivo=?, info=? WHERE id=?", (est, motivo, json.dumps(inf), r["id"]))


STATS_TANDA = 20


def limpiar_estadisticas(f):
    """Un convertido con BPS/NUMBER_OF_BYTES del original: se borran y se comprueba que pistas y duración siguen iguales.
    stats: 1 = limpio, 2 = ya no existe, 3 = falló (se deja como estaba). Se guardan mtime y tamaño nuevos para que el
    escaneo no lo tome por un archivo cambiado; Emby/Jellyfin sí ven la fecha nueva y lo vuelven a leer."""
    c, ruta = db(), f["ruta"]
    if not os.path.isfile(ruta):
        c.execute("UPDATE archivos SET stats=2 WHERE id=?", (f["id"],))
        return False
    try:
        antes = encoders.probe(ruta)
        if not bps.viejas(antes):
            c.execute("UPDATE archivos SET stats=1 WHERE id=?", (f["id"],))
            return False
        bps.borrar(ruta)
        despues = encoders.probe(ruta)
        if bps.viejas(despues) or bps.huella(despues) != bps.huella(antes):
            raise RuntimeError("tras mkvpropedit no cuadra")
    except Exception as e:
        log(f"estadísticas {os.path.basename(ruta)}: {e}")
        c.execute("UPDATE archivos SET stats=3 WHERE id=?", (f["id"],))
        return False
    st = os.stat(ruta)
    c.execute("UPDATE archivos SET stats=1, mtime=?, size=?, nuevo=? WHERE id=?", (st.st_mtime, st.st_size, st.st_size, f["id"]))
    return True


def bucle_estadisticas():
    """Poco a poco y solo sin pausa (el turno de noche de Odin pausa Forjarr)."""
    if not bps.disponible():
        return
    hechos = 0
    while True:
        filas = [] if ajuste("pausa") else db().execute(
            "SELECT id, ruta FROM archivos WHERE estado='hecho' AND COALESCE(stats,0)=0 AND lower(ruta) LIKE '%.mkv' LIMIT ?",
            (STATS_TANDA,)).fetchall()
        for f in filas:
            hechos += limpiar_estadisticas(f)
            time.sleep(0.5)
        if not filas and hechos and not ajuste("pausa"):
            evento("info", t("ev.estadisticas", L(), n=hechos))
            hechos = 0
        time.sleep(5 if filas else 300)


def de_noche():
    """Horas para trabajos que reescriben archivos enteros (ajuste «noche», p. ej. «1-9»)."""
    try:
        a, b = (int(x) for x in str(ajuste("noche") or "1-9").split("-"))
    except ValueError:
        a, b = 1, 9
    h = time.localtime().tm_hour
    return a <= h < b if a <= b else (h >= a or h < b)


def avisar_servidor(ruta):
    """Emby/Jellyfin/Plex releen el archivo (solo el plugin del servidor multimedia: no es una conversión)."""
    for m, opts in activos("despues_de_cambiar"):
        if m.PLUGIN["id"] == "servidor_multimedia":
            plugins.llamar(m, "despues_de_cambiar", {"viejo": ruta, "nuevo": ruta, "info": {}, "datos": {}}, opts)


def corregir_nivel(f, escribir=True):
    """nivel: 1 = bien, 2 = arreglado, 3 = falló (se queda el original), 4 = no se toca (no está, enlace duro),
    5 = hay que arreglarlo (visto de día, se arregla de noche), 6 = convertido por Forjarr que no se descodifica bien.
    escribir=False (de día): solo se mira, no se reescribe nada."""
    c, ruta = db(), f["ruta"]
    if not os.path.isfile(ruta) or os.stat(ruta).st_nlink > 1:     # enlazado con una descarga que siembra: no
        c.execute("UPDATE archivos SET nivel=4 WHERE id=?", (f["id"],))
        return False
    try:
        info = encoders.probe(ruta)
        n = niv.sobra(info)
        dur = float((info.get("format") or {}).get("duration") or 0)
        mal = encoders.desintercalado(ruta, dur) > encoders.INTERCALADO_MB    # audio en bloque: Android TV no lo reproduce
        if not n and not mal:
            ok, msg = encoders.salud(ruta, dur, rapido=True, solo_video=True) if dur else (True, "")   # como el «health check» de Tdarr
            if not ok and ("rror" in msg or msg.startswith("ffmpeg")):     # un tiempo agotado no cuenta
                ahora = c.execute("SELECT ruta FROM archivos WHERE id=?", (f["id"],)).fetchone()
                if not ahora or ahora["ruta"] != ruta or not os.path.isfile(ruta):
                    return False    # se estaba sustituyendo mientras se miraba: el nuevo se mira en la siguiente vuelta
                c.execute("UPDATE archivos SET nivel=6 WHERE id=?", (f["id"],))
                evento("error", t("ev.salud_vieja" if f["estado"] == "hecho" else "ev.salud_original", L(),
                                  f=os.path.basename(ruta)))
                return False
            c.execute("UPDATE archivos SET nivel=1 WHERE id=?", (f["id"],))
            return False
        if not escribir:
            c.execute("UPDATE archivos SET nivel=5 WHERE id=?", (f["id"],))
            return False
        niv.arreglar(ruta, info, n, intercalar=mal)
    except Exception as e:
        log(f"level {os.path.basename(ruta)}: {e}")
        c.execute("UPDATE archivos SET nivel=3 WHERE id=?", (f["id"],))
        return False
    st = os.stat(ruta)
    c.execute("UPDATE archivos SET nivel=2, stats=0, mtime=?, size=?, nuevo=CASE WHEN nuevo IS NULL THEN NULL ELSE ? END "
              "WHERE id=?", (st.st_mtime, st.st_size, st.st_size, f["id"]))
    avisar_servidor(ruta)
    return True


# de noche se arregla (primero lo que de día se vio mal); de día solo se mira. Primero lo convertido por Forjarr.
SQL_NIVEL = ("SELECT id, ruta, estado FROM archivos WHERE estado IN ('hecho','ignorado','saltado') "
             "AND COALESCE(nivel,0) IN ({}) AND lower(ruta) LIKE '%.mkv' "
             "ORDER BY COALESCE(nivel,0)=5 DESC, estado='hecho' DESC, fecha DESC LIMIT 1")


_enlazados_mirados = [0.0]


def volver_a_mirar_enlazados():
    """nivel 4 = enlazado con una descarga que siembra (no se toca). Cuando la descarga se borra, el archivo ya se puede
    arreglar: una vez al día los que existen y ya no están enlazados vuelven a la cola del repaso."""
    if time.time() - _enlazados_mirados[0] < 86400:
        return 0
    _enlazados_mirados[0] = time.time()
    ids = [r["id"] for r in db().execute("SELECT id, ruta FROM archivos WHERE nivel=4").fetchall()
           if os.path.isfile(r["ruta"]) and os.stat(r["ruta"]).st_nlink == 1]
    for i in ids:
        db().execute("UPDATE archivos SET nivel=0 WHERE id=? AND nivel=4", (i,))
    return len(ids)


def bucle_nivel():
    """Repaso de level, intercalado y descodificación: de noche arregla, de día solo mira (y más despacio)."""
    from .db import poner
    if not ajuste("repaso_intercalado"):     # lo ya repasado (solo level) se vuelve a mirar por el intercalado
        db().execute("UPDATE archivos SET nivel=0 WHERE nivel IN (1,2)")
        poner("repaso_intercalado", True)
    hechos = 0
    while True:
        f, noche = None, False
        try:
            if not ajuste("pausa") and not estado_srv["freno"]:
                noche = de_noche()
                f = db().execute(SQL_NIVEL.format("0,5" if noche else "0")).fetchone()
            if f:
                hechos += corregir_nivel(f, escribir=noche)
            else:
                if hechos:
                    evento("info", t("ev.nivel", L(), n=hechos))
                    hechos = 0
                volver_a_mirar_enlazados()
        except Exception:
            traceback.print_exc()
        time.sleep((2 if noche else 15) if f else 300)


def bucle_escaneo():
    while True:
        try:
            for b in db().execute("SELECT id, cada_min, escaneada FROM bibliotecas WHERE activa=1").fetchall():
                ult = time.mktime(time.strptime(b["escaneada"], "%Y-%m-%d %H:%M:%S")) if b["escaneada"] else 0
                pronto = estado_srv["repasar"].get(b["id"])
                if pronto and time.time() >= pronto:
                    estado_srv["repasar"].pop(b["id"], None)      # lo que se saltó por recién copiado ya está quieto
                    escanear(b["id"])
                elif b["cada_min"] and time.time() - ult > b["cada_min"] * 60:
                    escanear(b["id"])
        except Exception:
            traceback.print_exc()
        time.sleep(60)


# ───────────────────────── reparto ─────────────────────────
ORDEN = {"grande": "a.size DESC", "pequeno": "a.size ASC", "ruta": "a.ruta", "antiguo": "a.fecha"}


def nodo_cfg(n):
    cfg = dict(NODO_CFG)
    cfg.update(json.loads(n["cfg"] or "{}"))
    return cfg


def espera_dias(prf, mtime, ahora=None):
    """«Esperar N días» del perfil (como el filtro de antigüedad de Tdarr): lo recién llegado no se convierte aún, por si
    Sonarr/Radarr lo cambian por otra versión o alguien lo está viendo. True = todavía no."""
    d = float((prf.get("condiciones") or {}).get("min_dias") or 0)
    return bool(d) and (ahora or time.time()) - (mtime or 0) < d * 86400


def max_dias():
    """Los días de espera más largos de todos los perfiles: lo que aún espera se pone al final del reparto."""
    m = 0.0
    for r in db().execute("SELECT datos FROM perfiles"):
        with contextlib.suppress(ValueError, TypeError, AttributeError):  # mejor esfuerzo: si no se puede, se sigue sin ello
            m = max(m, float((json.loads(r[0]).get("condiciones") or {}).get("min_dias") or 0))
    return m


def enlazado_ahora(ruta):
    try:
        return os.stat(ruta).st_nlink > 1
    except OSError:
        return False


def resolver_original(prf, ruta):
    """«original» en los idiomas de audio -> el idioma original según Sonarr/Radarr. Si no se sabe, se deja «original»
    y encoders.pistas conserva todos los audios (ante la duda, no se pierde ninguno)."""
    txt = str(prf.get("idiomas_audio") or "")
    if "original" not in txt.lower():
        return prf
    cod = ""
    for m, opts in activos("idioma_original"):
        cod = plugins.llamar(m, "idioma_original", ruta, opts) or ""
        if cod:
            break
    if not cod:
        return prf
    return dict(prf, idiomas_audio=re.sub(r"(?i)\boriginal\b", cod, txt))


def coger(n, libres):
    """El primer trabajo que este nodo puede hacer con sus huecos libres: primero se acaban los trozos empezados."""
    if ajuste("pausa"):
        return None
    cfg = nodo_cfg(n)
    caps = (json.loads(n["caps"] or "{}").get("codecs")) or {}
    permitidos = set(cfg.get("motores") or encoders.ENGINES)
    bibs = set(cfg.get("bibliotecas") or [])
    tr = cola.asignar_trozo(n, libres, lambda motor, codec: motor in permitidos and motor in caps.get(codec, []))
    if tr:
        return tr
    c = db()
    perfiles = {}
    tope = time.time() - max_dias() * 86400      # lo que aún espera sus días va detrás: no tapa a lo que ya puede ir
    filas = c.execute(f"""SELECT a.id, a.ruta, a.size, a.dur, a.info, a.solo_cpu, a.biblioteca, a.ajustes, a.mtime, a.prioridad, b.perfil
                          FROM archivos a JOIN bibliotecas b ON b.id=a.biblioteca WHERE a.estado='pendiente' AND b.activa=1
                          ORDER BY a.prioridad DESC, COALESCE(a.mtime,0) > ?, b.prioridad DESC,
                          {ORDEN.get(ajuste('orden'), 'a.size DESC')} LIMIT 300""", (tope,)).fetchall()
    for f in filas:
        if bibs and f["biblioteca"] not in bibs:
            continue
        if not os.path.exists(f["ruta"]):          # borrado o renombrado por fuera: no repartirlo en bucle
            cola.marcar(f["id"], "error", motivo=t("motivo.desaparecido", L()))
            continue
        prf = perfiles.get(f["perfil"]) or perfil_o_base(f["perfil"])
        perfiles[f["perfil"]] = prf
        aj = json.loads(f["ajustes"] or "{}") if f["ajustes"] else {}
        if aj.get("nodo") and aj["nodo"] != n["id"]:      # elegido para otro equipo
            continue
        if aj.get("unir"):            # los trozos ya están: se unen donde están los archivos (el nodo del servidor)
            if n["interno"] and max(libres.values() or [0]) >= 1:
                j = cola.asignar_union(f, n)
                if j:
                    return j
            continue
        if str(aj.get("perfil") or "").isdigit():
            prf = perfil(int(aj["perfil"])) or prf
        if aj:
            prf = perfil_archivo(prf, aj)
        if solo_audio(f):
            prf = perfil_solo_audio(prf)
        prf = resolver_original(prf, f["ruta"])
        if (prf.get("condiciones") or {}).get("saltar_enlazados") and enlazado_ahora(f["ruta"]):
            cola.marcar(f["id"], "ignorado", motivo=t("motivo.cond_enlazado", L()))     # el escaneo lo retoma al soltarse
            continue
        if espera_dias(prf, f["mtime"]) and not f["prioridad"]:     # subido de prioridad a mano: no espera
            continue
        copia = prf["codec"] == "copiar"
        if copia:               # sin recodificar: casi no gasta; vale cualquier hueco libre (GPU o CPU) de cualquier equipo
            gpus = [m for m in encoders.ENGINES if m != "cpu" and m in permitidos and any(m in v for v in caps.values())]
            prf = dict(prf, motores=(["cpu"] if "cpu" in permitidos else []) + gpus[:1], prueba=False, vmaf=False,
                       calidad_auto=False, max_ratio=9.99)
        for motor in prf["motores"]:
            if motor not in permitidos or (not copia and motor not in caps.get(prf["codec"], [])):
                continue
            if f["solo_cpu"] and motor != "cpu":
                continue
            if libres.get(cola.hueco(motor), 0) < 1:
                continue
            if not hay_sitio(f["ruta"], f["size"]):      # el convertido se escribe junto al original (como «cache full» de Tdarr)
                continue
            if not cola.asignar(f["id"], n, motor, f["ruta"], f["size"]):
                break
            return {"fid": f["id"], "ruta": f["ruta"], "size": f["size"], "dur": f["dur"], "motor": motor, "codec": prf["codec"],
                    "perfil": veredicto.efectivo(prf), "parte": cola.Trabajo(f["id"]).salida(f["ruta"]),
                    "equipo": not copia and not encoders.paso_activo(prf, "hdr10plus")   # los trozos no pasan por «tras»
                    and vale_equipo(n, f, aj, prf["codec"], motor)}
    return None


# ───────────────────────── en equipo: un archivo largo repartido en trozos ─────────────────────────
# El primer equipo hace la prueba (y la calidad a medida); si hay más equipos con el mismo motor, el servidor corta el vídeo
# en trozos de ~10 min por fotogramas clave (copia, sin recodificar) y cada equipo libre convierte uno. Al final el nodo del
# servidor los une con el audio, subtítulos y capítulos del original y pasa las mismas comprobaciones y VMAF de siempre.
# Mismo motor en todos los trozos: mezclar NVENC con AMF o CPU daría trozos que no se pueden unir.
SEG_TROZO = 600


def hay_sitio(ruta, size, minimo_gb=20):
    """¿Cabe el convertido junto al original? Peor caso: tan grande como el original, más un margen."""
    try:
        return shutil.disk_usage(os.path.dirname(ruta)).free > (size or 0) + minimo_gb * 1e9
    except OSError:
        return True                    # sin poder medirlo no se bloquea: el nodo fallará y lo dirá


def vale_equipo(n, f, aj, codec, motor):
    if ajuste("en_equipo") is False or not ajuste("nodo_interno") or aj.get("sin_equipo") or (f["dur"] or 0) < 2400:
        return False
    try:
        if json.loads(f["info"] or "{}").get("dv"):
            return False
    except ValueError:
        pass  # mejor esfuerzo: si no se puede, se sigue sin ello
    cad = int(ajuste("caduca_nodo") or 180)
    for o in db().execute("SELECT * FROM nodos WHERE estado='aceptado' AND id<>?", (n["id"],)).fetchall():
        caps = (json.loads(o["caps"] or "{}").get("codecs")) or {}
        if time.time() - (o["visto"] or 0) < cad and motor in caps.get(codec, []) \
                and motor in (nodo_cfg(o).get("motores") or encoders.ENGINES) and not nodos_vivo.get(o["id"], {}).get("drenando"):
            return True
    return False


def trocear(fid, prf, motor, codec, nodo):
    f = db().execute("SELECT ruta FROM archivos WHERE id=?", (fid,)).fetchone()
    if not f:
        return
    d = cola.carpeta_trozos(f["ruta"], fid)
    try:
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        lista = os.path.join(d, "lista.csv")
        r = subprocess.run([ffmpeg_bin(), "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-i", f["ruta"], "-map", "0:v:0",
                            "-c", "copy", "-f", "segment", "-segment_time", str(SEG_TROZO), "-reset_timestamps", "1",
                            "-segment_list", lista, "-segment_list_type", "csv", os.path.join(d, "s%03d.mkv")],
                           capture_output=True, text=True, errors="replace", timeout=3 * 3600)
        if r.returncode:
            raise RuntimeError(r.stderr[-300:])
        durs = []
        for lin in leer(lista).splitlines():
            x = lin.strip().split(",")
            if len(x) >= 3:
                durs.append(float(x[2]) - float(x[1]))
        if len(durs) < 2:
            raise RuntimeError("sale un solo trozo")
        if not db().execute("SELECT 1 FROM archivos WHERE id=? AND estado='troceando'", (fid,)).fetchone():
            shutil.rmtree(d, ignore_errors=True)     # se borró su biblioteca (o se canceló) mientras se cortaba
            return
        # la carpeta la crea el servidor (root): los equipos que escriben por SMB/NFS necesitan poder dejar ahí sus trozos
        st = os.stat(f["ruta"])
        for x in [d] + [os.path.join(d, y) for y in os.listdir(d)]:
            try:
                os.chown(x, st.st_uid, st.st_gid)
                os.chmod(x, 0o777 if x == d else 0o666)
            except (OSError, AttributeError):
                pass  # mejor esfuerzo: si no se puede, se sigue sin ello
        cola.en_equipo(fid, prf, motor, codec, durs)
        evento("info", t("ev.equipo", L(), nombre=os.path.basename(f["ruta"]), n=len(durs)), nodo)
    except Exception as e:
        log(f"trocear {fid}: {e}")
        cola.deshacer_equipo(fid, sin=True)


def latido(n, d):
    c = db()
    c.execute("UPDATE nodos SET visto=?, caps=COALESCE(?, caps), version=COALESCE(?, version) WHERE id=?",
              (time.time(), json.dumps(d["caps"]) if d.get("caps") else None, d.get("version"), n["id"]))
    nodos_vivo[n["id"]] = {"drenando": bool(d.get("drenando")), "auto": bool(d.get("auto_actualizar"))}
    cancelar = cola.progreso(n, d.get("trabajos") or [])
    ya = n["id"] in actualizar_ya
    actualizar_ya.discard(n["id"])
    return {"ok": True, "pausa": bool(ajuste("pausa")), "freno": estado_srv["freno"], "cfg": nodo_cfg(n), "cancelar": cancelar,
            "huella": huella(), "actualizar_ya": ya, "direcciones": direcciones()}


def resultado(n, d):
    j = cola.Trabajo.de_id(d["fid"])
    est = d["estado"]
    motivo = (d.get("motivo") or "")[:500]
    if j.es_trozo:
        r = cola.trozo_terminado(n, j.id, est)
        if r == "fracaso":
            f = db().execute("SELECT ruta FROM archivos WHERE id=?", (j.fid,)).fetchone()
            evento("info", t("ev.equipo_mal", L(), nombre=os.path.basename(f["ruta"]), motivo=motivos.para_evento(motivo, L())[:200]), n["nombre"])
        return {"ok": r not in (None, "incompleto"), **({"error": "entrega incompleta"} if r == "incompleto" else {})}
    fid = j.fid
    f = db().execute("SELECT * FROM archivos WHERE id=?", (fid,)).fetchone()
    if not f:
        return {"ok": False}
    if f["estado"] != "en_curso" or f["nodo"] != n["id"]:
        # entrega tardía de un equipo que lo perdió (caducó, se dio por atascado…): ya lo tiene otro o está hecho
        return {"ok": False, "error": "este trabajo ya no es de este equipo"}
    if est in ("entregado", "saltado", "error", "fallo"):      # módulos recién instalados: ¿sus pasos funcionan?
        modulos.resultado(d.get("extras"), est != "error", lambda x: evento("info", x))
    nombre = os.path.basename(f["ruta"])
    if est == "trocear":            # la prueba ya está hecha: el servidor corta y reparte
        if f["estado"] != "en_curso" or f["nodo"] != n["id"]:
            return {"ok": False}
        cola.a_trocear(fid)
        threading.Thread(target=trocear, args=(fid, d.get("perfil"), d.get("motor"), d.get("codec"), n["nombre"]), daemon=True).start()
        return {"ok": True}
    if cola.es_de_equipo(f):
        if est == "fallo":          # al unir: se repite entero en un solo equipo
            evento("info", t("ev.equipo_mal", L(), nombre=nombre, motivo=motivos.para_evento(motivo, L())[:200]), n["nombre"])
            cola.deshacer_equipo(fid, sin=True)
            return {"ok": True}
        if est != "devolver":
            cola.limpiar_equipo(fid)
    parte = j.salida(f["ruta"])
    if est == "entregado":
        if not os.path.isfile(parte) or (d.get("nuevo") and os.path.getsize(parte) != int(d["nuevo"])):
            cola.devolver(fid, motivo="entrega incompleta")
            return {"ok": False, "error": "entrega incompleta"}
        if a_revisar(f):              # alguien quiere verlo antes: espera en «Revisar» con el convertido aparte
            fotogramas(fid, f["ruta"], parte, f["dur"])
            cola.marcar(fid, "revisar", nuevo=d.get("nuevo"), vmaf=d.get("vmaf"), seg=d.get("seg"),
                        espera=json.dumps({"parte": parte, "nodo": {"id": n["id"], "nombre": n["nombre"]}, "d": d}))
            evento("info", t("ev.revisar", L(), nombre=nombre), n["nombre"], {"ruta": f["ruta"]})
            return {"ok": True}
        cola.marcar(fid, "cambiando")
        threading.Thread(target=cambiar, args=(fid, parte, n, d), daemon=True).start()
    elif est == "saltado":
        cola.marcar(fid, "saltado", nuevo=d.get("nuevo"), seg=d.get("seg"), vmaf=d.get("vmaf"), motivo=motivo)
        evento("saltado", t("ev.saltado", L(), nombre=nombre, motivo=motivos.para_evento(motivo, L())), n["nombre"], {"ruta": f["ruta"]})
    elif est == "solo_cpu":
        cola.devolver(fid, solo_cpu=1, motivo=motivo)
        clave = "ev.a_cpu_fallo" if ": ffmpeg" in (motivo or "") else "ev.a_cpu"   # se rompió ≠ no llega a la calidad
        evento("info", t(clave, L(), nombre=nombre, motivo=motivos.para_evento(motivo, L())[:100]), n["nombre"])
    elif est == "devolver":
        cola.devolver(fid, motivo=motivo or None)
    else:
        i = (f["intentos"] or 0) + 1
        final = i >= int(ajuste("max_intentos") or 2) or not os.path.exists(f["ruta"])
        cola.marcar(fid, "error" if final else "pendiente", intentos=i, motivo=motivo, nodo=None)
        evento("error", t("ev.error", L(), nombre=nombre, motivo=motivos.para_evento(motivo, L())[:300]), n["nombre"], {"ruta": f["ruta"]})
    return {"ok": True}


def a_revisar(f):
    """El archivo está marcado para revisar, o su perfil revisa todo antes de cambiar."""
    if f["revisar"]:
        return True
    b = db().execute("SELECT perfil FROM bibliotecas WHERE id=?", (f["biblioteca"],)).fetchone()
    return bool(b and (perfil(b["perfil"]) or {}).get("revisar"))


EDITOR = {}            # fid -> {"fase": tira|detectando|recortando, "pct", "error"}: lo que el editor está haciendo


def _editor_fase(fid, fase, **kw):
    if fase:
        EDITOR[fid] = {"fase": fase, **kw}
    else:
        EDITOR.pop(fid, None)


def editor_tira(fid):
    f = db().execute("SELECT * FROM archivos WHERE id=?", (fid,)).fetchone()
    from .common import config_dir
    dst = os.path.join(config_dir(), "fotos", f"tira-{fid}.jpg")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    _editor_fase(fid, "tira")
    try:
        editor.tira(f["ruta"], f["dur"] or 60, dst, hdr=bool(json.loads(f["info"] or "{}").get("hdr")))
        _editor_fase(fid, None)
    except Exception as e:
        _editor_fase(fid, "error", error=str(e)[:200])


def editor_detectar(fid):
    f = db().execute("SELECT * FROM archivos WHERE id=?", (fid,)).fetchone()
    _editor_fase(fid, "detectando", pct=0)
    try:
        pts, prop = editor.detectar(f["ruta"], f["dur"] or 0, lambda x: EDITOR.get(fid, {}).update(pct=round(x)))
        g = json.loads(f["cortes"] or "{}") if (f["cortes"] or "").startswith("{") else {}
        g.update(puntos=pts, propuestos=prop)
        db().execute("UPDATE archivos SET cortes=? WHERE id=?", (json.dumps(g), fid))
        _editor_fase(fid, None)
    except Exception as e:
        _editor_fase(fid, "error", error=str(e)[:200])


def editor_recortar(fid, cortes):
    """Quita los tramos del original (sin recodificar), lo pone en su sitio como hace cambiar() (papelera incluida)
    y el archivo vuelve a la cola con su nueva duración. Un convertido que esperaba revisión ya no vale: se borra."""
    c = db()
    f = c.execute("SELECT a.*, b.perfil AS bperfil FROM archivos a JOIN bibliotecas b ON b.id=a.biblioteca WHERE a.id=?", (fid,)).fetchone()
    ruta = f["ruta"]
    fmt = "mp4" if ruta.lower().endswith((".mp4", ".m4v", ".mov")) else "matroska"
    tmp = os.path.join(os.path.dirname(ruta), f".forjarr-corte-{fid}.tmp")
    _editor_fase(fid, "recortando")
    cola.marcar(fid, "recortando")
    try:
        esperado = editor.recortar(ruta, cortes, f["dur"], tmp, fmt)
        nueva = encoders.resumen(encoders.probe(tmp), os.path.getsize(tmp))["dur"]
        if abs(nueva - esperado) > 3 + 2 * len(cortes):
            raise RuntimeError(f"duración {nueva:.0f} s, se esperaban {esperado:.0f} s")
        st = os.stat(ruta)
        os.chmod(tmp, st.st_mode & 0o7777)
        with contextlib.suppress(AttributeError, OSError):  # mejor esfuerzo: si no se puede, se sigue sin ello
            os.chown(tmp, st.st_uid, st.st_gid)
        papelera = ajuste("papelera")
        if papelera:
            destino = en_papelera(papelera, ruta)
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            shutil.copy2(ruta, destino)
        os.replace(tmp, ruta)
    except Exception as e:
        if os.path.exists(tmp):
            os.remove(tmp)
        cola.marcar(fid, "pendiente", motivo=f"recortar: {e}"[:300])
        _editor_fase(fid, "error", error=str(e)[:200])
        return
    espera = json.loads(f["espera"] or "{}")
    # el convertido que esperaba revisión y lo que dejó a medias una conversión cancelada: ambos son de la versión sin cortar
    for vieja in {espera.get("parte"), cola.Trabajo(fid).salida(ruta)}:
        if vieja and os.path.exists(vieja):
            os.remove(vieja)
    c.execute("UPDATE archivos SET espera=NULL, cortes=NULL WHERE id=?", (fid,))
    bib = c.execute("SELECT * FROM bibliotecas WHERE id=?", (f["biblioteca"],)).fetchone()
    alta(c, bib, ruta, perfil_o_base(f["bperfil"]))
    _editor_fase(fid, None)
    evento("info", t("ev.recortado", L(), nombre=os.path.basename(ruta), n=len(cortes),
                     s=int(f["dur"] - esperado)), "", {"ruta": ruta})


OCUPADO = ("en_curso", "cambiando", "troceando", "equipo", "recortando")


def metadatos(fid, accion, fuente=None, dv=True, hdr10plus=True):
    """Acciones de la ficha sobre el archivo tal como está en la biblioteca, sin recodificar: Dolby Vision 7 → 8.1, o
    copiar el Dolby Vision/HDR10+ de otro archivo del mismo vídeo. dovi.py solo sustituye si todo cuadra."""
    from . import dovi
    c = db()
    f = c.execute("SELECT * FROM archivos WHERE id=?", (fid,)).fetchone()
    ruta, info = f["ruta"], json.loads(f["info"] or "{}")
    _editor_fase(fid, "metadatos")
    try:
        info = info | encoders.resumen(encoders.probe(ruta), os.path.getsize(ruta))   # el de ahora, no el de antes de convertir
        if accion == "dv81":
            dovi.a_81(ruta, info)
            hecho = ["Dolby Vision 8.1"]
        else:
            info_f = encoders.resumen(encoders.probe(fuente), os.path.getsize(fuente))
            hecho = dovi.copiar(fuente, ruta, info_f, info, dv=dv, hdr10plus=hdr10plus)
        size = os.path.getsize(ruta)
        nueva = encoders.resumen(encoders.probe(ruta), size)
        c.execute("UPDATE archivos SET info=?, size=? WHERE id=?", (json.dumps(info | nueva), size, fid))
    except Exception as e:
        _editor_fase(fid, "error", error=str(e)[:200])
        evento("error", t("ev.meta_mal", L(), nombre=os.path.basename(ruta), e=str(e)[:200]), "", {"ruta": ruta})
        return
    _editor_fase(fid, None)
    evento("info", t("ev.meta_hecho", L(), nombre=os.path.basename(ruta), que=", ".join(hecho)), "", {"ruta": ruta})


def revision(fid, accion):
    """Aprobar (se cambia como siempre) o quedarse el original (el convertido se borra y no se vuelve a intentar)."""
    f = db().execute("SELECT * FROM archivos WHERE id=?", (fid,)).fetchone()
    if not f or f["estado"] != "revisar":
        return {"ok": False}
    e = json.loads(f["espera"] or "{}")
    parte = e.get("parte") or ""
    if accion == "aprobar":
        if not os.path.isfile(parte):
            cola.marcar(fid, "pendiente", espera=None, motivo="revisar: el convertido ya no está")
            return {"ok": False}
        cola.marcar(fid, "cambiando", espera=None, revisar=0)
        threading.Thread(target=cambiar, args=(fid, parte, e.get("nodo") or {"id": None, "nombre": "?"}, e.get("d") or {}),
                         daemon=True).start()
    else:
        if os.path.isfile(parte):
            os.remove(parte)
        cola.marcar(fid, "ignorado", espera=None, revisar=0, motivo=t("motivo.revisado", L()))
    return {"ok": True}


def fotogramas(fid, viejo, parte, dur):
    """Un fotograma del original y otro del convertido en el mismo instante, para compararlos en la ficha del archivo."""
    try:
        from .common import config_dir, ffmpeg_bin
        dst = os.path.join(config_dir(), "fotos")
        os.makedirs(dst, exist_ok=True)
        ss = f"{max(1.0, (dur or 60) * 0.37):.2f}"
        for k, src in (("a", viejo), ("d", parte)):
            subprocess.run([ffmpeg_bin(), "-hide_banner", "-loglevel", "error", "-y", "-ss", ss, "-i", src, "-frames:v", "1",
                            "-vf", "scale=1280:-2", "-q:v", "3", os.path.join(dst, f"{fid}-{k}.jpg")], timeout=60, capture_output=True)
    except Exception as e:
        log(f"fotogramas {fid}: {e}")


def en_papelera(papelera, viejo, dia=None):
    """Dónde va el original en la papelera. En Windows también vale con el original en otra unidad (relpath fallaba)."""
    unidad, resto = os.path.splitdrive(viejo)
    unidad = unidad.replace(":", "").strip("\\/").replace("\\", "_").replace("/", "_")
    return os.path.join(papelera, dia or time.strftime("%Y%m%d"), *([unidad] if unidad else []), resto.lstrip("\\/"))


def sustituir(viejo, nuevo, parte, papelera=""):
    """Pone «parte» en lugar de «viejo». Si falla a medias, el original vuelve a su sitio y se lanza el error."""
    if papelera:
        destino = en_papelera(papelera, viejo)
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        shutil.move(viejo, destino)
        try:
            os.replace(parte, nuevo)
        except OSError:
            shutil.move(destino, viejo)
            raise
    elif nuevo == viejo:
        os.replace(parte, nuevo)            # atómico: en ningún momento falta el archivo
    else:
        os.replace(parte, nuevo)
        try:
            os.remove(viejo)
        except OSError as e:                # el nuevo ya está; el viejo sobra pero no se pierde nada
            log(f"no se pudo quitar {os.path.basename(viejo)}: {e}")


def cambiar(fid, parte, n, d):
    """Pone el archivo nuevo en lugar del original: permisos del original, plugins antes/después, original a la papelera
    o borrado. Si algo falla antes de tocar el original, el original queda intacto y el archivo vuelve a la cola."""
    f = db().execute("SELECT a.*, b.perfil, b.nombre AS bib FROM archivos a JOIN bibliotecas b ON b.id=a.biblioteca WHERE a.id=?",
                     (fid,)).fetchone()
    if not f:                       # su biblioteca se borró mientras se convertía: el original no se toca
        with contextlib.suppress(OSError):  # mejor esfuerzo: si no se puede, se sigue sin ello
            os.remove(parte)
        cola.marcar(fid, "error", motivo="cambiar: la biblioteca ya no existe", nodo=None)
        return
    viejo = f["ruta"]
    prf = perfil_o_base(f["perfil"])
    if solo_audio(f):
        prf = perfil_solo_audio(prf)
    if prf.get("conservar_nombre"):     # mismo nombre (solo cambia la extensión si cambia el contenedor): las *arr no ven nada nuevo
        nuevo = os.path.splitext(viejo)[0] + "." + (prf.get("contenedor") or "mkv")
    else:
        nuevo = os.path.join(os.path.dirname(viejo), encoders.nombre_nuevo(os.path.basename(viejo), prf["codec"],
                                                                             prf.get("contenedor") or "mkv", prf.get("etiqueta")))
    if json.loads(f["info"] or "{}").get("hdr") and encoders.paso_activo(prf, "sdr"):
        nuevo = os.path.join(os.path.dirname(nuevo), encoders.sin_hdr(os.path.basename(nuevo)))
    elif json.loads(f["info"] or "{}").get("dv") and not encoders.conserva_dv(prf) and not prf.get("conservar_nombre"):
        nuevo = os.path.join(os.path.dirname(nuevo), encoders.sin_dv(os.path.basename(nuevo)))   # sale sin Dolby Vision
    ctx = {"viejo": viejo, "nuevo": nuevo, "info": json.loads(f["info"] or "{}"), "biblioteca": f["bib"], "datos": {}}
    try:
        if nuevo != viejo and os.path.exists(nuevo):
            raise RuntimeError(f"ya existe {os.path.basename(nuevo)}")
        if not os.path.exists(viejo):
            raise RuntimeError("el original ya no está")
        for m, opts in activos("antes_de_cambiar"):
            plugins.llamar(m, "antes_de_cambiar", ctx, opts)
        fotogramas(fid, viejo, parte, f["dur"])
        st = os.stat(viejo)
        os.chmod(parte, st.st_mode & 0o7777)
        with contextlib.suppress(AttributeError, OSError):  # mejor esfuerzo: si no se puede, se sigue sin ello
            os.chown(parte, st.st_uid, st.st_gid)
        # «conservar fecha» (como Tdarr): Emby/Jellyfin no lo suben a «recién añadido» ni las *arr lo ven como nuevo
        os.utime(parte, (st.st_atime, st.st_mtime) if prf.get("conservar_fecha") else None)
    except Exception as e:
        with contextlib.suppress(OSError):  # mejor esfuerzo: si no se puede, se sigue sin ello
            os.remove(parte)
        cola.marcar(fid, "pendiente" if "ya no está" not in str(e) else "error", motivo=f"cambiar: {e}"[:300], nodo=None)
        evento("error", t("ev.error", L(), nombre=os.path.basename(viejo), motivo=motivos.para_evento(e, L())), n["nombre"])
        return
    from . import pasos
    for x, fn in pasos.activos(prf, "archivo"):        # p. ej. subtítulos a .srt aparte, sacados del original
        try:
            fn(x, {"viejo": viejo, "nuevo": nuevo, "perfil": prf})
        except Exception as e:
            log(f"{x.get('id')} en {os.path.basename(viejo)}: {e}")
    try:        # Dolby Vision / HDR10+ que el codificador no conserva: del original al nuevo, sin recodificar
        metidos = dovi.poner(viejo, parte, ctx["info"], prf)
        if metidos:
            evento("info", t("ev.metadatos", L(), nombre=os.path.basename(viejo), que=", ".join(metidos)), n["nombre"])
    except Exception as e:      # el original se queda: mejor sin convertir que convertido sin lo que se pidió conservar
        with contextlib.suppress(OSError):  # mejor esfuerzo: si no se puede, se sigue sin ello
            os.remove(parte)
        cola.marcar(fid, "error", motivo=f"metadatos: {e}"[:300], nodo=None)
        evento("error", t("ev.error", L(), nombre=os.path.basename(viejo), motivo=motivos.para_evento(e, L())), n["nombre"])
        return
    papelera = ajuste("papelera")
    try:
        sustituir(viejo, nuevo, parte, papelera)
    except OSError as e:            # el original sigue (o ha vuelto) en su sitio: no se queda colgado en «cambiando»
        cola.marcar(fid, "error", motivo=f"cambiar: {e}"[:300], nodo=None)
        evento("error", t("ev.error", L(), nombre=os.path.basename(viejo), motivo=motivos.para_evento(e, L())), n["nombre"])
        return
    try:
        ctx["subtitulos"] = subtitulos_externos(viejo, nuevo)
    except OSError as e:
        log(f"subtítulos de {os.path.basename(viejo)}: {e}")
    tam = os.path.getsize(nuevo)
    cola.hecho(fid, ruta=nuevo, original=viejo, nuevo=tam, vmaf=d.get("vmaf"), seg=d.get("seg"), codec=f["codec"] if prf["codec"] == "copiar" else prf["codec"],
               mtime=os.path.getmtime(nuevo), stats=1)
    q = f" · VMAF {d['vmaf']:.1f}" if d.get("vmaf") else ""
    evento("hecho", t("ev.hecho", L(), nombre=os.path.basename(nuevo), a=gb(f["size"]), d=gb(tam), p=f"{tam / max(f['size'], 1):.0%}") +
           f"{q} · {f['motor']} · {int(d.get('seg') or 0) // 60} min", n["nombre"],
           {"ruta": nuevo, "original": viejo, "antes": f["size"], "despues": tam, "vmaf": d.get("vmaf")})
    for m, opts in activos("despues_de_cambiar"):
        plugins.llamar(m, "despues_de_cambiar", ctx, opts)
    if ctx.get("renombrado") and os.path.isfile(ctx["renombrado"]):     # Sonarr/Radarr le puso el nombre con el códec nuevo
        c = db()
        c.execute("DELETE FROM archivos WHERE ruta=? AND id<>?", (ctx["renombrado"], fid))     # si el escaneo se adelantó
        c.execute("UPDATE archivos SET ruta=? WHERE id=?", (ctx["renombrado"], fid))
        for m, opts in activos("despues_de_cambiar"):
            if m.PLUGIN["id"] == "servidor_multimedia":
                plugins.llamar(m, "despues_de_cambiar", dict(ctx, viejo=ctx["nuevo"], nuevo=ctx["renombrado"]), opts)


def copia_bd(quedan=7):
    """Copia diaria de la base (API de copia de SQLite: coherente aunque se esté escribiendo). Se guardan 7 días."""
    import sqlite3
    d = os.path.join(config_dir(), "copias")
    os.makedirs(d, exist_ok=True)
    destino = sqlite3.connect(os.path.join(d, time.strftime("forjarr-%Y%m%d.db")))
    try:
        db().backup(destino)
    finally:
        destino.close()
    for viejo in sorted(x for x in os.listdir(d) if x.startswith("forjarr-") and x.endswith(".db"))[:-quedan]:
        os.remove(os.path.join(d, viejo))


def vigilar():
    """Nodos sin latido -> lo suyo a la cola. Plugins «ocupado» -> freno. Resumen diario."""
    # Los que ya llevaban tiempo apagados al arrancar no se vuelven a anunciar en cada reinicio
    try:
        cad0 = int(ajuste("caduca_nodo") or 180)
        avisado = {r["id"] for r in db().execute("SELECT id, visto FROM nodos").fetchall() if time.time() - (r["visto"] or 0) > cad0}
    except Exception:
        avisado = set()
    while True:
        try:
            c = db()
            cad = int(ajuste("caduca_nodo") or 180)
            for n in c.execute("SELECT * FROM nodos WHERE estado='aceptado'").fetchall():
                if time.time() - (n["visto"] or 0) > cad:
                    filas = cola.devolver_del_nodo(n["id"])
                    if n["id"] not in avisado and n["visto"]:
                        if filas:   # qué vuelve a la cola, por nombre (una línea por archivo)
                            evento("nodo", t("ev.desconectado", L(), nombre=n["nombre"], n=len(filas)) + chr(10) +
                                   chr(10).join(os.path.basename(r) for r in filas), n["nombre"])
                        else:
                            evento("nodo", t("ev.desconectado_libre", L(), nombre=n["nombre"]), n["nombre"])
                    avisado.add(n["id"])
                elif n["id"] in avisado:
                    avisado.discard(n["id"])
                    evento("nodo", t("ev.conectado", L(), nombre=n["nombre"]), n["nombre"])
            freno = None
            for m, opts in activos("ocupado"):
                freno = plugins.llamar(m, "ocupado", opts)
                if freno:
                    break
            if bool(freno) != bool(estado_srv["freno"]):     # solo al empezar y al acabar (no por cada espectador más)
                evento("info", freno if freno else t("ev.sin_freno", L()))
            estado_srv["freno"] = freno
            hoy = time.strftime("%Y-%m-%d")
            if time.localtime().tm_hour >= int(ajuste("resumen_hora") or 9) and ajuste("resumen_dia") != hoy:
                poner("resumen_dia", hoy)
                evento("resumen", "<b>" + t("res.titulo", L()) + "</b>\n" + "\n".join(resumen_txt()))
            if ajuste("copia_dia") != hoy:
                poner("copia_dia", hoy)
                copia_bd()
            c.execute("DELETE FROM eventos WHERE fecha < ?", (time.strftime("%Y-%m-%d", time.localtime(time.time() - 30 * 86400)),))
            cola.barrer_restos()
        except Exception:
            traceback.print_exc()
        time.sleep(30)


# ───────────────────────── estado ─────────────────────────
def totales():
    c = db()
    por = {r["estado"]: dict(r) for r in c.execute(
        "SELECT estado, COUNT(*) n, SUM(size) b, SUM(COALESCE(nuevo,0)) nb FROM archivos GROUP BY estado")}
    g = lambda e, k="n": (por.get(e) or {}).get(k) or 0
    h24 = c.execute("SELECT COUNT(*) n, SUM(size) b FROM archivos WHERE estado IN ('hecho','saltado') AND fecha >= ?",
                    (time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 86400)),)).fetchone()
    faltan = sum(g(e, "b") for e in cola.FALTAN)
    # fin estimado con los equipos que están conectados ahora: lo que cada uno ha hecho al día en la última semana
    cad = int(ajuste("caduca_nodo") or 180)
    vivos_ = [r["id"] for r in c.execute("SELECT id, visto FROM nodos WHERE estado='aceptado'") if time.time() - (r["visto"] or 0) < cad]
    al_dia = 0
    if vivos_:
        # por equipo: lo mayor entre su último día y su media de la semana (si estuvo apagado unos días no le penaliza)
        hace = lambda seg: time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - seg))
        for r in c.execute(f"""SELECT nodo, SUM(CASE WHEN fecha >= ? THEN size ELSE 0 END) d1, SUM(size) d7 FROM archivos
                               WHERE estado IN ('hecho','saltado') AND fecha >= ? AND nodo IN ({','.join('?' * len(vivos_))})
                               GROUP BY nodo""", (hace(86400), hace(7 * 86400), *vivos_)):
            al_dia += max(r["d1"] or 0, (r["d7"] or 0) / 7)
    ritmo = al_dia or h24["b"] or 0
    return {"por_estado": {k: v["n"] for k, v in por.items()}, "ahorro": g("hecho", "b") - g("hecho", "nb"),
            "antes": g("hecho", "b"), "despues": g("hecho", "nb"), "faltan_bytes": faltan,
            "faltan": sum(g(e) for e in cola.FALTAN), "ritmo_24h": h24["n"] or 0,
            "dias": round(faltan / ritmo, 1) if ritmo and faltan else None, "equipos_fin": len(vivos_)}


def resumen_txt():
    tt = totales()
    pe = tt["por_estado"]
    l = [t("res.linea1", L(), hechos=pe.get("hecho", 0), faltan=tt["faltan"], tb=f"{tt['faltan_bytes'] / 1e12:.2f}"),
         t("res.ahorro", L(), tb=f"{tt['ahorro'] / 1e12:.2f}") + (" · " + t("res.dias", L(), dias=round(tt["dias"]))
                                                                  if tt["dias"] else ""),
         t("res.otros", L(), saltados=pe.get("saltado", 0), errores=pe.get("error", 0))]
    ns = db().execute("SELECT nombre, visto FROM nodos WHERE estado='aceptado'").fetchall()
    l.append(" · ".join(f"{n['nombre']} {'conectado' if time.time() - (n['visto'] or 0) < 180 else 'desconectado'}" for n in ns))
    return l


def nodos_lista():
    out = []
    for n in db().execute("SELECT * FROM nodos ORDER BY interno DESC, nombre").fetchall():
        out.append({"id": n["id"], "nombre": n["nombre"], "estado": n["estado"], "ip": n["ip"], "version": n["version"],
                    "interno": bool(n["interno"]), "conectado": time.time() - (n["visto"] or 0) < int(ajuste("caduca_nodo") or 180),
                    "hace": int(time.time() - (n["visto"] or 0)), "caps": json.loads(n["caps"] or "{}"), "cfg": nodo_cfg(n),
                    "al_dia": bool(n["interno"]) or (n["version"] or "").endswith("+" + huella()),
                    "auto": nodos_vivo.get(n["id"], {}).get("auto", False),
                    "drenando": nodos_vivo.get(n["id"], {}).get("drenando", False)})
    return out


_mapa = {"t": 0, "v": []}


def mapa_actividad():
    """Conversiones terminadas por día de la semana y hora en las últimas 4 semanas (7×24)."""
    if time.time() - _mapa["t"] > 300:
        m = [[0] * 24 for _ in range(7)]
        for r in db().execute("SELECT fecha FROM archivos WHERE estado='hecho' AND fecha >= ?",
                              (time.strftime("%Y-%m-%d", time.localtime(time.time() - 28 * 86400)),)):
            try:
                tt = time.strptime(r["fecha"][:16], "%Y-%m-%d %H:%M")
                m[tt.tm_wday][tt.tm_hour] += 1
            except ValueError:
                pass  # mejor esfuerzo: si no se puede, se sigue sin ello
        _mapa.update(t=time.time(), v=m)
    return _mapa["v"]


def estado():
    c = db()
    dias = [dict(r) for r in c.execute("""SELECT substr(fecha,1,10) dia, COUNT(*) n, SUM(size) antes, SUM(nuevo) despues
        FROM archivos WHERE estado='hecho' AND fecha >= ? GROUP BY dia ORDER BY dia""",
                                         (time.strftime("%Y-%m-%d", time.localtime(time.time() - 13 * 86400)),))]
    por_motor = [dict(r) for r in c.execute("""SELECT motor, COUNT(*) n, SUM(size) antes, SUM(nuevo) despues, AVG(vmaf) vmaf
        FROM archivos WHERE estado='hecho' GROUP BY motor""")]
    ev = [dict(r) for r in c.execute("SELECT id, fecha, nodo, tipo, texto FROM eventos ORDER BY id DESC LIMIT 50")]
    trab = cola.en_directo()
    return {"ahora": ahora(), "version": VERSION, "totales": totales(), "trabajos": trab, "nodos": nodos_lista(), "dias": dias,
            "por_motor": por_motor, "eventos": ev, "mapa": mapa_actividad(), "pausa": bool(ajuste("pausa")), "freno": estado_srv["freno"],
            "escaneando": {str(k): v for k, v in estado_srv["escaneando"].items()},
            "salud": {str(k): v for k, v in estado_srv["salud"].items()},
            "lan": next((x for x in direcciones() if x.startswith("http://")), None)}   # para las líneas de instalar nodo


# ───────────────────────── nodos: alta ─────────────────────────
def invitacion_nueva(horas=24):
    """Código de un solo uso para que un equipo de fuera de casa se una como nodo."""
    inv = {k: v for k, v in (ajuste("invitaciones") or {}).items() if v > time.time()}
    cod = secrets.token_urlsafe(9)
    inv[cod] = time.time() + horas * 3600
    poner("invitaciones", inv)
    return cod


def invitacion_valida(cod, gastar=False):
    inv = ajuste("invitaciones") or {}
    ok = bool(cod) and inv.get(str(cod), 0) > time.time()
    if ok and gastar:
        inv.pop(str(cod), None)
        poner("invitaciones", inv)
    return ok


def ip_tailscale():
    """La IP de este equipo en Tailscale/Headscale (100.64.0.0/10), si la tiene: la ruta hacia 100.100.100.100 sale por ella."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as so:
            so.connect(("100.100.100.100", 53))
            ip = so.getsockname()[0]
        return ip if ipaddress.ip_address(ip) in ipaddress.ip_network("100.64.0.0/10") else ""
    except OSError:
        return ""


def ips_wireguard():
    """[(ip, red)] de las interfaces WireGuard de este equipo (wg0… de Unraid u otras)."""
    out = []
    try:
        import fcntl
        import struct
        for nombre in sorted(os.listdir("/sys/class/net")):
            if not nombre.startswith("wg"):
                continue
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as so:
                pk = struct.pack("256s", nombre[:15].encode())
                try:
                    ip = socket.inet_ntoa(fcntl.ioctl(so.fileno(), 0x8915, pk)[20:24])
                    mask = socket.inet_ntoa(fcntl.ioctl(so.fileno(), 0x891b, pk)[20:24])
                except OSError:
                    continue
                red = ipaddress.ip_interface(f"{ip}/{mask}").network
                if red.prefixlen == 32:         # Unraid pone /32 en wg0 y rutas aparte para cada peer: se toma su /24
                    red = ipaddress.ip_interface(f"{ip}/24").network
                out.append((ip, str(red)))
    except (ImportError, OSError):
        pass  # mejor esfuerzo: si no se puede, se sigue sin ello
    return out


def ip_lan():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as so:
            so.connect(("192.0.2.1", 9))
            return so.getsockname()[0]
    except OSError:
        return ""


_dirs = {"t": 0, "v": []}


def direcciones():
    """Todas las direcciones por las que se llega a este servidor; los nodos las guardan y cambian solos si una cae."""
    if time.time() - _dirs["t"] > 60:
        v = [ip_lan(), ip_tailscale()] + [ip for ip, _ in ips_wireguard()]
        v = [f"http://{ip}:{HTTP_PORT}" for ip in v if ip and not ip.startswith("127.")]
        if ajuste("url_publica"):
            v.append(ajuste("url_publica").rstrip("/"))
        _dirs.update(t=time.time(), v=list(dict.fromkeys(v)))
    return _dirs["v"]


def de_tailscale(ip):
    """¿Viene por un túnel (Tailscale/Headscale o WireGuard)? Entonces es de fuera de casa: hace falta invitación."""
    try:
        a = ipaddress.ip_address(ip)
        return a in ipaddress.ip_network("100.64.0.0/10") or any(a in ipaddress.ip_network(r) for _, r in ips_wireguard())
    except ValueError:
        return False


def hola(d, ip, externo=False):
    nid = re.sub(r"[^A-Za-z0-9_-]", "", str(d.get("id") or ""))[:64]
    if not nid:
        return {"error": "id"}
    c = db()
    n = c.execute("SELECT * FROM nodos WHERE id=?", (nid,)).fetchone()
    nombre = str(d.get("nombre") or nid)[:40]
    if not n:
        if invitacion_valida(d.get("invita"), gastar=True):
            est = "aceptado"
        elif externo:          # desde internet solo se entra con invitación
            return {"estado": "rechazado", "error": "invitacion"}
        else:
            est = "aceptado" if ajuste("auto_aceptar") else "pendiente"
        c.execute("INSERT INTO nodos(id,nombre,token,estado,caps,cfg,visto,ip,version) VALUES(?,?,?,?,?,?,?,?,?)",
                  (nid, nombre, secrets.token_hex(24), est, json.dumps(d.get("caps") or {}), json.dumps(NODO_CFG), time.time(), ip,
                   d.get("version")))
        evento("nodo", t("ev.nodo_nuevo" if est == "pendiente" else "ev.nodo_aceptado", L(), nombre=nombre, ip=ip), nombre)
        n = c.execute("SELECT * FROM nodos WHERE id=?", (nid,)).fetchone()
    else:
        c.execute("UPDATE nodos SET ip=?, version=?, caps=?, visto=? WHERE id=?",
                  (ip, d.get("version"), json.dumps(d.get("caps") or json.loads(n["caps"] or "{}")), time.time(), nid))
    if n["estado"] == "aceptado":
        return {"estado": "aceptado", "token": n["token"], "nombre": n["nombre"]}
    return {"estado": n["estado"]}


_zip = None


def codigo_zip():
    """forjarr-main/forjarr/… como el zip de GitHub: así el nodo queda con el mismo código que el servidor."""
    global _zip
    if _zip is None:
        import io, zipfile
        m = io.BytesIO()
        with zipfile.ZipFile(m, "w", zipfile.ZIP_DEFLATED) as z:
            for raiz, dirs, fichs in os.walk(AQUI):
                dirs[:] = [x for x in dirs if x != "__pycache__"]
                for f in fichs:
                    if not f.endswith((".pyc", ".pyo")):
                        ab = os.path.join(raiz, f)
                        z.write(ab, "forjarr-main/forjarr/" + os.path.relpath(ab, AQUI).replace(os.sep, "/"))
            ext = os.path.join(config_dir(), "pasos")              # módulos instalados aparte: a pasos/extra del nodo
            for f in sorted(os.listdir(ext)) if os.path.isdir(ext) else []:
                if f.endswith(".py") and not f.startswith((".", "_")):
                    z.write(os.path.join(ext, f), "forjarr-main/forjarr/pasos/extra/" + f)
        _zip = m.getvalue()
    return _zip


def probar_perfil(prf, q=""):
    """Convierte 15 s de un vídeo real con el perfil (sin guardarlo) y dice qué pistas salen y cuánto ocuparía."""
    c = db()
    q = (q or "").strip()
    f = (c.execute("SELECT id, ruta, size, dur FROM archivos WHERE ruta LIKE ? ORDER BY size DESC LIMIT 1", (f"%{q}%",)).fetchone() if q
         else c.execute("SELECT id, ruta, size, dur FROM archivos ORDER BY estado='pendiente' DESC, size DESC LIMIT 1").fetchone())
    # sin búsqueda vale cualquiera: si no queda nada pendiente, «no encuentro ningún vídeo con ese nombre» confundía
    if not f or not os.path.exists(f["ruta"]):
        return {"ok": False, "motivo": t("prb.sin_archivo", L())}
    p = encoders.probe(f["ruta"])
    n = c.execute("SELECT caps FROM nodos WHERE interno=1").fetchone()
    caps = (json.loads(n["caps"] or "{}").get("codecs") if n else None) or {}
    codec = prf.get("codec") or "hevc"
    motor = next((m for m in prf.get("motores") or [] if m in caps.get(codec, [])), "cpu")
    d = os.path.join(tempfile.gettempdir(), "forjarr")
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, "prueba_perfil." + (prf.get("contenedor") or "mkv"))
    cmd = encoders.comando(f["ruta"], out, p, codec, motor, prf, os.path.join(d, "prueba_perfil.prog"))[0]
    dur = float((p.get("format") or {}).get("duration") or f["dur"] or 0)
    ss, largo = (min(300.0, dur / 3) if dur > 60 else 0.0), 15
    k = cmd.index(f["ruta"]) - 1                 # el «-i» del original
    cmd = cmd[:k] + ["-ss", f"{ss:.1f}"] + cmd[k:-1] + ["-t", str(largo), cmd[-1]]
    def pistas(pp):
        r = []
        for x in pp.get("streams", []):
            if x.get("codec_type") in ("video", "audio", "subtitle"):
                tg, dp = x.get("tags") or {}, x.get("disposition") or {}
                r.append({"tipo": x["codec_type"], "codec": x.get("codec_name"), "perfil": x.get("profile") or "", "canales": x.get("channels"),
                          "alto": x.get("height"), "idioma": tg.get("language") or "", "titulo": tg.get("title") or "", "defecto": bool(dp.get("default"))})
        return r
    t0 = time.time()
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if r.returncode or not os.path.exists(out):
            return {"ok": False, "motivo": (r.stderr or "ffmpeg")[-600:], "archivo": os.path.basename(f["ruta"]), "motor": motor, "cmd": cmd}
        sale = encoders.probe(out)
        est = os.path.getsize(out) / largo * dur if dur and codec != "copiar" else 0     # sin recodificar: casi igual
        return {"ok": True, "archivo": os.path.basename(f["ruta"]), "motor": motor, "seg": round(time.time() - t0, 1), "antes": pistas(p), "despues": pistas(sale),
                "size": f["size"], "estimado": est, "cmd": cmd}
    finally:
        with contextlib.suppress(OSError):
            os.remove(out)


def nodo_interno():
    """El servidor se apunta a sí mismo como nodo (si el ajuste lo permite)."""
    from . import node
    nid = "interno"
    c = db()
    if not c.execute("SELECT 1 FROM nodos WHERE id=?", (nid,)).fetchone():
        cfg = dict(NODO_CFG)
        c.execute("INSERT INTO nodos(id,nombre,token,estado,caps,cfg,visto,ip,version,interno) VALUES(?,?,?,?,?,?,?,?,?,1)",
                  (nid, ajuste("nombre") or "Forjarr", secrets.token_hex(24), "aceptado", "{}", json.dumps(cfg), time.time(),
                   "127.0.0.1", VERSION))
    tok = c.execute("SELECT token FROM nodos WHERE id=?", (nid,)).fetchone()[0]
    node.Nodo(f"http://127.0.0.1:{HTTP_PORT}", nid=nid, token=tok, nombre=ajuste("nombre") or "Forjarr", interno=True).arrancar()


# ───────────────────────── HTTP ─────────────────────────
class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "Forjarr"

    def log_message(self, *a):
        pass

    def _json(self, v, code=200):
        b = json.dumps(v, ensure_ascii=False, default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _cuerpo(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}") if n else {}

    def _ip(self):
        return self.client_address[0]

    def _externo(self):
        """Llega por el proxy (Caddy añade X-Forwarded-For): es alguien de fuera de casa."""
        return bool(self.headers.get("X-Forwarded-For"))

    def _sesion_ok(self):
        if not ajuste("clave"):
            return not self._externo()      # sin contraseña, solo desde la red de casa
        if self.headers.get("X-Api-Key") and self.headers.get("X-Api-Key") == ajuste("api_key"):
            return True
        ck = http.cookies.SimpleCookie(self.headers.get("Cookie") or "")
        s = ck.get("forjarr")
        return bool(s and sesiones.get(s.value, 0) > time.time())

    def _nodo(self):
        nid, tok = self.headers.get("X-Forjarr-Nodo"), self.headers.get("X-Forjarr-Token")
        if not nid or not tok:
            return None
        n = db().execute("SELECT * FROM nodos WHERE id=? AND estado='aceptado'", (nid,)).fetchone()
        return n if n and secrets.compare_digest(n["token"], tok) else None

    def _estatico(self, ruta):
        if ruta in ("", "/"):
            ruta = "/index.html"
        if ruta == "/i18n/index.json":
            return self._json(idiomas())
        if ruta.startswith("/i18n/"):
            f = os.path.join(I18N, os.path.basename(ruta))
        else:
            try:
                f = dentro(WEB, ruta.lstrip("/"))
            except ValueError:
                return self._json({"error": "no"}, 404)
        if not os.path.isfile(f):
            f = os.path.join(WEB, "index.html")
        b = leer(f, True)
        if f.endswith("index.html"):   # tras actualizar, el navegador pide el CSS/JS nuevos y no tira de caché
            b = b.replace(b'href="style.css"', f'href="style.css?v={VERSION}-{int(os.path.getmtime(os.path.join(WEB, "style.css")))}"'.encode())                  .replace(b'src="app.js"', f'src="app.js?v={VERSION}-{int(os.path.getmtime(os.path.join(WEB, "app.js")))}"'.encode())
        self.send_response(200)
        self.send_header("Content-Type", (mimetypes.guess_type(f)[0] or "application/octet-stream") +
                         ("; charset=utf-8" if f.endswith((".html", ".js", ".css", ".json", ".svg")) else ""))
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(b)

    # ── GET
    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        p = u.path
        try:
            if p.startswith("/api/nodo/fuente/"):
                n = self._nodo()
                if not n:
                    return self._json({"error": "token"}, 401)
                return self._fuente(int(p.rsplit("/", 1)[1]))
            if p == "/nodo.zip":                 # el código de este servidor, para instalar o actualizar nodos (es público)
                b = codigo_zip()
                self.send_response(200)
                self.send_header("Content-Type", "application/zip")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)
                return None
            if p == "/nodo.ps1":                 # instalador de Windows con la dirección de este servidor ya puesta
                host = self.headers.get("Host") or f"{self.server.server_address[0]}:{HTTP_PORT}"
                proto = self.headers.get("X-Forwarded-Proto") or "http"
                inv = q.get("invita") or ""
                if self._externo() and not invitacion_valida(inv):
                    return self._json({"error": "invitacion"}, 403)
                b = leer(os.path.join(WEB, "nodo.ps1")).replace("__SERVIDOR__", f"{proto}://{host}")                     .replace("__ZIP__", f"{proto}://{host}/nodo.zip").replace("__INVITA__", re.sub(r"[^A-Za-z0-9_-]", "", inv)).replace("__SERVIDORES__", ",".join(direcciones()))
                b = b.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)
                return None
            if not p.startswith("/api/"):
                return self._estatico(p)
            if p == "/api/sesion":
                return self._json({"ok": self._sesion_ok(), "clave": bool(ajuste("clave")), "idioma": ajuste("idioma") or "", "version": VERSION,
                                   "motivos": motivos.para_web()})
            if not self._sesion_ok():
                return self._json({"error": "login"}, 401)
            if p == "/api/estado":
                return self._json(estado())
            if p == "/api/vivo":          # el estado en directo (SSE): se envía solo cuando cambia
                return self._vivo()
            if p == "/api/cola":
                return self._json(self._cola(q))
            if p == "/api/bibliotecas":
                return self._json([dict(r) | {"filtros": json.loads(r["filtros"] or "[]"), "cuenta": self._cuenta(r["id"])}
                                   for r in db().execute("SELECT * FROM bibliotecas WHERE nombre<>? ORDER BY nombre", (SUELTOS,))])
            if p == "/api/perfiles":
                return self._json([perfil(r["id"]) for r in db().execute("SELECT id FROM perfiles ORDER BY id")])
            if p == "/api/nodos":
                return self._json(nodos_lista())
            if p == "/api/modulos":
                return self._json(modulos.listar())
            if p == "/api/pasos":
                from . import pasos
                return self._json(pasos.catalogo())
            if p == "/api/plugins":
                return self._json(self._plugins())
            if p == "/api/ajustes":
                a = ajustes()
                a["clave"] = "********" if a.get("clave") else ""
                return self._json(a)
            if p == "/api/explorar":
                return self._json(self._explorar(q.get("ruta") or "/", bool(q.get("archivos"))))
            if p == "/api/sueltos":
                return self._json(sueltos_lista())
            m = re.match(r"/api/bibliotecas/(\d+)/estadisticas$", p)
            if m:
                return self._json(estadisticas(int(m.group(1))))
            m = re.match(r"/api/sueltos/descargar/(\d+)$", p)
            if m:
                f = db().execute("SELECT ruta FROM archivos WHERE id=? AND biblioteca=?", (int(m.group(1)), bib_sueltos()["id"])).fetchone()
                return self._enviar(f["ruta"] if f else "", adjunto=True)
            if p == "/api/resumen":
                return self._json({"lineas": resumen_txt()})
            m = re.match(r"/api/foto/(\d+)/([ad])$", p)
            if m:
                from .common import config_dir
                f = os.path.join(config_dir(), "fotos", f"{m.group(1)}-{m.group(2)}.jpg")
                if not os.path.isfile(f):
                    return self._json({"error": "no"}, 404)
                b = leer(f, True)
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(b)))
                self.send_header("Cache-Control", "max-age=86400")
                self.end_headers()
                self.wfile.write(b)
                return None
            if p == "/api/archivo":
                r = db().execute("SELECT * FROM archivos WHERE id=?", (int(q["id"]),)).fetchone()
                if not r:
                    return self._json({})
                cortes = json.loads(r["cortes"]) if (r["cortes"] or "").startswith("{") else {}
                return self._json(dict(r) | {"info": json.loads(r["info"] or "{}"), "cortes": cortes, "espera": None,
                                             "editor": EDITOR.get(r["id"]), "hay_nuevo": bool(r["espera"])})
            if p == "/api/previa":
                return self._previa(int(q["id"]), float(q.get("t") or 0), q.get("de") or "o")
            if p == "/api/tira":
                return self._tira(int(q["id"]))
            return self._json({"error": "no existe"}, 404)
        except Exception as e:
            traceback.print_exc()
            return self._json({"error": str(e)[:300]}, 500)

    def _previa(self, fid, t0, de):
        """Vídeo de vista previa desde t0 (original, o el convertido que espera revisión), generado al vuelo."""
        f = db().execute("SELECT * FROM archivos WHERE id=?", (fid,)).fetchone()
        src = (json.loads(f["espera"] or "{}").get("parte") if de == "n" else f["ruta"]) if f else None
        if not src or not os.path.isfile(src):
            return self._json({"error": "no"}, 404)
        hdr = bool(json.loads(f["info"] or "{}").get("hdr"))
        proc = subprocess.Popen(editor.previa_cmd(src, t0, hdr=hdr), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            self.send_response(200)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            while True:
                b = proc.stdout.read(65536)
                if not b:
                    break
                self.wfile.write(b)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass                         # el navegador saltó a otro punto o cerró: se para ffmpeg
        finally:
            proc.kill()
            proc.wait()
        self.close_connection = True

    def _tira(self, fid):
        from .common import config_dir
        f = db().execute("SELECT ruta FROM archivos WHERE id=?", (fid,)).fetchone()
        dst = os.path.join(config_dir(), "fotos", f"tira-{fid}.jpg")
        if f and os.path.isfile(dst) and os.path.isfile(f["ruta"]) and os.path.getmtime(dst) >= os.path.getmtime(f["ruta"]):
            b = leer(dst, True)
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
            return None
        if f and (EDITOR.get(fid) or {}).get("fase") != "tira":
            threading.Thread(target=editor_tira, args=(fid,), daemon=True).start()
        return self._json({"esperar": True}, 202)

    def _cuenta(self, bid):
        return {r["estado"]: r["n"] for r in db().execute(
            "SELECT estado, COUNT(*) n FROM archivos WHERE biblioteca=? GROUP BY estado", (bid,))}

    def _cola(self, q):
        est = q.get("estado") or "pendiente"
        txt = q.get("q") or ""
        pag = int(q.get("pag") or 0)
        orden = "a.fecha DESC" if est in ("hecho", "saltado", "error", "ignorado", "terminados") else \
            f"a.prioridad DESC, b.prioridad DESC, {ORDEN.get(ajuste('orden'), 'a.size DESC')}"
        w, args = ["a.estado=?"], [est]
        if est == "en_curso":
            w, args = [f"a.estado IN ({','.join('?' * len(cola.EN_MARCHA))})"], list(cola.EN_MARCHA)
        if est == "todos":
            w, args = [], []
        elif est == "terminados":          # «Últimas conversiones» del panel
            w, args = ["a.estado IN ('hecho','saltado','error')"], []
        if txt:
            w.append("a.ruta LIKE ?")
            args.append(f"%{txt}%")
        if q.get("dia"):                   # las conversiones de un día (barra del ahorro diario)
            w.append("substr(a.fecha,1,10)=?")
            args.append(q["dia"][:10])
        if q.get("biblioteca"):
            w.append("a.biblioteca=?")
            args.append(int(q["biblioteca"]))
        wh = ("WHERE " + " AND ".join(w)) if w else ""
        c = db()
        total = c.execute(f"SELECT COUNT(*) FROM archivos a {wh}", args).fetchone()[0]
        filas = [dict(r) for r in c.execute(f"""SELECT a.id, a.ruta, a.size, a.codec, a.ancho, a.alto, a.kbps, a.dur, a.estado,
            a.motivo, a.motor, a.nodo, a.fecha, a.nuevo, a.vmaf, a.seg, a.prioridad, a.original, b.nombre AS bib
            FROM archivos a LEFT JOIN bibliotecas b ON b.id=a.biblioteca {wh} ORDER BY {orden} LIMIT {max(1, min(100, int(q.get("n") or 100)))} OFFSET ?""",
                                              args + [pag * 100])]
        return {"total": total, "filas": filas}

    def _plugins(self):
        mods = plugins.cargar()
        out = []
        for pid, m in mods.items():
            activo, opts = plugin_cfg(pid, mods)
            for o in m.PLUGIN.get("opciones", []):
                if o.get("tipo") == "clave" and opts.get(o["k"]):
                    opts[o["k"]] = "********"
            out.append(dict(m.PLUGIN.items()) | {"activo": activo, "opts": opts})
        return sorted(out, key=lambda x: (["filtro", "integracion", "freno", "aviso"].index(x.get("tipo", "aviso"))
                                          if x.get("tipo") in ("filtro", "integracion", "freno", "aviso") else 9, x["id"]))

    def _explorar(self, ruta, archivos=False):
        """Carpetas de «ruta» y, con archivos, también sus vídeos (para elegir el origen en la ficha)."""
        ruta = os.path.normpath(ruta)
        try:
            todo = sorted(d for d in os.listdir(ruta) if not d.startswith("."))
        except OSError:
            todo = []
        dirs = [d for d in todo if os.path.isdir(os.path.join(ruta, d))]
        out = {"ruta": ruta, "padre": os.path.dirname(ruta), "dirs": dirs[:500]}
        if archivos:
            out["archivos"] = [d for d in todo if os.path.splitext(d)[1].lower() in VIDEO_EXT and not d.startswith(".forjarr-") and os.path.isfile(os.path.join(ruta, d))][:500]
        return out

    def _fuente(self, fid):
        """Descarga del original para nodos que no ven la biblioteca (admite Range para reanudar)."""
        j = cola.Trabajo.de_id(fid)
        f = j.ruta_y_dueno()
        return self._enviar(j.entrada(f["ruta"]) if f else "")

    def _vivo(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        ultimo, t0 = None, time.time()
        try:
            while time.time() - t0 < 3600:           # el navegador se reconecta solo
                b = json.dumps(estado(), default=str)
                if b != ultimo:
                    self.wfile.write(b"data: " + b.encode() + bytes([10, 10]))
                    ultimo = b
                else:
                    self.wfile.write(b": ." + bytes([10, 10]))
                self.wfile.flush()
                time.sleep(1.5)
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass  # mejor esfuerzo: si no se puede, se sigue sin ello
        self.close_connection = True

    def _enviar(self, ruta, adjunto=False):
        if not ruta or not os.path.isfile(ruta):
            return self._json({"error": "no está"}, 404)
        f = {"ruta": ruta}
        tam = os.path.getsize(f["ruta"])
        ini = 0
        rg = re.match(r"bytes=(\d+)-", self.headers.get("Range") or "")
        if rg:
            ini = int(rg.group(1))
        self.send_response(206 if ini else 200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(tam - ini))
        self.send_header("Accept-Ranges", "bytes")
        if adjunto:
            self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + urllib.parse.quote(os.path.basename(ruta)))
        if ini:
            self.send_header("Content-Range", f"bytes {ini}-{tam - 1}/{tam}")
        self.end_headers()
        with open(f["ruta"], "rb") as fh:
            fh.seek(ini)
            while True:
                b = fh.read(4 << 20)
                if not b:
                    break
                self.wfile.write(b)

    # ── PUT (entrega del archivo convertido por HTTP)
    def do_PUT(self):
        u = urllib.parse.urlparse(self.path)
        p = u.path
        if p == "/api/sueltos/subir":
            if not self._sesion_ok():
                return self._json({"error": "login"}, 401)
            qs = urllib.parse.parse_qs(u.query)
            return self._subir(qs.get("nombre", [""])[0], qs.get("opc", [""])[0])
        n = self._nodo()
        if not n or not p.startswith("/api/nodo/entregar/"):
            return self._json({"error": "token"}, 401)
        fid = int(p.rsplit("/", 1)[1])
        j = cola.Trabajo.de_id(fid)
        f = j.ruta_y_dueno()
        if not f or f["estado"] != "en_curso" or f["nodo"] != n["id"]:
            return self._json({"error": "no es tuyo"}, 409)
        parte = j.salida(f["ruta"])
        falta = int(self.headers.get("Content-Length") or 0)
        h = hashlib.sha256()
        with open(parte, "wb") as out:
            while falta > 0:
                b = self.rfile.read(min(4 << 20, falta))
                if not b:
                    break
                out.write(b)
                h.update(b)
                falta -= len(b)
        if falta:
            os.remove(parte)
            return self._json({"error": "cortado"}, 400)
        return self._json({"ok": True, "sha256": h.hexdigest()})

    def _subir(self, nombre, opc=""):
        """Archivo suelto arrastrado a la web: a su propia subcarpeta y a la cola, por delante de todo."""
        nombre = nombre_seguro(nombre)
        if os.path.splitext(nombre)[1].lower() not in VIDEO_EXT:
            return self._json({"error": t("sueltos.no_video", L())}, 400)
        falta = int(self.headers.get("Content-Length") or 0)
        if falta <= 0:
            return self._json({"error": "vacío"}, 400)
        b = bib_sueltos()
        dd = os.path.join(b["ruta"], time.strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(3))
        os.makedirs(dd, exist_ok=True)
        ruta = dentro(dd, nombre)
        parte = ruta + ".subiendo"
        with open(parte, "wb") as out:
            while falta > 0:
                x = self.rfile.read(min(4 << 20, falta))
                if not x:
                    break
                out.write(x)
                falta -= len(x)
        if falta:
            shutil.rmtree(dd, ignore_errors=True)
            return self._json({"error": "cortado"}, 400)
        os.replace(parte, ruta)
        c = db()
        try:
            o = json.loads(opc) if opc else {}
        except ValueError:
            o = {}
        prf = (perfil(int(o["perfil"])) if str(o.get("perfil") or "").isdigit() else None) or perfil_o_base(b["perfil"])
        aj = {k: o[k] for k in ("perfil", "codec", "calidad", "alto", "motor", "nodo", "siempre") if o.get(k) not in (None, "", False)}
        fid = alta(c, b, ruta, prf, prioridad=1000, ajustes=aj or None)
        f = c.execute("SELECT estado, motivo FROM archivos WHERE id=?", (fid,)).fetchone()
        evento("info", t("ev.suelto", L(), nombre=nombre))
        return self._json({"ok": True, "id": fid, "estado": f["estado"], "motivo": f["motivo"]})

    # ── POST
    def do_POST(self):
        p = urllib.parse.urlparse(self.path).path
        try:
            d = self._cuerpo()
            if p == "/api/nodo/hola":
                return self._json(hola(d, self.headers.get("X-Forwarded-For", "").split(",")[0].strip() or self._ip(),
                                      self._externo() or de_tailscale(self._ip())))
            if p.startswith("/api/nodo/"):
                n = self._nodo()
                if not n:
                    return self._json({"error": "token"}, 401)
                if p == "/api/nodo/pedir":
                    return self._json({"trabajo": coger(n, d.get("libres") or {})})
                if p == "/api/nodo/latido":
                    return self._json(latido(n, d))
                if p == "/api/nodo/resultado":
                    return self._json(resultado(n, d))
                return self._json({"error": "no existe"}, 404)
            if p == "/api/login":
                if ajuste("clave") and secrets.compare_digest(hashlib.sha256(str(d.get("clave")).encode()).hexdigest(), ajuste("clave")):
                    s = secrets.token_hex(24)
                    sesiones[s] = time.time() + 30 * 86400
                    b = b'{"ok":true}'
                    self.send_response(200)
                    self.send_header("Set-Cookie", f"forjarr={s}; Path=/; Max-Age={30 * 86400}; HttpOnly; SameSite=Lax")
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(b)))
                    self.end_headers()
                    self.wfile.write(b)
                    return None
                time.sleep(1)
                return self._json({"ok": False}, 401)
            if not self._sesion_ok():
                return self._json({"error": "login"}, 401)
            return self._json(self._post_ui(p, d))
        except Exception as e:
            traceback.print_exc()
            return self._json({"error": str(e)[:300]}, 500)

    def _post_ui(self, p, d):
        c = db()
        if p == "/api/nodos/invitar":     # línea de instalación para un equipo de fuera de casa
            ts, wg, pub = ip_tailscale(), ips_wireguard(), (ajuste("url_publica") or "").rstrip("/")
            opciones = {"tailscale": f"http://{ts}:{HTTP_PORT}" if ts else "", "headscale": f"http://{ts}:{HTTP_PORT}" if ts else "",
                        "wireguard": f"http://{wg[0][0]}:{HTTP_PORT}" if wg else "", "publica": pub}
            via = d.get("via") or "tailscale"
            if not opciones.get(via):
                via = next((k for k in ("tailscale", "wireguard", "publica") if opciones[k]), "")
            if not via:
                return {"error": t("nodos.sin_url", L())}
            url = opciones[via]
            cod = invitacion_nueva()
            return {"linea": f"irm {url}/nodo.ps1?invita={cod} | iex", "horas": 24, "via": via, "headscale": ajuste("headscale_url") or "",
                    "disponibles": [k for k, v in opciones.items() if v]}
        m = re.match(r"/api/sueltos/(\d+)/(borrar|forzar)$", p)
        if m:
            if m.group(2) == "borrar":
                return suelto_borrar(int(m.group(1)))
            # «ya está en HEVC» y similares: convertir igualmente
            c.execute("UPDATE archivos SET estado='pendiente', motivo=NULL, intentos=0 WHERE id=? AND biblioteca=? AND estado IN "
                      "('ignorado','error','saltado')", (int(m.group(1)), bib_sueltos()["id"]))
            return {"ok": True}
        if p == "/api/sueltos/perfil":
            c.execute("UPDATE bibliotecas SET perfil=? WHERE id=?", (int(d["perfil"]), bib_sueltos()["id"]))
            threading.Thread(target=reconsiderar, args=(bib_sueltos()["id"],), daemon=True).start()
            return {"ok": True}
        if p == "/api/pausa":
            poner("pausa", bool(d.get("pausa")))
            evento("info", t("ev.pausa" if d.get("pausa") else "ev.reanudar", L()))
            return {"ok": True}
        if p == "/api/bibliotecas":
            campos = (d.get("nombre") or os.path.basename(d["ruta"].rstrip("/")) or d["ruta"], d["ruta"], int(d.get("perfil") or 1),
                      int(bool(d.get("activa", True))), int(d.get("cada_min") or 360), json.dumps(d.get("filtros") or []),
                      int(d.get("prioridad") or 0))
            if not os.path.isdir(d["ruta"]):
                return {"error": t("err.ruta", L())}
            if d.get("id"):
                c.execute("UPDATE bibliotecas SET nombre=?, ruta=?, perfil=?, activa=?, cada_min=?, filtros=?, prioridad=? WHERE id=?",
                          campos + (int(d["id"]),))
                bid = int(d["id"])
                threading.Thread(target=reconsiderar, args=(bid,), daemon=True).start()
            else:
                bid = c.execute("INSERT INTO bibliotecas(nombre,ruta,perfil,activa,cada_min,filtros,prioridad) VALUES(?,?,?,?,?,?,?)",
                                campos).lastrowid
                threading.Thread(target=escanear, args=(bid,), daemon=True).start()
            return {"ok": True, "id": bid}
        m = re.match(r"/api/bibliotecas/(\d+)/(escanear|borrar|salud|salud_parar)", p)
        if m:
            bid = int(m.group(1))
            if m.group(2) == "salud":
                threading.Thread(target=comprobar_salud, args=(bid, bool(d.get("a_fondo")), bool(d.get("todo"))), daemon=True).start()
            elif m.group(2) == "salud_parar":
                if estado_srv["salud"].get(bid):
                    estado_srv["salud"][bid]["parar"] = True
            elif m.group(2) == "escanear":
                threading.Thread(target=escanear, args=(bid,), daemon=True).start()
            else:
                cola.quitar_biblioteca(bid)
            return {"ok": True}
        if p == "/api/perfiles":
            datos = {k: v for k, v in d.items() if k != "id"}
            if d.get("id"):
                c.execute("UPDATE perfiles SET datos=? WHERE id=?", (json.dumps(datos, ensure_ascii=False), int(d["id"])))
                for b in c.execute("SELECT id FROM bibliotecas WHERE perfil=?", (int(d["id"]),)).fetchall():
                    threading.Thread(target=reconsiderar, args=(b["id"],), daemon=True).start()
                return {"ok": True, "id": int(d["id"])}
            return {"ok": True, "id": c.execute("INSERT INTO perfiles(datos) VALUES(?)", (json.dumps(datos, ensure_ascii=False),)).lastrowid}
        m = re.match(r"/api/perfiles/(\d+)/borrar", p)
        if m:
            if c.execute("SELECT 1 FROM bibliotecas WHERE perfil=?", (int(m.group(1)),)).fetchone():
                return {"error": t("err.perfil_en_uso", L())}
            c.execute("DELETE FROM perfiles WHERE id=?", (int(m.group(1)),))
            return {"ok": True}
        m = re.match(r"/api/nodos/([A-Za-z0-9_-]+)", p)
        if m:
            nid = m.group(1)
            acc = d.get("accion")
            if acc == "aceptar":
                c.execute("UPDATE nodos SET estado='aceptado' WHERE id=?", (nid,))
            elif acc == "rechazar":
                c.execute("UPDATE nodos SET estado='rechazado' WHERE id=?", (nid,))
            elif acc == "actualizar":
                actualizar_ya.add(nid)
            elif acc == "borrar":
                cola.devolver_del_nodo(nid)
                c.execute("DELETE FROM nodos WHERE id=? AND interno=0", (nid,))
            if "cfg" in d:
                cfg = dict(NODO_CFG)
                cfg.update(d["cfg"])
                c.execute("UPDATE nodos SET cfg=? WHERE id=?", (json.dumps(cfg, ensure_ascii=False), nid))
            if d.get("nombre"):
                c.execute("UPDATE nodos SET nombre=? WHERE id=?", (str(d["nombre"])[:40], nid))
            return {"ok": True}
        if p == "/api/perfiles/probar":
            return probar_perfil(d.get("perfil") or {}, d.get("q") or "")
        if p == "/api/modulos/revisar":          # buscar módulos nuevos ya (y probarlos); «indice» solo para pruebas
            r = modulos.revisar(lambda x: evento("info", x), d.get("indice") if isinstance(d.get("indice"), list) else None)
            return {"hecho": [{"id": a, "version": b, "resultado": c} for a, b, c in r]}
        if p == "/api/modulos/instalar":
            try:
                r = modulos.desde_url(str(d.get("url") or ""), lambda x: evento("info", x))
            except Exception as e:
                r = f"no se pudo descargar: {e}"
            return {"ok": r is None, "motivo": r}
        m = re.match(r"/api/modulos/([a-z0-9_]+)/volver", p)
        if m:
            modulos.volver(m.group(1), "a petición", lambda x: evento("info", x))
            return {"ok": True}
        m = re.match(r"/api/plugins/([A-Za-z0-9_]+)", p)
        if m:
            pid = m.group(1)
            _, previas = plugin_cfg(pid)
            opts = d.get("opts") or {}
            for k, v in list(opts.items()):
                if v == "********":
                    opts[k] = previas.get(k)
            c.execute("INSERT OR REPLACE INTO plugins VALUES(?,?,?)", (pid, int(bool(d.get("activo"))), json.dumps(opts, ensure_ascii=False)))
            # un filtro con otros valores: lo ya escaneado de las bibliotecas que lo usan se vuelve a decidir
            for b in c.execute("SELECT id, filtros FROM bibliotecas").fetchall():
                if pid in json.loads(b["filtros"] or "[]"):
                    threading.Thread(target=reconsiderar, args=(b["id"],), daemon=True).start()
            return {"ok": True}
        if p == "/api/plugins/probar":
            return {"ok": True}
        if p == "/api/ajustes":
            for k, v in d.items():
                if k == "clave":
                    if v == "********":
                        continue
                    v = hashlib.sha256(v.encode()).hexdigest() if v else ""
                if k in ("pausa", "api_key", "resumen_dia"):
                    continue
                poner(k, v)
            return {"ok": True}
        if p == "/api/editor":
            fid, acc = int(d["id"]), d.get("accion")
            f = c.execute("SELECT * FROM archivos WHERE id=?", (fid,)).fetchone()
            if not f:
                return {"error": "no existe"}
            if acc == "detectar":
                if not EDITOR.get(fid) or EDITOR[fid].get("fase") == "error":
                    threading.Thread(target=editor_detectar, args=(fid,), daemon=True).start()
                return {"ok": True}
            g = json.loads(f["cortes"]) if (f["cortes"] or "").startswith("{") else {}
            g["cortes"] = editor.limpiar(d.get("cortes") or [], f["dur"] or 0)
            c.execute("UPDATE archivos SET cortes=? WHERE id=?", (json.dumps(g), fid))
            if acc == "aplicar" and g["cortes"]:
                # en_curso no frena: convertía la versión sin cortar; al pasar a «recortando» el nodo la cancela en su
                # próximo latido y resultado() rechaza lo que entregue tarde
                if f["estado"] in ("cambiando", "troceando", "equipo", "recortando"):
                    return {"error": t("editor.ocupado", L())}
                threading.Thread(target=editor_recortar, args=(fid, g["cortes"]), daemon=True).start()
            return {"ok": True, "cortes": g["cortes"]}
        if p == "/api/metadatos":
            fid, acc = int(d["id"]), d.get("accion")
            f = c.execute("SELECT * FROM archivos WHERE id=?", (fid,)).fetchone()
            if not f or acc not in ("dv81", "copiar"):
                return {"error": "no existe"}
            if f["estado"] in OCUPADO or (EDITOR.get(fid) or {}).get("fase") not in (None, "error"):
                return {"error": t("editor.ocupado", L())}
            fuente = (d.get("fuente") or "").strip()
            if acc == "copiar" and (not os.path.isfile(fuente) or os.path.abspath(fuente) == os.path.abspath(f["ruta"])):
                return {"error": t("meta.sin_fuente", L())}
            threading.Thread(target=metadatos, args=(fid, acc, fuente, bool(d.get("dv", True)), bool(d.get("hdr10plus", True))),
                             daemon=True).start()
            return {"ok": True}
        if p == "/api/revision":
            return revision(int(d["id"]), d.get("accion"))
        if p == "/api/cola/accion":
            ids = [int(x) for x in d.get("ids") or []]
            acc = d.get("accion")
            for fid in ids:
                if acc == "reintentar":
                    c.execute("UPDATE archivos SET estado='pendiente', intentos=0, solo_cpu=0, motivo=NULL WHERE id=? AND estado IN "
                              "('error','saltado','ignorado')", (fid,))
                elif acc == "priorizar":
                    c.execute("UPDATE archivos SET prioridad=prioridad+10 WHERE id=?", (fid,))
                elif acc == "ignorar":
                    c.execute("UPDATE archivos SET estado='ignorado', motivo=? WHERE id=? AND estado='pendiente'",
                              (t("motivo.a_mano", L()), fid))
                elif acc in ("revisar", "no_revisar"):
                    c.execute("UPDATE archivos SET revisar=? WHERE id=?", (1 if acc == "revisar" else 0, fid))
                elif acc == "solo_cpu":
                    c.execute("UPDATE archivos SET solo_cpu=1 WHERE id=?", (fid,))
            return {"ok": True, "n": len(ids)}
        return {"error": "no existe"}



class Servidor(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], (ConnectionResetError, BrokenPipeError, ConnectionAbortedError)):
            return                       # el navegador cerró la conexión (recarga, pestaña cerrada): no es un fallo
        super().handle_error(request, client_address)

def main():
    preparar()
    os.environ["FORJARR_LANG"] = L()
    log(f"Forjarr {VERSION} — servidor en :{HTTP_PORT}")
    discovery.anunciar(lambda: ajuste("nombre") or "Forjarr")
    cola.recuperar()
    for f in (bucle_escaneo, vigilar, bucle_estadisticas, bucle_nivel):
        threading.Thread(target=f, daemon=True, name=f.__name__).start()
    threading.Thread(target=modulos.bucle, args=(lambda x: evento("info", x),), daemon=True, name="modulos").start()
    srv = Servidor(("0.0.0.0", HTTP_PORT), H)
    srv.daemon_threads = True
    if ajuste("nodo_interno"):
        threading.Timer(2, nodo_interno).start()
    evento("info", t("ev.arranque", L(), v=VERSION))
    srv.serve_forever()
