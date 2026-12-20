"""Motores de codificación: qué hay en esta máquina, cómo se llama a ffmpeg y cómo se comprueba el resultado.

Motores (engine): nvenc (NVIDIA), amf (AMD), qsv (Intel Quick Sync), vaapi (Intel/AMD en Linux), cpu (x265 / SVT-AV1 / x264).
Los de GPU ocupan «hueco de GPU» en el nodo y cpu ocupa «hueco de CPU».
"""
import contextlib
import json
import os
import platform
import re
import shutil
import subprocess
import tempfile

from .common import ES_WINDOWS, FFMPEG_ANTIGUO, ffmpeg_bin, log, usar_ffmpeg

CODECS = ("hevc", "av1", "h264", "vp9", "prores", "dnxhr", "ffv1", "mpeg2")
# códecs de trabajo (edición y archivo): no buscan ahorrar, así que ni tope de tamaño ni VMAF
PROFESIONALES = ("prores", "dnxhr", "ffv1")
# variantes (de menos a más calidad); la primera de la lista es la que se usa si el perfil no dice nada
VARIANTES = {"prores": ["hq", "proxy", "lt", "standard", "4444", "4444xq"], "dnxhr": ["hq", "lb", "sq", "hqx", "444"]}
_PRORES = {"proxy": 0, "lt": 1, "standard": 2, "hq": 3, "4444": 4, "4444xq": 5}
ENGINES = ("nvenc", "amf", "qsv", "vaapi", "cpu")
GPU_ENGINES = ("nvenc", "amf", "qsv", "vaapi")

ENCODER = {
    ("hevc", "nvenc"): "hevc_nvenc", ("hevc", "amf"): "hevc_amf", ("hevc", "qsv"): "hevc_qsv",
    ("hevc", "vaapi"): "hevc_vaapi", ("hevc", "cpu"): "libx265",
    ("av1", "nvenc"): "av1_nvenc", ("av1", "amf"): "av1_amf", ("av1", "qsv"): "av1_qsv",
    ("av1", "vaapi"): "av1_vaapi", ("av1", "cpu"): "libsvtav1",
    ("h264", "nvenc"): "h264_nvenc", ("h264", "amf"): "h264_amf", ("h264", "qsv"): "h264_qsv",
    ("h264", "vaapi"): "h264_vaapi", ("h264", "cpu"): "libx264",
    # VP9: sin codificador en NVIDIA ni AMD
    ("vp9", "qsv"): "vp9_qsv", ("vp9", "vaapi"): "vp9_vaapi", ("vp9", "cpu"): "libvpx-vp9",
    # edición, archivo y aparatos antiguos: solo procesador
    ("prores", "cpu"): "prores_ks", ("dnxhr", "cpu"): "dnxhd", ("ffv1", "cpu"): "ffv1", ("mpeg2", "cpu"): "mpeg2video",
}

# Calidad por defecto (calibrada en una biblioteca real 1080p con VMAF: ver docs/calidad.md).
# nvenc = CQ, amf = QP (I; P y B +2/+4), qsv = global_quality, vaapi = QP, cpu = CRF.
CALIDAD = {
    "hevc": {"nvenc": 28, "amf": 23, "qsv": 24, "vaapi": 24, "cpu": 21},
    "av1": {"nvenc": 32, "amf": 30, "qsv": 28, "vaapi": 30, "cpu": 30},
    "h264": {"nvenc": 23, "amf": 20, "qsv": 22, "vaapi": 22, "cpu": 20},
    "vp9": {"nvenc": 0, "amf": 0, "qsv": 28, "vaapi": 30, "cpu": 31},
    "mpeg2": {"cpu": 4}, "prores": {"cpu": 0}, "dnxhr": {"cpu": 0}, "ffv1": {"cpu": 0},     # MPEG-2: -q:v (2 mejor … 31)
}
PRESET_CPU = {"hevc": "medium", "av1": "6", "h264": "medium", "vp9": "2"}

VAAPI_DEV = os.environ.get("FORJARR_VAAPI_DEVICE", "/dev/dri/renderD128")


def run(cmd, timeout=None, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout, **kw)


# ───────────────────────── detección ─────────────────────────
def _hw_in(engine):
    if engine == "nvenc":
        return ["-hwaccel", "cuda"]
    if engine == "amf" and ES_WINDOWS:
        return ["-hwaccel", "d3d11va"]
    if engine == "vaapi":
        return ["-vaapi_device", VAAPI_DEV]
    return []


def _prueba(codec, engine, bits10):
    enc = ENCODER[(codec, engine)]
    vf = []
    if engine == "vaapi":
        vf = ["-vf", ("format=p010," if bits10 else "format=nv12,") + "hwupload"]
    elif codec in ("prores", "dnxhr", "ffv1", "mpeg2"):
        vf = ["-vf", "format=yuv422p10le" if codec != "mpeg2" and bits10 else "format=yuv422p" if codec == "dnxhr" else "format=yuv420p"]
    elif bits10:
        vf = ["-vf", "format=p010le" if engine != "cpu" else "format=yuv420p10le"]
    extra = ["-profile:v", "dnxhr_sq"] if codec == "dnxhr" else []
    cmd = [ffmpeg_bin(), "-hide_banner", "-loglevel", "error"] + (["-vaapi_device", VAAPI_DEV] if engine == "vaapi" else []) + [
        "-f", "lavfi", "-i", "testsrc2=s=640x360:d=0.5:r=24"] + vf + ["-c:v", enc] + extra + ["-f", "null", "-"]
    try:
        return run(cmd, timeout=60).returncode == 0
    except Exception:
        return False


def gpus():
    out = []
    try:
        r = run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"], timeout=10)
        out += [l.strip() for l in r.stdout.splitlines() if l.strip()]
    except Exception:
        pass  # mejor esfuerzo: si no se puede, se sigue sin ello
    if ES_WINDOWS:
        try:
            r = run(["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_VideoController).Name"], timeout=20)
            out += [l.strip() for l in r.stdout.splitlines() if l.strip() and l.strip() not in out]
        except Exception:
            pass  # mejor esfuerzo: si no se puede, se sigue sin ello
    elif os.path.exists(VAAPI_DEV):
        out.append(f"VAAPI {VAAPI_DEV}")
    return out


def version_ffmpeg(linea):
    """«ffmpeg version n8.1.2-50-g…» → (8, 1, 2). Compilaciones de desarrollo («N-12345-g…») cuentan como las más nuevas."""
    m = re.search(r"version n?(\d+)\.(\d+)(?:\.(\d+))?", linea or "")
    if m:
        return tuple(int(x or 0) for x in m.groups())
    return (999,) if re.search(r"version N-", linea or "") else (0,)


def carpeta_ffmpegs():
    from .common import config_dir
    return os.path.join(config_dir(), "ffmpeg")


def candidatos_ffmpeg():
    """Los ffmpeg de este equipo: el del sistema (None), el antiguo de la imagen Docker y los que guarda el nodo."""
    if os.environ.get("FFMPEG"):
        return [None]
    exe = "ffmpeg.exe" if ES_WINDOWS else "ffmpeg"
    c = [None]
    if os.path.isfile(os.path.join(FFMPEG_ANTIGUO, "ffmpeg")):
        c.append(FFMPEG_ANTIGUO)
    d = carpeta_ffmpegs()
    if os.path.isdir(d):
        c += [os.path.join(d, x) for x in sorted(os.listdir(d)) if os.path.isfile(os.path.join(d, x, exe))]
    return c


def elegir_ffmpeg(probados):
    """probados: [(carpeta, caps)] de los ffmpeg que arrancan. Gana el más nuevo, salvo que otro pueda usar más gráficas.
    Devuelve (índice elegido, gráficas que el más nuevo no puede usar)."""
    def graficas(c):
        return {m for ms in (c.get("codecs") or {}).values() for m in ms if m in GPU_ENGINES}
    if not probados:
        return None, []
    orden = sorted(range(len(probados)), key=lambda k: version_ffmpeg(probados[k][1].get("ffmpeg")), reverse=True)
    nuevo = orden[0]
    mejor = max(orden, key=lambda k: (len(graficas(probados[k][1])), -orden.index(k)))
    return mejor, sorted(graficas(probados[mejor][1]) - graficas(probados[nuevo][1]))


