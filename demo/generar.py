"""Genera la web de demostración (GitHub Pages): el panel de verdad con datos inventados.

    python demo/generar.py [carpeta_salida]      (por defecto _site)

Usa el código real del servidor sobre una base de datos de mentira, guarda lo que respondería la API en datos.json
y copia la web con demo.js delante, que contesta a las llamadas sin servidor. Nada de lo que se toca se guarda.
"""
import json
import os
import random
import shutil
import sys
import tempfile
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.environ["FORJARR_CONFIG"] = tempfile.mkdtemp(prefix="forjarr-demo-")

from forjarr import cola, db, modulos, motivos, server  # noqa: E402
from forjarr import pasos as pasos_mod  # noqa: E402

random.seed(7)
AHORA = time.time()
GB = 1_000_000_000

SERIES = ["La casa del faro", "Ciudad de cristal", "Los guardianes del valle", "Marea alta", "El último tren",
          "Crónicas de Velmar", "Distrito norte", "Hermanos de sal"]
PELIS = ["El jardín de invierno", "Medianoche en Lisboa", "La ruta del ámbar", "Sombras de papel", "El relojero",
         "Viento del sur", "La isla de los mapas", "Cuarenta días", "El faro apagado", "Noches de verano",
         "La última cosecha", "Tierra roja", "El puente de hierro", "Cartas desde Oslo", "La montaña azul"]
DOCS = ["Planeta océano", "Los volcanes", "Bosques del norte", "La vida en el desierto", "El cielo nocturno"]
NODOS = [("interno", "Servidor", "nvenc"), ("pc-salon", "PC salón", "amf"), ("portatil", "Portátil", "qsv")]


def fecha(seg_atras):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(AHORA - seg_atras))


def sembrar():
    c = db.db()
    db.preparar()
    db.poner("nodo_interno", True)
    # perfiles de ejemplo además de los de fábrica
    base = db.perfil(1)
    for p in ({**base, "nombre": "4K AV1 + HDR10+", "codec": "av1", "motores": ["cpu"], "calidad": {"cpu": 25},
               "preset_cpu": {"av1": "6"}, "vmaf_cpu": 84, "max_ratio": 0.7, "dolby_vision": "conservar"},
              {**base, "nombre": "Ahorrar espacio (como Tdarr)", "objetivo": "espacio", "vmaf": False, "prueba": False,
               "max_ratio": 1.0}):
        p.pop("id", None)
        c.execute("INSERT INTO perfiles(datos) VALUES(?)", (json.dumps(p, ensure_ascii=False),))
    bibs = [("Películas", "/media/peliculas", 1), ("Series", "/media/series", 1), ("Documentales", "/media/documentales", 3),
            ("Películas 4K", "/media/peliculas-4k", 4)]
    for nombre, ruta, prf in bibs:
        c.execute("INSERT INTO bibliotecas(nombre,ruta,perfil,activa,filtros,escaneada) VALUES(?,?,?,?,?,?)",
                  (nombre, ruta, prf, 1, json.dumps(["filtro_bitrate", "filtro_rutas"]), fecha(1800)))
    for pid in ("filtro_bitrate", "filtro_rutas", "servidor_multimedia", "telegram"):
        c.execute("INSERT OR REPLACE INTO plugins VALUES(?,?,?)", (pid, 1, "{}"))
    caps = {"nvenc": ("NVIDIA GeForce RTX 3060", 16, "Linux"), "amf": ("AMD Radeon RX 7800 XT", 24, "Windows 11"),
            "qsv": ("Intel Arc Graphics", 12, "Windows 11")}
    for i, (nid, nombre, motor) in enumerate(NODOS):
        gpu, cpus, so = caps[motor]
        cp = {"codecs": {"hevc": [motor, "cpu"], "av1": [motor, "cpu"], "h264": [motor, "cpu"]}, "vmaf": True,
              "ffmpeg": "ffmpeg version 8.1.2", "gpus": [gpu], "cpus": cpus, "so": so}
        cfg = {**db.NODO_CFG, "huecos_gpu": 1 if nid != "pc-salon" else 2, "huecos_cpu": 1}
        visto = AHORA if nid != "portatil" else AHORA - 3 * 3600
        c.execute("INSERT INTO nodos VALUES(?,?,?,?,?,?,?,?,?,?)", (nid, nombre, "x", "aceptado", json.dumps(cp), json.dumps(cfg),
                                                                     visto, f"192.168.1.{20 + i}",
                                                                     "1.0.0+" + server.huella(), int(nid == "interno")))
    archivos(c)


