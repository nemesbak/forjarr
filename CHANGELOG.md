# Changelog

Every version of Forjarr, newest first. The version shown in the web panel comes from `forjarr/common.py`;
a test checks it matches the top entry here. Docker images: `ghcr.io/nemesbak/forjarr:<version>`.

## 1.3.2 — 2026-12-28

**Fixed**
- The server no longer grows in memory over the days. Every web request and background task opened its own database connection and never closed it; after a week there were over a thousand open connections (about 3,000 open files and nearly 2 GB of memory). Connections of finished threads are now closed.

## 1.3.1 — 2026-12-20

**Fixed**
- A library folder that is readable but deliberately has no videos (only a README, for example) no longer logs «the folder is empty or cannot be read» every minute; its old entries are cleared as usual. A folder that is really empty or unreadable (unplugged network drive) is still protected as before.

## 1.3.0 — 2026-12-20

**New**
- Profiles: «Also complete files already in the chosen codec» (Audio and subtitles step, off by default). Files that need no conversion used to be skipped even when they lacked the audio track the profile adds; a 4K that arrived already in AV1 with only DTS stayed that way. Now the missing track is added and the video is copied untouched, keeping the file name and every original track. MKV only; hard-linked files still wait if the profile says so.

## 1.2.9 — 2026-12-20

**Fixes**
- MKV cover art is now extracted with `mkvextract`, instantly. With recent ffmpeg versions the fast path wrote nothing and the fallback read the whole file, so a large 4K over the network timed out after 5 minutes and the conversion failed. If the cover still cannot be extracted in time, the conversion goes on without it.
- Keep HDR10+: a source with no HDR10+ and some empty video packets was reported as a failure after the whole conversion. With nothing to carry over, the step is now skipped.

## 1.2.7 — 2026-12-18

**Fixes**
- Phone and installed app (PWA): an idle node with several slots pushed the panel wider than the screen. Each node and each conversion now uses two lines on phones, so the file name is readable too. The button row in Plugins also wraps on very narrow screens.

## 1.2.6 — 2026-12-16

**Fixes**
- Failure and skip reasons are shown in the panel's language. Many were stored in Spanish (length or track mismatch, missing frames, incomplete transfer, stuck jobs, HDR metadata…) and showed up untranslated in English in the queue, the file sheet, loose files and the activity feed. The table lives in one place (`forjarr/motivos.py`) and the web gets it from the server; the full original text is still there on hover and in the file sheet.

## 1.2.5 — 2026-12-16

**Fixes**
- HEVC level check: files skipped because they were hard-linked to a seeding download are checked again once a day; when the download is gone they get fixed like any other file (before, they were skipped forever).

## 1.2.4 — 2026-12-16

**Changes**
- New installs: the built-in profiles and every profile template keep the original file name (like Tdarr). Renaming "x264" to "h265" made Sonarr/Radarr see a new file and could leave Jellyfin with broken episodes. Existing installs are not changed; it is a per-profile option.

**Fixes**
- Windows nodes with the `FFMPEG` variable set no longer download a new ffmpeg every week that they would never use, and the log shows which ffmpeg is in use instead of "None".

## 1.2.3 — 2026-12-16

**Improvements**
- HDR10+ step (1.4.0): the original is read once instead of twice (packet timestamps come from the same ffmpeg pass), and the temporary video stream goes to the node's local temp folder when there is room. A 4K film converted by a network node saves tens of GB of reads per file.

## 1.2.2 — 2026-12-15

**Fixes**
- HDR10+ in AV1: the video is always remuxed with mkvmerge when available. ffmpeg could hang after the first frame with some 4K films and never write the file.
- A node waiting to update behind a long CPU encode keeps its GPU busy with short jobs instead of idling for hours.
- Environment failures (permission denied, disk full, file gone) are no longer retried on CPU, and a GPU encode that crashes is reported as a failure, not as "the GPU falls short".
- Two encodes running at the same time no longer delete each other's cover art.

## 1.2.1 — 2026-12-15

**Fixes**
- "Pause while someone watches a transcode" now pauses only the node's GPU; CPU encodes keep running.
- The background check no longer reports "converted by Forjarr and now fails to decode" when the file was being replaced while it was read.
- The video-only health check ignores errors from audio/subtitle decoders (audio copied as is from the original, e.g. damaged EAC3), so converted files are no longer flagged for problems they inherited.
- CI runs a real encode inside the image.

## 1.2.0 — 2026-12-13

**Dolby Vision and HDR10+**
- Profile option "Dolby Vision: keep". HEVC keeps the original's DV (profile 7 becomes 8.1, 5 stays 5); AV1 writes profile 10 (CPU only). HDR10+ is kept in HEVC too. `dovi_tool` and `hdr10plus_tool` ship in the image.
- File details: "Dolby Vision → 8.1" and "Copy HDR10+/DV from another file" (the source is picked by browsing folders), with no re-encode. The file is only replaced if frames and duration match.

**"Space" goal (like Tdarr)**
- A profile can convert everything without measuring quality: no VMAF, no sample test, no CPU retry. The original stays only if the new file is not smaller or comes out damaged. A ready-made template is included.

**Simpler**
- Recycle bin: one switch, off by default (the original is deleted once the new file is checked). Turn it on and choose a folder if you want it.
- Live demo with sample data on GitHub Pages.

**Fixes**
- The live demo includes the server's language index, so the language menu lists every available translation.
- Interlaced sources are deinterlaced automatically; added audio never invents channels.
- Attachments (fonts) no longer break encodes when an audio track is added.
- HEVC level is set with `-level` on every GPU (the bitstream filter broke NVENC with some subtitle SEI).
- Cancelling during the quality test stops it; deleting a library cancels its jobs and removes its chunks.
- Jobs frozen for more than 30 min (adjustable) move to another free machine.
- The "testing 0 %" card now shows progress.
- Security and quality review (CodeQL, ruff, ESLint, PSScriptAnalyzer).

## 1.1.0 — 2026-12-11

New codecs (VP9, ProRes, DNxHR, FFV1, MPEG-2) and containers (MOV, TS). Any resolution, constant quality or fixed bitrate,
frame rate and aspect ratio steps. Profile editor in five steps with recipes. AMF level fix.
Full notes: https://github.com/nemesbak/forjarr/releases/tag/v1.1.0

## 1.0.0 — 2026-12-09

First stable release: distributed HEVC/AV1 conversion with VMAF checks, every GPU engine, Sonarr/Radarr and
Emby/Jellyfin/Plex integration, profile steps and plugins.
Full notes: https://github.com/nemesbak/forjarr/releases/tag/v1.0.0
