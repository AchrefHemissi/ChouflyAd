#!/bin/bash
# Draws one wireframe as a PNG into ../img, with headless Chrome or Chromium:
#   CHROME=/path/to/chrome docs/vision/wireframes/shot.sh 1-editor 1600 1000
# The sizes used: 1-editor 1600x1076, 2-start 1600x920, 3-tracks-clips 1600x870, 4-transitions 1600x820,
# 5-assistant 1600x1024, 6-phone 1600x900, 7-how-made 1600x740, 8-simple 1600x630. The font is Inter.
cd "$(dirname "$0")"
"${CHROME:-chromium}" --headless=new --no-sandbox --disable-gpu --hide-scrollbars --force-device-scale-factor=1 \
  --screenshot="../img/$1.png" --window-size="$2,$3" "file://$PWD/$1.html"