def archivos(c):
    filas = []
    for t in SERIES:
        for s in (1, 2):
            for e in range(1, 9):
                filas.append((2, f"/media/series/{t}/Temporada {s:02d}/{t} - S{s:02d}E{e:02d} [WEBDL-1080p][x264].mkv",
                              random.uniform(1.2, 3.2) * GB, 2700, 1080, "h264"))
    for t in PELIS:
        filas.append((1, f"/media/peliculas/{t} ({random.randint(1995, 2024)})/{t} [BluRay-1080p][x264].mkv",
                      random.uniform(6, 16) * GB, 6600, 1080, "h264"))
    for t in DOCS:
        filas.append((3, f"/media/documentales/{t}/{t} [WEBDL-1080p][x264].mkv", random.uniform(2, 5) * GB, 3000, 1080, "h264"))
    for t in PELIS[:6]:
        filas.append((4, f"/media/peliculas-4k/{t}/{t} [Remux-2160p][HDR10][HEVC].mkv", random.uniform(40, 70) * GB, 7800, 2160, "hevc"))
    random.shuffle(filas)
    ev = []
    for i, (bid, ruta, size, dur, alto, codec) in enumerate(filas):
        size = int(size)
        kbps = int(size * 8 / dur / 1000)
        info = {"codec": codec, "width": 3840 if alto == 2160 else 1920, "height": alto, "dur": dur, "kbps": kbps,
                "hdr": alto == 2160, "dv": False, "audios": 2, "subs": 3, "size": size}
        r = random.random()
        est, extra = ("hecho", {}) if r < 0.55 else ("pendiente", {}) if r < 0.85 else ("saltado", {}) if r < 0.96 else ("error", {})
        nid, nombre, motor = random.choice(NODOS[:2]) if alto < 2000 else NODOS[0][:2] + ("cpu",)
        if alto == 2160:
            motor = "cpu"
        hace = random.uniform(600, 13 * 86400)
        if est == "hecho":
            ratio = random.uniform(0.3, 0.55) if alto < 2000 else random.uniform(0.25, 0.4)
            vm = round(random.uniform(90, 95.5) if motor != "cpu" else random.uniform(86, 92), 1)
            extra = {"nuevo": int(size * ratio), "vmaf": vm, "motor": motor, "nodo": nid, "seg": int(dur / random.uniform(4, 9)),
                     "fecha": fecha(hace)}
            ev.append((extra["fecha"], nombre, "hecho", f"{os.path.basename(ruta)}: {size / GB:.2f} GB → {extra['nuevo'] / GB:.2f} GB "
                                                        f"({ratio * 100:.0f}%) · VMAF {vm} · {motor} · {extra['seg'] // 60} min"))
        elif est == "saltado":
            extra = {"motivo": random.choice(["calidad baja (VMAF 84.2 < 87)", "no compensa (92%)",
                                              "no compensa: iba a ~91% del original"]), "motor": motor, "nodo": nid, "fecha": fecha(hace)}
            ev.append((extra["fecha"], nombre, "saltado", f"{os.path.basename(ruta)}: {motivos.para_evento(extra['motivo'], 'en')}"))
        elif est == "error":
            extra = {"motivo": "duración distinta (2581 s vs 2700 s)", "motor": motor, "nodo": nid, "fecha": fecha(hace)}
            ev.append((extra["fecha"], nombre, "error", f"{os.path.basename(ruta)}: {motivos.para_evento(extra['motivo'], 'en')}"))
        else:
            extra = {"fecha": fecha(random.uniform(86400, 20 * 86400))}
        cols = {"biblioteca": bid, "ruta": ruta, "size": size, "mtime": AHORA - 90 * 86400, "codec": codec, "ancho": info["width"],
                "alto": alto, "dur": dur, "kbps": kbps, "info": json.dumps(info), "estado": est, **extra}
        c.execute(f"INSERT INTO archivos({','.join(cols)}) VALUES({','.join('?' * len(cols))})", tuple(cols.values()))
    for f, nodo, tipo, texto in sorted(ev):
        c.execute("INSERT INTO eventos(fecha,nodo,tipo,texto) VALUES(?,?,?,?)", (f, nodo, tipo, texto))


