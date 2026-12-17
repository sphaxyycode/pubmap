"""Custom widgets of the PubMap workshop."""
import math

from qgis.PyQt.QtCore import QPointF, QRectF, QSize, Qt, pyqtSignal
from qgis.PyQt.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen
from qgis.PyQt.QtWidgets import (
    QAbstractButton, QButtonGroup, QColorDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
    QVBoxLayout, QWidget,
)

from . import theme
from ..i18n import tr

AlignLeft = Qt.AlignmentFlag.AlignLeft
AlignCenter = Qt.AlignmentFlag.AlignCenter
AlignVCenter = Qt.AlignmentFlag.AlignVCenter
Antialias = QPainter.RenderHint.Antialiasing
NoPen = Qt.PenStyle.NoPen
Pointing = Qt.CursorShape.PointingHandCursor
TransparentMouse = Qt.WidgetAttribute.WA_TransparentForMouseEvents


def label(text, name=None, wrap=False):
    lab = QLabel(text)
    if name:
        lab.setObjectName(name)
    lab.setWordWrap(wrap)
    return lab


def rule():
    f = QFrame()
    f.setObjectName("rule")
    return f


def repolish(w):
    w.style().unpolish(w)
    w.style().polish(w)


class StepButton(QPushButton):
    """Numbered step of the side bar: "01 · Layers"."""

    def __init__(self, num, name, hint):
        super().__init__()
        self.setObjectName("step")
        self.setCheckable(True)
        self.setCursor(Pointing)
        self.setMinimumHeight(64)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(18, 10, 14, 10)
        lay.setSpacing(12)
        self.num = label(num, "stepNum")
        self.num.setFixedWidth(22)
        col = QVBoxLayout()
        col.setSpacing(1)
        self.name = label(name, "stepName")
        self.hint = label(hint, "stepHint")
        col.addWidget(self.name)
        col.addWidget(self.hint)
        lay.addWidget(self.num, 0, Qt.AlignmentFlag.AlignTop)
        lay.addLayout(col, 1)
        for w in (self.num, self.name, self.hint):
            w.setAttribute(TransparentMouse)
        self.toggled.connect(self._mark)

    def _mark(self, on):
        for w in (self.num, self.name):
            w.setProperty("active", "true" if on else "false")
            repolish(w)


class Segmented(QWidget):
    """Exclusive segmented selector; emits the chosen key."""
    changed = pyqtSignal(str)

    def __init__(self, options, value=None):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.group = QButtonGroup(self)
        self.buttons = {}
        for i, (key, text) in enumerate(options):
            b = QPushButton(text)
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setCursor(Pointing)
            b.setProperty("first", "true" if i == 0 else "false")
            b.setProperty("last", "true" if i == len(options) - 1 else "false")
            self.group.addButton(b)
            self.buttons[key] = b
            lay.addWidget(b)
            b.clicked.connect(lambda _=False, k=key: self.changed.emit(k))
        lay.addStretch(1)
        self.set(value or options[0][0])

    def set(self, key):
        if key in self.buttons:
            self.buttons[key].setChecked(True)

    def value(self):
        for k, b in self.buttons.items():
            if b.isChecked():
                return k
        return None


class Toggle(QAbstractButton):
    """Rounded switch, in the map accent colour."""

    def __init__(self, checked=False, accent="#ff5a36"):
        super().__init__()
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Pointing)
        self.accent = accent
        self.partial = False  # group with only some of its layers enabled
        self.setFixedSize(38, 22)

    def sizeHint(self):
        return QSize(38, 22)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(Antialias)
        on = self.isChecked()
        p.setPen(NoPen)
        acc = QColor(theme.ui_accent(theme.ACCENT or self.accent))
        if not self.isEnabled():  # disabled: dimmed switch
            p.setOpacity(0.35)
        if on and self.partial:
            acc.setAlphaF(0.45)
        p.setBrush(acc if on else QColor(theme.LINE))
        p.drawRoundedRect(QRectF(0, 2, 38, 18), 9, 9)
        p.setBrush(QColor("#ffffff") if on else QColor(theme.MUTED))
        p.drawEllipse(QPointF((19.5 if self.partial else 28) if on else 11, 11), 7, 7)


