<p align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/logo-oscuro.png"><img src="docs/logo-claro.png" width="420" alt="Forjarr"></picture></p>
<h1 align="center">Forjarr</h1>
<p align="center"><a href="https://github.com/nemesbak/forjarr/actions/workflows/pruebas.yml"><img src="https://github.com/nemesbak/forjarr/actions/workflows/pruebas.yml/badge.svg" alt="Pruebas"></a> <a href="https://github.com/nemesbak/forjarr/actions/workflows/codeql.yml"><img src="https://github.com/nemesbak/forjarr/actions/workflows/codeql.yml/badge.svg" alt="CodeQL"></a></p>
<p align="center">
Shrink your media library to HEVC or AV1 using every machine you own,<br>
without ever replacing a file that came out worse.
</p>
<p align="center">
<a href="https://nemesbak.github.io/forjarr/"><b>▶ Try the demo</b></a> ·
<a href="README.es.md">Leer en castellano</a> ·
<a href="#quick-start">Quick start</a> ·
<a href="#docker-compose">Docker Compose</a> ·
<a href="#nodes">Nodes</a> ·
<a href="docs/plugins.md">Plugins</a>
</p>

<p align="center"><img src="docs/panel.jpg" width="900" alt="Forjarr dashboard"></p>

## What it is

Forjarr watches your library folders, finds videos that are still H.264 (or whatever you choose), converts them on whatever hardware is available and swaps the original for the smaller version only when it passes every check.

It started as a set of scripts for converting a home library of tens of terabytes. After a few months of finding out the hard way what goes wrong (GPU encodes that look worse than they measure, files that grow instead of shrinking, Radarr "upgrading" a converted movie back to H.264), those lessons became a proper app.

It is free and GPL licensed. There is no paid tier, no node limit and no file-size cap.

## Why not Tdarr, Unmanic or FileFlows?

All three are good projects. Forjarr exists because:

- **Tdarr** v2 is closed source, and nodes that can't see your shares are a paid feature (the free tier caps them at 10 MB per file).
- **Unmanic** is open source but runs on a single machine.
- **FileFlows** is freemium.

Forjarr is also opinionated about quality. Most tools convert and hope; Forjarr measures and keeps the original when in doubt.

| | Forjarr | Tdarr | Unmanic | FileFlows |
|---|---|---|---|---|
| Open source | ✅ GPL-3.0 | ❌ | ✅ | ❌ |
| Several machines | ✅ free, unlimited | ✅ | ❌ | ✅ (paid tiers) |
| Nodes without shared storage | ✅ no size cap | paid | — | ✅ |
| VMAF check before replacing | ✅ worst of 3 segments | plugin | ❌ | plugin |
| Or always convert, no checks (space only) | ✅ «Space» goal | ✅ | ✅ | ✅ |
| GPU → CPU retry when quality falls short | ✅ | ❌ | ❌ | ❌ |
| Pauses while someone streams / games | ✅ | ❌ | ❌ | ❌ |
| Sonarr/Radarr rescan and rename | ✅ | plugin | plugin | ✅ |
| Leaves files that are still seeding alone | ✅ hardlink-aware | ❌ | ❌ | ❌ |
| Splits one big file across several machines | ✅ | ❌ | ❌ | ❌ |
| Pro codecs (ProRes, DNxHR, FFV1) in the same UI | ✅ | plugin | plugin | ✅ |
| Every step explained in plain words, no flow graph | ✅ | ❌ | ✅ | ❌ |

## What it does

