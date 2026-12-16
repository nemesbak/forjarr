"""Nodo de Forjarr: busca el servidor en la red, se presenta, pide trabajo, convierte, comprueba y entrega.

Funciona en Docker (Linux) y en Windows (python -m forjarr node). Sin dependencias; psutil es opcional (en Windows permite
congelar la CPU sin perder lo hecho).
"""
import contextlib
import http.client
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import uuid

from . import discovery, encoders, veredicto
from .common import AQUI, ES_WINDOWS, VERSION, config_dir, huella, leer, log

try:
    import psutil
except ImportError:
    psutil = None

LATIDO = 10


class Rechazado(Exception):
    pass


def _estado_fich():
    return os.path.join(config_dir(), "nodo.json")


def _leer_estado():
    try:
        with open(_estado_fich(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _guardar_estado(d):
    with open(_estado_fich(), "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2, ensure_ascii=False)


def en_horario(h):
    """«01:00-08:00, 14:00-16:00»; vacío = siempre. Admite tramos que cruzan medianoche (22:00-06:00)."""
    h = (h or "").strip()
    if not h:
        return True
    ahora = time.localtime()
    m = ahora.tm_hour * 60 + ahora.tm_min
    for tramo in h.split(","):
        r = re.match(r"\s*(\d{1,2}):?(\d{2})?\s*-\s*(\d{1,2}):?(\d{2})?", tramo)
        if not r:
            continue
        a = int(r.group(1)) * 60 + int(r.group(2) or 0)
        b = int(r.group(3)) * 60 + int(r.group(4) or 0)
        if (a <= m < b) if a < b else (m >= a or m < b):
            return True
    return False


def procesos_activos(nombres):
    """¿Está abierto alguno de estos programas? (p. ej. un juego)."""
    nombres = {n.strip().lower() for n in nombres or [] if n.strip()}
    if not nombres:
        return None
    try:
        if psutil:
            for p in psutil.process_iter(["name"]):
                if (p.info["name"] or "").lower() in nombres:
                    return p.info["name"]
        elif ES_WINDOWS:
            out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, errors="replace").stdout
            for l in out.splitlines():
                n = l.split(",")[0].strip('"').lower()
                if n in nombres:
                    return n
        else:
            for pid in os.listdir("/proc"):
                if pid.isdigit():
                    try:
                        n = leer(f"/proc/{pid}/comm").strip().lower()
                        if n in nombres:
                            return n
                    except OSError:
                        pass  # mejor esfuerzo: si no se puede, se sigue sin ello
    except Exception:
        pass  # mejor esfuerzo: si no se puede, se sigue sin ello
    return None


def limpiar_restos(horas=2, activos=()):
    """Lo que dejaron trabajos cortados (nodo parado o caído a mitad), salvo lo de los trabajos en marcha (activos: sus
    ids). La descarga reciente se queda para reanudarla si vuelve el mismo trabajo."""
    d = encoders.tmpdir()
    for x in os.listdir(d):
        f = os.path.join(d, x)
        m = re.match(r"(?:src-|out-)?(\d+)(?:\.prog$|\.)", x)
        if not m or int(m.group(1)) in activos:
            continue
        try:
            if x.startswith("out-") or x.endswith(".prog") or                     (x.startswith("src-") and time.time() - os.path.getmtime(f) > horas * 3600):
                os.remove(f)
        except OSError:
            pass  # mejor esfuerzo: si no se puede, se sigue sin ello


class Nodo:
    def __init__(self, servidor=None, nid=None, token=None, nombre=None, interno=False):
        est = {} if interno else _leer_estado()
        self.servidor = (servidor or os.environ.get("FORJARR_SERVER") or est.get("servidor") or "").rstrip("/")
        self.id = nid or est.get("id") or f"{socket.gethostname().lower()}-{uuid.uuid4().hex[:6]}"
        self.id = re.sub(r"[^A-Za-z0-9_-]", "", self.id)
        self.token = token or est.get("token")
        # otras direcciones del mismo servidor (casa, Tailscale/Headscale, WireGuard, pública): si una deja de responder,
        # el nodo sigue por la siguiente sin que haya que tocar nada
        self.otros = [x.strip().rstrip("/") for x in (os.environ.get("FORJARR_SERVERS") or "").split(",") + list(est.get("servidores") or [])
                      if x.strip()]
        self.nombre = nombre or os.environ.get("FORJARR_NODE_NAME") or est.get("nombre") or socket.gethostname()
        self.interno = interno
        self.caps = {}
        self.cfg = {"huecos_gpu": 1, "huecos_cpu": 1, "motores": [], "horario": "", "pausar_si": [], "pausar_solo_gpu": False, "rutas": [], "ceder": True, "ceder_max_min": 30,
                    "prioridad_baja": True, "salida_directa": True}
        self.freno = None
        self.pausa = False
        self.trabajos = {}          # fid -> Trabajo
        self.drenando = False       # hay versión nueva: no pide más trabajo y se actualiza al acabar lo que tiene
        self._lock = threading.Lock()

    # ── comunicación
    def _guardar(self):
        if not self.interno:
            _guardar_estado({**_leer_estado(), "id": self.id, "nombre": self.nombre, "servidor": self.servidor, "token": self.token,
                             "servidores": self.otros})

    def _cab(self):
        return {"X-Forjarr-Nodo": self.id, "X-Forjarr-Token": self.token or "", "Content-Type": "application/json"}

    def api(self, ruta, datos=None, timeout=60):
        try:
            return self._api(self.servidor, ruta, datos, timeout)
        except urllib.error.HTTPError:
            raise
        except OSError:
            if self.interno:
                raise
            for alt in self.otros:
                if not alt or alt == self.servidor:
                    continue
                try:
                    r = self._api(alt, ruta, datos, min(timeout, 20))
                except urllib.error.HTTPError:
                    raise
                except OSError:
                    continue
                log(f"el servidor no responde en {self.servidor}; sigo por {alt}")
                self.servidor = alt
                self._guardar()
                return r
            raise

    def _api(self, base, ruta, datos=None, timeout=60):
        rq = urllib.request.Request(base + ruta, data=json.dumps(datos or {}).encode(), headers=self._cab(), method="POST")
        try:
            with urllib.request.urlopen(rq, timeout=timeout) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            if e.code == 401:
                raise Rechazado()
            raise

    def buscar_servidor(self):
        while not self.servidor:
            s = discovery.buscar()
            if s:
                self.servidor = s[0]["url"]
                log(f"servidor encontrado: {s[0]['nombre']} en {self.servidor}")
                self._guardar()
                break
            log("buscando un servidor Forjarr en la red local… (o define FORJARR_SERVER=http://ip:8108)")
            time.sleep(15)

    def presentarse(self):
        avisado = False
        while True:
            try:
                r = self.api("/api/nodo/hola", {"id": self.id, "nombre": self.nombre, "caps": self.caps, "version": self.version(),
                                                   "invita": os.environ.get("FORJARR_INVITA", "")})
                if r.get("estado") == "aceptado":
                    self.token = r["token"]
                    self._guardar()
                    log(f"aceptado por el servidor como «{r.get('nombre')}»")
                    return
                if r.get("estado") == "rechazado":
                    log("el servidor no acepta este nodo (desde fuera de casa hace falta una invitación nueva); esperando…"
                        if r.get("error") == "invitacion" else "el servidor ha rechazado este nodo; esperando…")
                elif not avisado:
                    log("esperando a que aceptes este nodo en la interfaz de Forjarr (Nodos → Aceptar)")
                    avisado = True
            except Exception as e:
                log(f"no llego al servidor {self.servidor}: {e}")
                if not self.interno and not os.environ.get("FORJARR_SERVER") and not self.otros:
                    self.servidor = ""
                    self.buscar_servidor()
            time.sleep(10)

    # ── bucles
    def arrancar(self, bloquear=False):
        def todo():
            if not self.interno:
                self.buscar_servidor()
            limpiar_restos()            # al arrancar no hay nada en marcha (tampoco en el nodo interno)
            log("probando codificadores…")
            self.caps = encoders.detectar()
            log("codificadores: " + json.dumps(self.caps.get("codecs"), ensure_ascii=False))
            if self.caps.get("ffmpeg_uso"):
                log(f"ffmpeg: {self.caps.get('ffmpeg')} → {self.caps['ffmpeg_uso']}")
            if not self.interno or not self.token:
                self.presentarse()
            threading.Thread(target=self.bucle_latido, daemon=True, name="latido").start()
            self.bucle_trabajo()
        if bloquear:
            todo()
        else:
            threading.Thread(target=todo, daemon=True, name="nodo").start()

    def bucle_latido(self):
        enviadas, repaso = None, time.time()
        while True:
            try:
                with self._lock:
                    tr = [t.vivo() for t in self.trabajos.values()]
                    if time.time() - repaso > 3600:         # cada hora, por si algo se quedó a medias sin reiniciar
                        repaso = time.time()
                        limpiar_restos(activos=set(self.trabajos))
                caps = self.caps if self.caps != enviadas else None
                r = self.api("/api/nodo/latido", {"trabajos": tr, "caps": caps, "version": self.version(),
                                                    "drenando": self.drenando, "auto_actualizar": self.puede_actualizarse()})
                if caps:
                    enviadas = caps
                self.cfg.update(r.get("cfg") or {})
                self.cfg_recibida = True
                self.pausa = bool(r.get("pausa"))
                self.freno = r.get("freno")
                self.revisar_version(r.get("huella"), r.get("actualizar_ya"))
                dirs = [x for x in r.get("direcciones") or [] if isinstance(x, str)]
                if dirs and dirs != self.otros:
                    self.otros = dirs
                    self._guardar()
                for fid in r.get("cancelar") or []:
                    t = self.trabajos.get(int(fid))
                    if t:
                        t.cancelar()
            except Rechazado:
                log("el servidor no reconoce este nodo; vuelvo a presentarme")
                self.token = None
                self.presentarse()
            except Exception as e:
                log(f"latido: {e}")
            time.sleep(LATIDO)

    # ── actualizarse solo
    def version(self):
        return f"{VERSION}+{huella()}"

    def puede_actualizarse(self):
        """Solo el nodo instalado con nodo.ps1 (Windows); Docker se actualiza con su imagen."""
        app = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Forjarr", "app")
        return ES_WINDOWS and not self.interno and os.path.normcase(os.path.dirname(AQUI)) == os.path.normcase(app)

    def revisar_version(self, h_srv, ya=False):
        if not h_srv or h_srv == huella() or not self.puede_actualizarse():
            return
        est = _leer_estado()
        if est.get("intento") == h_srv and not ya:     # ya se intentó con esa versión y no cuajó: no entrar en bucle
            return
        if ya:
            log("el servidor pide actualizar ya: se cortan las conversiones en curso (vuelven a la cola)")
            with self._lock:
                for t in list(self.trabajos.values()):
                    t.cancelar()
            self.drenando = True
            time.sleep(3)
            self.actualizar()
        elif not self.drenando:
            log("hay una versión nueva en el servidor: termino lo que estoy convirtiendo y me actualizo")
            self.drenando = True

    def actualizar(self):
        import shutil
        import tempfile
        est = _leer_estado()
        est["intento"] = None
        try:
            r = self.api("/api/nodo/latido", {"trabajos": [], "version": self.version(), "drenando": True, "auto_actualizar": True})
            est["intento"] = r.get("huella")
        except Exception:
            pass  # mejor esfuerzo: si no se puede, se sigue sin ello
        _guardar_estado(est)
        ps1 = os.path.join(tempfile.gettempdir(), "forjarr-actualizar.ps1")
        shutil.copyfile(os.path.join(AQUI, "web", "nodo.ps1"), ps1)
        # Lo crea Windows (WMI), no este proceso: así no se lo lleva por delante la tarea programada al cerrarse el nodo
        zip_ = self.servidor + "/nodo.zip"
        linea = (f"powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command \"$env:FORJARR_ACCION='actualizar'; "
                 f"$env:FORJARR_ZIP='{zip_}'; & '{ps1}' *> '{ps1}.log'\"")
        lanza = ("$si = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ShowWindow=[uint16]0}; "
                 "$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine=$env:FJ_LINEA; ProcessStartupInformation=$si}; "
                 "exit $r.ReturnValue")
        log("actualizando: me cierro y vuelvo con la versión del servidor")
        try:
            r = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", lanza],
                               env=dict(os.environ, FJ_LINEA=linea), capture_output=True, text=True, timeout=60)
            if r.returncode != 0:
                raise OSError(f"código {r.returncode} {r.stderr.strip()[:200]}")
        except Exception as e:
            log(f"no he podido lanzar el actualizador ({e}); sigo con esta versión")
            self.drenando = False
            return
        time.sleep(2)
        os._exit(0)

    # ── ffmpeg al día (Windows): una vez por semana, sin nada convirtiéndose, se baja la última estable de BtbN a la carpeta
    # del nodo; se vuelven a probar todos los ffmpeg y se usa el mejor (el nuevo, salvo que pierda alguna gráfica)
    def revisar_ffmpeg(self, forzar=False):
        if not ES_WINDOWS or self.interno or self.cfg.get("ffmpeg_al_dia") is False:
            return
        if os.environ.get("FFMPEG"):     # ffmpeg fijado a mano: detectar() solo usa ese; bajar otro sería tirar 100 MB cada semana
            return
        est = _leer_estado()
        if not forzar and time.time() - (est.get("ffmpeg_revisado") or 0) < 7 * 86400:
            return
        with self._lock:
            if self.trabajos:
                return
        est["ffmpeg_revisado"] = time.time()
        _guardar_estado(est)
        try:
            nueva = ultima_ffmpeg_windows()
            if not nueva:
                return
            ver, url = nueva
            tengo = [encoders.version_ffmpeg(x) for x in self.caps.get("ffmpegs") or [self.caps.get("ffmpeg", "")]]
            if any(t[:2] >= ver[:2] for t in tengo):
                return
            log(f"ffmpeg {'.'.join(map(str, ver))} disponible: lo descargo y lo pruebo")
            bajar_ffmpeg_windows(url, os.path.join(encoders.carpeta_ffmpegs(), "n" + ".".join(map(str, ver))))
            with self._lock:
                if self.trabajos:            # ha llegado trabajo mientras: se estrena en la próxima vuelta
                    return
                self.caps = encoders.detectar()
            log(f"ffmpeg: {self.caps.get('ffmpeg_uso')}")
            limpiar_ffmpegs(self.caps.get("ffmpeg_dir"))
        except Exception as e:
            log(f"ffmpeg al día: {e}")

    def motivo_pausa(self, motor=None):
        # el freno (alguien transcodificando en el servidor) solo para la GPU: la CPU sigue
        if self.cfg.get("ceder", True) and self.freno and motor in encoders.GPU_ENGINES:
            return self.freno
        p = procesos_activos(self.cfg.get("pausar_si"))
        if p and not (self.cfg.get("pausar_solo_gpu") and motor not in encoders.GPU_ENGINES):
            return f"{p} abierto"
        return None

    def libres(self):
        with self._lock:
            g = sum(1 for t in self.trabajos.values() if t.motor in encoders.GPU_ENGINES)
            c = sum(1 for t in self.trabajos.values() if t.motor == "cpu")
        return {"gpu": max(0, int(self.cfg.get("huecos_gpu", 1)) - g), "cpu": max(0, int(self.cfg.get("huecos_cpu", 1)) - c)}

    def bucle_trabajo(self):
        caps_nodo = dict(self.caps)
        while True:
            try:
                espera = 20
                gpu_mientras = False
                if self.drenando:
                    with self._lock:
                        ocupado = bool(self.trabajos)
                        cpu_vivo = any(t.motor == "cpu" for t in self.trabajos.values())
                    if not ocupado:
                        self.actualizar()
                    # un trabajo de CPU (una 4K) puede tardar horas: mientras, la GPU sigue con trabajos cortos y
                    # la actualización llega igual al acabar la CPU
                    gpu_mientras = cpu_vivo
                if (gpu_mientras or not self.drenando) and getattr(self, "cfg_recibida", False) and not self.pausa \
                        and en_horario(self.cfg.get("horario")) and not self.motivo_pausa("cpu"):
                    lib = self.libres()
                    if self.motivo_pausa("nvenc"):        # el juego para la GPU; la CPU puede seguir
                        lib["gpu"] = 0
                    if gpu_mientras:
                        lib["cpu"] = 0
                    if lib["gpu"] or lib["cpu"]:
                        r = self.api("/api/nodo/pedir", {"libres": lib})
                        tr = r.get("trabajo")
                        if tr:
                            t = Trabajo(self, tr)
                            with self._lock:
                                self.trabajos[t.fid] = t
                            threading.Thread(target=t.correr, daemon=True, name=f"t{t.fid}").start()
                            espera = 2
                        else:
                            espera = 60
                            self.revisar_ffmpeg()
                with self._lock:
                    despierto(bool(self.trabajos))
                time.sleep(espera)
                if caps_nodo != self.caps:
                    caps_nodo = dict(self.caps)
            except Rechazado:
                time.sleep(15)
            except Exception as e:
                log(f"pedir: {e}")
                time.sleep(30)

    # ── rutas
    def local(self, ruta_srv):
        for par in self.cfg.get("rutas") or []:
            if len(par) == 2 and par[0] and ruta_srv.startswith(par[0].rstrip("/") + "/"):
                r = par[1].rstrip("/\\") + ruta_srv[len(par[0].rstrip("/")):]
                return r.replace("/", os.sep) if ES_WINDOWS else r
        return ruta_srv


def despierto(si):
    """Windows: que el equipo no se suspenda mientras convierte (la pantalla sí puede apagarse). Mismo hilo siempre."""
    if not ES_WINDOWS:
        return
    try:
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | (0x00000001 if si else 0))   # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
    except Exception as e:
        log(f"no suspender: {e}")


