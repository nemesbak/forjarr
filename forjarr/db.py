"""Base de datos del servidor (SQLite en /config/forjarr.db)."""
import contextlib
import json
import os
import secrets
import sqlite3
import threading
import time

from .common import config_dir
from .encoders import CALIDAD

_local = threading.local()

AJUSTES = {
    "idioma": "es",
    "url_publica": "",              # dirección pública (https://...) para invitar nodos de fuera de casa
    "pausa": False,
    "auto_aceptar": False,          # aceptar nodos nuevos sin preguntar
    "clave": "",                    # contraseña de la interfaz (vacía = sin contraseña)
    "api_key": "",
    "nodo_interno": True,           # el propio servidor también convierte
    "papelera": "",                 # carpeta para los originales; vacía = el original se borra
    "descomprimir": True,           # .rar completos de las bibliotecas: se abren en su carpeta
    "rar_borrar": True,             # y luego se borran los volúmenes
    "orden": "grande",              # grande | pequeno | ruta | antiguo
    "max_intentos": 2,
    "resumen_hora": 9,
    "caduca_nodo": 180,             # s sin latido -> lo del nodo vuelve a la cola
    "nombre": "Forjarr",
    "en_equipo": True,              # los archivos largos se reparten en trozos entre los equipos con el mismo motor
    "headscale_url": "",            # si usas Headscale en vez de Tailscale: su dirección (para la invitación)
}

PERFILES = [
    {"nombre": "HEVC 10 bits", "codec": "hevc", "motores": ["nvenc", "amf", "qsv", "vaapi", "cpu"],
     "bits10": True, "calidad": dict(CALIDAD["hevc"]), "preset_cpu": {"hevc": "medium"}, "contenedor": "mkv",
     "audio": "copiar", "vmaf": True, "vmaf_gpu": 90, "vmaf_cpu": 87, "vmaf_trozos": 3, "max_ratio": 0.85,
     "a_cpu_si_falla": True, "max_alto": 0, "etiqueta": False, "prueba": True, "conservar_nombre": True},
    {"nombre": "AV1 máximo ahorro", "codec": "av1", "motores": ["nvenc", "qsv", "amf", "vaapi", "cpu"],
     "bits10": True, "calidad": dict(CALIDAD["av1"]), "preset_cpu": {"av1": "6"}, "contenedor": "mkv",
     "audio": "copiar", "vmaf": True, "vmaf_gpu": 90, "vmaf_cpu": 88, "vmaf_trozos": 3, "max_ratio": 0.8,
     "a_cpu_si_falla": True, "max_alto": 0, "etiqueta": False, "prueba": True, "conservar_nombre": True},
    {"nombre": "HEVC rápido (solo GPU)", "codec": "hevc", "motores": ["nvenc", "amf", "qsv", "vaapi"],
     "bits10": True, "calidad": dict(CALIDAD["hevc"]), "preset_cpu": {"hevc": "fast"}, "contenedor": "mkv",
     "audio": "copiar", "vmaf": False, "vmaf_gpu": 0, "vmaf_cpu": 0, "vmaf_trozos": 3, "max_ratio": 0.9,
     "a_cpu_si_falla": False, "max_alto": 0, "etiqueta": False, "prueba": True, "conservar_nombre": True},
]

NODO_CFG = {"huecos_gpu": 1, "huecos_cpu": 1, "motores": [], "horario": "", "pausar_si": [], "pausar_solo_gpu": False, "rutas": [],
            "ceder": True, "ceder_max_min": 30, "prioridad_baja": True, "bibliotecas": [], "salida_directa": True}


def ruta_db():
    return os.path.join(config_dir(), "forjarr.db")


_abiertas = {}          # hilo -> su conexión; las de hilos ya terminados se cierran al abrir otra
_abiertas_lock = threading.Lock()


def cerrar_muertas():
    """Cierra las conexiones de hilos que ya acabaron (peticiones web, tareas sueltas): si no, cada una deja abiertos
    la base, su -wal y su -shm y su caché en memoria, y el proceso crece sin parar."""
    with _abiertas_lock:
        muertas = [h for h in _abiertas if not h.is_alive()]
        conns = [_abiertas.pop(h) for h in muertas]
    for c in conns:
        with contextlib.suppress(sqlite3.Error):
            c.close()
    return len(conns)


def db():
    c = getattr(_local, "c", None)
    if c is None:
        cerrar_muertas()
        c = sqlite3.connect(ruta_db(), timeout=60, isolation_level=None, check_same_thread=False)
        with _abiertas_lock:
            _abiertas[threading.current_thread()] = c
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA busy_timeout=60000")
        c.row_factory = sqlite3.Row
        _local.c = c
    return c


