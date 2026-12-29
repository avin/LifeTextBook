"""Навигация внизу страниц по порядку оглавления. python _service/tools/nav.py NN-slug ... Повторный запуск безопасен."""
import os
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[2]
NAV = re.compile(r"\n*<!-- nav -->.*\Z", re.S)

for slug in sys.argv[1:]:
    base = ROOT / slug.strip("/\\")
    readme = base / "README.md"
    text = NAV.sub("\n", readme.read_text(encoding="utf-8"))
    order = []
    for m in re.finditer(r"\]\(([^)\s#]+\.md)", text.split("## Содержание", 1)[1]):
        p = (base / m[1]).resolve()
        if p.is_relative_to(base) and p != readme and p not in order:
            order.append(p)

    def link(label, src, dst):
        title = re.search(r"^# (.+)$", dst.read_text(encoding="utf-8"), re.M)[1]
        rel = Path(os.path.relpath(dst, src.parent)).as_posix()
        return f"[{label}{title}]({rel})" if label else f"[Содержание]({rel})"

    for i, p in enumerate(order):
        parts = []
        if i:
            parts.append(link("← ", p, order[i - 1]))
        parts.append(link("", p, readme))
        if i + 1 < len(order):
            parts.append(link("Дальше: ", p, order[i + 1]) + " →")
        body = NAV.sub("", p.read_text(encoding="utf-8")).rstrip()
        p.write_text(f"{body}\n\n<!-- nav -->\n\n---\n\n{' · '.join(parts)}\n", encoding="utf-8", newline="\n")
    readme.write_text(f"{text.rstrip()}\n\n<!-- nav -->\n\n---\n\n[Все книги серии](../README.md)\n", encoding="utf-8", newline="\n")
    print(f"{slug}: {len(order)} страниц")
