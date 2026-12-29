"""Настоящие фото и рисунки со свободной лицензией вместо сгенерированных.

python _service/tools/find_images.py search "запрос по-английски" [--n=20] [--page=1] [--openverse] [--category]
    Ищет на Wikimedia Commons (или в Openverse: Flickr, музеи; там мало запросов в сутки, берегите). --category: запрос
    это точное имя категории Commons. Печатает номер, id, размер, лицензию, название; контактный лист кладёт
    в F:/LifeTextBook-images/found/<запрос>.jpg, смотрите его через Read.
python _service/tools/find_images.py build NN [имя ...]
    Собирает картинки из _service/images/photo/NN.json в NN-slug/img/<file>.webp (ширина 1200).
    Объект списка: {"file": "имя", "src": "<id>", "crop": [x0, y0, x1, y1], "caption": "..."}
    или {"file": "имя", "cols": 2, "aspect": 1.2, "panels": [{"src": "<id>", "caption": "подпись", "crop": [...]}]}
    crop: доли от 0 до 1, обрезка до сборки. aspect: ширина к высоте кадра, по умолчанию 1.2; кадр обрезается
    по центру. "fit": true у кадра: вписать целиком на белом поле (для рисунков).
    У источника build сам дописывает "credit": автор, лицензия, ссылка.
python _service/tools/find_images.py credits
    Пишет IMAGES.md из всех photo/*.json.

Берутся только общественное достояние, CC0, CC BY, CC BY-SA: репозиторий публичный.
"""
import hashlib
import html
import io
import json
import msvcrt
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import certifi
from PIL import Image, ImageDraw, ImageFont, ImageOps

sys.path.insert(0, str(Path(__file__).parent))
from gen_images import ROOT, compose  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
sys.stderr.reconfigure(encoding="utf-8")
STORE = Path("F:/LifeTextBook-images")
CACHE, FOUND = STORE / "webcache", STORE / "found"
PHOTO = ROOT / "_service/images/photo"
TLS = ssl.create_default_context(cafile=certifi.where())  # системный список Python на Windows бывает устаревшим
UA = "Mozilla/5.0 (compatible; image-search-script/1.0)"
FREE = re.compile(r"^(public domain|pd\b|cc0|cc by(-sa)? \d|cc-by(-sa)?-\d|by(-sa)?$|pdm$|no restrictions)", re.I)
Image.MAX_IMAGE_PIXELS = 300_000_000


def fetch(url, gap=2):
    """Кэш на диске, общая для всех процессов очередь с паузой, повторы при перегрузке."""
    for d in (CACHE, FOUND, PHOTO):
        d.mkdir(parents=True, exist_ok=True)
    path = CACHE / hashlib.sha1(url.encode()).hexdigest()
    if path.exists():
        return path.read_bytes()
    host = urllib.parse.urlsplit(url).netloc
    for attempt in range(5):
        with open(CACHE / f"{host}.lock", "a+") as lock:
            while True:
                try:
                    lock.seek(0)
                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    time.sleep(0.2)
            until = CACHE / f"{host}.until"  # сервер попросил подождать: ждут все процессы
            pause = float(until.read_text()) - time.time() if until.exists() else 0
            if pause > 45:
                raise SystemExit(f"{host} просит подождать ещё {pause:.0f} с, займитесь пока другим")
            time.sleep(max(gap, pause))
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
        try:
            data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=25, context=TLS).read()
            if b'"code":"cirrussearch-too-busy-error"' not in data[:300] and b'"code":"ratelimited"' not in data[:300]:
                tmp = path.with_suffix(f".{time.time_ns()}")
                tmp.write_bytes(data)
                tmp.replace(path)
                return data
            reason = "сервер перегружен"
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504):
                raise
            reason = f"код {e.code}"
            if e.code == 429:
                wait = e.headers.get("Retry-After", "")
                (CACHE / f"{host}.until").write_text(str(time.time() + (int(wait) if wait.isdigit() else 20)))
        except (urllib.error.URLError, TimeoutError) as e:
            reason = e
            if isinstance(getattr(e, "reason", None), ssl.SSLCertVerificationError):
                raise
        time.sleep(2 * (attempt + 1))
    raise SystemExit(f"не отвечает ({reason}): {url[:160]}")


