"""PubMap visual identity: fonts, colours, Qt style sheet.

The interface accent follows the current map or a colour chosen in the preferences;
the palette (dark or light) is also set in the preferences.
"""
import os

from qgis.PyQt.QtGui import QColor, QFontDatabase

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_DIR = os.path.join(HERE, "resources", "fonts")
RES = os.path.join(HERE, "resources").replace("\\", "/")

PALETTES = {
    # background, panels, fields, rules, text, secondary text, muted text
    "sombre": {"BG": "#111214", "SURFACE": "#18191c", "SURFACE2": "#202226", "LINE": "#2b2e33",
               "TEXT": "#ecebe6", "MUTED": "#8b918d", "FAINT": "#5c615e"},
    "clair": {"BG": "#f5f4f0", "SURFACE": "#ffffff", "SURFACE2": "#eeede8", "LINE": "#dcdad3",
              "TEXT": "#18191c", "MUTED": "#62675f", "FAINT": "#9a9d97"},
}
BG, SURFACE, SURFACE2, LINE, TEXT, MUTED, FAINT = (PALETTES["sombre"][k] for k in
                                                   ("BG", "SURFACE", "SURFACE2", "LINE", "TEXT", "MUTED", "FAINT"))
DARK = True
ACCENT = None  # current workshop colour (set by the window)
SIGNATURE = "#ffb31a"  # sun yellow of the PubMap logo

# Colours offered for the workshop (name, colour): those of the logo first
UI_COLORS = [("soleil", "#ffb31a"), ("orange", "#ff7a1a"), ("vert", "#1f9e6e"), ("lagon", "#14858a"),
             ("marine", "#2f5aa8"), ("corail", "#ff5a36"), ("violet", "#8b5cf6"), ("rose", "#e0457b")]


def set_palette(name):
    """Applies the workshop palette ("sombre" = dark, "clair" = light) to the module constants."""
    global BG, SURFACE, SURFACE2, LINE, TEXT, MUTED, FAINT, DARK
    pal = PALETTES.get(name) or PALETTES["sombre"]
    BG, SURFACE, SURFACE2, LINE = pal["BG"], pal["SURFACE"], pal["SURFACE2"], pal["LINE"]
    TEXT, MUTED, FAINT = pal["TEXT"], pal["MUTED"], pal["FAINT"]
    DARK = name != "clair"


FAMILIES = {}   # key -> Qt family actually registered


def register_fonts():
    """Registers the bundled fonts (OFL); returns the available families."""
    if FAMILIES:
        return FAMILIES
    for fn in sorted(os.listdir(FONT_DIR)):
        if not fn.endswith(".ttf"):
            continue
        fid = QFontDatabase.addApplicationFont(os.path.join(FONT_DIR, fn))
        fams = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
        key = fn.split("-latin")[0]
        if fams and key not in FAMILIES:
            FAMILIES[key] = fams[0]
    return FAMILIES


def fam(key, fallback="Sans Serif"):
    return FAMILIES.get(key, fallback)


def ui_accent(hex_color):
    """Accent readable on the workshop background: lightened on dark, darkened on light."""
    c = QColor(hex_color)
    if not c.isValid():
        c = QColor(SIGNATURE)
    lum = 0.2126 * c.redF() + 0.7152 * c.greenF() + 0.0722 * c.blueF()
    if DARK and lum < 0.32:
        k = (0.32 - lum) / 0.32 * 0.6
        c = QColor(int(c.red() + (255 - c.red()) * k), int(c.green() + (255 - c.green()) * k), int(c.blue() + (255 - c.blue()) * k))
    elif not DARK and lum > 0.5:
        k = min(0.55, (lum - 0.5) / 0.5 * 0.7 + 0.15)
        c = QColor(int(c.red() * (1 - k)), int(c.green() * (1 - k)), int(c.blue() * (1 - k)))
    return c.name()


def on_color(hex_color):
    c = QColor(hex_color)
    lum = 0.2126 * c.redF() + 0.7152 * c.greenF() + 0.0722 * c.blueF()
    return "#111214" if lum > 0.55 else "#ffffff"


