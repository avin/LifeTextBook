"""Собирает сайт: python _service/site/build.py ПАПКА [ключи mkdocs build]. Папка должна лежать вне репозитория.

В ПАПКА/src попадают страницы, приведённые к разметке MkDocs, и меню; в ПАПКА/out готовый сайт. Сами книги не меняются.
Движок знает только про src, поэтому его можно заменить, не трогая книги.
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
NAV = re.compile(r"\n*<!-- nav -->.*\Z", re.S)
LINK = re.compile(r"\[([^]]+)\]\(([^)\s#]+\.md)\)")
ITEM = re.compile(r" *(?:[-*]|\d+\.) +(?=\S)")


def book_nav(slug):
    """Порядок и названия страниц берутся из «Содержания» книги, вложенность из папок."""
    text = NAV.sub("", (ROOT / slug / "README.md").read_text(encoding="utf-8"))
    sections = {slug: [f"{slug}/README.md"]}
    for label, href in LINK.findall(text.split("## Содержание", 1)[1]):
        path = f"{slug}/{href}"
        folder, name = path.rsplit("/", 1)
        if name == "README.md":
            sections[folder] = [path]
            sections[folder.rsplit("/", 1)[0]].append({label: sections[folder]})
        else:
            sections[folder].append({label: path})
    return sections[slug]


def site_nav():
    """Разделы и книги берутся с главной страницы."""
    nav = [{"Все книги": "README.md"}]
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    for line in text.split("## Все книги", 1)[1].split("\n## ", 1)[0].splitlines():
        if line.startswith("### "):
            group = []
            nav.append({line[4:].strip(): group})
        elif m := LINK.search(line):
            group.append({m[1]: book_nav(m[2].split("/")[0])})
    return nav


def convert(text):
    """MkDocs требует пустую строку перед списком и по четыре пробела на уровень вложенности, GitHub нет."""
    out, stack, fence, prev = [], [], False, ""
    for line in NAV.sub("\n", text).split("\n"):
        indent = len(line) - len(line.lstrip(" "))
        if line.strip():
            item = None if fence else ITEM.match(line)
            if not fence and (item or not prev.strip()):
                while stack and indent < stack[-1]:
                    stack.pop()
            if item:
                if not stack and prev.strip() and not in_list:
                    out.append("")
                line = "    " * len(stack) + line[indent:]
                stack.append(len(item[0]))
            elif stack:
                line = "    " * len(stack) + line[min(indent, stack[-1]):]
            in_list = bool(stack)
            if line.lstrip(" >").startswith("```"):
                fence = not fence
        out.append(line)
        prev = line
    # Соседние цитаты MkDocs склеивает в одну, комментарий их разделяет.
    return re.sub(r"(?m)^(>.*)\n\n(?=>)", r"\1\n\n<!-- -->\n\n", "\n".join(out))


def main():
    target = Path(sys.argv[1]).resolve()
    if target.is_relative_to(ROOT):
        sys.exit("папка сборки должна лежать вне репозитория")
    src, docs = target / "src", target / "src/docs"
    shutil.rmtree(docs, ignore_errors=True)
    for path in [ROOT / "README.md", *sorted(ROOT.glob("[0-9][0-9]-*/**/*"))]:
        if not path.is_file():
            continue
        copy = docs / path.relative_to(ROOT)
        copy.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix == ".md":
            copy.write_text(convert(path.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
        else:
            shutil.copyfile(path, copy)
    shutil.copytree(HERE / "assets", docs / "assets")
    shutil.copytree(HERE / "overrides", src / "overrides", dirs_exist_ok=True)
    base = (HERE / "mkdocs.yml").read_text(encoding="utf-8")
    nav = json.dumps(site_nav(), ensure_ascii=False)  # JSON годится как YAML
    (src / "mkdocs.yml").write_text(f"{base}\nnav: {nav}\n", encoding="utf-8")
    out = target / "out"
    subprocess.run([sys.executable, "-m", "mkdocs", "build", "--strict", "-f", str(src / "mkdocs.yml"), "-d", str(out), *sys.argv[2:]],
                   cwd=src, check=True)
    subprocess.run([sys.executable, "-m", "pagefind", "--site", str(out), "--glob", "[0-9][0-9]-*/**/*.html",
                    "--root-selector", "article.md-content__inner"], check=True)


main()
