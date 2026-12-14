"""Basemap catalogue: all public and without an API key (checked on 2026-12-06).

CARTO basemaps (Positron, Dark Matter…) now require a key, so they are not offered.
"""
from ..i18n import tr_to

IGN_ATTR = '© <a href="https://www.ign.fr/">IGN</a> – Géoplateforme'
OFM_ATTR = ('<a href="https://openfreemap.org">OpenFreeMap</a> © <a href="https://www.openmaptiles.org/">OpenMapTiles</a> '
            '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>')


def _wmts(layer, fmt="image/png"):
    return ("https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=" + layer +
            "&STYLE=normal&TILEMATRIXSET=PM&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}&FORMAT=" + fmt)


_IGN_VT = "https://data.geopf.fr/annexes/ressources/vectorTiles/styles/PLAN.IGN/"

# id: name, description, type (none | raster | vector), url, attribution, preview colours
BASEMAPS = {
    "aucun": ("Aucun", "Un aplat de couleur : la donnée seule.", "none", None, "", ("#f3f2ee", "#f3f2ee", "#f3f2ee")),
    "ign-hydro": ("IGN · cours d'eau", "Fleuves et rivières, sans aucun texte. Épuré.", "raster",
                  _wmts("HYDROGRAPHY.HYDROGRAPHY"), IGN_ATTR, ("#ffffff", "#9cc3e0", "#ffffff")),
    "ign-vect-gris": ("Plan IGN · gris", "Vectoriel, gris neutre ; textes masquables.", "vector",
                      _IGN_VT + "gris.json", IGN_ATTR, ("#f2f2f2", "#cfcfcf", "#9a9a9a")),
    "ign-vect-sans-topo": ("Plan IGN · sans toponymes", "Vectoriel en couleurs, sans noms de lieux.", "vector",
                           _IGN_VT + "sans_toponymes.json", IGN_ATTR, ("#f6f3ec", "#f0c27b", "#a8d08d")),
    "ign-vect-standard": ("Plan IGN · standard", "Le plan IGN complet, en vectoriel.", "vector",
                          _IGN_VT + "standard.json", IGN_ATTR, ("#f6f3ec", "#f7b267", "#7fb3d5")),
    "ign-plan": ("Plan IGN · image", "Plan IGN en tuiles images (désaturable).", "raster",
                 _wmts("GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2"), IGN_ATTR, ("#f6f3ec", "#f7b267", "#7fb3d5")),
    "ign-ortho": ("Photographies aériennes", "Orthophotos IGN.", "raster",
                  _wmts("ORTHOIMAGERY.ORTHOPHOTOS", "image/jpeg"), IGN_ATTR, ("#5b6b4a", "#8a8f73", "#3f4a3a")),
    "ofm-positron": ("Positron (OSM)", "Très clair, discret. Monde entier.", "vector",
                     "https://tiles.openfreemap.org/styles/positron", OFM_ATTR, ("#fafaf8", "#e4e4e0", "#c9c9c4")),
    "ofm-liberty": ("Liberty (OSM)", "Colorée, détaillée. Monde entier.", "vector",
                    "https://tiles.openfreemap.org/styles/liberty", OFM_ATTR, ("#f8f4f0", "#fcd6a4", "#aad3df")),
    "ofm-bright": ("Bright (OSM)", "Contrastée et vive. Monde entier.", "vector",
                   "https://tiles.openfreemap.org/styles/bright", OFM_ATTR, ("#f8f4f0", "#fbb03b", "#a0c8f0")),
}


def runtime_spec(cfg_basemap, lang="fr"):
    """Basemap description for the exported site (name in the site language)."""
    bid = cfg_basemap.get("id", "aucun")
    if bid == "perso":
        cu = cfg_basemap.get("custom") or {}
        url = (cu.get("url") or "").strip()
        kind = "vector" if url.split("?")[0].endswith(".json") else "raster"
        if url:
            return {"id": "perso", "name": cu.get("name") or tr_to("Fond personnalisé", lang), "type": kind, "url": url,
                    "attribution": cu.get("attribution", ""), "hideLabels": bool(cfg_basemap.get("hideLabels", False)),
                    "opacity": float(cfg_basemap.get("opacity", 1.0)), "grey": bool(cfg_basemap.get("grey", False))}
        bid = "aucun"
    if bid not in BASEMAPS:
        bid = "aucun"
    name, _, kind, url, attribution, _ = BASEMAPS[bid]
    name = tr_to(name, lang)
    return {
        "id": bid, "name": name, "type": kind, "url": url, "attribution": attribution,
        "hideLabels": bool(cfg_basemap.get("hideLabels", True)),
        "opacity": float(cfg_basemap.get("opacity", 1.0)),
        "grey": bool(cfg_basemap.get("grey", False)),
    }


def choices(cfg_basemap):
    """Basemaps offered in the site (the opening one first)."""
    first = cfg_basemap.get("id", "aucun")
    known = lambda b: b in BASEMAPS or (b == "perso" and (cfg_basemap.get("custom") or {}).get("url"))  # noqa: E731
    out = [first] + [b for b in cfg_basemap.get("choices", []) if b != first and known(b)]
    return out
