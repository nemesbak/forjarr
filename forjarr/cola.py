"""La cola: dueña del estado de cada archivo y de cada trabajo en marcha.

Todo cambio de estado de un archivo (o de un trozo de un archivo repartido en equipo) pasa por aquí, y aquí vive también
lo que se ve «en directo» (vivos). Así un estado nuevo o una regla nueva se añade en un solo sitio, y ningún llamador
puede dejar la base de datos y el directo desincronizados.

Estados de un archivo:
  pendiente → en_curso → cambiando → hecho
                       ↘ saltado / error / pendiente (otra vez)
  en_curso → troceando → equipo → (trozos) → pendiente (para unir) → en_curso → …
"""
import json
import os
import shutil
import threading
import time

from .db import ahora, ajuste, db

FALTAN = ("pendiente", "en_curso", "equipo", "troceando")          # lo que aún está por hacer
EN_MARCHA = ("en_curso", "equipo", "troceando", "cambiando")       # la pestaña «En curso» de la cola
PARTE = ".forjarr-{fid}.part"

_lock = threading.Lock()
_vivos = {}            # id de trabajo -> progreso en tiempo real


# ───────────────────────── Trabajo: archivo entero o trozo ─────────────────────────
class Trabajo:
    """Un id de trabajo dice qué es y dónde están su entrada y su salida. Los trozos usan ids TROZO*(k+1)+fid."""
    TROZO = 10_000_000

    def __init__(self, fid, k=None):
        self.fid, self.k = int(fid), k

    @classmethod
    def de_id(cls, jid):
        jid = int(jid)
        return cls(jid % cls.TROZO, jid // cls.TROZO - 1) if jid >= cls.TROZO else cls(jid)

    @property
    def es_trozo(self):
        return self.k is not None

    @property
    def id(self):
        return self.TROZO * (self.k + 1) + self.fid if self.es_trozo else self.fid

    def entrada(self, ruta):
        return os.path.join(carpeta_trozos(ruta, self.fid), f"s{self.k:03d}.mkv") if self.es_trozo else ruta

    def salida(self, ruta):
        if self.es_trozo:
            return os.path.join(carpeta_trozos(ruta, self.fid), f"o{self.k:03d}.mkv")
        return os.path.join(os.path.dirname(ruta), PARTE.format(fid=self.fid))

    def ruta_y_dueno(self):
        """(ruta del archivo, estado, nodo) de quien tiene este trabajo, o None."""
        c = db()
        if self.es_trozo:
            r = c.execute("SELECT a.ruta, t.estado, t.nodo FROM trozos t JOIN archivos a ON a.id=t.fid WHERE t.fid=? AND t.n=?",
                          (self.fid, self.k)).fetchone()
        else:
            r = c.execute("SELECT ruta, estado, nodo FROM archivos WHERE id=?", (self.fid,)).fetchone()
        return r

    def es_de(self, nid):
        r = self.ruta_y_dueno()
        return bool(r) and r["estado"] == "en_curso" and r["nodo"] == nid


def carpeta_trozos(ruta, fid):
    return os.path.join(os.path.dirname(ruta), f".forjarr-{fid}.trozos")


def nombre_trozo(ruta, k, total):
    return f"{os.path.basename(ruta)} · {k + 1}/{total}"


def _aj(txt):
    try:
        return json.loads(txt or "{}") or {}
    except ValueError:
        return {}


# ───────────────────────── en directo ─────────────────────────
def en_directo():
    with _lock:
        return [dict(v, seg=int(time.time() - v["desde"])) for v in sorted(_vivos.values(), key=lambda x: x["desde"])]


def vivo(jid):
    with _lock:
        v = _vivos.get(int(jid))
        return dict(v) if v else None


def _vivo_nuevo(jid, nodo, fichero, size, motor, fase="empezando", **extra):
    with _lock:
        _vivos[jid] = {"fid": jid, "fichero": fichero, "size": size, "motor": motor, "nodo": nodo["id"],
                       "nombre_nodo": nodo["nombre"], "pct": 0, "fps": 0, "pausado": "", "fase": fase,
                       "desde": time.time(), "t": time.time(), **extra}


def _soltar(*jids):
    with _lock:
        for j in jids:
            _vivos.pop(int(j), None)


# ───────────────────────── transiciones de un archivo ─────────────────────────
def asignar(fid, nodo, motor, ruta, size, fase="empezando"):
    """pendiente → en_curso para este nodo. False si otro se lo llevó antes."""
    c = db()
    c.execute("BEGIN IMMEDIATE")
    ok = c.execute("UPDATE archivos SET estado='en_curso', motor=?, nodo=?, inicio=? WHERE id=? AND estado='pendiente'",
                   (motor, nodo["id"], ahora(), fid)).rowcount
    c.execute("COMMIT")
    if ok:
        _vivo_nuevo(fid, nodo, os.path.basename(ruta), size, motor, fase)
    return bool(ok)


def _columnas(kw):
    """Los nombres de columna van en el SQL (los valores siempre como parámetros): solo nombres simples y conocidos."""
    malas = [k for k in kw if not k.isidentifier() or k not in COLUMNAS]
    if malas:
        raise ValueError(f"columnas desconocidas: {malas}")


COLUMNAS = {"motivo", "nodo", "nuevo", "vmaf", "seg", "motor", "inicio", "intentos", "prioridad", "solo_cpu", "original",
            "salud", "salud_msg", "salud_fecha", "ajustes", "cortes", "revisar", "espera", "stats", "nivel", "size", "mtime",
            "codec", "ancho", "alto", "dur", "kbps", "info", "ruta", "biblioteca"}


def marcar(fid, estado, **kw):
    """Cambia el estado de un archivo (y lo saca del directo). kw: columnas a la vez (motivo, nodo, nuevo, vmaf…)."""
    _columnas(kw)
    campos = "".join(f", {k}=?" for k in kw)
    db().execute(f"UPDATE archivos SET estado=?, fecha=?{campos} WHERE id=?", (estado, ahora(), *kw.values(), int(fid)))
    _soltar(fid)


def hecho(fid, **kw):
    """El archivo nuevo ya está en su sitio."""
    _columnas(kw)
    campos = ", ".join(f"{k}=?" for k in kw)
    db().execute(f"UPDATE archivos SET estado='hecho', fecha=?, motivo=NULL, {campos} WHERE id=?", (ahora(), *kw.values(), int(fid)))
    _soltar(fid)


def devolver(fid, **kw):
    marcar(fid, "pendiente", nodo=None, **kw)


def devolver_del_nodo(nid, mas_viejos_que=None, salvo=()):
    """Lo que tenía un nodo vuelve a la cola (archivos y trozos). mas_viejos_que: solo lo empezado hace más de N s.
    Devuelve las rutas de los archivos devueltos."""
    c = db()
    if mas_viejos_que is None:
        filas = c.execute("SELECT id, ruta FROM archivos WHERE estado='en_curso' AND nodo=?", (nid,)).fetchall()
        trozos = c.execute("SELECT t.fid, t.n, a.ruta FROM trozos t LEFT JOIN archivos a ON a.id=t.fid "
                           "WHERE t.estado='en_curso' AND t.nodo=?", (nid,)).fetchall()
    else:
        lim = time.time() - mas_viejos_que
        filas = c.execute("SELECT id, ruta FROM archivos WHERE estado='en_curso' AND nodo=? AND inicio < ?",
                          (nid, time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(lim)))).fetchall()
        trozos = c.execute("SELECT t.fid, t.n, a.ruta FROM trozos t LEFT JOIN archivos a ON a.id=t.fid "
                           "WHERE t.estado='en_curso' AND t.nodo=? AND t.inicio < ?", (nid, lim)).fetchall()
    devueltos = []
    for r in filas:
        if r["id"] not in salvo:
            devolver(r["id"])
            devueltos.append(r["ruta"])
    for r in trozos:
        j = Trabajo(r["fid"], r["n"])
        if j.id not in salvo:
            c.execute("UPDATE trozos SET estado='pendiente', nodo=NULL WHERE fid=? AND n=?", (r["fid"], r["n"]))
            _soltar(j.id)
            devueltos.append(f"{r['ruta'] or r['fid']} · {r['n'] + 1}")      # el trozo cuenta en el aviso
    return devueltos


