"""Translates QGIS symbology into MapLibre GL layers.

Principles
- Each QGIS symbol becomes a list of MapLibre "parts" (fill, line, circle, symbol, heatmap).
- Symbols MapLibre cannot draw (SVG, shapes, fonts, patterns, hatches, markers along lines) are
  drawn by QGIS itself as PNG images, shown as icons or patterns: the rendering stays true to
  the project.
- Categorized / graduated on a field: MapLibre `case` expressions. Rule-based renderers, classifications
  on an expression and any other renderer: QGIS computes each feature's legend key at export (`_k`),
  which MapLibre then filters on.
- Data-defined properties (size, angle, colours, width, offset, enabled): evaluated feature by
  feature at export (`_d…` fields).
"""
import hashlib
import json
import math
import re

from qgis.core import (
    Qgis, QgsCategorizedSymbolRenderer, QgsExpressionContext, QgsExpressionContextUtils, QgsFeatureRequest, QgsFillSymbol,
    QgsGraduatedSymbolRenderer, QgsMapToPixel, QgsMapUnitScale, QgsPointXY, QgsProperty, QgsRenderContext,
    QgsRuleBasedRenderer, QgsSimpleFillSymbolLayer, QgsSimpleLineSymbolLayer, QgsSimpleMarkerSymbolLayer,
    QgsSingleSymbolRenderer, QgsSymbolLayer, QgsWkbTypes,
)
from qgis.PyQt.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, QSize, Qt
from qgis.PyQt.QtGui import QColor, QImage, QPainter, QPen, QPolygonF
from ..i18n import tr

TRANSPARENT = "rgba(0,0,0,0)"
OFFSET_SIGN = 1  # QGIS -> MapLibre offset direction (checked with a rendering test)
RATIO = 2  # images are drawn at double density (Retina screens)


def _enum(owner, group, name):
    grp = getattr(owner, group, owner)
    return getattr(grp, name, getattr(owner, name, None))


NO_PEN = _enum(Qt, "PenStyle", "NoPen")
NO_BRUSH = _enum(Qt, "BrushStyle", "NoBrush")
SOLID_BRUSH = _enum(Qt, "BrushStyle", "SolidPattern")
DASHES = {
    _enum(Qt, "PenStyle", "DashLine"): [4, 2],
    _enum(Qt, "PenStyle", "DotLine"): [1, 2],
    _enum(Qt, "PenStyle", "DashDotLine"): [4, 2, 1, 2],
    _enum(Qt, "PenStyle", "DashDotDotLine"): [4, 2, 1, 2, 1, 2],
}
CAPS = {_enum(Qt, "PenCapStyle", "FlatCap"): "butt", _enum(Qt, "PenCapStyle", "RoundCap"): "round",
        _enum(Qt, "PenCapStyle", "SquareCap"): "square"}
JOINS = {_enum(Qt, "PenJoinStyle", "MiterJoin"): "miter", _enum(Qt, "PenJoinStyle", "RoundJoin"): "round",
         _enum(Qt, "PenJoinStyle", "BevelJoin"): "bevel"}
FMT_ARGB = _enum(QImage, "Format", "Format_ARGB32_Premultiplied")
ANTIALIAS = _enum(QPainter, "RenderHint", "Antialiasing")


def _pk(name):
    """Data-defined property key (recent or older QGIS 3.x)."""
    prop = getattr(QgsSymbolLayer, "Property", None)
    if prop is not None and hasattr(prop, name):
        return getattr(prop, name)
    return getattr(QgsSymbolLayer, "Property" + name)


P_SIZE, P_ANGLE, P_FILL, P_STROKE = _pk("Size"), _pk("Angle"), _pk("FillColor"), _pk("StrokeColor")
P_SWIDTH, P_OFFSET, P_ENABLED = _pk("StrokeWidth"), _pk("Offset"), _pk("LayerEnabled")


def _prop_name(key):
    try:
        return QgsSymbolLayer.propertyDefinitions()[key].name()
    except Exception:  # noqa: BLE001
        return str(key)


def geom_kind(layer):
    """'point', 'line' or 'polygon'."""
    gt = layer.geometryType()
    gtypes = getattr(Qgis, "GeometryType", None)
    pairs = []
    if gtypes is not None:
        pairs += [(gtypes.Point, "point"), (gtypes.Line, "line"), (gtypes.Polygon, "polygon")]
    pairs += [(getattr(QgsWkbTypes, n, None), k) for n, k in
              (("PointGeometry", "point"), ("LineGeometry", "line"), ("PolygonGeometry", "polygon"))]
    for value, kind in pairs:
        if value is not None and gt == value:
            return kind
    return "polygon"


def _is_circle(shape):
    shapes = getattr(Qgis, "MarkerShape", None)
    circle = getattr(shapes, "Circle", None) if shapes is not None else None
    if circle is None:
        from qgis.core import QgsSimpleMarkerSymbolLayerBase
        circle = getattr(QgsSimpleMarkerSymbolLayerBase, "Circle", None)
    return shape == circle


def css_color(qcolor, factor=1.0):
    a = round(qcolor.alphaF() * factor, 3)
    if a >= 0.999:
        return qcolor.name()  # #rrggbb
    return "rgba(%d,%d,%d,%s)" % (qcolor.red(), qcolor.green(), qcolor.blue(), a)


