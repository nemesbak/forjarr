<p align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/logo-oscuro.png"><img src="docs/logo-claro.png" width="420" alt="Forjarr"></picture></p>
<h1 align="center">Forjarr</h1>
<p align="center"><a href="https://github.com/nemesbak/forjarr/actions/workflows/pruebas.yml"><img src="https://github.com/nemesbak/forjarr/actions/workflows/pruebas.yml/badge.svg" alt="Pruebas"></a> <a href="https://github.com/nemesbak/forjarr/actions/workflows/codeql.yml"><img src="https://github.com/nemesbak/forjarr/actions/workflows/codeql.yml/badge.svg" alt="CodeQL"></a></p>
<p align="center">
Reduce tu biblioteca a HEVC o AV1 con todos los equipos que tengas,<br>
sin cambiar nunca un archivo por otro que haya salido peor.
</p>
<p align="center">
<a href="https://nemesbak.github.io/forjarr/"><b>▶ Ver la demo</b></a> ·
<a href="README.md">Read in English</a> ·
<a href="#instalación-rápida">Instalación rápida</a> ·
<a href="#docker-compose">Docker Compose</a> ·
<a href="#nodos">Nodos</a> ·
<a href="docs/plugins.md">Plugins</a>
</p>

<p align="center"><img src="docs/panel.jpg" width="900" alt="Panel de Forjarr"></p>

## Qué es

Forjarr vigila las carpetas de tu biblioteca, encuentra los vídeos que siguen en H.264 (o en lo que tú elijas), los convierte con el hardware que tengas a mano y cambia el original por la versión más pequeña solo si pasa todas las comprobaciones.

Empezó como unos scripts para convertir una biblioteca casera de decenas de terabytes. Tras unos meses descubriendo a base de golpes lo que puede salir mal (conversiones por GPU que se ven peor de lo que miden, archivos que crecen en vez de encoger, Radarr «mejorando» una película convertida para volver a bajarla en H.264), todo eso acabó convertido en una aplicación de verdad.

Es gratis y con licencia GPL. Sin versión de pago, sin límite de nodos y sin tope de tamaño de archivo.

## ¿Por qué no Tdarr, Unmanic o FileFlows?

Los tres son buenos proyectos. Forjarr existe porque:

- **Tdarr** v2 es de código cerrado, y los nodos que no ven tus carpetas son de pago (la versión gratuita los limita a 10 MB por archivo).
- **Unmanic** es libre, pero trabaja en una sola máquina.
- **FileFlows** es freemium.

Además, Forjarr es exigente con la calidad. La mayoría de herramientas convierten y cruzan los dedos; Forjarr mide y, si hay dudas, se queda con el original.

| | Forjarr | Tdarr | Unmanic | FileFlows |
|---|---|---|---|---|
| Código abierto | ✅ GPL-3.0 | ❌ | ✅ | ❌ |
| Varios equipos | ✅ gratis, sin límite | ✅ | ❌ | ✅ (de pago) |
| Equipos sin carpetas compartidas | ✅ sin límite de tamaño | de pago | — | ✅ |
| VMAF antes de sustituir | ✅ el peor de 3 trozos | plugin | ❌ | plugin |
| O convertir siempre, sin medir (solo espacio) | ✅ objetivo «Espacio» | ✅ | ✅ | ✅ |
| Repetir con CPU si la GPU no da la calidad | ✅ | ❌ | ❌ | ❌ |
| Se aparta si alguien ve algo o juega | ✅ | ❌ | ❌ | ❌ |
| Sonarr/Radarr: reescaneo y renombrado | ✅ | plugin | plugin | ✅ |
| No toca lo que sigue sembrando | ✅ mira los enlaces duros | ❌ | ❌ | ❌ |
| Reparte un archivo grande entre varios equipos | ✅ | ❌ | ❌ | ❌ |
| Códecs profesionales (ProRes, DNxHR, FFV1) | ✅ | plugin | plugin | ✅ |
| Cada paso explicado en palabras, sin diagramas de flujo | ✅ | ❌ | ✅ | ❌ |

