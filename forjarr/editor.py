"""Editor de cortes y revisión: vista previa que cualquier navegador reproduce, tira de miniaturas, anuncios propuestos
(negro + silencio a la vez, como Comskip) y recorte sin recodificar (todas las pistas tal cual, al fotograma clave)."""
import os
import re
import subprocess

from .common import ffmpeg_bin

TIRA_N = 60                  # miniaturas de la barra
MIN_PAUSA, MAX_PAUSA = 45, 8 * 60     # una tanda de anuncios dura entre 45 s y 8 min
HUECO = 130                  # entre dos anuncios seguidos de la misma tanda no pasan más de ~2 min


def previa_cmd(src, t, hdr=False, alto=480, dur=600):
    """ffmpeg que saca H.264 + AAC estéreo en MP4 fragmentado desde el segundo t: cualquier navegador lo reproduce
    mientras se genera (MKV, HEVC, AV1, TrueHD… no hace falta que el navegador los entienda)."""
    from .encoders import tonemap
    vf = f"scale=-2:{alto}" + ("," + tonemap() if hdr else "") + ",format=yuv420p"
    return [ffmpeg_bin(), "-hide_banner", "-loglevel", "error", "-nostdin", "-ss", f"{max(0.0, float(t)):.3f}", "-i", src,
            "-t", str(dur), "-map", "0:v:0", "-map", "0:a:0?", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "28", "-g", "48", "-c:a", "aac", "-ac", "2", "-b:a", "128k",
            "-movflags", "frag_keyframe+empty_moov+default_base_moof", "-f", "mp4", "pipe:1"]


def instantes(dur, n=TIRA_N):
    """Segundos de cada miniatura: el centro de n tramos iguales."""
    return [dur * (k + 0.5) / n for k in range(n)]


def tira(src, dur, destino, n=TIRA_N, hdr=False):
    """Una imagen con n miniaturas en fila (160 px de ancho cada una). Fotogramas clave: rápido hasta con 4K AV1."""
    from .encoders import tonemap
    tmp = destino + ".d"
    os.makedirs(tmp, exist_ok=True)
    vf = "scale=160:90:force_original_aspect_ratio=decrease,pad=160:90:(ow-iw)/2:(oh-ih)/2" + ("," + tonemap() if hdr else "")
    for k, s in enumerate(instantes(dur, n)):
        subprocess.run([ffmpeg_bin(), "-hide_banner", "-loglevel", "error", "-y", "-skip_frame", "nokey", "-ss", f"{s:.2f}",
                        "-i", src, "-frames:v", "1", "-vf", vf, "-q:v", "5", os.path.join(tmp, f"{k:03d}.jpg")],
                       capture_output=True, timeout=120)
    for k in range(n):               # si alguna no salió, la de al lado (la tira debe tener siempre n huecos)
        f = os.path.join(tmp, f"{k:03d}.jpg")
        if not os.path.exists(f):
            vecina = next((os.path.join(tmp, f"{j:03d}.jpg") for j in range(k, -1, -1) if os.path.exists(os.path.join(tmp, f"{j:03d}.jpg"))), None)
            if vecina:
                with open(vecina, "rb") as a, open(f, "wb") as b:
                    b.write(a.read())
    r = subprocess.run([ffmpeg_bin(), "-hide_banner", "-loglevel", "error", "-y", "-i", os.path.join(tmp, "%03d.jpg"),
                        "-vf", f"tile={n}x1", "-frames:v", "1", "-q:v", "4", destino], capture_output=True, text=True, timeout=120)
    for f in os.listdir(tmp):
        os.remove(os.path.join(tmp, f))
    os.rmdir(tmp)
    if r.returncode or not os.path.exists(destino):
        raise RuntimeError((r.stderr or "tira")[-200:])


