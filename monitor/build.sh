#!/usr/bin/env bash
# Gera "Futebol Quiz FC Monitor.exe" (Windows) e copia para a Area de Trabalho.
set -euo pipefail
cd "$(dirname "$0")"
uv run --no-project --with pillow python -c "
from PIL import Image
im = Image.open('icon.png').convert('RGBA')
im.save('icon.ico', sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])"
M="$(pwd -W)"
uv run --no-project --python 3.14 --with "pyinstaller>=6.16" pyinstaller --noconfirm --clean --onefile --windowed \
  --name "Futebol Quiz FC Monitor" --icon "$M/icon.ico" --add-data "$M/icon.ico;." \
  --distpath "$M/dist" --workpath "$M/build" --specpath "$M/build" "$M/futebolquizfc_monitor.py"
cp "dist/Futebol Quiz FC Monitor.exe" "$USERPROFILE/OneDrive/Desktop/Futebol Quiz FC Monitor.exe"
echo "Pronto: Futebol Quiz FC Monitor.exe na Area de Trabalho"
