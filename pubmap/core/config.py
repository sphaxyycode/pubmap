"""PubMap configuration: defaults, theme presets, reading from and writing to the QGIS project.

The configuration is a plain JSON dict stored in the project (.qgz) under the key
"pubmap/config". It therefore survives closing QGIS and travels with the project.
"""
import copy
import json
import re

from qgis.core import QgsProject, QgsRenderContext, QgsVectorLayerSimpleLabeling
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
STACKED = [("auto", tr("Automatique")), ("une", tr("Une à la fois")), ("toutes", tr("Ensemble"))]
MOBILE = [("tiroir", tr("Tiroir")), ("pile", tr("Empilé"))]
GEOCODERS = [("aucun", tr("Aucune")), ("ban", tr("France (IGN)")), ("osm", tr("Monde (OSM)"))]
STORY_MODES = [("onglets", tr("Onglets")), ("defilement", tr("Défilement")), ("aucun", tr("Aucun"))]
SHADOWS = [("aucune", tr("Aucune")), ("douce", tr("Douce")), ("forte", tr("Forte"))]


def default_config():
    theme = {k: v for k, v in PRESETS["clair"].items() if k != "label"}
    theme.update({"preset": "clair", "titleSize": 26, "bodySize": 14})
    return {
        "version": VERSION,
        "layers": {},          # QGIS layer id -> settings
        "theme": theme,
        "layout": {"panel": "gauche", "width": 380, "mobile": "tiroir", "folders": True, "toggles": "separe", "stacked": "auto"},
        "groups": {},          # QGIS group path ("A / B") -> settings
        "tools": {"fullscreen": True, "geolocate": False, "search": True, "scale": True, "home": True,
                  "geocoder": "aucun", "hover": False, "compass": False, "cooperative": False, "measure": True, "table": True,
                  "share": True, "png": True, "print": False, "coords": False, "bookmarks": True, "minimap": False,
                  "globe": False, "advanced": True, "advancedFolded": True},
        "story": {
            "kicker": "", "title": "", "intro": "", "figures": [], "credits": "",
            "mode": "onglets", "chapters": [],
        },
        "basemap": {"id": "ofm-positron", "hideLabels": False, "opacity": 1.0, "grey": False},
        "territory": {"layer": None, "outline": "#1d2321", "width": 2.0, "mask": 0.6},
        "view": {"source": "canevas", "bounds": None, "minZoom": 3, "maxZoom": 18, "restrict": False},
        "publish": {"folder": "", "name": "ma-carte", "precision": 5},
        "advanced": {"css": "", "html": ""},
    }


# Fields that only serve the software, and fields that name the feature ("nom", "NOM_EPCI", "name_fr"…)
TECHNICAL = re.compile(r"^(fid|ogc_?fid|id|gid|uid|uuid|pk|idk|object_?id|code_?join|join_?id|shape_?(le?ng?(th)?|area)|x|y|lat|lon|lng|latitude|longitude)(_\d+)?$", re.I)
NAMING = re.compile(r"^(nom|name|libelle|libellé|label|title|titre|intitule|intitulé)(_|$)", re.I)


def mapped_fields(layer):
    """Fields the QGIS style depends on: what the map is about."""
    r = layer.renderer()
    if r is None:
        return []
    used = {a.strip('"') for a in r.usedAttributes(QgsRenderContext())}
    return [f.name() for f in layer.fields() if f.name() in used]


def layer_defaults(layer):
    """Initial settings of a layer: reuse what QGIS already knows (name, aliases, labels)."""
    fields = layer.fields()
    names = [f.name() for f in fields]
    title = next((n for c in ("nom", "name", "libelle", "label", "title", "titre") for n in names if n.lower() == c), None) \
        or next((f.name() for f in fields if NAMING.match(f.name()) and not f.isNumeric()), None)
    mapped = mapped_fields(layer)[:8]
    others = [n for n in names if n not in mapped and n != title and not TECHNICAL.match(n)]
    chosen = set(mapped + others[:8 - len(mapped)]) or set(names[:8])
    if title:
        chosen.add(title)
    popup = [{"name": n, "label": layer.attributeDisplayName(i), "show": True} for i, n in enumerate(names) if n in chosen]
    label_field = None
    if layer.labelsEnabled() and isinstance(layer.labeling(), QgsVectorLayerSimpleLabeling):  # (rule-based labelling: not supported)
        s = layer.labeling().settings()
        if not s.isExpression and fields.indexOf(s.fieldName) >= 0:
            label_field = s.fieldName
    return {
        "enabled": False, "name": layer.name(), "mode": "qgis",
        "prop": {"field": None, "rmax": 28, "color": "#3b4994", "stroke": "#ffffff"},
        "popup": {"title": title, "fields": popup},
        "label": label_field, "visible": True, "toggle": True, "legend": True, "simplify": 0,
        "opacity": 100, "minzoom": None, "maxzoom": None, "download": False, "diagrams": True,
        "cluster": {"on": is_grouped(layer), "radius": 45, "color": None},
    }


def is_grouped(layer):
    """Layer whose points are already grouped in QGIS (cluster or displacement renderer)."""
    return layer.renderer() is not None and layer.renderer().type() in ("pointCluster", "pointDisplacement")


