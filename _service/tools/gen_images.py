"""Растровые иллюстрации: локальная FLUX 3 Klein (по умолчанию) или Codex CLI.

python _service/tools/gen_images.py NN [имя ...] [--variants=4] [--force] [--codex]

Читает _service/images/NN.json, кладёт NN-slug/img/<file>.webp (ширина 1200). Готовые файлы пропускает, --force перерисовывает.
Объект списка:
  file      имя без расширения
  prompt    описание по-английски, одна сцена
  panels    вместо prompt: 2-6 кадров [{"prompt": ..., "caption": "подпись", "seed": 3}], каждый рисуется отдельно,
            сборку и подписи (точные, шрифтом) делает скрипт. "cols": сколько кадров в ряду, по умолчанию 2 или 3
  caption   подпись под одиночной картинкой, обычно не нужна
  seed      номер выбранного варианта
  ref       имя готовой картинки из img/, которую надо исправить (prompt говорит, что изменить)
  codex     true: картинку рисует только Codex (сложная механика, руки, первая помощь), локальный запуск её пропускает

--variants=4: рисует варианты с seed 1..4 в F:/LifeTextBook-images/variants/NN/ и контактный лист <file>.png рядом, в книгу не кладёт.
  Выбрали: впишите seed в JSON (у кадров свой у каждого) и запустите без --variants, результат повторится.
Локально картинка около 10 секунд, очередь общая. Нужен запущенный _service/tools/comfy.sh (порт 8199).
Codex точнее, но ограничен лимитом подписки: запускает только координатор.
"""
import json
import msvcrt
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
ROOT = Path(__file__).resolve().parents[2]
SLOTS = 6
COMFY = "http://127.0.0.1:8199"
COMFY_DIR = Path("F:/LifeTextBook-images")
STYLE = (
    "Style: clean semi-realistic editorial illustration for a practical handbook, soft daylight, "
    "plain off-white background, muted natural palette with a teal accent, crisp readable shapes, accurate proportions "
    "and mechanics. No logos, no brand names, no watermark, no flags or national symbols. "
    "No text or letters at all unless the subject below lists exact labels in quotes; then render exactly those labels, "
    "in Russian Cyrillic, clean sans-serif, spelled exactly as given, and nothing else. Landscape 3:2."
)


LOCAL_STYLE = (
    "Clean semi-realistic editorial illustration for a practical handbook, soft daylight, plain off-white background, "
    "muted natural palette with a teal accent, crisp readable shapes, accurate proportions."
)


class Slot:
    def __enter__(self):
        folder = Path(tempfile.gettempdir()) / "codex-image-slots"
        folder.mkdir(exist_ok=True)
        while True:
            for i in range(SLOTS):
                f = open(folder / str(i), "a+")
                f.seek(0)
                try:
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                    self.f = f
                    return self
                except OSError:
                    f.close()
            time.sleep(1)

    def __exit__(self, *_):
        self.f.seek(0)
        msvcrt.locking(self.f.fileno(), msvcrt.LK_UNLCK, 1)
        self.f.close()