- **Nodes find the server on their own.** Start a node anywhere on your LAN and it shows up in the UI waiting for you to accept it. A node that can't see your shares downloads the file and uploads the result, with no size limit.
- **Checks quality with VMAF.** It scores three segments and keeps the worst one. If a GPU encode falls short, the file is redone on CPU; if that falls short too, the original stays.
- **Never breaks a file.** Duration, frame count and every audio and subtitle track are compared before anything is replaced. Originals can go to a recycle folder instead of being deleted.
- **Gives up early.** If a job is on track to produce a bigger file, it stops at 15 % instead of wasting an hour of GPU time.
- **Works with any hardware.** NVIDIA NVENC, AMD AMF, Intel Quick Sync, VAAPI, x265, SVT-AV1 and x264. Each node runs a short test encode to find out what really works on it.
- **Stays out of the way.** It pauses while someone is watching a transcoded stream on Emby, Jellyfin or Plex, or while you play a game. Each node can have its own schedule.
- **Plays nicely with the *arr apps.** After a swap it rescans Sonarr or Radarr and keeps the release group and indexer flags, so Radarr doesn't grab the H.264 release again as an "upgrade".
- **Respects seeding.** Files that are still hardlinked to a torrent are skipped until the torrent is gone, so your ratio and your tracker stay happy.
- **Splits big files.** A long 4K film can be cut into chunks that several machines encode at once, then joined losslessly.
- **Simple, but goes all the way.** HEVC, AV1, H.264, VP9, ProRes, DNxHR, FFV1 and MPEG-2; MKV, MP4, MOV, WebM and TS; any resolution including custom, upscaling, constant quality or fixed bitrate, fixed frame rate and aspect ratio fitting (bars or crop).
- **Audio recipes.** One click to add a Spanish AC3 5.1 track from the best source, an E-AC3 copy when a film only has DTS/TrueHD, a stereo track for phones, or to keep only the best track per language. Everything else is left untouched by default.
- **Explains itself.** Each profile shows a live sentence describing exactly what it will do, and queue errors from ffmpeg are turned into a short readable reason.
- **Extensible.** A plugin is a single `.py` file, and the settings screen for it is generated automatically.
- **English and Spanish**, switchable from the top bar. A new install opens in your browser's language. See [Translations](#translations) to add yours.

## Quick start

```bash
docker run -d --name forjarr --network host --restart unless-stopped \
  --runtime=nvidia -e NVIDIA_VISIBLE_DEVICES=all \
  -e FORJARR_LANG=en \
  -v /path/to/appdata/forjarr:/config \
  -v /path/to/media:/path/to/media \
  ghcr.io/nemesbak/forjarr:latest
```

1. Open `http://YOUR-IP:8108`.
2. Go to **Libraries**, click **Add library** and choose a folder and a profile.
3. That's it. The server converts too, so extra nodes are optional.

Host networking is needed so nodes can find the server over UDP port 8109. Without an NVIDIA card, remove `--runtime=nvidia`; for Intel or AMD on Linux, add `--device /dev/dri`.

`latest` is always the latest release (see the [CHANGELOG](CHANGELOG.md)). To try what is coming before it is released, use `develop`; you can also pin a version, e.g. `1.2.0`.

## Docker Compose

```yaml
services:
  forjarr:
    image: ghcr.io/nemesbak/forjarr:latest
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
    #   - /dev/dri:/dev/dri          # Intel Quick Sync / AMD VAAPI
    volumes:
      - ./config:/config
      - /path/to/media:/path/to/media
```

[`docker-compose.yml`](docker-compose.yml) has a full example with a node.

## Unraid

Copy [`unraid/forjarr.xml`](unraid/forjarr.xml) for the server, or [`unraid/forjarr-node.xml`](unraid/forjarr-node.xml) for a node, into `/boot/config/plugins/dockerMan/templates-user/` and add it from **Docker → Add Container**. A Community Applications listing has been requested.

For NVIDIA cards, install the *Nvidia Driver* plugin; the template already includes `--runtime=nvidia`.

## Nodes

| Where | How |
|---|---|
| Linux / Unraid | The same image with `FORJARR_MODE=node` |
| Windows | One line in PowerShell, below |

On Windows, paste this into PowerShell. A small menu opens: it installs Python and ffmpeg if they're missing, downloads Forjarr and sets the node to start when you log in.

```powershell
irm https://raw.githubusercontent.com/nemesbak/forjarr/main/forjarr/web/nodo.ps1 | iex
```

If the node can't find the server on its own (VPN, another subnet), use the copy your server hands out, which already knows its address: `irm http://YOUR-IP:8108/nodo.ps1 | iex`. The same line is on the **Nodes** screen with a copy button.

<p align="center"><img src="docs/nodos.jpg" width="900" alt="Nodes screen"></p>

Once accepted, each node can be set up from the UI:

- how many GPU and CPU jobs it runs at once
- which engines it may use
- when it works, for example `01:00-08:00`
- programs that pause it, for example `eldenring.exe`
- path mappings and which libraries it serves

If the node can see your shares, add a mapping such as `/mnt/user => Z:/` and it writes straight into the library. Otherwise it downloads the source and uploads the result over HTTP.

## Profiles

Three profiles come ready to use, tuned with VMAF on a real 1080p library:

