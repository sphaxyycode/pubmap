"""Exports the showcase site and captures the workshop for the README.

    QT_QPA_PLATFORM=offscreen python3 docs/showcase/capture.py <work_dir>

Writes <work_dir>/site-editorial, <work_dir>/site-dark and <work_dir>/ui-*.png.
"""
import copy
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".."))
from qgis.core import QgsApplication, QgsProject  # noqa: E402

app = QgsApplication([], True)
app.initQgis()
from pubmap.core import builder, config  # noqa: E402
from pubmap.ui.dialog import PubMapDialog  # noqa: E402

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
p = QgsProject.instance()
assert p.read(os.path.join(HERE, "showcase.qgs"))
cfg = config.load(p)
builder.build(cfg, os.path.join(out, "site-editorial"), p, log=lambda m: None)
dark = copy.deepcopy(cfg)
config.apply_preset(dark, "sombre")
dark["basemap"]["id"] = "ign-ortho"          # La Réunion seen from the sky
for lc in dark["layers"].values():
    if lc["name"] == "Residents per km²":
        lc["opacity"] = 40
dark["layout"]["panel"] = "flottant"
dark["story"]["mode"] = "defilement"
builder.build(dark, os.path.join(out, "site-dark"), p, log=lambda m: None)

dlg = PubMapDialog(None, None)
dlg.resize(1280, 800)
dlg.show()
for k in range(5):
    dlg.go(k)
    app.processEvents()
    dlg.grab().save(os.path.join(out, "ui-%d.png" % (k + 1)))
print("ok")
dlg.close()
app.exitQgis()