def raster_defaults(layer):
    """Initial settings of a raster layer: the service itself when the browser can use it, else an image."""
    from .raster import direct
    return {
        "enabled": False, "raster": True, "name": layer.name(), "mode": "qgis", "prop": {},
        "popup": {"title": None, "fields": []}, "label": None, "visible": True, "toggle": True, "legend": True,
        "opacity": 100, "minzoom": None, "maxzoom": None, "download": False, "simplify": 0,
        "source": "direct" if direct(layer)[0] else "image", "pixels": 4096, "info": True,
    }


def defaults_for(layer):
    return raster_defaults(layer) if layer.type() == 1 else layer_defaults(layer)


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


# ------------------------------------------------------------------ configuration files
FILE_KIND = "pubmap-configuration"


def export_config(cfg, project=None):
    """Configuration as a portable file: layers are described by name, the local folder is left out."""
    project = project or QgsProject.instance()
    out = copy.deepcopy(cfg)
    out["publish"].pop("folder", None)
    names = {}
    for lid in cfg["layers"]:
        lyr = project.mapLayer(lid)
        if lyr is None:
            out["layers"].pop(lid)  # layer removed from the project since
        else:
            names[lid] = lyr.name()
    return {"type": FILE_KIND, "version": VERSION, "layerNames": names, "config": out}


def _same_shape(base, extra):
    """Keeps from `extra` only what has the type expected by `base` (a damaged file cannot break the workshop)."""
    out = {}
    for k, v in extra.items():
        ref = base.get(k)
        if isinstance(ref, dict) and ref:
            if isinstance(v, dict):
                out[k] = _same_shape(ref, v)
        elif ref is None or isinstance(ref, dict) and isinstance(v, dict) or isinstance(v, type(ref)) and not isinstance(v, dict) \
                or isinstance(ref, (int, float)) and isinstance(v, (int, float)):
            out[k] = v
    return out


def import_config(data, current, project=None):
    """Configuration read from a file -> (configuration for this project, number of layers found, missing names).

    Layers are matched by identifier, then by name. Raises ValueError if the file is not a PubMap configuration."""
    project = project or QgsProject.instance()
    if not isinstance(data, dict) or data.get("type") != FILE_KIND or not isinstance(data.get("config"), dict):
        raise ValueError(tr("ce fichier n'est pas une configuration PubMap"))
    if not isinstance(data.get("version"), int) or data["version"] > VERSION:
        raise ValueError(tr("ce fichier vient d'une version plus récente de PubMap"))
    src, base = data["config"], default_config()
    cfg = _merge(default_config(), _same_shape({k: v for k, v in base.items() if k not in ("layers", "groups", "version")}, src))
    for k in ("fontTitle", "fontBody"):
        if cfg["theme"][k] not in FONTS:
            cfg["theme"][k] = base["theme"][k]
    cfg["publish"]["folder"] = current["publish"].get("folder", "")
    if isinstance(src.get("groups"), dict):
        cfg["groups"] = {k: v for k, v in src["groups"].items() if isinstance(v, dict)}
    here = {n.layerId(): n.layer() for n in project.layerTreeRoot().findLayers() if n.layer() is not None and n.layer().type() in (0, 1)}
    names, ids, missing = data.get("layerNames") or {}, {}, []
    stored = {k: v for k, v in (src.get("layers") or {}).items() if isinstance(v, dict)}
    for lid in stored:
        if lid in here:
            ids[lid] = lid
    for lid in stored:
        if lid not in ids:
            match = next((x for x, lyr in here.items() if x not in ids.values() and lyr.name() == names.get(lid)), None)
            if match:
                ids[lid] = match
            elif stored[lid].get("enabled"):
                missing.append(names.get(lid) or stored[lid].get("name") or lid)
    for old, new in ids.items():
        ref = defaults_for(here[new])
        lc = _merge(copy.deepcopy(ref), _same_shape(ref, stored[old]))
        lc["popup"]["fields"] = [p for p in lc["popup"]["fields"] if isinstance(p, dict) and isinstance(p.get("name"), str)]
        cfg["layers"][new] = lc
    cfg["territory"]["layer"] = ids.get(cfg["territory"].get("layer"))
    story = cfg["story"]
    story["figures"] = [{"value": str(f.get("value", "")), "label": str(f.get("label", ""))} for f in story["figures"] if isinstance(f, dict)][:4]
    chapters = []
    for ch in story["chapters"]:
        if isinstance(ch, dict):
            b, lay = ch.get("bounds"), ch.get("layers")
            chapters.append({"title": str(ch.get("title", "")), "text": str(ch.get("text", "")),
                             "bounds": b if isinstance(b, list) and len(b) == 4 and all(isinstance(v, (int, float)) for v in b) else None,
                             "layers": [ids[x] for x in lay if x in ids] if isinstance(lay, list) else None})
    story["chapters"] = chapters
    return cfg, len(ids), missing


def apply_preset(cfg, name):
    p = copy.deepcopy(PRESETS[name])
    p.pop("label")
    cfg["theme"].update(p)
    cfg["theme"]["preset"] = name
