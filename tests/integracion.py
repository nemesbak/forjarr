"""Prueba de integración con ffmpeg de verdad: corta 60 s de cada vídeo y pasa por todo lo que hace Forjarr.

    python -m tests.integracion VIDEO [VIDEO…]          (dentro de la imagen: docker run --rm … python3 -m tests.integracion …)

Comprueba: codificadores detectados, conversión con cada motor (HEVC/AV1), mismas pistas y duración, prueba con muestras,
VMAF, reglas de audio (convertir, añadir, núcleo DTS, quitar) y el modo en equipo (cortar en trozos, convertir y unir).
No toca los originales: todo se escribe en una carpeta temporal que se borra al final.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

from forjarr import encoders as e
from forjarr.common import ffmpeg_bin
from forjarr.db import PERFILES

BASE = dict(PERFILES[0])
fallos = []


def ok(cond, txt):
    print(("  ✔ " if cond else "  ✘ ") + txt, flush=True)
    if not cond:
        fallos.append(txt)
    return cond


def ff(*args, timeout=900):
    r = subprocess.run([ffmpeg_bin(), "-hide_banner", "-loglevel", "error", "-nostdin", "-y", *args],
                       capture_output=True, text=True, errors="replace", timeout=timeout)
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])


def convertir(src, out, codec, motor, perfil, d, **kw):
    p = e.probe(src)
    cmd, n_subs, n_aud = e.comando(src, out, p, codec, motor, perfil, os.path.join(d, "prog"), **kw)
    cmd.insert(-1, "-f")
    cmd.insert(-1, "matroska")
    t = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=1800)
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])
    return p, n_subs, n_aud, time.time() - t


def perfiles_dts(f):
    return [(s.get("profile") or "") for s in e.probe(f)["streams"] if s.get("codec_type") == "audio" and s.get("codec_name") == "dts"]


def codecs_audio(f):
    return [s.get("codec_name") for s in e.probe(f)["streams"] if s.get("codec_type") == "audio"]


def probar(video, caps, d):
    print(f"\n▶ {os.path.basename(video)}")
    clip = os.path.join(d, "clip.mkv")
    ff("-ss", "600", "-i", video, "-t", "60", "-map", "0", "-c", "copy", clip)
    fi = e.resumen(e.probe(clip), os.path.getsize(clip))
    print(f"  fragmento: {fi['dur']:.0f} s · {fi.get('width')}x{fi.get('height')} · {fi['audios']} audios · {fi['subs']} subs")
    pa = e.paquetes(clip)
    hecho = None
    for codec, motores in caps["codecs"].items():
        if codec == "h264":
            continue
        for motor in motores:
            out = os.path.join(d, f"{codec}-{motor}.mkv")
            try:
                _, n_subs, n_aud, seg = convertir(clip, out, codec, motor, BASE, d)
            except Exception as x:
                ok(False, f"{codec}/{motor}: {x}")
                continue
            fo = e.resumen(e.probe(out), os.path.getsize(out))
            ok(abs(fo["dur"] - fi["dur"]) <= 2 and fo["audios"] == n_aud and fo["subs"] == n_subs and abs(e.paquetes(out) - pa) <= 2,
               f"{codec}/{motor}: {seg:.0f} s, {os.path.getsize(out) / os.path.getsize(clip):.0%} del original, pistas y fotogramas iguales")
            hecho = hecho or out
    if hecho and caps.get("vmaf"):
        q = e.vmaf(clip, hecho, fi["dur"], fi.get("width") or 1920, fi.get("height") or 1080, trozos=2, seg=10)
        ok(q is not None and 50 < q <= 100, f"VMAF {q}")
    motor = (caps["codecs"].get("hevc") or ["cpu"])[0]
    try:
        r, q = e.prueba(clip, e.probe(clip), os.path.getsize(clip), "hevc", motor, BASE, os.path.join(d, "prueba"),
                        medir=bool(caps.get("vmaf")), trozos=2, seg=8)
        ok(r is not None and 0 < r < 2, f"prueba con muestras: ~{r:.0%}" + (f", VMAF {q:.1f}" if q else ""))
    except Exception as x:
        ok(False, f"prueba con muestras: {x}")
    # audio
    auds = codecs_audio(clip)
    reglas = [{"id": "audio_convertir", "de": "eac3", "a": "ac3"}, {"id": "audio_anadir", "de": "primera", "a": "aac", "canales": 2},
              {"id": "audio_convertir", "de": "dts", "a": "nucleo"}]
    prf = dict(BASE, extras=reglas)
    out = os.path.join(d, "audio.mkv")
    try:
        convertir(clip, out, "hevc", motor, prf, d)
        sal = codecs_audio(out)
        ok("eac3" not in sal or "eac3" not in auds, f"EAC3 → AC3: {auds} → {sal}")
        ok("aac" in sal and len(sal) == len(auds) + 1, "añadida pista AAC 2.0")
        antes, despues = perfiles_dts(clip), perfiles_dts(out)
        if any("MA" in x or "HRA" in x for x in antes):
            ok(despues and not any("MA" in x or "HRA" in x for x in despues), f"núcleo DTS sin pérdida: {antes} → {despues}")
    except Exception as x:
        ok(False, f"audio: {x}")
    if any(a in ("dts", "eac3", "truehd") for a in auds):
        out = os.path.join(d, "quitar.mkv")
        try:
            convertir(clip, out, "hevc", motor, dict(BASE, extras=[{"id": "audio_quitar", "codecs": "dts, truehd"}]), d)
            sal = codecs_audio(out)
            ok("dts" not in sal and "truehd" not in sal and sal, f"quitar DTS/TrueHD: {auds} → {sal}")
        except Exception as x:
            ok(False, f"quitar audio: {x}")
    # en equipo: trozos de 20 s convertidos por separado y unidos con el audio y subtítulos del original
    if fi.get("dv"):
        print("  · con Dolby Vision no se reparte en equipo (como en producción)")
        return
    td = os.path.join(d, "trozos")
    os.makedirs(td, exist_ok=True)
    ff("-i", clip, "-map", "0:v:0", "-c", "copy", "-f", "segment", "-segment_time", "20", "-reset_timestamps", "1",
       os.path.join(td, "s%03d.mkv"))
    n = len([x for x in os.listdir(td) if x.startswith("s")])
    try:
        for k in range(n):
            convertir(os.path.join(td, f"s{k:03d}.mkv"), os.path.join(td, f"o{k:03d}.mkv"), "hevc", motor, BASE, d, solo_video=True)
        lista = os.path.join(td, "lista.txt")
        with open(lista, "w", encoding="utf-8") as f:
            f.writelines(f"file '{os.path.join(td, f'o{k:03d}.mkv')}'\n" for k in range(n))
        out = os.path.join(d, "unido.mkv")
        _, n_subs, n_aud, _ = convertir(clip, out, "hevc", motor, BASE, d, unir=lista)
        fo = e.resumen(e.probe(out), os.path.getsize(out))
        ok(abs(fo["dur"] - fi["dur"]) <= 2 and fo["audios"] == n_aud and fo["subs"] == n_subs and abs(e.paquetes(out) - pa) <= 2,
           f"en equipo: {n} trozos unidos con la misma duración, pistas y fotogramas")
    except Exception as x:
        ok(False, f"en equipo: {x}")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    caps = e.detectar()
    print(f"{caps.get('ffmpeg')} · {caps.get('ffmpeg_uso') or 'único'}")
    ok(bool(caps.get("codecs", {}).get("hevc")), f"codificadores: {caps.get('codecs')} · VMAF: {caps.get('vmaf')}")
    for v in sys.argv[1:]:
        d = tempfile.mkdtemp(prefix="forjarr-int-")
        try:
            probar(v, caps, d)
        except Exception as x:
            ok(False, f"{os.path.basename(v)}: {x}")
        finally:
            shutil.rmtree(d, ignore_errors=True)
    print(f"\n{'TODO BIEN' if not fallos else f'{len(fallos)} FALLOS'}")
    sys.exit(1 if fallos else 0)


if __name__ == "__main__":
    main()
