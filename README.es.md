<p align="center"><img src="forjarr/web/logo.png" width="150" alt="Logo de Forjarr"></p>
<h1 align="center">Forjarr</h1>
<p align="center"><b>La forja de tu biblioteca.</b><br>
Conversión distribuida a HEVC / AV1 con control de calidad VMAF, nodos sin configuración y plugins.<br>
100 % gratis y libre: sin plan de pago, sin límite de nodos ni de tamaño.</p>
<p align="center">
<a href="README.md">🇬🇧 Read in English</a> ·
<a href="#-empezar">Empezar</a> ·
<a href="#-docker-compose">Docker Compose</a> ·
<a href="#-añadir-nodos">Nodos</a> ·
<a href="docs/plugins.md">Plugins</a>
</p>

---

## ✨ ¿Por qué Forjarr?

Tdarr es potente, pero su versión 2 es cerrada y algunas funciones son de pago, como los nodos que no ven las carpetas compartidas, que en el plan gratis se limitan a 10 MB. Unmanic es libre, pero solo funciona en una máquina. FileFlows es freemium.

Forjarr nace de un sistema casero que lleva convertidas decenas de terabytes, y pone la seguridad primero:

| | |
|---|---|
| 💸 **Gratis, todo** | Nodos ilimitados, también los que no ven tus carpetas: descargan el original y suben el resultado, sin límite de tamaño. |
| 🛰️ **Nodos sin configurar** | Encuentran el servidor solos en tu red por broadcast UDP. Tú solo pulsas **Aceptar**. |
| 🎯 **Calidad primero** | VMAF en 3 trozos, y cuenta la **peor** nota. Si la GPU no llega al mínimo, se repite en CPU. Si la CPU tampoco, se queda el original. |
| 🛡️ **No rompe nada** | Comprueba la duración, las pistas de audio y subtítulos y el número de fotogramas. Si no ahorra lo suficiente, no cambia nada. Papelera opcional para los originales. |
| ⚡ **Salida anticipada** | Si una conversión va camino de pesar más que el original, se corta al 15 %: nada de horas de GPU tiradas. |
| 🧰 **Todos los motores** | NVIDIA NVENC, AMD AMF, Intel QSV, VAAPI, x265, SVT-AV1 y x264. Cada nodo comprueba los suyos con una prueba real. |
| 🤝 **Se aparta** | Se congela mientras alguien ve algo transcodificado en Emby, Jellyfin o Plex, o mientras juegas (por nombre de programa). Horarios por nodo. |
| 🔗 **Integrado** | Sonarr/Radarr reescanean **conservando el grupo y los indexerFlags**, así Radarr no vuelve a bajar el H.264 como «mejora». Además, Emby/Jellyfin/Plex, Telegram, Discord y webhooks. |
| 🧩 **Plugins** | Un `.py` es un plugin, y su pantalla de opciones se dibuja sola. |
| 🌍 **Castellano e inglés** | Cambia el idioma desde la barra de arriba. |

## 🚀 Empezar

```bash
docker run -d --name forjarr --network host --restart unless-stopped \
  --runtime=nvidia -e NVIDIA_VISIBLE_DEVICES=all \
  -e FORJARR_LANG=es \
  -v /ruta/appdata/forjarr:/config \
  -v /ruta/media:/ruta/media \
  nemesbak/forjarr:latest
```

1. Abre `http://TU-IP:8108`.
2. Ve a **Bibliotecas**, pulsa **Nueva biblioteca** y elige la carpeta y un perfil.
3. Ya está. El propio servidor también convierte, y los nodos son opcionales.

> **Hace falta red host** para que los nodos encuentren el servidor (UDP 8109). Sin NVIDIA, quita `--runtime=nvidia`. Para Intel/AMD, añade `--device /dev/dri`.

## 🐳 Docker Compose

```yaml
services:
  forjarr:
    image: nemesbak/forjarr:latest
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
    #   - /dev/dri:/dev/dri          # Intel QSV / AMD VAAPI
    volumes:
      - ./config:/config
      - /ruta/media:/ruta/media
```

Tienes un ejemplo completo, con nodo incluido, en [`docker-compose.yml`](docker-compose.yml).

## 🟧 Unraid

