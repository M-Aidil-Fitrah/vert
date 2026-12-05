#!/usr/bin/env bash
# Install Vert for the current user into ~/.local.
set -euo pipefail
cd "$(dirname "$0")"

prefix="$HOME/.local"
required=(nautilus-python python3-gobject gtk4 libadwaita ImageMagick meson)
optional=(libreoffice-writer poppler-utils python3-img2pdf)

missing=()
for pkg in "${required[@]}"; do
  rpm -q "$pkg" >/dev/null 2>&1 || missing+=("$pkg")
done
if ! rpm -q ffmpeg >/dev/null 2>&1 && ! rpm -q ffmpeg-free >/dev/null 2>&1; then
  missing+=(ffmpeg-free)
fi
if ((${#missing[@]})); then
  echo "Vert needs these packages first:"
  echo "  sudo dnf install ${missing[*]}"
  exit 1
fi

for pkg in "${optional[@]}"; do
  rpm -q "$pkg" >/dev/null 2>&1 || echo "Note: $pkg is not installed; some presets stay hidden."
done
if rpm -q ffmpeg-free >/dev/null 2>&1 && ! rpm -q ffmpeg >/dev/null 2>&1; then
  echo "Note: MP4 output needs ffmpeg from RPM Fusion (H.264)."
fi

if [[ -d build ]]; then
  meson configure build -Dprefix="$prefix" >/dev/null
else
  meson setup build --prefix="$prefix" >/dev/null
fi
meson install -C build

gtk-update-icon-cache -q -f -t "$prefix/share/icons/hicolor" 2>/dev/null || true
update-desktop-database -q "$prefix/share/applications" 2>/dev/null || true

case ":$PATH:" in
  *":$prefix/bin:"*) ;;
  *) echo "Note: add $prefix/bin to your PATH to run 'vert' from a terminal." ;;
esac

echo
echo "Vert is installed. Files must restart to show \"Convert with Vert\"."
if [[ -t 0 ]]; then
  read -r -p "Restart Files now? [y/N] " answer
  if [[ "$answer" =~ ^[Yy]$ ]]; then
    nautilus -q || true
  fi
fi
