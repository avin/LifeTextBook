"""Рисунки книги 01. python _service/tools/01_clocks.py. Углы: минутная 6° за минуту, часовая 30° за час + 0,5° за минуту."""
import math
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "01-vremya/img"
ROMAN = "XII I II III IIII V VI VII VIII IX X XI".split()
DARK, BLUE, RED, GREY = "#222", "#1f5fae", "#c62828", "#666"


def pt(cx, cy, r, deg):
    a = math.radians(deg)
    return cx + r * math.sin(a), cy - r * math.cos(a)


def text(x, y, s, size=20, fill=DARK, weight="normal", anchor="middle"):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
            f'text-anchor="{anchor}">{s}</text>')


def line(x1, y1, x2, y2, w, c, cap="round"):
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{c}" stroke-width="{w}" stroke-linecap="{cap}"/>'


def angles(h, m, s=0):
    return (h % 12) * 30 + m * 0.5 + s / 120, m * 6 + s * 0.1, s * 6


def clock(cx, cy, r, h, m, s=None, digits="arabic"):
    out = [f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#fff" stroke="{DARK}" stroke-width="{r * .035:.1f}"/>']
    for i in range(60):
        big = i % 5 == 0
        a, b = pt(cx, cy, r * .95, i * 6), pt(cx, cy, r * (.86 if big else .91), i * 6)
        out.append(line(*a, *b, r * (.03 if big else .012), DARK, "butt"))
    if digits:
        for i in range(12):
            x, y = pt(cx, cy, r * .72, i * 30)
            size = r * (.2 if digits == "arabic" else .16)
            out.append(text(x, y + size * .36, str(i or 12) if digits == "arabic" else ROMAN[i], round(size, 1)))
    ah, am, asec = angles(h, m, s or 0)
    out.append(line(cx, cy, *pt(cx, cy, r * .48, ah), r * .075, DARK))
    out.append(line(cx, cy, *pt(cx, cy, r * .84, am), r * .04, BLUE))
    if s is not None:
        out.append(line(*pt(cx, cy, r * .18, asec + 180), *pt(cx, cy, r * .88, asec), r * .014, RED))
    out.append(f'<circle cx="{cx}" cy="{cy}" r="{r * .05:.1f}" fill="{DARK}"/>')
    return "".join(out)


def save(name, w, h, parts):
    (OUT / name).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="Arial, sans-serif">'
        f'<rect width="{w}" height="{h}" fill="#fff"/>' + "\n".join(parts) + "</svg>\n", encoding="utf-8", newline="\n")


