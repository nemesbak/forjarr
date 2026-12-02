# Plugins de Forjarr / Forjarr plugins

Un plugin es **un archivo `.py`** en `/config/plugins/` (los de serie están en `forjarr/plugins/`). Si tiene el mismo `id` que uno de serie, lo sustituye.
Se recargan solos cuando cambias el archivo.

```python
PLUGIN = {
    "id": "mi_plugin",                       # único, letras/números/_
    "tipo": "filtro",                        # filtro | integracion | aviso
    "nombre": {"es": "Mi plugin", "en": "My plugin"},
    "desc": {"es": "Qué hace", "en": "What it does"},
    "opciones": [
        {"k": "minimo", "tipo": "numero", "def": 10, "label": {"es": "Mínimo", "en": "Minimum"}},
        # tipos: texto, numero, bool, clave (se oculta), lista (texto separado por comas), seleccion (+ "valores": [[v, etiqueta], ...])
    ],
}
```

## Ganchos / Hooks

| Gancho | Cuándo | Devuelve |
|---|---|---|
| `filtro(ruta, info, opts)` | al escanear, en las bibliotecas que lo tengan marcado | `None` para seguir, o un texto con el motivo para **no** convertir |
| `antes_de_cambiar(ctx, opts)` | justo antes de poner el archivo nuevo | — (lanza una excepción para abortar: el original queda intacto) |
| `despues_de_cambiar(ctx, opts)` | con el archivo nuevo ya en su sitio | — |
| `ocupado(opts)` | cada 30 s | `None`, o un motivo para congelar los nodos que «ceden» |
| `aviso(evento, texto, datos, opts)` | en cada evento: `hecho`, `saltado`, `error`, `nodo`, `resumen`, `info`, `escaneo` | — |

`info` (en `filtro` y en `ctx["info"]`): `codec, width, height, pix, dur, kbps, hdr, dv, audios, subs, size`.

`ctx`: `{"viejo": ruta original, "nuevo": ruta nueva, "info": {...}, "biblioteca": nombre, "datos": {}}`. `datos` sirve para pasar información de `antes_de_cambiar` a `despues_de_cambiar`.

Para peticiones HTTP sin dependencias: `from forjarr.plugins._http import pedir` o `urllib.request`.

## Ejemplo: saltar lo corto

```python
PLUGIN = {"id": "sin_cortos", "tipo": "filtro", "nombre": {"es": "Sin cortos", "en": "No shorts"},
          "desc": {"es": "Salta vídeos de menos de X minutos", "en": "Skip videos shorter than X minutes"},
          "opciones": [{"k": "min", "tipo": "numero", "def": 10, "label": {"es": "Minutos", "en": "Minutes"}}]}

def filtro(ruta, info, opts):
    if info["dur"] < float(opts["min"]) * 60:
        return f"dura {info['dur'] / 60:.0f} min"
```

## Ejemplo: aviso a ntfy

```python
import urllib.request
PLUGIN = {"id": "ntfy", "tipo": "aviso", "nombre": {"es": "ntfy", "en": "ntfy"}, "desc": {"es": "Avisos a ntfy.sh", "en": "ntfy.sh alerts"},
          "opciones": [{"k": "tema", "tipo": "texto", "def": "", "label": {"es": "Tema", "en": "Topic"}}]}

def aviso(evento, texto, datos, opts):
    if opts.get("tema") and evento in ("error", "resumen"):
        urllib.request.urlopen(f"https://ntfy.sh/{opts['tema']}", data=texto.encode(), timeout=10)
```
