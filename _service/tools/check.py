"""Проверка книг. python _service/tools/check.py [NN-slug ...]; без аргументов: сводка по всем."""
import re
import sys
from pathlib import Path
from urllib.parse import unquote

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[2]
PLAN = (ROOT / "_service/PLAN.md").read_text(encoding="utf-8")
BOOKS = {m[1]: int(m[2]) for m in re.finditer(r"\| `(\d\d-[\w-]+)` \|[^|]+\| (\d+) \|", PLAN)}
NAV = re.compile(r"\n*<!-- nav -->.*\Z", re.S)

COUNTRY = re.compile(r"росси[йяюеи]|россиян|\bРФ\b|наш(?:ей|а|у) стран|отечественн", re.I)
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2705\u274C\u2757\u26A0]")
CLICHE = re.compile(
    r"важно отметить|стоит отметить|следует отметить|следует помнить|в современном мире|в наше время|"
    r"давайте разбер|играет важную роль|не секрет, что|как известно|в заключение|подвед[её]м итог|"
    r"итоги главы|домашнее задание|контрольные вопросы|не просто [^.,]{2,40}, а ", re.I)
NO_YO = re.compile(
    r"\b(?:еще|ее|нее|счет|счетом|счете|счетчик\w*|расчет\w*|учет\w{0,3}|отчет\w*|зачет\w*|платеж|прием|объем\w{0,3}|"
    r"идет|пойдет|придет|найдет|дает|живет|ведет|несет|четк\w+|надежн\w+|теплый|теплая|зеленый|желтый|черный|"
    r"твердый|серьезн\w+|причем|заем|заемщик\w*|съемн\w+|определенн\w+|партнер\w*|ребенок|вперед)\b", re.I)
TY = re.compile(r"\b(?:ты|тебя|тебе|тобой|твой|твоя|твоё|твои)\b", re.I)


def strip_code(text):
    text = re.sub(r"```.*?```", lambda m: "\n" * m[0].count("\n"), text, flags=re.S)
    return re.sub(r"`[^`\n]*`", "", text)


def slugify(title):
    title = re.sub(r"[*_`]|\[([^]]*)\]\([^)]*\)", r"\1", title).strip().lower()
    return re.sub(r"\s", "-", re.sub(r"[^\w\s-]", "", title))


def anchors(path):
    text = strip_code(path.read_text(encoding="utf-8"))
    return {slugify(m[1]) for m in re.finditer(r"^#{1,6} (.+)$", text, re.M)}


def check(slug):
    base, errors, warns, words = ROOT / slug, [], [], 0
    pages = sorted(p for p in base.rglob("*.md"))
    readme = base / "README.md"
    linked, used = set(), set()
    if not readme.exists():
        errors.append("нет README.md")
    for p in pages:
        rel = p.relative_to(base).as_posix()
        raw = NAV.sub("\n", p.read_text(encoding="utf-8"))
        text = strip_code(raw)
        n = len(re.findall(r"[А-Яа-яЁё]+(?:-[А-Яа-яЁё]+)*", raw))
        words += n
        if raw.count("```") % 2:
            errors.append(f"{rel}: незакрытый блок кода")
        if len(re.findall(r"^# ", text, re.M)) != 1:
            errors.append(f"{rel}: должен быть ровно один заголовок #")
        levels = [len(m) for m in re.findall(r"^(#+) ", text, re.M)]
        if any(b - a > 1 for a, b in zip(levels, levels[1:])):
            errors.append(f"{rel}: пропущен уровень заголовка")
        if p != readme and n < 250:
            warns.append(f"{rel}: коротко, {n} слов")
        if n > 3500:
            warns.append(f"{rel}: длинно, {n} слов, подумайте о разбиении")
        for i, line in enumerate(raw.split("\n"), 1):
            for rx, name in ((COUNTRY, "названа страна"), (EMOJI, "эмодзи"), (re.compile(r"\bTODO\b|\bTBD\b"), "заглушка")):
                if m := rx.search(line):
                    errors.append(f"{rel}:{i}: {name}: {m[0]}")
        for i, line in enumerate(text.split("\n"), 1):
            clean = re.sub(r"<[^>]+>|\]\([^)]*\)|https?://\S+", "", line)
            if m := CLICHE.search(clean):
                warns.append(f"{rel}:{i}: штамп: {m[0]}")
            if m := NO_YO.search(clean):
                errors.append(f"{rel}:{i}: без «ё»: {m[0]}")
            if re.search(r"[а-яё»)] - [а-яё«(]", clean, re.I):
                errors.append(f"{rel}:{i}: дефис вместо тире")
            if re.search(r'"[А-Яа-яЁё]|[А-Яа-яЁё]"', clean):
                errors.append(f"{rel}:{i}: прямые кавычки")
            if m := TY.search(re.sub(r"«[^»]*»", "", clean)):
                warns.append(f"{rel}:{i}: обращение на «ты»: {m[0]}")
        for m in re.finditer(r"!\[([^]]*)\]\(([^)\s]+)\)", text):
            used.add((p.parent / unquote(m[2])).resolve())
            if len(m[1].split()) < 5:
                errors.append(f"{rel}: слишком короткий alt у {m[2]}")
        for m in re.finditer(r"\]\(([^)\s]+)\)", text):
            url = unquote(m[1])
            if re.match(r"[a-z]+:", url):
                continue
            path, _, frag = url.partition("#")
            target = (p.parent / path).resolve() if path else p
            if not target.is_relative_to(base):
                parts = target.relative_to(ROOT).parts if target.is_relative_to(ROOT) else ()
                if len(parts) != 2 or parts[0] not in BOOKS or parts[1] != "README.md":
                    errors.append(f"{rel}: недопустимая внешняя ссылка {url}")
                continue
            if not target.is_file():
                errors.append(f"{rel}: битая ссылка {url}")
            elif frag and target.suffix == ".md" and frag not in anchors(target):
                errors.append(f"{rel}: нет якоря {url}")
            if p == readme:
                linked.add(target)
    for p in pages:
        if p != readme and p.resolve() not in linked:
            errors.append(f"README.md не ссылается на {p.relative_to(base).as_posix()}")
    for f in sorted((base / "img").glob("*")):
        if f.resolve() not in used:
            errors.append(f"img/{f.name}: картинка нигде не вставлена")
        if f.stat().st_size > 400_000:
            warns.append(f"img/{f.name}: тяжёлая, {f.stat().st_size // 1024} КБ")
    target = BOOKS.get(slug, 0) * 1200
    if words < target * 0.85:
        warns.append(f"объём {words} слов меньше ориентира {target}")
    if words > target * 1.4:
        warns.append(f"объём {words} слов больше ориентира {target}")
    return errors, warns, words, target, len(pages)


detail = [a.strip("/\\") for a in sys.argv[1:]]
failed = False
for slug in detail or BOOKS:
    if not (ROOT / slug).exists():
        print(f"{slug}: нет папки")
        continue
    errors, warns, words, target, pages = check(slug)
    failed |= bool(errors)
    print(f"{slug}: страниц {pages}, слов {words} из {target}, ошибок {len(errors)}, предупреждений {len(warns)}")
    if detail:
        for e in errors:
            print("  ОШИБКА", e)
        for w in warns:
            print("  внимание", w)
sys.exit(failed)