def text(value):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", value or "")).split())


def commons(params, width=500):
    q = {"action": "query", "format": "json", "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata",
         "iiurlwidth": width, "iiextmetadatafilter": "Artist|LicenseShortName|LicenseUrl|ImageDescription", **params}
    pages = json.loads(fetch("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(q)))
    out = []
    for p in sorted(pages.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0)):
        info = (p.get("imageinfo") or [None])[0]
        if not info or not info["mime"].startswith("image/"):
            continue
        meta = {k: text(v["value"]) for k, v in info.get("extmetadata", {}).items()}
        out.append({"id": "commons:" + p["title"].removeprefix("File:"), "title": p["title"].removeprefix("File:"),
                    "about": meta.get("ImageDescription", ""), "author": meta.get("Artist") or "не указан",
                    "license": meta.get("LicenseShortName", "?"), "license_url": meta.get("LicenseUrl", ""),
                    "page": info["descriptionurl"], "size": (info["width"], info["height"]),
                    "url": info.get("thumburl") or info["url"]})
    return out


def openverse(r):
    lic = r["license"]
    name = {"cc0": "CC0", "pdm": "Public domain"}.get(lic, f"CC {lic.upper()} {r['license_version']}")
    return {"id": "openverse:" + r["id"], "title": r["title"] or "", "about": "", "author": r["creator"] or "не указан",
            "license": name, "license_url": r["license_url"], "page": r["foreign_landing_url"],
            "size": (r["width"] or 0, r["height"] or 0), "url": r["url"], "thumb": r["thumbnail"]}


def search(query, n, page, mode):
    if mode == "openverse":
        q = urllib.parse.urlencode({"q": query, "license": "by,by-sa,cc0,pdm", "page_size": min(n, 20), "page": page})
        return [openverse(r) for r in json.loads(fetch("https://api.openverse.org/v1/images/?" + q, 3.5))["results"]]
    if mode == "category":
        return commons({"generator": "categorymembers", "gcmtitle": f"Category:{query}", "gcmtype": "file", "gcmlimit": n * page})[n * (page - 1):]
    q = urllib.parse.urlencode({"q": f"{query} -filemime:pdf -filemime:djvu -filetype:video -filetype:audio", "limit": min(n * page, 100)})
    hits = json.loads(fetch("https://commons.wikimedia.org/w/rest.php/v1/search/page?" + q))["pages"][n * (page - 1):]
    order = [h["title"] for h in hits if h["title"].startswith("File:")]
    if not order:
        return []
    found = commons({"titles": "|".join(order)})
    return sorted(found, key=lambda f: order.index("File:" + f["title"]))


def show(query, n, page, mode):
    found = [f for f in search(query, n, page, mode) if FREE.match(f["license"])]
    w, h, cols = 400, 300, 4
    sheet = Image.new("RGB", (w * cols, (h + 22) * max(1, -(-len(found) // cols))), "white")
    font = ImageFont.truetype("arial.ttf", 16)

    def thumb(f):
        try:
            return load(f.get("thumb") or f["url"])
        except (Exception, SystemExit) as e:
            return e

    with ThreadPoolExecutor(4) as pool:
        thumbs = list(pool.map(thumb, found))
    for i, f in enumerate(found):
        print(f"{i + 1}. {f['id']} | {f['size'][0]}x{f['size'][1]} | {f['license']} | {f['about'][:110] or f['title'][:110]}")
        x, y = i % cols * w, i // cols * (h + 22)
        ImageDraw.Draw(sheet).text((x + 4, y + 2), str(i + 1), fill="black", font=font)
        im = thumbs[i]
        if isinstance(im, BaseException):
            print(f"   не открылась: {im}")
            continue
        im.thumbnail((w - 8, h))
        sheet.paste(im, (x + 4, y + 22))
    if not found:
        return print("ничего не найдено")
    out = FOUND / (re.sub(r"\W+", "-", f"{query}-{mode}-{page}").strip("-").lower() + ".jpg")
    sheet.save(out, quality=82)
    print(f"лист: {out.as_posix()}")


def load(url):
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(fetch(url, 0.3)))).convert("RGBA")
    white = Image.new("RGBA", im.size, "white")
    return Image.alpha_composite(white, im).convert("RGB")


def source(part):
    kind, _, key = part["src"].partition(":")
    if kind == "commons":
        found = commons({"titles": "File:" + key}, 1280)
    else:
        found = [openverse(json.loads(fetch(f"https://api.openverse.org/v1/images/{key}/", 3.5)))]
    if not found:
        raise SystemExit(f"нет такого файла: {part['src']}")
    f = found[0]
    if not FREE.match(f["license"]):
        raise SystemExit(f"лицензия не подходит: {part['src']}: {f['license']}")
    part["credit"] = {k: f[k] for k in ("title", "author", "license", "license_url", "page")}
    im = load(f["url"])
    if c := part.get("crop"):
        im = im.crop((round(c[0] * im.width), round(c[1] * im.height), round(c[2] * im.width), round(c[3] * im.height)))
    if im.width < 380:
        print(f"   мелкая ({im.width}x{im.height}): {part['src']}")
    return im


def build(nn, names):
    path = PHOTO / f"{nn}.json"
    items = json.loads(path.read_text(encoding="utf-8"))
    img = next(ROOT.glob(f"{nn}-*")) / "img"
    img.mkdir(exist_ok=True)
    for item in items:
        if names and item["file"] not in names:
            continue
        if panels := item.get("panels"):
            size = (900, round(900 / item.get("aspect", 1.2)))
            ims = [ImageOps.pad(source(p), size, color="white") if p.get("fit") else ImageOps.fit(source(p), size) for p in panels]
            out = compose(ims, [p.get("caption") for p in panels], item.get("cols") or (2 if len(panels) in (2, 4) else 3))
        else:
            im = source(item)
            out = compose([im], [item["caption"]], 1) if item.get("caption") else im
            out.thumbnail((1200, 1000))
        quality = 82
        while True:
            out.save(img / f"{item['file']}.webp", quality=quality, method=6)
            if (img / f"{item['file']}.webp").stat().st_size < 300_000 or quality < 50:
                break
            quality -= 8
        print(f"готово: {(img / item['file']).as_posix()}.webp {out.width}x{out.height}")
    path.write_text(json.dumps(items, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def credits():
    lines = ["# Авторы изображений", "",
             "Фотографии и рисунки из этого списка сделаны другими людьми. У каждого изображения своя лицензия, указанная рядом; "
             "лицензия книг на них не распространяется. Изображения уменьшены, часть обрезана и собрана в ряд с подписями. "
             "Если в составной картинке есть хотя бы один кадр CC BY-SA, она целиком распространяется на условиях CC BY-SA.", ""]
    for path in sorted(PHOTO.glob("*.json")):
        book = next(ROOT.glob(f"{path.stem}-*"))
        title = (book / "README.md").read_text(encoding="utf-8").splitlines()[0].lstrip("# ")
        lines += [f"## {title}", ""]
        for item in json.loads(path.read_text(encoding="utf-8")):
            parts = item.get("panels") or [item]
            lines.append(f"- [{item['file']}.webp]({book.name}/img/{item['file']}.webp)")
            for p in parts:
                c = p["credit"]
                clean = lambda s: re.sub(r"([\[\]*_<>|])", r"\\\1", s)  # noqa: E731
                lic = f"[{c['license']}]({c['license_url']})" if c["license_url"] else c["license"]
                lines.append(f"  - [{clean(c['title'])}]({c['page'].replace('(', '%28').replace(')', '%29')}), {clean(c['author'][:120])}, {lic}")
        lines.append("")
    (ROOT / "IMAGES.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opts = dict(a[2:].partition("=")[::2] for a in sys.argv[1:] if a.startswith("--"))
    if args[:1] == ["search"]:
        mode = "openverse" if "openverse" in opts else "category" if "category" in opts else "commons"
        show(" ".join(args[1:]), int(opts.get("n", 20)), int(opts.get("page", 1)), mode)
    elif args[:1] == ["build"]:
        build(args[1], args[2:])
    elif args[:1] == ["credits"]:
        credits()
    else:
        print(__doc__)