def _mix(c1, c2):
    return QColor((c1.red() + c2.red()) // 2, (c1.green() + c2.green()) // 2, (c1.blue() + c2.blue()) // 2,
                  (c1.alpha() + c2.alpha()) // 2)


class _Px:
    """Converts QGIS units (mm, pt, px, inches, map units) to screen pixels (96 dpi)."""

    def __init__(self):
        self.ctx = QgsRenderContext()
        self.ctx.setScaleFactor(96 / 25.4)
        self.ctx.setMapToPixel(QgsMapToPixel(5.0))  # map units: approximation at about 1:19,000

    def __call__(self, value, unit):
        try:
            return round(self.ctx.convertToPainterUnits(value, unit, QgsMapUnitScale()), 2)
        except TypeError:
            return round(value * 96 / 25.4, 2)


PX = None


def to_px(value, unit):
    global PX
    if PX is None:
        PX = _Px()
    return PX(value, unit)


# ---------------------------------------------------------------------------------------------- map units
def unit_kind(unit):
    """'map' (map units), 'meters' (metres at scale) or None (fixed size on screen)."""
    ru = getattr(Qgis, "RenderUnit", None)
    if ru is not None:
        if unit == getattr(ru, "MapUnits", None):
            return "map"
        if unit == getattr(ru, "MetersInMapUnits", None):
            return "meters"
    from qgis.core import QgsUnitTypes
    if unit == getattr(QgsUnitTypes, "RenderMapUnits", object()):
        return "map"
    if unit == getattr(QgsUnitTypes, "RenderMetersInMapUnits", object()):
        return "meters"
    return None


MPP0 = 78271.517  # metres per CSS pixel at zoom 0 at the equator (MapLibre 512 px tiles)


def _zoom_scaled(meters_expr, lat, icon=False):
    """Size in metres -> pixels depending on zoom: px = m · 2^z / (MPP0 · cos φ).

    icon: one stop per zoom level, because MapLibre caps a data-driven icon size at each stop."""
    k = 1 / (MPP0 * max(math.cos(math.radians(lat)), 0.05))
    if isinstance(meters_expr, (int, float)):
        return ["interpolate", ["exponential", 2], ["zoom"], 0, meters_expr * k, 24, meters_expr * k * 2 ** 24]
    if icon:
        return ["interpolate", ["exponential", 2], ["zoom"]] + [x for z in range(25) for x in (z, ["*", meters_expr, k * 2 ** z])]
    return ["interpolate", ["exponential", 2], ["zoom"], 0, ["*", meters_expr, k], 24, ["*", meters_expr, k * 2 ** 24]]


def size_value(T, value, unit, dd_name=None, minimum=0.0):  # noqa: C901
    """Size (width, radius…): number of pixels, or a zoom expression if the unit is geographic."""
    uk = unit_kind(unit)
    if uk is None:
        base = max(to_px(value, unit), minimum)
        return _num(dd_name, base) if dd_name else base
    meters = value * (T.mu2m if uk == "map" else 1.0)
    if dd_name:
        return _zoom_scaled(["*", _num(dd_name, value), T.mu2m if uk == "map" else 1.0], T.lat)
    return _zoom_scaled(meters, T.lat)


def _dd_conv(unit):
    return "num" if unit_kind(unit) else "px"


# ---------------------------------------------------------------------------------------------- images
def _png(img):
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.OpenModeFlag.WriteOnly if hasattr(QIODevice, "OpenModeFlag") else QIODevice.WriteOnly)
    img.save(buf, "PNG")
    buf.close()
    return bytes(ba)


def _render_ctx(painter, layer=None):
    ctx = QgsRenderContext.fromQPainter(painter)
    ctx.setScaleFactor(96 / 25.4 * RATIO)
    ctx.setMapToPixel(QgsMapToPixel(5.0 / RATIO))
    flag = _enum(Qgis, "RenderContextFlag", "Antialiasing")
    if flag is not None:
        ctx.setFlag(flag, True)
    ec = QgsExpressionContext(QgsExpressionContextUtils.globalProjectLayerScopes(layer)) if layer else QgsExpressionContext()
    ctx.setExpressionContext(ec)
    return ctx


def _crop_centered(img):
    """Crops around the centre (the anchor stays at the centre). Returns None if the image is empty."""
    w, h = img.width(), img.height()
    cx, cy = w / 2, h / 2
    alpha = None
    try:
        import numpy as np
        ptr = img.constBits()
        ptr.setsize(img.sizeInBytes() if hasattr(img, "sizeInBytes") else img.byteCount())
        arr = np.frombuffer(ptr, np.uint8).reshape(h, img.bytesPerLine())[:, : w * 4].reshape(h, w, 4)
        alpha = arr[:, :, 3]
        ys, xs = np.nonzero(alpha > 8)
        if len(xs) == 0:
            return None
        hw = int(max(abs(xs.min() - cx), abs(xs.max() + 1 - cx))) + 2
        hh = int(max(abs(ys.min() - cy), abs(ys.max() + 1 - cy))) + 2
    except Exception:  # noqa: BLE001 — sans numpy : balayage simple
        xs, ys = [], []
        for y in range(0, h, 2):
            for x in range(0, w, 2):
                if QColor.fromRgba(img.pixel(x, y)).alpha() > 8:
                    xs.append(x)
                    ys.append(y)
        if not xs:
            return None
        hw = int(max(abs(min(xs) - cx), abs(max(xs) + 2 - cx))) + 2
        hh = int(max(abs(min(ys) - cy), abs(max(ys) + 2 - cy))) + 2
    return img.copy(int(cx - hw), int(cy - hh), 2 * hw, 2 * hh)


def map_unit_size(symbol):
    """Largest size expressed in map units within a marker symbol (0 if none)."""
    best = 0.0
    for sl in symbol.symbolLayers():
        if hasattr(sl, "sizeUnit") and unit_kind(sl.sizeUnit()) and hasattr(sl, "size"):
            best = max(best, sl.size())
    return best


def render_marker(symbol, layer=None, mupp=None):
    """Draws a QGIS marker symbol (without its data-defined sizes/angles); QImage or None.

    mupp: map units per image pixel, for symbols sized in map units.
    """
    sym = symbol.clone()
    for sl in sym.symbolLayers():
        p = sl.dataDefinedProperties()
        for key in (P_SIZE, P_ANGLE, P_OFFSET):
            if p.isActive(key):
                p.setProperty(key, QgsProperty())
        sl.setDataDefinedProperties(p)
    size = 600
    img = QImage(size, size, FMT_ARGB)
    img.fill(0)
    painter = QPainter(img)
    painter.setRenderHint(ANTIALIAS)
    ctx = _render_ctx(painter, layer)
    if mupp:
        ctx.setMapToPixel(QgsMapToPixel(mupp))
    sym.startRender(ctx)
    sym.renderPoint(QPointF(size / 2, size / 2), None, ctx)
    sym.stopRender(ctx)
    painter.end()
    return _crop_centered(img)


def render_fill_tile(symbol_layer, layer=None, tile_px=64):
    """Pattern tile of any QGIS fill (drawn by QGIS)."""
    sym = QgsFillSymbol([symbol_layer.clone()])
    n = tile_px * RATIO
    img = QImage(n, n, FMT_ARGB)
    img.fill(0)
    painter = QPainter(img)
    painter.setRenderHint(ANTIALIAS)
    ctx = _render_ctx(painter, layer)
    poly = QPolygonF([QPointF(-20, -20), QPointF(n + 20, -20), QPointF(n + 20, n + 20), QPointF(-20, n + 20), QPointF(-20, -20)])
    sym.startRender(ctx)
    sym.renderPolygon(poly, None, None, ctx)
    sym.stopRender(ctx)
    painter.end()
    return img


