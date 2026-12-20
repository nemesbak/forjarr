"""Paso «Conservar HDR10+»: los metadatos dinámicos HDR10+ del original pasan al vídeo convertido, fotograma a fotograma.

Ningún codificador de ffmpeg los copia al convertir (x265 tampoco: tienen que venir de un fichero aparte; SVT-AV1 y los
de GPU, nunca). Así que, después de convertir, se sacan del original y se meten en el nuevo sin volver a codificar:

  original HEVC  ->  mensajes SEI T.35 de HDR10+ (uno por fotograma, en orden de decodificación -> se ordenan por pts)
  original AV1   ->  OBU de metadatos T.35 de HDR10+ (uno por unidad temporal = fotograma mostrado, ya en orden)
  nuevo AV1      ->  flujo OBU; delante de cada fotograma mostrado se mete un OBU de metadatos T.35 con los mismos bytes
  nuevo HEVC     ->  lo hace el servidor antes de cambiar el original (forjarr/dovi.py, con hdr10plus_tool y mkvmerge)

Como original y convertido son el MISMO vídeo, el fotograma k del uno es el k del otro: no hay que alinear nada. Si los
números no cuadran, el paso falla y el original se queda. También quita cualquier T.35 que ya hubiera en el nuevo (los RPU
de Dolby Vision: un AV1 con RPU sueltos y sin su registro parpadea en algunos reproductores).

Etapa «tras» (en el nodo, con el archivo ya convertido y antes de las comprobaciones). El Dolby Vision lo quita
encoders.video_args (con SVT-AV1, -dolbyvision 0 si el original lo trae).
Solo biblioteca estándar.
"""
import os
import subprocess

VERSION = "1.4.1"

AUD = b"\x00\x00\x01\x46\x01"           # delimitador de unidad de acceso HEVC (lo inserta hevc_metadata=aud=insert)
SEI = b"\x00\x00\x01\x4e\x01"           # NAL SEI prefijo
CABECERA_HDR10P = b"\x00\x3c\x00\x01"   # proveedor Samsung (0x003C) + orientado a la aplicación 1 (tras el país 0xB5)


# ── HEVC: sacar los payloads HDR10+ ─────────────────────────────────────────────────────────────────────────────────
def sin_epb(b):
    """Quita los bytes de prevención de emulación (00 00 03 -> 00 00)."""
    out, i = bytearray(), 0
    while True:
        j = b.find(b"\x00\x00\x03", i)
        if j < 0:
            out += b[i:]
            return bytes(out)
        out += b[i:j + 2]
        i = j + 3


def hdr10p_de_sei(nal):
    """Payloads T.35 HDR10+ (empezando por el país 0xB5) de una NAL SEI prefijo sin start code."""
    r = sin_epb(nal[2:])
    i, res = 0, []
    while i < len(r) and not (r[i] == 0x80 and i == len(r) - 1):
        t = 0
        while i < len(r) and r[i] == 0xFF:
            t += 255
            i += 1
        if i >= len(r):
            break
        t += r[i]
        i += 1
        s = 0
        while i < len(r) and r[i] == 0xFF:
            s += 255
            i += 1
        if i >= len(r):
            break
        s += r[i]
        i += 1
        p = r[i:i + s]
        i += s
        if t == 4 and len(p) > 6 and p[0] == 0xB5 and p[1:5] == CABECERA_HDR10P:
            res.append(bytes(p))
    return res


def unidades(flujo, trozo=16 << 20):
    """Cada unidad de acceso (bytes) de un flujo HEVC anexo B con AUD delante de cada una."""
    buf = b""
    while True:
        leido = flujo.read(trozo)
        buf += leido
        ini, i = 0, buf.find(AUD, 1)
        while i >= 0:
            yield buf[ini:i]
            ini = i
            i = buf.find(AUD, i + 1)
        buf = buf[ini:]
        if not leido:
            if buf:
                yield buf
            return


def es_base(au):
    """True si la unidad lleva vídeo de la capa 0. La capa de mejora de Dolby Vision perfil 7 (una sola pista) llega como
    unidad aparte (capa > 0) y trae el SEI HDR10+ del fotograma base SIGUIENTE."""
    i, hay_vcl = au.find(b"\x00\x00\x01"), False
    while 0 <= i < len(au) - 4:
        h0, h1 = au[i + 3], au[i + 4]
        tipo, capa = (h0 >> 1) & 0x3F, ((h0 & 1) << 5) | (h1 >> 3)
        if tipo < 32:
            hay_vcl = True
            if capa == 0:
                return True
        i = au.find(b"\x00\x00\x01", i + 3)
    return not hay_vcl and len(au) < 64


