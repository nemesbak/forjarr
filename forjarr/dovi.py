"""Dolby Vision y HDR10+ en el servidor, justo antes de poner el archivo convertido en lugar del original.

Ningún codificador por GPU conserva el Dolby Vision (ni el HDR10+ en HEVC). El servidor tiene el original a mano, así
que, con el convertido ya entregado, saca los metadatos del original y los mete en el nuevo sin volver a codificar:

  original ─ ffmpeg (copia del vídeo, Annex B) ─ dovi_tool extract-rpu ─▶ rpu.bin  (perfil 7/8 → 8.1; el 5 se queda 5)
  original ─ ffmpeg ─ hdr10plus_tool extract ─▶ hdr10plus.json
  nuevo    ─ ffmpeg ─▶ v.hevc ─ dovi_tool inject-rpu / hdr10plus_tool inject ─▶ v2.hevc
  mkvmerge: v2.hevc + todo lo demás del nuevo (audio, subtítulos, capítulos, adjuntos) ─▶ el nuevo, ya con metadatos

ffmpeg no sabe meter un HEVC suelto con RPU en un MKV con su registro de Dolby Vision; mkvmerge sí (viene en la imagen
Docker). Original y convertido son el mismo vídeo fotograma a fotograma: si los números no cuadran, falla y el
original se queda como estaba.

Herramientas: dovi_tool y hdr10plus_tool (quietvoid, MIT) y mkvmerge (MKVToolNix). En Docker vienen en la imagen; en
Windows, dovi_tool y hdr10plus_tool se bajan solas la primera vez y mkvmerge se busca donde lo instala MKVToolNix.
"""
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import urllib.request
import zipfile

from .common import ES_WINDOWS, config_dir, ffmpeg_bin, log

REPOS = {"dovi_tool": "quietvoid/dovi_tool", "hdr10plus_tool": "quietvoid/hdr10plus_tool"}
MKVTOOLNIX_WIN = (r"C:\Program Files\MKVToolNix", r"C:\Program Files (x86)\MKVToolNix")


class FaltaHerramienta(RuntimeError):
    pass


def _carpeta():
    d = os.path.join(config_dir(), "herramientas")
    os.makedirs(d, exist_ok=True)
    return d


def herramienta(nombre, bajar=True):
    """Ruta de dovi_tool, hdr10plus_tool o mkvmerge. FORJARR_<NOMBRE> la fuerza. En Windows baja las de quietvoid."""
    exe = nombre + (".exe" if ES_WINDOWS else "")
    for r in (os.environ.get("FORJARR_" + nombre.upper()), shutil.which(nombre), os.path.join(_carpeta(), exe)):
        if r and os.path.isfile(r):
            return r
    if nombre == "mkvmerge" and ES_WINDOWS:
        for d in MKVTOOLNIX_WIN:
            if os.path.isfile(os.path.join(d, exe)):
                return os.path.join(d, exe)
    if bajar and ES_WINDOWS and nombre in REPOS:
        return _bajar(nombre)
    raise FaltaHerramienta(nombre)


