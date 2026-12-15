"""PubMap configuration: defaults, theme presets, reading from and writing to the QGIS project.

The configuration is a plain JSON dict stored in the project (.qgz) under the key
"pubmap/config". It therefore survives closing QGIS and travels with the project.
"""
import copy
import json

from qgis.core import QgsProject
from ..i18n import tr

SCOPE, KEY = "pubmap", "config"
VERSION = 2

FONTS = {
    # id: (display name, CSS family, fallback stack, category)
    "space-grotesk": ("Space Grotesk", "Space Grotesk", "system-ui, sans-serif", "grotesque"),
    "inter": ("Inter", "Inter", "system-ui, sans-serif", "sans"),
    "fraunces": ("Fraunces", "Fraunces", "Georgia, serif", "serif display"),
    "source-serif-4": ("Source Serif 4", "Source Serif 4", "Georgia, serif", "serif texte"),
    "jetbrains-mono": ("JetBrains Mono", "JetBrains Mono", "ui-monospace, monospace", "mono"),
}

PRESETS = {
    "clair": {
        "label": tr("Clair"), "dark": False, "accent": "#3b4994", "panelBg": "#fbfaf7", "text": "#1d2321",
        "muted": "#5b6461", "mapBg": "#f3f2ee", "radius": 10, "shadow": "douce", "glass": False,
        "fontTitle": "space-grotesk", "fontBody": "inter",
    },
    "sombre": {
        "label": tr("Sombre"), "dark": True, "accent": "#ff5a36", "panelBg": "#15171a", "text": "#eceae4",
        "muted": "#9aa09c", "mapBg": "#0f1113", "radius": 12, "shadow": "forte", "glass": False,
        "fontTitle": "space-grotesk", "fontBody": "inter",
    },
    "editorial": {
        "label": tr("Éditorial"), "dark": False, "accent": "#b23a1e", "panelBg": "#f6f1e7", "text": "#231f1a",
        "muted": "#6b6358", "mapBg": "#efe9dc", "radius": 2, "shadow": "aucune", "glass": False,
        "fontTitle": "fraunces", "fontBody": "source-serif-4",
    },
    "verre": {
        "label": tr("Verre"), "dark": False, "accent": "#0a84ff", "panelBg": "#ffffff", "text": "#111418",
        "muted": "#5d6670", "mapBg": "#e9edf1", "radius": 18, "shadow": "forte", "glass": True,
        "fontTitle": "inter", "fontBody": "inter",
    },
}

LAYOUTS = [("gauche", tr("Gauche")), ("droite", tr("Droite")), ("flottant", tr("Flottant")), ("bas", tr("Bas")), ("minimal", tr("Minimal"))]
TOGGLES = [("separe", tr("Liste à part")), ("legende", tr("Dans la légende"))]
MOBILE = [("tiroir", tr("Tiroir")), ("pile", tr("Empilé"))]
STORY_MODES = [("onglets", tr("Onglets")), ("defilement", tr("Défilement")), ("aucun", tr("Aucun"))]
SHADOWS = [("aucune", tr("Aucune")), ("douce", tr("Douce")), ("forte", tr("Forte"))]


def default_config():
    theme = {k: v for k, v in PRESETS["clair"].items() if k != "label"}
    theme.update({"preset": "clair", "titleSize": 26, "bodySize": 14})
    return {
        "version": VERSION,
        "layers": {},          # QGIS layer id -> settings
        "theme": theme,
        "layout": {"panel": "gauche", "width": 380, "mobile": "tiroir", "folders": True, "toggles": "separe"},
        "groups": {},          # QGIS group path ("A / B") -> settings
        "tools": {"fullscreen": True, "geolocate": False, "search": True, "scale": True, "home": True,
                  "hover": False, "compass": False, "cooperative": False, "measure": True, "table": True,
                  "share": True, "png": True, "print": False, "coords": False, "bookmarks": True, "minimap": False,
                  "globe": False, "advanced": True, "advancedFolded": True},
        "story": {
            "kicker": "", "title": "", "intro": "", "figures": [], "credits": "",
            "mode": "onglets", "chapters": [],
        },
        "basemap": {"id": "ofm-positron", "hideLabels": False, "opacity": 1.0, "grey": False},
        "territory": {"layer": None, "outline": "#1d2321", "width": 2.0, "mask": 0.6},
        "view": {"source": "canevas", "bounds": None, "minZoom": 3, "maxZoom": 18},
        "publish": {"folder": "", "name": "ma-carte", "precision": 5},
        "advanced": {"css": "", "html": ""},
    }


