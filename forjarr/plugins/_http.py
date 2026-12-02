"""Ayudante HTTP para plugins (solo librería estándar)."""
import json
import urllib.parse
import urllib.request


def pedir(url, metodo="GET", datos=None, cabeceras=None, timeout=20):
    b = None
    h = dict(cabeceras or {})
    if datos is not None:
        b = json.dumps(datos).encode()
        h.setdefault("Content-Type", "application/json")
    rq = urllib.request.Request(url, data=b, method=metodo, headers=h)
    with urllib.request.urlopen(rq, timeout=timeout) as r:
        t = r.read()
    try:
        return json.loads(t) if t else None
    except ValueError:
        return t.decode(errors="replace")


def q(s):
    return urllib.parse.quote(str(s), safe="")