def detectar():
    """Prueba los codificadores con cada ffmpeg del equipo y se queda con el mejor (ver elegir_ffmpeg).
    FORJARR_FFMPEG=nuevo|antiguo lo fuerza (nuevo = el de versión más alta; antiguo = el de la imagen Docker)."""
    cands = candidatos_ffmpeg()
    modo = (os.environ.get("FORJARR_FFMPEG") or "auto").lower()
    if len(cands) == 1:
        usar_ffmpeg(None)
        c = _detectar()
        fijo = " (FFMPEG)" if os.environ.get("FFMPEG") else " (del sistema)"
        return dict(c, ffmpeg_uso=".".join(map(str, version_ffmpeg(c.get("ffmpeg")))) + fijo)
    if modo == "antiguo" and FFMPEG_ANTIGUO in cands:
        usar_ffmpeg(FFMPEG_ANTIGUO)
        return dict(_detectar(), ffmpeg_uso="antiguo (forzado)")
    probados = []
    for d in cands:
        usar_ffmpeg(d)
        c = _detectar()
        if not c.get("error"):
            probados.append((d, c))
    if not probados:
        usar_ffmpeg(None)
        return _detectar()
    k, pierde = elegir_ffmpeg(probados)
    if modo == "nuevo":
        k, pierde = max(range(len(probados)), key=lambda x: version_ffmpeg(probados[x][1].get("ffmpeg"))), []
    d, c = probados[k]
    usar_ffmpeg(d)
    ver = ".".join(map(str, version_ffmpeg(c.get("ffmpeg"))))
    uso = f"{ver} ({'del sistema' if d is None else os.path.basename(d) if d != FFMPEG_ANTIGUO else 'antiguo de la imagen'})"
    if pierde:
        uso += ": el más nuevo no puede usar " + ", ".join(pierde)
    return dict(c, ffmpeg_uso=uso, ffmpeg_dir=d or "", ffmpegs=[x[1].get("ffmpeg", "")[:60] for x in probados])


def _detectar():
    """Prueba de verdad cada codificador (medio segundo de vídeo sintético) y devuelve lo que funciona."""
    caps = {}
    try:
        encs = run([ffmpeg_bin(), "-hide_banner", "-encoders"], timeout=30).stdout
        filtros = run([ffmpeg_bin(), "-hide_banner", "-filters"], timeout=30).stdout
        ver = (run([ffmpeg_bin(), "-version"], timeout=30).stdout.splitlines() or ["?"])[0]
    except Exception as e:
        return {"error": f"ffmpeg: {e}", "codecs": {}}
    for codec in CODECS:
        caps[codec] = []
        for eng in ENGINES:
            enc = ENCODER.get((codec, eng))
            if enc and re.search(rf"\s{enc}\s", encs) and (_prueba(codec, eng, codec != "h264") or _prueba(codec, eng, False)):
                caps[codec].append(eng)
    return {"codecs": caps, "vmaf": "libvmaf" in filtros, "ffmpeg": ver[:80], "gpus": gpus(),
            "cpus": os.cpu_count(), "so": f"{platform.system()} {platform.release()}"}


# ───────────────────────── análisis ─────────────────────────
def probe(f):
    r = run([ffmpeg_bin("ffprobe"), "-v", "error", "-show_streams", "-show_format", "-of", "json", f], timeout=300)
    if r.returncode:
        raise RuntimeError("ffprobe: " + r.stderr[-300:])
    return json.loads(r.stdout)


def salud(f, dur, rapido=True, solo_video=False):
    """¿Se puede reproducir? Rápido: descodifica 3 trozos de 10 s (principio, mitad, final). A fondo: todo el archivo.
    solo_video: tras convertir el audio va copiado del original; sus errores (al saltar a mitad de DTS/TrueHD) no son
    culpa de la conversión. Devuelve (ok, mensaje)."""
    try:
        info = probe(f)
    except Exception as e:
        return False, str(e)[-300:]
    # ffmpeg descodifica algo de cada pista al abrir el archivo: con solo_video, los avisos de los descodificadores de
    # audio o subtítulos («[eac3 @ 0x…] expacc 125 is out-of-range») no cuentan
    ajenos = {f"[{s.get('codec_name')} @" for s in info.get("streams", []) if s.get("codec_type") != "video"} \
        if solo_video else set()
    trozos = [None] if not rapido or not dur or dur < 60 else [0, max(0, dur / 2 - 5), max(0, dur - 15)]
    for ss in trozos:
        cmd = [ffmpeg_bin(), "-hide_banner", "-nostdin", "-v", "error"]
        if ss is not None:
            cmd += ["-ss", f"{ss:.1f}", "-t", "10"]
        cmd += ["-i", f, "-map", "0:v:0"] + ([] if solo_video else ["-map", "0:a?"]) + ["-f", "null", "-"]
        r = run(cmd, timeout=600 if rapido else 6 * 3600)
        err = "\n".join(l for l in (r.stderr or "").splitlines()
                        if l.strip() and not any(l.startswith(a) for a in ajenos))
        if r.returncode or err:
            return False, (err or f"ffmpeg {r.returncode}")[-300:]
    return True, ""


def _fps(v):
    try:
        a, b = (v.get("avg_frame_rate") or v.get("r_frame_rate") or "0/1").split("/")
        return round(float(a) / float(b), 3) if float(b) else 0.0
    except (ValueError, ZeroDivisionError):
        return 0.0


# Niveles HEVC (tier Main): (máx. píxeles por imagen, máx. píxeles por segundo, level_idc = nivel × 30)
NIVELES_HEVC = ((2228224, 66846720, 123), (2228224, 133693440, 126), (8912896, 267386880, 150),
                (8912896, 534773760, 153), (8912896, 1069547520, 156), (35651584, 1069547520, 180),
                (35651584, 2139095040, 183), (35651584, 4278190080, 186))


def nivel_hevc(ancho, alto, fps):
    """El level más bajo que cubre la imagen y su ritmo. Los codificadores por GPU (AMF sobre todo) escriben 5.2 hasta en
    1080p y muchas teles Android (decodificador hasta 5.1) rechazan el archivo aunque podrían reproducirlo.
    Sin fps conocidos se supone 60 (se queda corto antes que pasarse)."""
    ps = (ancho or 1920) * (alto or 1080)
    sr = ps * (fps if fps and fps > 0 else 60)
    return next((n for mps, msr, n in NIVELES_HEVC if ps <= mps and sr <= msr), 186)


def resumen(p, size=None):
    """Lo que importa de un ffprobe para decidir y para la cola."""
    v = next((s for s in p.get("streams", []) if s.get("codec_type") == "video"
              and not (s.get("disposition") or {}).get("attached_pic")), {})
    dur = float((p.get("format") or {}).get("duration") or v.get("duration") or 0)
    size = size or int((p.get("format") or {}).get("size") or 0)
    sides = json.dumps(v.get("side_data_list") or [])
    return {
        # pistas que ffmpeg no sabe leer (DTS:X, vídeo cifrado «encv»…): no se pueden copiar ni convertir
        "raras": [f'{s.get("codec_type")} {s.get("index")}' if (s.get("codec_tag_string") or "").strip("[0]") == "" else s["codec_tag_string"]
                  for s in p.get("streams", [])
                  if s.get("codec_type") in ("video", "audio", "subtitle") and s.get("codec_name") in (None, "", "none", "unknown")],
        "codec": v.get("codec_name"), "width": v.get("width"), "height": v.get("height"),
        "fps": _fps(v),
        "pix": v.get("pix_fmt"), "entrelazado": v.get("field_order") in ("tt", "bb", "tb", "bt"), "dur": dur, "kbps": int(size * 8 / dur / 1000) if dur else 0,
        "hdr": v.get("color_transfer") in ("smpte2084", "arib-std-b67"),
        "dv": "DOVI" in sides.upper() or "dolby" in sides.lower(),
        # perfil 5: sin capa HDR10 (colores IPTPQc2); quitando el DV saldría morado/verde y el VMAF no lo ve
        "dv_perfil": next((int(d.get("dv_profile") or 0) for d in (v.get("side_data_list") or []) if "dv_profile" in d), 0),
        "audios": sum(1 for s in p.get("streams", []) if s.get("codec_type") == "audio"),
        "subs": sum(1 for s in p.get("streams", []) if s.get("codec_type") == "subtitle"),
        # forzados en imagen (PGS/VobSub): Emby/Jellyfin tienen que quemarlos y transcodificar el vídeo para casi todos
        "forzado_img": any(s.get("codec_type") == "subtitle" and s.get("codec_name") in ("hdmv_pgs_subtitle", "dvd_subtitle")
                           and (s.get("disposition") or {}).get("forced") for s in p.get("streams", [])),
    }


def paquetes(f):
    r = run([ffmpeg_bin("ffprobe"), "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
             "stream=nb_read_packets", "-of", "csv=p=0", f], timeout=3600)
    try:
        return int(r.stdout.strip().split(",")[0])
    except ValueError:
        return -1


def descodificados(f):
    """Fotogramas que de verdad salen al descodificar (más lento que contar paquetes). Hay originales con paquetes que
    no se pueden descodificar (p. ej. antes del primer fotograma clave): el convertido tendrá esos pocos de menos."""
    r = run([ffmpeg_bin("ffmpeg"), "-nostdin", "-v", "error", "-stats_period", "3600", "-i", f, "-map", "0:v:0",
             "-f", "null", "-progress", "pipe:1", "-"], timeout=7200)
    v = [x.split("=", 1)[1] for x in (r.stdout or "").splitlines() if x.startswith("frame=")]
    try:
        return int(v[-1])
    except (IndexError, ValueError):
        return -1


