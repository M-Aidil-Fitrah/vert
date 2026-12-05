#!/usr/bin/env bash
# Build the round app icons from the white wordmark.
# Usage: tools/make-icons.sh   (run from the repository root)
set -euo pipefail

src=data/logo/vert-wordmark.png
app_id=io.github.M_Aidil_Fitrah.Vert
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# Cut the "V" (with its leaf) out of the wordmark and drop the start of the "e".
magick "$src" -crop 425x345+0+0 +repage \
  \( +clone -alpha extract -fill black \
     -draw "polygon 300,345 322,112 352,86 425,55 425,345" \) \
  -alpha off -compose CopyOpacity -composite -trim +repage "$work/v.png"

# Master icon at 1024px: dark disc, thin light rim on top, centered V.
size=1024
mark=$((size * 54 / 100))
magick -size ${size}x${size} xc:none \
  -fill '#262624' -draw "circle $((size/2)),$((size/2)) $((size/2)),4" \
  \( -size ${size}x${size} xc:none -fill none -stroke 'rgba(255,255,255,0.10)' -strokewidth 6 \
     -draw "arc 6,6 $((size-6)),$((size-6)) 200 340" \) -composite \
  \( "$work/v.png" -resize ${mark}x${mark} \) -gravity center -geometry +$((size*2/100))+0 \
  -composite "$work/master.png"

for px in 16 24 32 48 64 128 256 512; do
  dir=data/icons/hicolor/${px}x${px}/apps
  mkdir -p "$dir"
  magick "$work/master.png" -filter Lanczos -resize ${px}x${px} -strip "$dir/$app_id.png"
done
echo "icons written to data/icons/hicolor"