def stylesheet(accent):
    a = ui_accent(accent)
    on = on_color(a)
    title, mono, body = fam("space-grotesk"), fam("jetbrains-mono", "Monospace"), fam("inter")
    return f"""
    QDialog#PubMap, QWidget#page, QScrollArea, QScrollArea > QWidget > QWidget {{ background: {BG}; }}
    QWidget {{ color: {TEXT}; font-family: "{body}"; font-size: 13px; }}
    QMessageBox {{ background: {SURFACE}; }}  /* otherwise the text of the theme on the background of the system */
    QMessageBox QLabel {{ background: transparent; color: {TEXT}; }}
    QToolTip {{ background: {SURFACE2}; color: {TEXT}; border: 1px solid {LINE}; padding: 6px; }}

    /* En-tête */
    QFrame#header {{ background: {SURFACE}; border-bottom: 1px solid {LINE}; }}
    QFrame#brand {{ background: transparent; border-right: 1px solid {LINE}; }}
    QLabel#logo {{ font-family: "{title}"; font-size: 24px; font-weight: 700; letter-spacing: -0.6px; padding: 0; margin: 0; }}
    QPushButton#icon {{ background: transparent; border: 1px solid {LINE}; border-radius: 8px; font-size: 17px;
                        min-width: 36px; max-width: 36px; min-height: 34px; max-height: 34px; padding: 0; color: {MUTED}; }}
    QPushButton#icon:hover {{ border-color: {a}; color: {a}; }}
    QFrame#prefs {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 12px; }}
    QLabel#tagline {{ font-family: "{mono}"; font-size: 10px; color: {MUTED}; padding: 0; margin: 0; }}
    QLabel#chip {{ font-family: "{mono}"; font-size: 11px; color: {MUTED}; background: {SURFACE2};
                   border: 1px solid {LINE}; border-radius: 10px; padding: 3px 9px; }}

    /* Étapes */
    QFrame#steps {{ background: {SURFACE}; border-right: 1px solid {LINE}; }}
    QPushButton#step {{ background: transparent; border: 0; border-left: 3px solid transparent; text-align: left; padding: 0; }}
    QPushButton#step:hover {{ background: {SURFACE2}; }}
    QPushButton#step:checked {{ background: {BG}; border-left: 3px solid {a}; }}
    QLabel#stepNum {{ font-family: "{mono}"; font-size: 12px; color: {FAINT}; }}
    QLabel#stepName {{ font-family: "{title}"; font-size: 16px; font-weight: 600; color: {MUTED}; }}
    QLabel#stepHint {{ font-size: 11px; color: {FAINT}; }}
    QLabel#stepNum[active="true"] {{ color: {a}; }}
    QLabel#stepName[active="true"] {{ color: {TEXT}; }}
    QLabel#sideFoot {{ font-family: "{mono}"; font-size: 10px; color: {FAINT}; }}

    /* Titres de page */
    QLabel#pageKicker {{ font-family: "{mono}"; font-size: 12px; color: {a}; letter-spacing: 1px; }}
    QLabel#pageKicker, QLabel#pageTitle, QLabel#pageLead {{ padding: 0; margin: 0; border: 0; }}
    QLabel#pageTitle {{ font-family: "{title}"; font-size: 30px; font-weight: 700; letter-spacing: -0.8px; }}
    QLabel#pageLead {{ color: {MUTED}; font-size: 13px; }}
    QLabel#section {{ font-family: "{mono}"; font-size: 11px; color: {MUTED}; letter-spacing: 1.5px; padding-top: 8px; }}
    QLabel#hint, QLabel#muted {{ color: {MUTED}; font-size: 12px; }}
    QLabel#big {{ font-family: "{title}"; font-size: 20px; font-weight: 600; }}
    QLabel#warn {{ color: {"#ffb454" if DARK else "#a8520c"}; font-size: 12px; }}
    QFrame#card {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 10px; }}
    QFrame#rule {{ background: {LINE}; max-height: 1px; min-height: 1px; border: 0; }}

    /* Champs */
    QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
        background: {SURFACE2}; border: 1px solid {LINE}; border-radius: 7px; padding: 6px 9px;
        selection-background-color: {a}; selection-color: {on}; }}
    QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border: 1px solid {a}; }}
    QPlainTextEdit#code {{ font-family: "{mono}"; font-size: 12px; }}
    QComboBox::drop-down {{ border: 0; width: 22px; }}
    QComboBox QAbstractItemView {{ background: {SURFACE2}; border: 1px solid {LINE}; selection-background-color: {a}; selection-color: {on}; outline: 0; }}
    QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width: 16px; border: 0; }}
    QSlider::groove:horizontal {{ height: 4px; background: {LINE}; border-radius: 2px; }}
    QSlider::sub-page:horizontal {{ background: {a}; border-radius: 2px; }}
    QSlider::handle:horizontal {{ background: {TEXT}; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; }}

    /* Boutons */
    QPushButton {{ background: {SURFACE2}; border: 1px solid {LINE}; border-radius: 8px; padding: 7px 14px; }}
    QPushButton:hover {{ border-color: {MUTED}; }}
    QPushButton:disabled {{ color: {FAINT}; }}
    QPushButton#primary {{ background: {a}; color: {on}; border: 0; font-family: "{title}"; font-weight: 700; font-size: 14px; padding: 9px 18px; }}
    QPushButton#primary:hover {{ background: {QColor(a).lighter(112).name()}; }}
    QPushButton#ghost {{ background: transparent; border: 1px solid {LINE}; font-family: "{title}"; font-weight: 600; font-size: 14px; padding: 8px 16px; }}
    QPushButton#ghost:hover {{ border-color: {a}; color: {a}; }}
    QPushButton#ghost::menu-indicator {{ image: none; width: 0; }}
    QMenu {{ background: {SURFACE}; border: 1px solid {LINE}; padding: 6px; }}
    QMenu::item {{ padding: 8px 18px; border-radius: 6px; color: {TEXT}; }}
    QMenu::item:selected {{ background: {a}; color: {on}; }}
    QPushButton#seg {{ background: {SURFACE2}; border: 1px solid {LINE}; border-radius: 0; padding: 6px 12px; color: {MUTED}; }}
    QPushButton#seg[first="true"] {{ border-top-left-radius: 8px; border-bottom-left-radius: 8px; }}
    QPushButton#seg[last="true"] {{ border-top-right-radius: 8px; border-bottom-right-radius: 8px; }}
    QPushButton#seg:checked {{ background: {a}; color: {on}; border-color: {a}; }}
    QPushButton#tile {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 10px; padding: 0; text-align: left; }}
    QPushButton#tile:hover {{ border-color: {MUTED}; }}
    QPushButton#tile:checked {{ border: 2px solid {a}; }}
    QPushButton#mini {{ padding: 3px 9px; font-size: 12px; border-radius: 6px; }}

    /* Listes et tableaux */
    QListWidget, QTableWidget {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 10px; outline: 0; }}
    QListWidget::item {{ border-bottom: 1px solid {LINE}; }}
    QListWidget::item:selected {{ background: {SURFACE2}; border-left: 3px solid {a}; }}
    QListWidget#plain::item {{ padding: 8px 10px; }}
    QTreeWidget#layers {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 10px; outline: 0; padding: 4px 0; }}
    QTreeWidget#layers::item {{ border-bottom: 1px solid {LINE}; }}
    QTreeWidget#layers::item:hover {{ background: {SURFACE2}; }}
    QTreeWidget#layers::item:selected {{ background: {SURFACE2}; border-left: 3px solid {a}; }}
    QTreeWidget#layers::branch {{ background: transparent; border-bottom: 1px solid {LINE}; }}
    QTreeWidget#layers::branch:selected {{ background: {SURFACE2}; }}
    QTreeWidget#layers::branch:has-children:closed {{ image: url("{RES}/branch-closed.svg"); }}
    QTreeWidget#layers::branch:has-children:open {{ image: url("{RES}/branch-open.svg"); }}
    QTableWidget {{ gridline-color: {LINE}; }}
    QTableWidget::item:selected {{ background: {SURFACE2}; color: {TEXT}; }}
    QHeaderView::section {{ background: {SURFACE}; color: {MUTED}; border: 0; border-bottom: 1px solid {LINE};
                            padding: 6px; font-family: "{mono}"; font-size: 11px; }}
    QTableCornerButton::section {{ background: {SURFACE}; border: 0; }}
    QCheckBox {{ spacing: 8px; }}
    QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px; border: 1px solid {MUTED}; background: {SURFACE2}; }}
    QCheckBox::indicator:checked {{ background: {a}; border-color: {a}; image: url("{RES}/check.svg"); }}
    QTableWidget::indicator, QListWidget::indicator {{ width: 15px; height: 15px; border-radius: 4px; border: 1px solid {MUTED}; background: {SURFACE2}; }}
    QTableWidget::indicator:checked, QListWidget::indicator:checked {{ background: {a}; border-color: {a}; image: url("{RES}/check.svg"); }}
    QWidget:item:selected {{ background: {SURFACE2}; color: {TEXT}; }}

    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: {LINE}; border-radius: 4px; min-height: 30px; }}
    QScrollBar::handle:vertical:hover {{ background: {FAINT}; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
    QScrollBar:horizontal {{ height: 0; }}

    QPlainTextEdit#log {{ font-family: "{mono}"; font-size: 11px; color: {MUTED}; background: {BG}; }}
    """
