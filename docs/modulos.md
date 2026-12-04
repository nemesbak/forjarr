# Módulos de pasos

Los pasos de un perfil (añadir AC3, desentrelazar…) son módulos: un archivo `.py` con sus fichas y sus funciones.
Forjarr trae tres de serie (`forjarr/pasos/audio.py`, `video.py`, `otros.py`) y cada uno se actualiza por su cuenta.

## Cómo se actualizan

1. El repositorio publica `modulos/indice.json` (versión y firma sha256 de cada módulo; lo genera
   `python herramientas/indice_modulos.py` y `comprobar.py` avisa si no está al día).
2. Cada servidor lo lee una vez al día. Si hay una versión mayor, la descarga, comprueba la firma y **la prueba aparte**
   (que cargue, que sus fichas estén bien y que genere comandos de ffmpeg). Si algo falla, no se instala.
3. Se instala en `/config/pasos` guardando la anterior. Los nodos la reciben con el resto del código.
4. Si fallan 3 conversiones seguidas que usan ese módulo, vuelve sola a la anterior y esa versión queda descartada.

`FORJARR_MODULOS=no` lo apaga; `FORJARR_MODULOS=https://…/indice.json` usa otro índice.

## Escribir uno

```python
"""Recorta las bandas negras."""
VERSION = "1.0.0"


def _recortar(x, ctx):
    return [f"crop=iw:ih-{int(x.get('px') or 140)}"]


PASOS = [{"id": "recortar", "grupo": "video", "opciones": [["px", "num", 140]], "video": _recortar}]
```

Etapas posibles y lo que reciben: ver `forjarr/pasos/__init__.py`. Tipos de opción: `sel`, `num`, `txt`, `idi` (idioma),
`fmt` (formatos de audio como botones) y `bool`. Los textos se buscan en i18n (`paso.<id>`, `paso.<id>_ayuda`,
`paso.o_<opción>`); si no existen, la web muestra el id.

Se instala desde **Plugins → Instalar módulo** con la dirección https del archivo. Cambiar un módulo = subir su `VERSION`.
