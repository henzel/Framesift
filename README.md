<h1 align="center"><img src="framesift/gui/resources/framesift.png" width="72" alt=""><br>Framesift</h1>

<p align="center">
  <strong>Find duplicate photos and pick the best shot from a burst.</strong><br>
  Sort photos and videos on your computer. Undo moves even after a restart.
</p>

<p align="center">
  <a href="https://github.com/henzel/Framesift/releases/latest"><strong>Download Framesift</strong></a> ·
  <a href="#quick-start">Quick&nbsp;start</a> ·
  <a href="#running-on-a-nas-docker">NAS&nbsp;&amp;&nbsp;Docker</a> ·
  <a href="README.ru.md">По-русски</a>
</p>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/browser-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="docs/screenshots/browser.webp">
  <img src="docs/screenshots/browser.webp" alt="Framesift Library showing an Iceland road trip, with folders, photo and video filters, and a Live Photo">
</picture>

Framesift is free and open source for **macOS, Windows and Linux**. Open a folder of phone
exports on your computer, an external drive or a NAS. Framesift analyzes the files locally
and shows what it found before you move anything.

## Picking the keepers

In this demo album, six photos were copied into a shared folder under new names. Framesift
recognizes them by content. The six puffin shots below look almost identical, but the files
differ. Framesift groups them as a burst and marks the sharpest frame to keep.

<details>
<summary>See the analysis report for all 40 items</summary>

![The report lists six exact copies, five extra shots in the burst, and examples of other categories](docs/screenshots/auto.webp)

</details>

![The same puffin in six frames, with one marked to keep and five pending review](docs/screenshots/groups.webp)

Use `←` and `→` to compare frames, `Z` to check focus at full size and `K` to keep another
favorite. Press `Enter` to apply your choices. The rest wait in **To delete** until you
explicitly empty it.

## Review at your own pace

Double-click any photo to start with that frame. Press `→` to keep it, `←` to set it aside for
deletion, or `↓` to come back later. Open the info panel with `I` to see the date, camera
and file location.

![Manual review with a landscape preview, camera details and keyboard controls](docs/screenshots/review.webp)

Changed your mind? Press `⌘Z` or `Ctrl+Z` to undo a decision. **Activity** records where each
file came from so you can also undo a whole session later.

<details>
<summary>See the move history for the same trip</summary>

![Activity showing the original and new paths for each decision, with undo controls](docs/screenshots/journal.webp)

</details>

## Install