def desintercalado(f, dur=0):
    """MB que separan en el archivo el vídeo y la pista de audio más alejada del mismo instante (a mitad). Un MKV con
    un audio en bloque (al principio o al final) da DirectPlayError en ExoPlayer (Emby/Jellyfin en Android TV): lee en
    orden y no llega. Cada audio se mira por separado: en un montaje el original va bien y el añadido no."""
    try:
        p = probe(f)
    except Exception:
        return 0
    dur = dur or float((p.get("format") or {}).get("duration") or 0)
    audios = {s["index"] for s in p.get("streams", []) if s.get("codec_type") == "audio"}
    video = next((s["index"] for s in p.get("streams", []) if s.get("codec_type") == "video"
                  and not (s.get("disposition") or {}).get("attached_pic")), None)
    if not audios or video is None:
        return 0
    # una sola lectura de todas las pistas desde mitad (saltar con solo el audio puede obligar a leer el archivo entero)
    try:
        r = run([ffmpeg_bin("ffprobe"), "-v", "error", "-read_intervals", f"{max(0, dur / 2):.0f}%+#600",
                 "-show_entries", "packet=stream_index,pos", "-of", "csv=p=0", f], timeout=120)
    except Exception:
        return 0
    pos = {}
    for linea in (r.stdout or "").splitlines():
        k, _, x = linea.partition(",")
        if k.isdigit() and int(k) not in pos and x.strip().isdigit():
            pos[int(k)] = int(x)
    if video not in pos:
        return 0
    if audios - set(pos):                  # 600 paquetes seguidos sin esa pista: está en otra parte del archivo
        return 1 << 20
    return max(abs(pos[video] - pos[a]) for a in audios) >> 20


INTERCALADO_MB = 64        # más separación que esto entre audio y vídeo = mal intercalado


def intercalar(f, dur=0):
    """Remux sin recodificar que reparte el audio a lo largo del archivo (lo abre dos veces: vídeo de una entrada,
    lo demás de otra). Solo sustituye si salen las mismas pistas, la misma duración y ya intercalado."""
    tmp = f + ".intercalar.part"
    fmt = "mp4" if f.lower().endswith((".mp4", ".m4v")) else "mov" if f.lower().endswith(".mov") else "matroska"
    try:
        r = subprocess.run([ffmpeg_bin("ffmpeg"), "-v", "error", "-nostdin", "-y", "-i", f, "-i", f, "-map", "0:v",
                            "-map", "1", "-map", "-1:v", "-map_metadata", "1", "-map_chapters", "1", "-c", "copy",
                            "-max_interleave_delta", "0", "-f", fmt, tmp], capture_output=True, text=True, timeout=3600)
        if r.returncode:
            return False
        a, b = resumen(probe(f), 0), resumen(probe(tmp), 0)
        if (a["audios"], a["subs"]) != (b["audios"], b["subs"]) or abs(a["dur"] - b["dur"]) > 1:
            return False
        if desintercalado(tmp, dur or b["dur"]) > INTERCALADO_MB:
            return False
        os.replace(tmp, f)
        return True
    except Exception:
        return False
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def cuadran_fotogramas(src, out, margen=2):
    """(bien, fotogramas del convertido, del original). Si los paquetes no cuadran, se cuenta lo que el original
    da al descodificarlo: si el convertido tiene esos, no falta nada."""
    pa, pb = paquetes(src), paquetes(out)
    if pa <= 0 or abs(pa - pb) <= margen:
        return True, pb, pa
    if pb < pa:
        d = descodificados(src)
        if d > 0 and abs(d - pb) <= margen:
            return True, pb, d
    return False, pb, pa


# ───────────────────────── comando ─────────────────────────
# ── pasos extra de un perfil (como los plugins de Tdarr, pero con nombre claro y sin programar)
def extras(perfil, paso):
    return [x for x in (perfil.get("extras") or []) if isinstance(x, dict) and x.get("id") == paso and x.get("on", True)]


def filtros_extra(perfil, info=None):
    """Filtros de vídeo de los pasos del perfil (etapa «video» de forjarr/pasos). info: resumen() del original."""
    from . import pasos
    ctx = {"perfil": perfil, "info": info or {}}
    return [f for x, fn in pasos.activos(perfil, "video") for f in fn(x, ctx) if f]


def paso_activo(perfil, pid):
    return any(isinstance(x, dict) and x.get("id") == pid and x.get("on", True) for x in perfil.get("extras") or [])


TONOS = ("hable", "mobius", "reinhard")


def tonemap(metodo="hable"):
    """HDR (PQ/HLG, BT.2020) -> SDR BT.709 en CPU (zscale + tonemap): vale con cualquier motor y cualquier ffmpeg con zimg."""
    metodo = metodo if metodo in TONOS else "hable"
    return (f"zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap={metodo}:desat=0,"
            "zscale=t=bt709:m=bt709:r=tv")


ASPECTOS = {"16:9": 16 / 9, "4:3": 4 / 3, "21:9": 64 / 27, "2.39:1": 2.39, "1.85:1": 1.85, "1:1": 1.0, "9:16": 9 / 16}


def encajar(w, h, aspecto, modo="bandas"):
    """Llevar un vídeo a otra proporción: con bandas negras (no se pierde nada) o recortando. Devuelve (filtro, ancho, alto)
    o ("", w, h) si ya la tiene. Medidas pares (las piden los codificadores)."""
    a = ASPECTOS.get(aspecto)
    if not a or not w or not h or abs(w / h - a) < 0.01:
        return "", w, h
    par = lambda v: int(round(v / 2)) * 2
    if modo == "recortar":
        nw, nh = par(min(w, h * a)), par(min(h, w / a))
        return f"crop={nw}:{nh}", nw, nh
    nw, nh = par(max(w, h * a)), par(max(h, w / a))
    return f"pad={nw}:{nh}:(ow-iw)/2:(oh-ih)/2:black,setsar=1", nw, nh


def conserva_dv(perfil):
    """¿El perfil quiere el Dolby Vision del original en el convertido? En HEVC lo mete el servidor (dovi.py, solo MKV);
    en AV1 lo pasa SVT-AV1 al convertir (perfil 10), así que solo por CPU."""
    if perfil.get("dolby_vision") != "conservar":
        return False
    return perfil.get("codec") == "av1" or (perfil.get("codec") == "hevc" and (perfil.get("contenedor") or "mkv") == "mkv")


DESENTRELAZAR = "bwdif=mode=send_frame:parity=auto:deint=interlaced"      # solo toca los fotogramas entrelazados


def desentrelaza(perfil, info):
    """¿Sale desentrelazado? Con el paso «desentrelazar», o solo si el original es entrelazado (salvo que el perfil diga
    entrelazado = conservar): HEVC/AV1 entrelazado se ve con peines en muchas teles y apps."""
    return paso_activo(perfil, "desentrelazar") or (bool(info.get("entrelazado")) and perfil.get("entrelazado") != "conservar")


def ajuste_referencia(perfil, info):
    """Lo que hay que hacer al original para compararlo (VMAF) con el convertido: el mismo recorte de bandas y, si se
    pasa a SDR, el mismo tono. Devuelve (filtros acabados en coma o "", ancho, alto) del original ya ajustado."""
    f, w, h = [], info.get("width") or 1920, info.get("height") or 1080
    if desentrelaza(perfil, info):
        f.append(DESENTRELAZAR)
    rc = perfil.get("_recorte") if paso_activo(perfil, "recortar") else ""
    if rc:
        f.append(rc)
        w, h = (int(v) for v in rc[5:].split(":")[:2])
    if info.get("hdr") and paso_activo(perfil, "sdr"):
        x = next(x for x in perfil["extras"] if isinstance(x, dict) and x.get("id") == "sdr")
        f.append(tonemap(x.get("metodo")))
    if paso_activo(perfil, "encajar"):            # bandas o recorte a otra proporción: el original igual, o el VMAF no cuadra
        x = next(x for x in perfil["extras"] if isinstance(x, dict) and x.get("id") == "encajar")
        fe, w, h = encajar(w, h, x.get("aspecto"), x.get("modo"))
        if fe:
            f.append(fe)
    return (",".join(f) + ",") if f else "", w, h