def row(name, items, cols, r=95, step=250, vstep=290, **kw):
    parts = []
    for i, (h, m, title, sub) in enumerate(items):
        cx, cy = step / 2 + (i % cols) * step, 115 + (i // cols) * vstep
        parts += [clock(cx, cy, r, h, m, **kw), text(cx, cy + r + 34, title, 22, weight="bold"), text(cx, cy + r + 60, sub, 17, GREY)]
    save(name, cols * step, 115 + r + 80 + (math.ceil(len(items) / cols) - 1) * vstep, parts)


# 1. Устройство: 1:35:50
cx, cy, r, t = 400, 250, 180, (1, 35, 50)
p = [clock(cx, cy, r, *t)]
for i in range(12):
    x, y = pt(cx, cy, r + 25, i * 30)
    p.append(text(x, y + 6, str(i * 5), 17, BLUE))
ah, am, asec = angles(*t)
for a, k, x, y, anchor, c, l1, l2 in (
        (ah, .42, 602, 62, "start", DARK, "Часовая", "короткая и толстая"),
        (am, .70, 160, 446, "end", BLUE, "Минутная", "длинная"),
        (asec, .84, 160, 184, "end", RED, "Секундная", "самая тонкая")):
    q = pt(cx, cy, r * k, a)
    sx = x - 8 if anchor == "start" else x + 8
    p += [line(*q, sx, y - 6, 1.5, GREY), text(x, y, l1, 20, c, "bold", anchor), text(x, y + 23, l2, 16, GREY, "normal", anchor)]
p.append(text(cx, 502, "Синие числа снаружи: минуты. На настоящих часах их обычно нет", 17, BLUE))
save("ustrojstvo.svg", 800, 520, p)

# 2. Как ползёт часовая стрелка
row("chasovaya.svg", [(3, 0, "3:00", "ровно на тройке"), (3, 20, "3:20", "треть пути к четвёрке"),
                      (3, 40, "3:40", "две трети пути"), (4, 0, "4:00", "ровно на четвёрке")], 4)
# 3. Разговорные названия
row("nazvaniya.svg", [(5, 0, "5:00", "пять часов"), (5, 10, "5:10", "десять минут шестого"), (5, 15, "5:15", "четверть шестого"),
                      (5, 30, "5:30", "половина шестого"), (5, 45, "5:45", "без четверти шесть"), (5, 50, "5:50", "без десяти шесть")], 3)
# 4. Похожие положения
row("lovushki.svg", [(2, 55, "2:55", "ещё нет трёх"), (3, 5, "3:05", "три уже было"),
                     (2, 30, "2:30", "длинная внизу"), (6, 12, "6:12", "короткая внизу")], 4)
# 5. Римские и пустой циферблат
p = [clock(200, 180, 155, 8, 20, digits="roman"), text(200, 375, "8:20", 24, weight="bold"), text(200, 403, "римские цифры", 18, GREY),
     clock(600, 180, 155, 10, 10, digits=None), text(600, 375, "10:10", 24, weight="bold"), text(600, 403, "цифр нет, только деления", 18, GREY)]
save("rimskie.svg", 800, 425, p)

# 6. 24 часа: внутри 1–12, снаружи 13–24
cx, cy, r = 250, 225, 150
p = [clock(cx, cy, r, 7, 40)]
for i in range(12):
    x, y = pt(cx, cy, r + 28, i * 30)
    p.append(text(x, y + 7, str(i + 12 if i else "0 (24)"), 20, RED, "bold"))
p += [text(cx, 445, "Утром это 7:40, вечером 19:40", 20, weight="bold")]
save("dvadcat-chetyre.svg", 500, 465, p)

# 7. План назад: длина отрезков пропорциональна минутам
x0, k, y = 70, 5.8, 150
pts = [(0, "7:40", "подъём"), (60, "8:40", "обуться"), (65, "8:45", "выйти"), (115, "9:35", "приехать"), (130, "9:50", "вход"), (140, "10:00", "встреча")]
segs = [(0, 60, "#cfe3f7", "сборы и завтрак, 60 мин"), (60, 65, "#9bb8d3", "5"), (65, 115, "#d8ecd0", "дорога, 50 мин"),
        (115, 130, "#fbe3b4", "запас, 15"), (130, 140, "#e6d3ee", "10")]
p = []
for a, b, c, s in segs:
    p += [f'<rect x="{x0 + a * k:.1f}" y="{y}" width="{(b - a) * k:.1f}" height="56" fill="{c}" stroke="#fff" stroke-width="2"/>',
          text(x0 + (a + b) / 2 * k, y + 34, s, 16)]
for i, (a, tm, s) in enumerate(pts):
    up = i % 2 == 1
    x = x0 + a * k
    y1, y2 = (y, y - 38) if up else (y + 56, y + 94)
    p += [line(x, y1, x, y2, 1.5, GREY), text(x, y2 - 30 if up else y2 + 22, tm, 20, weight="bold"), text(x, y2 - 9 if up else y2 + 43, s, 16, GREY)]
xe, xs = x0 + 140 * k, x0
p += [line(xe, 40, xs, 40, 2.5, RED), f'<path d="M{xs - 4} 40 l16 -8 v16 z" fill="{RED}"/>', text((xs + xe) / 2, 28, "считаем справа налево, от встречи к подъёму", 17, RED)]
save("plan-nazad.svg", 960, 310, p)
