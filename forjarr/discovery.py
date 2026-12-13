"""Descubrimiento en la red local.

El servidor escucha UDP en el puerto 8109. Un nodo sin servidor configurado manda «FORJARR?» por broadcast y el
servidor le contesta con su nombre y su puerto HTTP. La IP sale del propio paquete de respuesta.
Requisito: el contenedor del servidor en red «host» (los broadcast no atraviesan el NAT de Docker).
"""
import contextlib
import json
import socket
import threading

from .common import DISCOVERY_PORT, HTTP_PORT, VERSION, log

PREGUNTA = b"FORJARR?"


def anunciar(nombre_fn):
    """Hilo del servidor: responde a quien pregunte."""
    def bucle():
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("0.0.0.0", DISCOVERY_PORT))
        except OSError as e:
            log(f"descubrimiento: no puedo escuchar UDP {DISCOVERY_PORT}: {e}")
            return
        log(f"descubrimiento: escuchando UDP {DISCOVERY_PORT}")
        while True:
            try:
                d, quien = s.recvfrom(512)
                if d.strip() == PREGUNTA:
                    r = {"forjarr": VERSION, "nombre": nombre_fn(), "puerto": HTTP_PORT}
                    s.sendto(json.dumps(r).encode(), quien)
            except Exception as e:
                log(f"descubrimiento: {e}")
    threading.Thread(target=bucle, daemon=True, name="anuncio").start()


def _broadcasts():
    out = {"255.255.255.255"}
    try:      # además el broadcast /24 de cada IP local (Windows solo usa la interfaz principal con 255.255.255.255)
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if not ip.startswith("127."):
                out.add(ip.rsplit(".", 1)[0] + ".255")
    except OSError:
        pass  # mejor esfuerzo: si no se puede, se sigue sin ello
    return out


def buscar(espera=3.0):
    """Lista de servidores que contestan: [{"url", "nombre", "forjarr"}]."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    s.settimeout(espera)
    for b in _broadcasts():
        with contextlib.suppress(OSError):  # mejor esfuerzo: si no se puede, se sigue sin ello
            s.sendto(PREGUNTA, (b, DISCOVERY_PORT))
    vistos = {}
    try:
        while True:
            d, (ip, _) = s.recvfrom(1024)
            try:
                r = json.loads(d)
                vistos[ip] = {"url": f"http://{ip}:{r.get('puerto', HTTP_PORT)}", "nombre": r.get("nombre"),
                              "forjarr": r.get("forjarr")}
            except ValueError:
                pass  # mejor esfuerzo: si no se puede, se sigue sin ello
    except TimeoutError:
        pass
    finally:
        s.close()
    return list(vistos.values())