def hatch_tile(angle_deg, spacing_px, width_px, color):
    """Seamless hatch tile: parallel lines at any angle."""
    d = max(3, round(spacing_px * RATIO))
    lw = max(1.0, width_px * RATIO)
    t = math.radians(angle_deg % 180)
    s, c = math.sin(t), math.cos(t)
    if abs(s) < 0.02:
        W, H = d, d
        segs = [(QPointF(-d, d / 2), QPointF(2 * d, d / 2))]
    elif abs(c) < 0.02:
        W, H = d, d
        segs = [(QPointF(d / 2, -d), QPointF(d / 2, 2 * d))]
    else:
        W, H = max(2, round(d / abs(s))), max(2, round(d / abs(c)))
        L = 3 * (W + H)
        dx, dy = c, -s  # y points down in the image
        segs = [(QPointF(i * W - L * dx, -L * dy), QPointF(i * W + L * dx, L * dy)) for i in range(-4, 6)]
    img = QImage(int(W), int(H), FMT_ARGB)
    img.fill(0)
    p = QPainter(img)
    p.setRenderHint(ANTIALIAS)
    pen = QPen(color)
    pen.setWidthF(lw)
    p.setPen(pen)
    for a, b in segs:
        for ox in (-W, 0, W):
            for oy in (-H, 0, H):
                p.drawLine(QPointF(a.x() + ox, a.y() + oy), QPointF(b.x() + ox, b.y() + oy))
    p.end()
    return img


def tick_image(length_px, width_px, color, angle_deg=90):
    """Perpendicular tick (hashed line); the image x axis follows the line in MapLibre."""
    L = max(2.0, length_px * RATIO)
    n = int(L + 4)
    img = QImage(n, n, FMT_ARGB)
    img.fill(0)
    p = QPainter(img)
    p.setRenderHint(ANTIALIAS)
    pen = QPen(color)
    pen.setWidthF(max(1.0, width_px * RATIO))
    p.setPen(pen)
    t = math.radians(angle_deg)
    dx, dy = math.cos(t) * L / 2, -math.sin(t) * L / 2
    p.drawLine(QPointF(n / 2 - dx, n / 2 - dy), QPointF(n / 2 + dx, n / 2 + dy))
    p.end()
    return img


def arrow_head(length_px, width_px, color):
    """Arrow head pointing towards +x (line direction)."""
    w, h = max(4, int(length_px * RATIO)), max(4, int(width_px * RATIO))
    img = QImage(w, h, FMT_ARGB)
    img.fill(0)
    p = QPainter(img)
    p.setRenderHint(ANTIALIAS)
    p.setPen(_enum(Qt, "PenStyle", "NoPen"))
    p.setBrush(color)
    p.drawPolygon(QPolygonF([QPointF(0, 0), QPointF(w, h / 2), QPointF(0, h)]))
    p.end()
    return img


# ---------------------------------------------------------------------------------------------- context
class _T:
    """State of a translation: warnings, images, fields computed at export."""

    def __init__(self, layer):
        self.layer = layer
        self.warnings = []
        self.images = {}      # name -> PNG bytes
        self.computed = {}    # name -> {prop, conv, unit}
        self.keyed = False
        self.overlay = False
        self.lat, self.mu2m = 45.0, 1.0
        try:
            from qgis.core import QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsProject, QgsUnitTypes
            ext = layer.extent()
            if not ext.isNull():  # (a row of points has an extent without a height: still a valid centre)
                ct = QgsCoordinateTransform(layer.crs(), QgsCoordinateReferenceSystem("EPSG:4326"), QgsProject.instance())
                self.lat = ct.transform(ext.center()).y()
            crs = QgsProject.instance().crs()  # "map units" are those of the map, not of the layer
            if not crs.isValid():
                crs = layer.crs()
            meters = getattr(getattr(Qgis, "DistanceUnit", None), "Meters", None) or QgsUnitTypes.DistanceMeters
            self.mu2m = QgsUnitTypes.fromUnitToUnitFactor(crs.mapUnits(), meters)
            if crs.authid() in ("EPSG:3857", "EPSG:900913"):  # a Web Mercator unit shrinks with latitude
                self.mu2m *= math.cos(math.radians(self.lat))
        except Exception:  # noqa: BLE001
            pass

    def warn(self, msg):
        if msg not in self.warnings:
            self.warnings.append(msg)

    def image(self, img):
        if img is None or img.isNull():
            return None
        data = _png(img)
        name = "pm-" + hashlib.md5(data, usedforsecurity=False).hexdigest()[:10]
        self.images[name] = data
        return name

    def dd(self, sl, key, conv, unit=None):
        props = sl.dataDefinedProperties()
        if not props.isActive(key):
            return None
        pr = props.property(key)
        sig = "%s|%s|%s|%s" % (conv, unit, pr.propertyType(), pr.asExpression())
        name = "_d" + hashlib.md5(sig.encode(), usedforsecurity=False).hexdigest()[:6]
        self.computed[name] = {"prop": QgsProperty(pr), "conv": conv, "unit": unit}
        return name

    def unsupported_dd(self, sl, handled):
        props = sl.dataDefinedProperties()
        for key in props.propertyKeys():
            if key not in handled and props.isActive(key):
                self.warn(tr("propriété « %s » définie par les données non reprise (%s)")
                          % (_prop_name(key), type(sl).__name__.replace("Qgs", "").replace("SymbolLayer", "")))


def _num(name, const):
    return ["coalesce", ["to-number", ["get", name]], const] if name else const


def _col(name, const):
    return ["coalesce", ["get", name], const] if name else const


def _enabled_filter(T, sl):
    name = T.dd(sl, P_ENABLED, "bool")
    return ["!=", ["get", name], False] if name else None


# ---------------------------------------------------------------------------------------------- symbols
def _simple_line(T, sl, factor):
    if sl.penStyle() == NO_PEN:
        return None
    w = to_px(sl.width(), sl.widthUnit()) if sl.width() > 0 and not unit_kind(sl.widthUnit()) else 1
    wn = T.dd(sl, P_SWIDTH, _dd_conv(sl.widthUnit()), sl.widthUnit())
    cn = T.dd(sl, P_STROKE, "color")
    width = size_value(T, sl.width(), sl.widthUnit(), wn, 0.15) if sl.width() > 0 else _num(wn, 1)
    paint = {"line-color": _col(cn, css_color(sl.color(), factor)), "line-width": width}
    if getattr(sl, "useCustomDashPattern", lambda: False)() and sl.customDashVector():
        unit = sl.customDashPatternUnit()
        paint["line-dasharray"] = [round(max(to_px(v, unit), 0.1) / max(w, 0.5), 2) for v in sl.customDashVector()]
    elif DASHES.get(sl.penStyle()):
        paint["line-dasharray"] = DASHES[sl.penStyle()]
    off = sl.offset() if hasattr(sl, "offset") else 0
    on = T.dd(sl, P_OFFSET, "px", sl.offsetUnit()) if hasattr(sl, "offsetUnit") else None
    if off or on:
        base = to_px(off, sl.offsetUnit())
        paint["line-offset"] = ["*", OFFSET_SIGN, _num(on, base)] if on else OFFSET_SIGN * base
    layout = {"line-cap": CAPS.get(sl.penCapStyle(), "butt"), "line-join": JOINS.get(sl.penJoinStyle(), "round")}
    T.unsupported_dd(sl, {P_SWIDTH, P_STROKE, P_OFFSET, P_ENABLED})
    return {"type": "line", "paint": paint, "layout": layout}


