"""Writes layers as compact GeoJSON (WGS 84, RFC 7946), keeping only the useful fields."""
import datetime
import hashlib
import json
import os
import re
import math

from qgis.PyQt.QtCore import Qt
from qgis.core import (
    QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsFeatureRequest, QgsGeometry, QgsProject,
)

from .text import LOST, clean

WGS84 = QgsCoordinateReferenceSystem("EPSG:4326")


def _value(v):
    if v is None:
        return None
    if hasattr(v, "isNull") and v.isNull():
        return None
    if isinstance(v, bool):
        return v
    if isinstance(v, float):
        if v != v:  # NaN
            return None
        return int(v) if v.is_integer() else float("%.7g" % v)  # significant digits, not decimals
    if isinstance(v, int):
        return v
    if isinstance(v, (datetime.date, datetime.datetime)):
        return v.isoformat()
    if hasattr(v, "toString"):  # QDate, QDateTime… as ISO 8601 (sortable, readable everywhere)
        try:
            return v.toString(Qt.DateFormat.ISODate)
        except TypeError:
            return v.toString()
    return str(v)


def _clean_value(v, accents):
    if not isinstance(v, str) or v.isascii():
        return v
    out = clean(v)
    if LOST in out:
        accents["lost"] = accents.get("lost", 0) + 1
    elif len(out) < len(v) and any(c in v for c in "ÃÂâ"):
        accents["fixed"] = accents.get("fixed", 0) + 1
    return out


def _transform(layer):
    return QgsCoordinateTransform(layer.crs(), WGS84, QgsProject.instance())


def auto_precision(layer, ct, precision):
    """Coordinate decimals: 5 (≈ 1 m) is enough for a city, not for a plan a few metres wide.
    Raised to 6 (≈ 10 cm) below a 5 km extent and to 7 (≈ 1 cm) below 200 m; never below the setting."""
    try:
        e = ct.transformBoundingBox(layer.extent())
        size = max(e.width(), e.height())
    except Exception:  # noqa: BLE001
        return precision
    if not math.isfinite(size) or size <= 0:
        return precision
    if size < 0.002:
        return max(precision, 7)
    if size < 0.05:
        return max(precision, 6)
    return precision


def _convert(value, conv, unit):
    """Value of a data-defined property -> JSON value for MapLibre."""
    if value is None or (hasattr(value, "isNull") and value.isNull()):
        return None
    try:
        if conv == "px":
            from .symbology import to_px
            return round(to_px(float(value), unit), 2)
        if conv == "num":
            return round(float(value), 2)
        if conv == "bool":
            if isinstance(value, str):
                return value.strip().lower() not in ("", "0", "false", "f", "non", "no")
            return bool(value)
        if conv == "color":
            from qgis.core import QgsSymbolLayerUtils
            from .symbology import css_color
            c = value if hasattr(value, "alphaF") else QgsSymbolLayerUtils.decodeColor(str(value))
            return css_color(c) if c.isValid() else None
    except (TypeError, ValueError):
        return None
    return None


class _Computed:
    """Evaluates, for each feature, the QGIS legend key and the data-defined properties."""

    def __init__(self, layer, computed, keyed, diagrams=None):
        from qgis.core import QgsExpressionContext, QgsExpressionContextUtils, QgsRenderContext
        self.computed = computed or {}
        self.ectx = QgsExpressionContext(QgsExpressionContextUtils.globalProjectLayerScopes(layer))
        for spec in self.computed.values():
            spec["prop"].prepare(self.ectx)
        self.diagrams = diagrams
        if diagrams:
            diagrams.prepare(self.ectx)
        self.renderer = None
        if keyed and layer.renderer() is not None:
            self.rctx = QgsRenderContext()
            self.rctx.setExpressionContext(self.ectx)
            self.renderer = layer.renderer().clone()
            self.renderer.startRender(self.rctx, layer.fields())

    @property
    def active(self):
        return bool(self.computed) or self.renderer is not None or self.diagrams is not None

    def values(self, feat):
        out = {}
        self.ectx.setFeature(feat)
        for name, spec in self.computed.items():
            res = spec["prop"].value(self.ectx, None)
            val = res[0] if isinstance(res, tuple) else res
            v = _convert(val, spec["conv"], spec["unit"])
            if v is not None:
                out[name] = v
        if self.renderer is not None:
            keys = self.renderer.legendKeysForFeature(feat, self.rctx)
            out["_k"] = "|" + "|".join(sorted(keys)) + "|" if keys else ""
        if self.diagrams is not None:
            out.update(self.diagrams.values(feat, self.ectx))
        return out

    def close(self):
        if self.renderer is not None:
            self.renderer.stopRender(self.rctx)


