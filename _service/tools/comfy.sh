#!/bin/bash
# Локальный генератор картинок для gen_images.py --local. Своя папка данных, настройки основного ComfyUI не трогает.
D=F:/LifeTextBook-images
cd /f/ComfyUI-Anime/ComfyUI_windows_portable && exec ./python_embeded/python.exe -s ComfyUI/main.py --port 8199 --listen 127.0.0.1 \
  --disable-auto-launch --disable-api-nodes --output-directory $D/output --input-directory $D/input --temp-directory $D/temp \
  --user-directory $D/user --database-url "sqlite:///$D/user/comfyui.db"
