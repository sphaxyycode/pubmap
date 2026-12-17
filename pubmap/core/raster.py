"""Raster layers: web services (WMS, WMTS, XYZ) used directly by the site, or an image drawn by QGIS at export."""
import math
import os
import re
from html import escape
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit

from qgis.core import (
    QgsBlockingNetworkRequest, QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsHueSaturationFilter,
    QgsMapRendererSequentialJob, QgsMapSettings, QgsProject, QgsProviderRegistry, QgsRectangle,
)
from qgis.PyQt.QtCore import QSize, QUrl
from qgis.PyQt.QtGui import QColor, QImageWriter
from qgis.PyQt.QtNetwork import QNetworkRequest

from .symbology import _enum
from ..i18n import tr

SECRET = re.compile(r"[?&](api_?key|key|token|access_token|password)=", re.I)
SIZES = (2048, 4096, 8192)


def is_raster(layer):
    return layer is not None and layer.type() == 1


def _params(layer):
    return QgsProviderRegistry.instance().decodeUri("wms", layer.source()) if layer.providerType() == "wms" else {}


def service(layer):
    """'xyz', 'wmts', 'wms' or None (file, database, other service: the site needs an image)."""
    p = _params(layer)
    if not p.get("url"):
        return None
    return "xyz" if p.get("type") == "xyz" else "wmts" if p.get("tileMatrixSet") else "wms"


def _many(v):
    return ",".join(v) if isinstance(v, (list, tuple)) else (v or "")


def _base(url, drop=()):
    """Address of the service ending with ? or &, without the parameters PubMap writes itself."""
    u = urlsplit(url)
    skip = {"service", "request", "version"} | set(drop)
    q = [(k, v) for k, v in parse_qsl(u.query, keep_blank_values=True) if k.lower() not in skip]
    return urlunsplit((u.scheme, u.netloc, u.path, "", "")) + "?" + (urlencode(q) + "&" if q else "")


def attribution(layer):
    try:
        text = layer.serverProperties().attribution() or ""
        url = layer.serverProperties().attributionUrl() or ""
    except AttributeError:
        text, url = layer.attribution() or "", layer.attributionUrl() or ""
    text = re.sub(r"<[^>]+>", "", text or "; ".join(layer.metadata().rights())).strip()
    if text and re.match(r"https?://", url):
        return '<a href="%s" target="_blank" rel="noopener">%s</a>' % (escape(url, True), escape(text))
    return escape(text)


def _paint(layer):
    """QGIS brightness, contrast and saturation, for tiles the browser draws itself."""
    out = {}
    hs, bc = layer.hueSaturationFilter(), layer.brightnessFilter()
    if hs is not None:
        if hs.grayscaleMode() != _enum(QgsHueSaturationFilter, "GrayscaleMode", "GrayscaleOff"):
            out["raster-saturation"] = -1
        elif hs.saturation():
            out["raster-saturation"] = round(max(-1, min(1, hs.saturation() / 100)), 2)
    if bc is not None:
        if bc.contrast():
            out["raster-contrast"] = round(max(-1, min(1, bc.contrast() / 100)), 2)
        b = bc.brightness() / 255
        if b > 0:
            out["raster-brightness-min"] = round(min(b, 1), 2)
        elif b < 0:
            out["raster-brightness-max"] = round(max(0, 1 + b), 2)
    return out