def _placement(T, sl):
    """MapLibre placement of a symbol along a line."""
    placements = None
    if hasattr(sl, "placements"):
        placements = sl.placements()
    elif hasattr(sl, "placement"):
        placements = sl.placement()
    mlp = getattr(Qgis, "MarkerLinePlacement", None)
    if mlp is not None and placements is not None:
        try:
            if placements & mlp.CentralPoint and not placements & mlp.Interval:
                return "line-center"
            if not placements & mlp.Interval:
                T.warn(tr("marqueurs placés aux sommets : rendus à intervalle régulier"))
        except TypeError:
            pass
    return "line"


def _line_ends(sl):
    """Markers placed only on the first and/or last vertex (arrows ending a route…)."""
    mlp = getattr(Qgis, "MarkerLinePlacement", None)
    placements = sl.placements() if hasattr(sl, "placements") else None
    if mlp is None or placements is None:
        return None
    try:
        ends = [e for e, flag in (("first", mlp.FirstVertex), ("last", mlp.LastVertex)) if placements & flag]
        others = [getattr(mlp, n, None) for n in ("Interval", "Vertex", "InnerVertices", "CentralPoint", "CurvePoint",
                                                   "SegmentCenter")]
        if ends and not any(placements & f for f in others if f is not None):
            return ends
    except (TypeError, AttributeError):
        return None
    return None


def _along_line(T, sl, img, factor, spacing_px, rotate=True):
    name = T.image(img)
    if not name:
        return None
    ends = _line_ends(sl)
    if ends:  # one icon per end, rotated along the line (the site computes these points)
        layout = {"icon-image": name, "icon-allow-overlap": True, "icon-ignore-placement": True,
                  "icon-rotation-alignment": "map" if rotate else "viewport"}
        if rotate:
            layout["icon-rotate"] = ["-", ["get", "_cap"], 90]
        return {"type": "symbol", "paint": {"icon-opacity": round(factor, 3)}, "layout": layout,
                "size": max(img.width(), img.height()) / RATIO, "ends": ends}
    layout = {"symbol-placement": _placement(T, sl), "symbol-spacing": max(round(spacing_px, 1), 1),
              "icon-image": name, "icon-allow-overlap": True, "icon-ignore-placement": True,
              "icon-rotation-alignment": "map" if rotate else "viewport", "icon-keep-upright": False}
    return {"type": "symbol", "paint": {"icon-opacity": round(factor, 3)}, "layout": layout,
            "size": max(img.width(), img.height()) / RATIO}


def _marker_icon_part(T, symbol, factor):
    """Complete marker symbol -> icon (data-defined size and angle kept)."""
    msize = map_unit_size(symbol)
    mupp = msize / 24 if msize else None  # the largest "map" size is drawn on about 24 px of image
    img = render_marker(symbol, T.layer, mupp)
    name = T.image(img)
    if not name:
        return None
    layout = {"icon-image": name, "icon-allow-overlap": True, "icon-ignore-placement": True,
              "icon-rotation-alignment": "map"}
    scale = None
    if mupp:  # the icon grows with the zoom, as in QGIS
        scale = _zoom_scaled(mupp * T.mu2m * RATIO, T.lat)
    for sl in symbol.symbolLayers():
        if not hasattr(sl, "sizeUnit"):
            continue
        sn = T.dd(sl, P_SIZE, _dd_conv(sl.sizeUnit()), sl.sizeUnit())
        if sn:
            base = max(sl.size() if unit_kind(sl.sizeUnit()) else to_px(sl.size(), sl.sizeUnit()), 0.0001)
            ratio = ["/", _num(sn, base), base]
            if scale is not None:
                scale = _zoom_scaled(["*", ratio, mupp * T.mu2m * RATIO], T.lat, icon=True)
            else:
                layout["icon-size"] = ratio
            break
    if scale is not None:
        layout["icon-size"] = scale
    for sl in symbol.symbolLayers():
        an = T.dd(sl, P_ANGLE, "num")
        if an:
            layout["icon-rotate"] = _num(an, 0)
            break
    for sl in symbol.symbolLayers():
        T.unsupported_dd(sl, {P_SIZE, P_ANGLE, P_OFFSET, P_ENABLED})
    return {"type": "symbol", "paint": {"icon-opacity": round(factor, 3)}, "layout": layout,
            "size": max(img.width(), img.height()) / RATIO if not mupp else 24}


def scale_expr(v, k, add=0):
    """v·k + add, keeping the zoom interpolation at the top of the expression (MapLibre requirement)."""
    if isinstance(v, (int, float)):
        return round(v * k + add, 3)
    if isinstance(v, list) and v and v[0] == "interpolate":
        out = v[:3]
        for i in range(3, len(v), 2):
            out += [v[i], scale_expr(v[i + 1], k, add)]
        return out
    e = ["*", v, k] if k != 1 else v
    return ["+", e, add] if add else e


def _half(v):
    return scale_expr(v, 0.5)


def _circle_part(T, sl, factor):
    sn = T.dd(sl, P_SIZE, _dd_conv(sl.sizeUnit()), sl.sizeUnit())
    diameter = size_value(T, sl.size(), sl.sizeUnit(), sn)
    fc, oc = T.dd(sl, P_FILL, "color"), T.dd(sl, P_STROKE, "color")
    paint = {"circle-color": _col(fc, css_color(sl.color(), factor)),
             "circle-radius": _half(diameter),
             "circle-stroke-color": _col(oc, css_color(sl.strokeColor(), factor)),
             "circle-stroke-width": 0 if sl.strokeStyle() == NO_PEN else size_value(T, sl.strokeWidth(), sl.strokeWidthUnit(), None, 0.5)}
    r = to_px(sl.size(), sl.sizeUnit()) / 2 if not unit_kind(sl.sizeUnit()) else 8
    T.unsupported_dd(sl, {P_SIZE, P_FILL, P_STROKE, P_ENABLED})
    return {"type": "circle", "paint": paint, "size": r * 2}


