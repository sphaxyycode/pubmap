"""Workshop preferences (per user, not per project): language, colour, palette."""
from qgis.PyQt.QtCore import Qt, pyqtSignal
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QPushButton, QVBoxLayout

from .. import i18n
from ..i18n import tr
from . import theme
from .widgets import ColorSwatch, Pointing, Segmented, label


def ui_prefs():
    """Saved preferences: accent mode (map | colour), colour, palette."""
    return {
        "accent_mode": str(i18n.setting("accent_mode", "couleur") or "couleur"),
        "accent": str(i18n.setting("accent", theme.SIGNATURE) or theme.SIGNATURE),
        "palette": str(i18n.setting("palette", "sombre") or "sombre"),
        "lang": str(i18n.setting("lang", "auto") or "auto"),
    }


class Dot(QPushButton):
    """Round button for a preset colour."""

    def __init__(self, color):
        super().__init__()
        self.color = color
        self.setCheckable(True)
        self.setCursor(Pointing)
        self.setFixedSize(26, 26)
        self.setToolTip(color)
        self.restyle()

    def restyle(self):
        ring = theme.TEXT
        self.setStyleSheet(
            "QPushButton { background: %s; border: 2px solid %s; border-radius: 13px; padding: 0; }"
            "QPushButton:hover { border-color: %s; }"
            "QPushButton:checked { border: 3px solid %s; }" % (self.color, self.color, theme.MUTED, ring))


class PrefsPopup(QFrame):
    """Popup shown under the ⚙ button of the header."""
    changed = pyqtSignal(str)   # "accent" | "palette" | "lang"

    def __init__(self, parent=None):
        super().__init__(parent, Qt.WindowType.Popup)
        self.setObjectName("prefs")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.prefs = ui_prefs()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 18)
        lay.setSpacing(10)

        lay.addWidget(label(tr("PRÉFÉRENCES DE L'ATELIER"), "section"))
        g = QGridLayout()
        g.setHorizontalSpacing(14)
        g.setVerticalSpacing(12)

        self.lang = Segmented([("auto", tr("Auto")), ("fr", "Français"), ("en", "English")], self.prefs["lang"])
        self.lang.changed.connect(self.set_lang)
        g.addWidget(label(tr("Langue"), "muted"), 0, 0)
        g.addWidget(self.lang, 0, 1)

        self.pal = Segmented([("sombre", tr("Sombre")), ("clair", tr("Clair"))], self.prefs["palette"])
        self.pal.changed.connect(self.set_palette)
        g.addWidget(label(tr("Interface"), "muted"), 1, 0)
        g.addWidget(self.pal, 1, 1)

        self.mode = Segmented([("couleur", tr("Couleur choisie")), ("carte", tr("Comme la carte"))],
                              self.prefs["accent_mode"])
        self.mode.changed.connect(self.set_mode)
        g.addWidget(label(tr("Couleur de l'atelier"), "muted"), 2, 0)
        g.addWidget(self.mode, 2, 1)

        dots = QHBoxLayout()
        dots.setSpacing(7)
        self.dot_group = QButtonGroup(self)
        self.dots = []
        for _name, col in theme.UI_COLORS:
            d = Dot(col)
            d.clicked.connect(lambda _=False, c=col: self.set_color(c))
            self.dot_group.addButton(d)
            self.dots.append(d)
            dots.addWidget(d)
        self.swatch = ColorSwatch(self.prefs["accent"])
        self.swatch.setFixedSize(84, 28)
        self.swatch.colorChanged.connect(self.set_color)
        dots.addSpacing(6)
        dots.addWidget(self.swatch)
        dots.addStretch(1)
        g.addLayout(dots, 3, 1)
        g.setColumnMinimumWidth(0, 130)
        lay.addLayout(g)
        self.note = label("", "hint", wrap=True)
        lay.addWidget(self.note)
        self.sync()

    def sync(self):
        p = self.prefs
        custom = p["accent_mode"] == "couleur"
        for d in self.dots:
            d.setEnabled(custom)
            d.setChecked(custom and QColor(d.color).name() == QColor(p["accent"]).name())
            d.restyle()
        self.swatch.setEnabled(custom)
        self.note.setText(tr("La couleur de la carte se règle à l'étape 02 · Style.") if not custom else
                          tr("Ces réglages ne touchent que l'atelier, pas le site exporté."))

    def set_color(self, col):
        i18n.set_setting("accent", col)
        i18n.set_setting("accent_mode", "couleur")
        self.prefs.update(accent=col, accent_mode="couleur")
        self.mode.set("couleur")
        self.swatch.set(col)
        self.sync()
        self.changed.emit("accent")

    def set_mode(self, mode):
        i18n.set_setting("accent_mode", mode)
        self.prefs["accent_mode"] = mode
        self.sync()
        self.changed.emit("accent")

    def set_palette(self, pal):
        i18n.set_setting("palette", pal)
        self.prefs["palette"] = pal
        theme.set_palette(pal)
        self.sync()
        self.changed.emit("palette")

    def set_lang(self, lang):
        i18n.set_setting("lang", lang)
        self.prefs["lang"] = lang
        self.changed.emit("lang")