def preparar():
    c = db()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS ajustes(k TEXT PRIMARY KEY, v TEXT);
    CREATE TABLE IF NOT EXISTS perfiles(id INTEGER PRIMARY KEY, datos TEXT);
    CREATE TABLE IF NOT EXISTS bibliotecas(id INTEGER PRIMARY KEY, nombre TEXT, ruta TEXT, perfil INTEGER, activa INTEGER DEFAULT 1,
        cada_min INTEGER DEFAULT 360, filtros TEXT DEFAULT '[]', prioridad INTEGER DEFAULT 0, escaneada TEXT, escaneando INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS archivos(id INTEGER PRIMARY KEY, biblioteca INTEGER, ruta TEXT UNIQUE, size INTEGER, mtime REAL,
        codec TEXT, ancho INTEGER, alto INTEGER, dur REAL, kbps INTEGER, info TEXT, estado TEXT, motivo TEXT,
        motor TEXT, nodo TEXT, inicio TEXT, fecha TEXT, nuevo INTEGER, vmaf REAL, seg INTEGER, intentos INTEGER DEFAULT 0,
        prioridad INTEGER DEFAULT 0, solo_cpu INTEGER DEFAULT 0, original TEXT);
    CREATE INDEX IF NOT EXISTS i_estado ON archivos(estado);
    CREATE INDEX IF NOT EXISTS i_fecha ON archivos(fecha);
    CREATE INDEX IF NOT EXISTS i_bib ON archivos(biblioteca);
    CREATE TABLE IF NOT EXISTS nodos(id TEXT PRIMARY KEY, nombre TEXT, token TEXT, estado TEXT, caps TEXT, cfg TEXT,
        visto REAL, ip TEXT, version TEXT, interno INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS eventos(id INTEGER PRIMARY KEY, fecha TEXT, nodo TEXT, tipo TEXT, texto TEXT);
    CREATE TABLE IF NOT EXISTS plugins(id TEXT PRIMARY KEY, activo INTEGER, opts TEXT);
    CREATE TABLE IF NOT EXISTS trozos(fid INTEGER, n INTEGER, estado TEXT, nodo TEXT, motor TEXT, inicio REAL,
        intentos INTEGER DEFAULT 0, PRIMARY KEY(fid, n));
    CREATE TABLE IF NOT EXISTS restos(dir TEXT PRIMARY KEY, desde REAL);
    """)
    for col in ("salud TEXT", "salud_msg TEXT", "salud_fecha TEXT",     # comprobación de salud (2026-12)
                "ajustes TEXT",                                                 # opciones propias de un archivo (sueltos)
                "cortes TEXT", "revisar INTEGER DEFAULT 0", "espera TEXT",
                "stats INTEGER DEFAULT 0", "nivel INTEGER DEFAULT 0"):      # editor de cortes y cola «Revisar»
        with contextlib.suppress(sqlite3.OperationalError):  # mejor esfuerzo: si no se puede, se sigue sin ello
            c.execute(f"ALTER TABLE archivos ADD COLUMN {col}")
    if not c.execute("SELECT 1 FROM perfiles LIMIT 1").fetchone():
        for p in PERFILES:
            c.execute("INSERT INTO perfiles(datos) VALUES(?)", (json.dumps(p, ensure_ascii=False),))
    if ajuste("original") == "borrar":      # antes había dos ajustes (original + papelera): ahora basta la carpeta
        poner("papelera", "")
    c.execute("DELETE FROM ajustes WHERE k='original'")
    if not ajuste("api_key"):
        poner("api_key", secrets.token_hex(16))
    # lo que hacía el propio servidor vuelve a la cola; lo de los otros nodos sigue: si vuelven a dar señales de vida,
    # el servidor lo reconoce en su latido, y si no, el vigilante lo devuelve a la cola al caducar el nodo
    c.execute("UPDATE archivos SET estado='pendiente', nodo=NULL WHERE estado='cambiando' OR (estado='en_curso' AND "
              "(nodo IS NULL OR nodo IN (SELECT id FROM nodos WHERE interno=1)))")
    c.execute("UPDATE bibliotecas SET escaneando=0")
    c.execute("UPDATE trozos SET estado='pendiente', nodo=NULL WHERE estado='en_curso' AND nodo IN (SELECT id FROM nodos WHERE interno=1)")


def ajuste(k):
    r = db().execute("SELECT v FROM ajustes WHERE k=?", (k,)).fetchone()
    return json.loads(r[0]) if r else AJUSTES.get(k)


def ajustes():
    d = dict(AJUSTES)
    for r in db().execute("SELECT k, v FROM ajustes"):
        d[r[0]] = json.loads(r[1])
    return d


def poner(k, v):
    db().execute("INSERT OR REPLACE INTO ajustes VALUES(?,?)", (k, json.dumps(v, ensure_ascii=False)))


def perfil_o_base(pid):
    """El perfil, o el primero de fábrica si ya no existe."""
    return perfil(pid) or dict(PERFILES[0])


def perfil(pid):
    r = db().execute("SELECT datos FROM perfiles WHERE id=?", (pid,)).fetchone()
    if not r:
        return None
    p = dict(PERFILES[0])
    p.update(json.loads(r[0]))
    p["id"] = pid
    return p


def ahora():
    return time.strftime("%Y-%m-%d %H:%M:%S")