def direct(layer, info=True):
    """Description of the service for the site: (dict or None, reason if None)."""
    kind, p = service(layer), _params(layer)
    if kind is None:
        return None, tr("ce n'est pas un service web")
    if p.get("authcfg") or p.get("username") or p.get("password"):
        return None, tr("service protégé par un identifiant, qui serait publié avec le site")
    url, out = p["url"], {"tileSize": 256, "attribution": attribution(layer), "paint": _paint(layer)}
    fmt = p.get("format") or "image/png"
    if kind == "xyz":
        if "{q}" in url or p.get("interpretation") not in (None, "", "default"):
            return None, tr("type de tuiles non pris en charge par le navigateur")
        if "{-y}" in url:
            url, out["scheme"] = url.replace("{-y}", "{y}"), "tms"
        out["tiles"] = [url]
        for k, key in (("zmin", "minzoom"), ("zmax", "maxzoom")):
            if str(p.get(k, "")).isdigit():
                out[key] = int(p[k])
    elif kind == "wmts":
        tms = p["tileMatrixSet"]
        if p.get("crs", "EPSG:3857") not in ("EPSG:3857", "EPSG:900913"):
            return None, tr("grille de tuiles dans une autre projection que celle du web (EPSG:3857)")
        if urlsplit(url).path.lower().endswith(".xml"):
            return None, tr("service WMTS sans adresse de requête (REST)")
        matrix = quote(tms + ":", safe=":") + "{z}" if tms.upper().startswith("EPSG:") else "{z}"
        out["tiles"] = [_base(url, ("layer", "style", "format", "tilematrixset")) + "SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&" + urlencode(
            {"LAYER": _many(p.get("layers")), "STYLE": _many(p.get("styles")), "FORMAT": fmt, "TILEMATRIXSET": tms}) +
            "&TILEMATRIX=" + matrix + "&TILEROW={y}&TILECOL={x}"]
        out["maxzoom"] = 19
    else:
        base = _base(url, ("layers", "styles", "format", "crs", "srs", "bbox", "width", "height", "transparent"))
        layers, styles = _many(p.get("layers")), _many(p.get("styles"))
        common = urlencode({"LAYERS": layers, "STYLES": styles, "CRS": "EPSG:3857", "FORMAT": fmt, "TRANSPARENT": "TRUE"})
        out["tileSize"] = 512
        out["tiles"] = [base + "SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&" + common + "&WIDTH=512&HEIGHT=512&BBOX={bbox-epsg-3857}"]
        if info:
            out["info"] = (base + "SERVICE=WMS&VERSION=1.3.0&REQUEST=GetFeatureInfo&" + common + "&" + urlencode({"QUERY_LAYERS": layers}) +
                           "&WIDTH=101&HEIGHT=101&I=50&J=50&FEATURE_COUNT=6&BBOX={bbox}&INFO_FORMAT={format}")
        out["legend"] = [base + "SERVICE=WMS&VERSION=1.3.0&REQUEST=GetLegendGraphic&SLD_VERSION=1.1.0&FORMAT=image%2Fpng&" +
                         urlencode({"LAYER": x, "STYLE": st}) for x, st in zip(layers.split(","), (styles.split(",") + [""] * 99))]
    return out, ""