class ElidedLabel(QLabel):
    """Single-line label, neatly cut with "…" (full text in the tooltip)."""

    def __init__(self, text="", name=None):
        super().__init__()
        if name:
            self.setObjectName(name)
        self.full = ""
        self.setMinimumWidth(40)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setText(text)

    def setText(self, text):
        self.full = text or ""
        self.setToolTip(self.full)
        self._elide()

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._elide()

    def _elide(self):
        QLabel.setText(self, self.fontMetrics().elidedText(self.full, Qt.TextElideMode.ElideRight, max(20, self.width())))


class LogoMark(QWidget):
    """PubMap logo (sun with sunglasses and folded map), sharp at any size."""

    def __init__(self, path, size=34):
        super().__init__()
        from qgis.PyQt.QtGui import QImage
        self.image = QImage(path)
        self.setFixedSize(size, size)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(Antialias)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawImage(QRectF(self.rect()), self.image)


class ColorSwatch(QPushButton):
    """Colour swatch; opens the Qt colour picker."""
    colorChanged = pyqtSignal(str)

    def __init__(self, color="#ff5a36", alpha=False):
        super().__init__()
        self.setCursor(Pointing)
        self.setFixedSize(QSize(92, 30))
        self.alpha = alpha
        self.set(color)
        self.clicked.connect(self.pick)

    def set(self, color):
        self.color = color
        c = QColor(color)
        txt = "#111214" if theme.on_color(color) == "#111214" else "#ffffff"
        self.setText(c.name().upper())
        self.setStyleSheet(f"QPushButton {{ background: {color}; color: {txt}; border: 1px solid {theme.LINE}; "
                           f"border-radius: 7px; font-family: '{theme.fam('jetbrains-mono', 'Monospace')}'; font-size: 11px; padding: 0; }}")

    def pick(self):
        c = QColorDialog.getColor(QColor(self.color), self, tr("Couleur"))
        if c.isValid():
            self.set(c.name())
            self.colorChanged.emit(c.name())


class PageHeader(QWidget):
    def __init__(self, kicker, title, lead):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 10)
        lay.setSpacing(4)
        lay.addWidget(label(kicker, "pageKicker"))
        lay.addWidget(label(title, "pageTitle"))
        lead_lab = label(lead, "pageLead", wrap=True)
        lay.addWidget(lead_lab)


def section(text):
    return label(text.upper(), "section")


def card(content=None):
    """Rounded frame; accepts a layout or a widget."""
    f = QFrame()
    f.setObjectName("card")
    if isinstance(content, QWidget):
        lay = QVBoxLayout()
        lay.addWidget(content)
        content = lay
    if content is not None:
        f.setLayout(content)
        content.setContentsMargins(16, 14, 16, 14)
    return f


def row(*widgets, stretch=True, spacing=10):
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(spacing)
    for x in widgets:
        if isinstance(x, int):
            lay.addSpacing(x)
        else:
            lay.addWidget(x)
    if stretch:
        lay.addStretch(1)
    return w