ATASCO_SEG = 30 * 60     # sin avanzar el porcentaje durante media hora mientras convierte = colgado


def atascado(v, seg, ahora=None):
    """Solo mientras convierte y sin pausa: VMAF, subida, prueba o unión pueden ir sin porcentaje."""
    if v.get("fase") != "convirtiendo" or v.get("pausado") or (v.get("pct") or 0) >= 100:
        return False
    return (ahora or time.time()) - v.get("mov", v.get("desde", time.time())) > seg


def progreso(nodo, trabajos):
    """Latido de un nodo: actualiza su directo, devuelve a la cola lo que dejó de nombrar y dice qué debe cancelar."""
    dice = {int(x["fid"]) for x in trabajos}
    devolver_del_nodo(nodo["id"], mas_viejos_que=120, salvo=dice)
    c = db()
    cancelar = []
    atasco_seg, parados = ATASCO_SEG, []
    for x in trabajos:
        j = Trabajo.de_id(x["fid"])
        if j.es_trozo:
            r = c.execute("SELECT t.estado, t.nodo, t.motor, a.ruta, a.ajustes FROM trozos t JOIN archivos a ON a.id=t.fid "
                          "WHERE t.fid=? AND t.n=?", (j.fid, j.k)).fetchone()
        else:
            r = c.execute("SELECT estado, nodo, ruta, size, motor FROM archivos WHERE id=?", (j.fid,)).fetchone()
        if not r or r["estado"] != "en_curso" or r["nodo"] != nodo["id"]:
            cancelar.append(j.id)
            continue
        with _lock:
            if j.es_trozo:
                tot = (_aj(r["ajustes"]).get("equipo") or {}).get("n")
                base = {"fichero": nombre_trozo(r["ruta"], j.k, tot), "size": 0, "trozo": [j.k + 1, tot], "de": j.fid}
            else:
                base = {"fichero": os.path.basename(r["ruta"]), "size": r["size"]}
            v = _vivos.setdefault(j.id, {"fid": j.id, "motor": r["motor"], "nodo": nodo["id"], "nombre_nodo": nodo["nombre"],
                                         "desde": time.time() - (x.get("seg") or 0), **base})
            # cambiar de fase también cuenta como avance: la medida de calidad previa puede tardar más de media hora
            if x.get("pct") != v.get("pct") or x.get("pausado") or v.get("pausado") or x.get("fase", v.get("fase")) != v.get("fase"):
                v["mov"] = time.time()
            v.update({k: x[k] for k in ("pct", "fps", "pausado", "fase") if k in x}, t=time.time())
            if atascado(v, atasco_seg):     # ffmpeg colgado (GPU, red…): se cancela y vuelve a la cola
                parados.append((j, v.get("pct") or 0))
    for j, pct in parados:
        cancelar.append(j.id)
        if j.es_trozo:                  # un trozo colgado bloqueaba el archivo entero en «equipo» para siempre
            trozo_terminado(nodo, j.id, "fallo")
            continue
        f = c.execute("SELECT intentos FROM archivos WHERE id=?", (j.fid,)).fetchone()
        i = (f["intentos"] or 0) + 1                       # como cualquier fallo: al llegar al máximo, a error
        marcar(j.fid, "error" if i >= int(ajuste("max_intentos") or 2) else "pendiente", nodo=None, intentos=i,
               motivo=f"atascado {atasco_seg // 60} min en {pct:.0f} %")
    with _lock:
        for k in [k for k, v in _vivos.items() if v["nodo"] == nodo["id"] and k not in dice and time.time() - v["desde"] > 60]:
            _vivos.pop(k, None)
    return cancelar


