"""Assembles the static site: index.html, pubmap.js, pubmap.css, config.json, data/, lib/, fonts/."""
import json
import os
import re
import shutil
from html import escape

from qgis.core import (
    QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsFeatureRequest, QgsLayerTree, QgsProject, QgsRenderContext)

from . import basemaps, config, diagrams, exporter, raster, symbology
from .config import FONTS, group_path, scale_to_zoom
from .text import clean_tree, to_ascii
from ..i18n import tr, tr_to

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(HERE, "web")
VERSION = "0.6.4"
PROJECT_URL = "https://github.com/sphaxyycode/pubmap"  # linked at the bottom of every exported site

# Fixed page strings (the rest is translated by pubmap.js)
SITE_EN = {"Récit de la carte": "Map story", "Ouvrir ou fermer le panneau": "Open or close the panel",
           "Chapitres": "Chapters", "Légende": "Legend", "Couches": "Layers", "Sources et méthode": "Sources and method",
           "Filtres": "Filters", "Carte": "Map", "Cette carte nécessite JavaScript.": "This map needs JavaScript."}


ADVANCED = ("measure", "table", "share", "png", "print", "coords", "bookmarks", "minimap", "globe")


def runtime_tools(tools):
    """Tools written into the site: the "advanced tools" switch turns them all off without losing the choices."""
    out = dict(tools)
    if tools.get("advanced", True) is False:
        for k in ADVANCED:
            out[k] = False
    return out


def project_bookmarks(project):
    """Spatial bookmarks of the QGIS project (name + WGS 84 extent), for the site's "Bookmarks" menu."""
    out = []
    try:
        for bm in project.bookmarkManager().bookmarks():
            ext = bm.extent()
            ct = QgsCoordinateTransform(ext.crs(), QgsCoordinateReferenceSystem("EPSG:4326"), project)
            b = exporter.valid_bounds(ct.transformBoundingBox(ext))
            if b:
                out.append({"name": bm.name(), "bounds": [round(v, 5) for v in b]})
    except Exception:  # noqa: BLE001 — signets illisibles : on n'en propose pas
        return []
    return out


def site_t(text, lang):
    return SITE_EN.get(text, text) if lang == "en" else text


def site_lang(cfg):
    """Language of the exported site: the one chosen in the Publish step, else the workshop's."""
    from .. import i18n
    lang = (cfg.get("publish") or {}).get("lang") or i18n.LANG
    return lang if lang in ("fr", "en") else "fr"
GENERATOR = "PubMap " + VERSION


def slug(text, fallback="couche"):
    t = re.sub(r"[^a-zA-Z0-9]+", "-", to_ascii(text or "")).strip("-").lower()
    return t[:40] or fallback


def ordered_layers(cfg, project=None):
    """Enabled layers, top to bottom as in the QGIS Layers panel."""
    project = project or QgsProject.instance()
    out = []
    for node in project.layerTreeRoot().findLayers():
        lyr = node.layer()
        lc = cfg["layers"].get(lyr.id()) if lyr else None
        if lc and lc.get("enabled") and (raster.is_raster(lyr) or lyr.type() == 0 and lyr.isSpatial()):
            out.append((lyr, lc))
    return out


def stacked_maps(cfg, project=None):
    """Sets of layers (QGIS ids) that hide one another, shown one at a time in the site.

    "auto": opaque classified polygons drawn on the same areas, such as several maps of the same districts."""
    mode = cfg["layout"].get("stacked", "auto")
    if mode == "toutes":
        return []
    sets = []
    for lyr, lc in ordered_layers(cfg, project):
        if raster.is_raster(lyr) or not lyr.isValid() or lc.get("mode") == "proportional" or lyr.featureCount() == 0:
            continue
        if mode == "une":
            if symbology.geom_kind(lyr) == "polygon" and len(lyr.renderer().symbols(QgsRenderContext())) > 1:
                sets = sets or [(None, 0, [])]
                sets[0][2].append(lyr.id())
            continue
        box, count = exporter.extent_wgs84(lyr), lyr.featureCount()
        if not box or int(lc.get("opacity", 100)) < 85 or not symbology.hides_below(lyr):
            continue
        tol = 0.02 * max(box[2] - box[0], box[3] - box[1])
        for b, n, members in sets:
            if abs(n - count) <= 0.05 * n and all(abs(x - y) <= tol for x, y in zip(b, box)):
                members.append(lyr.id())
                break
        else:
            sets.append((box, count, [lyr.id()]))
    return [m for _, _, m in sets if len(m) > 1]


