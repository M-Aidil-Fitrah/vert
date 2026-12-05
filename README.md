<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/vert-wordmark-light.png">
    <img src=".github/assets/vert-wordmark-dark.png" alt="Vert" width="220">
  </picture>
</p>

<p align="center">Convert files straight from the GNOME Files context menu.</p>

---

Vert is a file converter for Fedora with GNOME. Right-click one or more files in
Files, choose **Convert with Vert**, and a ring of formats opens right at your
pointer. Pick one and Vert converts in the background, with a small progress
window and a notification when it is done. A dark settings app lets you tune
every preset: quality, output names, where results go and what happens to the
original.

It only shows formats that fit the files you selected, never overwrites an
existing file, and never deletes an original permanently.

## What it converts

| From | To |
|---|---|
| Audio | MP3, AAC (m4a), OGG, FLAC, WAV, even out the volume |
| Video | MP4, WebM, MKV, GIF, smaller MP4, WhatsApp-sized MP4 (under 16 MB), remove sound, audio formats |
| Images (JPG, PNG, WebP, HEIC, GIF, …) | JPG, PNG, WebP, ICO, half size, PDF; WebP back to JPG or PNG |
| Office documents (DOCX, ODT, PPTX, XLSX, …) | PDF |
| PDF | PNG per page, plain text, smaller PDF, several PDFs merged into one |
| Markdown | PDF, HTML, Word (DOCX) |
| Plain text | PDF, Word (DOCX) |

## How it works

```mermaid
flowchart LR
    A["Right-click files<br/>in GNOME Files"] --> B["Convert with Vert"]
    B --> C{"Format ring<br/>at the pointer"}
    C -- "Esc / click away" --> X["Closed, nothing changes"]
    C -- "pick a format" --> D["Conversion jobs<br/>run in parallel"]
    D --> E["ffmpeg · ImageMagick · LibreOffice<br/>poppler · Ghostscript · pandoc"]
    E --> F["New file next to the original<br/>name (1).ext if taken"]
    D --> G["Progress window<br/>and notification"]
    S["Vert settings app"] -- "edit presets" --> P[("~/.config/vert<br/>presets.json")]
    P -. "which formats appear" .-> C
    P -. "quality, names, after-actions" .-> D
```

## Requirements

- Fedora 44 with GNOME (Wayland)
- Required packages:

  ```bash
  sudo dnf install nautilus-python python3-gobject gtk4 libadwaita ImageMagick meson ffmpeg-free
  ```

- Optional, for more presets:

  ```bash
  sudo dnf install libreoffice-writer libreoffice-calc libreoffice-impress poppler-utils python3-img2pdf ghostscript pandoc
  ```

  Missing tools are listed on the **General** page of the app, each with an
  **Install** button (through GNOME Software) and a **Copy command** button.

- MP4 (H.264) output needs the full `ffmpeg` from
  [RPM Fusion](https://rpmfusion.org/Configuration); `ffmpeg-free` covers the
  other formats.

## Install

```bash
git clone https://github.com/M-Aidil-Fitrah/vert.git
cd vert
./install.sh
```

Vert installs into `~/.local`. Restart Files afterwards (`nautilus -q`) so the
menu item appears, then open **Vert** from the app grid to edit presets.

## Uninstall

```bash
./uninstall.sh
```

Your presets in `~/.config/vert` are kept.

## Development

```bash
pytest                                      # unit and real conversion tests
meson setup build && meson test -C build    # desktop file and metadata checks
```

### Manual checks before a release

1. Right-click a `.jpg` in Files: **Convert with Vert** appears; on a folder or a
   `.csv` it does not.
2. The ring opens at the pointer with the desktop visible behind it; hover turns
   a segment green; Esc or switching windows closes it.
3. Pick PNG: the progress window shows the file, then closes by itself.
4. Convert three audio files plus one broken file: three finish, one shows an
   error with **Show log**, the window stays open.
5. Convert `photo.png` with *Shrink 50%*: `photo (1).png` is created and the
   original is unchanged.
6. In the app, fold and unfold a category, edit a preset name, restart the app:
   the change is still there.
7. With the system language set to Indonesian the interface is in Indonesian.
8. Select two PDFs: the ring offers **Merge**; with one PDF it does not.
9. The app opens on **General**; a missing tool shows **Install** and **Copy command**.

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