def _is_plain_circle(sl):
    return (isinstance(sl, QgsSimpleMarkerSymbolLayer) and _is_circle(sl.shape()) and not sl.offset().x()
            and not sl.offset().y() and not sl.dataDefinedProperties().isActive(P_OFFSET))


def symbol_parts(T, symbol, kind, layer_opacity):
    """List of MapLibre parts for a QGIS symbol."""
    parts = []
    if symbol is None:
        return parts
    factor = symbol.opacity() * layer_opacity
    layers = [sl for sl in symbol.symbolLayers() if not hasattr(sl, "enabled") or sl.enabled()]

    # Points: simple circles natively, everything else drawn by QGIS as an icon
    if kind == "point":
        if layers and all(_is_plain_circle(sl) for sl in layers):
            for sl in layers:
                p = _circle_part(T, sl, factor)
                f = _enabled_filter(T, sl)
                if f:
                    p["filter"] = f
                parts.append(p)
        else:
            p = _marker_icon_part(T, symbol, factor)
            if p:
                parts.append(p)
        return parts

    for sl in layers:
        name = type(sl).__name__
        short = name.replace("Qgs", "").replace("SymbolLayer", "")
        new = []
        if isinstance(sl, QgsSimpleFillSymbolLayer):
            if sl.brushStyle() != NO_BRUSH:
                fc = T.dd(sl, P_FILL, "color")
                if sl.brushStyle() == SOLID_BRUSH:
                    new.append({"type": "fill", "paint": {"fill-color": _col(fc, css_color(sl.color(), factor))}})
                else:  # Qt patterns (hatches, crosses…): drawn by QGIS
                    img = render_fill_tile(sl, T.layer, 16)
                    nm = T.image(img)
                    if nm:
                        new.append({"type": "fill", "paint": {"fill-pattern": nm, "fill-opacity": round(factor, 3)}})
            if sl.strokeStyle() != NO_PEN and sl.strokeColor().alpha() > 0:
                wn = T.dd(sl, P_SWIDTH, _dd_conv(sl.strokeWidthUnit()), sl.strokeWidthUnit())
                oc = T.dd(sl, P_STROKE, "color")
                width = size_value(T, sl.strokeWidth(), sl.strokeWidthUnit(), wn, 0.15) if sl.strokeWidth() > 0 else _num(wn, 1)
                paint = {"line-color": _col(oc, css_color(sl.strokeColor(), factor)), "line-width": width}
                if DASHES.get(sl.strokeStyle()):
                    paint["line-dasharray"] = DASHES[sl.strokeStyle()]
                new.append({"type": "line", "paint": paint, "layout": {"line-join": JOINS.get(sl.penJoinStyle(), "miter")}})
            T.unsupported_dd(sl, {P_FILL, P_STROKE, P_SWIDTH, P_ENABLED})
        elif isinstance(sl, QgsSimpleLineSymbolLayer):
            p = _simple_line(T, sl, factor)
            if p:
                new.append(p)
        elif name == "QgsLinePatternFillSymbolLayer":
            sub = sl.subSymbol()
            ssl = sub.symbolLayer(0) if sub and sub.symbolLayerCount() else None
            color = sub.color() if sub else QColor("#000")
            w = to_px(ssl.width(), ssl.widthUnit()) if ssl is not None and hasattr(ssl, "width") else 0.3
            d = to_px(sl.distance(), sl.distanceUnit())
            nm = T.image(hatch_tile(sl.lineAngle(), d, w, color))
            if nm:
                new.append({"type": "fill", "paint": {"fill-pattern": nm, "fill-opacity": round(factor * (sub.opacity() if sub else 1), 3)}})
            T.unsupported_dd(sl, {P_ENABLED})
        elif name in ("QgsGradientFillSymbolLayer", "QgsShapeburstFillSymbolLayer"):
            # The gradient is painted by QGIS into an image placed under the layer (see builder);
            # this invisible fill keeps the average colour for the legend and the clicks.
            c2 = sl.color2() if hasattr(sl, "color2") else sl.color()
            new.append({"type": "fill", "paint": {"fill-color": css_color(_mix(sl.color(), c2), factor), "fill-opacity": 0}})
            T.overlay = True
        elif "Fill" in name:  # point patterns, random markers, SVG, images, centroids
            if name == "QgsCentroidFillSymbolLayer":
                p = _marker_icon_part(T, sl.subSymbol(), factor) if sl.subSymbol() else None
                if p:
                    new.append(p)
            else:  # point patterns, SVG, images…: tile drawn by QGIS
                nm = T.image(render_fill_tile(sl, T.layer, 48))
                if nm:
                    new.append({"type": "fill", "paint": {"fill-pattern": nm, "fill-opacity": round(factor, 3)}})
        elif name == "QgsMarkerLineSymbolLayer":
            sub = sl.subSymbol()
            if sub is not None:
                msize = map_unit_size(sub)
                p = _along_line(T, sl, render_marker(sub, T.layer, msize / 24 if msize else None), factor * sub.opacity(),
                                to_px(sl.interval(), sl.intervalUnit()), sl.rotateSymbols())
                if p and msize:
                    p["layout"]["icon-size"] = _zoom_scaled(msize / 24 * T.mu2m * RATIO, T.lat)
                if p:
                    new.append(p)
            T.unsupported_dd(sl, {P_ENABLED, P_OFFSET})
            if sl.dataDefinedProperties().isActive(P_OFFSET):
                T.warn(tr("décalage défini par les données des marqueurs de ligne ignoré"))
        elif name == "QgsHashedLineSymbolLayer":
            sub = sl.subSymbol()
            ssl = sub.symbolLayer(0) if sub and sub.symbolLayerCount() else None
            w = to_px(ssl.width(), ssl.widthUnit()) if ssl is not None and hasattr(ssl, "width") else 1
            L = to_px(sl.hashLength(), sl.hashLengthUnit())
            img = tick_image(L, w, sub.color() if sub else QColor("#000"), sl.hashAngle() if hasattr(sl, "hashAngle") else 90)
            p = _along_line(T, sl, img, factor, to_px(sl.interval(), sl.intervalUnit()), sl.rotateSymbols())
            if p:
                new.append(p)
            T.unsupported_dd(sl, {P_ENABLED})
        elif name == "QgsArrowSymbolLayer":
            sub = sl.subSymbol()
            color = sub.color() if sub else QColor("#000")
            aw = to_px(sl.arrowWidth(), sl.arrowWidthUnit())
            hl = to_px(sl.headLength(), sl.headLengthUnit())
            ht = to_px(sl.headThickness(), sl.headThicknessUnit())
            new.append({"type": "line", "paint": {"line-color": css_color(color, factor), "line-width": max(aw, 1)},
                        "layout": {"line-cap": "butt", "line-join": "round"}})
            p = _along_line(T, sl, arrow_head(hl, aw + 2 * ht, color), factor, 90, True)
            if p:
                p["layout"]["symbol-placement"] = "line" if sl.isRepeated() else "line-center"
                new.append(p)
        elif "Marker" in name:  # stand-alone marker inside a line/polygon symbol
            from qgis.core import QgsMarkerSymbol
            p = _marker_icon_part(T, QgsMarkerSymbol([sl.clone()]), factor)
            if p:
                new.append(p)
        elif "Line" in name:  # other lines (interpolated, raster lines…)
            color = sl.color()
            new.append({"type": "line", "paint": {"line-color": css_color(color, factor), "line-width": 1.5}})
            T.warn(tr("ligne « %s » simplifiée en trait continu") % short)
        else:
            new.append({"type": "fill", "paint": {"fill-color": css_color(sl.color(), factor)}})
            T.warn(tr("remplissage « %s » simplifié en aplat") % short)
        ef = _enabled_filter(T, sl)
        for p in new:
            if ef:
                p["filter"] = ef if "filter" not in p else ["all", p["filter"], ef]
        parts += new
    return parts