def ultima_ffmpeg_windows():
    """(versión, url) de la última compilación estable de BtbN para Windows (GPL, estática), o None."""
    import urllib.request
    q = urllib.request.Request("https://api.github.com/repos/BtbN/FFmpeg-Builds/releases/latest",
                               headers={"User-Agent": "Forjarr", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(q, timeout=30) as r:
        assets = json.load(r).get("assets") or []
    mejores = []
    for a in assets:
        m = re.match(r"ffmpeg-n(\d+(?:\.\d+)+)-latest-win64-gpl-[\d.]+\.zip$", a.get("name") or "")
        if m:
            v = tuple(int(x) for x in m.group(1).split("."))
            mejores.append(((v + (0, 0))[:3], a.get("browser_download_url")))
    return max(mejores) if mejores else None


def bajar_ffmpeg_windows(url, destino):
    """Descarga el zip y deja ffmpeg.exe y ffprobe.exe en destino (se escribe aparte y se mueve al final: nunca a medias)."""
    import tempfile
    import urllib.request
    import zipfile
    tmp = tempfile.mkdtemp(prefix="forjarr-ff-")
    try:
        z = os.path.join(tmp, "ff.zip")
        urllib.request.urlretrieve(url, z)
        parcial = destino + ".bajando"
        shutil.rmtree(parcial, ignore_errors=True)
        os.makedirs(parcial)
        with zipfile.ZipFile(z) as zf:
            for n in zf.namelist():
                if n.endswith(("/bin/ffmpeg.exe", "/bin/ffprobe.exe")):
                    with zf.open(n) as a, open(os.path.join(parcial, os.path.basename(n)), "wb") as b:
                        shutil.copyfileobj(a, b)
        if not os.path.isfile(os.path.join(parcial, "ffmpeg.exe")):
            raise RuntimeError("el zip no trae ffmpeg.exe")
        shutil.rmtree(destino, ignore_errors=True)
        os.replace(parcial, destino)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def limpiar_ffmpegs(en_uso):
    """Guarda como mucho dos ffmpeg descargados: el que se usa y el más nuevo. El del sistema no se toca."""
    d = encoders.carpeta_ffmpegs()
    if not os.path.isdir(d):
        return
    dirs = sorted((os.path.join(d, x) for x in os.listdir(d) if not x.endswith(".bajando")),
                  key=lambda x: encoders.version_ffmpeg("version " + os.path.basename(x)), reverse=True)
    quedan = {os.path.normcase(x) for x in dirs[:1]} | ({os.path.normcase(en_uso)} if en_uso else set())
    for x in dirs:
        if os.path.normcase(x) not in quedan:
            shutil.rmtree(x, ignore_errors=True)


def escribible(carpeta):
    """Prueba de verdad (os.access miente en carpetas de red SMB): si no se puede escribir, se convierte aparte y se sube."""
    f = os.path.join(carpeta, f".forjarr-w{uuid.uuid4().hex[:8]}")
    try:
        with open(f, "wb"):
            pass
        os.remove(f)
        return True
    except OSError:
        return False


class Cancelado(Exception):
    pass


class Trabajo:
    def __init__(self, nodo, d):
        self.n = nodo
        self.d = d
        self.fid = int(d["fid"])
        self.motor = d["motor"]
        self.pct, self.fps, self.fase, self.pausado = 0.0, 0.0, "empezando", ""
        self.t0 = time.time()
        self.proc = None
        self._cancel = False

    def vivo(self):
        return {"fid": self.fid, "pct": round(self.pct, 1), "fps": round(self.fps, 1), "fase": self.fase, "pausado": self.pausado,
                "motor": self.motor, "seg": int(time.time() - self.t0)}

    def cancelar(self):
        self._cancel = True
        if self.proc and self.proc.poll() is None:
            try:
                self._seguir()
                self.proc.kill()
            except Exception:
                pass  # mejor esfuerzo: si no se puede, se sigue sin ello

    def _congelar(self):
        if ES_WINDOWS:
            psutil.Process(self.proc.pid).suspend()
        else:
            os.kill(self.proc.pid, signal.SIGSTOP)

    def _seguir(self):
        if ES_WINDOWS:
            if psutil:
                psutil.Process(self.proc.pid).resume()
        else:
            os.kill(self.proc.pid, signal.SIGCONT)

    def _ceder_ya(self, motivo, desde):
        """¿Pasar el trabajo congelado a otro equipo? Tras «ceder_max_min» minutos (0 = nunca). Con la pausa general no:
        nadie más lo cogería."""
        tope = float(self.n.cfg.get("ceder_max_min", 30) or 0)
        return bool(tope) and bool(motivo) and motivo != "pausa general" and time.time() - desde > tope * 60

    def _puede_congelar(self):
        # en Windows, congelar AMF deja la GPU colgada: se corta y se repite luego
        return not ES_WINDOWS or (psutil is not None and self.motor == "cpu")

    def _avance_prueba(self, x):
        """Cada tanda de muestras va de 0 a 100 %: con la calidad a medida puede haber varias seguidas."""
        self.pct = round(x * 100, 1)

    def resultado(self, **kw):
        if self._cancel and kw.get("estado") != "hecho":
            # El servidor ya lo devolvió a la cola (reinicio, desconexión): matar ffmpeg no es un fallo
            # del archivo ni de la GPU, así que no se informa nada.
            log(f"[{self.fid}] cancelado por el servidor; no cuenta como fallo")
            return None
        kw["fid"] = self.fid
        kw.setdefault("extras", [x.get("id") for x in (self.d.get("perfil") or {}).get("extras") or [] if isinstance(x, dict) and x.get("on", True)])
        for i in range(10):
            try:
                return self.n.api("/api/nodo/resultado", kw, timeout=120)
            except Exception as e:
                log(f"resultado {self.fid}: {e}")
                time.sleep(15 * (i + 1))

    def correr(self):
        try:
            self._correr()
        except Cancelado:
            log(f"[{self.fid}] cancelado")
        except Exception as e:
            traceback.print_exc()
            self.resultado(estado="fallo", motivo=f"{self.motor}: {e}"[:500])
        finally:
            for f in [getattr(self, "tmp_src", None), getattr(self, "tmp_out", None), getattr(self, "prog", None),
                      getattr(self, "tmp_lista", None)] + (getattr(self, "tmp_portadas", None) or []):
                if f and os.path.exists(f):
                    with contextlib.suppress(OSError):  # mejor esfuerzo: si no se puede, se sigue sin ello
                        os.remove(f)
            with self.n._lock:
                self.n.trabajos.pop(self.fid, None)

    def _descargar(self):
        destino = os.path.join(encoders.tmpdir(), f"src-{self.fid}{os.path.splitext(self.d['ruta'])[1]}")
        self.tmp_src = destino
        hecho = os.path.getsize(destino) if os.path.exists(destino) else 0
        self.fase = "descargando"
        vacias = 0
        while hecho < self.d["size"]:
            rq = urllib.request.Request(f"{self.n.servidor}/api/nodo/fuente/{self.fid}", headers=dict(self.n._cab(), Range=f"bytes={hecho}-"))
            with urllib.request.urlopen(rq, timeout=120) as r:
                if hecho and r.status != 206:      # no respeta Range (proxy…): se empieza de cero, no se pega detrás
                    hecho = 0
                antes = hecho
                f = open(destino, "ab" if hecho else "wb")
                with f:
                    hecho = self._copiar(r, f, hecho)
            vacias = vacias + 1 if hecho == antes else 0
            if vacias >= 3:                         # el servidor ya no da más: mejor fallar que pedir sin fin
                raise RuntimeError(f"descarga incompleta: {hecho} de {self.d['size']} bytes")
        return destino

    def _copiar(self, r, f, hecho):
        while True:
            if self._cancel:
                raise Cancelado()
            b = r.read(4 << 20)
            if not b:
                return hecho
            f.write(b)
            hecho += len(b)
            self.pct = hecho / max(self.d["size"], 1) * 100

    def _subir(self, f):
        self.fase = "subiendo"
        u = urllib.parse.urlparse(self.n.servidor)
        tam = os.path.getsize(f)
        if u.scheme == "https":           # nodos por dirección pública o proxy: antes iba en claro al puerto 80 y fallaba
            c = http.client.HTTPSConnection(u.hostname, u.port or 443, timeout=600)
        else:
            c = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=600)
        c.putrequest("PUT", f"/api/nodo/entregar/{self.fid}")
        for k, v in self.n._cab().items():
            if k != "Content-Type":
                c.putheader(k, v)
        c.putheader("Content-Type", "application/octet-stream")
        c.putheader("Content-Length", str(tam))
        c.endheaders()
        env = 0
        with open(f, "rb") as fh:
            while True:
                b = fh.read(4 << 20)
                if not b:
                    break
                c.send(b)
                env += len(b)
                self.pct = env / max(tam, 1) * 100
        r = c.getresponse()
        cuerpo = r.read()
        if r.status != 200:
            raise RuntimeError(f"subida: {r.status} {cuerpo[:200]!r}")

    def _ejecutar(self, cmd, kw, out, dur, total_fr, a_ritmo=None):
        """Corre ffmpeg vigilando: progreso, pausa (congelar o devolver), cancelación, cuelgue y, si se da, a_ritmo(escrito, pct)
        que puede cortar la conversión con un veredicto. Devuelve (código de salida, últimas líneas de error)."""
        self.pct = 0
        self.proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, errors="replace", **kw)
        err_buf = []
        threading.Thread(target=lambda: err_buf.extend(self.proc.stderr.read().splitlines()[-30:]), daemon=True).start()
        congelado, ult, quieto, desde = False, -1, 0, 0.0
        while True:
            try:
                self.proc.wait(timeout=10)
                break
            except subprocess.TimeoutExpired:
                pass  # mejor esfuerzo: si no se puede, se sigue sin ello
            if self._cancel:
                self.proc.kill()            # cancelar() pudo llegar antes de que existiera el proceso
                self.proc.wait()
                if os.path.exists(out):     # con salida directa es el .part junto al original: nadie lo recogería
                    os.remove(out)
                raise Cancelado()
            motivo = self.n.motivo_pausa(self.motor) or ("pausa general" if self.n.pausa else None)
            if motivo and not congelado:
                if self._puede_congelar():
                    self._congelar()
                    congelado, desde = True, time.time()
                    self.pausado = motivo
                else:
                    self.proc.kill()
                    self.proc.wait()
                    self.resultado(estado="devolver", motivo=f"cortado: {motivo}")
                    raise Cancelado()
            elif not motivo and congelado:
                self._seguir()
                congelado = False
                self.pausado = ""
            seg, fps, fr = encoders.leer_progreso(self.prog)
            self.pct = min(max(seg / max(dur, 1), fr / max(total_fr, 1)) * 100, 100)
            self.fps = fps
            if congelado:
                quieto = 0
                if self._ceder_ya(motivo, desde):
                    # lleva demasiado congelado (gente viendo, un juego…): que lo haga otro equipo libre
                    self.proc.kill()
                    self.proc.wait()
                    if os.path.exists(out):
                        os.remove(out)
                    self.resultado(estado="devolver", motivo=f"cedido a otro equipo: {motivo}")
                    raise Cancelado()
                continue
            tam = os.path.getsize(out) if os.path.exists(out) else 0
            v = a_ritmo(tam, self.pct) if a_ritmo else None
            if v:
                self.proc.kill()
                self.proc.wait()
                if os.path.exists(out):
                    os.remove(out)
                self.resultado(**v)
                raise Cancelado()
            quieto = quieto + 1 if tam == ult else 0
            ult = tam
            if quieto >= 90:
                self.proc.kill()
                raise RuntimeError("ffmpeg colgado (15 min sin avanzar)")
        time.sleep(0.3)
        return self.proc.returncode, " | ".join(err_buf)[-400:]

    def _correr(self):
        d, prf, motor = self.d, self.d["perfil"], self.motor
        src = self.n.local(d["ruta"])
        if not os.path.isfile(src):
            src = self._descargar()
        parte_local = self.n.local(d["parte"])
        directo = bool(self.n.cfg.get("salida_directa", True)) and os.path.isdir(os.path.dirname(parte_local)) \
            and escribible(os.path.dirname(parte_local)) and src == self.n.local(d["ruta"])
        ext = "." + (prf.get("contenedor") or "mkv")
        out = parte_local if directo else os.path.join(encoders.tmpdir(), f"out-{self.fid}{ext}")
        if not directo:
            self.tmp_out = out
        self.prog = os.path.join(encoders.tmpdir(), f"{self.fid}.prog")
        p = encoders.probe(src)
        fi = encoders.resumen(p, d["size"])
        trozo, unir = d.get("trozo"), d.get("unir")
        if fi.get("dv") and d["codec"] == "av1" and motor != "cpu" and encoders.conserva_dv(prf):
            raise RuntimeError("Dolby Vision en AV1: solo SVT-AV1 (CPU) lo conserva")     # a_cpu_si_falla lo repite en CPU
        if encoders.paso_activo(prf, "recortar") and "_recorte" not in prf and not trozo and not unir:
            self.fase = "bandas"           # una vez por archivo: los trozos reciben el mismo recorte con el perfil
            prf["_recorte"] = encoders.detectar_bandas(src, fi["dur"], fi.get("width"), fi.get("height"))
            log(f"[{self.fid}] bandas negras: {prf['_recorte'] or 'no hay'}")
        if (prf.get("contenedor") or "mkv") == "mkv" and not trozo:
            p["_portadas"] = encoders.sacar_portadas(src, p, encoders.tmpdir(), prefijo=f"{self.fid}-")
            self.tmp_portadas = [x["ruta"] for x in p["_portadas"]]
        lista = None
        if unir:                # los trozos convertidos por el equipo se juntan con el audio y subtítulos del original
            lista = os.path.join(encoders.tmpdir(), f"unir-{self.fid}.txt")
            self.tmp_lista = lista
            carpeta = self.n.local(unir["dir"])
            with open(lista, "w", encoding="utf-8") as fl:
                for k in range(int(unir["n"])):
                    fl.write("file '" + os.path.join(carpeta, f"o{k:03d}.mkv").replace("\\", "/").replace("'", "'\\''") + "'\n")
        # prueba previa con muestras: si no va a compensar o no llega a la calidad, se decide ya y no tras horas
        if prf.get("prueba", True) and not trozo and not unir:
            self.fase, self.pct = "probando", 0.0
            medir = bool(prf.get("vmaf", True) and prf.get("codec") not in veredicto.SIN_AHORRO and self.n.caps.get("vmaf"))
            try:
                est, qm = encoders.prueba(src, p, d["size"], d["codec"], motor, prf,
                                          os.path.join(encoders.tmpdir(), f"prueba-{self.fid}"), medir=medir,
                                          avance=self._avance_prueba,
                                          prefijo=None if ES_WINDOWS or not self.n.cfg.get("prioridad_baja", True) else ["nice", "-n", "15"])
            except Exception as e:          # si la prueba falla, se convierte como siempre: las comprobaciones finales siguen
                est, qm = None, None
                log(f"[{self.fid}] prueba: {e}")
            minimo = veredicto.minimo(prf, motor)
            # calidad a medida: si las muestras sobran de calidad, se prueba a comprimir más mientras siga por encima
            # del mínimo con margen (la estimación tiene ±2). Cada archivo acaba en lo más pequeño que aún se ve bien.
            if prf.get("calidad_auto", True) and qm is not None and minimo:
                base = dict(encoders.CALIDAD.get(d["codec"], {}), **(prf.get("calidad") or {}))
                paso = 0
                while qm - minimo >= 4 and paso < 9:
                    if self._cancel:            # cancelado mientras probaba: no se sigue probando
                        raise Cancelado()
                    paso += 3
                    p2 = dict(prf, calidad={m: int(v) + paso for m, v in base.items()})
                    try:
                        e2, q2 = encoders.prueba(src, p, d["size"], d["codec"], motor, p2,
                                                 os.path.join(encoders.tmpdir(), f"prueba-{self.fid}"), medir=True,
                                                 avance=self._avance_prueba)
                    except Exception as e:
                        log(f"[{self.fid}] calidad a medida: {e}")
                        break
                    if q2 is None or q2 < minimo + 2:
                        break
                    prf, est, qm = p2, e2, q2
                    log(f"[{self.fid}] calidad a medida: +{paso} → ~{est:.0%} del original, VMAF {qm:.1f}")
            # y al revés: si no llega al mínimo, más calidad (de 3 en 3, hasta 9) mientras siga compensando en tamaño
            if prf.get("calidad_auto", True) and minimo and veredicto.subir_calidad(qm, minimo):
                base = dict(encoders.CALIDAD.get(d["codec"], {}), **(prf.get("calidad") or {}))
                paso = 0
                while paso > -9 and qm is not None and qm < minimo:
                    if self._cancel:
                        raise Cancelado()
                    paso -= 3
                    p2 = dict(prf, calidad={m: max(1, int(v) + paso) for m, v in base.items()})
                    try:
                        e2, q2 = encoders.prueba(src, p, d["size"], d["codec"], motor, p2,
                                                 os.path.join(encoders.tmpdir(), f"prueba-{self.fid}"), medir=True,
                                                 avance=self._avance_prueba)
                    except Exception as e:
                        log(f"[{self.fid}] calidad a medida: {e}")
                        break
                    if q2 is None:
                        break
                    prf, est, qm = p2, e2, q2
                    log(f"[{self.fid}] calidad a medida: {paso} → ~{est:.0%} del original, VMAF {qm:.1f}")
            if self._cancel:
                raise Cancelado()
            v = veredicto.tras_prueba(prf, motor, est, qm)
            if v:
                return self.resultado(**v)
        if d.get("equipo") and not trozo and not unir:     # hay más equipos con este motor: el servidor lo reparte en trozos
            log(f"[{self.fid}] largo: se reparte en trozos entre los equipos")
            return self.resultado(estado="trocear", perfil=prf, motor=motor, codec=d["codec"])
        if not trozo and not unir and fi.get("audios") and encoders.desintercalado(src, fi["dur"]) > encoders.INTERCALADO_MB:
            p["_desintercalado"] = True
            log(f"[{self.fid}] el original tiene el audio en bloque: se intercala al convertir")
        cmd, n_subs, n_audios = encoders.comando(src, out, p, d["codec"], motor, prf, self.prog, solo_video=bool(trozo), unir=lista)
        # el muxer elige formato por la extensión: .part no la tiene
        cmd.insert(-1, "-f")
        cmd.insert(-1, {".mp4": "mp4", ".mov": "mov", ".ts": "mpegts"}.get(ext, "matroska"))
        baja = self.n.cfg.get("prioridad_baja", True)
        kw = {}
        if baja:
            if ES_WINDOWS:
                kw["creationflags"] = 0x00004000          # BELOW_NORMAL_PRIORITY_CLASS
            else:
                cmd = ["nice", "-n", "19" if motor == "cpu" else "10"] + cmd
        log(f"[{self.fid}] {motor} → " + (f"trozo {trozo['n'] + 1}/{trozo['total']} de {trozo['fid']}" if trozo else
                                           f"uniendo {unir['n']} trozos" if unir else os.path.basename(d['ruta'])))
        self.fase = "uniendo" if unir else "convirtiendo"
        t_ini = time.time()
        a_ritmo = None if trozo or unir else (lambda escrito, pct: veredicto.a_ritmo(prf, motor, d["size"], escrito, pct,
                                                                                    int(time.time() - t_ini)))
        rc, err = self._ejecutar(cmd, kw, out, fi["dur"], encoders.fotogramas_estimados(p, fi["dur"]), a_ritmo)
        if rc:
            if os.path.exists(out):
                os.remove(out)
            v = veredicto.tras_fallo(prf, motor, err)
            if v:
                return self.resultado(**v)
            raise RuntimeError(f"ffmpeg: {err}")
        seg = int(time.time() - t_ini)
        if not trozo:           # pasos sobre el archivo ya convertido (HDR10+…); si fallan, el original se queda
            from . import pasos
            for x, fn in pasos.activos(prf, "tras"):
                self.fase = "retocando"
                try:
                    fn(x, {"perfil": prf, "src": src, "out": out, "log": lambda m: log(f"[{self.fid}] {m}")})
                except Exception:
                    if os.path.exists(out):
                        os.remove(out)
                    raise
        # ── comprobaciones
        self.fase = "comprobando"
        self.pct = 100
        try:
            fo = encoders.resumen(encoders.probe(out), os.path.getsize(out))
            if abs(fo["dur"] - fi["dur"]) > 2:
                raise RuntimeError(f"duración distinta ({fo['dur']:.0f} s vs {fi['dur']:.0f} s)")
            if fo["audios"] != n_audios or fo["subs"] != n_subs:
                raise RuntimeError(f"pistas distintas (audio {fo['audios']}/{n_audios}, subs {fo['subs']}/{n_subs})")
            bien, pb, pa = encoders.cuadran_fotogramas(src, out)
            if not bien:
                raise RuntimeError(f"fotogramas {pb} vs {pa}")
            if not trozo and fo["audios"] and encoders.desintercalado(out, fo["dur"]) > encoders.INTERCALADO_MB:
                log(f"[{self.fid}] audio sin intercalar: se remuxa la salida")      # como el «remux final» de Tdarr
                if not encoders.intercalar(out, fo["dur"]):
                    raise RuntimeError("audio sin intercalar con el vídeo (las teles Android no lo reproducen)")
            if not trozo:       # que se pueda ver: descodificar 3 trozos de 10 s (principio, mitad, final)
                ok, msg = encoders.salud(out, fo["dur"], rapido=True, solo_video=True)
                if not ok and ("rror" in msg or msg.startswith("ffmpeg")):
                    raise RuntimeError(f"no se descodifica bien: {msg[-150:]}")
        except Exception as e:
            if os.path.exists(out):
                os.remove(out)
            # un trozo o una unión no se repiten con CPU: el servidor lo rehace entero en un equipo
            v = None if (trozo or unir) else veredicto.tras_fallo(prf, motor, f"comprobación: {e}")
            if v:               # lo que sale mal con la gráfica se repite con el procesador
                return self.resultado(**v)
            raise
        nuevo = os.path.getsize(out)
        if trozo:               # las comprobaciones de calidad y tamaño se hacen al unir, sobre el archivo entero
            if not directo:
                self._subir(out)
            self.resultado(estado="trozo_ok", seg=seg, nuevo=nuevo)
            log(f"[{self.fid}] trozo {trozo['n'] + 1}/{trozo['total']} listo en {seg // 60} min")
            return None
        q = None
        if prf.get("vmaf", True) and prf.get("codec") not in veredicto.SIN_AHORRO and self.n.caps.get("vmaf"):
            self.fase = "VMAF"
            ref_f, rw, rh = encoders.ajuste_referencia(prf, fi)
            q = encoders.vmaf(src, out, fi["dur"], rw, rh, trozos=int(prf.get("vmaf_trozos") or 3), hilos=4, ref_f=ref_f)
        v = veredicto.final(prf, motor, d["size"], nuevo, q, seg)
        if v:
            os.remove(out)
            return self.resultado(**v)
        if not directo:
            self._subir(out)
        self.fase = "entregando"
        self.resultado(estado="entregado", nuevo=nuevo, vmaf=q, seg=seg, motor=motor)
        log(f"[{self.fid}] listo: {d['size'] / 1e9:.2f} → {nuevo / 1e9:.2f} GB" + (f" · VMAF {q:.1f}" if q else ""))


def main():
    n = Nodo()
    log(f"Forjarr {VERSION}+{huella()} — nodo «{n.nombre}» ({n.id})")
    n.arrancar(bloquear=True)
