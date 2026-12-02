<p align="center"><img src="forjarr/web/logo.svg" width="140" alt="Forjarr"></p>
<h1 align="center">Forjarr</h1>
<p align="center"><b>The forge for your media library.</b> Converts to HEVC or AV1 on any GPU or CPU, checks quality before touching anything, and spreads the work across all your machines.<br>
Free, open source (GPL-3), no limits on nodes, file size or features.</p>
<p align="center"><a href="README.md">Español</a></p>

---

## Highlights

- **Free, all of it.** Unlimited nodes, including nodes that can't see your shares (they download the source and upload the result; no 10 MB cap).
- **Zero-config nodes.** They find the server on your LAN via UDP broadcast; you just click *Accept*.
- **Quality first.** VMAF on 3 segments, worst score wins. If the GPU misses the bar it retries on CPU; if the CPU misses too, the original stays. Duration, tracks and frame count are verified. If it doesn't save enough space, nothing is replaced.
- **Every engine.** NVENC, AMF, QSV, VAAPI, x265, SVT-AV1 and x264, auto-detected with a real test encode.
- **Polite.** Pauses while someone watches a transcoded stream on Emby/Jellyfin/Plex, or while you play a game (by process name). Per-node schedules.
- **Integrated.** Sonarr/Radarr rescan, keeping release group and indexer flags (so Radarr doesn't re-grab the H.264 because it was freeleech). Also Emby/Jellyfin/Plex, Telegram, Discord and webhooks.
- **Plugins.** One `.py` file = one plugin; its settings UI is generated automatically.
- **Spanish and English UI.**

## Install

```bash
docker run -d --name forjarr --network host --restart unless-stopped \
  --runtime=nvidia -e NVIDIA_VISIBLE_DEVICES=all \
  -v /path/appdata/forjarr:/config -v /path/media:/path/media \
  -e FORJARR_LANG=en nemesbak/forjarr:latest
```

Open `http://YOUR-IP:8108`, add a **Library** (folder + profile) and you're done. Unraid templates are in `unraid/`.

Nodes: same image with `FORJARR_MODE=node`, or on Windows run `windows\forjarr-nodo.bat` (Python 3.10+ and ffmpeg in PATH).

See [docs/plugins.md](docs/plugins.md) for writing plugins. License: GPL-3.0.
