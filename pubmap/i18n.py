"""Language of the PubMap workshop (French / English) and per-user preferences.

Strings are written in French in the code and translated on the fly by ``tr``.
The language is read once at import (PubMap setting, else the QGIS language):
changing it reloads the plugin, which imports every module again.
"""
from qgis.PyQt.QtCore import QSettings

KEY = "PubMap/"


def setting(name, default=None):
    return QSettings().value(KEY + name, default)


def set_setting(name, value):
    QSettings().setValue(KEY + name, value)


def qgis_lang():
    loc = str(QSettings().value("locale/userLocale", "") or "")
    if not loc or loc in ("C",):
        from qgis.PyQt.QtCore import QLocale
        loc = QLocale().name()
    return "fr" if loc.lower().startswith("fr") else "en"


def current_lang():
    choice = str(setting("lang", "auto") or "auto")
    return choice if choice in ("fr", "en") else qgis_lang()


LANG = current_lang()


def tr(text):
    """Translates an interface string (key = French text)."""
    if LANG == "fr" or not text:
        return text
    from .i18n_en import EN
    return EN.get(text, text)


def pl(n):
    """Plural ending: "s" from 2 up in French, whenever n ≠ 1 in English."""
    return "s" if (n > 1 if LANG == "fr" else n != 1) else ""


def tr_to(text, lang):
    """Translates into a given language (strings written into the exported site)."""
    if lang == "fr" or not text:
        return text
    from .i18n_en import EN
    return EN.get(text, text)