def layer_defaults(layer):
    """Initial settings of a layer: reuse what QGIS already knows (name, aliases, labels)."""
    fields = layer.fields()
    popup = []
    for i, f in enumerate(fields):
        if len(popup) >= 8:
            break
        popup.append({"name": f.name(), "label": layer.attributeDisplayName(i), "show": True})
    title = None
    for cand in ("nom", "name", "libelle", "label", "title", "titre"):
        if fields.indexOf(cand) >= 0:
            title = cand
            break
    label_field = None
    try:
        if layer.labelsEnabled() and layer.labeling() is not None:
            s = layer.labeling().settings()
            if not s.isExpression and fields.indexOf(s.fieldName) >= 0:
                label_field = s.fieldName
    except Exception:  # rule-based labelling: not supported
        pass
    return {
        "enabled": False, "name": layer.name(), "mode": "qgis",
        "prop": {"field": None, "rmax": 28, "color": "#3b4994", "stroke": "#ffffff"},
        "popup": {"title": title, "fields": popup},
        "label": label_field, "visible": True, "toggle": True, "legend": True, "simplify": 0,
        "opacity": 100, "minzoom": None, "maxzoom": None, "download": False, "diagrams": True,
    }


def group_path(node):
    """Readable path of a Layers panel group: "Map 1 / Buildings"."""
    names = []
    while node is not None and node.parent() is not None:
        names.append(node.name())
        node = node.parent()
    return " / ".join(reversed(names))


def group_defaults(node):
    """Initial settings of a group: reuse what QGIS knows (exclusive, checked, expanded)."""
    return {"name": node.name(), "exclusive": bool(node.isMutuallyExclusive()),
            "visible": bool(node.itemVisibilityChecked()), "collapsed": not node.isExpanded()}


# QGIS scale -> MapLibre zoom (512 px tiles, 96 dpi, at the equator; corrected for latitude at export)
SCALE_Z0 = 279541132.0


def scale_to_zoom(scale, lat=45.0):
    import math
    if not scale or scale <= 0:
        return None
    return round(math.log2(SCALE_Z0 * math.cos(math.radians(lat)) / scale), 1)


def _merge(base, extra):
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _merge(base[k], v)
        else:
            base[k] = v
    return base


def _basemap_untouched(b):
    """True if the basemap saved by a version 1 project is still its default ("choices" is only written on a click)."""
    b = b or {}
    return ("choices" not in b and b.get("id", "ign-hydro") == "ign-hydro" and b.get("hideLabels", True) is True
            and b.get("opacity", 1.0) == 1.0 and not b.get("grey") and not (b.get("custom") or {}).get("url"))


def load(project=None):
    project = project or QgsProject.instance()
    raw, ok = project.readEntry(SCOPE, KEY, "")
    cfg = default_config()
    if ok and raw:
        try:
            stored = json.loads(raw)
            if stored.get("version", 1) < 2 and _basemap_untouched(stored.get("basemap")):
                stored.pop("basemap", None)  # never chosen by the user: the current default applies
            _merge(cfg, stored)
            cfg["version"] = VERSION
        except ValueError:
            pass
    return cfg


def save(cfg, project=None):
    project = project or QgsProject.instance()
    project.writeEntry(SCOPE, KEY, json.dumps(cfg, ensure_ascii=False))


def apply_preset(cfg, name):
    p = copy.deepcopy(PRESETS[name])
    p.pop("label")
    cfg["theme"].update(p)
    cfg["theme"]["preset"] = name