def check(spec, bounds=None):
    """Asks the service for one tile, as a browser would. Returns the problem found, or ""."""
    url = spec["tiles"][0]
    lon, lat = ((bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2) if bounds else (2.35, 46.6)
    z = min(max(spec.get("minzoom") or 0, 8), spec.get("maxzoom") or 22)
    n = 2 ** z
    x = int((lon + 180) / 360 * n)
    y = int((1 - math.asinh(math.tan(math.radians(max(-85, min(85, lat))))) / math.pi) / 2 * n)
    size = 40075016.6856 / n
    west, north = x * size - 20037508.3428, 20037508.3428 - y * size
    url = (url.replace("{z}", str(z)).replace("{x}", str(x)).replace("{y}", str(n - 1 - y if spec.get("scheme") == "tms" else y))
           .replace("{bbox-epsg-3857}", "%f,%f,%f,%f" % (west, north - size, west + size, north)))
    req = QNetworkRequest(QUrl(url))
    req.setRawHeader(b"Origin", b"https://example.org")
    if hasattr(req, "setTransferTimeout"):
        req.setTransferTimeout(8000)
    net = QgsBlockingNetworkRequest()
    err = net.get(req, True)
    reply = net.reply()
    if err != _enum(QgsBlockingNetworkRequest, "ErrorCode", "NoError"):
        return tr("le service n'a pas répondu à l'essai (%s)") % (net.errorMessage() or "?")[:120]
    if "image" not in bytes(reply.rawHeader(b"Content-Type")).decode("latin-1").lower():
        return tr("le service n'a pas renvoyé d'image en projection web (EPSG:3857)")
    if not bytes(reply.rawHeader(b"Access-Control-Allow-Origin")):
        return tr("ce serveur interdit l'affichage depuis un autre site (CORS) : choisis « Image figée »")
    return ""


def render_mercator(layer, extent, max_px):
    """Draws a layer in Web Mercator: (QImage, [[lon, lat] × 4 corners, clockwise from the top left])."""
    wgs, merc = QgsCoordinateReferenceSystem("EPSG:4326"), QgsCoordinateReferenceSystem("EPSG:3857")
    k = max_px / max(extent.width(), extent.height())
    ms = QgsMapSettings()
    ms.setLayers([layer])
    ms.setDestinationCrs(merc)
    ms.setTransformContext(QgsProject.instance().transformContext())
    ms.setExtent(extent)
    ms.setOutputSize(QSize(max(2, int(extent.width() * k)), max(2, int(extent.height() * k))))
    ms.setBackgroundColor(QColor(0, 0, 0, 0))
    ms.setOutputDpi(96)
    job = QgsMapRendererSequentialJob(ms)
    job.start()
    job.waitForFinished()
    ext, ct = ms.visibleExtent(), QgsCoordinateTransform(merc, wgs, QgsProject.instance())
    corners = []
    for x, y in ((ext.xMinimum(), ext.yMaximum()), (ext.xMaximum(), ext.yMaximum()),
                 (ext.xMaximum(), ext.yMinimum()), (ext.xMinimum(), ext.yMinimum())):
        pt = ct.transform(x, y)
        corners.append([round(pt.x(), 7), round(pt.y(), 7)])
    return job.renderedImage(), corners


def picture(layer, folder, name, max_px=4096, clip=None):
    """Draws the layer into folder/name.(webp|png). clip: WGS 84 bounds, for services that cover the whole world.

    Returns (file name, corners) or None if there is nothing to draw."""
    from .exporter import extent_wgs84
    b = extent_wgs84(layer) or clip
    if not b:
        return None
    if clip and service(layer) is not None:
        b = [max(b[0], clip[0]), max(b[1], clip[1]), min(b[2], clip[2]), min(b[3], clip[3])]
    if b[0] >= b[2] or b[1] >= b[3]:
        return None
    ct = QgsCoordinateTransform(QgsCoordinateReferenceSystem("EPSG:4326"), QgsCoordinateReferenceSystem("EPSG:3857"), QgsProject.instance())
    ext = ct.transformBoundingBox(QgsRectangle(*b))
    clone = layer.clone()
    clone.setOpacity(1.0)  # the opacity is applied by the site
    try:  # no more pixels than the data has
        native = max(layer.width(), layer.height()) if layer.providerType() == "gdal" else 0
        img, corners = render_mercator(clone, ext, min(max_px, int(native * 1.2)) if native else max_px)
    finally:
        del clone
    if img.isNull():
        return None
    photo = layer.renderer() is not None and layer.renderer().type() in ("multibandcolor", "singlebandgray", "hillshade", "singlebandcolordata")
    fn = name + (".webp" if photo and b"webp" in [bytes(x) for x in QImageWriter.supportedImageFormats()] else ".png")
    w = QImageWriter(os.path.join(folder, fn))
    if fn.endswith(".webp"):
        w.setQuality(82)
    return (fn, corners) if w.write(img) else None


def legend_items(layer, most=24):
    """Classes or colour ramp of a single-band raster."""
    from .symbology import css_color
    r = layer.renderer()
    items = r.legendSymbologyItems() if r is not None else []
    items = [(lab, col) for lab, col in items if lab or len(items) > 1]
    if len(items) > most:  # a continuous ramp: keep evenly spread values
        items = [items[round(i * (len(items) - 1) / 9)] for i in range(10)]
    return [{"kind": "fill", "label": str(lab), "fill": css_color(col)} for lab, col in items]
