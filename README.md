<p align="center"><img src="forjarr/web/logo.svg" width="140" alt="Forjarr"></p>
<h1 align="center">Forjarr</h1>
<p align="center"><b>La forja de tu biblioteca.</b> Convierte a HEVC o AV1 con cualquier GPU o CPU, comprueba la calidad antes de tocar nada y reparte el trabajo entre todos tus equipos.<br>
Gratis, libre (GPL-3) y sin límites de nodos, de tamaño ni de funciones.</p>
<p align="center"><a href="README.en.md">English</a></p>

---

## Por qué otro más

Tdarr es potente, pero su versión 2 es cerrada, de pago para algunas funciones (como los nodos que no ven las carpetas compartidas, que en el plan gratis se limitan a 10 MB) y hay que pelearse con plugins y flujos. Unmanic es libre pero solo funciona en una máquina. FileFlows también es de pago.

Forjarr nace de un sistema casero que lleva semanas convirtiendo decenas de terabytes, y ahora es un producto para cualquiera:

| | Forjarr |
|---|---|
| **Precio** | Gratis. Todo. Siempre. |
| **Nodos** | Ilimitados. Se encuentran solos en la red local; tú solo pulsas «Aceptar». |
| **Nodos sin carpeta compartida** | Sí, sin límite de tamaño (descargan del servidor y suben el resultado). |
| **Calidad** | VMAF obligatorio de serie: mide 3 trozos y se queda con la peor nota. Si la GPU no llega, lo repite en CPU; si la CPU tampoco, se queda el original. |
| **Motores** | NVIDIA (NVENC), AMD (AMF), Intel (QSV), VAAPI y CPU (x265, SVT-AV1, x264). Se detectan solos con una prueba real. |
| **Seguro** | Comprueba duración, pistas y número de fotogramas; si no ahorra lo suficiente, no cambia nada. Original a la papelera si quieres. |
| **Se aparta** | Se congela mientras alguien ve algo transcodificado en Emby, Jellyfin o Plex, o mientras juegas (por nombre de programa). Horarios por nodo. |
| **Integrado** | Sonarr/Radarr (reescanea y conserva el grupo y los indexerFlags: así Radarr no vuelve a bajar el H.264 «porque era freeleech»), Emby/Jellyfin/Plex, Telegram, Discord y webhooks. |
| **Plugins** | Un archivo `.py` = un plugin. Su interfaz se dibuja sola. |
| **Idiomas** | Castellano e inglés. |

## Instalar (Unraid)

1. Plantilla: copia `unraid/forjarr.xml` en `/boot/config/plugins/dockerMan/templates-user/` (pronto en Community Applications).
2. NVIDIA: plugin *Nvidia Driver* y `--runtime=nvidia` en *Extra Parameters* (ya viene puesto). Intel/AMD: deja `/dev/dri`.
3. Abre `http://TU-IP:8108`, añade una **Biblioteca** (carpeta + perfil) y listo.

> La red tiene que ser **host**: así los nodos encuentran el servidor por broadcast (UDP 8109).

## Instalar (Docker)

```bash
docker run -d --name forjarr --network host --restart unless-stopped \
  --runtime=nvidia -e NVIDIA_VISIBLE_DEVICES=all \
  -v /ruta/appdata/forjarr:/config -v /ruta/media:/ruta/media \
  nemesbak/forjarr:latest
```

## Añadir nodos

- **Otro Unraid o Linux:** la misma imagen con `FORJARR_MODE=node` (plantilla `unraid/forjarr-node.xml`).
- **Windows:** Python 3.10+ y ffmpeg en el PATH; ejecuta `windows\forjarr-nodo.bat` (o `windows\instalar-tarea.ps1` para que arranque solo y sin ventana). `pip install psutil` permite congelar la CPU al abrir un juego.

El nodo busca el servidor, se presenta y aparece en **Nodos** esperando tu permiso. Desde ahí ajustas todo: conversiones a la vez en GPU y CPU, motores permitidos, horario, programas que lo pausan, rutas y qué bibliotecas atiende.

Si el nodo ve las carpetas (por SMB o NFS), indica la equivalencia en **Rutas** (`/mnt/user => Z:/`) y escribirá directamente en la biblioteca. Si no, se descarga el original y sube el resultado, sin límite de tamaño.

## Perfiles

Vienen tres de serie (calibrados con VMAF sobre una biblioteca real de 1080p):

- **HEVC 10 bits, equilibrado:** NVENC CQ 28 · AMF QP 23 · QSV 24 · x265 CRF 21. VMAF ≥ 90 en GPU y ≥ 87 en CPU.
- **AV1, máximo ahorro:** para GPU con AV1 (RTX 40, RX 7000, Arc) o SVT-AV1.
- **HEVC rápido:** solo GPU y sin VMAF, para cuando prima la velocidad.

En cada perfil eliges el códec, el orden de los motores y la calidad de cada uno, 8 o 10 bits, la resolución máxima, el audio (copiar, AAC u Opus), el contenedor, el VMAF mínimo y cuánto tiene que ahorrar como mínimo.

## Plugins

Pon un `.py` en `/config/plugins/`. Ver [docs/plugins.md](docs/plugins.md). Ganchos: `filtro`, `antes_de_cambiar`, `despues_de_cambiar`, `ocupado` y `aviso`.

## Variables

| Variable | Por defecto | |
|---|---|---|
| `FORJARR_MODE` | `server` | `server` o `node` |
| `FORJARR_PORT` | `8108` | puerto web/API |
| `FORJARR_DISCOVERY_PORT` | `8109` | UDP para el descubrimiento |
| `FORJARR_SERVER` | — | (nodos) URL fija del servidor, para no buscarlo |
| `FORJARR_NODE_NAME` | nombre del equipo | (nodos) |
| `FORJARR_LANG` | `es` | `es` / `en` |
| `FORJARR_TMP` | `/tmp/forjarr` | temporales de los nodos que descargan |
| `FFMPEG` / `FFPROBE` | del PATH | ffmpeg propio |

## Licencia

GPL-3.0. Hecho con 🔥.
