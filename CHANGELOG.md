# Changelog

All notable changes to this project are documented here.

## [Unreleased]

## [0.5.0] - 2026-12-06

### Added
- Remove metadata from photos, PDFs, audio and video, and Office or OpenDocument files, without re-encoding. The result is saved as `name-clean.ext` and the original is left alone.

## [0.4.1] - 2026-12-06

### Fixed
- "Restart Vert" after an update waits for the old window to close, so the new version always opens.
- "Open folder" on a notification works reliably when Vert was not running.
- Right-clicking in Files never waits for the converter checks.
- Moving the original after converting never replaces a file that appears at the same moment.
- WhatsApp compression finds the length of live recordings and raw video, so the size target holds.
- Even out volume works on AIFF files.
- Updating removes files the new version no longer uses, and a failed install puts the previous files back.
- Faint text is easier to read in both styles.

## [0.4.0] - 2026-12-06

### Added
- Update Vert from inside the app: it checks GitHub releases, shows what changed and installs the new version with one button.
- "What's new" window after an update.
- Size before and after each conversion, in the progress window and in History.
- Cancel a single file in the progress window.
- First-run guide.
- Light style that follows the system setting.
- "Convert again" in the Files menu with your last preset.
- Ring shortcuts: keys 1 to 8, or type a format's name.
- Open folder and Undo buttons on notifications, even when Vert is closed.
- Search box in the preset sidebar.

### Fixed
- Built-in presets added by newer releases now appear for people who already use Vert; presets you deleted stay deleted.

## [0.3.0] - 2026-12-06

### Added
- Compress any files and folders to ZIP; extract ZIP, 7z, RAR and tar archives into a new folder.
- PDF: split into pages, rotate, convert to Word, protect with a password (AES-256).
- Images: SVG to PNG, to AVIF, HEIC to JPG.
- Spreadsheets to CSV and CSV to Excel.
- Starred presets lead the format ring.
- History page with Open and Undo for the last 50 conversions.
- Export and import presets.
- Option to convert without the progress window (notification only).
- Drop files onto the settings window to open the format ring.
- Tests run on GitHub Actions for every push.

### Changed
- The Install button opens a terminal that runs the install command.
- Folders and files of any type can be selected in Files.

### Fixed
- Choosing a preset while the General page is shown now opens the preset.

## [0.2.0] - 2026-12-05

### Added
- Markdown to PDF, HTML and Word; plain text to PDF and Word.
- PDF tools: merge several PDFs, compress a PDF, PDF to text.
- Video and audio: compress for WhatsApp (under 16 MB), remove sound, even out volume.
- WebP to JPG and WebP to PNG presets.
- Install and Copy command buttons for missing tools.

### Changed
- The settings app opens on the General page.
- Presets can require a minimum number of files or specific extensions.

## [0.1.0] - 2026-12-05

### Added
- "Convert with Vert" item in the GNOME Files context menu.
- Format ring that opens at the pointer and lists only presets that fit the selected files.
- 18 default presets for audio, video, images, office documents and PDF files.
- Parallel conversions with a progress window, error log and a notification when done.
- Settings app with a collapsible preset tree, preset editor and general settings.
- Output names from templates; existing files are never overwritten.
- After-conversion actions: keep, move to Trash or move to a folder.
- Indonesian translation.
- `install.sh` and `uninstall.sh` for a user install in `~/.local`.
