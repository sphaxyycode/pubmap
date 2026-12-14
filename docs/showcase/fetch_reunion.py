"""Downloads the open data of the README map (La Réunion) and writes light GeoJSON files into docs/showcase/reunion/.

    python3 docs/showcase/fetch_reunion.py [communes.geojson reunion.osm]   (local copies instead of downloading)

Sources:
- communes and population: geo.api.gouv.fr (INSEE legal population, IGN Admin Express contours), Licence Ouverte 2.0
- summits, main roads, national park core: OpenStreetMap through the Overpass API, © OpenStreetMap contributors, ODbL
"""
import json
import os
import re
import sys
import tempfile
import urllib.parse
import urllib.request
from xml.etree import ElementTree

from osgeo import ogr

ogr.UseExceptions()
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "reunion")
UA = {"User-Agent": "pubmap-docs"}
BBOX = "-21.40,55.20,-20.85,55.85"
OVERPASS = """[out:xml][timeout:120];
(
  node["natural"="peak"]["name"]["ele"](%(b)s);
  node["natural"="volcano"]["name"](%(b)s);
  way["highway"~"^(motorway|trunk|primary)$"](%(b)s);
  relation["boundary"="national_park"](%(b)s);
);
(._;>;);
out body;""" % {"b": BBOX}


def get(url, data=None):
    req = urllib.request.Request(url, data=data, headers=UA)
    with urllib.request.urlopen(req, timeout=180) as r:  # noqa: S310 (fixed https URLs)
        return r.read()


def rounded(geom, tol, digits=5):
    g = geom.SimplifyPreserveTopology(tol) if tol else geom
    j = json.loads(g.ExportToJson())

    def rnd(c):
        return [rnd(x) for x in c] if isinstance(c[0], list) else [round(c[0], digits), round(c[1], digits)]
    j["coordinates"] = rnd(j["coordinates"])
    return j


def write(name, feats):
    with open(os.path.join(OUT, name + ".geojson"), "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": [
            {"type": "Feature", "properties": p, "geometry": g} for g, p in feats]}, f, ensure_ascii=False, separators=(",", ":"))


os.makedirs(OUT, exist_ok=True)

# ---- communes: population and density
LOCAL = sys.argv[1:3] if len(sys.argv) > 2 else None
if LOCAL:
    with open(LOCAL[0], "rb") as f:
        communes = json.loads(f.read())
else:
    communes = json.loads(get("https://geo.api.gouv.fr/departements/974/communes?fields=nom,code,population,surface"
                              "&format=geojson&geometry=contour"))
feats = []
for f in communes["features"]:
    p = f["properties"]
    km2 = p["surface"] / 100.0                       # geo.api gives hectares
    g = ogr.CreateGeometryFromJson(json.dumps(f["geometry"]))
    feats.append((rounded(g, 0.0001), {"name": p["nom"], "insee": p["code"], "population": p["population"],
                                       "area_km2": round(km2, 1), "density": round(p["population"] / km2)}))
write("communes", feats)

# ---- OpenStreetMap
if LOCAL:
    osm = LOCAL[1]
else:
    osm = os.path.join(tempfile.mkdtemp(prefix="pubmap-osm-"), "reunion.osm")
    with open(osm, "wb") as f:
        f.write(get("https://overpass-api.de/api/interpreter", urllib.parse.urlencode({"data": OVERPASS}).encode()))
ds = ogr.Open(osm)


def tags(f):
    return dict(re.findall(r'"([^"]+)"=>"([^"]*)"', f.GetField("other_tags") or ""))


summits = {}
for node in ElementTree.parse(osm).getroot().iter("node"):   # read the XML: GDAL drops the "ele" tag
    t = {tag.get("k"): tag.get("v") for tag in node.iter("tag")}
    if t.get("natural") not in ("peak", "volcano") or not t.get("name"):
        continue
    try:
        ele = round(float(t.get("ele", "").replace(",", ".").split()[0]))
    except (ValueError, IndexError):
        continue
    name = t["name"]
    if ele > summits.get(name, (0,))[0]:
        summits[name] = (ele, {"type": "Point", "coordinates": [round(float(node.get("lon")), 5), round(float(node.get("lat")), 5)]})
# a few well-known summits, spread over the island so that their labels never collide
FAMOUS = ["Piton des Neiges", "Piton de la Fournaise", "Roche Écrite", "Le Maïdo", "Le Dimitile"]
top = [(n, summits[n]) for n in FAMOUS if n in summits]
write("summits", [(g, {"name": n, "ele": e, "label": "%s · %d m" % (n[:1].upper() + n[1:], e)}) for n, (e, g) in top])

roads = []
for f in ds.GetLayerByName("lines"):
    hw = f.GetField("highway")
    if hw in ("motorway", "trunk", "primary"):
        roads.append((rounded(f.GetGeometryRef(), 0.00005), {"ref": tags(f).get("ref", ""), "name": f.GetField("name") or "",
                                                             "class": "main" if hw in ("motorway", "trunk") else "secondary"}))
write("roads", roads)

park = []
for f in ds.GetLayerByName("multipolygons"):
    if f.GetField("boundary") == "national_park":
        park.append((rounded(f.GetGeometryRef(), 0.0002), {"name": f.GetField("name")}))
write("park", park)
print("communes %d, summits %d, roads %d, park %d" % (len(feats), len(top), len(roads), len(park)))