# ---------------------------------------------------------------------------------------------- merging
NOT_DATA_DRIVEN = {"line-dasharray", "line-cap", "symbol-placement", "symbol-spacing", "icon-allow-overlap",
                   "icon-ignore-placement", "icon-rotation-alignment", "icon-keep-upright"}
FALLBACK = {"fill-color": TRANSPARENT, "line-color": TRANSPARENT, "line-width": 0, "circle-color": TRANSPARENT,
            "circle-radius": 0, "circle-stroke-color": TRANSPARENT, "circle-stroke-width": 0}


def _signature(part, nth):
    ndd = tuple(sorted((k, str(v)) for d in (part.get("paint", {}), part.get("layout", {}))
                       for k, v in d.items() if k in NOT_DATA_DRIVEN))
    ends = ",".join(part.get("ends") or [])  # line-end markers: never merged with the others
    return (part["type"] + ("@" + ends if ends else ""), "pattern" if "fill-pattern" in part.get("paint", {}) else "", ndd,
            str(part.get("filter")), nth)


def _merge_classes(classes, default):
    """Merges classes [(condition, parts)] (+ default class) into MapLibre parts.

    Parts of the same kind are grouped; whatever varies becomes a `case` expression.
    A part that exists only for some classes gets a filter on those classes.
    """
    members = []  # (cond | None for the default, parts)
    members += classes
    if default is not None:
        members.append((None, default))
    groups, order = {}, []
    for ci, (cond, parts) in enumerate(members):
        seen = {}
        for part in parts:
            base = _signature(part, 0)[:4]
            nth = seen.get(base, 0)
            seen[base] = nth + 1
            sig = base + (nth,)
            if sig not in groups:
                groups[sig] = []
                order.append(sig)
            groups[sig].append((ci, cond, part))
    all_conds = [c for c, _ in classes]
    merged = []
    for sig in order:
        g = groups[sig]
        first = g[0][2]
        out = {"type": first["type"]}
        if "size" in first:
            out["size"] = max(m[2].get("size", 0) for m in g)
        if first.get("ends"):
            out["ends"] = first["ends"]
        for sect in ("paint", "layout"):
            keys = []
            for _, _, part in g:
                keys += [k for k in part.get(sect, {}) if k not in keys]
            d = {}
            for k in keys:
                vals = [(cond, part.get(sect, {}).get(k, FALLBACK.get(k))) for _, cond, part in g]
                if k in NOT_DATA_DRIVEN or all(v == vals[0][1] for _, v in vals):
                    d[k] = vals[0][1]
                    continue
                defv = next((v for c, v in vals if c is None), vals[-1][1])
                d[k] = _case(vals, defv)
            if d:
                out[sect] = d
        covered = {m[0] for m in g}
        if len(covered) < len(members):
            conds = [m[1] for m in g if m[1] is not None]
            if any(m[1] is None for m in g):
                conds.append(["!", ["any"] + all_conds] if all_conds else True)
            f = ["any"] + conds if len(conds) > 1 else conds[0]
            out["filter"] = f
        if first.get("filter") is not None:
            out["filter"] = ["all", out["filter"], first["filter"]] if "filter" in out else first["filter"]
        merged.append(out)
    return merged


def _is_zoom(v):
    return isinstance(v, list) and len(v) > 3 and v[0] == "interpolate" and v[2] == ["zoom"]


def _stop(v, i):
    """Value at the i-th stop (0 or 1) of a zoom interpolation; constant otherwise."""
    return v[4 + 2 * i] if _is_zoom(v) else v


def _case(vals, defv):
    """`case` expression; if some values depend on the zoom, a single interpolation wraps the cases."""
    if any(_is_zoom(v) for _, v in vals) or _is_zoom(defv):
        out = ["interpolate", ["exponential", 2], ["zoom"]]
        for i, z in enumerate((0, 24)):
            out += [z, _case([(c, _stop(v, i)) for c, v in vals], _stop(defv, i))]
        return out
    expr = ["case"]
    for c, v in vals:
        if c is not None:
            expr += [c, v]
    expr.append(defv)
    return expr if len(expr) > 2 else defv


def _legend_item(label, parts, kind):
    item = {"label": label, "kind": kind}
    for p in parts:
        pa, lay = p.get("paint", {}), p.get("layout", {})
        if p["type"] == "fill" and "fill-pattern" in pa and "pattern" not in item and "fill" not in item:
            item["pattern"] = pa["fill-pattern"]
        elif p["type"] == "fill" and "fill" not in item and isinstance(pa.get("fill-color"), str):  # (even invisible)
            item["fill"] = pa["fill-color"]
        elif p["type"] == "line" and ("stroke" not in item or kind == "line"):
            if "stroke" in item:   # a line drawn over another one (casing): the legend shows both, top one last
                item["casing"], item["casingWidth"] = item["stroke"], item["width"]
                item.pop("dash", None)
            c, w = pa.get("line-color"), pa.get("line-width")
            item["stroke"] = c if isinstance(c, str) else "#888"
            item["width"] = w if isinstance(w, (int, float)) else 1.5
            if "line-dasharray" in pa:
                item["dash"] = True
        elif p["type"] == "circle" and "fill" not in item:
            c, r = pa.get("circle-color"), pa.get("circle-radius")
            item["fill"] = c if isinstance(c, str) else "#888"
            item["radius"] = r if isinstance(r, (int, float)) else 5
            sc, sw = pa.get("circle-stroke-color"), pa.get("circle-stroke-width")
            item["stroke"] = sc if isinstance(sc, str) else None
            item["width"] = sw if isinstance(sw, (int, float)) else (1.5 if sw else 0)
        elif p["type"] == "symbol" and "image" not in item and isinstance(lay.get("icon-image"), str):
            item["image"] = lay["icon-image"]
            item["line"] = lay.get("symbol-placement", "point") != "point"
    return item