def leer_marcas(texto):
    """De la salida de blackdetect + silencedetect: ([(ini, fin) negros], [(ini, fin) silencios])."""
    negros = [(float(a), float(b)) for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", texto)]
    sil, ini = [], None
    for tipo, v in re.findall(r"silence_(start|end): ([\d.]+)", texto):
        if tipo == "start":
            ini = float(v)
        elif ini is not None:
            sil.append((ini, float(v)))
            ini = None
    return negros, sil


def puntos(negros, silencios, margen=0.5):
    """Instantes con negro y silencio a la vez (el corte de un anuncio): el centro de cada negro que pisa un silencio."""
    out = []
    for a, b in negros:
        if any(sa - margen <= b and a <= sb + margen for sa, sb in silencios):
            out.append(round((a + b) / 2, 2))
    return sorted(out)


def propuestas(pts, dur):
    """Tandas de anuncios: puntos seguidos con menos de HUECO s entre ellos, que juntos duran entre MIN y MAX_PAUSA.
    Se ignoran el primer y el último minuto (cabecera y créditos)."""
    pts = [p for p in pts if 60 < p < dur - 60]
    out, grupo = [], []
    for p in pts + [None]:
        if p is not None and grupo and p - grupo[-1] <= HUECO:
            grupo.append(p)
            continue
        if len(grupo) >= 3 and MIN_PAUSA <= grupo[-1] - grupo[0] <= MAX_PAUSA:
            out.append([grupo[0], grupo[-1]])
        grupo = [p] if p is not None else []
    return out


def detectar(src, dur, progreso=None):
    """Recorre el archivo (vídeo pequeño para ir rápido) y devuelve (puntos, propuestas)."""
    cmd = [ffmpeg_bin(), "-hide_banner", "-nostdin", "-nostats", "-i", src, "-map", "0:v:0", "-map", "0:a:0?",
           "-vf", "scale=320:-2,blackdetect=d=0.25:pix_th=0.10", "-af", "silencedetect=n=-45dB:d=0.25",
           "-f", "null", "-progress", "pipe:1", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
    import threading
    err = []
    hilo = threading.Thread(target=lambda: err.append(p.stderr.read()), daemon=True)
    hilo.start()
    for linea in p.stdout:
        if progreso and linea.startswith("out_time_us=") and dur:
            try:
                progreso(min(99, int(linea.split("=")[1]) / 1e6 / dur * 100))
            except ValueError:
                pass  # mejor esfuerzo: si no se puede, se sigue sin ello
    p.wait()
    hilo.join(30)
    negros, sil = leer_marcas("".join(err))
    pts = puntos(negros, sil)
    return pts, propuestas(pts, dur)


def limpiar(cortes, dur):
    """Cortes ordenados, dentro del archivo, sin solaparse y de al menos 1 s."""
    out = []
    for a, b in sorted((max(0.0, float(min(c))), min(float(dur), float(max(c)))) for c in cortes if len(c) == 2):
        if b - a < 1:
            continue
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def conservar(cortes, dur):
    """Lo que queda: los tramos entre cortes."""
    out, ini = [], 0.0
    for a, b in limpiar(cortes, dur):
        if a - ini >= 1:
            out.append((ini, a))
        ini = b
    if dur - ini >= 1:
        out.append((ini, float(dur)))
    return out


def lista_concat(src, tramos):
    """Lista del demuxer concat: el mismo archivo varias veces con inpoint/outpoint (todas las pistas, sin recodificar)."""
    ruta = src.replace("\\", "/").replace("'", "'\\''")
    return "ffconcat version 1.0\n" + "".join(f"file '{ruta}'\ninpoint {a:.3f}\noutpoint {b:.3f}\n" for a, b in tramos)


def recortar(src, cortes, dur, out, formato="matroska"):
    """Escribe en out el archivo sin los cortes. Devuelve la duración esperada; falla si el resultado no cuadra."""
    tramos = conservar(cortes, dur)
    if not tramos:
        raise RuntimeError("no quedaría nada")
    esperado = sum(b - a for a, b in tramos)
    lista = out + ".txt"
    with open(lista, "w", encoding="utf-8") as f:
        f.write(lista_concat(src, tramos))
    try:
        r = subprocess.run([ffmpeg_bin(), "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-f", "concat", "-safe", "0",
                            "-i", lista, "-map", "0", "-c", "copy", "-map_chapters", "-1", "-max_interleave_delta", "0",
                            "-avoid_negative_ts", "make_zero", "-f", formato, out], capture_output=True, text=True, timeout=6 * 3600)
    finally:
        os.remove(lista)
    if r.returncode:
        raise RuntimeError((r.stderr or "ffmpeg")[-300:])
    return esperado
