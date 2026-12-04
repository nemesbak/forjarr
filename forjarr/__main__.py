"""python -m forjarr [server|node|detect|discover]  (o FORJARR_MODE=server|node)"""
import json
import os
import signal
import sys


def _parar(*_):
    # Docker pide parar con SIGTERM; Python como proceso principal la ignora y Docker acaba matándolo a los 10 s (código 137).
    # Saliendo aquí, lo que estaba a medias vuelve a la cola al arrancar (como si el nodo se hubiera caído).
    os._exit(0)


def main():
    if hasattr(signal, "SIGTERM") and os.getpid() == 1:
        signal.signal(signal.SIGTERM, _parar)
    modo = (sys.argv[1] if len(sys.argv) > 1 else os.environ.get("FORJARR_MODE") or "server").lower()
    if modo in ("server", "servidor"):
        from .server import main as m
        m()
    elif modo in ("node", "nodo"):
        from .node import main as m
        m()
    elif modo in ("detect", "detectar"):
        from .encoders import detectar
        print(json.dumps(detectar(), indent=2, ensure_ascii=False))
    elif modo in ("discover", "buscar"):
        from .discovery import buscar
        print(json.dumps(buscar(), indent=2, ensure_ascii=False))
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()