# ---------------------------------------------------------------------------------------------- renderers
def _key_cond(key):
    return ["in", "|%s|" % key, ["coalesce", ["get", "_k"], ""]]


def _keyed(T, r, kind, op, legend, lkind, stack):
    """Generic rendering from the legend keys QGIS computes for each feature."""
    T.keyed = True
    classes = []
    for it in r.legendSymbolItems():
        sym = it.symbol()
        if sym is None or not it.ruleKey():
            continue
        parts = symbol_parts(T, sym, kind, op)
        if not parts:
            continue
        cond = _key_cond(it.ruleKey())
        classes.append((cond, parts))
        legend["items"].append(_legend_item(it.label() or "", parts, lkind))
    if stack:  # cumulative rules: one set of layers per rule
        out = []
        for cond, parts in classes:
            for p in parts:
                q = dict(p)
                q["filter"] = cond if "filter" not in p else ["all", cond, p["filter"]]
                out.append(q)
        return out
    return _merge_classes(classes, None)


def _heatmap(T, r, legend):
    ramp = r.colorRamp()
    stops = ["interpolate", ["linear"], ["heatmap-density"], 0, TRANSPARENT]
    for t in (0.2, 0.4, 0.6, 0.8, 1.0):
        stops += [t, css_color(ramp.color(t)) if ramp else "rgba(255,0,0,%s)" % t]
    paint = {"heatmap-radius": max(to_px(r.radius(), r.radiusUnit()), 2), "heatmap-color": stops, "heatmap-opacity": 0.85}
    w = r.weightExpression() if hasattr(r, "weightExpression") else ""
    if w and T.layer.fields().indexOf(w) >= 0:
        mx = T.layer.maximumValue(T.layer.fields().indexOf(w)) or 1
        paint["heatmap-weight"] = ["/", ["to-number", ["get", w], 0], float(mx)]
    legend["items"].append({"label": tr("Densité"), "kind": "fill", "fill": css_color(ramp.color(0.8)) if ramp else "#f00"})
    return [{"type": "heatmap", "paint": paint}], ([w] if w else [])


_RGBA = re.compile(r"rgba\([^)]*,\s*(0(?:\.\d+)?|\.\d+)\)")


def _translucent(paint):
    op = paint.get("fill-opacity", 1)
    if not isinstance(op, (int, float)) or op < 1:
        return True
    return bool(_RGBA.search(json.dumps(paint.get("fill-color", ""))))


def _hairlines(parts):
    """Lines thinner than a pixel (0.1 mm ≈ 0.38 px): QGIS draws them pale, MapLibre too strong.
    They are drawn 1 px wide with an opacity equal to their width, which puts the same ink on screen."""
    for part in parts:
        paint = part.get("paint") or {}
        if part.get("type") == "fill" and "fill-pattern" not in paint and _translucent(paint):
            # Translucent fill: MapLibre edge smoothing doubles the ink where two polygons touch
            # (dark grid over adjoining cells, absent in QGIS).
            paint["fill-antialias"] = False
        w = paint.get("line-width")
        if part.get("type") != "line" or not isinstance(w, (int, float)) or not 0 < w < 1:
            continue
        op = paint.get("line-opacity", 1)
        if isinstance(op, (int, float)):
            paint["line-opacity"] = round(op * w, 3)
        else:
            paint["line-opacity"] = ["*", op, round(w, 3)]
        paint["line-width"] = 1


def _embedded(layer, r, T):
    """MapInfo, KML, DXF…: the symbol is stored in each feature. The most common one of a sample stands for the layer."""
    req = QgsFeatureRequest().setSubsetOfAttributes([]).setLimit(500)
    req.setFlags(_enum(Qgis, "FeatureRequestFlag", "EmbeddedSymbols"))
    seen = {}
    for feat in layer.getFeatures(req):
        s = feat.embeddedSymbol()
        if s is not None:
            k = s.dump()
            seen.setdefault(k, [0, s.clone()])[0] += 1
    if not seen:
        return r.defaultSymbol()
    if len(seen) > 1:
        T.warn(tr("%d styles différents dans le fichier : le plus fréquent est repris. Catégorise la couche dans QGIS pour les garder tous") % len(seen))
    return max(seen.values(), key=lambda v: v[0])[1]


def hides_below(layer):
    """True for a classified polygon layer drawn with opaque colours: what lies under it cannot be seen."""
    r = layer.renderer()
    if r is None or geom_kind(layer) != "polygon" or layer.opacity() < 0.85 \
            or r.type() not in ("categorizedSymbol", "graduatedSymbol", "RuleRenderer"):
        return False
    symbols = [s for s in r.symbols(QgsRenderContext()) if s is not None]
    solid = 0
    for s in symbols:
        sl = s.symbolLayer(0) if s.symbolLayerCount() else None
        if sl is not None and sl.layerType() == "SimpleFill" and sl.brushStyle() == Qt.BrushStyle.SolidPattern \
                and s.opacity() * sl.color().alphaF() >= 0.85:
            solid += 1
    return solid >= 3 and solid >= 0.8 * len(symbols)