| Profile | Settings |
|---|---|
| **HEVC 10 bits** | NVENC CQ 28 · AMF QP 23 · QSV 24 · x265 CRF 21 · VMAF at least 90 on GPU and 87 on CPU |
| **AV1 max savings** | GPUs with AV1 (RTX 40, RX 7000, Arc) or SVT-AV1 |
| **HEVC fast (GPU only)** | No VMAF check |

The editor has five steps: **Format**, **Quality**, **Audio and subtitles**, **When it applies** and **More options**. A summary on the left tells you in plain words what the profile will do while you edit it.

<p align="center"><img src="docs/perfil-calidad.jpg" width="900" alt="Profile editor: quality and engines"></p>

- **Format:** codec (HEVC, AV1, H.264, VP9, ProRes, DNxHR, FFV1, MPEG-2) and its variant, container (MKV, MP4, MOV, WebM, TS), 8 or 10 bits, resolution (keep, 4K, 1440p, 1080p, 720p, 480p or custom) and upscaling.
- **Quality:** constant quality or fixed bitrate; engine order and a slider per engine; minimum VMAF and largest acceptable size.
- **Audio and subtitles:** languages to keep, what to do with the other tracks (keep, DTS core, E-AC3, AC3, AAC, Opus, FLAC, MP3, with channels and kbps), and a list of steps or ready-made recipes:

<p align="center"><img src="docs/perfil-pasos.jpg" width="900" alt="Recipes and steps"></p>

- **When it applies:** minimum age, size, resolution, codecs, folders to exclude, skip files that are still seeding.
- **Video steps:** deinterlace, crop black bars, HDR → SDR, fixed frame rate, aspect ratio fitting and more.

## Queue

Every file Forjarr knows about, with its state, result, VMAF and the engine that did it. Retry, prioritise, force CPU or ignore in bulk.

<p align="center"><img src="docs/cola.jpg" width="900" alt="Queue"></p>

## Plugins

Included:

- **Filters:** bitrate, resolution, folders, HDR and Dolby Vision
- **Integrations:** Sonarr and Radarr, Emby, Jellyfin and Plex
- **Notifications:** Telegram, Discord and webhooks

To write your own, drop a `.py` file into `/config/plugins/`. [docs/plugins.md](docs/plugins.md) has the details.

```python
PLUGIN = {"id": "no_shorts", "tipo": "filtro",
          "nombre": {"en": "No shorts", "es": "Sin cortos"},
          "opciones": [{"k": "min", "tipo": "numero", "def": 10, "label": {"en": "Minutes", "es": "Minutos"}}]}

def filtro(path, info, opts):
    if info["dur"] < opts["min"] * 60:
        return "too short"
```

## Environment variables

| Variable | Default | |
|---|---|---|
| `FORJARR_MODE` | `server` | `server` or `node` |
| `FORJARR_PORT` | `8108` | Web and API port |
| `FORJARR_DISCOVERY_PORT` | `8109` | UDP port for discovery |
| `FORJARR_SERVER` | | Nodes: a fixed server URL, which skips discovery |
| `FORJARR_NODE_NAME` | hostname | Nodes: the name shown in the UI |
| `FORJARR_LANG` | `es` | `en` or `es` |
| `FORJARR_TMP` | `/tmp/forjarr` | Temporary files for nodes that download |
| `FFMPEG` / `FFPROBE` | from `PATH` | Use other ffmpeg binaries |

## API

Everything the UI does goes through a JSON API. Send the key from **Settings** in the `X-Api-Key` header. For example: `GET /api/estado`, `GET /api/cola?estado=pendiente`, `POST /api/pausa {"pausa": true}`.

## Translations

Every visible text lives in `forjarr/i18n/<code>.json`. To add a language, copy `en.json` to, say, `fr.json`, set `"idioma.nombre": "Français"` and translate the values (keep the `{placeholders}`). Forjarr lists it in the language menu on its own; no code changes. A test checks that every language has the same keys as Spanish, so nothing is left untranslated.

## Code quality

Every push runs, and the Docker image is only published if all of them pass:

- **ruff** with bug, security (bandit rules), performance and modern-syntax checks
- **unit tests**, including real ffmpeg encodes
- **ESLint** on the web and **PSScriptAnalyzer** on the Windows installer
- **CodeQL** security analysis for Python, JavaScript and the workflows
- the image is started and must answer on its API

Run the same locally with `python comprobar.py`.

## Contributing

Bug reports and ideas are welcome in [Issues](https://github.com/nemesbak/forjarr/issues) and [Discussions](https://github.com/nemesbak/forjarr/discussions). See [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request.

## License

[GPL-3.0](LICENSE).