# ───────────────────────── en equipo ─────────────────────────
def asignar_trozo(nodo, libres, puede):
    """El primer trozo pendiente que este nodo puede hacer. puede(motor, codec) -> bool. Devuelve el trabajo o None."""
    c = db()
    for r in c.execute("""SELECT t.fid, t.n, t.motor, a.ruta, a.ajustes FROM trozos t JOIN archivos a ON a.id=t.fid
                          WHERE t.estado='pendiente' AND a.estado='equipo' ORDER BY a.prioridad DESC, t.fid, t.n""").fetchall():
        eq = _aj(r["ajustes"]).get("equipo") or {}
        motor, codec = r["motor"], eq.get("codec")
        if not puede(motor, codec) or libres.get(hueco(motor), 0) < 1:
            continue
        if not c.execute("UPDATE trozos SET estado='en_curso', nodo=?, inicio=? WHERE fid=? AND n=? AND estado='pendiente'",
                         (nodo["id"], time.time(), r["fid"], r["n"])).rowcount:
            continue
        j = Trabajo(r["fid"], r["n"])
        src = j.entrada(r["ruta"])
        size = os.path.getsize(src) if os.path.exists(src) else 0
        _vivo_nuevo(j.id, nodo, nombre_trozo(r["ruta"], j.k, eq.get("n")), size, motor, trozo=[j.k + 1, eq.get("n")], de=j.fid)
        return {"fid": j.id, "ruta": src, "size": size, "dur": eq["durs"][j.k], "motor": motor, "codec": codec,
                "perfil": eq["perfil"], "parte": j.salida(r["ruta"]), "trozo": {"fid": j.fid, "n": j.k, "total": eq["n"]}}
    return None


