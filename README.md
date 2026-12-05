# Vert

Vert converts files straight from the GNOME Files context menu. Right-click a
file, choose **Convert with Vert**, and pick a format from the ring menu that
opens at your pointer. A small settings app lets you create and tune the
presets behind each format.

- Audio: MP3, AAC, OGG, FLAC, WAV (also from video)
- Video: MP4, WebM, MKV, GIF, smaller MP4
- Images: JPG, PNG, WebP, ICO, shrink by half, images to PDF
- Documents: Office files to PDF, PDF pages to PNG

Originals are never overwritten or deleted permanently.

## Requirements

- Fedora 44 with GNOME (Wayland)
- Required packages:

  ```bash
  sudo dnf install nautilus-python python3-gobject gtk4 libadwaita ImageMagick meson ffmpeg-free
  ```

- Optional, for more presets:

  ```bash
  sudo dnf install libreoffice-writer libreoffice-calc libreoffice-impress poppler-utils python3-img2pdf
  ```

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
menu item appears. Open **Vert** from the app grid to edit presets.

## Uninstall

```bash
./uninstall.sh
```

Your presets in `~/.config/vert` are kept.

## Development

```bash
pytest                      # unit and conversion tests
meson setup build && meson test -C build   # desktop file and metadata checks
```

### Manual checks before a release

1. Right-click a `.jpg` in Files: **Convert with Vert** appears; on a folder or a
   `.txt` it does not.
2. The ring opens at the pointer with the desktop visible behind it; hover turns
   a segment green; Esc closes it.
3. Pick PNG: the progress window shows the file, then closes by itself.
4. Convert three audio files plus one broken file: three finish, one shows an
   error with **Show log**, the window stays open.
5. Convert `photo.png` with *Shrink 50%*: `photo (1).png` is created and the
   original is unchanged.
6. In the app, fold and unfold a category, edit a preset name, restart the app:
   the change is still there.
7. With the system language set to Indonesian the interface is in Indonesian.

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
