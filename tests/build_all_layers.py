import os, sys, time, json, traceback
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from qgis.core import QgsApplication, QgsProject
app = QgsApplication([], False); app.initQgis()
from pubmap.core import builder, config
proj, out = sys.argv[1], sys.argv[2]
p = QgsProject.instance(); p.read(proj)
cfg = config.default_config()
for node in p.layerTreeRoot().findLayers():
    lyr = node.layer()
    if lyr is not None and lyr.type() == 0 and lyr.isSpatial():
        cfg["layers"][lyr.id()] = lc = config.layer_defaults(lyr)
        lc["enabled"] = True
        lc["visible"] = node.isVisible()
cfg["story"]["title"] = os.path.basename(proj)
cfg["view"]["source"] = "couches"
cfg["basemap"]["id"] = "ign-vect-gris"
cfg["basemap"]["choices"] = ["ign-vect-gris", "ign-ortho", "ofm-positron", "aucun"]
t = time.time()
try:
    res = builder.build(cfg, out, p, log=lambda m: None)
    print("OK %.1fs couches=%d entités=%d site=%.1f Mo images=%d" % (time.time() - t, res["layers"], res["features"], res["site_bytes"] / 1e6,
          len(json.load(open(out + "/config.json"))["images"])))
    for w in res["warnings"]:
        print("   ⚠", w)
except Exception:
    print("ÉCHEC"); traceback.print_exc()
app.exitQgis()