def trabajos(c):
    """Dos conversiones «en marcha» para que el panel tenga movimiento."""
    out = []
    for (nid, nombre, motor), pct, fps in ((NODOS[0], 37.5, 212.0), (NODOS[1], 71.2, 168.0)):
        f = c.execute("SELECT * FROM archivos WHERE estado='pendiente' AND alto<2000 ORDER BY id LIMIT 1").fetchone()
        cola.marcar(f["id"], "en_curso", nodo=nid, motor=motor)
        out.append({"fid": f["id"], "fichero": os.path.basename(f["ruta"]), "size": f["size"], "motor": motor, "nodo": nid,
                    "nombre_nodo": nombre, "pct": pct, "fps": fps, "pausado": "", "fase": "convirtiendo",
                    "desde": AHORA - 300, "t": AHORA, "seg": 300})
    return out


def exportar():
    c = db.db()
    trab = trabajos(c)
    est = server.estado()
    est["trabajos"] = trab
    est["lan"] = "http://192.168.1.20:8108"
    H = server.H
    filas = [dict(r) | {"info": json.loads(r["info"] or "{}"), "cortes": {}, "espera": None, "editor": None, "hay_nuevo": False}
             for r in c.execute("""SELECT a.*, b.nombre AS bib FROM archivos a LEFT JOIN bibliotecas b ON b.id=a.biblioteca""")]
    bibs = [dict(r) | {"filtros": json.loads(r["filtros"] or "[]"), "cuenta": H._cuenta(None, r["id"])}
            for r in c.execute("SELECT * FROM bibliotecas WHERE nombre<>? ORDER BY nombre", (server.SUELTOS,))]
    aj = db.ajustes()
    return {"capturado": AHORA, "sesion": {"ok": True, "clave": False, "idioma": "", "version": server.VERSION, "motivos": motivos.para_web()},
            "estado": est, "bibliotecas": bibs, "perfiles": [db.perfil(r["id"]) for r in c.execute("SELECT id FROM perfiles ORDER BY id")],
            "nodos": server.nodos_lista(), "modulos": modulos.listar(), "pasos": pasos_mod.catalogo(),
            "plugins": H._plugins(None), "ajustes": aj | {"api_key": "demo-0000000000000000"}, "sueltos": [],
            "estadisticas": {str(b["id"]): server.estadisticas(b["id"]) for b in bibs}, "archivos": filas}


def main():
    sal = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "_site")
    sembrar()
    datos = exportar()
    if os.path.isdir(sal):
        shutil.rmtree(sal)
    shutil.copytree(os.path.join(RAIZ, "forjarr", "web"), sal)
    shutil.copytree(os.path.join(RAIZ, "forjarr", "i18n"), os.path.join(sal, "i18n"))
    with open(os.path.join(sal, "i18n", "index.json"), "w", encoding="utf-8") as f:
        json.dump(server.idiomas(), f, ensure_ascii=False)
    shutil.copy(os.path.join(RAIZ, "demo", "demo.js"), sal)
    with open(os.path.join(sal, "datos.json"), "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, default=str)
    idx = os.path.join(sal, "index.html")
    with open(idx, encoding="utf-8") as f:
        html = f.read()
    assert '<script src="app.js"' in html, "index.html ha cambiado: revisa dónde se carga app.js"
    html = html.replace('<script src="app.js"', '<script src="demo.js"></script>\n<script src="app.js"', 1)
    html = html.replace('<link rel="manifest" href="manifest.json">', "")
    with open(idx, "w", encoding="utf-8") as f:
        f.write(html)
    for x in ("sw.js", "nodo.ps1", "manifest.json"):
        if os.path.exists(os.path.join(sal, x)):
            os.remove(os.path.join(sal, x))
    print(f"demo en {sal}: {len(datos['archivos'])} archivos de ejemplo")


if __name__ == "__main__":
    main()