Copia [`unraid/forjarr.xml`](unraid/forjarr.xml) (servidor) o [`unraid/forjarr-node.xml`](unraid/forjarr-node.xml) (nodo) en `/boot/config/plugins/dockerMan/templates-user/` y añádelo desde **Docker → Add Container**. Pronto estará en Community Applications.
Para NVIDIA, instala el plugin *Nvidia Driver*. La plantilla ya lleva `--runtime=nvidia`.

## 🛰️ Añadir nodos

| Dónde | Cómo |
|---|---|
| Linux / Unraid | La misma imagen con `FORJARR_MODE=node` |
| Windows | Python 3.10+ y ffmpeg en el `PATH`, y ejecuta `windows\forjarr-nodo.bat`. Con `windows\instalar-tarea.ps1` arranca solo y sin ventana al iniciar sesión. Instala `pip install psutil` para congelar la CPU mientras juegas. |

El nodo busca el servidor, se presenta y aparece en **Nodos** esperando tu permiso. Desde ahí ajustas:

- conversiones a la vez en GPU y en CPU
- motores permitidos
- horario (`01:00-08:00`)
- programas que lo pausan (`Wow.exe`)
- equivalencias de rutas
- qué bibliotecas atiende

Si el nodo ve tus carpetas, añade la equivalencia (`/mnt/user => Z:/`) y escribirá directamente en la biblioteca. Si no las ve, descarga y sube por HTTP.

## 🎛️ Perfiles

Vienen tres perfiles de serie, calibrados con VMAF en una biblioteca real de 1080p:

| Perfil | Ajustes |
|---|---|
| **HEVC 10 bits, equilibrado** | NVENC CQ 28 · AMF QP 23 · QSV 24 · x265 CRF 21 · VMAF ≥ 90 en GPU / ≥ 87 en CPU |
| **AV1, máximo ahorro** | GPU con AV1 (RTX 40, RX 7000, Arc) o SVT-AV1 |
| **HEVC rápido** | Solo GPU, sin VMAF |

Todo es editable:

- códec de destino
- orden de los motores y calidad de cada uno
- 8 o 10 bits
- altura máxima (bajar 4K a 1080p)
- audio (copiar, AAC u Opus)
- MKV o MP4
- VMAF mínimo
- tamaño máximo del resultado

## 🧩 Plugins

Plugins de serie:

- **Filtros:** bitrate, resolución, carpetas, HDR / Dolby Vision
- **Integraciones:** Sonarr/Radarr, Emby/Jellyfin/Plex
- **Avisos:** Telegram, Discord, webhook

Para hacer el tuyo, deja un `.py` en `/config/plugins/`. Lo tienes explicado en [docs/plugins.md](docs/plugins.md).

```python
PLUGIN = {"id": "sin_cortos", "tipo": "filtro",
          "nombre": {"es": "Sin cortos", "en": "No shorts"},
          "opciones": [{"k": "min", "tipo": "numero", "def": 10, "label": {"es": "Minutos", "en": "Minutes"}}]}

def filtro(ruta, info, opts):
    if info["dur"] < opts["min"] * 60:
        return "muy corto"
```

## ⚙️ Variables de entorno

| Variable | Por defecto | |
|---|---|---|
| `FORJARR_MODE` | `server` | `server` o `node` |
| `FORJARR_PORT` | `8108` | Puerto de la web y la API |
| `FORJARR_DISCOVERY_PORT` | `8109` | Puerto UDP del descubrimiento |
| `FORJARR_SERVER` | — | Nodos: URL fija del servidor, para no tener que buscarlo |
| `FORJARR_NODE_NAME` | nombre del equipo | Nodos: nombre visible |
| `FORJARR_LANG` | `es` | `es` / `en` |
| `FORJARR_TMP` | `/tmp/forjarr` | Temporales de los nodos que descargan |
| `FFMPEG` / `FFPROBE` | del `PATH` | ffmpeg propio |

## 🔌 API

Todo lo que hace la interfaz es una API JSON. Usa la cabecera `X-Api-Key` (la clave está en **Ajustes**). Por ejemplo: `GET /api/estado`, `GET /api/cola?estado=pendiente`, `POST /api/pausa {"pausa": true}`.

## 📜 Licencia

[GPL-3.0](LICENSE). Hecho con 🔥 por un self-hoster, para self-hosters.