def payloads_de_unidades(aus):
    """[payload o None] por fotograma, en orden de decodificación."""
    dec, pendiente = [], []
    for au in aus:
        hp, i = [], au.find(SEI)
        while i >= 0:
            j = au.find(b"\x00\x00\x01", i + 5)
            hp += hdr10p_de_sei(au[i + 3: j if j > 0 else len(au)].rstrip(b"\x00"))
            i = au.find(SEI, i + 5)
        if not es_base(au):
            pendiente = hp or pendiente
            continue
        hp, pendiente = hp or pendiente, []
        if len(au) < 64:            # trozo sin fotograma (fin de flujo)
            continue
        dec.append(hp[0] if hp else None)
    return dec


def orden_presentacion(dec, pts):
    """Reordena por pts (los fotogramas B se decodifican antes de mostrarse)."""
    if len(pts) != len(dec):
        raise RuntimeError(f"HDR10+: {len(pts)} paquetes y {len(dec)} unidades de acceso")
    return [dec[k] for k in sorted(range(len(dec)), key=lambda k: pts[k])]


def pts_de_framecrc(f):
    """pts de cada paquete (orden de decodificación) de un archivo framecrc de ffmpeg."""
    pts = []
    with open(f, encoding="utf-8", errors="replace") as fh:
        for linea in fh:
            if linea.startswith("#"):
                continue
            c = [x.strip() for x in linea.split(",")]
            if len(c) >= 3 and c[2].lstrip("-").isdigit():
                pts.append(int(c[2]))
    return pts


