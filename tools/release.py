"""Prepares a PubMap release for plugins.qgis.org. Nothing is sent anywhere.

1. Fill in the links and the e-mail (once), then commit:
       python3 tools/release.py links https://github.com/<account>/pubmap <email>
2. Check the committed plugin and build dist/pubmap-<version>.zip from it:
       python3 tools/release.py zip
"""
import ast
import configparser
import io
import os
import re
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
META = os.path.join(ROOT, "pubmap", "metadata.txt")
REQUIRED = ("name", "description", "about", "version", "qgisMinimumVersion", "author", "email", "homepage", "tracker", "repository")
FORBIDDEN = re.compile(r"(__pycache__|__MACOSX|\.pyc$|/\.git|\.(exe|dll|so|dylib|sh|bat|cmd|zip)$)", re.I)


def links(url, email):
    url = url.rstrip("/").removesuffix(".git")
    if not re.fullmatch(r"https://[^/\s]+/[^/\s]+/[^/\s]+", url) or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        sys.exit("usage: release.py links https://github.com/<account>/<repository> <email>")
    with open(META, encoding="utf-8") as f:
        text = f.read()
    for key, value in (("email", email), ("homepage", url), ("tracker", url + "/issues"), ("repository", url)):
        text = re.sub(r"(?m)^%s=.*$" % key, lambda _m, k=key, v=value: "%s=%s" % (k, v), text)
    with open(META, "w", encoding="utf-8") as f:
        f.write(text)
    print("metadata.txt updated: check it, then commit.")


def git(*args):
    return subprocess.run(["git", "-C", ROOT, *args], check=True, capture_output=True).stdout


def build():
    errors = []
    if git("status", "--porcelain").strip():
        errors.append("uncommitted changes: the zip must match the public repository")
    data = git("archive", "--format=zip", "HEAD", "pubmap")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = z.namelist()
        cp = configparser.ConfigParser(interpolation=None)
        cp.optionxform = str
        cp.read_string(z.read("pubmap/metadata.txt").decode("utf-8"))
        meta = cp["general"]
        errors += ["metadata.txt: '%s' is empty" % k for k in REQUIRED if not meta.get(k, "").strip()]
        errors += ["missing file: pubmap/%s" % n for n in ("LICENSE", "__init__.py", meta.get("icon", "")) if "pubmap/" + n not in names]
        errors += ["file not allowed: " + n for n in names if FORBIDDEN.search(n)]
        for n in names:
            if n.endswith(".py"):
                ast.parse(z.read(n), n)
        code = re.search(r'^VERSION = "(.+)"', z.read("pubmap/core/builder.py").decode("utf-8"), re.M).group(1)
        if code != meta["version"]:
            errors.append("version %s in builder.py, %s in metadata.txt" % (code, meta["version"]))
    if len(data) > 25e6:
        errors.append("package over 25 MB")
    if errors:
        sys.exit("NOT READY\n- " + "\n- ".join(errors))
    os.makedirs(os.path.join(ROOT, "dist"), exist_ok=True)
    out = os.path.join(ROOT, "dist", "pubmap-%s.zip" % meta["version"])
    with open(out, "wb") as f:
        f.write(data)
    print("READY  %s  (%.1f MB, %d files)" % (out, len(data) / 1e6, len(names)))


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "links":
        links(*sys.argv[2:])
    elif sys.argv[1:] == ["zip"]:
        build()
    else:
        sys.exit(__doc__)