def translate(layer, display_name):
    """Translates the rendering of a layer.

    Returns kind, parts, filter, legend, fields, warnings (JSON) and, for the export: images (PNG),
    computed (properties to evaluate per feature), keyed (compute the `_k` legend key).
    """
    T = _T(layer)
    kind = geom_kind(layer)
    op = layer.opacity()
    r = layer.renderer()
    fields_used = []
    legend = {"type": "classes", "items": []}
    filt = None
    lkind = {"point": "circle", "line": "line", "polygon": "fill"}[kind]
    parts = []

    def has_field(attr):
        return layer.fields().indexOf(attr) >= 0

    rtype = r.type() if r else "nullSymbol"
    if rtype in ("pointCluster", "pointDisplacement") and r.embeddedRenderer():
        if rtype == "pointDisplacement":
            T.warn(tr("points écartés autour de leur position : regroupés dans le site"))
        r = r.embeddedRenderer()
        rtype = r.type()
    elif rtype == "invertedPolygonRenderer" and r.embeddedRenderer():
        T.warn(tr("polygones inversés : rendus à l'endroit"))
        r = r.embeddedRenderer()
        rtype = r.type()

    if rtype == "nullSymbol":
        pass  # layer without a symbol (often: labels only)
    elif rtype == "heatmapRenderer":
        parts, used = _heatmap(T, r, legend)
        fields_used += used
    elif isinstance(r, QgsCategorizedSymbolRenderer) and has_field(r.classAttribute()):
        attr = r.classAttribute()
        fields_used.append(attr)
        key = ["to-string", ["get", attr]]
        classes, default, conds = [], None, []
        for cat in r.categories():
            if not cat.renderState():
                continue
            cparts = symbol_parts(T, cat.symbol(), kind, op)
            v = cat.value()
            if v is None or v == "" or (hasattr(v, "isNull") and v.isNull()):
                default = cparts
                legend["items"].append(_legend_item(cat.label() or tr("Autres valeurs"), cparts, lkind))
                continue
            if isinstance(v, (list, tuple)):
                cond = ["in", key, ["literal", [_s(x) for x in v]]]
            else:
                cond = ["==", key, _s(v)]
            classes.append((cond, cparts))
            conds.append(cond)
            legend["items"].append(_legend_item(cat.label() or _s(v), cparts, lkind))
        parts = _merge_classes(classes, default) if classes else (default or [])
        if default is None and conds:
            filt = ["any"] + conds
    elif isinstance(r, QgsGraduatedSymbolRenderer) and has_field(r.classAttribute()):
        attr = r.classAttribute()
        fields_used.append(attr)
        num = ["to-number", ["get", attr]]
        classes, conds = [], []
        for rg in r.ranges():
            if not rg.renderState():
                continue
            p = symbol_parts(T, rg.symbol(), kind, op)
            cond = ["all", ["!=", ["get", attr], None], [">=", num, rg.lowerValue()], ["<=", num, rg.upperValue()]]
            classes.append((cond, p))
            conds.append(cond)
            legend["items"].append(_legend_item(rg.label(), p, lkind))
        parts = _merge_classes(classes, None)
        if conds:
            filt = ["any"] + conds
    elif isinstance(r, QgsSingleSymbolRenderer):
        parts = symbol_parts(T, r.symbol(), kind, op)
        legend["items"].append(_legend_item(display_name, parts, lkind))
    elif rtype == "embeddedSymbol":
        parts = symbol_parts(T, _embedded(layer, r, T), kind, op)
        legend["items"].append(_legend_item(display_name, parts, lkind))
    elif r is not None:
        # Rules, classifications on an expression, 2.5D…: QGIS gives the key of each feature
        parts = _keyed(T, r, kind, op, legend, lkind, stack=isinstance(r, QgsRuleBasedRenderer))
        if not parts:
            T.warn(tr("type de rendu « %s » non traduit : symbole par défaut") % rtype)
    if not parts and rtype != "nullSymbol":
        parts = [{"point": {"type": "circle", "paint": {"circle-color": "#3b4994", "circle-radius": 4}},
                  "line": {"type": "line", "paint": {"line-color": "#3b4994", "line-width": 1.5}},
                  "polygon": {"type": "fill", "paint": {"fill-color": "#3b4994"}}}[kind]]
    if rtype == "nullSymbol":
        legend["items"] = []
    _hairlines(parts)
    return {"kind": kind, "parts": parts, "filter": filt, "legend": legend, "fields": fields_used,
            "warnings": T.warnings, "images": T.images, "computed": T.computed, "keyed": T.keyed,
            "overlay": T.overlay}


def diagrams_of(layer, scale_to_zoom=None):
    """QGIS diagrams of a layer (see diagrams.py)."""
    from .diagrams import Diagrams
    T = _T(layer)
    return Diagrams(layer, scale_to_zoom, T.lat, T.mu2m)


def _s(v):
    """Category value -> string comparable to ["to-string", ["get", field]] (and to the GeoJSON export)."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if hasattr(v, "toString") and not isinstance(v, str):
        try:
            return v.toString(Qt.DateFormat.ISODate)
        except TypeError:
            pass
    return str(v)


def proportional(layer_cfg, vmax):
    """Proportional circles: area proportional to the value (radius ∝ square root)."""
    pr = layer_cfg["prop"]
    f, rmax = pr["field"], float(pr.get("rmax", 28))
    val = ["max", ["to-number", ["get", f], 0], 0]
    radius = ["*", rmax, ["sqrt", ["/", val, vmax or 1]]]
    part = {"type": "circle", "paint": {
        "circle-color": pr.get("color", "#3b4994"), "circle-opacity": 0.88, "circle-radius": radius,
        "circle-stroke-color": pr.get("stroke", "#ffffff"), "circle-stroke-width": 1}, "layout": {"circle-sort-key": ["-", val]},
        "size": rmax * 2}
    vals = _nice_values(vmax)
    legend = {"type": "circles", "rmax": rmax, "vmax": vmax, "values": vals, "color": pr.get("color", "#3b4994"),
              "stroke": pr.get("stroke", "#ffffff")}
    return {"kind": "point", "parts": [part], "filter": None, "legend": legend, "fields": [f], "warnings": [],
            "images": {}, "computed": {}, "keyed": False}


def _nice_values(vmax):
    if not vmax or vmax <= 0:
        return []
    out = []
    for frac in (1.0, 0.33, 0.08):
        v = vmax * frac
        mag = 10 ** math.floor(math.log10(v)) if v > 0 else 1
        nice = round(v / mag) * mag
        if nice > 0 and nice not in out:
            out.append(nice)
    return out


GRADIENTS = ("QgsGradientFillSymbolLayer", "QgsShapeburstFillSymbolLayer")


def render_overlay(layer, max_px=2048):
    """Paints only the gradients of a layer into a Web Mercator image.

    Returns (QImage, [[lon, lat] × 4 corners: top-left, top-right, bottom-right, bottom-left]) or None.
    """
    from qgis.core import QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsProject
    from .raster import render_mercator
    clone = layer.clone()
    r = clone.renderer()
    if r is None:
        return None
    for sym in r.symbols(QgsRenderContext()):
        for sl in sym.symbolLayers():
            if type(sl).__name__ not in GRADIENTS:
                sl.setEnabled(False)
    merc = QgsCoordinateReferenceSystem("EPSG:3857")
    ext = QgsCoordinateTransform(layer.crs(), merc, QgsProject.instance()).transformBoundingBox(layer.extent())
    if ext.isEmpty():
        return None
    ext.grow(max(ext.width(), ext.height()) * 0.01)
    img, corners = render_mercator(clone, ext, max_px)
    del clone
    return img, corners