# Numbers that are identifiers, not quantities: shown without thousands separators
CODES = {"code", "cod", "cp", "id", "fid", "gid", "uid", "pk", "osm", "objectid", "siren", "siret", "finess", "insee", "uai", "rna", "naf", "iris",
         "tel", "telephone", "phone", "fax", "postal", "postcode", "zip", "num", "numero", "number", "ref", "reference", "annee", "an", "year"}


def is_code(layer, name):
    """Numeric field holding codes: known by its name, or long unique integers of constant length."""
    i = layer.fields().indexOf(name)
    if i < 0 or not layer.fields().at(i).isNumeric():
        return False
    words = re.findall(r"[a-z]+", to_ascii(re.sub(r"([a-z])([A-Z])", r"\1_\2", name)).lower())
    if {"nb", "nbre", "nombre", "count", "part", "taux", "total"} & set(words):
        return False
    if CODES & set(words):
        return True
    req = QgsFeatureRequest().setLimit(300).setFlags(QgsFeatureRequest.Flag.NoGeometry).setSubsetOfAttributes([i])
    vals = [f.attribute(i) for f in layer.getFeatures(req)]
    vals = [v for v in vals if isinstance(v, (int, float))]
    return len(vals) >= 50 and len(set(vals)) == len(vals) and all(v == int(v) and v >= 1e6 for v in vals) \
        and len({len(str(int(v))) for v in vals}) == 1


def qgis_zoom_range(layer):
    """MapLibre zoom range matching QGIS scale-dependent visibility: (min, max), None = no limit."""
    if not layer.hasScaleBasedVisibility():
        return None, None
    ext = exporter.extent_wgs84(layer)
    lat = (ext[1] + ext[3]) / 2 if ext else 45.0
    # minimumScale = smallest scale (farthest view); 0 = no limit
    return scale_to_zoom(layer.minimumScale(), lat), scale_to_zoom(layer.maximumScale(), lat)


def layer_tree(cfg, project, ids):
    """Tree of QGIS groups holding only the exported layers (site ids), top to bottom."""
    groups = cfg.get("groups", {})

    def walk(node):
        out = []
        for ch in node.children():
            if QgsLayerTree.isGroup(ch):
                kids = walk(ch)
                if not kids:
                    continue
                g = groups.get(group_path(ch), {})
                out.append({"group": g.get("name") or ch.name(), "exclusive": bool(g.get("exclusive", ch.isMutuallyExclusive())),
                            "visible": bool(g.get("visible", ch.itemVisibilityChecked())),
                            "collapsed": bool(g.get("collapsed", False)), "children": kids})
            elif QgsLayerTree.isLayer(ch) and ch.layerId() in ids:
                out.append(ids[ch.layerId()])
        return out
    return walk(project.layerTreeRoot())


def cluster_spec(layer, lc, res, dg, accent):
    """Grouping of nearby points, or None. Diagrams and proportional circles stay one by one."""
    c = lc.get("cluster") or {}
    if not c.get("on") or dg or lc.get("mode") == "proportional" or symbology.geom_kind(layer) != "point" \
            or any(p["type"] == "heatmap" for p in res["parts"]):
        return None
    return {"radius": max(10, min(120, int(c.get("radius") or 45))), "color": c.get("color") or accent, "maxZoom": 16}


