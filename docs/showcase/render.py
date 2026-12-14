"""Rebuilds every picture of the README into docs/images/ (needs QGIS and Google Chrome).

    python3 docs/showcase/render.py

Steps: build the La Réunion project, export the sites, capture the workshop, the sites and the banner.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
IMG = os.path.join(ROOT, "docs", "images")
env = dict(os.environ, QT_QPA_PLATFORM="offscreen")


def run(*cmd):
    subprocess.run(cmd, check=True, env=env)


os.makedirs(IMG, exist_ok=True)
work = tempfile.mkdtemp(prefix="pubmap-readme-")
run(sys.executable, os.path.join(HERE, "make_showcase.py"))
run(sys.executable, os.path.join(HERE, "capture.py"), work)
for k, name in ((1, "layers"), (2, "style"), (3, "story"), (4, "basemap")):
    shutil.copy(os.path.join(work, "ui-%d.png" % k), os.path.join(IMG, "workshop-%s.png" % name))

server = subprocess.Popen([sys.executable, "-m", "http.server", "8799", "--bind", "127.0.0.1", "-d", work],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    time.sleep(1)
    shot = os.path.join(ROOT, "tests", "shot_cdp.py")
    base = "http://127.0.0.1:8799/"
    run(sys.executable, shot, base + "site-editorial/", os.path.join(IMG, "site-editorial.png"), "1440", "900")
    run(sys.executable, shot, base + "site-dark/", os.path.join(IMG, "site-dark.png"), "1440", "900")
    run(sys.executable, shot, base + "site-editorial/", os.path.join(IMG, "site-phone.png"), "390", "844",
        "document.querySelector('[data-i=\"2\"]').click(); new Promise(r => setTimeout(r, 2500))")   # the cirques
finally:
    server.terminate()

run("google-chrome", "--headless=new", "--hide-scrollbars", "--allow-file-access-from-files",
    "--force-device-scale-factor=2", "--window-size=1280,640", "--virtual-time-budget=4000",
    "--screenshot=" + os.path.join(IMG, "hero.png"), "file://" + os.path.join(HERE, "hero.html"))
shutil.rmtree(work, ignore_errors=True)

# 256-colour PNGs: about three times lighter, no visible change (dithering only on the banner's gradient)
from PIL import Image  # noqa: E402
# the aerial imagery is a photograph: JPEG keeps its colours, a 256-colour palette would not
dark = os.path.join(IMG, "site-dark.png")
Image.open(dark).convert("RGB").save(os.path.join(IMG, "site-dark.jpg"), quality=86, optimize=True, progressive=True)
os.remove(dark)
for f in os.listdir(IMG):
    path = os.path.join(IMG, f)
    if not f.endswith(".png"):
        continue
    im = Image.open(path).convert("RGB")
    dither = Image.Dither.FLOYDSTEINBERG if f.startswith(("hero", "site")) else Image.Dither.NONE
    im.quantize(256, method=Image.Quantize.FASTOCTREE, dither=dither).save(path, optimize=True)
print("pictures in", IMG)