def hueco(motor):
    from .encoders import GPU_ENGINES
    return "gpu" if motor in GPU_ENGINES else "cpu"


def asignar_union(f, nodo):
    """Todos los trozos están: el archivo (pendiente con «unir») pasa a en_curso en el nodo que los junta."""
    eq = _aj(f["ajustes"]).get("equipo") or {}
    if not asignar(f["id"], nodo, eq.get("motor"), f["ruta"], f["size"], fase="uniendo"):
        return None
    return {"fid": f["id"], "ruta": f["ruta"], "size": f["size"], "dur": f["dur"], "motor": eq.get("motor"), "codec": eq.get("codec"),
            "perfil": eq.get("perfil"), "parte": Trabajo(f["id"]).salida(f["ruta"]),
            "unir": {"dir": carpeta_trozos(f["ruta"], f["id"]), "n": eq.get("n")}}


def a_trocear(fid):
    marcar(fid, "troceando", nodo=None)


def en_equipo(fid, prf, motor, codec, durs):
    """Ya cortado: se crean los trozos pendientes y el archivo pasa a «equipo»."""
    c = db()
    aj = _aj(c.execute("SELECT ajustes FROM archivos WHERE id=?", (fid,)).fetchone()["ajustes"])
    aj["equipo"] = {"motor": motor, "codec": codec, "perfil": prf, "n": len(durs), "durs": durs}
    c.execute("DELETE FROM trozos WHERE fid=?", (fid,))
    c.executemany("INSERT INTO trozos(fid, n, estado, motor) VALUES(?,?,'pendiente',?)", [(fid, k, motor) for k in range(len(durs))])
    c.execute("UPDATE archivos SET estado='equipo', nodo=NULL, ajustes=?, fecha=? WHERE id=?", (json.dumps(aj), ahora(), fid))


def trozo_terminado(nodo, jid, estado):
    """Resultado de un trozo. Devuelve 'ok', 'incompleto', 'devuelto', 'reintento', 'fracaso' (volver a hacerlo entero) o None."""
    j = Trabajo.de_id(jid)
    c = db()
    tz = c.execute("SELECT * FROM trozos WHERE fid=? AND n=?", (j.fid, j.k)).fetchone()
    f = c.execute("SELECT ruta, ajustes FROM archivos WHERE id=?", (j.fid,)).fetchone()
    _soltar(j.id)
    if not tz or not f or tz["estado"] != "en_curso" or tz["nodo"] != nodo["id"]:
        return None
    libera = "UPDATE trozos SET estado='pendiente', nodo=NULL WHERE fid=? AND n=?"
    if estado == "trozo_ok":
        sal = j.salida(f["ruta"])
        if not os.path.isfile(sal) or not os.path.getsize(sal):
            c.execute(libera, (j.fid, j.k))
            return "incompleto"
        c.execute("UPDATE trozos SET estado='hecho' WHERE fid=? AND n=?", (j.fid, j.k))
        if not c.execute("SELECT 1 FROM trozos WHERE fid=? AND estado<>'hecho'", (j.fid,)).fetchone():
            aj = _aj(f["ajustes"])
            aj["unir"] = True
            c.execute("UPDATE archivos SET estado='pendiente', nodo=NULL, ajustes=?, prioridad=MAX(COALESCE(prioridad,0), 5000) "
                      "WHERE id=? AND estado='equipo'", (json.dumps(aj), j.fid))
        return "ok"
    if estado == "devolver":
        c.execute(libera, (j.fid, j.k))
        return "devuelto"
    if (tz["intentos"] or 0) + 1 >= 2:
        deshacer_equipo(j.fid, sin=True)
        return "fracaso"
    c.execute("UPDATE trozos SET estado='pendiente', nodo=NULL, intentos=intentos+1 WHERE fid=? AND n=?", (j.fid, j.k))
    return "reintento"


