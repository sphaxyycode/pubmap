"""PubMap: QGIS → MapLibre GL JS workshop that publishes static, narrative web maps."""


def classFactory(iface):  # noqa: N802 (name required by QGIS)
    from .plugin import PubMapPlugin
    return PubMapPlugin(iface)
