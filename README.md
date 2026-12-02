<p align="center"><img src="forjarr/web/logo.png" width="150" alt="Forjarr logo"></p>
<h1 align="center">Forjarr</h1>
<p align="center"><b>The forge for your media library.</b><br>
Distributed HEVC / AV1 conversion with VMAF quality checks, zero-config nodes and plugins.<br>
100% free and open source: no paid tier, no node limits, no file-size caps.</p>
<p align="center">
<a href="README.es.md">🇪🇸 Leer en castellano</a> ·
<a href="#-quick-start">Quick start</a> ·
<a href="#-docker-compose">Docker Compose</a> ·
<a href="#-adding-nodes">Nodes</a> ·
<a href="docs/plugins.md">Plugins</a>
</p>

---

## ✨ Why Forjarr?

Tdarr is powerful, but v2 is closed source and some features are paid, such as unmapped nodes, which the free tier caps at 10 MB per file. Unmanic is open source but runs on a single machine. FileFlows is freemium.

Forjarr grew out of a home setup that converted tens of terabytes, and it puts the safety checks first:

| | |
|---|---|
| 💸 **Free, all of it** | Unlimited nodes, including nodes that can't see your shares (they download the source and upload the result, with no size limit). |
| 🛰️ **Zero-config nodes** | Nodes find the server on your LAN by UDP broadcast. You just click **Accept**. |
| 🎯 **Quality first** | VMAF on 3 segments, and the **worst** score counts. If the GPU misses the bar, the file is retried on CPU. If the CPU misses too, the original stays. |
| 🛡️ **Never breaks a file** | Duration, audio/subtitle tracks and frame count are verified. If the result doesn't save enough, nothing is replaced. Optional recycle folder for originals. |
| ⚡ **Early exit** | A job that is heading for a bigger file is stopped at 15 %, so no GPU hours go to waste. |
| 🧰 **Every engine** | NVIDIA NVENC, AMD AMF, Intel QSV, VAAPI, x265, SVT-AV1 and x264. Each node finds out what works with a real test encode. |
| 🤝 **Polite** | Pauses while someone watches a transcoded stream on Emby, Jellyfin or Plex, or while you play a game (matched by process name). Schedules per node. |
| 🔗 **Integrated** | Sonarr/Radarr rescan that **keeps the release group and indexer flags**, so Radarr doesn't re-grab the H.264 "upgrade". Emby/Jellyfin/Plex refresh, Telegram, Discord and webhooks. |
| 🧩 **Plugins** | One `.py` file is one plugin, and its settings UI is generated for you. |
| 🌍 **English & Spanish** | Switch the language from the top bar. |

## 🚀 Quick start

```bash
docker run -d --name forjarr --network host --restart unless-stopped \
  --runtime=nvidia -e NVIDIA_VISIBLE_DEVICES=all \
  -e FORJARR_LANG=en \
  -v /path/to/appdata/forjarr:/config \
  -v /path/to/media:/path/to/media \
  nemesbak/forjarr:latest
```

1. Open `http://YOUR-IP:8108`.
2. Go to **Libraries**, then **New library**, and pick the folder and a profile.
3. That's all. The server converts too, and nodes are optional.

> **Host networking is required** so nodes can find the server (UDP 8109). Without NVIDIA, drop `--runtime=nvidia`. For Intel/AMD, add `--device /dev/dri`.

## 🐳 Docker Compose

```yaml
services:
  forjarr:
    image: nemesbak/forjarr:latest
    container_name: forjarr
    network_mode: host
    restart: unless-stopped
    runtime: nvidia                  # remove without an NVIDIA GPU
    environment:
      - FORJARR_MODE=server
      - FORJARR_LANG=en
      - TZ=Europe/Madrid
      - NVIDIA_VISIBLE_DEVICES=all
    # devices:
    #   - /dev/dri:/dev/dri          # Intel QSV / AMD VAAPI
    volumes:
      - ./config:/config
      - /path/to/media:/path/to/media
```

