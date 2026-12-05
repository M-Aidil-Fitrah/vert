#!/usr/bin/env bash
# Remove a user install made with ./install.sh. Your presets in
# ~/.config/vert are kept.
set -euo pipefail
cd "$(dirname "$0")"

if [[ ! -d build ]]; then
  echo "No build/ folder found: run this from the folder you installed from."
  exit 1
fi
ninja -C build uninstall
gtk-update-icon-cache -q -f -t "$HOME/.local/share/icons/hicolor" 2>/dev/null || true
update-desktop-database -q "$HOME/.local/share/applications" 2>/dev/null || true
echo "Vert is removed. Restart Files (nautilus -q) to drop the menu item."