def limpiar_equipo(fid):
    """Borra los trozos de un archivo y lo deja como un archivo normal (el estado no cambia). Devuelve sus ajustes."""
    c = db()
    f = c.execute("SELECT ruta, ajustes FROM archivos WHERE id=?", (fid,)).fetchone()
    if not f:
        return {}
    d = carpeta_trozos(f["ruta"], fid)
    shutil.rmtree(d, ignore_errors=True)
    # un nodo que escribe por la red puede volver a crear la carpeta (vacía) justo después: se repasa luego
    c.execute("INSERT OR REPLACE INTO restos(dir, desde) VALUES(?,?)", (d, time.time()))
    c.execute("DELETE FROM trozos WHERE fid=?", (fid,))
    aj = _aj(f["ajustes"])
    aj.pop("equipo", None)
    aj.pop("unir", None)
    c.execute("UPDATE archivos SET ajustes=? WHERE id=?", (json.dumps(aj) if aj else None, fid))
    with _lock:
        for k in [k for k, v in _vivos.items() if v.get("de") == fid]:
            _vivos.pop(k, None)
    return aj


def barrer_restos(ahora=None, espera=600, plazo=86400):
    """Carpetas de trozos que quedaron tras limpiar: a los 10 min se borran si siguen ahí; al día se olvidan.
    Nunca se borra la de un archivo que vuelva a estar repartido en trozos."""
    ahora = ahora or time.time()
    c = db()
    vivas = {carpeta_trozos(r["ruta"], r["id"]) for r in c.execute(
        "SELECT id, ruta FROM archivos WHERE estado IN ('equipo', 'troceando')").fetchall()}
    for r in c.execute("SELECT dir, desde FROM restos").fetchall():
        if ahora - r["desde"] < espera or r["dir"] in vivas:
            continue
        shutil.rmtree(r["dir"], ignore_errors=True)
        if not os.path.exists(r["dir"]) or ahora - r["desde"] > plazo:
            c.execute("DELETE FROM restos WHERE dir=?", (r["dir"],))


def deshacer_equipo(fid, sin=False):
    """Algo falló en equipo: el archivo vuelve a la cola para hacerse entero (sin=True: ya no se vuelve a repartir)."""
    aj = limpiar_equipo(fid)
    if sin:
        aj["sin_equipo"] = True
    db().execute("UPDATE archivos SET estado='pendiente', nodo=NULL, ajustes=? WHERE id=?", (json.dumps(aj) if aj else None, fid))
    _soltar(fid)


def quitar_biblioteca(bid):
    """Se borra una biblioteca: sus trozos fuera (carpeta incluida) y sus archivos de la cola. Lo que un nodo está
    convirtiendo se cancela en su próximo latido (ya no está en la base). Solo «cambiando» sigue: está sustituyendo el
    original y cambiar() ya sabe acabar sin biblioteca."""
    c = db()
    for r in c.execute("SELECT id FROM archivos WHERE biblioteca=? AND estado IN ('equipo', 'troceando', 'en_curso')",
                       (bid,)).fetchall():
        limpiar_equipo(r["id"])
        _soltar(r["id"])
    c.execute("DELETE FROM archivos WHERE biblioteca=? AND estado<>'cambiando'", (bid,))
    c.execute("DELETE FROM bibliotecas WHERE id=?", (bid,))


def es_de_equipo(f):
    aj = _aj(f["ajustes"])
    return bool(aj.get("unir") or aj.get("equipo"))


# ───────────────────────── arranque ─────────────────────────
def recuperar():
    """Al arrancar el servidor: lo que se estaba cortando se deshace (sus nodos siguen, el corte no)."""
    for r in db().execute("SELECT id FROM archivos WHERE estado='troceando'").fetchall():
        deshacer_equipo(r["id"])
    db().execute("UPDATE archivos SET estado='pendiente', motivo='recortar: se reinició a medias' WHERE estado='recortando'")