def extraer(src, ffmpeg, ffprobe, carpeta=None):
    """[payload o None] por fotograma mostrado de la pista de vídeo HEVC de src.
    UNA sola lectura del original: la misma pasada de ffmpeg da el flujo (para los SEI) y los pts (framecrc). Antes eran
    dos (ffprobe + ffmpeg): con 4K por la red, 33 GB leídos de más por película."""
    crc = os.path.join(carpeta or os.path.dirname(os.path.abspath(src)), f"hdr10p-{os.getpid()}-{id(src)}.crc")
    ff = subprocess.Popen([ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", src,
                           "-map", "0:v:0", "-c", "copy", "-bsf:v", "hevc_mp4toannexb,hevc_metadata=aud=insert",
                           "-f", "hevc", "-",
                           "-map", "0:v:0", "-c", "copy", "-f", "framecrc", crc],
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        try:
            dec = payloads_de_unidades(unidades(ff.stdout))
        finally:
            ff.stdout.close()
            ff.wait()
        pts = pts_de_framecrc(crc) if os.path.isfile(crc) else []
    finally:
        if os.path.exists(crc):
            os.remove(crc)
    if not any(dec):            # no trae HDR10+: nada que ordenar, y un original con paquetes vacíos no es un fallo
        return dec
    return orden_presentacion(dec, pts)


# ── AV1: meter los payloads ────────────────────────────────────────────────────────────────────────────────────────
def leb128(n):
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        out.append(b | (0x80 if n else 0))
        if not n:
            return bytes(out)


def leer_leb128(buf, i):
    """(valor, posición siguiente)."""
    v = 0
    for k in range(8):
        b = buf[i + k]
        v |= (b & 0x7F) << (7 * k)
        if not b & 0x80:
            return v, i + k + 1
    raise ValueError("leb128 demasiado largo")


def obu_t35(payload):
    """OBU de metadatos (tipo 5) con metadata_type ITUT_T35 (4), los bytes T.35 y el bit de cierre."""
    cuerpo = leb128(4) + payload + b"\x80"
    return bytes([5 << 3 | 1 << 1]) + leb128(len(cuerpo)) + cuerpo


def inyectar(entrada, salida, obus, trozo=8 << 20):
    """Copia un flujo OBU (Low Overhead, con tamaños) metiendo obus[k] en la unidad temporal k, delante de su primer
    fotograma. Quita los T.35 HDR10+ que ya hubiera (los de Dolby Vision no). Devuelve (unidades, metidos, quitados)."""
    tu, metidos, quitados, pendiente = -1, 0, 0, False
    buf, pos = b"", 0
    while True:
        leido = entrada.read(trozo)
        if leido:
            buf, pos = buf[pos:] + leido, 0
        out = []
        while len(buf) - pos >= 2:
            h = buf[pos]
            tipo, ext = (h >> 3) & 0xF, (h >> 2) & 1
            try:
                tam, cuerpo = leer_leb128(buf, pos + 1 + ext)
            except IndexError:
                break
            if cuerpo + tam > len(buf):
                break
            if tipo == 2:                                   # delimitador temporal = unidad nueva
                tu += 1
                pendiente = True
            elif tipo in (3, 6) and pendiente:              # cabecera de fotograma / fotograma
                if tu < len(obus) and obus[tu]:
                    out.append(obus[tu])
                    metidos += 1
                pendiente = False
            if tipo == 5 and t35_hdr10p(buf[cuerpo:cuerpo + tam]) is not None:
                quitados += 1                                # HDR10+ viejo: fuera (el RPU de Dolby Vision se queda)
            else:
                out.append(buf[pos:cuerpo + tam])
            pos = cuerpo + tam
        if out:
            salida.write(b"".join(out))
        if not leido:
            if len(buf) - pos:
                raise ValueError(f"OBU: sobran {len(buf) - pos} bytes al final")
            return tu + 1, metidos, quitados


def t35_hdr10p(cuerpo):
    """Payload T.35 HDR10+ (desde el país 0xB5) del cuerpo de un OBU de metadatos, o None si no es HDR10+."""
    try:
        tipo, i = leer_leb128(cuerpo, 0)
    except IndexError:
        return None
    p = cuerpo[i:].rstrip(b"\x00")
    if tipo != 4 or not p.endswith(b"\x80"):
        return None
    p = p[:-1]                                             # bit de cierre
    return p if len(p) > 6 and p[0] == 0xB5 and p[1:5] == CABECERA_HDR10P else None


def payloads_de_obus(entrada, trozo=8 << 20):
    """[payload o None] por unidad temporal (= fotograma mostrado) de un flujo OBU AV1 con tamaños."""
    res, buf, pos = [], b"", 0
    while True:
        leido = entrada.read(trozo)
        if leido:
            buf, pos = buf[pos:] + leido, 0
        while len(buf) - pos >= 2:
            h = buf[pos]
            tipo, ext = (h >> 3) & 0xF, (h >> 2) & 1
            try:
                tam, cuerpo = leer_leb128(buf, pos + 1 + ext)
            except IndexError:
                break
            if cuerpo + tam > len(buf):
                break
            if tipo == 2:
                res.append(None)
            elif tipo == 5 and res and res[-1] is None:
                res[-1] = t35_hdr10p(buf[cuerpo:cuerpo + tam])
            pos = cuerpo + tam
        if not leido:
            if len(buf) - pos:
                raise ValueError(f"OBU: sobran {len(buf) - pos} bytes al final")
            return res


def extraer_av1(src, ffmpeg):
    """[payload o None] por fotograma mostrado de la pista de vídeo AV1 de src (una unidad temporal por fotograma)."""
    ff = subprocess.Popen([ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-i", src, "-map", "0:v:0", "-c", "copy",
                           "-f", "obu", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        return payloads_de_obus(ff.stdout)
    finally:
        ff.stdout.close()
        ff.wait()


def codec_de(ffprobe, f):
    """Códec de la 1.ª pista de vídeo («hevc»). Con csv ffprobe puede dejar comas de más (datos laterales): fuera."""
    r = subprocess.run([ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_name",
                        "-of", "default=nw=1:nk=1", f], capture_output=True, text=True, timeout=120)
    return (r.stdout.strip().splitlines() or [""])[0].split(",")[0].strip()


def fps(ffprobe, f):
    r = subprocess.run([ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate",
                        "-of", "default=nw=1:nk=1", f], capture_output=True, text=True, timeout=120)
    return (r.stdout.strip().splitlines() or [""])[0].split(",")[0].strip() or "24000/1001"


def con_dv(ffprobe, f):
    r = subprocess.run([ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream_side_data=dv_profile",
                        "-of", "csv=p=0", f], capture_output=True, text=True, timeout=120)
    return any(x.strip(", ") for x in r.stdout.splitlines())


def comando_montaje(ffmpeg, fps_txt, obu, out, tmp):
    """Vídeo con HDR10+ (flujo OBU) + todo lo demás del convertido. -max_interleave_delta 0: sin él ffmpeg suelta el
    audio sin esperar al vídeo y el MKV sale con el vídeo gigas detrás del audio (Bugonia: el 2.º fotograma a 5 GB);
    los reproductores con ExoPlayer (Android TV) se quedan sin memoria cargando audio y no arrancan nunca."""
    return [ffmpeg, "-hide_banner", "-nostdin", "-y", "-v", "error", "-framerate", fps_txt,
            "-i", obu, "-i", out, "-map", "0:v:0", "-map", "1", "-map", "-1:v:0", "-map_chapters", "1",
            "-map_metadata", "1", "-c", "copy", "-max_interleave_delta", "0", "-f", "matroska", tmp]


def aplicar(src, out, ffmpeg, ffprobe, log=print, carpeta=None):
    """Mete en out (AV1 ya convertido) el HDR10+ de src (HEVC o AV1). Devuelve un texto para el registro; lanza si no cuadra.
    carpeta: temporal local del nodo para el flujo .obu (si out está en una carpeta de red, no se escribe y relee allí)."""
    codec, nuevo = codec_de(ffprobe, src), codec_de(ffprobe, out)
    if codec == "hevc":
        hp = extraer(src, ffmpeg, ffprobe, carpeta)
    elif codec == "av1":
        hp = extraer_av1(src, ffmpeg)
    else:
        return f"HDR10+: el original es {codec or '?'} (solo se sabe sacar de HEVC y AV1)"
    con = sum(1 for x in hp if x)
    if not con:
        return "HDR10+: el original no lo trae"
    if nuevo != "av1":
        return f"HDR10+: meterlo en {nuevo} aún no está hecho (el original lo traía en {con} fotogramas)"
    obus = [obu_t35(x) if x else None for x in hp]
    obu, tmp = out + ".hdr10p.obu", out + ".hdr10p.mkv"
    if carpeta and os.path.isdir(carpeta) and _libre(carpeta) > os.path.getsize(out) * 1.2:
        obu = os.path.join(carpeta, os.path.basename(out) + ".hdr10p.obu")
    try:
        p = subprocess.Popen([ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-i", out, "-map", "0:v:0", "-c", "copy",
                              "-f", "obu", "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        with open(obu, "wb") as o:
            tus, metidos, quitados = inyectar(p.stdout, o, obus)
        err = p.stderr.read().decode(errors="replace")
        if p.wait():
            raise RuntimeError("HDR10+: no se pudo leer el vídeo convertido: " + err[-200:])
        if abs(tus - len(hp)) > 2 or metidos < con - 2:
            raise RuntimeError(f"HDR10+: {tus} fotogramas en el nuevo, {len(hp)} en el original, metidos {metidos}/{con}")
        # vídeo con HDR10+ + todo lo demás del convertido (audio, subtítulos, adjuntos, capítulos, metadatos)
        # Se monta con mkvmerge siempre que esté: ffmpeg se queda colgado con algunas películas (La guerra de las
        # galaxias 4K: tras el 1.er fotograma deja de leer el OBU y no escribe nada) y no sabe montar el perfil 10 de DV
        from ..dovi import FaltaHerramienta, herramienta
        dv = con_dv(ffprobe, out)
        try:
            mkvmerge = herramienta("mkvmerge", bajar=False)
        except FaltaHerramienta:
            if dv:
                raise
            mkvmerge = None
        if mkvmerge:
            r = subprocess.run([mkvmerge, "-q", "-o", tmp, "--default-duration", f"0:{fps(ffprobe, out)}p", obu, "-D", out],
                               capture_output=True, text=True, timeout=7200)
            r.returncode = 0 if r.returncode == 1 else r.returncode        # 1 = avisos
            if not r.returncode and dv and not con_dv(ffprobe, tmp):
                raise RuntimeError("HDR10+: al volver a montar se ha perdido el Dolby Vision")
        else:
            r = subprocess.run(comando_montaje(ffmpeg, fps(ffprobe, out), obu, out, tmp), capture_output=True, text=True,
                               timeout=7200)
        if r.returncode:
            raise RuntimeError("HDR10+: no se pudo volver a montar: " + r.stderr[-200:])
        os.replace(tmp, out)
    finally:
        for f in (obu, tmp):
            if os.path.exists(f):
                os.remove(f)
    texto = f"HDR10+ conservado en {metidos} de {tus} fotogramas" + (f" (quitados {quitados} T.35 viejos)" if quitados else "")
    log(texto)
    return texto


def _libre(d):
    import shutil
    try:
        return shutil.disk_usage(d).free
    except OSError:
        return 0


# ── etapas del paso ────────────────────────────────────────────────────────────────────────────────────────────────
def _tras(x, ctx):
    from .. import encoders as E
    if (ctx.get("perfil") or {}).get("contenedor", "mkv") != "mkv":
        return "HDR10+: solo en MKV"
    return aplicar(ctx["src"], ctx["out"], E.ffmpeg_bin(), E.ffmpeg_bin("ffprobe"), ctx.get("log") or print,
                   carpeta=E.tmpdir())


PASOS = [
    {"id": "hdr10plus", "grupo": "video", "opciones": [], "tras": _tras},
]
