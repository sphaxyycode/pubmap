"""Rebuilds the made-up demo project: QT_QPA_PLATFORM=offscreen python3 tests/data/make_demo.py"""
import json
import os
import re

from qgis.core import (QgsApplication, QgsCategorizedSymbolRenderer, QgsCoordinateReferenceSystem, QgsFillSymbol,
                       QgsLineSymbol, QgsMarkerSymbol, QgsProject, QgsRendererCategory, QgsSingleSymbolRenderer, QgsVectorLayer)

HERE = os.path.dirname(os.path.abspath(__file__))
app = QgsApplication([], False)
app.initQgis()


def write(name, feats):
    fc = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": p, "geometry": {"type": t, "coordinates": c}} for t, c, p in feats]}
    with open(os.path.join(HERE, name + ".geojson"), "w", encoding="utf-8") as f:
        json.dump(fc, f, indent=1)


def square(i, j, s=0.004):
    x, y = 2.0 + i * 0.005, 46.0 + j * 0.005
    return [[[x, y], [x + s, y], [x + s, y + s], [x, y + s], [x, y]]]


uses = ("housing", "park", "school")
write("blocks", [("Polygon", square(i, j), {"name": "Block %d-%d" % (i, j), "use": uses[(i + j) % 3], "people": 40 * (i + 1) * (j + 1)})
                 for i in range(4) for j in range(3)])
write("streets", [("LineString", [[1.9995, 46.0045 + j * 0.005], [2.0195, 46.0045 + j * 0.005]], {"name": "Street %d" % (j + 1)})
                  for j in range(2)])
write("stops", [("Point", [2.0045 + i * 0.005, 46.0045], {"name": "Stop %d" % (i + 1), "lines": i + 1}) for i in range(3)])

p = QgsProject.instance()
p.setCrs(QgsCoordinateReferenceSystem("EPSG:3857"))
for name, title in (("blocks", "Blocks"), ("streets", "Streets"), ("stops", "Stops")):
    lyr = QgsVectorLayer(os.path.join(HERE, name + ".geojson"), title, "ogr")
    assert lyr.isValid(), name
    if name == "blocks":
        colours = {"housing": "#e0b080", "park": "#7fb069", "school": "#5b8db8"}
        lyr.setRenderer(QgsCategorizedSymbolRenderer("use", [
            QgsRendererCategory(u, QgsFillSymbol.createSimple({"color": c, "outline_color": "#444444", "outline_width": "0.1"}), u.title())
            for u, c in colours.items()]))
    elif name == "streets":
        lyr.setRenderer(QgsSingleSymbolRenderer(QgsLineSymbol.createSimple({"line_color": "#333333", "line_width": "0.8"})))
    else:
        lyr.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple({"name": "circle", "color": "#d7263d", "size": "3"})))
    p.addMapLayer(lyr)
out = os.path.join(HERE, "demo.qgs")
assert p.write(out)
with open(out, encoding="utf-8") as f:  # QGIS stores the session name: remove it
    text = re.sub(r'(saveUser(?:Full)?)="[^"]*"', r'\1=""', f.read())
with open(out, "w", encoding="utf-8") as f:
    f.write(re.sub(r"<author>[^<]*</author>", "<author></author>", text))
for extra in ("demo_attachments.zip", "demo.qgs~"):  # side files QGIS writes next to a .qgs
    if os.path.exists(os.path.join(HERE, extra)):
        os.remove(os.path.join(HERE, extra))
app.exitQgis()
