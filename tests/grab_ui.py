"""Offscreen captures of the PubMap workshop (one image per step).

    QT_QPA_PLATFORM=offscreen python3 tests/grab_ui.py <project.qgz> <image_dir>
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from qgis.core import QgsApplication, QgsProject  # noqa: E402

app = QgsApplication([], True)
app.initQgis()

from pubmap.ui.dialog import PubMapDialog  # noqa: E402

proj, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
assert QgsProject.instance().read(proj)
from pubmap.core import config  # noqa: E402
cfg = config.load(QgsProject.instance())
for node in QgsProject.instance().layerTreeRoot().findLayers():
    if node.layer().type() == 0:
        cfg["layers"][node.layer().id()] = config.layer_defaults(node.layer())
        cfg["layers"][node.layer().id()]["enabled"] = True
cfg["story"].update(title="A park within 300 m?",
                    kicker="PubMap demo",
                    intro="A small made-up town: **3** blocks, a few streets and bus stops.",
                    figures=[{"value": "3", "label": "blocks"}, {"value": "17", "label": "features"}],
                    chapters=[{"title": "Overview", "text": "The whole town.", "bounds": None, "layers": None},
                              {"title": "Streets", "text": "The street network.", "bounds": None, "layers": None}])
config.save(cfg, QgsProject.instance())
dlg = PubMapDialog(None, None)
dlg.resize(1280, 820)
dlg.show()
for k in range(5):
    dlg.go(k)
    app.processEvents()
    dlg.grab().save(os.path.join(out, "ui-%d.png" % (k + 1)))
# the workshop takes the colour of the map
dlg.go(1)
dlg.choose_preset("editorial")
app.processEvents()
dlg.grab().save(os.path.join(out, "ui-2-editorial.png"))
print("ok")
dlg.close()
app.exitQgis()
