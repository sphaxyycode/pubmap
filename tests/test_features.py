"""Diagrams, accents, default basemap, legend switches: QT_QPA_PLATFORM=offscreen python3 tests/test_features.py"""
import json
import os
import sys
import tempfile
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from qgis.core import (  # noqa: E402
    QgsApplication, QgsDiagramLayerSettings, QgsDiagramSettings, QgsFeature, QgsGeometry, QgsPieDiagram, QgsPointXY,
    QgsProject, QgsSingleCategoryDiagramRenderer, QgsVectorLayer)
from qgis.PyQt.QtCore import QSizeF  # noqa: E402
from qgis.PyQt.QtGui import QColor  # noqa: E402

app = QgsApplication([], False)
app.initQgis()
from pubmap.core import builder, config, text  # noqa: E402

# Accents: composed form, wrong decoding put right, valid text untouched
assert text.clean(unicodedata.normalize("NFD", "Crécy-la-Forêt")) == "Crécy-la-Forêt"
for word in ("L'Haÿ-les-Roses", "Œuilly", "l’été « là »", "Besançon", "À 5 €"):
    assert text.clean(word) == word, word
    assert text.clean(word.encode("utf-8").decode("latin-1")) == word, word
assert text.clean("Łódź Ã Â°C â") == "Łódź Ã Â°C â"   # cannot be a wrong decoding as a whole
assert builder.slug("Cœur d'Île") == "coeur-d-ile"

# Basemap: Positron by default, also for a version 1 project that never chose one
p = QgsProject.instance()
assert config.default_config()["basemap"]["id"] == "ofm-positron"
old = {"id": "ign-hydro", "hideLabels": True, "opacity": 1.0, "grey": False}
for stored, expected in ((old, "ofm-positron"), (dict(old, choices=["ign-hydro"]), "ign-hydro"), (dict(old, id="ign-ortho"), "ign-ortho")):
    p.writeEntry(config.SCOPE, config.KEY, json.dumps({"version": 1, "basemap": stored}))
    assert config.load(p)["basemap"]["id"] == expected, stored

# Diagrams
lyr = QgsVectorLayer("Point?crs=EPSG:4326&field=nom:string&field=a:double&field=b:double", "Forêts", "memory")
feats = []
for i, (n, a, b) in enumerate((("Été", 1, 3), ("Vide", 0, 0), ("CÃ´te", 2, None))):
    f = QgsFeature(lyr.fields())
    f.setAttributes([n, a, b])
    f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(i, 45)))
    feats.append(f)
lyr.dataProvider().addFeatures(feats)
lyr.updateExtents()
s = QgsDiagramSettings()
s.enabled, s.size = True, QSizeF(25.4, 25.4)
s.categoryAttributes, s.categoryLabels, s.categoryColors = ['"a"', '"b"'], ["Chênes", "Hêtres"], [QColor("#112233"), QColor("#445566")]
r = QgsSingleCategoryDiagramRenderer()
r.setDiagramSettings(s)
r.setDiagram(QgsPieDiagram())
lyr.setDiagramRenderer(r)
lyr.setDiagramLayerSettings(QgsDiagramLayerSettings())
p.addMapLayer(lyr)
cfg = config.default_config()
lc = cfg["layers"][lyr.id()] = config.layer_defaults(lyr)
lc["enabled"] = True
cfg["layout"]["toggles"] = "legende"
with tempfile.TemporaryDirectory() as out:
    res = builder.build(cfg, out, p, log=lambda m: None)
    with open(os.path.join(out, "config.json"), encoding="utf-8") as fh:
        site = json.load(fh)
    with open(os.path.join(out, site["layers"][0]["file"]), encoding="utf-8") as fh:
        props = [f["properties"] for f in json.load(fh)["features"]]
d = site["layers"][0]["diagram"]
assert d["type"] == "pie" and [x["label"] for x in d["legend"]] == ["Chênes", "Hêtres"], d
assert props[0]["_d"] == [1, 3] and abs(props[0]["_dw"] - 96) < 0.5, props[0]
assert "_d" not in props[1] and props[2]["_d"] == [2, 0] and props[2]["nom"] == "Côte", props
assert len(res["warnings"]) == 1 and site["layout"]["toggles"] == "legende", res["warnings"]
assert site["projectUrl"].startswith("https://github.com/")

# Filters, clusters, raster layers, extent lock
from qgis.core import QgsCoordinateReferenceSystem, QgsRasterLayer  # noqa: E402

from pubmap.core import raster  # noqa: E402