## Qué hace

- **Los nodos encuentran el servidor solos.** Arranca un nodo en cualquier equipo de tu red y aparecerá en la interfaz esperando a que lo aceptes. Si no ve tus carpetas, descarga el archivo y sube el resultado, sin límite de tamaño.
- **Comprueba la calidad con VMAF.** Mide tres fragmentos y se queda con el peor. Si la conversión por GPU no llega, se repite en CPU; si tampoco llega, se conserva el original.
- **No rompe archivos.** Antes de sustituir nada compara la duración, los fotogramas y todas las pistas de audio y subtítulos. Los originales pueden ir a una papelera en vez de borrarse.
- **Abandona a tiempo.** Si un trabajo va camino de dar un archivo más grande, lo corta al 15 % en vez de gastar una hora de GPU.
- **Funciona con cualquier hardware.** NVIDIA NVENC, AMD AMF, Intel Quick Sync, VAAPI, x265, SVT-AV1 y x264. Cada nodo hace una conversión de prueba para saber qué le funciona de verdad.
- **No molesta.** Se pausa mientras alguien ve algo transcodificado en Emby, Jellyfin o Plex, o mientras juegas. Cada nodo puede tener su horario.
- **Se lleva bien con Sonarr y Radarr.** Tras cada cambio les pide un reescaneo y conserva el grupo y los indexer flags, para que Radarr no vuelva a bajar la versión H.264 como si fuera una mejora.
- **Respeta lo que siembra.** Los archivos que siguen enlazados a un torrent se dejan en paz hasta que el torrent desaparece: ni ratio ni tracker se resienten.
- **Reparte los archivos grandes.** Una película 4K larga se corta en trozos que convierten varios equipos a la vez y luego se unen sin pérdida.
- **Sencillo, pero llega hasta el final.** HEVC, AV1, H.264, VP9, ProRes, DNxHR, FFV1 y MPEG-2; MKV, MP4, MOV, WebM y TS; cualquier resolución, también a medida, agrandar, calidad constante o bitrate fijo, fotogramas fijos y encajar la proporción (con bandas o recortando).
- **Recetas de audio.** Con un clic: AC3 5.1 en castellano sacado de la mejor pista, una copia E-AC3 si solo hay DTS/TrueHD, una pista estéreo para móviles o quedarse con la mejor pista de cada idioma. Lo demás, por defecto, no se toca.
- **Se explica solo.** Cada perfil muestra una frase en directo con lo que va a hacer, y los errores de ffmpeg salen en la cola como un motivo corto y legible.
- **Ampliable.** Un plugin es un solo archivo `.py`, y su pantalla de ajustes se genera sola.
- **En castellano y en inglés**, con selector en la barra superior. Una instalación nueva se abre en el idioma del navegador. Mira [Traducciones](#traducciones) para añadir el tuyo.

## Instalación rápida

```bash
docker run -d --name forjarr --network host --restart unless-stopped \
  --runtime=nvidia -e NVIDIA_VISIBLE_DEVICES=all \
  -e FORJARR_LANG=es \
  -v /ruta/a/appdata/forjarr:/config \
  -v /ruta/a/media:/ruta/a/media \
  ghcr.io/nemesbak/forjarr:latest
```

1. Abre `http://TU-IP:8108`.
2. Ve a **Bibliotecas**, pulsa **Añadir biblioteca** y elige la carpeta y un perfil.
3. Listo. El propio servidor también convierte, así que los nodos son opcionales.

Hace falta la red del host para que los nodos encuentren el servidor por el puerto UDP 8109. Sin tarjeta NVIDIA, quita `--runtime=nvidia`; con Intel o AMD en Linux, añade `--device /dev/dri`.

`latest` es siempre la última versión publicada (ver [CHANGELOG](CHANGELOG.md)). Si quieres probar lo último antes de que salga, usa `develop`; también puedes fijar una versión, por ejemplo `1.2.0`.

## Docker Compose

```yaml
services:
  forjarr:
    image: ghcr.io/nemesbak/forjarr:latest
    container_name: forjarr
    network_mode: host
    restart: unless-stopped
    runtime: nvidia                  # quítalo si no tienes NVIDIA
    environment:
      - FORJARR_MODE=server
      - FORJARR_LANG=es
      - TZ=Europe/Madrid
      - NVIDIA_VISIBLE_DEVICES=all
    # devices:
    #   - /dev/dri:/dev/dri          # Intel Quick Sync / AMD VAAPI
    volumes:
      - ./config:/config
      - /ruta/a/media:/ruta/a/media
```

En [`docker-compose.yml`](docker-compose.yml) hay un ejemplo completo con un nodo.

## Unraid

Copia [`unraid/forjarr.xml`](unraid/forjarr.xml) para el servidor, o [`unraid/forjarr-node.xml`](unraid/forjarr-node.xml) para un nodo, en `/boot/config/plugins/dockerMan/templates-user/` y añádelo desde **Docker → Add Container**. Pronto estará en Community Applications.

Con tarjetas NVIDIA, instala el plugin *Nvidia Driver*; la plantilla ya lleva `--runtime=nvidia`.

## Nodos

| Dónde | Cómo |
|---|---|
| Linux / Unraid | La misma imagen con `FORJARR_MODE=node` |
| Windows | Una línea en PowerShell, abajo |

En Windows, pega esto en PowerShell. Se abre un pequeño menú: instala Python y ffmpeg si faltan, descarga Forjarr y deja el nodo arrancando solo al iniciar sesión.

```powershell
irm https://raw.githubusercontent.com/nemesbak/forjarr/main/forjarr/web/nodo.ps1 | iex
```

Si el nodo no encuentra el servidor por sí solo (VPN, otra subred), usa la copia que reparte tu propio servidor, que ya lleva su dirección: `irm http://TU-IP:8108/nodo.ps1 | iex`. La misma línea está en la pantalla **Nodos** con un botón de copiar.

<p align="center"><img src="docs/nodos.jpg" width="900" alt="Pantalla de nodos"></p>

Una vez aceptado, cada nodo se configura desde la interfaz:

- cuántos trabajos hace a la vez en GPU y en CPU
- qué motores puede usar
- cuándo trabaja, por ejemplo `01:00-08:00`
- qué programas lo pausan, por ejemplo `eldenring.exe`
- equivalencias de rutas y qué bibliotecas atiende

Si el nodo ve tus carpetas, añade una equivalencia como `/mnt/user => Z:/` y escribirá directamente en la biblioteca. Si no, descarga el original y sube el resultado por HTTP.

## Perfiles

Vienen tres perfiles listos, ajustados con VMAF sobre una biblioteca real en 1080p:

| Perfil | Ajustes |
|---|---|
| **HEVC 10 bits** | NVENC CQ 28 · AMF QP 23 · QSV 24 · x265 CRF 21 · VMAF de al menos 90 en GPU y 87 en CPU |
| **AV1 máximo ahorro** | GPU con AV1 (RTX 40, RX 7000, Arc) o SVT-AV1 |
| **HEVC rápido (solo GPU)** | Sin comprobar VMAF |

El editor tiene cinco pasos: **Formato**, **Calidad**, **Audio y subtítulos**, **Cuándo se usa** y **Más opciones**. A la izquierda, un resumen te dice en palabras qué hará el perfil mientras lo editas.

<p align="center"><img src="docs/perfil-calidad.jpg" width="900" alt="Editor de perfiles: calidad y motores"></p>

- **Formato:** códec (HEVC, AV1, H.264, VP9, ProRes, DNxHR, FFV1, MPEG-2) y su variante, contenedor (MKV, MP4, MOV, WebM, TS), 8 o 10 bits, resolución (igual, 4K, 1440p, 1080p, 720p, 480p o a medida) y agrandar.
- **Calidad:** calidad constante o bitrate fijo; orden de los motores y una barra por motor; VMAF mínimo y tamaño máximo aceptable.
- **Audio y subtítulos:** idiomas que se quedan, qué hacer con el resto de audios (tal cual, núcleo DTS, E-AC3, AC3, AAC, Opus, FLAC, MP3, con canales y kbps) y una lista de pasos o recetas listas para usar:

<p align="center"><img src="docs/perfil-pasos.jpg" width="900" alt="Recetas y pasos"></p>

- **Cuándo se usa:** antigüedad mínima, tamaño, resolución, códecs, carpetas a excluir, no tocar lo que sigue sembrando.
- **Pasos de vídeo:** desentrelazar, quitar bandas negras, HDR → SDR, fotogramas fijos, encajar la proporción y más.

## Cola

Todos los archivos que Forjarr conoce, con su estado, resultado, VMAF y el motor que lo hizo. Reintentar, priorizar, forzar CPU o ignorar en bloque.

<p align="center"><img src="docs/cola.jpg" width="900" alt="Cola"></p>

## Plugins

Incluidos:

- **Filtros:** bitrate, resolución, carpetas, HDR y Dolby Vision
- **Integraciones:** Sonarr y Radarr, Emby, Jellyfin y Plex
- **Avisos:** Telegram, Discord y webhooks

Para crear uno propio, deja un archivo `.py` en `/config/plugins/`. Los detalles están en [docs/plugins.md](docs/plugins.md).

```python
PLUGIN = {"id": "sin_cortos", "tipo": "filtro",
          "nombre": {"es": "Sin cortos", "en": "No shorts"},
          "opciones": [{"k": "min", "tipo": "numero", "def": 10, "label": {"es": "Minutos", "en": "Minutes"}}]}

def filtro(path, info, opts):
    if info["dur"] < opts["min"] * 60:
        return "demasiado corto"
```

## Variables de entorno

| Variable | Por defecto | |
|---|---|---|
| `FORJARR_MODE` | `server` | `server` o `node` |
| `FORJARR_PORT` | `8108` | Puerto de la web y la API |
| `FORJARR_DISCOVERY_PORT` | `8109` | Puerto UDP del descubrimiento |
| `FORJARR_SERVER` | | Nodos: URL fija del servidor, sin descubrimiento |
| `FORJARR_NODE_NAME` | nombre del equipo | Nodos: nombre que se ve en la interfaz |
| `FORJARR_LANG` | `es` | `es` o `en` |
| `FORJARR_TMP` | `/tmp/forjarr` | Temporales de los nodos que descargan |
| `FFMPEG` / `FFPROBE` | del `PATH` | Usar otros binarios de ffmpeg |

## API

Todo lo que hace la interfaz pasa por una API JSON. Envía la clave de **Ajustes** en la cabecera `X-Api-Key`. Por ejemplo: `GET /api/estado`, `GET /api/cola?estado=pendiente`, `POST /api/pausa {"pausa": true}`.

## Traducciones

Todos los textos visibles están en `forjarr/i18n/<código>.json`. Para añadir un idioma, copia `en.json` como, por ejemplo, `fr.json`, pon `"idioma.nombre": "Français"` y traduce los valores (respetando los `{marcadores}`). Forjarr lo enseña solo en el menú de idioma, sin tocar código. Una prueba comprueba que todos los idiomas tienen las mismas claves que el castellano, para que no quede nada sin traducir.

## Calidad del código

En cada cambio se pasa todo esto, y la imagen Docker solo se publica si todo sale bien:

- **ruff** con reglas de fallos, seguridad (las de bandit), rendimiento y sintaxis moderna
- **pruebas**, incluidas conversiones reales con ffmpeg
- **ESLint** en la web y **PSScriptAnalyzer** en el instalador de Windows
- **CodeQL**, el análisis de seguridad de GitHub, para Python, JavaScript y los flujos de trabajo
- la imagen se arranca y tiene que responder en su API

Lo mismo en local: `python comprobar.py`.

## Colaborar

Fallos e ideas en [Issues](https://github.com/nemesbak/forjarr/issues) y [Discussions](https://github.com/nemesbak/forjarr/discussions). Antes de un pull request, lee [CONTRIBUTING.md](CONTRIBUTING.md).

## Licencia

[GPL-3.0](LICENSE).
