"""Exports the demo project without a GUI and checks the site: QT_QPA_PLATFORM=offscreen python3 tests/test_export.py"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from qgis.core import QgsApplication, QgsProject  # noqa: E402

app = QgsApplication([], False)
app.initQgis()
from pubmap.core import builder, config  # noqa: E402

p = QgsProject.instance()
assert p.read(os.path.join(HERE, "data", "demo.qgs"))
cfg = config.default_config()
for lyr in p.mapLayers().values():
    assert lyr.isValid(), lyr.name()
    cfg["layers"][lyr.id()] = lc = config.layer_defaults(lyr)
    lc["enabled"] = lc["visible"] = True
cfg["view"]["source"] = "couches"
with tempfile.TemporaryDirectory() as out:
    res = builder.build(cfg, out, p, log=lambda m: None)
    with open(os.path.join(out, "config.json"), encoding="utf-8") as f:
        site = json.load(f)
    assert res["layers"] == 3 and res["features"] == 17, res
    assert [c["kind"] for c in site["layers"]].count("polygon") == 1
    for name in ("index.html", ".nojekyll", "pubmap.js", "pubmap.css", "lib/maplibre-gl.mjs", "lib/MAPLIBRE-LICENSE.txt", "lib/PUBMAP-LICENSE.txt"):
        assert os.path.isfile(os.path.join(out, name)), name
    assert len([n for n in os.listdir(os.path.join(out, "data")) if n.endswith(".geojson")]) == 3
print("OK: 3 layers, 17 features")
app.exitQgis()