lc["diagrams"] = False
lc["cluster"] = {"on": True, "radius": 30, "color": "#123456"}
lc["popup"]["fields"] = [{"name": "nom", "label": "Nom", "filter": True}, {"name": "a", "label": "A"}]
cfg["view"].update(source="couches", restrict=True)
cfg["tools"]["geocoder"] = "ban"
with tempfile.TemporaryDirectory() as tmp:
    from osgeo import gdal
    tif = os.path.join(tmp, "r.tif")
    d = gdal.GetDriverByName("GTiff").Create(tif, 20, 20, 1, gdal.GDT_Byte)
    d.SetGeoTransform((0, 0.1, 0, 46, 0, -0.1))
    d.SetProjection(QgsCoordinateReferenceSystem("EPSG:4326").toWkt())
    d.GetRasterBand(1).Fill(120)
    d = None
    ras = QgsRasterLayer(tif, "Relief")
    p.addMapLayer(ras)
    rc = cfg["layers"][ras.id()] = config.defaults_for(ras)
    assert rc["source"] == "image"
    rc["enabled"] = True
    builder.build(cfg, os.path.join(tmp, "site"), p, log=lambda m: None)
    with open(os.path.join(tmp, "site", "config.json"), encoding="utf-8") as fh:
        site = json.load(fh)
    by = {x["name"]: x for x in site["layers"]}
    assert by["Forêts"]["cluster"] == {"radius": 30, "color": "#123456", "maxZoom": 16}
    assert by["Forêts"]["filters"] == [{"name": "nom", "label": "Nom"}]
    img = by["Relief"]["raster"]
    assert os.path.getsize(os.path.join(tmp, "site", img["url"])) > 0 and abs(img["coordinates"][0][0]) < 0.05, img
    assert site["view"]["restrict"] and site["tools"]["geocoder"] == "ban"

    # Web services (nothing is requested here)
    wms = QgsRasterLayer("crs=EPSG:3857&format=image/png&layers=L1&layers=L2&styles&styles&url=https://example.org/wms?map%3Da", "W", "wms")
    spec, why = raster.direct(wms)
    assert "map=a&SERVICE=WMS" in spec["tiles"][0] and "LAYERS=L1%2CL2" in spec["tiles"][0] and len(spec["legend"]) == 2, spec
    secret = QgsRasterLayer("type=xyz&username=u&password=p&url=https://example.org/%7Bz%7D/%7Bx%7D/%7By%7D.png", "X", "wms")
    assert raster.direct(secret)[0] is None  # credentials are never published

    # Configuration file: same project, then another project where only the name matches
    data = json.loads(json.dumps(config.export_config(cfg, p)))
    assert "folder" not in data["config"]["publish"]
    again, found, missing = config.import_config(data, cfg, p)
    assert found == 2 and not missing and json.loads(json.dumps(again)) == json.loads(json.dumps(cfg))
    other = QgsVectorLayer("Point?crs=EPSG:4326&field=nom:string", "Forêts", "memory")
    p.clear()
    p.addMapLayer(other)
    again, found, missing = config.import_config(data, cfg, p)
    assert found == 1 and missing == ["Relief"] and again["layers"][other.id()]["cluster"]["radius"] == 30
    for bad in ([], {"type": "x"}, {"type": config.FILE_KIND, "version": 99, "config": {}}):
        try:
            config.import_config(bad, cfg, p)
            raise AssertionError(bad)
        except ValueError:
            pass
    config.import_config({"type": config.FILE_KIND, "version": 2, "config": {"story": "no", "layers": [], "theme": {"accent": 3}}}, cfg, p)

# Real-life projects: missing files, empty layers, very large layers, styles stored in the file (MapInfo)
from qgis.core import QgsFeature, QgsGeometry, QgsPointXY  # noqa: E402
from pubmap.core import exporter, symbology  # noqa: E402
with tempfile.TemporaryDirectory() as tmp:
    p.clear()
    moved = os.path.join(tmp, "moved.geojson")
    with open(moved, "w") as f:
        f.write('{"type":"FeatureCollection","features":[{"type":"Feature","properties":{"a":1},"geometry":{"type":"Point","coordinates":[-4.5,48.4]}}]}')
    p.addMapLayer(QgsVectorLayer(moved, "Moved", "ogr"))
    assert p.write(os.path.join(tmp, "p.qgz"))
    p.clear()
    os.remove(moved)  # the file disappears after the project was saved
    p.read(os.path.join(tmp, "p.qgz"))
    gone = p.mapLayersByName("Moved")[0]
    assert not gone.isValid()
    empty = QgsVectorLayer("Polygon?crs=EPSG:4326&field=a:int", "Empty", "memory")
    full = QgsVectorLayer("Point?crs=EPSG:4326&field=a:int", "Full", "memory")
    feats = []
    for i in range(3000):
        f = QgsFeature(full.fields())
        f.setAttributes([i])
        f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(-4.5 + i / 1e4, 48.4)))
        feats.append(f)
    full.dataProvider().addFeatures(feats)
    cfg = config.default_config()
    for lyr in (gone, empty, full):
        if lyr is not gone:
            p.addMapLayer(lyr)
        cfg["layers"][lyr.id()] = dict(config.layer_defaults(lyr), enabled=True)
    out = os.path.join(tmp, "site")
    res = builder.build(cfg, out, p, log=lambda m: None)
    assert res["layers"] == 1 and len(res["warnings"]) == 2 and any("Moved" in w for w in res["warnings"]), res["warnings"]
    assert os.listdir(os.path.join(out, "data")) == ["full.geojson"]
    real = os.path.getsize(os.path.join(out, "data", "full.geojson"))
    assert 0.5 < exporter.estimate_size(full, 1) / real < 2, (exporter.estimate_size(full, 1), real)
    mif = os.path.join(tmp, "m.mif")
    with open(mif, "w") as f:
        f.write('Version 300\nCharset "WindowsLatin1"\nDelimiter ","\nCoordSys Earth Projection 1, 104\nColumns 1\n  a Integer\nData\n\n'
                'Region 1\n  4\n-4 48\n-3 48\n-3 49\n-4 48\n    Pen (1,2,0)\n    Brush (2,16711680,16777215)\n')
    with open(mif[:-3] + "mid", "w") as f:
        f.write("1\n")
    info = QgsVectorLayer(mif, "MapInfo", "ogr")
    assert info.isValid() and info.renderer().type() == "embeddedSymbol"
    res = symbology.translate(info, "MapInfo")
    assert not res["warnings"] and "ff0000" in json.dumps(res["parts"]).lower(), res["parts"]
    p.clear()
print("OK: accents, default basemap, diagrams, legend switches, filters, clusters, rasters, configuration files, broken and large layers")
app.exitQgis()