def raster_entry(lyr, lc, lid, name, img_dir, frame, log):
    """Raster layer for the site: (entry or None, bytes written, warnings)."""
    warn, size, spec = [], 0, None
    bounds = exporter.extent_wgs84(lyr)
    log(tr("Couche image « %s »…") % name)
    if lc.get("source", "direct") == "direct":
        spec, why = raster.direct(lyr, lc.get("info", True))
        if spec is None:
            warn.append(tr("%s : image figée à la place") % why)
        else:
            url = spec["tiles"][0]
            middle = frame or bounds
            problem = raster.check(spec, middle)
            if problem:
                warn.append(problem)
            if url.startswith("http://"):
                warn.append(tr("adresse en http : un site en https ne pourra pas l'afficher"))
            if raster.SECRET.search(url):
                warn.append(tr("l'adresse contient une clé, visible par tous dans le site publié"))
    legend = {"type": "classes", "items": raster.legend_items(lyr) if raster.service(lyr) is None else []}
    if spec is None:
        os.makedirs(img_dir, exist_ok=True)
        pic = raster.picture(lyr, img_dir, lid + "-image", int(lc.get("pixels") or 4096), frame)
        if pic is None:
            return None, 0, warn + [tr("rien à dessiner sur l'emprise : couche ignorée")]
        spec = {"url": "data/img/" + pic[0], "coordinates": pic[1]}
        size = os.path.getsize(os.path.join(img_dir, pic[0]))
        bounds = [pic[1][0][0], pic[1][2][1], pic[1][2][0], pic[1][0][1]]
        log(tr("   image de %.1f Mo") % (size / 1048576))
        if size > 25 * 1048576:
            warn.append(tr("image de %.0f Mo, au-delà de la limite de 25 Mo par fichier de Cloudflare Pages") % (size / 1048576))
    images = spec.pop("legend", [])
    if images and not legend["items"]:
        legend["images"] = images
    zq = qgis_zoom_range(lyr)
    return {
        "id": lid, "name": name, "kind": "raster", "raster": spec, "parts": [], "filter": None, "overlay": None, "legend": legend,
        "popup": {"title": None, "fields": []}, "label": None, "visible": lc.get("visible", True), "toggle": lc.get("toggle", True),
        "inLegend": lc.get("legend", True), "count": 0, "download": False, "bounds": bounds,
        "opacity": max(0, min(100, int(lc.get("opacity", 100)))) / 100 * lyr.opacity(),
        "minzoom": lc.get("minzoom") if lc.get("minzoom") is not None else zq[0],
        "maxzoom": lc.get("maxzoom") if lc.get("maxzoom") is not None else zq[1],
    }, size, warn


