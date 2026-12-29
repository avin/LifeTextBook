"""Контактный лист: python _service/tools/sheet.py выход.png картинка... Быстрый отбор; принятую картинку всё равно смотрите в полном размере."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

out, *files = sys.argv[1:]
W, H, cols = 800, 533, 2
sheet = Image.new("RGB", (W * cols, (H + 24) * -(-len(files) // cols)), "white")
for i, f in enumerate(files):
    im = Image.open(f).convert("RGB")
    im.thumbnail((W, H))
    x, y = i % cols * W, i // cols * (H + 24)
    ImageDraw.Draw(sheet).text((x + 8, y + 6), Path(f).stem, fill="black")
    sheet.paste(im, (x, y + 24))
sheet.save(out)