def make(item, img_dir):
    out = img_dir / f"{item['file']}.webp"
    # обычный mkdir: у TemporaryDirectory закрытые права, и файл из песочницы Codex оттуда не читается
    tmp = Path(tempfile.gettempdir()) / f"codex-image-{uuid.uuid4().hex}"
    tmp.mkdir()
    try:
        return draw(item, img_dir, out, tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def draw(item, img_dir, out, tmp):
    with Slot():
        cmd = [shutil.which("codex"), "exec", "--skip-git-repo-check", "--ephemeral", "-s", "workspace-write",
               "-C", str(tmp), "-c", "model_reasoning_effort=low"]
        task = "Use your built-in image generation tool exactly once to make this image"
        if item.get("ref"):
            Image.open(img_dir / f"{item['ref']}.webp").save(Path(tmp) / "ref.png")
            cmd += ["-i", str(Path(tmp) / "ref.png")]
            task += ", editing the attached reference image: change only what is asked and keep the rest"
        text = (f"{task}. Then copy the resulting PNG to ./out.png in the current directory. "
                f"Do not draw it with code, do not do anything else.\n{STYLE}\nSubject: {item['prompt']}")
        try:
            # текст идёт через stdin: codex.cmd портит переводы строк и кавычки в аргументах
            r = subprocess.run(cmd + ["-"], input=text, capture_output=True, encoding="utf-8", errors="replace", timeout=420)
        except subprocess.TimeoutExpired:
            return f"{item['file']}: ОШИБКА, превышено время"
        png = Path(tmp) / "out.png"
        if not png.exists():
            return f"{item['file']}: ОШИБКА, нет картинки. {(r.stdout + r.stderr)[-400:].strip()}"
        return save(item, Image.open(png).convert("RGB"), out)


def call(path, data=None):
    body = json.dumps(data).encode() if data else None
    with urllib.request.urlopen(urllib.request.Request(COMFY + path, body, {"Content-Type": "application/json"}), timeout=30) as r:
        return r.read()


def paint(prompt, w, h, seed, ref=None):
    """Одна картинка в ComfyUI, очередь держит он сам."""
    def node(kind, **inputs):
        return {"class_type": kind, "inputs": inputs}

    g = {
        "1": node("UNETLoader", unet_name="flux3-image-klein-int8-convrot.safetensors", weight_dtype="default"),
        "2": node("CLIPLoader", clip_name="qwen3vl_4b_int8_convrot.safetensors", type="flux3", device="default"),
        "3": node("VAELoader", vae_name="flux2-vae.safetensors"),
        "4": node("CLIPTextEncode", clip=["2", 0], text=prompt if ref else f"{prompt}\n{LOCAL_STYLE}"),
        "5": node("ConditioningZeroOut", conditioning=["4", 0]),
        "6": node("EmptyFlux2LatentImage", width=w, height=h, batch_size=1),
        "8": node("KSampler", model=["1", 0], positive=["4", 0], negative=["5", 0], latent_image=["6", 0], seed=seed,
                  steps=16, cfg=1, sampler_name="euler", scheduler="simple", denoise=1),
        "9": node("VAEDecode", samples=["8", 0], vae=["3", 0]),
        "10": node("SaveImage", images=["9", 0], filename_prefix="book"),
    }
    if ref:
        name = f"ref-{uuid.uuid4().hex}.png"
        Image.open(ref).save(COMFY_DIR / "input" / name)
        g["6"] = node("LoadImage", image=name)
        g["7"] = {"class_type": "ReferenceMultiLatent", "inputs": {
            "positive": ["4", 0], "negative": ["5", 0], "vae": ["3", 0], "images.image0": ["6", 0],
            "resolution": "resize", "resolution.megapixels": 1.0}}
        g["8"]["inputs"].update(positive=["7", 0], negative=["7", 1], latent_image=["7", 2])
    try:
        pid = json.loads(call("/prompt", {"prompt": g}))["prompt_id"]
    except urllib.error.HTTPError as e:
        raise RuntimeError(e.read().decode()[:600])
    while not (h := json.loads(call(f"/history/{pid}"))):
        time.sleep(1)
    if h[pid]["status"]["status_str"] != "success":
        raise RuntimeError(str(h[pid]["status"])[-600:])
    return Image.open(COMFY_DIR / "output" / h[pid]["outputs"]["10"]["images"][0]["filename"]).convert("RGB")


def compose(images, captions, cols):
    """Кадры в сетку шириной 1200 с подписями под каждым."""
    gap, size = 16, 30
    w = (1200 - gap * (cols - 1)) // cols
    images = [i.resize((w, round(i.height * w / i.width)), Image.LANCZOS) for i in images]
    font = ImageFont.truetype("arial.ttf", size)

    def wrap(text):
        lines = [""]
        for word in text.split():
            trial = f"{lines[-1]} {word}".strip()
            if font.getlength(trial) <= w - 12 or not lines[-1]:
                lines[-1] = trial
            else:
                lines.append(word)
        return lines

    texts = [wrap(c or "") for c in captions]
    text_h = max(len(t) for t in texts) * (size + 8) + 16 if any(captions) else 0
    row = images[0].height + text_h + gap
    out = Image.new("RGB", (1200, row * -(-len(images) // cols) - gap), "white")
    draw = ImageDraw.Draw(out)
    for n, (im, lines) in enumerate(zip(images, texts)):
        x, y = n % cols * (w + gap), n // cols * row
        out.paste(im, (x, y))
        for k, line in enumerate(lines):
            draw.text((x + w / 2, y + im.height + 10 + k * (size + 8)), line, fill="#222222", font=font, anchor="ma")
    return out


def render(item, img_dir, seed=None):
    ref = item.get("ref") and img_dir / f"{item['ref']}.webp"
    if panels := item.get("panels"):
        cols = item.get("cols") or (2 if len(panels) in (2, 4) else 3)
        w, h = (960, 960) if cols == 2 else (832, 1024)
        images = [paint(p["prompt"], w, h, seed or p.get("seed", 1)) for p in panels]
        return compose(images, [p.get("caption") for p in panels], cols)
    im = paint(item["prompt"], 1248, 832, seed or item.get("seed", 1), ref)
    return compose([im], [item["caption"]], 1) if item.get("caption") else im


def local(item, img_dir):
    try:
        if not VARIANTS:
            return save(item, render(item, img_dir), img_dir / f"{item['file']}.webp")
        folder = COMFY_DIR / "variants" / img_dir.parent.name[:2]
        folder.mkdir(parents=True, exist_ok=True)
        sheet, thumbs = folder / f"{item['file']}.png", []
        for seed in range(1, VARIANTS + 1):
            im = render(item, img_dir, seed)
            im.save(folder / f"{item['file']}-{seed}.webp", quality=85)
            im.thumbnail((1200, 1200))
            thumbs.append(im)
        compose(thumbs, [f"seed {n}" for n in range(1, VARIANTS + 1)], 1 if item.get("panels") else 2).save(sheet)
        return f"{item['file']}: варианты {sheet.as_posix()}"
    except (RuntimeError, OSError) as e:
        return f"{item['file']}: ОШИБКА, {e}"


def save(item, im, out):
    im.thumbnail((1200, 1200), Image.LANCZOS)
    im.save(out, "WEBP", quality=82, method=6)
    return f"{item['file']}: готово, {im.width}x{im.height}, {out.stat().st_size // 1024} КБ"


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    VARIANTS = next((int(a[11:]) for a in sys.argv if a.startswith("--variants=")), 0)
    CODEX = "--codex" in sys.argv
    nn, names = args[0][:2], args[1:]
    img_dir = next(ROOT.glob(f"{nn}-*")) / "img"
    img_dir.mkdir(exist_ok=True)
    items = json.loads((ROOT / f"_service/images/{nn}.json").read_text(encoding="utf-8"))
    todo = [i for i in items if (not names or i["file"] in names)
            and bool(i.get("codex")) == CODEX
            and (VARIANTS or "--force" in sys.argv or not (img_dir / f"{i['file']}.webp").exists())]
    with ThreadPoolExecutor(SLOTS) as pool:
        results = []
        draw_one = make if CODEX else local
        for line in pool.map(lambda i: draw_one(i, img_dir), todo):
            print(line)
            results.append(line)
    sys.exit(any("ОШИБКА" in r for r in results))
