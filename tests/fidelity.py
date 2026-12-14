"""Rendering fidelity: QGIS and the PubMap site draw the same extent, pixel for pixel, then are compared.

Step 1 (QGIS offscreen): exports the site without a basemap and renders the same view with QGIS.
    QT_QPA_PLATFORM=offscreen python3 tests/fidelity.py render <project.qgz> <site_dir> <qgis.png> [W H]
    -> writes the site, the QGIS image and <qgis.png>.json (address of the view to capture)
Step 2: capture of the site (tests/shot_cdp.py URL?vue=… site.png W H), and without labels:
    tests/shot_cdp.py URL?vue=… site-sans.png W H "$(python3 tests/fidelity.py nolabel-js)"
Step 3: comparison
    python3 tests/fidelity.py compare <qgis.png> <site.png> <diff.png>

Measures (on pixels where at least one image draws something, shared white background excluded):
- strict: same pixel, close colour (RGB distance < 40 out of 441);
- tolerant: close colour within 2 px (antialiasing, position rounding).
"""
import json
import math
import os
import sys

W0, H0 = 1200, 800
R_EARTH = 6378137.0
WORLD = 2 * math.pi * R_EARTH   # 40,075,016.686 m: width of the world in Web Mercator


def render(proj, site_dir, png, W=W0, H=H0):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    from qgis.core import (QgsApplication, QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsMapRendererCustomPainterJob,
                           QgsMapSettings, QgsPointXY, QgsProject, QgsRectangle, QgsVectorLayer)
    from qgis.PyQt.QtCore import QSize
    from qgis.PyQt.QtGui import QColor, QImage, QPainter
    app = QgsApplication([], False)
    app.initQgis()
    from pubmap.core import builder, config
    p = QgsProject.instance()
    p.read(proj)
    root = p.layerTreeRoot()
    cfg = config.default_config()
    vis = []
    for node in root.findLayers():
        lyr = node.layer()
        if isinstance(lyr, QgsVectorLayer) and lyr.isSpatial():
            lc = cfg["layers"][lyr.id()] = config.layer_defaults(lyr)
            lc["enabled"] = True
            lc["visible"] = node.isVisible()
            if node.isVisible():
                vis.append(lyr)
    cfg["layout"]["folders"] = False
    cfg["basemap"].update(id="aucun", choices=["aucun"])
    cfg["theme"]["mapBg"] = "#ffffff"
    cfg["view"].update(source="couches", minZoom=0, maxZoom=24)
    cfg["tools"] = {k: False for k in cfg["tools"]}
    cfg["advanced"]["css"] = ("#pm-panneau,#pm-replier,.maplibregl-control-container,.pm-coords,.pm-bulle"
                              "{display:none!important} #pm-carte{position:fixed!important;inset:0!important}")
    builder.build(cfg, site_dir, p, log=lambda m: None)

    # Extent: that of the visible layers, in Web Mercator
    merc = QgsCoordinateReferenceSystem("EPSG:3857")
    ext = None
    for lyr in vis:
        if lyr.featureCount() == 0 or lyr.extent().isNull() or lyr.extent().isEmpty() and lyr.geometryType() != 0:
            continue
        try:
            r = QgsCoordinateTransform(lyr.crs(), merc, p).transformBoundingBox(lyr.extent())
        except Exception:  # noqa: BLE001
            continue
        if all(math.isfinite(v) for v in (r.xMinimum(), r.yMinimum(), r.xMaximum(), r.yMaximum())) and r.width() < WORLD:
            if r.width() == 0 and r.height() == 0:
                r = QgsRectangle(r.xMinimum() - 50, r.yMinimum() - 50, r.xMaximum() + 50, r.yMaximum() + 50)
            if ext is None:
                ext = QgsRectangle(r)
            else:
                ext.combineExtentWith(r)
    res = max(ext.width() / W, ext.height() / H) * 1.06  # Mercator metres per pixel
    z = math.log2(WORLD / (512 * res))
    cx, cy = ext.center().x(), ext.center().y()
    lng = math.degrees(cx / R_EARTH)
    lat = math.degrees(2 * math.atan(math.exp(cy / R_EARTH)) - math.pi / 2)
    view = QgsRectangle(cx - W / 2 * res, cy - H / 2 * res, cx + W / 2 * res, cy + H / 2 * res)

    # QGIS rendering of the same view: visible vector layers, project render order, 96 dpi
    order = [lyr for lyr in root.layerOrder() if lyr in vis]
    ms = QgsMapSettings()
    ms.setLayers(order)
    ms.setDestinationCrs(merc)
    ms.setExtent(view)
    ms.setOutputSize(QSize(W, H))
    ms.setOutputDpi(96)
    ms.setBackgroundColor(QColor("#ffffff"))
    ms.setTransformContext(p.transformContext())
    ms.setLabelingEngineSettings(p.labelingEngineSettings())
    ms.setFlag(QgsMapSettings.Flag.Antialiasing, True)
    for labels, out in ((True, png), (False, png[:-4] + "-sans.png")):  # with and without labels
        ms.setFlag(QgsMapSettings.Flag.DrawLabeling, labels)
        img = QImage(QSize(W, H), QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(QColor("#ffffff"))
        painter = QPainter(img)
        job = QgsMapRendererCustomPainterJob(ms, painter)
        job.start()
        job.waitForFinished()
        painter.end()
        img.save(out)
    others = [n.layer().name() for n in root.findLayers() if n.isVisible() and n.layer() is not None and n.layer() not in vis]
    info = {"vue": "%.6f/%.7f/%.7f" % (z, lat, lng), "zoom": z, "layers": len(vis), "non_vector_visible": others}
    json.dump(info, open(png + ".json", "w"), ensure_ascii=False)
    print(json.dumps(info, ensure_ascii=False))
    app.exitQgis()


def compare(a_png, b_png, diff_png, tol_px=2, dist=40.0, bg_dist=12.0):
    import numpy as np
    from PIL import Image
    A = np.asarray(Image.open(a_png).convert("RGB"), dtype=np.float32)
    B = np.asarray(Image.open(b_png).convert("RGB").resize((A.shape[1], A.shape[0])), dtype=np.float32)
    white = np.array([255, 255, 255], np.float32)
    ca = np.linalg.norm(A - white, axis=2) > bg_dist
    cb = np.linalg.norm(B - white, axis=2) > bg_dist
    content = ca | cb
    n = int(content.sum()) or 1
    strict = np.linalg.norm(A - B, axis=2) < dist

    def near(X, Y):  # for each pixel of X: is there a close colour in Y within tol_px?
        best = np.full(X.shape[:2], np.inf, np.float32)
        H, W = X.shape[:2]
        P = np.pad(Y, ((tol_px, tol_px), (tol_px, tol_px), (0, 0)), mode="edge")
        for dy in range(-tol_px, tol_px + 1):
            for dx in range(-tol_px, tol_px + 1):
                if dx * dx + dy * dy > tol_px * tol_px:
                    continue
                S = P[tol_px + dy:tol_px + dy + H, tol_px + dx:tol_px + dx + W]
                best = np.minimum(best, np.linalg.norm(X - S, axis=2))
        return best < dist
    tol = near(A, B) & near(B, A)
    s_strict = float((strict & content).sum()) / n * 100
    s_tol = float((tol & content).sum()) / n * 100
    # coverage: what QGIS draws and the site draws too (shapes present or missing)
    cover = float((ca & cb).sum()) / (float(ca.sum()) or 1) * 100
    extra = float((cb & ~ca).sum()) / (float(cb.sum()) or 1) * 100
    # control image: QGIS | site | differences (red = different, grey = identical)
    D = np.full(A.shape, 255, np.uint8)
    D[content & tol] = (190, 190, 190)
    D[content & ~tol] = (220, 30, 30)
    h = A.shape[0]
    out = Image.new("RGB", (A.shape[1] * 3 + 20, h), "white")
    out.paste(Image.fromarray(A.astype(np.uint8)), (0, 0))
    out.paste(Image.fromarray(B.astype(np.uint8)), (A.shape[1] + 10, 0))
    out.paste(Image.fromarray(D), (2 * A.shape[1] + 20, 0))
    out.save(diff_png)
    r = {"strict": round(s_strict, 1), "tolerant": round(s_tol, 1), "formes_couvertes": round(cover, 1),
         "en_trop": round(extra, 1), "pixels_dessines": n}
    print(json.dumps(r))
    return r


if __name__ == "__main__":
    if sys.argv[1] == "nolabel-js":
        print("pubmap.getStyle().layers.filter(l => l.type === 'symbol').forEach(l => "
              "pubmap.setLayoutProperty(l.id, 'text-field', ''));"
              "document.head.insertAdjacentHTML('beforeend', '<style>.pm-etiquette{display:none!important}</style>')")
    elif sys.argv[1] == "render":
        dims = [int(x) for x in sys.argv[5:7]] if len(sys.argv) > 6 else [W0, H0]
        render(sys.argv[2], sys.argv[3], sys.argv[4], *dims)
    else:
        compare(sys.argv[2], sys.argv[3], sys.argv[4])