class Tile(QPushButton):
    """Clickable card (basemap, theme) with a painted colour strip."""

    def __init__(self, title, subtitle, colors, font_family=None):
        super().__init__()
        self.setObjectName("tile")
        self.setCheckable(True)
        self.setCursor(Pointing)
        self.setMinimumSize(QSize(170, 112))
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.t, self.s, self.colors, self.ff = title, subtitle, colors, font_family
        self.badge = ""

    def paintEvent(self, ev):
        super().paintEvent(ev)
        p = QPainter(self)
        p.setRenderHint(Antialias)
        r = QRectF(self.rect()).adjusted(10, 10, -10, -10)
        band = QRectF(r.left(), r.top(), r.width(), 34)
        path = QPainterPath()
        path.addRoundedRect(band, 6, 6)
        p.setClipPath(path)
        w = band.width() / len(self.colors)
        for i, c in enumerate(self.colors):
            p.fillRect(QRectF(band.left() + i * w, band.top(), w + 1, band.height()), QColor(c))
        p.setClipping(False)
        if self.badge:
            fb = QFont(theme.fam("jetbrains-mono", "Monospace"))
            fb.setPixelSize(9)
            fb.setWeight(QFont.Weight.Bold)
            p.setFont(fb)
            tw = p.fontMetrics().horizontalAdvance(self.badge) + 12
            br = QRectF(band.right() - tw - 6, band.top() + 6, tw, 16)
            p.setPen(NoPen)
            p.setBrush(QColor(17, 18, 20, 215))
            p.drawRoundedRect(br, 8, 8)
            p.setPen(QColor(theme.TEXT))
            p.drawText(br, int(AlignCenter), self.badge)
        f = QFont(self.ff or theme.fam("space-grotesk"))
        f.setPixelSize(14)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        p.setPen(QColor(theme.TEXT))
        p.drawText(QRectF(r.left(), band.bottom() + 8, r.width(), 18), int(AlignLeft | AlignVCenter), self.t)
        f2 = QFont(theme.fam("inter"))
        f2.setPixelSize(11)
        p.setFont(f2)
        p.setPen(QColor(theme.MUTED))
        p.drawText(QRectF(r.left(), band.bottom() + 28, r.width(), 32),
                   int(AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap), self.s)


