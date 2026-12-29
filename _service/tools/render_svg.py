"""SVG -> PNG через Edge/Chrome без окна. python _service/tools/render_svg.py вход.svg выход.png [ширина]"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

svg, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
width = int(sys.argv[3]) if len(sys.argv) > 3 else 900
box = re.search(r'viewBox="([\d.\s,-]+)"', svg.read_text(encoding="utf-8"))[1].replace(",", " ").split()
height = round(width * float(box[3]) / float(box[2]))
browser = next(p for p in (
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
) if p.exists())
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    page = Path(tmp) / "p.html"
    page.write_text(f'<body style="margin:0"><img src="{svg.as_uri()}" width="{width}" height="{height}">', encoding="utf-8")
    subprocess.run([str(browser), "--headless=new", "--disable-gpu", "--allow-file-access-from-files", "--no-first-run",
                    f"--user-data-dir={tmp}/u", f"--window-size={width},{height}", f"--screenshot={out}", page.as_uri()],
                   check=True, capture_output=True, timeout=60)
print(out, out.stat().st_size)
