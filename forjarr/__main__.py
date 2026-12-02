"""python -m forjarr [server|node|detect|discover]  (o FORJARR_MODE=server|node)"""
import json
import os
import sys


def main():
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
