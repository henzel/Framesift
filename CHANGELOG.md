# Changelog

All notable changes to Framesift are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.4.0] - 2026-12-19

If you use Framesift 0.3.0 or earlier, download and install the new desktop
package once. You can check for future updates from inside Framesift.

### Added

- Check for stable desktop updates from Settings or the app menu. After confirmation,
  Framesift verifies the download, tests the new build and restarts in place.

### Changed

- Analysis uses less memory on large archives. Framesift reads a smaller set
  of catalog fields and sends work to analysis processes in batches.
- Changing the similar-photo thresholds is faster. Framesift keeps a sliding
  window of nearby frames and preserves group membership as the window advances.

## [0.3.0] - 2026-12-12

### Changed

- The start screen accepts a folder drop and offers three recent archives. The Library has
  direct media filters, a reset action, adjustable thumbnail size and contextual batch actions.
- Manual review shows decision shortcuts and a selectable inspector. Comparison shows
  pending decisions in the filmstrip and supports full-resolution zoom. Analysis shows
  selected counts and sizes. Settings groups archive paths and preferences.
- Keyboard shortcuts switch workspace sections and focus path search in Activity.

### Fixed

- Refusing an incompatible catalog now closes its SQLite connection in both writable and
  read-only modes.

## [0.2.0] - 2026-11-26

### Changed

- The desktop window has a library sidebar, responsive gallery, focused review and comparison
  screens, and a macOS icon. The app follows the system appearance and provides File and View menus.
- The Library searches filenames regardless of case. Reopening a populated catalog uses its saved
  contents and offers an explicit rescan beside search.
- Catalog opening, folder and file queries, analysis settings, journal filters, and moves run in
  the background. Thumbnail queues shed work when scrolling, and review decodes fit-sized JPEGs
  before loading full resolution on demand.
- Batch decisions report progress. In review and comparison, undo targets the journaled operation
  for the displayed decision. Failed moves leave the current review item available for retry.
- The macOS installers use Qt 6.12 and require macOS 14.4 or later.

### Fixed

- The bundled CLI starts its worker processes when analyzing an archive in parallel.

## [0.1.3] - 2026-09-27

### Fixed
- The desktop app could not open a catalog computed on the NAS: "unable to open database file".
  Inside Docker the catalog folder looks local, so the engine used SQLite's WAL journal, which
  does not work over SMB (macOS refuses it outright). The catalog now always uses the ordinary
  rollback journal, and catalogs written by 0.1.2 are converted when they are opened.
- Opening a folder on a NAS froze the desktop app for minutes: every open walked the whole folder
  over the network, Synology's `@eaDir` thumbnail folders included, looking for leftovers of
  interrupted moves between disks. That walk now runs only when Review or Delete is on another
  disk, and skips those folders; the pointer shows that the app is busy while a folder opens.
- A rescan from a desktop treated every file the NAS had scanned as changed, because the same
  file reports its modification time less precisely over SMB, and threw the NAS's analysis
  away. Modification times are now compared to the second.

## [0.1.2] - 2026-09-26

### Fixed
- Random crashes, seen mostly on Windows, after using the automatic mode. Refreshing a category's
  example thumbnails left stale entries in PySide's table of Python wrappers; once Qt reused
  that memory, the table pointed at freed objects and the heap was corrupted. The folder tree no
  longer uses `QStandardItem`, which is torn down through the same path.
- 0.1.1 was never published: its new bundle smoke test showed that the macOS app still started
  the command-line tool (the bundle took its executable, and a background-only flag that hides
  the Dock icon, from the tool) and that the Linux app could not start without PulseAudio's
  client library, which is now included.

## [0.1.1] - 2026-09-26

### Fixed
- The macOS and Windows bundles started the command-line tool instead of the app, so the app
  seemed not to open. The app and the tool were named `Framesift` and `framesift`, which is one
  file on case-insensitive file systems. The app executable is now `framesift-gui` on every
  platform (on Windows: `framesift-gui.exe`).
- Release builds now start the bundled app in a smoke test, not only the command-line tool.
- Instructions for opening the unsigned app on macOS 15 and later.

## [0.1.0] - 2026-09-25

First release.

### Added
- Folder browser for Source, Review and Delete with live counts, virtualized thumbnail grid
  (100k+ items), sort by date/name/size, photo/video filter, multi-selection actions.
- Manual review mode: keep / delete / skip / multi-level undo, video playback (Qt Multimedia
  with an ffmpeg frame fallback), Live Photo playback, zoom and pan, info panel with the
  automatic category and reason, session counters.
- Group mode for duplicate and similar-shot groups with a pre-marked best frame.
- Automatic mode: scan → classify → dry-run report → apply, with adjustable thresholds that
  re-evaluate without rescanning, pause/resume/cancel, and the "move all Live Photo videos"
  action.
- Eight categories: duplicates, screenshots, screen recordings, short videos, media without
  camera data, junk, blurry/dark, similar; report-only Live Photo videos, edited pairs and
  largest videos.
- Journal of every move with undo by last action, session, category or everything, also after
  restart and from another machine.
- Purge (the only deleting operation) to the system trash on local disks, with an explicit
  permanent-delete warning on network volumes.
- Header-only metadata readers for JPEG, PNG, WebP, GIF, TIFF/DNG, HEIC/HEIF and MOV/MP4/3GP
  (Apple MakerNote ContentIdentifier, QuickTime keys); exiftool/ffprobe as optional fallbacks.
- SQLite catalog shared between the desktop app and the CLI (for example on a NAS over SMB),
  with a heartbeat lock and per-host folder mapping.
- `framesift` CLI (`scan`, `classify`, `report`, `apply`, `undo`, `purge`, `status`) with
  dry-run defaults, JSON/CSV reports and tail-friendly logs; Docker image for
  linux/amd64 and linux/arm64.
- English and Russian interface, light and dark themes following the system.
- Desktop bundles for macOS (Apple Silicon, Intel), Windows x64 and Linux x64 (AppImage) with
  LGPL builds of ffmpeg and exiftool included.

[Unreleased]: https://github.com/henzel/framesift/compare/v0.4.0...HEAD
[0.4.0]: https://github.com/henzel/framesift/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/henzel/framesift/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/henzel/framesift/compare/v0.1.3...v0.2.0
[0.1.3]: https://github.com/henzel/framesift/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/henzel/framesift/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/henzel/framesift/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/henzel/framesift/releases/tag/v0.1.0