def detectar_bandas(f, dur, ancho, alto, muestras=8):
    """Bandas negras: «crop=w:h:x:y» que vale para todo el archivo (la unión de lo que se ve en varias muestras
    repartidas), o "" si no hay o son de menos del 2 %. Se mide una vez por archivo, antes de repartirlo en trozos."""
    dur = float(dur or 0)
    puntos = [dur * (i + 1) / (muestras + 2) for i in range(muestras)] if dur > 60 else [max(0.0, dur / 2 - 1)]
    x0 = y0 = 10 ** 9
    x1 = y1 = vistos = 0
    for ss in puntos:
        r = run([ffmpeg_bin(), "-hide_banner", "-nostdin", "-v", "info", "-ss", f"{ss:.1f}", "-i", f, "-map", "0:v:0",
                 "-t", "2", "-vf", "cropdetect=limit=0.094:round=2:reset=0", "-an", "-sn", "-f", "null", "-"], timeout=600)
        m = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", r.stderr or "")
        if not m:
            continue
        w, h, x, y = map(int, m[-1])
        if w < 16 or h < 16:              # escena en negro: no cuenta
            continue
        vistos += 1
        x0, y0, x1, y1 = min(x0, x), min(y0, y), max(x1, x + w), max(y1, y + h)
    if vistos < max(1, len(puntos) // 2) or not ancho or not alto:
        return ""
    w, h = (x1 - x0) // 2 * 2, (y1 - y0) // 2 * 2
    if w >= ancho * 0.98 and h >= alto * 0.98:
        return ""
    return f"crop={w}:{h}:{x0}:{y0}"


def extraer_adjunto(src, nombre, destino):
    """Saca el adjunto `nombre` de un MKV con mkvextract. Lanza si no hay MKVToolNix o no es un MKV."""
    from .dovi import herramienta
    mkvmerge = herramienta("mkvmerge", bajar=False)
    exe = "mkvextract" + os.path.splitext(mkvmerge)[1]
    d = json.loads(run([mkvmerge, "-J", src], timeout=60).stdout)
    n = next(a["id"] for a in d.get("attachments") or [] if a.get("file_name") == nombre)
    run([os.path.join(os.path.dirname(mkvmerge), exe), src, "attachments", f"{n}:{destino}"], timeout=120)


def sacar_portadas(src, p, carpeta, prefijo=""):
    """MKV: la carátula es un adjunto que ffmpeg presenta como pista de vídeo y no sabe volver a guardar como adjunto.
    Se saca a un archivo para que comando() la vuelva a adjuntar. Devuelve [{"ruta", "mime", "nombre"}]."""
    out, agotado = [], False
    for x in p.get("streams", []):
        if x.get("codec_type") != "video" or not (x.get("disposition") or {}).get("attached_pic"):
            continue
        tags = x.get("tags") or {}
        ext = "png" if x.get("codec_name") == "png" else "jpg"
        nombre = tags.get("filename") or f"cover.{ext}"
        # prefijo (el trabajo): dos conversiones a la vez en la misma carpeta no se pisan ni se borran la carátula
        ruta = os.path.join(carpeta, f"portada-{prefijo}{len(out)}-{re.sub(r'[^A-Za-z0-9_.-]', '', nombre)}")
        # MKV: mkvextract lo saca al momento, sin leer el resto del archivo
        with contextlib.suppress(Exception):  # mejor esfuerzo: si no se puede, se sigue con ffmpeg
            extraer_adjunto(src, nombre, ruta)
        # Sin MKVToolNix, o MP4 (la carátula es una pista de vídeo de verdad): ffmpeg, que puede leer el archivo entero.
        # Una carátula no vale perder la película: si por la red no da tiempo (Se armó el Belén, 46 GB), se sigue sin ella.
        if not (os.path.isfile(ruta) and os.path.getsize(ruta) > 0) and not agotado:
            try:
                run([ffmpeg_bin(), "-v", "error", "-y", "-i", src, "-map", f"0:{x['index']}", "-frames:v", "1",
                     "-c:v", "png" if ext == "png" else "mjpeg", "-q:v", "2", "-f", "image2", ruta], timeout=300)
            except subprocess.TimeoutExpired:
                agotado = True
                log(f"carátula {nombre}: ffmpeg no la saca en 5 min, se sigue sin ella")
                with contextlib.suppress(OSError):
                    os.remove(ruta)
        if os.path.isfile(ruta) and os.path.getsize(ruta) > 0:
            out.append({"ruta": ruta, "mime": tags.get("mimetype") or f"image/{'png' if ext == 'png' else 'jpeg'}",
                        "nombre": nombre})
    return out


def video_args(codec, engine, perfil, src_info):
    """Parámetros de vídeo para un motor. perfil: dict con bits10, calidad{engine:n}, preset_cpu, max_alto."""
    enc = ENCODER[(codec, engine)]
    q = (perfil.get("calidad") or {}).get(engine, CALIDAD[codec].get(engine, 0))
    bits10 = bool(perfil.get("bits10", True)) and codec != "h264"
    filtros = filtros_extra(perfil, src_info)
    if desentrelaza(perfil, src_info) and DESENTRELAZAR not in filtros:
        filtros.insert(0, DESENTRELAZAR)
    alto = int(perfil.get("max_alto") or 0)
    h0 = src_info.get("height") or 0
    if alto and (h0 > alto or (perfil.get("agrandar") and 0 < h0 < alto)):     # agrandar: solo si el perfil lo pide
        filtros.append(f"scale=-2:{alto}:flags=lanczos" if h0 < alto else f"scale=-2:{alto}")
    a = []
    if engine == "nvenc":
        filtros.append("format=p010le" if bits10 else "format=yuv420p")
        a = ["-c:v", enc, "-preset", "p7", "-tune", "hq", "-rc", "vbr", "-cq", str(q), "-b:v", "0", "-bf", "3",
             "-spatial-aq", "1"]
        if codec == "hevc":
            a += ["-b_ref_mode", "middle", "-profile:v", "main10" if bits10 else "main"]
    elif engine == "amf":
        filtros.append("format=p010le" if bits10 else "format=nv12")
        a = ["-c:v", enc, "-quality", "quality", "-rc", "cqp", "-qp_i", str(q), "-qp_p", str(q + 2)]
        if codec != "av1":
            a += ["-qp_b", str(q + 4)]
        if codec == "hevc":
            a += ["-profile:v", "main10" if bits10 else "main"]
    elif engine == "qsv":
        filtros.append("format=p010le" if bits10 else "format=nv12")
        a = ["-c:v", enc, "-preset", "slower", "-global_quality", str(q), "-look_ahead_depth", "40"]
        if codec == "hevc":
            a += ["-profile:v", "main10" if bits10 else "main"]
    elif engine == "vaapi":
        filtros += ["format=p010" if bits10 else "format=nv12", "hwupload"]
        a = ["-c:v", enc, "-rc_mode", "CQP", "-qp", str(q)]
        if codec == "hevc":
            a += ["-profile:v", "main10" if bits10 else "main"]
    else:
        preset = (perfil.get("preset_cpu") or {}).get(codec) or PRESET_CPU.get(codec, "")
        var = perfil.get("variante") if perfil.get("variante") in VARIANTES.get(codec, []) else (VARIANTES.get(codec) or [""])[0]
        if codec == "prores":
            filtros.append("format=yuva444p10le" if var.startswith("4444") else "format=yuv422p10le")
            return (["-vf", ",".join(filtros)]), ["-c:v", enc, "-profile:v", str(_PRORES[var]), "-vendor", "apl0"] + _color(src_info, perfil)
        if codec == "dnxhr":
            filtros.append({"hqx": "format=yuv422p10le", "444": "format=yuv444p10le"}.get(var, "format=yuv422p"))
            return (["-vf", ",".join(filtros)]), ["-c:v", enc, "-profile:v", "dnxhr_" + var] + _color(src_info, perfil)
        if codec == "ffv1":            # sin pérdida: el mismo formato de color que el original
            return ((["-vf", ",".join(filtros)] if filtros else []),
                    ["-c:v", enc, "-level", "3", "-g", "1", "-slices", "16", "-slicecrc", "1"] + _color(src_info, perfil))
        if codec == "mpeg2":
            filtros.append("format=yuv420p")
            return (["-vf", ",".join(filtros)]), ["-c:v", enc, "-q:v", str(q or 4), "-maxrate", "40M", "-bufsize", "9M"] + _color(src_info, perfil)
        if codec == "hevc":
            a = ["-c:v", enc, "-preset", preset, "-crf", str(q), "-x265-params", "log-level=error"]
        elif codec == "av1":
            a = ["-c:v", enc, "-preset", str(preset), "-crf", str(q), "-svtav1-params",
                 "tune=0:enable-qm=1:qm-min=0" if src_info.get("hdr") else "tune=0"]   # HDR: matrices de cuantización (menos bandas)
            if src_info.get("dv"):         # SVT-AV1 pasa el RPU del original como Dolby Vision 10.x; si no, AV1 limpio con HDR10(+)
                a += ["-dolbyvision", "1" if conserva_dv(perfil) else "0"]
        elif codec == "vp9":           # -cpu-used: 0 lento y pequeño … 5 rápido
            a = ["-c:v", enc, "-crf", str(q), "-b:v", "0", "-row-mt", "1", "-deadline", "good", "-cpu-used", str(preset)]
        else:
            a = ["-c:v", enc, "-preset", preset, "-crf", str(q)]
        filtros.append("format=yuv420p10le" if bits10 else "format=yuv420p")
    if codec == "hevc" and engine in GPU_ENGINES:
        w, h = src_info.get("width") or 1920, src_info.get("height") or 1080
        if alto and h > alto:
            w, h = round(w * alto / h), alto
        lv = nivel_hevc(w, h, src_info.get("fps"))
        # la opción -level de cada codificador, no el filtro hevc_metadata: rompía la salida con AMF («Invalid data») y
        # con NVENC tiraba los paquetes con SEI de subtítulos (rc 0 pero archivo roto). «5», no «5.0»: qsv/vaapi
        a += ["-level", f"{lv / 30:.1f}".removesuffix(".0")]
    kbps = int(perfil.get("kbps") or 0)
    if perfil.get("modo") == "bitrate" and kbps > 0:
        a = con_bitrate(a, engine, kbps)
    a += _color(src_info, perfil)
    return (["-vf", ",".join(filtros)] if filtros else []), a


_CALIDAD_ARGS = {"-cq", "-crf", "-qp", "-qp_i", "-qp_p", "-qp_b", "-global_quality", "-q:v"}


def con_bitrate(a, engine, kbps):
    """Bitrate fijo (para streaming o plataformas que lo exigen) en vez de calidad constante: fuera los parámetros de
    calidad, el control de ritmo en su modo de bitrate y un tope de picos de 1,5× con colchón de 2×."""
    out, i = [], 0
    while i < len(a):
        k = a[i]
        if k in _CALIDAD_ARGS or (k == "-b:v" and i + 1 < len(a) and a[i + 1] == "0"):
            i += 2
            continue
        if k == "-rc" and engine == "amf":
            out += [k, "vbr_peak"]
            i += 2
            continue
        if k == "-rc_mode":
            out += [k, "VBR"]
            i += 2
            continue
        out.append(k)
        i += 1
    return out + ["-b:v", f"{kbps}k", "-maxrate", f"{int(kbps * 1.5)}k", "-bufsize", f"{kbps * 2}k"]


def _color(src_info, perfil):
    """HDR10: se conservan los datos de color de origen (salvo que el perfil lo pase a SDR)."""
    if src_info.get("hdr") and paso_activo(perfil, "sdr"):
        return ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
    if src_info.get("hdr"):
        return ["-color_primaries", "bt2020", "-color_trc", src_info.get("trc") or "smpte2084", "-colorspace", "bt2020nc"]
    return []


# ── pistas: qué audios y subtítulos se quedan (reglas del perfil)
_IDIOMAS = {"es": "spa", "en": "eng", "fr": "fre fra", "de": "ger deu", "it": "ita", "pt": "por", "ja": "jpn", "ko": "kor",
            "zh": "chi zho", "ca": "cat", "eu": "baq eus", "gl": "glg", "ru": "rus", "nl": "dut nld", "pl": "pol", "sv": "swe",
            "da": "dan", "no": "nor nob", "fi": "fin", "tr": "tur", "ar": "ara", "hi": "hin", "he": "heb", "el": "gre ell",
            "cs": "cze ces", "hu": "hun", "ro": "rum ron", "th": "tha", "uk": "ukr", "la": "lat"}
_SIN_IDIOMA = {"", "und", "unk", "mis", "zxx", "mul", "none", "unknown"}


def idiomas(txt):
    """«es, en» o «spa,eng» -> {'es','spa','en','eng'}; vacío = todos."""
    out = set()
    for x in str(txt or "").replace(";", ",").replace(" ", ",").split(","):
        x = x.strip().lower()
        if not x:
            continue
        out.add(x)
        for k, v in _IDIOMAS.items():
            if x == k or x in v.split():
                out.add(k)
                out.update(v.split())
    return out


def _comentario(s):
    t = ((s.get("tags") or {}).get("title") or "").lower()
    return bool((s.get("disposition") or {}).get("comment")) or any(w in t for w in ("comment", "comentario", "commentary"))


def pistas(p, perfil):
    """(audios, subtítulos) que se conservan, como listas de streams. Nunca deja un vídeo sin audio: si ninguna pista
    cumple, se quedan todas. Las pistas sin idioma se conservan siempre."""
    au = [s for s in p.get("streams", []) if s.get("codec_type") == "audio"]
    su = [s for s in p.get("streams", []) if s.get("codec_type") == "subtitle"]
    lang = lambda s: ((s.get("tags") or {}).get("language") or "").lower()
    ia, isub = idiomas(perfil.get("idiomas_audio")), idiomas(perfil.get("idiomas_subs"))
    if "original" in ia:        # «original» sin resolver (sin Sonarr/Radarr o idioma desconocido): no se quita ningún audio
        ia = set()
    a2 = [s for s in au if (not ia or lang(s) in _SIN_IDIOMA or lang(s) in ia)
          and not (perfil.get("quitar_comentarios") and _comentario(s))]
    if au and not a2:
        a2 = au
    s2 = [] if perfil.get("quitar_subs") else [s for s in su if not isub or lang(s) in _SIN_IDIOMA or lang(s) in isub]
    return a2, s2


# ── audio: reglas por pista, como en Tdarr pero con nombres claros
AUDIO_ENC = {"ac3": "ac3", "eac3": "eac3", "aac": "aac", "opus": "libopus", "flac": "flac", "mp3": "libmp3lame"}
AUDIO_MAX_CANALES = {"ac3": 6, "eac3": 6, "aac": 8, "opus": 8, "flac": 8, "mp3": 2}


def _codec_audio(s):
    """dts, dts-hd ma, truehd, eac3, ac3, aac… (el perfil DTS-HD cuenta también como «dts»)."""
    c = (s.get("codec_name") or "").lower()
    prof = (s.get("profile") or "").lower()
    if c == "dts" and "ma" in prof:
        return {"dts", "dtshd", "dts-hd"}
    if c == "dts" and "hra" in prof:
        return {"dts", "dtshd", "dts-hd"}
    return {c}


def _toca(de, s):
    """¿La regla se aplica a esta pista? «de» vacío = a todas; si no, lista de códecs o idiomas."""
    quiere = {x.strip().lower() for x in str(de or "").split(",") if x.strip()}
    if not quiere or "todas" in quiere:
        return True
    lang = ((s.get("tags") or {}).get("language") or "").lower()
    return bool(quiere & _codec_audio(s)) or bool(lang and lang in idiomas(",".join(quiere)))


# ── reglas estructuradas (las que crea la web): {formatos: [...], idioma: "es", criterio: "mejor"|"primera"}
SIN_PERDIDA = {"truehd", "dts-hd", "flac", "pcm"}
VOLUMEN = {"normalizado": "loudnorm=I=-18:TP=-1.5:LRA=11",           # todas las pistas al mismo volumen
           "nocturno": "loudnorm=I=-16:TP=-1.5:LRA=6"}               # menos diferencia entre explosiones y diálogos


def formato_audio(s):
    """Un nombre por pista: dts-hd (MA/HRA), dts, truehd, eac3, ac3, aac, flac, pcm, opus, mp3…"""
    c = (s.get("codec_name") or "").lower()
    if c == "dts" and any(x in (s.get("profile") or "").lower() for x in ("ma", "hra", "hd")):
        return "dts-hd"
    return "pcm" if c.startswith("pcm_") else c


def _lang(s):
    return ((s.get("tags") or {}).get("language") or "").lower()


def coincide(x, s):
    """¿La regla x se aplica a la pista s? Sin formatos ni idioma = a todas. Las reglas antiguas usan «de» (texto)."""
    fs, idi = x.get("formatos") or [], x.get("idioma") or ""
    if not fs and not idi and x.get("de") is not None:
        return _toca(x.get("de"), s)
    if fs and formato_audio(s) not in fs:
        return False
    return not idi or _lang(s) in idiomas(idi)


def calidad_audio(s):
    """Para elegir «la mejor»: sin pérdida > DTS/E-AC3 > resto; luego más canales y más bitrate."""
    f = formato_audio(s)
    return (2 if f in SIN_PERDIDA else 1 if f in ("dts", "eac3") else 0, s.get("channels") or 0, int(s.get("bit_rate") or 0))


def _elegir_audio(todos, quedan, de):
    """Pista de origen para «añadir pista». de: regla nueva (dict) o texto antiguo («primera», «mejor», idioma, códec)."""
    if isinstance(de, dict) and not (de.get("de") is not None and not de.get("formatos") and not de.get("idioma") and not de.get("criterio")):
        cands = [s for s in todos if coincide(de, s)]
        if not cands:
            return None
        if de.get("criterio") == "primera":
            return next((s for s in quedan if s in cands), cands[0])
        return max(cands, key=calidad_audio)
    if isinstance(de, dict):
        de = de.get("de")
    if de in ("primera", "", None):
        return (quedan or todos or [None])[0]
    if de == "mejor":                       # la de más canales
        return max(todos, key=lambda s: (s.get("channels") or 0), default=None)
    return next((s for s in todos if _toca(de, s)), None)


def sale_como(s, regla):
    """Formato con el que sale una pista tras su regla (para «solo si falta»)."""
    a = (regla or {}).get("a") or "copiar"
    if a == "copiar" or (a in _codec_audio(s) and not regla.get("canales")):
        return formato_audio(s)
    return "dts" if a == "nucleo" else a


def uno_por_idioma(audios):
    """De cada idioma, la mejor pista; las pistas sin idioma se quedan todas."""
    mejor = {}
    for s in audios:
        k = _lang(s)
        if k in _SIN_IDIOMA:
            continue
        if k not in mejor or calidad_audio(s) > calidad_audio(mejor[k]):
            mejor[k] = s
    return [s for s in audios if _lang(s) in _SIN_IDIOMA or mejor.get(_lang(s)) is s]


def ordenar_audio(audios, idioma):
    quiere = idiomas(idioma)
    return sorted(audios, key=lambda s: 0 if _lang(s) in quiere else 1)


CANALES_TXT = {1: "1.0", 2: "2.0", 3: "2.1", 6: "5.1", 7: "6.1", 8: "7.1"}


def nombre_audio(x, s):
    a = x.get("a") or "aac"
    ch = int(x.get("canales") or 0) or min(s.get("channels") or 2, AUDIO_MAX_CANALES.get(a, 8))
    return f"{a.upper().replace('EAC3', 'E-AC3')} {CANALES_TXT.get(ch, f'{ch}ch')}"


AUDIO_RESTO = ("copiar", "nucleo", "eac3", "ac3", "aac", "opus", "flac", "mp3")


def audio_resto(perfil):
    """La regla para los audios que no toca ningún paso: copiar (lo normal) o un formato, con canales y kbps opcionales.
    Los perfiles de antes («aac» = AAC 192, «opus» = Opus 160) siguen igual."""
    a = perfil.get("audio") or "copiar"
    if a not in AUDIO_RESTO or a == "copiar":
        return None
    r = {"a": a}
    if a == "aac" and not perfil.get("audio_kbps"):
        r["kbps"] = 192
    if perfil.get("audio_kbps"):
        r["kbps"] = int(perfil["audio_kbps"])
    if perfil.get("audio_canales"):
        r["canales"] = str(perfil["audio_canales"])
    return r


def args_audio(i, s, regla):
    """Opciones de ffmpeg para la pista de salida i a partir de la pista s y una regla {a, kbps, canales}."""
    if not regla or (regla.get("a") or "copiar") == "copiar":
        return [f"-c:a:{i}", "copy"]
    a = regla["a"]
    vol = VOLUMEN.get(regla.get("volumen") or "")
    if a == "nucleo":                       # DTS-HD MA/HRA → núcleo DTS sin recodificar (sin pérdida)
        return [f"-c:a:{i}", "copy"] + ([f"-bsf:a:{i}", "dca_core"] if "dts" in _codec_audio(s) else [])
    if a in _codec_audio(s) and not regla.get("canales") and not regla.get("forzar") and not vol:
        return [f"-c:a:{i}", "copy"]        # ya está en ese formato: no se toca
    r = [f"-c:a:{i}", AUDIO_ENC.get(a, "aac")]
    ch = int(regla.get("canales") or 0)
    tope = AUDIO_MAX_CANALES.get(a, 8)
    if ch or (s.get("channels") or 2) > tope:
        r += [f"-ac:a:{i}", str(min(ch or tope, tope))]
    filtros = [vol] if vol else []
    if a == "opus" and (ch or s.get("channels") or 2) > 2:
        r += [f"-mapping_family:a:{i}", "1"]
        filtros.append("aformat=channel_layouts=7.1|5.1|stereo")
    if filtros:
        r += [f"-filter:a:{i}", ",".join(filtros)]
    if a != "flac":
        kb = int(regla.get("kbps") or {"ac3": 640, "eac3": 768, "aac": 192, "opus": 160, "mp3": 320}.get(a, 192))
        r += [f"-b:a:{i}", f"{kb}k"]
    return r


# qué audio cabe en cada contenedor; lo que no, se convierte solo a lo más parecido
CABE = {"mp4": {"aac", "ac3", "eac3", "opus", "flac", "mp3", "alac"}, "mov": {"aac", "ac3", "eac3", "flac", "mp3", "alac", "pcm"},
        "webm": {"opus", "vorbis"}, "ts": {"aac", "ac3", "eac3", "mp2", "mp3", "dts", "truehd", "opus"}}


def cabe(regla, s, cont):
    """La regla de una pista, corregida si su resultado no cabe en el contenedor (TrueHD/DTS en MP4 → E-AC3; WebM → Opus)."""
    ok = CABE.get(cont)
    if not ok:
        return regla
    a = (regla or {}).get("a") or "copiar"
    sale = formato_audio(s) if a in ("copiar", "nucleo") or (a in _codec_audio(s) and not (regla or {}).get("canales")) else a
    if sale in ok:
        return regla
    return dict(regla or {}, a="opus" if cont == "webm" else "eac3")


def remux_cambia(p, perfil, ruta):
    """Con «sin recodificar»: ¿el perfil cambiaría algo en este archivo? (si no, ya está como se pide y no se toca)."""
    if os.path.splitext(ruta)[1].lower().lstrip(".") != (perfil.get("contenedor") or "mkv"):
        return True
    cmd = comando(ruta, "x", p, "copiar", "cpu", perfil, "x")[0]
    au = [s for s in p.get("streams", []) if s.get("codec_type") == "audio"]
    su = [s for s in p.get("streams", []) if s.get("codec_type") == "subtitle"]
    maps = [cmd[i + 1] for i, x in enumerate(cmd) if x == "-map"]
    idx = [int(m.split(":")[1]) for m in maps if m.split(":")[1].isdigit()]
    if [i for i in idx if i in {s["index"] for s in au}] != [s["index"] for s in au]:
        return True                     # quita, añade u ordena pistas de audio
    if [i for i in idx if i in {s["index"] for s in su}] != [s["index"] for s in su if s.get("codec_name") not in (None, "", "unknown", "none")]:
        return True
    for i, x in enumerate(cmd):
        if x.startswith("-c:a:") and cmd[i + 1] != "copy" or x.startswith(("-bsf:a", "-filter:a")):
            return True
        if x.startswith("-disposition:"):
            k = int(x.rsplit(":", 1)[1])
            lista = au if ":a:" in x else su
            if k < len(lista) and bool((lista[k].get("disposition") or {}).get("default")) != cmd[i + 1].startswith("default"):
                return True
    if "title=" in cmd and ((p.get("format") or {}).get("tags") or {}).get("title"):
        return True                     # «quitar el título interno» y lo tiene
    return any(x.startswith("-metadata:s:") for x in cmd) or any(x in cmd for x in ("-vf", "-filter:v"))


def quitar_audio(audios, perfil):
    """Etapa «pistas» de los pasos (quitar, una por idioma, ordenar…), en el orden del perfil."""
    from . import pasos
    ctx = {"perfil": perfil}
    for x, fn in pasos.activos(perfil, "pistas"):
        audios = fn(audios, x, ctx)
    return audios


ESTADISTICAS = re.compile(r"^(BPS|NUMBER_OF_BYTES|NUMBER_OF_FRAMES|_STATISTICS_[A-Z_]+)(-[a-z]{3})?$")


def sin_estadisticas(s, sel):
    """Etiquetas de estadísticas de mkvmerge (BPS, NUMBER_OF_BYTES…) de una pista recodificada: describen el original y
    Emby/Jellyfin enseñarían el bitrate viejo. Valor vacío = ffmpeg la quita (DURATION la reescribe él)."""
    return [y for k in (s.get("tags") or {}) if ESTADISTICAS.match(k) for y in (f"-metadata:s:{sel}", f"{k}=")]


def comando(src, out, p, codec, engine, perfil, progreso, solo_video=False, unir=None):
    """ffmpeg completo: vídeo recodificado; audio, subtítulos copiables, adjuntos y capítulos tal cual.
    solo_video: un trozo de un archivo repartido en equipo. unir: lista concat de los trozos ya convertidos, que se juntan
    (sin recodificar) con el audio, subtítulos, adjuntos y capítulos del original."""
    info = resumen(p)
    vs = next((s for s in p["streams"] if s.get("codec_type") == "video"), {})
    info["trc"] = vs.get("color_transfer")
    copia = codec == "copiar"                # «sin recodificar»: solo audio, subtítulos y contenedor
    vf, va = ([], ["-c:v", "copy"]) if unir or copia else video_args(codec, engine, perfil, info)
    if solo_video:
        cmd = [ffmpeg_bin(), "-hide_banner", "-nostdin", "-y", "-loglevel", "error", "-nostats", "-progress", progreso]
        cmd += _hw_in(engine) + ["-i", src, "-map", f"0:{vs.get('index', 0)}", "-an", "-sn", "-dn", "-map_chapters", "-1",
                                 "-fps_mode", "passthrough"] + vf + va + [out]
        return cmd, 0, 0
    cont = perfil.get("contenedor") or "mkv"
    mp4, webm = cont in ("mp4", "mov"), cont == "webm"       # MOV se escribe como MP4 (misma familia)
    ts = cont == "ts"                     # MPEG-TS: solo subtítulos DVB, sin adjuntos
    from . import pasos
    audios, subs = pistas(p, perfil)
    ctx0 = {"perfil": perfil}
    for x, fn in pasos.activos(perfil, "subs"):          # pasos de subtítulos: quitar por formato, ordenar…
        subs = fn(subs, x, ctx0)
    smap, sargs, n, subs_ok = [], [], 0, []
    for s in subs:
        c = s.get("codec_name")
        if c in (None, "", "unknown", "none"):
            continue                      # una pista «unknown» rompe la conversión entera
        if ts and c != "dvb_subtitle":
            continue
        if (mp4 or webm) and c not in ("mov_text", "subrip", "ass", "ssa", "webvtt"):
            continue                      # PGS/VobSub no caben en MP4 ni WebM
        smap += ["-map", f"0:{s['index']}"]
        subs_ok.append(s)
        if mp4:
            sargs += [f"-c:s:{n}", "mov_text"]
        elif webm:
            sargs += [f"-c:s:{n}", "webvtt"]
        elif c == "mov_text":
            sargs += [f"-c:s:{n}", "srt"]
        n += 1
    audios = quitar_audio(audios, perfil)
    todos = [s for s in p.get("streams", []) if s.get("codec_type") == "audio"]
    ctx = {"perfil": perfil, "todos": todos, "audios": audios, "salen": [], "subs": subs_ok}
    base = audio_resto(perfil)
    aa, salen = [], ctx["salen"]
    reglas = pasos.activos(perfil, "regla")
    for i, s in enumerate(audios):           # cada pista con su regla: la primera que le toque, o la general
        regla = next((r for r in (fn(x, s, ctx) for x, fn in reglas) if r), base)
        regla = cabe(regla, s, cont)
        r = args_audio(i, s, regla)
        aa += r
        if r[1] != "copy":                   # convertida: el nombre viejo («TrueHD Atmos 7.1») ya no vale
            aa += [f"-metadata:s:a:{i}", f"title={nombre_audio(regla, s)}"] + sin_estadisticas(s, f"a:{i}")
        elif "dca_core" in r:
            aa += [f"-metadata:s:a:{i}", "title=DTS"]
        salen.append((sale_como(s, regla), _lang(s), s.get("channels") or 0))
    vind = vs.get("index", 0)
    # original con el audio en bloque: se abre dos veces (vídeo de una entrada, lo demás de otra) para que salga intercalado
    doble = bool(p.get("_desintercalado")) and not unir
    e = "1" if (unir or doble) else "0"           # índice de entrada del original (audio, subtítulos…)
    smap = [x.replace("0:", e + ":", 1) if x.startswith("0:") else x for x in smap]
    cmd = [ffmpeg_bin(), "-hide_banner", "-nostdin", "-y", "-loglevel", "error", "-nostats", "-progress", progreso]
    amap = [x for s in audios for x in ("-map", f"{e}:{s['index']}")]
    if unir:
        cmd += ["-f", "concat", "-safe", "0", "-i", unir, "-i", src, "-map", "0:v:0"] + amap + smap
    else:
        cmd += ([] if copia else _hw_in(engine)) + ["-i", src] + (["-i", src] if doble else []) + ["-map", f"0:{vind}"] + amap + smap
    if doble or unir:       # dos entradas que se leen a ritmos distintos: sin esto el audio puede salir en bloque
        cmd += ["-max_interleave_delta", "0"]
    cmd += ["-map_chapters", e, "-map_metadata", e, "-fps_mode", "passthrough", "-max_muxing_queue_size", "4096"]
    # MP4: la carátula es una pista con «attached_pic». En MKV es un adjunto que ffmpeg no sabe recolocar (saldría como 2.ª
    # pista de vídeo y confunde a los reproductores), así que ahí no se copia.
    portadas = [] if not mp4 else [x for x in p.get("streams", []) if x.get("codec_type") == "video"
                                and (x.get("disposition") or {}).get("attached_pic") and x.get("index") != vind]
    if portadas:                         # se copia tal cual y sigue siendo carátula
        cmd += [y for x in portadas for y in ("-map", f"{e}:{x['index']}")]
        vf = ["-filter:v:0" if y == "-vf" else y for y in vf]
        va = [f"{y}:0" if y in ("-c:v", "-profile:v") else "-level:v:0" if y == "-level" else y for y in va]   # la carátula se copia: ni nivel HEVC
        for k in range(len(portadas)):
            va += [f"-c:v:{k + 1}", "copy", f"-disposition:v:{k + 1}", "attached_pic"]
    if not copia:                        # vídeo recodificado: fuera las estadísticas del original
        va += sin_estadisticas(vs, "v:0")
    cmd += vf + va + aa + (["-c:s", "copy"] if not (mp4 or webm) else []) + sargs
    if not (mp4 or webm or ts):
        cmd += ["-c:t", "copy"]
        nt = sum(1 for x in p.get("streams", []) if x.get("codec_type") == "attachment")
        for k, x in enumerate(p.get("_portadas") or []):    # carátulas sacadas antes por el nodo: vuelven como adjunto
            cmd += ["-attach", x["ruta"], f"-metadata:s:t:{nt + k}", f"mimetype={x['mime']}",
                    f"-metadata:s:t:{nt + k}", f"filename={x['nombre']}"]
    elif mp4:
        cmd += ["-movflags", "+faststart"]
        if codec == "hevc" or (copia and vs.get("codec_name") == "hevc"):
            cmd += ["-tag:v:0" if portadas else "-tag:v", "hvc1"]
    n_aud = len(audios)
    for x, fn in pasos.activos(perfil, "anadir"):      # pistas nuevas sacadas de otras (AC3 5.1 del TrueHD, estéreo…)
        for nueva in fn(x, ctx):
            src_a, regla = nueva["de"], nueva["regla"]
            regla = cabe(regla, src_a, cont)
            cmd += ["-map", f"{e}:{src_a['index']}"] + args_audio(n_aud, src_a, regla)
            lang = (src_a.get("tags") or {}).get("language")
            if lang:
                cmd += [f"-metadata:s:a:{n_aud}", f"language={lang}"]
            cmd += [f"-metadata:s:a:{n_aud}", f"title={nueva['titulo']}", f"-disposition:a:{n_aud}", "0"]
            salen.append((regla.get("a") or "aac", _lang(src_a), int(regla.get("canales") or 0) or src_a.get("channels") or 2))
            n_aud += 1
    if not (mp4 or webm or ts):     # los adjuntos (fuentes) al final: con una pista mapeada detrás, ffmpeg 8 le manda
        cmd += ["-map", f"{e}:t?"]  # sus paquetes al adjunto y falla («Received a packet for an attachment stream»)
    for x, fn in pasos.activos(perfil, "final"):       # disposiciones, título, opciones de ffmpeg a mano
        cmd += fn(x, ctx)
    cmd.append(out)
    return cmd, n, n_aud


def leer_progreso(fich):
    """(segundos de salida, fps, fotogramas). Ojo: con subtítulos PGS el out_time de ffmpeg se queda congelado;
    por eso también se devuelve el número de fotogramas."""
    try:
        with open(fich, errors="replace") as f:
            l = f.read().splitlines()[-14:]
    except OSError:
        return 0.0, 0.0, 0
    d = dict(x.split("=", 1) for x in l if "=" in x)
    try:
        ot = d.get("out_time_us", "0")
        return (int(ot) / 1e6 if ot.lstrip("-").isdigit() else 0.0), float(d.get("fps", 0) or 0), int(d.get("frame", 0) or 0)
    except ValueError:
        return 0.0, 0.0, 0


def fotogramas_estimados(p, dur):
    v = next((s for s in p.get("streams", []) if s.get("codec_type") == "video"), {})
    try:
        n = int(v.get("nb_frames") or 0)
        if n:
            return n
        a, b = (v.get("avg_frame_rate") or v.get("r_frame_rate") or "0/1").split("/")
        return int(float(a) / float(b) * dur) if float(b) else 0
    except (ValueError, ZeroDivisionError):
        return 0


def _recorte(k):
    """Filtros para adelantar el convertido (k > 0) o el original (k < 0) k fotogramas."""
    return (f"trim=start_frame={k}," if k > 0 else "", f"trim=start_frame={-k}," if k < 0 else "")


def desfase(dist, ref, ss=None, rango=2, ref_f=""):
    """Cuántos fotogramas hay que mover el convertido para que case con el original. Al saltar a mitad de archivo
    (-ss) cada vídeo cae en un fotograma distinto si sus marcas de tiempo no empiezan igual (p. ej. vídeo a 2,879 s y
    audio a 0,024 s en el original): VMAF compara fotogramas vecinos y da 40-57 a conversiones de ~95.
    Se prueba cada desplazamiento con PSNR en pequeño (3 s a 480p, rápido) y vale el que más se parece."""
    corte = ["-ss", str(ss)] if ss is not None else []
    mejor, k_mejor = None, 0
    for k in range(-rango, rango + 1):
        a, b = _recorte(k)
        r = run([ffmpeg_bin(), "-hide_banner"] + corte + ["-t", "4", "-i", dist] + corte + ["-t", "4", "-i", ref, "-lavfi",
                 f"[0:v]{a}setpts=N/FRAME_RATE/TB,scale=480:-2,format=yuv420p[d];[1:v]{b}{ref_f}setpts=N/FRAME_RATE/TB,"
                 f"scale=480:-2,format=yuv420p[r];[d][r]psnr", "-frames:v", "72", "-f", "null", "-"], timeout=300)
        m = re.search(r"average:([\d.]+|inf)", r.stderr)
        if m:
            v = float("inf") if m.group(1) == "inf" else float(m.group(1))
            if mejor is None or v > mejor:
                mejor, k_mejor = v, k
    return k_mejor


def vmaf_par(dist, ref, ancho, alto, ss=None, t=None, hilos=4, ref_f=""):
    """VMAF de dist (convertido) contra ref (original). Se mide con dos alineaciones, por marca de tiempo y por número de
    fotograma (corrigiendo el desfase que deja el salto con -ss, ver desfase()), y vale la mejor: desalinear solo puede
    BAJAR la nota, así que quedarse con la mayor nunca da por buena una conversión mala."""
    corte = ["-ss", str(ss), "-t", str(t)] if ss is not None else []
    try:
        a, b = _recorte(desfase(dist, ref, ss, ref_f=ref_f))
    except Exception:
        a, b = "", ""
    mejor = None
    for pd, pr in (("", ""), (a + "setpts=N/FRAME_RATE/TB,", b + "setpts=N/FRAME_RATE/TB,")):
        r = run([ffmpeg_bin(), "-hide_banner"] + corte + ["-i", dist] + corte + ["-i", ref, "-lavfi",
                 f"[0:v]{pd}scale={ancho}:{alto}:flags=bicubic,format=yuv420p[d];[1:v]{pr}{ref_f}format=yuv420p[r];"
                 f"[d][r]libvmaf=n_subsample=3:n_threads={hilos}", "-f", "null", "-"], timeout=3600)
        for linea in r.stderr.splitlines():
            if "VMAF score" in linea:
                try:
                    v = float(linea.split(":")[-1])
                except ValueError:
                    continue
                mejor = v if mejor is None else max(mejor, v)
    return mejor


def _posiciones(trozos):
    return [0.2, 0.5, 0.8][:trozos] if trozos <= 3 else [i / (trozos + 1) for i in range(1, trozos + 1)]


def vmaf(src, out, dur, ancho, alto, trozos=3, seg=20, hilos=4, ref_f=""):
    """VMAF en varios trozos repartidos (20/50/80 %), 1 de cada 3 fotogramas; la nota es la del PEOR trozo.
    (El mínimo por fotograma no sirve: los fundidos a negro dan 0.)"""
    notas = [n for n in (vmaf_par(out, src, ancho, alto, max(0.0, dur * pos), seg, hilos, ref_f) for pos in _posiciones(trozos))
             if n is not None]
    return min(notas) if notas else None


def bytes_audio(p, dur):
    """Lo que ocupan audio y subtítulos (no cambian al convertir), estimado por su bitrate."""
    b = 0
    for s in p.get("streams", []):
        if s.get("codec_type") in ("audio", "subtitle"):
            with contextlib.suppress(ValueError):  # mejor esfuerzo: si no se puede, se sigue sin ello
                b += int(s.get("bit_rate") or (s.get("tags") or {}).get("BPS") or 0) / 8 * dur
    return b


def prueba(src, p, size, codec, engine, perfil, carpeta, medir=True, prefijo=None, trozos=3, seg=20, avance=None, **kw):
    """Antes de convertir entero: unas muestras de 20 s con los MISMOS ajustes. Devuelve (tamaño final estimado / original,
    peor VMAF de las muestras o None). Cuesta un minuto y evita horas en archivos que al final se descartarían."""
    inf = resumen(p, size)
    dur = inf["dur"]
    if dur < seg * 4:
        return None, None
    vs = next((s for s in p["streams"] if s.get("codec_type") == "video"), {})
    inf["trc"] = vs.get("color_transfer")
    vf, va = video_args(codec, engine, perfil, inf)
    ref_f, rw, rh = ajuste_referencia(perfil, inf)
    os.makedirs(carpeta, exist_ok=True)
    pre = prefijo or []
    ref_t = enc_t = 0
    notas = []
    try:
        for i, pos in enumerate(_posiciones(trozos)):
            ref, enc = os.path.join(carpeta, f"ref{i}.mkv"), os.path.join(carpeta, f"enc{i}.mkv")
            r = run(pre + [ffmpeg_bin(), "-v", "error", "-y", "-ss", str(dur * pos), "-t", str(seg), "-i", src,
                           "-map", f"0:{vs.get('index', 0)}", "-c", "copy", ref], timeout=600, **kw)
            if r.returncode:
                raise RuntimeError(r.stderr[-300:])
            r = run(pre + [ffmpeg_bin(), "-v", "error", "-y"] + _hw_in(engine) + ["-i", ref, "-map", "0:v:0",
                           "-fps_mode", "passthrough"] + vf + va + [enc], timeout=1800, **kw)
            if r.returncode:
                raise RuntimeError(r.stderr[-300:])
            ref_t += os.path.getsize(ref)
            enc_t += os.path.getsize(enc)
            if medir:
                q = vmaf_par(enc, ref, rw, rh, ref_f=ref_f)
                if q is not None:
                    notas.append(q)
            if avance:                  # para la tarjeta del panel: si no, se queda en «probando 0 %» media hora
                avance((i + 1) / trozos)
    finally:
        shutil.rmtree(carpeta, ignore_errors=True)
    vid = max(size - bytes_audio(p, dur), size * 0.5)
    return (size - vid + vid * enc_t / max(ref_t, 1)) / size, (min(notas) if notas else None)


def sin_hdr(nombre):
    """Pasado a SDR: fuera las marcas HDR10/HDR10+/DV/HLG del nombre (y los corchetes que queden vacíos)."""
    base, ext = os.path.splitext(nombre)
    base = re.sub(r"(?i)(?<![a-z0-9])(hdr10\+?|hdr10plus|hdr|dv|dovi|dolby[ .]?vision|hlg)(?![a-z0-9+])", "", base)
    base = re.sub(r"\[[\s.\-_]*\]", "", base)
    base = re.sub(r"(?<=\[)\s+|\s+(?=\])", "", base)
    base = re.sub(r"-(?=\.|$)", "", re.sub(r" {2,}", " ", base)).strip()
    return base + ext


def sin_dv(nombre):
    """Sin Dolby Vision: fuera DV/DoVi/Dolby Vision del nombre, sin tocar HDR10/HDR10+ («DV-HDR10+» -> «HDR10+»)."""
    base, ext = os.path.splitext(nombre)
    base = re.sub(r"(?i)(?<![a-z0-9])(dv|dovi|dolby[ .]?vision)(?![a-z0-9+])[ .\-_]*(?=hdr)", "", base)
    base = re.sub(r"(?i)[ .\-_]*(?<![a-z0-9])(dv|dovi|dolby[ .]?vision)(?![a-z0-9+])", "", base)
    base = re.sub(r"\[[\s.\-_]*\]", "", base)
    base = re.sub(r" {2,}", " ", base).strip()
    return base + ext


def nombre_nuevo(nombre, codec, contenedor="mkv", etiqueta=False):
    """«Serie S01E01 x264-GRP.mkv» -> «Serie S01E01 h265-GRP.mkv»."""
    base = os.path.splitext(nombre)[0]
    if codec == "copiar":                      # sin recodificar: el nombre no cambia (solo el contenedor)
        return f"{base}.{contenedor}"
    tok = {"hevc": "h265", "av1": "AV1", "h264": "h264"}[codec]
    # recodificado ya no es un remux: «UHDRemux», «BluRay Remux»… -> «BluRay» (si no, Radarr lo toma por Remux)
    base = re.sub(r"(?i)(?<![a-z0-9])(?:UHD[ .\-]?)?(?:Blu-?Ray[ .\-])?(?:BD)?Remux(?![a-z0-9])", "BluRay", base)
    nuevo = re.sub(r"(?i)(?<![a-z0-9])(x\.?264|h\.?264|avc|x\.?265|h\.?265|hevc|xvid|divx|av1|vc-?1|mpeg-?2)(?![a-z0-9])",
                   tok, base, count=1)
    if nuevo == base and etiqueta:
        nuevo = f"{base} [{tok}]"
    return f"{nuevo}.{contenedor}"


def tmpdir():
    d = os.environ.get("FORJARR_TMP") or os.path.join(tempfile.gettempdir(), "forjarr")
    os.makedirs(d, exist_ok=True)
    return d