def build(cfg, out_dir, project=None, log=print):
    """Builds the site in out_dir (created or updated). Returns a summary."""
    project = project or QgsProject.instance()
    data_dir = os.path.join(out_dir, "data")
    os.makedirs(data_dir, exist_ok=True)
    precision = int(cfg["publish"].get("precision", 5))
    lang = site_lang(cfg)
    layers_rt, warnings, ids = [], [], {}
    total_feats, total_bytes = 0, 0
    extents = []
    used = set()
    images, missing = {}, []
    repaired, same = {}, {}  # number of repaired texts -> layers; fingerprint of the geometries -> site layers
    img_dir = os.path.join(data_dir, "img")
    if os.path.isdir(img_dir):  # images from a previous export
        shutil.rmtree(img_dir)

    theme = dict(cfg["theme"])
    frame = cfg["view"].get("bounds") if cfg["view"].get("source") == "canevas" else None
    if not frame:  # area of the vector layers: what an image of a world-wide service must cover
        boxes = [b for b in (exporter.extent_wgs84(x) for x, _ in ordered_layers(cfg, project) if x.type() == 0 and x.isValid()) if b]
        if boxes:
            frame = [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]

    for lyr, lc in reversed(ordered_layers(cfg, project)):  # bottom to top
        name = lc.get("name") or lyr.name()
        if not lyr.isValid():  # moved or deleted file, service out of reach
            missing.append(name)
            log(tr("⚠ « %s » ignorée : source introuvable") % name)
            continue
        if not raster.is_raster(lyr) and lyr.featureCount() == 0:  # also avoids loading large joined tables for nothing
            warnings.append(tr("%s : couche vide, non exportée") % name)
            continue
        lid = slug(name)
        while lid in used:
            lid += "-b"
        used.add(lid)
        ids[lyr.id()] = lid
        if raster.is_raster(lyr):
            entry, size, warn = raster_entry(lyr, lc, lid, name, img_dir, frame, log)
            warnings += ["%s : %s" % (name, w) for w in warn]
            if entry is None:
                del ids[lyr.id()]
                continue
            layers_rt.append(entry)
            total_bytes += size
            if entry["bounds"] and raster.service(lyr) is None:
                extents.append(entry["bounds"])
            continue
        if lc.get("mode") == "proportional" and lc["prop"].get("field"):
            f = lc["prop"]["field"]
            i = lyr.fields().indexOf(f)
            vmax = float(lyr.maximumValue(i) or 0) if i >= 0 else 0
            res = symbology.proportional(lc, vmax)
            as_points = True
        else:
            res = symbology.translate(lyr, name)
            as_points = False
        for w in res["warnings"]:
            warnings.append("%s : %s" % (name, w))
        dg = None
        if not as_points and lc.get("diagrams", True) and diagrams.has_diagrams(lyr):
            dg = symbology.diagrams_of(lyr, scale_to_zoom)
            warnings += ["%s : %s" % (name, w) for w in dg.warnings]
            dg = dg if dg.spec else None
        accents = {}
        popup = lc.get("popup", {})
        pfields = [p for p in popup.get("fields", []) if p.get("show")]
        mapped = config.mapped_fields(lyr)
        pfields.sort(key=lambda p: p["name"] not in mapped)  # what the map shows comes first
        codes = {p["name"] for p in popup.get("fields", []) if (p.get("show") or p.get("filter")) and is_code(lyr, p["name"])}

        def field(p):
            return dict({"name": p["name"], "label": p.get("label") or p["name"]}, **({"code": True} if p["name"] in codes else {}))
        filters = [p for p in popup.get("fields", []) if p.get("filter") and lyr.fields().indexOf(p["name"]) >= 0]
        fields = list(dict.fromkeys(res["fields"] + [p["name"] for p in pfields + filters] +
                                    [x for x in (popup.get("title"), lc.get("label")) if x]))
        path = os.path.join(data_dir, lid + ".geojson")
        log(tr("Export de « %s »…") % name)
        n, size = exporter.write_layer(lyr, path, fields, precision, lc.get("simplify", 0), as_points,
                                       lc.get("label"), symbology.geom_kind(lyr) == "point",
                                       computed=res.get("computed"), keyed=res.get("keyed"),
                                       diagrams=dg, accents=accents)
        if accents.get("fixed"):
            repaired.setdefault(accents["fixed"], []).append(name)
        if accents.get("lost"):
            warnings.append(tr("%s : %d textes ont perdu leurs accents (�). Dans QGIS : Propriétés de la couche > Source > Encodage") % (name, accents["lost"]))
        if dg and n > 2000:
            warnings.append(tr("%s : %d diagrammes, l'affichage peut être lent") % (name, n))
        for iname, data in res.get("images", {}).items():
            if iname not in images:
                os.makedirs(os.path.join(data_dir, "img"), exist_ok=True)
                with open(os.path.join(data_dir, "img", iname + ".png"), "wb") as fimg:
                    fimg.write(data)
                images[iname] = {"url": "data/img/%s.png" % iname, "ratio": symbology.RATIO,
                                 "w": int.from_bytes(data[16:20], "big"), "h": int.from_bytes(data[20:24], "big")}
                total_bytes += len(data)
        total_feats += n
        total_bytes += size
        if n == 0:
            warnings.append(tr("%s : aucune entité exportée (couche vide, ou filtre trop strict)") % name)
        ext = exporter.extent_wgs84(lyr)
        if ext:
            extents.append(ext)
        overlay = None
        if res.get("overlay"):
            ov = symbology.render_overlay(lyr)
            if ov:
                oimg, corners = ov
                os.makedirs(os.path.join(data_dir, "img"), exist_ok=True)
                opath = os.path.join(data_dir, "img", lid + "-degrade.png")
                oimg.save(opath, "PNG")
                total_bytes += os.path.getsize(opath)
                overlay = {"url": "data/img/%s-degrade.png" % lid, "coordinates": corners}
            else:
                warnings.append(tr("%s : dégradé non rendu (emprise vide)") % name)
        zq = qgis_zoom_range(lyr)
        zmin = lc.get("minzoom") if lc.get("minzoom") is not None else zq[0]
        zmax = lc.get("maxzoom") if lc.get("maxzoom") is not None else zq[1]
        layers_rt.append({
            "overlay": overlay, "opacity": max(0, min(100, int(lc.get("opacity", 100)))) / 100,
            "minzoom": zmin, "maxzoom": zmax, "download": bool(lc.get("download")),
            "id": lid, "name": name, "file": "data/%s.geojson" % lid, "kind": res["kind"],
            "parts": res["parts"], "filter": res["filter"], "legend": res["legend"], "diagram": dg.spec if dg else None,
            "cluster": cluster_spec(lyr, lc, res, dg, theme["accent"]),
            "filters": [field(p) for p in filters],
            "popup": {"title": popup.get("title"), "fields": [field(p) for p in pfields]},
            "label": lc.get("label"), "visible": lc.get("visible", True), "toggle": lc.get("toggle", True),
            "inLegend": lc.get("legend", True), "count": n,
        })
        if n and not dg and size < 60 * 1048576:
            same.setdefault(accents["geometry"], []).insert(0, layers_rt[-1])  # top layer first
        log(tr("   %d entités, %.0f ko") % (n, size / 1024))
        if size > 25 * 1048576:
            warnings.append(tr("%s : fichier de %.0f Mo, au-delà de la limite de 25 Mo par fichier de Cloudflare Pages (simplifie ou filtre la couche)") % (name, size / 1048576))
        elif size > 8 * 1048576:
            warnings.append(tr("%s : fichier lourd (%.0f Mo) : une simplification accélérerait le chargement") % (name, size / 1048576))
        if lc.get("label") and n > 600:
            warnings.append(tr("%s : %d entités, seules les 600 plus grandes reçoivent une étiquette") % (name, n))
        for it in res["legend"].get("items", []):   # labels produced by PubMap: in the site language
            for fr in ("Autres valeurs", "Densité"):
                if it.get("label") == tr(fr):
                    it["label"] = tr_to(fr, lang)

    for n, names in repaired.items():
        names.reverse()
        shown = ", ".join(names[:3]) + (tr(" et %d autres") % (len(names) - 3) if len(names) > 3 else "")
        warnings.append(tr("%s : accents mal encodés réparés (%d textes)") % (shown, n))
    for group in same.values():
        if len(group) > 1:
            saved = exporter.share_file(group, out_dir)
            total_bytes -= saved
            log(tr("%d couches ont les mêmes contours : fichier partagé, %.1f Mo économisés") % (len(group), saved / 1048576))

    if missing:
        warnings.insert(0, tr("Source introuvable, non exporté : %s. Dans QGIS : clic droit sur la couche > Modifier la source de données") % ", ".join(reversed(missing)))

    # Area of interest: outline + veil
    territory = None
    t = cfg.get("territory", {})
    tl = project.mapLayer(t.get("layer")) if t.get("layer") else None
    if tl is not None:
        tp = os.path.join(data_dir, "_territoire.geojson")
        if exporter.write_union(tl, tp, precision):
            territory = {"file": "data/_territoire.geojson", "outline": t.get("outline", "#1d2321"),
                         "width": float(t.get("width", 2)), "mask": float(t.get("mask", 0.6))}
            total_bytes += os.path.getsize(tp)

    # Initial view
    view = dict(cfg["view"])
    bounds = view.get("bounds") if view.get("source") == "canevas" else None
    if view.get("source") == "territoire" and tl is not None:
        bounds = exporter.extent_wgs84(tl)
    if not bounds and view.get("source") == "canevas":  # no canvas (export without a GUI)
        bounds = exporter.project_view_wgs84(project)
    if not bounds and extents:
        bounds = [min(e[0] for e in extents), min(e[1] for e in extents), max(e[2] for e in extents), max(e[3] for e in extents)]
    view["bounds"] = bounds

    story = clean_tree(cfg["story"])
    chapters, ch_ids = [], set()
    for i, ch in enumerate(story.get("chapters", [])):
        cid = slug(ch.get("title"), "chapitre-%d" % (i + 1))
        while cid in ch_ids:
            cid += "-b"
        ch_ids.add(cid)
        chapters.append({
            "id": cid, "title": ch.get("title", ""), "text": ch.get("text", ""),
            "bounds": ch.get("bounds"),
            "layers": None if ch.get("layers") is None else [ids[x] for x in ch["layers"] if x in ids],
        })

    if cfg["layout"].get("folders", True):
        hidden = set()

        def mark(nodes, off):
            for n in nodes:
                if isinstance(n, dict):
                    mark(n["children"], off or not n["visible"])
                elif off:
                    hidden.add(n)
        mark(layer_tree(cfg, project, ids), False)
        for L in layers_rt:
            if L["id"] in hidden:
                L["visible"] = False

    single = [[ids[x] for x in s if x in ids] for s in stacked_maps(cfg, project)]
    single = [s for s in single if len(s) > 1]
    by_id = {L["id"]: L for L in layers_rt}
    for s in single:
        for x in [x for x in s if by_id[x]["visible"]][1:]:  # only the top one at opening
            by_id[x]["visible"] = False
        log(tr("%d cartes se recouvrent : le site les montre une à la fois (réglage « Cartes superposées », page Couches)") % len(s))

    runtime = {
        "generator": GENERATOR, "projectUrl": PROJECT_URL,
        "lang": lang,
        "meta": {k: story.get(k, "") for k in ("kicker", "title", "intro", "credits")},
        "figures": [f for f in story.get("figures", []) if f.get("value") or f.get("label")],
        "theme": theme, "layout": cfg["layout"],
        "fonts": {k: {"family": FONTS[theme[k]][1], "stack": FONTS[theme[k]][2]} for k in ("fontTitle", "fontBody")},
        "story": {"mode": story.get("mode", "onglets") if chapters else "aucun", "chapters": chapters},
        "basemap": basemaps.runtime_spec(cfg["basemap"], lang),
        "basemaps": [basemaps.runtime_spec(dict(cfg["basemap"], id=b), lang) for b in basemaps.choices(cfg["basemap"])],
        "territory": territory, "view": view,
        "layers": list(reversed(layers_rt)), "images": images,  # the site receives layers top to bottom, like QGIS
        "tree": layer_tree(cfg, project, ids) if cfg["layout"].get("folders", True) else None,
        "single": single,
        "tools": runtime_tools(cfg.get("tools", {})),
        "bookmarks": project_bookmarks(project),
        "advanced": cfg.get("advanced", {}),
    }
    with open(os.path.join(out_dir, "config.json"), "w", encoding="utf-8") as f:
        json.dump(clean_tree(runtime), f, ensure_ascii=False, indent=1)

    # Site files
    for name in ("pubmap.js", "pubmap.css", "favicon.png", "apple-touch-icon.png"):
        shutil.copy2(os.path.join(WEB, name), os.path.join(out_dir, name))
    lib = os.path.join(out_dir, "lib")
    os.makedirs(lib, exist_ok=True)
    for name in os.listdir(os.path.join(WEB, "lib")):
        shutil.copy2(os.path.join(WEB, "lib", name), os.path.join(lib, name))
    fonts = os.path.join(out_dir, "fonts")
    os.makedirs(fonts, exist_ok=True)
    for key in {theme["fontTitle"], theme["fontBody"]}:  # only the fonts in use
        for fn in os.listdir(os.path.join(WEB, "fonts")):
            if fn.startswith(key + "-latin") or fn == "LICENSE-%s.txt" % key:
                shutil.copy2(os.path.join(WEB, "fonts", fn), os.path.join(fonts, fn))
    with open(os.path.join(WEB, "index.html"), encoding="utf-8") as f:
        html = f.read()
    title = story.get("title") or site_t("Carte", lang)
    desc = re.sub(r"[*_\[\]()#]", "", (story.get("intro") or "").split("\n")[0])[:200]
    html = (html.replace("{{TITLE}}", escape(title)).replace("{{DESCRIPTION}}", escape(desc))
            .replace("{{GENERATOR}}", GENERATOR).replace("{{LANG}}", lang))
    og = ('<meta property="og:type" content="website">\n  <meta property="og:title" content="%s">\n'
          '  <meta property="og:description" content="%s">\n  <meta name="twitter:card" content="summary">'
          % (escape(title), escape(desc)))
    html = html.replace("{{OG}}", og)
    html = re.sub(r"\{\{t:([^}]+)\}\}", lambda m: escape(site_t(m.group(1), lang)), html)
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)
    # GitHub Pages runs Jekyll by default, which drops files starting with "_" (data/_territoire.geojson)
    with open(os.path.join(out_dir, ".nojekyll"), "w", encoding="utf-8"):
        pass

    # Files from a previous export that are no longer used (renamed or removed layers, fonts)
    keep = {L["id"] + ".geojson" for L in layers_rt} | {"_territoire.geojson"} if territory else {L["id"] + ".geojson" for L in layers_rt}
    for fn in os.listdir(data_dir):
        if fn.endswith(".geojson") and fn not in keep:
            os.remove(os.path.join(data_dir, fn))
    for fn in os.listdir(fonts):
        if not any(fn.startswith(k + "-latin") or fn == "LICENSE-%s.txt" % k for k in {theme["fontTitle"], theme["fontBody"]}):
            os.remove(os.path.join(fonts, fn))

    size = sum(os.path.getsize(os.path.join(dp, fn)) for dp, _, fns in os.walk(out_dir) for fn in fns)
    return {"layers": len(layers_rt), "features": total_feats, "data_bytes": total_bytes, "site_bytes": size,
            "warnings": warnings, "chapters": len(chapters)}