Choose your build from the [latest release](https://github.com/henzel/Framesift/releases/latest).

| System | Filename ends in | First launch |
|---|---|---|
| macOS 14.4+ · Apple silicon | `macos-arm64.dmg` | Drag Framesift into Applications |
| macOS 14.4+ · Intel | `macos-x86_64.dmg` | Drag Framesift into Applications |
| Windows 10/11 · x64 | `windows-x64.zip` | Extract the whole folder and open `framesift-gui.exe` |
| Linux · x86-64 | `linux-x86_64.AppImage` | Run `chmod +x Framesift-*.AppImage`, then open the AppImage |

<details>
<summary>First launch of an unsigned build</summary>

Download only from this project's releases. If macOS cannot verify the app, click **Done**,
then open **System Settings → Privacy & Security** and select **Open Anyway** beside Framesift.
On Windows, SmartScreen may show **More info → Run anyway**. Check the source before proceeding.

</details>

<details>
<summary>Command-line tools and installation from source</summary>

On Windows the CLI is `framesift.exe` in the same folder. On Linux use
`./Framesift-*.AppImage cli …`. On macOS use `/Applications/Framesift.app/Contents/MacOS/framesift`.

With Python 3.12, install from source in a virtual environment and start the GUI.

```bash
pip install "framesift[gui] @ git+https://github.com/henzel/Framesift"
framesift-gui
```

Install `ffmpeg` for video thumbnails and playback fallback, and optionally `exiftool` for
RAW previews. The desktop packages already include these tools.

</details>

### Update the desktop app

In Framesift 0.4.0 or later, open **Settings → Check for updates**. Choose **Update and restart**
to download a newer stable release, or **Later** to keep working. You can cancel the download.
Framesift checks the size and SHA-256, tests the new build and reopens it with your settings intact.

Finish any archive operation first. The installation folder must be writable. Launch the Mac app
from Applications, keep the Windows folder together, or run the Linux AppImage. Source installs
can check for releases and open the downloads page. **The original v0.3.0 downloads and earlier
versions predate the updater.** [Install the latest version](https://github.com/henzel/Framesift/releases/latest)
once to enable future in-app updates.

## Quick start

1. **Open a folder.** Drop it onto the [start screen](docs/screenshots/welcome.webp), click
   **Choose Folder…** or press `⌘O` / `Ctrl+O`. The library fills in as Framesift scans.
   Reopening a folder loads its saved catalog. Use **Rescan folder** for changes on disk.
2. **Choose where files go.** Settings lets you change the two folders below. Framesift skips
   both when scanning and warns if the folders are on different drives.
3. **Run analysis.** Check the previews, counts and sizes in the [report](docs/screenshots/auto.webp).
   Adjust thresholds in **Analysis options**. Click **Move selected** only for categories you want to review.
4. **Review the candidates.** Open a frame in **Candidates** or use **Compare groups** for
   duplicates and bursts. Keeping a candidate returns it to its original location.
5. **Empty To delete only when ready.** Check the [move history](docs/screenshots/journal.webp)
   first. Emptying the folder in Settings is the only step you cannot undo in Framesift.

| Folder | What goes there |
|---|---|
| **Source** | Your original photos and videos, optionally including subfolders |
| **Candidates** · `_framesift_review` | Selected files grouped by category and original path, or by burst under `similar/` |
| **To delete** · `_framesift_delete` | Files you set aside for deletion, still recoverable in Framesift |

Framesift reads HEIC and HEVC, keeps Live Photos with their MOV companions by default, and
recognizes `.AAE` edits and edited copies like `IMG_E1234`. It handles Cyrillic filenames and
Unicode normalization on macOS and SMB shares.

## Safety rules

* File contents are never modified and metadata is never written.
* Nothing is ever overwritten: a name clash gets a `~2` suffix and a journal note.
* Moves on the same volume are renames (instant, attributes preserved). Across volumes they are
  copy → hash check → only then remove the original.
* Every move (manual or automatic) is recorded in the catalog with where-from, where-to, when, why
  and by which session. Undo the last action, a whole session, a category, or everything, also
  after a restart and also from another machine.
* Service folders (`@eaDir`, `#recycle`, `.Trashes`, `$RECYCLE.BIN`, …) and the Review and Delete
  folders are never scanned. Apple Photos libraries are refused; Lightroom catalogs get a warning.
* Only **Empty the Delete folder** deletes files: to the system trash on local disks, and with an
  explicit "this is permanent" warning on network volumes (a NAS recycle bin or snapshots may
  still keep the data).

## Keyboard

Manual mode:

| Key | Action |
|---|---|
| `→` | keep (Source: mark reviewed · Review/Delete: return to the original place) |
| `←` | move to To-delete (nothing happens if it is already there) |
| `↓` | skip, decide later |
| `Ctrl+Z` / `⌘Z` | undo the last action (as many levels as you like) |
| `Space` / `M` | play–pause / mute video |
| `Z` | 100 % ↔ fit to window; drag to pan |
| `L` (hold) | play the Live Photo video |
| `I` | show or hide the info panel |
| `Esc` | back to the browser |

[Compare groups](docs/screenshots/groups.webp) uses `←`/`→` to select a frame and `Z` to switch
between fit and 100%. The outline shows the current frame. The check and trash symbols show
the decision for each frame. Press `K` to toggle "keep" or `Enter` to apply (marked frames stay, the
rest go to To-delete), `↓` skip the group, `Ctrl/Cmd+Z` undo. The best frame is pre-marked.

Use `⌘1` through `⌘5` to switch between the five sidebar sections and `⌘⌥S` to toggle the
sidebar. On Windows/Linux use `Ctrl` and `Alt`. The slider in the lower right of the Library
adjusts thumbnail size. Framesift remembers the size locally.

Use `⌘F` (`Ctrl+F`) to search filenames or paths in [Activity](docs/screenshots/journal.webp).
Click, `Shift`, `Ctrl/Cmd` and rubber-band
selection work with **Keep**, **Move to Delete** and **Restore**. Double-click, `Enter` or
`Space` opens [manual review](docs/screenshots/review.webp) at the selected item with the current search, sort and filter.

## The automatic categories

| Category | Confidence | Rule |
|---|---|---|
| duplicates | high | identical content (BLAKE3). The copy with the cleanest name stays (no ` (1)`, `copy`, `-1`); ties go to the earlier date, then the shorter path |
| screenshots | high | EXIF UserComment `Screenshot`, or a PNG without camera data at a phone screen resolution |
| screen_recordings | high | `RPReplay_Final*`, or a video without camera data at a phone screen resolution |
| short_videos | medium | shorter than 3 s (adjustable); Live Photo videos are never counted |
| no_camera_media | low | no camera make/model in the metadata — usually messenger downloads, sometimes photos other people sent you |
| junk | high | `.DS_Store`, `._*`, `Thumbs.db`, `desktop.ini`, empty files, files that cannot be decoded, orphaned `.AAE`; optionally all `.AAE` |
| blurry_dark | low | very low sharpness (Laplacian variance) or an almost black frame; conservative thresholds |
| similar | medium | perceptual hash within ±60 s of each other; the sharpest (then largest) frame stays |

A file that matches several categories goes to the first one in this order. Three more things
are reported without moving anything: Live Photo videos (with a separate button to stage all of
them, which turns the photos into stills), original + edited pairs, and the 100 largest videos
with a rough estimate of what re-encoding H.264 to HEVC would save.

## Running on a NAS (Docker)

The heavy work — scanning, hashing, pHash — should run where the disks are. The Docker image
contains the CLI, ffmpeg/ffprobe (LGPL) and exiftool; it works on `linux/amd64` and
`linux/arm64`. The catalog lives in `<Review>/.framesift/`, so the desktop app on your Mac or
PC can open the same folder over SMB afterwards and continue with what the NAS computed.

<details>
<summary>Set up Synology DSM 7 with SSH or Container Manager</summary>

**Synology DSM 7 — SSH** (Control Panel → Terminal & SNMP → Enable SSH service; log in as an
administrator; Docker on DSM needs `sudo`):

```bash
# find your user id and group id once
id photo-user            # → uid=1026(photo-user) gid=100(users)

sudo docker run --rm -it --user 1026:100 \
  -v /volume1/photo:/data \
  ghcr.io/henzel/framesift:latest \
  scan --source /data/Archive --low-priority

sudo docker run --rm -it --user 1026:100 -v /volume1/photo:/data ghcr.io/henzel/framesift:latest \
  classify --catalog /data/Archive/_framesift_review --low-priority --workers 2
sudo docker run --rm -it --user 1026:100 -v /volume1/photo:/data ghcr.io/henzel/framesift:latest \
  report --catalog /data/Archive/_framesift_review
sudo docker run --rm -it --user 1026:100 -v /volume1/photo:/data ghcr.io/henzel/framesift:latest \
  apply --catalog /data/Archive/_framesift_review            # dry run
sudo docker run --rm -it --user 1026:100 -v /volume1/photo:/data ghcr.io/henzel/framesift:latest \
  apply --catalog /data/Archive/_framesift_review --yes      # really move
```

**Synology DSM 7 — Container Manager (GUI):** Container Manager cannot set the user id for a
plain container, so create a **Project** with this `docker-compose.yml` (Container Manager →
Project → Create → paste):

```yaml
services:
  framesift:
    image: ghcr.io/henzel/framesift:latest
    user: "1026:100"          # your uid:gid from `id`
    volumes:
      - /volume1/photo:/data
    command: ["scan", "--source", "/data/Archive", "--low-priority"]
```

Change `command` for each step (`classify`, `report`, `apply --yes`, `undo --all --yes`,
`purge --yes`). Progress goes to `<Review>/.framesift/logs/framesift-<date>.log` (`tail -f` it),
full lists to `<Review>/.framesift/reports/`. `--low-priority` uses `nice`/`ionice` so the NAS
stays responsive; add `--cpu-shares 256` to `docker run` for an extra brake.

</details>

## Command line

```
framesift scan     --source DIR [--catalog DIR] [--delete-dir DIR] [--no-recursive] [--workers N] [--low-priority]
framesift classify --catalog DIR [--categories a,b,…] [--short-video-seconds 3] [--similar-window 60]
                   [--similar-distance 6] [--blur-threshold 12] [--dark-threshold 0.03] [--move-all-aae]
framesift report   --catalog DIR [--json] [--out DIR]
framesift apply    --catalog DIR [--categories …] [--live-photos] [--yes]
framesift undo     --catalog DIR (--last | --session ID | --category NAME | --all) [--yes]
framesift purge    --catalog DIR [--yes] [--permanent]
framesift status   --catalog DIR [--json]
```

`apply`, `undo` and `purge` are dry runs unless you add `--yes`. Console output is short (totals
and up to five examples per category); `--json` prints machine-readable summaries, and the full
lists are always written as CSV/JSON next to the catalog. Exit codes: 0 ok, 1 error, 2 usage,
3 catalog locked, 4 refused (Apple Photos library), 5 finished with skipped files.

## FAQ

**Is anything uploaded anywhere?** Photos, metadata, file paths and catalogs stay local.
The desktop app contacts GitHub only when you check for updates or request a download.
Opening Framesift and working with your archives require no internet connection.

**Where is the catalog?** `<Review>/.framesift/catalog.db` (SQLite), next to the lock file,
logs and reports. Thumbnails are cached in your user cache folder (2 GB by default, adjustable),
never inside your photo folders.

**Two machines at once?** One writer at a time: the catalog has a lock file with a heartbeat.
When the NAS is running a job, the desktop app opens the catalog read-only and shows the
progress; a stale lock from a crashed process can be taken over.

**What about HEIC?** Decoded with libheif (via `pi-heif`, LGPL) and, as a fallback, with the
bundled ffmpeg. Metadata, including the Apple ContentIdentifier that pairs Live Photos, is read
directly from the file headers without decoding.

**RAW files?** DNG previews work out of the box; other RAW formats show their embedded preview
when `exiftool` is available (bundled in the desktop builds). RAW files are never classified as
"no camera data" or "junk" on the basis of missing metadata.

**Why did a similar-shot group choose that frame?** The sharpest frame (Laplacian variance on a
small preview) wins, then the larger resolution. Change it in group mode with `K`.

**Undo after I emptied the Delete folder?** Purge is the one irreversible operation. On a local
disk the files are in the system trash; on a NAS check the shared-folder recycle bin.

**Something was skipped.** Files that cannot be read (permissions, locks, vanished) are listed in
the report and the journal page; the run continues.

## Licensing

Framesift is MIT licensed. The desktop bundles include LGPL components as separate shared
libraries (Qt / PySide6, libheif, libde265, FFmpeg) and call ffmpeg, ffprobe and exiftool as
separate processes; see [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Bug reports with the `framesift status --json` output
and a few lines of the log are the most useful thing you can send.

[Architecture](ARCHITECTURE.md) · [Changelog](CHANGELOG.md) · [Русская версия](README.ru.md)
