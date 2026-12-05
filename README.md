# Vert

Vert converts files straight from the GNOME Files context menu. Right-click a
file, choose **Convert with Vert**, and pick a format from the ring menu that
opens at your pointer. A small settings app lets you create and tune the
presets behind each format.

> Status: work in progress, not ready for daily use yet.

## Requirements

- Fedora 44 with GNOME (Wayland)
- `nautilus-python`, `python3-gobject`, `gtk4`, `libadwaita`, `meson`
- Conversion backends: `ffmpeg`, `ImageMagick`, and optionally
  `libreoffice`, `poppler-utils`, `python3-img2pdf`

## Install

```bash
./install.sh
```

## Uninstall

```bash
./uninstall.sh
```

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