def write_layer(layer, path, fields, precision=5, simplify_m=0, as_points=False, label_field=None, is_point=False,
                feedback=None, computed=None, keyed=False, diagrams=None, accents=None):
    """Writes the layer; returns (number of features, bytes written).

    accents: dict filled with the number of texts repaired ("fixed") and damaged beyond repair ("lost"), and with
    a fingerprint of the geometries ("geometry") that tells which layers can share one file."""
    ct = _transform(layer)
    precision = auto_precision(layer, ct, precision)
    tol = float(simplify_m or 0)
    if tol and layer.crs().isGeographic():
        tol = tol / 111320.0
    keep = [f for f in fields if layer.fields().indexOf(f) >= 0]
    idx = [layer.fields().indexOf(f) for f in keep]
    comp = _Computed(layer, computed, keyed, diagrams)
    accents = {} if accents is None else accents
    req = QgsFeatureRequest()
    if not comp.active:  # otherwise the expressions may need every field
        req.setSubsetOfAttributes(idx)
    n = 0
    print_ = hashlib.md5(usedforsecurity=False)
    with open(path, "w", encoding="utf-8") as out:
        out.write('{"type":"FeatureCollection","features":[')
        first = True
        for feat in layer.getFeatures(req):
            g = QgsGeometry(feat.geometry())
            if g.isNull() or g.isEmpty():
                continue
            if tol and not as_points:
                g = g.simplify(tol) or g
            label_pt = None
            if as_points:
                g = g.pointOnSurface()
            elif (label_field or diagrams) and not is_point:
                label_pt = g.pointOnSurface()
            g.transform(ct)
            ag = g.get()
            if ag is not None and (ag.is3D() or ag.isMeasure()):  # Z and M are useless on the web: about a third less text
                ag.dropZValue()
                ag.dropMValue()
            if not is_point:
                g.removeDuplicateNodes(0.5 * 10 ** -precision)  # vertices that coincide once rounded
            props = {name: _value(feat.attribute(name)) for name in keep}
            if comp.active:
                props.update(comp.values(feat))
            props = {clean(k): _clean_value(v, accents) for k, v in props.items()}
            if label_pt is not None and not label_pt.isNull():
                label_pt.transform(ct)
                p = label_pt.asPoint()
                props["_lab"] = [round(p.x(), precision), round(p.y(), precision)]
            if not first:
                out.write(",")
            shape = g.asJson(precision)
            print_.update(shape.encode())
            out.write('{"type":"Feature","properties":%s,"geometry":%s}' % (
                json.dumps(props, ensure_ascii=False, separators=(",", ":")), shape))
            first = False
            n += 1
            if feedback and n % 2000 == 0:
                feedback(n)
        out.write("]}")
    comp.close()
    accents["geometry"] = "%d-%s" % (n, print_.hexdigest())
    return n, os.path.getsize(path)


OWN = re.compile(r"_k|_d[0-9a-f]{6}")  # properties computed by PubMap: they may be renamed


def _rename(node, names):
    """Same JSON tree with the strings of `names` replaced (property names in MapLibre expressions)."""
    if isinstance(node, dict):
        return {k: _rename(v, names) for k, v in node.items()}
    if isinstance(node, list):
        return [_rename(v, names) for v in node]
    return names.get(node, node) if isinstance(node, str) else node


