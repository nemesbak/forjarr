"""Plugins de Forjarr.

Un plugin es UN archivo .py (en forjarr/plugins/ o en /config/plugins/) con un diccionario PLUGIN y una o más
funciones gancho. La interfaz pinta sus opciones sola. Ver docs/plugins.md.

    PLUGIN = {
        "id": "mi_plugin", "tipo": "filtro",            # filtro | integracion | aviso | freno
        "solo_recodificar": True,                     # (filtros) no se aplica a perfiles «sin recodificar»
        "nombre": {"es": "...", "en": "..."}, "desc": {"es": "...", "en": "..."},
        "opciones": [{"k": "minimo", "tipo": "numero", "def": 2500, "label": {"es": "...", "en": "..."}}],
    }
    def filtro(ruta, info, opts): ...            -> None (seguir) o texto con el motivo para NO convertir
    def antes_de_cambiar(ctx, opts): ...         ctx = {"viejo", "nuevo", "info", "biblioteca", "datos": {}}
    def despues_de_cambiar(ctx, opts): ...
    def ocupado(opts): ...                        -> None o motivo para que los nodos que «ceden» se congelen
    def aviso(evento, texto, datos, opts): ...    evento: hecho | saltado | error | nodo | resumen

Tipos de opción: texto, numero, bool, clave (contraseña/API key), lista (separada por comas), seleccion (con "valores").
"""
import importlib.util
import os
import traceback

from ..common import AQUI, config_dir, log

GANCHOS = ("filtro", "antes_de_cambiar", "despues_de_cambiar", "ocupado", "aviso", "idioma_original")
_cache = {}


def cargar():
    """{id: módulo}. Los de /config/plugins pisan a los de serie con el mismo id."""
    out = {}
    for carpeta, origen in ((os.path.join(AQUI, "plugins"), "serie"), (os.path.join(config_dir(), "plugins"), "usuario")):
        if not os.path.isdir(carpeta):
            continue
        for f in sorted(os.listdir(carpeta)):
            if not f.endswith(".py") or f.startswith("_"):
                continue
            ruta = os.path.join(carpeta, f)
            try:
                mt = os.path.getmtime(ruta)
                c = _cache.get(ruta)
                if c and c[0] == mt:
                    m = c[1]
                else:
                    spec = importlib.util.spec_from_file_location(f"forjarr_plugin_{origen}_{f[:-3]}", ruta)
                    m = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(m)
                    _cache[ruta] = (mt, m)
                p = getattr(m, "PLUGIN", None)
                if not isinstance(p, dict) or not p.get("id"):
                    continue
                m.PLUGIN.setdefault("origen", origen)
                m.PLUGIN["ganchos"] = [g for g in GANCHOS if callable(getattr(m, g, None))]
                out[p["id"]] = m
            except Exception:
                log("plugin con error:", ruta)
                traceback.print_exc()
    return out


def opciones_por_defecto(m):
    return {o["k"]: o.get("def") for o in m.PLUGIN.get("opciones", [])}


def llamar(m, gancho, *a):
    try:
        return getattr(m, gancho)(*a)
    except Exception as e:
        log(f"plugin {m.PLUGIN['id']}.{gancho}: {e}")
        traceback.print_exc()
        return None if gancho != "filtro" else None
