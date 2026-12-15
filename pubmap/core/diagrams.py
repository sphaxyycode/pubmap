"""QGIS diagrams (pie charts, histograms, stacked bars) for the exported site.

QGIS evaluates the values and the size of each diagram at export (`_d`, `_dw`, `_dh` properties);
the site draws them as small images, at the same place and with the same colours.
"""
import math

from qgis.core import QgsDiagramLayerSettings, QgsDiagramSettings, QgsExpression, QgsRenderContext

from ..i18n import tr
from .symbology import css_color, geom_kind, to_px, unit_kind

TYPES = {"Pie": "pie", "Histogram": "bars", "Stacked": "stack"}


def _enum(owner, group, name):
    return getattr(getattr(owner, group, owner), name, getattr(owner, name, None))


def _prop(name):
    return _enum(QgsDiagramLayerSettings, "Property", name)


ORIENT = {_enum(QgsDiagramSettings, "DiagramOrientation", n): n.lower() for n in ("Up", "Down", "Left", "Right")}


def has_diagrams(layer):
    return bool(layer.diagramRenderer() is not None and layer.diagramsEnabled())


class Diagrams:
    """Diagrams of a layer: `spec` for the site, `values(feature)` for the export, `warnings`."""

    def __init__(self, layer, scale_to_zoom=None, lat=45.0, mu2m=1.0):
        self.spec, self.warnings = None, []
        r, ls = layer.diagramRenderer(), layer.diagramLayerSettings()
        kind = TYPES.get(r.diagram().diagramName()) if r.diagram() is not None else None
        if kind is None or r.rendererName() == "Stacked":
            self.warnings.append(tr("diagrammes « texte » ou multiples non reproduits (camemberts, histogrammes et barres empilées le sont)"))
            return
        settings = r.diagramSettings()
        if not settings or not settings[0].categoryAttributes:
            return
        s = settings[0]
        self.renderer, self.attributes = r.clone(), list(s.categoryAttributes)
        uk = unit_kind(s.sizeType)
        self.to_site = (lambda v: v * (mu2m if uk == "map" else 1.0)) if uk else (lambda v: to_px(v, s.sizeType))
        colors = [css_color(c, s.opacity) for c in s.categoryColors]
        self.spec = {
            "type": kind, "colors": colors, "geo": bool(uk),
            "stroke": css_color(s.penColor, s.opacity), "width": max(0.5, to_px(s.penWidth, s.lineSizeUnit)),
            "start": s.rotationOffset, "clockwise": s.direction() == _enum(QgsDiagramSettings, "Direction", "Clockwise"),
            "orient": ORIENT.get(s.diagramOrientation, "up"), "bar": round(self.to_site(s.barWidth), 3),
            "gap": 0 if kind == "pie" else round(self.to_site(s.spacing()) if s.spacingUnit() == s.sizeType else to_px(s.spacing(), s.spacingUnit()), 3),
            "all": bool(ls.showAllDiagrams()), "beside": False, "dist": 0,
            "legend": [{"label": lab or att, "fill": col} for lab, att, col in
                       zip(list(s.categoryLabels) + [""] * len(colors), s.categoryAttributes, colors)] if r.attributeLegend() else [],
            "minzoom": None, "maxzoom": None, "lat": lat,
        }
        if s.categoryAttributes and kind != "pie" and s.showAxis():
            sym = s.axisLineSymbol()
            self.spec["axis"] = {"color": css_color(sym.color(), s.opacity) if sym else "#000000",
                                 "width": max(0.5, to_px(sym.width(), sym.symbolLayer(0).widthUnit())) if sym and sym.symbolLayerCount() else 1}
        if geom_kind(layer) == "point" and ls.placement() == _enum(QgsDiagramLayerSettings, "Placement", "AroundPoint"):
            self.spec.update(beside=True, dist=round(ls.distance() * 96 / 25.4, 1))  # this distance is in millimetres
        if s.scaleBasedVisibility and scale_to_zoom:
            self.spec["minzoom"], self.spec["maxzoom"] = scale_to_zoom(s.minimumScale, lat), scale_to_zoom(s.maximumScale, lat)
        dd = ls.dataDefinedProperties()
        self.dd = {k: dd.property(_prop(n)) for k, n in (("show", "Show"), ("start", "StartAngle")) if dd.isActive(_prop(n))}
        if any(dd.isActive(_prop(n)) for n in ("BackgroundColor", "StrokeColor", "StrokeWidth", "PositionX", "PositionY")):
            self.warnings.append(tr("diagrammes : couleurs ou positions pilotées par les données non reproduites"))

    def prepare(self, ectx):
        self.rctx = QgsRenderContext()
        self.rctx.setScaleFactor(96 / 25.4)
        self.rctx.setExpressionContext(ectx)
        self.expr = [QgsExpression(a) for a in self.attributes]
        for e in self.expr:
            e.prepare(ectx)
        for p in self.dd.values():
            p.prepare(ectx)

    def _dd(self, key, ectx, default):
        if key not in self.dd:
            return default
        v = self.dd[key].value(ectx, default)
        return v[0] if isinstance(v, tuple) else v

    def values(self, feat, ectx):
        """Properties of a feature: values, width and height (pixels, or metres on the ground)."""
        if not self._dd("show", ectx, True):
            return {}
        vals = []
        for e in self.expr:
            try:
                v = float(e.evaluate(ectx))
            except (TypeError, ValueError):
                v = 0.0
            vals.append(v if math.isfinite(v) else 0.0)
        if not any(vals):
            return {}
        self.rctx.setExpressionContext(ectx)
        size = self.renderer.diagramSize(feat, self.rctx)
        w, h = self.to_site(size.width()), self.to_site(size.height())
        if not size.isValid() or not (w > 0 and h > 0):
            return {}
        out = {"_d": [float("%.6g" % v) for v in vals], "_dw": round(w, 2), "_dh": round(h, 2)}
        if "start" in self.dd:
            try:
                out["_da"] = round(float(self._dd("start", ectx, 0)), 1)
            except (TypeError, ValueError):
                pass
        return out
