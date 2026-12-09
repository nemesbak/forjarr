# Forjarr — notas para quien programa aquí (personas o IA)

Forjarr convierte bibliotecas de vídeo a HEVC/AV1 repartiendo el trabajo entre equipos (nodos). Un servidor (`server.py`)
reparte; cada nodo (`node.py`) convierte con ffmpeg y entrega. Web sin frameworks en `forjarr/web/`.

## Antes de dar algo por terminado

    python comprobar.py        # revisor (ruff), pruebas, compilación y sintaxis de la web

GitHub hace lo mismo y además arranca la imagen Docker; si algo falla, **no se publica la imagen**.
Un arreglo de un fallo lleva su prueba en `tests/` que fallaba antes del arreglo.

## Dónde va cada cosa

- **Estado de un archivo o trozo** (pendiente, en_curso, equipo…): solo en `cola.py`. Nada de `UPDATE archivos SET estado` fuera.
- **Reglas de calidad y ahorro** (VMAF mínimo, «no compensa», repetir con CPU): solo en `veredicto.py`, sin E/S.
- **Opciones de ffmpeg** (vídeo, audio): `encoders.py`.
- **Pasos del perfil** (añadir AC3, desentrelazar…): un módulo en `forjarr/pasos/` con su ficha y sus etapas (ver su `__init__.py`).
  La web los pinta sola desde `/api/pasos`. `tests/datos/comandos.json` congela los comandos: si cambias uno a propósito,
  `python -m tests.test_pasos --guardar`.
- **Textos visibles**: siempre `t("clave")` y la clave en `i18n/es.json` **y** `i18n/en.json` (una prueba lo exige).
- **Panel**: cada bloque se pinta con `bloque(id, html)`; no repintar `#vista` entero en cada actualización en directo.
- **Un archivo nuevo que necesitan los nodos** va también en `NODO_PY` (`common.py`), o los nodos no lo reciben.

## No hacer

- No tocar las bases de datos de Jellyfin/Emby ni borrar originales fuera del flujo `cambiar()` (hay papelera).
  Única excepción: `nivel.py` reescribe solo la etiqueta de level (remux idéntico comprobado con `huella`); guardar copia
  de toda la biblioteca no cabe.
- No meter datos personales, IPs, dominios ni claves: el repositorio es público.
- No añadir dependencias de Python: la imagen solo lleva la biblioteca estándar y ffmpeg.
- No silenciar errores con `except: pass` donde se pierden archivos; en conversión, ante la duda, el original se queda.
- No mezclar motores en un mismo archivo repartido en trozos (no se pueden unir).
- No reescribir lo que funciona por estilo; cambios pequeños, con su prueba.