def share_file(entries, folder):
    """Gathers layers with identical geometries in the file of the first one; returns the number of bytes saved.

    entries: site layers (dicts with "file", "parts", "filter"…), updated in place. A layer whose own fields
    contradict those of the others keeps its file."""
    def read(entry):
        with open(os.path.join(folder, entry["file"]), encoding="utf-8") as f:
            return json.load(f)

    before = sum(os.path.getsize(os.path.join(folder, e["file"])) for e in entries)
    main, rest = entries[0], []
    doc = read(main)
    props = [f["properties"] for f in doc["features"]]
    known = {k for p in props for k in p}
    for k, entry in enumerate(entries[1:], 2):
        other = [f["properties"] for f in read(entry)["features"]]
        names = {n for p in other for n in p}
        clash = {n for n in names & known if any(a.get(n) != b.get(n) for a, b in zip(props, other))}
        if len(other) != len(props) or any(not OWN.fullmatch(n) for n in clash):
            rest.append(entry)
            continue
        new = {n: "%s_%d" % (n, k) for n in clash}
        for a, b in zip(props, other):
            a.update({new.get(n, n): v for n, v in b.items()})
        known |= {new.get(n, n) for n in names}
        for key in ("parts", "filter"):
            entry[key] = _rename(entry[key], new)
        os.remove(os.path.join(folder, entry["file"]))
        entry["file"] = main["file"]
    with open(os.path.join(folder, main["file"]), "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    return before - sum(os.path.getsize(os.path.join(folder, e["file"])) for e in [main] + rest)


def estimate_size(layer, n_fields, precision=5, as_points=False):
    """Rough size in bytes of the exported file, from a sample of geometries (attributes: 25 bytes per field)."""
    count = layer.featureCount()
    if count <= 0:
        return 0
    precision = auto_precision(layer, _transform(layer), precision)
    if as_points:
        return int(count * (110 + 25 * n_fields))
    if count <= 2000:
        requests = [QgsFeatureRequest()]
    else:  # ids spread over the whole file (neighbours look alike), or the first features if ids are not plain numbers
        step = count // 1000
        requests = [QgsFeatureRequest().setFilterFids([1 + step * i for i in range(1000)]), QgsFeatureRequest().setLimit(1000)]
    sizes = []
    for req in requests:
        for feat in layer.getFeatures(req.setSubsetOfAttributes([])):
            g = feat.geometry()
            if not g.isNull():  # two numbers of about 4 + precision characters for each vertex
                sizes.append(g.constGet().nCoordinates())
        if len(sizes) >= 100:
            break
    vertices = sum(sizes) / len(sizes) if sizes else 1
    return int(count * (90 + 25 * n_fields + vertices * (2 * precision + 9)))


def write_union(layer, path, precision=5):
    """Merges all the features of a polygon layer (outline of an area)."""
    geoms = [QgsGeometry(f.geometry()) for f in layer.getFeatures() if f.hasGeometry()]
    if not geoms:
        return False
    g = QgsGeometry.unaryUnion(geoms)
    g.transform(_transform(layer))
    with open(path, "w", encoding="utf-8") as out:
        out.write('{"type":"FeatureCollection","features":[{"type":"Feature","properties":{},"geometry":%s}]}'
                  % g.asJson(precision))
    return True


def valid_bounds(r):
    """WGS 84 extent MapLibre can use: rejects NaN / infinity, clamps to ±180 / ±85."""
    b = [r.xMinimum(), r.yMinimum(), r.xMaximum(), r.yMaximum()]
    if any(v != v or abs(v) == float("inf") for v in b) or b[0] > b[2] or b[1] > b[3]:
        return None
    b = [max(-180.0, b[0]), max(-85.0, b[1]), min(180.0, b[2]), min(85.0, b[3])]
    if b[0] > b[2] or b[1] > b[3]:
        return None
    if b[0] == b[2] and b[1] == b[3]:  # a single point: widen it a little
        b = [b[0] - 0.002, b[1] - 0.002, b[2] + 0.002, b[3] + 0.002]
    return b


def extent_wgs84(layer):
    """Extent in WGS 84, or None if the layer is empty or its extent is invalid."""
    ext = layer.extent()
    if ext.isNull() or ext.isEmpty() and ext.width() == 0 and ext.height() == 0 and (layer.type() != 0 or layer.featureCount() <= 0):
        return None
    try:
        return valid_bounds(_transform(layer).transformBoundingBox(ext))
    except Exception:  # noqa: BLE001 — transformation impossible
        return None


def project_view_wgs84(project):
    """Default view saved in the QGIS project, in WGS 84 (or None)."""
    try:
        r = project.viewSettings().defaultViewExtent()
        if r.isNull() or r.isEmpty():
            return None
        ct = QgsCoordinateTransform(r.crs(), WGS84, project)
        return valid_bounds(ct.transformBoundingBox(r))
    except Exception:  # noqa: BLE001
        return None