def _bajar(nombre):
    """La última versión para Windows x64 desde las publicaciones de GitHub del autor (zip con el .exe dentro)."""
    q = urllib.request.Request(f"https://api.github.com/repos/{REPOS[nombre]}/releases/latest",
                               headers={"User-Agent": "Forjarr", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(q, timeout=30) as r:
        rel = json.load(r)
    url = next((a["browser_download_url"] for a in rel.get("assets") or []
                if a["name"].endswith("x86_64-pc-windows-msvc.zip") and a["name"].startswith(nombre)), None)
    if not url:
        raise FaltaHerramienta(nombre)
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Forjarr"}), timeout=300) as r:
        z = zipfile.ZipFile(io.BytesIO(r.read()))
    dentro = next(n for n in z.namelist() if n.lower().endswith(nombre + ".exe"))
    destino = os.path.join(_carpeta(), nombre + ".exe")
    with z.open(dentro) as src, open(destino, "wb") as dst:
        shutil.copyfileobj(src, dst)
    log(f"{nombre} {rel.get('tag_name')} descargado en {destino}")
    return destino


def faltan(dv=True, hdr10plus=False):
    """Las herramientas que no hay (sin bajar nada): para avisar en la interfaz antes de que falle una conversión."""
    q = ["mkvmerge"] + (["dovi_tool"] if dv else []) + (["hdr10plus_tool"] if hdr10plus else [])
    out = []
    for n in q:
        try:
            herramienta(n, bajar=False)
        except FaltaHerramienta:
            if not (ES_WINDOWS and n in REPOS):      # en Windows esas se bajan solas al usarlas
                out.append(n)
    return out


def _run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace", **kw)
    if r.returncode not in (0,) and not (os.path.basename(cmd[0]).startswith("mkvmerge") and r.returncode == 1):
        raise RuntimeError(f"{os.path.basename(cmd[0])}: {(r.stderr or r.stdout).strip()[-300:]}")
    return r


def _a_hevc(src, dst):
    """El vídeo del archivo como HEVC suelto (Annex B), sin recodificar."""
    _run([ffmpeg_bin("ffmpeg"), "-nostdin", "-v", "error", "-y", "-i", src, "-map", "0:v:0", "-c", "copy",
          "-bsf:v", "hevc_mp4toannexb", "-f", "hevc", dst], timeout=6 * 3600)


def modo_rpu(perfil_dv):
    """dovi_tool -m: 2 = a perfil 8.1 (del 7 se queda la capa base y se descarta la de mejora; el 8 sigue 8.1);
    0 = tal cual (el 5 no tiene HDR10 debajo: solo puede seguir siendo 5)."""
    return 0 if perfil_dv == 5 else 2


def fotogramas_rpu(rpu):
    r = _run([herramienta("dovi_tool"), "info", "-i", rpu, "-s"], timeout=600)
    m = re.search(r"Frames:\s*(\d+)", r.stdout)
    return int(m.group(1)) if m else -1


def perfil_rpu(rpu):
    r = _run([herramienta("dovi_tool"), "info", "-i", rpu, "-s"], timeout=600)
    m = re.search(r"Profile:\s*(\d+)", r.stdout)
    return int(m.group(1)) if m else 0


def fotogramas(f):
    """Fotogramas del vídeo contando paquetes (rápido, sin descodificar)."""
    r = _run([ffmpeg_bin("ffprobe"), "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
              "stream=nb_read_packets", "-of", "csv=p=0", f], timeout=3600)
    try:
        return int(r.stdout.strip().split(",")[0])
    except ValueError:
        return -1


def sacar_rpu(src, rpu, perfil_dv=8, recorte=False, tmp=None):
    """RPU de Dolby Vision del original. recorte: el convertido perdió las bandas negras → área activa a 0."""
    h = os.path.join(tmp or os.path.dirname(rpu), "dv-src.hevc")
    try:
        _a_hevc(src, h)
        cmd = [herramienta("dovi_tool"), "-m", str(modo_rpu(perfil_dv))] + (["-c"] if recorte else []) + \
              ["extract-rpu", h, "-o", rpu]
        _run(cmd, timeout=6 * 3600)
    finally:
        _quitar(h)


def sacar_hdr10plus(src, js, tmp=None):
    h = os.path.join(tmp or os.path.dirname(js), "hp-src.hevc")
    try:
        _a_hevc(src, h)
        _run([herramienta("hdr10plus_tool"), "extract", h, "-o", js], timeout=6 * 3600)
    finally:
        _quitar(h)


def _quitar(*fs):
    for f in fs:
        with contextlib.suppress(OSError):  # mejor esfuerzo: si no se puede, se sigue sin ello
            os.remove(f)


def fps_de(f):
    r = _run([ffmpeg_bin("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate",
              "-of", "csv=p=0", f], timeout=120)
    v = r.stdout.strip().split(",")[0]
    return v if re.fullmatch(r"\d+/\d+", v) else "24000/1001"


def iniciales_perdidos(f, n=240):
    """Fotogramas del principio que no se pueden descodificar (RASL de un CRA cortado): el codificador no los ve, pero
    el RPU sí los trae. Paquetes leídos menos fotogramas que salen del descodificador, en los primeros n."""
    pq = _run([ffmpeg_bin("ffprobe"), "-v", "error", "-select_streams", "v:0", "-read_intervals", f"%+#{n}",
               "-show_entries", "packet=pts", "-of", "csv=p=0", f], timeout=600).stdout.split()
    fr = _run([ffmpeg_bin("ffprobe"), "-v", "error", "-select_streams", "v:0", "-read_intervals", f"%+#{n}",
               "-show_entries", "frame=pts", "-of", "csv=p=0", f], timeout=600).stdout.split()
    return max(0, len(pq) - len(fr))


def cuadrar_rpu(rpu, sobran, tmp):
    """Quita los primeros «sobran» RPU (los de los fotogramas iniciales que el convertido no tiene)."""
    js, out = os.path.join(tmp, ".forjarr-ed.json"), rpu + ".ed"
    with open(js, "w") as fh:
        json.dump({"remove": [f"0-{sobran - 1}"]}, fh)
    try:
        _run([herramienta("dovi_tool"), "editor", "-i", rpu, "-j", js, "-o", out], timeout=600)
        os.replace(out, rpu)
    finally:
        _quitar(js, out)


def meter(nuevo, rpu=None, hdr10plus=None, tmp=None, original=None):
    """Mete en «nuevo» (MKV con vídeo HEVC) el RPU de Dolby Vision y/o el JSON de HDR10+, sin recodificar. Sustituye
    «nuevo» solo si sale bien: mismos fotogramas, misma duración y con el Dolby Vision donde se pidió."""
    if not rpu and not hdr10plus:
        return
    tmp = tmp or os.path.dirname(nuevo)
    base = os.path.join(tmp, ".forjarr-meta-" + os.path.basename(nuevo))
    v, v2, out = base + ".hevc", base + ".2.hevc", base + ".mkv"
    try:
        n0 = fotogramas(nuevo)
        _a_hevc(nuevo, v)
        if hdr10plus:
            _run([herramienta("hdr10plus_tool"), "inject", "-i", v, "-j", hdr10plus, "-o", v2], timeout=6 * 3600)
            os.replace(v2, v)
        if rpu:
            fr = fotogramas_rpu(rpu)
            if original and 0 < fr - n0 <= 8 and iniciales_perdidos(original) == fr - n0:
                cuadrar_rpu(rpu, fr - n0, tmp)       # el original empieza con fotogramas que nadie puede descodificar
                fr = fotogramas_rpu(rpu)
            if fr != n0:
                raise RuntimeError(f"Dolby Vision: {fr} fotogramas en el original y {n0} en el convertido")
            _run([herramienta("dovi_tool"), "inject-rpu", "-i", v, "--rpu-in", rpu, "-o", v2], timeout=6 * 3600)
            os.replace(v2, v)
        _run([herramienta("mkvmerge"), "-q", "-o", out, "--default-duration", f"0:{fps_de(nuevo)}p", v]
             + sin_video_principal(nuevo) + [nuevo], timeout=6 * 3600)
        comprobar(nuevo, out, n0, con_dv=bool(rpu))
        _mismos_permisos(nuevo, out)
        os.replace(out, nuevo)
    finally:
        _quitar(v, v2, out)


def opciones_sin_principal(pistas):
    """Opciones de mkvmerge para tomar de un archivo todo menos su primer vídeo (el que se sustituye). Con -D se perdían
    las demás pistas de vídeo (una carátula guardada como pista y no como adjunto) y la comprobación fallaba."""
    videos = [t["id"] for t in pistas if t.get("type") == "video"]
    resto = videos[1:]
    return ["-d", ",".join(str(x) for x in resto)] if resto else ["-D"]


def sin_video_principal(f):
    j = json.loads(_run([herramienta("mkvmerge"), "-J", f], timeout=600).stdout or "{}")
    return opciones_sin_principal(j.get("tracks") or [])


def comprobar(antes, despues, n0, con_dv=True):
    p = json.loads(_run([ffmpeg_bin("ffprobe"), "-v", "error", "-print_format", "json", "-show_streams", "-show_format",
                         despues], timeout=600).stdout or "{}")
    q = json.loads(_run([ffmpeg_bin("ffprobe"), "-v", "error", "-print_format", "json", "-show_streams", "-show_format",
                         antes], timeout=600).stdout or "{}")
    tipos = lambda x: [s.get("codec_type") for s in x.get("streams", [])]
    if sorted(tipos(p)) != sorted(tipos(q)):
        raise RuntimeError(f"metadatos: pistas distintas tras meterlos ({tipos(q)} → {tipos(p)})")
    d0, d1 = float(q["format"].get("duration") or 0), float(p["format"].get("duration") or 0)
    if abs(d0 - d1) > 1:
        raise RuntimeError(f"metadatos: duración distinta ({d0:.1f} s → {d1:.1f} s)")
    if fotogramas(despues) != n0:
        raise RuntimeError("metadatos: faltan fotogramas tras meterlos")
    v = next(s for s in p["streams"] if s.get("codec_type") == "video")
    if con_dv and not any("dv_profile" in x for x in v.get("side_data_list") or []):
        raise RuntimeError("metadatos: el Dolby Vision no ha quedado")


def poner(viejo, nuevo, info, perfil, tmp=None):
    """Lo que el perfil pide conservar del original (Dolby Vision, HDR10+) y el codificador no ha podido. Devuelve lo
    que se ha metido, para el registro. Lanza si falla (y el original se queda)."""
    from .encoders import paso_activo
    hecho = []
    if perfil.get("codec") != "hevc" or (perfil.get("contenedor") or "mkv") != "mkv":   # «nuevo» es el .part: no
        return hecho                                                                       # mirar su extensión
    dv = info.get("dv") and perfil.get("dolby_vision") == "conservar"
    hp = paso_activo(perfil, "hdr10plus") and info.get("hdr")
    if not dv and not hp:
        return hecho
    tmp = tmp or os.path.dirname(nuevo)
    rpu = os.path.join(tmp, ".forjarr-rpu-" + os.path.basename(nuevo) + ".bin") if dv else None
    js = os.path.join(tmp, ".forjarr-hp-" + os.path.basename(nuevo) + ".json") if hp else None
    try:
        if dv:
            recorte = paso_activo(perfil, "recortar") or paso_activo(perfil, "encajar")
            sacar_rpu(viejo, rpu, info.get("dv_perfil") or 8, recorte=recorte, tmp=tmp)
            hecho.append(f"Dolby Vision {perfil_rpu(rpu)}")
        if hp:
            try:
                sacar_hdr10plus(viejo, js, tmp=tmp)
                hecho.append("HDR10+")
            except RuntimeError as e:          # HDR10 sin HDR10+: no hay nada que conservar
                if "hdr10+" not in str(e).lower() and "metadata" not in str(e).lower():
                    raise
                _quitar(js)
                js = None
        if not rpu and not js:
            return hecho
        meter(nuevo, rpu, js, tmp=tmp, original=viejo)
        return hecho
    finally:
        _quitar(*(x for x in (rpu, js) if x))


def _mismos_permisos(de, a):
    """El archivo nuevo con el dueño y los permisos del que sustituye (en la biblioteca, para Jellyfin/Emby y las *arr)."""
    try:
        st = os.stat(de)
        os.chmod(a, st.st_mode & 0o7777)
        os.chown(a, st.st_uid, st.st_gid)
    except (AttributeError, OSError):
        pass  # mejor esfuerzo: en Windows no hay chown y el archivo sigue sirviendo


def es_hevc_mkv(info, ruta):
    return info.get("codec") == "hevc" and ruta.lower().endswith(".mkv")


def a_81(ruta, info, tmp=None):
    """Dolby Vision perfil 7 → 8.1 en el sitio, sin recodificar: se queda la capa base con el RPU convertido y se
    descarta la capa de mejora (lo que reproducen bien casi todos los aparatos). Solo sustituye si todo cuadra."""
    if not es_hevc_mkv(info, ruta) or info.get("dv_perfil") != 7:
        raise ValueError("solo un MKV HEVC con Dolby Vision perfil 7")
    tmp = tmp or os.path.dirname(ruta)
    base = os.path.join(tmp, ".forjarr-81-" + os.path.basename(ruta))
    v, v2, out = base + ".hevc", base + ".2.hevc", base + ".mkv"
    try:
        n0 = fotogramas(ruta)
        _a_hevc(ruta, v)
        _run([herramienta("dovi_tool"), "-m", "2", "convert", "--discard", v, "-o", v2], timeout=6 * 3600)
        _quitar(v)
        _run([herramienta("mkvmerge"), "-q", "-o", out, "--default-duration", f"0:{fps_de(ruta)}p", v2]
             + sin_video_principal(ruta) + [ruta], timeout=6 * 3600)
        comprobar(ruta, out, n0, con_dv=True)
        if perfil_dv_de(out) != 8:
            raise RuntimeError("Dolby Vision: no ha quedado en perfil 8")
        _mismos_permisos(ruta, out)
        os.replace(out, ruta)
    finally:
        _quitar(v, v2, out)


def perfil_dv_de(f):
    p = json.loads(_run([ffmpeg_bin("ffprobe"), "-v", "error", "-select_streams", "v:0", "-print_format", "json",
                         "-show_streams", f], timeout=600).stdout or "{}")
    for s in p.get("streams", []):
        for d in s.get("side_data_list") or []:
            if "dv_profile" in d:
                return int(d["dv_profile"])
    return 0


def copiar(fuente, destino, info_f, info_d, dv=True, hdr10plus=True):
    """Copia el Dolby Vision y/o el HDR10+ de «fuente» (otra edición del mismo vídeo: un remux, una WEB) a «destino»,
    sin recodificar. Tienen que coincidir fotograma a fotograma; si no, falla y «destino» se queda como estaba.
    Devuelve lo que se ha metido."""
    if not es_hevc_mkv(info_d, destino):
        raise ValueError("el destino tiene que ser un MKV HEVC")
    dv = dv and info_f.get("dv")
    hdr10plus = hdr10plus and info_f.get("hdr")
    if not dv and not hdr10plus:
        raise ValueError("el otro archivo no tiene Dolby Vision ni HDR")
    tmp = os.path.dirname(destino)
    marca = ".forjarr-copia-" + os.path.basename(destino)
    rpu = os.path.join(tmp, marca + ".bin") if dv else None
    js = os.path.join(tmp, marca + ".json") if hdr10plus else None
    hecho = []
    try:
        if dv:
            recorte = (info_f.get("height") or 0) != (info_d.get("height") or 0)   # el destino sin bandas negras
            sacar_rpu(fuente, rpu, info_f.get("dv_perfil") or 8, recorte=recorte, tmp=tmp)
            hecho.append(f"Dolby Vision {perfil_rpu(rpu)}")
        if js:
            try:
                sacar_hdr10plus(fuente, js, tmp=tmp)
                hecho.append("HDR10+")
            except RuntimeError:
                if not rpu:
                    raise RuntimeError("el otro archivo no tiene HDR10+")
                _quitar(js)
                js = None
        meter(destino, rpu, js, tmp=tmp, original=fuente)
        return hecho
    finally:
        _quitar(*(x for x in (rpu, js) if x))