A complete example with a node is in [`docker-compose.yml`](docker-compose.yml).

## 🟧 Unraid

Copy [`unraid/forjarr.xml`](unraid/forjarr.xml) (server) or [`unraid/forjarr-node.xml`](unraid/forjarr-node.xml) (node) to `/boot/config/plugins/dockerMan/templates-user/`, then add it from **Docker → Add Container**. Community Applications listing is coming soon.
For NVIDIA, install the *Nvidia Driver* plugin. The template already sets `--runtime=nvidia`.

## 🛰️ Adding nodes

| Where | How |
|---|---|
| Linux / Unraid | Same image with `FORJARR_MODE=node` |
| Windows | Python 3.10+ and ffmpeg in `PATH`, then run `windows\forjarr-nodo.bat`. `windows\instalar-tarea.ps1` makes it start hidden at logon. Install `pip install psutil` to freeze CPU work while gaming. |

The node finds the server, introduces itself and shows up under **Nodes**, waiting for approval. From there you set:

- concurrent GPU and CPU jobs
- allowed engines
- schedule (`01:00-08:00`)
- programs that pause it (`eldenring.exe`)
- path mappings
- which libraries it serves

If the node can see your shares, add a mapping such as `/mnt/user => Z:/` and it writes straight into the library. Otherwise it downloads and uploads over HTTP.

## 🎛️ Profiles

Three profiles come built in, calibrated with VMAF on a real 1080p library:

| Profile | Settings |
|---|---|
| **HEVC 10-bit, balanced** | NVENC CQ 28 · AMF QP 23 · QSV 24 · x265 CRF 21 · VMAF ≥ 90 GPU / ≥ 87 CPU |
| **AV1, max savings** | AV1-capable GPUs (RTX 40, RX 7000, Arc) or SVT-AV1 |
| **HEVC fast** | GPU only, no VMAF |

Everything is editable:

- target codec
- engine order and per-engine quality
- 8 or 10-bit
- max height (downscale 4K → 1080p)
- audio (copy, AAC or Opus)
- MKV or MP4
- minimum VMAF
- maximum output size

## 🧩 Plugins

Built-in plugins:

- **Filters:** bitrate, resolution, folders, HDR / Dolby Vision
- **Integrations:** Sonarr/Radarr, Emby/Jellyfin/Plex
- **Notifications:** Telegram, Discord, webhook

To write your own, drop a `.py` file into `/config/plugins/`. See [docs/plugins.md](docs/plugins.md).

```python
PLUGIN = {"id": "no_shorts", "tipo": "filtro",
          "nombre": {"en": "No shorts", "es": "Sin cortos"},
          "opciones": [{"k": "min", "tipo": "numero", "def": 10, "label": {"en": "Minutes", "es": "Minutos"}}]}

def filtro(path, info, opts):
    if info["dur"] < opts["min"] * 60:
        return "too short"
```

## ⚙️ Environment variables

| Variable | Default | |
|---|---|---|
| `FORJARR_MODE` | `server` | `server` or `node` |
| `FORJARR_PORT` | `8108` | Web UI / API port |
| `FORJARR_DISCOVERY_PORT` | `8109` | UDP discovery port |
| `FORJARR_SERVER` | — | Nodes: fixed server URL, which skips discovery |
| `FORJARR_NODE_NAME` | hostname | Nodes: display name |
| `FORJARR_LANG` | `es` | `en` / `es` |
| `FORJARR_TMP` | `/tmp/forjarr` | Temp files for nodes that download sources |
| `FFMPEG` / `FFPROBE` | from `PATH` | Custom ffmpeg binaries |

## 🔌 API

Every UI action is a JSON API call. Use the `X-Api-Key` header (the key is shown in **Settings**). Examples: `GET /api/estado`, `GET /api/cola?estado=pendiente`, `POST /api/pausa {"pausa": true}`.

## 📜 License

[GPL-3.0](LICENSE). Made with 🔥 by a self-hoster, for self-hosters.
