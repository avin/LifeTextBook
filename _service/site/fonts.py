"""Готовит assets/fonts из пакетов Fontsource. Нужен, только если меняется набор шрифтов.

    npm i --ignore-scripts @fontsource-variable/inter … (пакеты из FONTS)
    pip install fonttools brotli
    python _service/site/fonts.py ПУТЬ/node_modules

Берёт кириллицу и латиницу, обычное и курсивное начертания. Для списка в настройках делает крошечные файлы,
где есть только буквы названия: иначе открытие окошка загружало бы все шрифты сразу.
"""
import re
import shutil
import sys
from pathlib import Path

from fontTools import subset

FONTS = {  # пакет: (название, запасной вариант)
    "@fontsource-variable/inter": ("Inter", "sans-serif"),
    "@fontsource-variable/open-sans": ("Open Sans", "sans-serif"),
    "@fontsource/pt-sans": ("PT Sans", "sans-serif"),
    "@fontsource/andika": ("Andika", "sans-serif"),
    "@fontsource-variable/literata": ("Literata", "serif"),
    "@fontsource/pt-serif": ("PT Serif", "serif"),
    "@fontsource-variable/lora": ("Lora", "serif"),
    "@fontsource-variable/source-serif-4": ("Source Serif", "serif"),
    "@fontsource-variable/merriweather": ("Merriweather", "serif"),
}
SHEETS = {"variable": ["wght.css", "wght-italic.css"], "static": ["400.css", "400-italic.css", "700.css", "700-italic.css"]}

modules, target = Path(sys.argv[1]), Path(__file__).resolve().parent / "assets/fonts"
shutil.rmtree(target, ignore_errors=True)
target.mkdir(parents=True)
css = ["/* Создан fonts.py, руками не править. Браузер загружает только выбранный шрифт и только нужные алфавиты. */"]
for package, (title, fallback) in FONTS.items():
    slug, base = package.rsplit("/", 1)[1], modules / package
    for sheet in SHEETS["variable" if "variable" in package else "static"]:
        for face in re.findall(r"@font-face \{.*?\}", (base / sheet).read_text(encoding="utf-8"), re.S):
            file = re.search(r"files/([\w-]+\.woff2)", face)[1]
            if not re.match(rf"{slug}-(cyrillic|latin|latin-ext)-(wght|\d+)-", file):
                continue
            shutil.copyfile(base / "files" / file, target / file)
            pick = lambda name: re.search(rf"{name}: ([^;]+);", face)[1]
            css.append(f'@font-face {{ font-family: "Read {title}"; font-style: {pick("font-style")}; font-weight: {pick("font-weight")}; '
                       f'font-display: swap; src: url("{file}") format("woff2"); unicode-range: {pick("unicode-range")}; }}')
    source = next(base.glob("files/*-latin-wght-normal.woff2"), None) or base / f"files/{slug}-latin-400-normal.woff2"
    subset.main([str(source), f"--text={title}", "--flavor=woff2", "--name-IDs=", f"--output-file={target / f'{slug}-name.woff2'}"])
    css.append(f'@font-face {{ font-family: "Name {title}"; src: url("{slug}-name.woff2") format("woff2"); }}')
    css.append(f'[data-read-font="{slug}"] .md-content .md-typeset {{ font-family: "Read {title}", {fallback}; }}')
    shutil.copyfile(base / "LICENSE", target / f"{slug}-LICENSE.txt")
(target / "fonts.css").write_text("\n".join(css) + "\n", encoding="utf-8", newline="\n")
print(len(list(target.glob("*.woff2"))), "файлов,", sum(p.stat().st_size for p in target.iterdir()) // 1024, "КБ")
