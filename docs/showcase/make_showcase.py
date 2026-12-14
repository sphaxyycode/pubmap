"""Builds the showcase project of the README pictures: La Réunion, from open data.

    python3 docs/showcase/fetch_reunion.py                 # once: downloads the data into docs/showcase/reunion/
    QT_QPA_PLATFORM=offscreen python3 docs/showcase/make_showcase.py

Writes showcase.qgs (QGIS styles + PubMap settings) next to this file.
Data: INSEE legal population and IGN contours through geo.api.gouv.fr (Licence Ouverte 2.0);
summits, main roads and national park core from OpenStreetMap (© OpenStreetMap contributors, ODbL).
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "reunion")
sys.path.insert(0, os.path.join(HERE, "..", ".."))
from qgis.core import (QgsApplication, QgsCategorizedSymbolRenderer, QgsCoordinateReferenceSystem,  # noqa: E402
                       QgsCoordinateTransform, QgsFillSymbol, QgsGeometry, QgsGraduatedSymbolRenderer,
                       QgsLinePatternFillSymbolLayer, QgsLineSymbol, QgsMarkerSymbol, QgsPalLayerSettings, QgsProject,
                       QgsRendererCategory, QgsRendererRange, QgsSimpleLineSymbolLayer, QgsSingleSymbolRenderer,
                       QgsTextBufferSettings, QgsTextFormat, QgsUnitTypes, QgsVectorLayer, QgsVectorLayerSimpleLabeling)
from qgis.PyQt.QtGui import QColor, QFont  # noqa: E402

app = QgsApplication([], False)
app.initQgis()
from pubmap.core import config  # noqa: E402

p = QgsProject.instance()
p.clear()
p.setCrs(QgsCoordinateReferenceSystem("EPSG:3857"))
p.setTitle("La Réunion")


def add(name, title):
    lyr = QgsVectorLayer(os.path.join(DATA, name + ".geojson"), title, "ogr")
    assert lyr.isValid(), name
    return lyr


# ---- residents per km², by commune
communes = add("communes", "Communes")
ramp = [("#fff3d9", 0, 100), ("#fbcf8e", 100, 250), ("#f39a5a", 250, 500), ("#d9603b", 500, 1000), ("#9a2c2a", 1000, 2500)]
labels = ["under 100", "100 – 250", "250 – 500", "500 – 1,000", "over 1,000"]
communes.setRenderer(QgsGraduatedSymbolRenderer("density", [
    QgsRendererRange(lo, hi, QgsFillSymbol.createSimple({"color": c, "outline_color": "#ffffff", "outline_width": "0.35"}), lab)
    for (c, lo, hi), lab in zip(ramp, labels)]))

# ---- national park core: green hatches + outline (drawn as a pattern on the web)
park = add("park", "National park (core)")
sym = QgsFillSymbol()
sym.deleteSymbolLayer(0)
hatch = QgsLinePatternFillSymbolLayer()
hatch.setLineAngle(45)
hatch.setDistance(2.4)
hatch.setDistanceUnit(QgsUnitTypes.RenderMillimeters)
hatch.setLineWidth(0.3)
hatch.setColor(QColor("#1d6b47"))
sym.appendSymbolLayer(hatch)
sym.appendSymbolLayer(QgsSimpleLineSymbolLayer(QColor("#1d6b47"), 0.6))
park.setRenderer(QgsSingleSymbolRenderer(sym))

# ---- main roads
roads = add("roads", "Main roads")
def cased(colour, width):
    """A dark line on a white casing: readable on the colours of the map and on aerial imagery."""
    s = QgsLineSymbol.createSimple({"line_color": "#ffffff", "line_width": str(width * 2.2)})
    s.appendSymbolLayer(QgsSimpleLineSymbolLayer(QColor(colour), width))
    return s


roads.setRenderer(QgsCategorizedSymbolRenderer("class", [
    QgsRendererCategory("main", cased("#2b2622", 0.6), "Expressway"),
    QgsRendererCategory("secondary", cased("#5b544c", 0.3), "Main road")]))

# ---- summits with their height
summits = add("summits", "Summits")
summits.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple(
    {"name": "triangle", "color": "#3a2a1c", "outline_color": "#ffffff", "outline_width": "0.5", "size": "3.6"})))
lab = QgsPalLayerSettings()
lab.fieldName = "label"
fmt = QgsTextFormat()
fmt.setFont(QFont("Sans Serif", 10))
fmt.setColor(QColor("#231f1a"))
buf = QgsTextBufferSettings()
buf.setEnabled(True)
buf.setColor(QColor("#ffffff"))
fmt.setBuffer(buf)
lab.setFormat(fmt)
summits.setLabeling(QgsVectorLayerSimpleLabeling(lab))
summits.setLabelsEnabled(True)

root = p.layerTreeRoot()
for lyr in (summits, roads, park, communes):          # top of the Layers panel first
    p.addMapLayer(lyr, False)
    root.addLayer(lyr)

# ---- figures computed from the data
ct = QgsCoordinateTransform(communes.crs(), QgsCoordinateReferenceSystem("EPSG:2975"), p)   # RGR92 / UTM 40S, m²
island = QgsGeometry.unaryUnion([f.geometry() for f in communes.getFeatures()])
island.transform(ct)
core = QgsGeometry.unaryUnion([f.geometry() for f in park.getFeatures()])
core.transform(ct)
core_share = round(100 * core.intersection(island).area() / island.area())
residents = sum(f["population"] for f in communes.getFeatures())
densest = max(communes.getFeatures(), key=lambda f: f["density"])

# ---- PubMap settings saved in the project
cfg = config.default_config()
config.apply_preset(cfg, "editorial")
ids = {}
for node in root.findLayers():
    lyr = node.layer()
    lc = cfg["layers"][lyr.id()] = config.layer_defaults(lyr)
    lc["enabled"] = True
    ids[lyr.name()] = lyr.id()
c = cfg["layers"][ids["Communes"]]
c["name"] = "Residents per km²"
c["opacity"] = 82
c["popup"]["fields"] = [{"name": "population", "label": "Residents", "show": True},
                        {"name": "density", "label": "Residents per km²", "show": True},
                        {"name": "area_km2", "label": "Area (km²)", "show": True}]
cfg["layers"][ids["Summits"]]["popup"]["fields"] = [{"name": "ele", "label": "Height (m)", "show": True}]
cfg["layers"][ids["Main roads"]]["popup"]["fields"] = [{"name": "ref", "label": "Road", "show": True}]
cfg["layers"][ids["National park (core)"]]["popup"]["fields"] = []
cfg["basemap"].update(id="ign-vect-sans-topo", hideLabels=True)
cfg["view"]["source"] = "couches"
cfg["story"].update(
    kicker="La Réunion · open data",
    title="An island that lives on its coast",
    intro="**{:,}** people live on La Réunion, yet **{} %** of the island is the core of a national park. "
          "Towns crowd the coast; the cirques and the volcano stay wild.".format(residents, core_share),
    figures=[{"value": "{:,}".format(residents), "label": "residents (INSEE)"},
             {"value": "{} %".format(core_share), "label": "of the island in the national park core"},
             {"value": "{:,}".format(densest["density"]), "label": "residents per km² in {}".format(densest["name"])}],
    chapters=[
        {"title": "The island", "text": "24 communes around two volcanoes, one asleep, one very much awake.",
         "bounds": None, "layers": None},
        {"title": "The coast", "text": "From Le Port to Saint-Denis, the densest communes line the north-west coast.",
         "bounds": [55.24, -21.04, 55.56, -20.86], "layers": None},
        {"title": "The cirques", "text": "Mafate, Cilaos and Salazie open around the Piton des Neiges, 3,070 m.",
         "bounds": [55.36, -21.18, 55.60, -20.98], "layers": None},
        {"title": "The volcano", "text": "The Piton de la Fournaise, one of the most active volcanoes on Earth.",
         "bounds": [55.58, -21.33, 55.82, -21.15], "layers": None}],
    credits="Population: INSEE, contours IGN (geo.api.gouv.fr, Licence Ouverte). "
            "Summits, roads, national park: © OpenStreetMap contributors (ODbL). Basemap: IGN.")
cfg["publish"]["name"] = "la-reunion"
config.save(cfg, p)

out = os.path.join(HERE, "showcase.qgs")
assert p.write(out)
with open(out, encoding="utf-8") as f:  # QGIS stores the session name: remove it
    text = re.sub(r'(saveUser(?:Full)?)="[^"]*"', r'\1=""', f.read())
with open(out, "w", encoding="utf-8") as f:
    f.write(re.sub(r"<author>[^<]*</author>", "<author></author>", text))
for extra in ("showcase_attachments.zip", "showcase.qgs~"):
    if os.path.exists(os.path.join(HERE, extra)):
        os.remove(os.path.join(HERE, extra))
print("ok: %d residents, park core %d %%, densest %s" % (residents, core_share, densest["name"]))
app.exitQgis()