class Mockup(QWidget):
    """Live mock-up of the site: panel position, colours, fonts, story."""

    def __init__(self):
        super().__init__()
        self.cfg = None
        self.setMinimumSize(QSize(360, 250))

    def update_cfg(self, cfg):
        self.cfg = cfg
        self.update()

    def paintEvent(self, _):
        if not self.cfg:
            return
        T, L, S = self.cfg["theme"], self.cfg["layout"], self.cfg["story"]
        p = QPainter(self)
        p.setRenderHint(Antialias)
        frame = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        clip = QPainterPath()
        clip.addRoundedRect(frame, 12, 12)
        p.setClipPath(clip)
        p.fillRect(frame, QColor(T["mapBg"]))
        # fake map: blocks in accent shades + parks
        acc = QColor(T["accent"])

        def noise(i, j, k):  # same irregular pattern at every repaint
            v = math.sin(i * 12.9898 + j * 78.233 + k * 37.719) * 43758.5453
            return v - math.floor(v)
        cell = 9
        cx, cy = frame.center().x() + frame.width() * 0.12, frame.center().y()
        for i in range(-16, 17):
            for j in range(-11, 12):
                d = ((i / 16) ** 2 + (j / 11) ** 2)
                if d > 1 or noise(i, j, 0) < 0.18:
                    continue
                c = QColor(acc)
                c.setAlphaF(max(0.08, min(0.95, (1 - d) * (0.4 + 0.7 * noise(i, j, 1)))))
                p.fillRect(QRectF(cx + i * cell, cy + j * cell, cell - 1, cell - 1), c)
        p.setBrush(QColor("#3f9a5f"))
        p.setPen(NoPen)
        for (dx, dy, w, h) in ((-40, -30, 36, 22), (60, 20, 28, 30), (10, 50, 44, 14)):
            p.drawRoundedRect(QRectF(cx + dx, cy + dy, w, h), 6, 6)
        # panel
        W, H = frame.width(), frame.height()
        pw = max(110, min(W * 0.42, L.get("width", 380) * W / 1200 * 1.25))
        rad = min(T.get("radius", 10), 18) * 0.7
        pos = L.get("panel", "gauche")
        if pos == "gauche":
            panel = QRectF(frame.left(), frame.top(), pw, H)
        elif pos == "droite":
            panel = QRectF(frame.right() - pw, frame.top(), pw, H)
        elif pos == "bas":
            panel = QRectF(frame.left(), frame.bottom() - H * 0.36, W, H * 0.36)
        elif pos == "minimal":
            panel = QRectF(frame.left() + 12, frame.top() + 12, pw * 0.82, H * 0.42)
        else:
            panel = QRectF(frame.left() + 12, frame.top() + 12, pw, H - 24)
        if T.get("glass") and pos in ("gauche", "droite"):
            panel = panel.adjusted(8, 8, -8, -8)
        floating = pos in ("flottant", "minimal") or T.get("glass")
        bg = QColor(T["panelBg"])
        if T.get("glass"):
            bg.setAlphaF(0.72)
        shadow = T.get("shadow", "douce")
        if shadow != "aucune" and (floating or pos in ("gauche", "droite", "bas")):
            for k in range(6 if shadow == "forte" else 3):
                sc = QColor(0, 0, 0, 14)
                p.setBrush(sc)
                p.drawRoundedRect(panel.adjusted(-k, -k + 2, k, k + 3), rad + k, rad + k)
        p.setBrush(bg)
        if T.get("glass"):
            p.setPen(QPen(QColor(255, 255, 255, 140), 1))
        p.drawRoundedRect(panel, rad if floating else 0, rad if floating else 0)
        p.setPen(NoPen)
        # panel content
        x, y = panel.left() + 12, panel.top() + 12
        w = panel.width() - 24
        fk = QFont(theme.fam(T["fontBody"]))
        fk.setPixelSize(8)
        p.setFont(fk)
        p.setPen(QColor(T["muted"]))
        p.drawText(QRectF(x, y, w, 12), int(AlignLeft), (S.get("kicker") or tr("Bureau d'études · 2026"))[:48])
        y += 13
        ft = QFont(theme.fam(T["fontTitle"]))
        ft.setPixelSize(max(11, int(T.get("titleSize", 26) * 0.55)))
        ft.setWeight(QFont.Weight.Bold)
        p.setFont(ft)
        p.setPen(QColor(T["text"]))
        title = S.get("title") or tr("Un parc à moins de 300 m ?")
        br = p.boundingRect(QRectF(x, y, w, 80), int(AlignLeft | Qt.TextFlag.TextWordWrap), title)
        p.drawText(QRectF(x, y, w, br.height()), int(AlignLeft | Qt.TextFlag.TextWordWrap), title)
        y += br.height() + 8
        if pos == "bas":
            x, y, w = panel.left() + panel.width() * 0.5, panel.top() + 12, panel.width() * 0.45
        fv = QFont(theme.fam(T["fontTitle"]))
        fv.setPixelSize(15)
        fv.setWeight(QFont.Weight.Bold)
        if pos != "minimal" and y < panel.bottom() - 30:
            for val in [f.get("value") for f in S.get("figures", [])][:2] or ["53 %"]:
                p.setFont(fv)
                p.setPen(acc)
                p.drawText(QRectF(x, y, w, 18), int(AlignLeft), val or "—")
                p.setBrush(QColor(T["muted"]))
                p.setPen(NoPen)
                p.setOpacity(0.35)
                p.drawRoundedRect(QRectF(x + 62, y + 5, w - 62, 4), 2, 2)
                p.drawRoundedRect(QRectF(x + 62, y + 12, (w - 62) * 0.7, 4), 2, 2)
                p.setOpacity(1)
                y += 24
        # tabs / chapters
        if S.get("mode") != "aucun" and y < panel.bottom() - 20:
            n = max(1, min(3, len(S.get("chapters", [])) or 3))
            bx = x
            for i in range(n):
                bw = 38
                p.setBrush(acc if i == 0 else QColor(0, 0, 0, 0))
                p.setPen(QPen(acc if i == 0 else QColor(T["muted"]), 1))
                p.drawRoundedRect(QRectF(bx, y, bw, 13), 6.5, 6.5)
                bx += bw + 5
            y += 22
        p.setPen(NoPen)
        # lines of text
        p.setBrush(QColor(T["text"]))
        p.setOpacity(0.25)
        k = 0
        while y < panel.bottom() - 14 and k < 7:
            p.drawRoundedRect(QRectF(x, y, w * (0.95 if k % 3 else 0.7), 4), 2, 2)
            y += 9
            k += 1
        p.setOpacity(1)
        p.setClipping(False)
        p.setPen(QPen(QColor(theme.LINE), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(frame, 12, 12)
