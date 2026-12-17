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

# Several maps of the same areas, popup defaults, codes
from qgis.core import QgsCategorizedSymbolRenderer, QgsFillSymbol, QgsRendererCategory  # noqa: E402


def areas(name, field, opacity=1.0, n=60):
    lyr = QgsVectorLayer("Polygon?crs=EPSG:4326&field=fid:int&field=CODE_JOIN:string&field=NOM_EPCI:string&field=finess:int&field=serie:int"
                         "&field=annee:int&field=nb_code:int&field=pop:int&field=a:int&field=b:int&field=c:int&field=x:double", name, "memory")
    feats = []
    for i in range(n):
        f = QgsFeature(lyr.fields())
        f.setAttributes([i, str(i), "Pays %d" % i, 290000000 + i, 1200000 + i, 2021, 1500000 + i, 900000 + 7000 * i, i % 4, i % 3, i % 5, 1.5])
        f.setGeometry(QgsGeometry.fromWkt("POLYGON((%d 45,%d 45,%d 46,%d 46,%d 45))" % (i, i + 1, i + 1, i, i)))
        feats.append(f)
    lyr.dataProvider().addFeatures(feats)
    lyr.updateExtents()
    lyr.setRenderer(QgsCategorizedSymbolRenderer(field, [QgsRendererCategory(v, QgsFillSymbol.createSimple({"color": "#%d%d4455" % (v, v)}), str(v)) for v in range(5)]))
    lyr.setOpacity(opacity)
    return lyr


def site_of(layers, **layout):
    p.clear()
    cfg = config.default_config()
    cfg["layout"].update(layout)
    for lyr in layers:
        p.addMapLayer(lyr)
        cfg["layers"][lyr.id()] = dict(config.layer_defaults(lyr), enabled=True)
    with tempfile.TemporaryDirectory() as out:
        builder.build(cfg, out, p, log=lambda m: None)
        with open(os.path.join(out, "config.json"), encoding="utf-8") as fh:
            return json.load(fh)


def trio(opacity=1.0, n=60):
    return [areas("A", "a"), areas("B", "b"), areas("C", "c", opacity, n)]


site = site_of(trio())
assert site["single"] and sorted(site["single"][0]) == ["a", "b", "c"], site["single"]
assert [x["visible"] for x in site["layers"]] == [True, False, False]
assert len(site_of(trio(opacity=0.5))["single"][0]) == 2    # a transparent map can be read over another one
assert len(site_of(trio(n=20))["single"][0]) == 2           # other areas
assert site_of(trio(), stacked="toutes")["single"] == []
assert len(site_of(trio(opacity=0.5), stacked="une")["single"][0]) == 3
pop = next(x for x in site["layers"] if x["id"] == "c")["popup"]
names = [x["name"] for x in pop["fields"]]
assert pop["title"] == "NOM_EPCI" and names[0] == "c" and not {"fid", "CODE_JOIN", "x"} & set(names), pop
assert {x["name"] for x in pop["fields"] if x.get("code")} == {"finess", "serie", "annee"}, pop

# Layers with the same outlines share one file; a layer left out since the previous export leaves nothing behind
from qgis.core import QgsRuleBasedRenderer  # noqa: E402


def ruled(name, limit):
    lyr = areas(name, "a")
    root = QgsRuleBasedRenderer.Rule(None)
    for cond, col in (('"pop" < %d' % limit, "#ff0000"), ('"pop" >= %d' % limit, "#0000ff")):
        root.appendChild(QgsRuleBasedRenderer.Rule(QgsFillSymbol.createSimple({"color": col}), 0, 0, cond, cond))
    lyr.setRenderer(QgsRuleBasedRenderer(root))
    return lyr


p.clear()
cfg = config.default_config()
group = [ruled("R1", 1000000), ruled("R2", 1200000), areas("Elsewhere", "a", n=20)]
for lyr in group:
    p.addMapLayer(lyr)
    cfg["layers"][lyr.id()] = dict(config.layer_defaults(lyr), enabled=True)
with tempfile.TemporaryDirectory() as out:
    res = builder.build(cfg, out, p, log=lambda m: None)
    with open(os.path.join(out, "config.json"), encoding="utf-8") as fh:
        by = {x["id"]: x for x in json.load(fh)["layers"]}
    assert by["r1"]["file"] == by["r2"]["file"] != by["elsewhere"]["file"], by
    assert len(os.listdir(os.path.join(out, "data"))) == 2
    assert res["data_bytes"] == sum(os.path.getsize(os.path.join(out, "data", f)) for f in os.listdir(os.path.join(out, "data")))
    with open(os.path.join(out, by["r1"]["file"]), encoding="utf-8") as fh:
        props = [f["properties"] for f in json.load(fh)["features"]]
    for lid, limit in (("r1", 1000000), ("r2", 1200000)):   # each layer still finds its own classes
        key = {k for k in props[0] if k.startswith("_k") and '"%s"' % k in json.dumps(by[lid]["parts"])}
        assert len(key) == 1, (lid, key)
        key = key.pop()
        assert len({q[key] for q in props if q["pop"] < limit}) == 1 == len({q[key] for q in props if q["pop"] >= limit})
    cfg["layers"][group[2].id()]["enabled"] = False
    builder.build(cfg, out, p, log=lambda m: None)
    assert sorted(os.listdir(os.path.join(out, "data"))) == [os.path.basename(by["r1"]["file"])], os.listdir(os.path.join(out, "data"))
p.clear()
print("OK: stacked maps, popup defaults, codes, shared files, previous export removed")
app.exitQgis()
