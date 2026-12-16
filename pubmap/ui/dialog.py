"""PubMap main window: the five-step workshop."""
import json
import os
import tempfile

from qgis.core import QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsLayerTree, QgsProject
from qgis.PyQt.QtCore import QSize, Qt, QTimer, QUrl
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPlainTextEdit,
    QTreeWidget, QTreeWidgetItem,
    QPushButton, QScrollArea, QSlider, QSpinBox, QStackedWidget, QTableWidget, QTableWidgetItem, QVBoxLayout,
    QWidget,
)

from ..core import builder, config, diagrams, exporter, raster, symbology
from ..core.exporter import valid_bounds
from ..core import basemaps as basemaps_mod
from ..core.basemaps import BASEMAPS
from ..core.config import FONTS, GEOCODERS, LAYOUTS, MOBILE, PRESETS, SHADOWS, STORY_MODES, TOGGLES
from . import theme
from .. import i18n
from ..i18n import pl, tr
from .prefs import PrefsPopup, ui_prefs
from .widgets import (
    ColorSwatch, ElidedLabel, LogoMark, Mockup, PageHeader, Segmented, StepButton, Tile, Toggle, card, label, row, rule,
    section,
)

WGS84 = QgsCoordinateReferenceSystem("EPSG:4326")
RES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "resources")
TOOLS = [("search", tr("Recherche dans les données")), ("fullscreen", tr("Plein écran")), ("home", tr("Bouton « vue initiale »")),
         ("geolocate", tr("Ma position (GPS)")), ("scale", tr("Barre d'échelle")), ("compass", tr("Rotation et boussole")),
         ("hover", tr("Nom de l'entité au survol")), ("cooperative", tr("Ctrl + molette (carte intégrée)"))]
# Advanced tools: one switch enables them all, and the site can fold them behind a button
ADV_TOOLS = [("measure", tr("Mesure des distances et surfaces")), ("table", tr("Table attributaire (filtre, tri, CSV)")),
         ("share", tr("Partage de la vue et code d'intégration")), ("png", tr("Enregistrer la carte en image (PNG)")),
         ("print", tr("Impression")), ("coords", tr("Coordonnées sous la souris")),
         ("bookmarks", tr("Signets du projet QGIS")), ("minimap", tr("Mini-carte de situation")),
         ("globe", tr("Globe aux petites échelles"))]
GLYPH = {"point": "●", "line": "╱", "polygon": "■", "raster": "▦"}
STEPS = [("01", tr("Couches"), tr("données, styles, fenêtres")), ("02", tr("Style"), tr("thème, mise en page, typo")),
         ("03", tr("Récit"), tr("titre, chiffres, chapitres")), ("04", tr("Fond"), tr("fond, territoire, vue")),
         ("05", tr("Publier"), tr("aperçu, export, en ligne"))]
Horizontal = Qt.Orientation.Horizontal
Checked, Unchecked = Qt.CheckState.Checked, Qt.CheckState.Unchecked
ItemEditable = Qt.ItemFlag.ItemIsEditable


MANY = 100000  # features: above this number, the layer row shows the count instead of the kind of style
HEAVY = 25 * 1048576  # estimated bytes above which the export asks for a confirmation


def symbol_pixmap(layer, size=20):
    """Preview of the layer's first QGIS symbol (as in the Layers panel)."""
    try:
        from qgis.core import QgsRenderContext, QgsSymbolLayerUtils
        r = layer.renderer()
        syms = r.symbols(QgsRenderContext()) if r else []
        if not syms:
            return None
        return QgsSymbolLayerUtils.symbolPreviewPixmap(syms[-1] if len(syms) > 1 else syms[0], QSize(size, size))
    except Exception:  # noqa: BLE001 — the icon is decorative
        return None


def vbox(*items, spacing=10, margins=(0, 0, 0, 0)):
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(*margins)
    lay.setSpacing(spacing)
    for it in items:
        if isinstance(it, int):
            lay.addSpacing(it)
        elif it is None:
            lay.addStretch(1)
        else:
            lay.addWidget(it)
    return w


def form(pairs):
    g = QGridLayout()
    g.setHorizontalSpacing(14)
    g.setVerticalSpacing(10)
    for i, (text, w) in enumerate(pairs):
        lab = label(text, "muted")
        g.addWidget(lab, i, 0, Qt.AlignmentFlag.AlignVCenter)
        if isinstance(w, Toggle):  # a switch stays close to its label
            g.addWidget(w, i, 1, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        else:
            g.addWidget(w, i, 1)
    g.setColumnStretch(1, 1)
    g.setColumnMinimumWidth(0, 232)  # every form aligned on the same column
    wrap = QWidget()
    wrap.setLayout(g)
    return wrap


def scroll(widget):
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.Shape.NoFrame)
    widget.setObjectName("page")
    sa.setWidget(widget)
    return sa


class PubMapDialog(QDialog):
    def __init__(self, iface=None, server=None, parent=None):
        super().__init__(parent)
        self.iface, self.server = iface, server
        self.setObjectName("PubMap")
        self.setWindowTitle(tr("PubMap — atelier de cartes web"))
        self.resize(1200, 780)
        self.setMinimumSize(QSize(980, 640))
        theme.register_fonts()
        theme.set_palette(ui_prefs()["palette"])
        self.project = QgsProject.instance()
        self.cfg = config.load(self.project)
        self.sync_layers()
        self._loading = False
        self.current_layer = None
        self.current_group = None
        self.current_chapter = -1
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(300)
        self._save_timer.timeout.connect(lambda: config.save(self.cfg, self.project))

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self.build_header())
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self.build_steps())
        self.stack = QStackedWidget()
        self.build_pages()
        body.addWidget(self.stack, 1)
        root.addLayout(body, 1)
        self.step_buttons[0].setChecked(True)
        self.apply_style()
        self.refresh_header()

    # ------------------------------------------------------------------ state
    def vector_layers(self):
        out = []
        for node in self.project.layerTreeRoot().findLayers():
            lyr = node.layer()
            if lyr is not None and lyr.type() == 0 and lyr.isSpatial():
                out.append(lyr)
        return out

    def map_layers(self):
        """Layers PubMap can publish: vector layers and raster layers (files, WMS, WMTS, XYZ), top to bottom."""
        return [n.layer() for n in self.project.layerTreeRoot().findLayers() if n.layer() is not None and
                (raster.is_raster(n.layer()) or n.layer().type() == 0 and n.layer().isSpatial())]

    def sync_layers(self):
        for lyr in self.map_layers():
            if lyr.id() not in self.cfg["layers"]:
                self.cfg["layers"][lyr.id()] = config.defaults_for(lyr)

    def changed(self, restyle=False):
        if self._loading:
            return
        self._save_timer.start()
        self.refresh_header()
        if hasattr(self, "mockup"):
            self.mockup.update_cfg(self.cfg)
        if restyle:
            self.apply_style()

    def showEvent(self, ev):
        super().showEvent(ev)
        # QGIS interface themes re-polish widgets when they are shown:
        # the style sheet is applied again right after, so that it keeps the upper hand.
        QTimer.singleShot(0, self.apply_style)

    def ui_accent(self):
        """Workshop colour: the one chosen in the preferences, or the map accent."""
        p = ui_prefs()
        return p["accent"] if p["accent_mode"] == "couleur" else self.cfg["theme"]["accent"]

    def apply_style(self):
        acc = self.ui_accent()
        theme.ACCENT = acc
        qss = theme.stylesheet(acc)
        self.setStyleSheet(qss)
        # QGIS interface themes (global style sheet) win inside scroll areas:
        # the style sheet is also set on the page stack.
        if hasattr(self, "stack"):
            self.stack.setStyleSheet(qss)
        if hasattr(self, "wordmark"):
            self.wordmark.setText('Pub<span style="color:%s">Map</span>' % theme.ui_accent(theme.SIGNATURE))
        for t in self.findChildren(Toggle):
            t.accent = acc
            t.update()
        for w in self.findChildren(QWidget):
            if w.__class__.__name__ in ("Mockup", "LogoMark"):
                w.update()

    def open_prefs(self):
        pop = PrefsPopup(self)
        pop.changed.connect(self.prefs_changed)
        pop.adjustSize()
        b = self.b_prefs
        pos = b.mapToGlobal(b.rect().bottomRight())
        pop.move(pos.x() - pop.width(), pos.y() + 8)
        pop.show()

    def prefs_changed(self, what):
        if what != "lang":
            self.apply_style()
            return
        # The language is read when modules are imported: reload the plugin and reopen the workshop.
        pkg = __name__.split(".")[0]
        try:
            import qgis.utils as qu
            if pkg not in qu.plugins:
                raise KeyError(pkg)
        except Exception:  # outside QGIS (tests): the language applies at the next opening
            i18n.LANG = i18n.current_lang()
            return
        config.save(self.cfg, self.project)

        def relaunch():
            qu.reloadPlugin(pkg)
            if qu.plugins.get(pkg) is not None:
                qu.plugins[pkg].open()
        QTimer.singleShot(0, relaunch)

    def enabled_layers(self):
        return [lyr for lyr in self.map_layers() if self.cfg["layers"].get(lyr.id(), {}).get("enabled")]

    def canvas_bounds(self):
        if not self.iface:
            return None
        c = self.iface.mapCanvas()
        try:
            ct = QgsCoordinateTransform(c.mapSettings().destinationCrs(), WGS84, self.project)
            b = valid_bounds(ct.transformBoundingBox(c.extent()))
        except Exception:  # extent that cannot be reprojected (canvas zoomed far out)
            return None
        return [round(v, 5) for v in b] if b else None

    # ------------------------------------------------------------------ header and steps
    def build_header(self):
        h = QFrame()
        h.setObjectName("header")
        h.setFixedHeight(72)
        lay = QHBoxLayout(h)
        lay.setContentsMargins(0, 0, 22, 0)
        lay.setSpacing(12)
        # Brand: as wide as the step column, logo and name centred together
        brand = QFrame()
        brand.setObjectName("brand")
        brand.setFixedWidth(232)
        bl = QHBoxLayout(brand)
        bl.setContentsMargins(16, 0, 10, 0)
        bl.setSpacing(10)
        bl.addWidget(LogoMark(os.path.join(RES, "logo.png"), 52), 0, Qt.AlignmentFlag.AlignVCenter)
        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(1)
        col.addStretch(1)
        self.wordmark = label("", "logo")
        self.wordmark.setTextFormat(Qt.TextFormat.RichText)
        col.addWidget(self.wordmark)
        col.addWidget(label(tr("QGIS → site web"), "tagline"))
        col.addStretch(1)
        bl.addLayout(col, 1)
        lay.addWidget(brand)
        lay.addSpacing(14)
        self.chip_layers, self.chip_story, self.chip_base = label("", "chip"), label("", "chip"), label("", "chip")
        for c in (self.chip_layers, self.chip_story, self.chip_base):
            lay.addWidget(c, 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addStretch(1)
        self.b_prefs = QPushButton("⚙")
        self.b_prefs.setObjectName("icon")
        self.b_prefs.setToolTip(tr("Préférences : langue, couleur et thème de l'atelier"))
        self.b_prefs.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_prefs.clicked.connect(self.open_prefs)
        lay.addWidget(self.b_prefs, 0, Qt.AlignmentFlag.AlignVCenter)
        self.b_config = QPushButton(tr("Configuration") + "  ▾")
        self.b_config.setObjectName("ghost")
        self.b_config.setToolTip(tr("Enregistrer les réglages dans un fichier, ou reprendre ceux d'un fichier"))
        menu = QMenu(self.b_config)
        menu.addAction(tr("Enregistrer la configuration…"), self.save_config_file)
        menu.addAction(tr("Charger une configuration…"), self.load_config_file)
        self.b_config.setMenu(menu)
        lay.addWidget(self.b_config)
        b_prev = QPushButton(tr("Aperçu"))
        b_prev.setObjectName("ghost")
        b_prev.clicked.connect(lambda: self.export(preview=True))
        b_exp = QPushButton(tr("Exporter  →"))
        b_exp.setObjectName("primary")
        b_exp.clicked.connect(lambda: self.export(preview=False))
        lay.addWidget(b_prev)
        lay.addWidget(b_exp)
        return h

    # ------------------------------------------------------------------ configuration files
    def _config_dir(self):
        return self.cfg["publish"].get("folder") or os.path.dirname(self.project.fileName()) or os.path.expanduser("~")

    def save_config_file(self):
        name = "pubmap-%s.json" % (self.cfg["publish"].get("name") or "configuration")
        path, _ = QFileDialog.getSaveFileName(self, tr("Enregistrer la configuration"), os.path.join(self._config_dir(), name),
                                              tr("Configuration PubMap (*.json)"))
        if not path:
            return
        if not path.lower().endswith(".json"):
            path += ".json"
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(config.export_config(self.cfg, self.project), f, ensure_ascii=False, indent=1)
        except OSError as e:
            QMessageBox.critical(self, "PubMap", tr("Enregistrement impossible :\n%s") % e)
            return
        QMessageBox.information(self, "PubMap", tr("Configuration enregistrée :\n%s") % path)

    def load_config_file(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("Charger une configuration"), self._config_dir(), tr("Configuration PubMap (*.json)"))
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                cfg, found, missing = config.import_config(json.load(f), self.cfg, self.project)
        except (OSError, ValueError) as e:
            QMessageBox.critical(self, "PubMap", tr("Chargement impossible :\n%s") % e)
            return
        msg = tr("Remplacer les réglages actuels de ce projet par ceux du fichier ?") + "\n\n" + tr("%d couche%s reconnue%s.") % (found, pl(found), pl(found))
        if missing:
            msg += "\n" + tr("Absentes de ce projet : %s.") % ", ".join(missing[:8])
        if (cfg["advanced"].get("html") or cfg["advanced"].get("css") or "").strip():
            msg += "\n\n⚠ " + tr("Ce fichier contient du code CSS ou HTML libre, qui sera ajouté au site. N'accepte que si tu sais d'où il vient.")
        if QMessageBox.question(self, "PubMap", msg) == QMessageBox.StandardButton.Yes:
            self.use_config(cfg)

    def use_config(self, cfg):
        """Replaces the settings and rebuilds the five steps."""
        self._save_timer.stop()
        step = self.stack.currentIndex()
        self.cfg = cfg
        self.sync_layers()
        self.current_layer = self.current_group = None
        self.current_chapter = -1
        while self.stack.count():
            w = self.stack.widget(0)
            self.stack.removeWidget(w)
            w.deleteLater()
        self.build_pages()
        config.save(self.cfg, self.project)
        self.apply_style()
        self.refresh_header()
        self.go(max(0, step))

    def build_pages(self):
        for build in (self.page_layers, self.page_style, self.page_story, self.page_basemap, self.page_publish):
            self.stack.addWidget(scroll(build()))

    def refresh_header(self):
        n = len(self.enabled_layers())
        self.chip_layers.setText(tr("%d couche%s") % (n, pl(n)))
        ch = len(self.cfg["story"]["chapters"])
        self.chip_story.setText(tr("%d chapitre%s") % (ch, pl(ch)))
        nb = len(basemaps_mod.choices(self.cfg["basemap"]))
        self.chip_base.setText(tr("fond · ") + tr(BASEMAPS.get(self.cfg["basemap"]["id"], (tr("Fond personnalisé"),))[0]) + (" + %d" % (nb - 1) if nb > 1 else ""))
        for c in (self.chip_layers, self.chip_story, self.chip_base):
            c.setMinimumWidth(c.fontMetrics().horizontalAdvance(c.text()) + 30)

    def build_steps(self):
        side = QFrame()
        side.setObjectName("steps")
        side.setFixedWidth(232)
        lay = QVBoxLayout(side)
        lay.setContentsMargins(0, 18, 0, 16)
        lay.setSpacing(2)
        self.step_buttons = []
        for i, (num, name, hint) in enumerate(STEPS):
            b = StepButton(num, name, hint)
            b.clicked.connect(lambda _=False, k=i: self.go(k))
            lay.addWidget(b)
            self.step_buttons.append(b)
        lay.addStretch(1)
        foot = label("PubMap %s · MapLibre GL JS 6.21" % builder.VERSION, "sideFoot")
        foot.setAlignment(Qt.AlignmentFlag.AlignHCenter)  # centred in the step column
        lay.addWidget(foot)
        return side

    def go(self, k):
        for i, b in enumerate(self.step_buttons):
            b.setChecked(i == k)
        self.stack.setCurrentIndex(k)
        if k == 2:
            self.refresh_chapter_layers()
        if k == 3:
            self.refresh_territory_combo()

    def page_frame(self, kicker, title, lead):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(36, 28, 36, 36)
        lay.setSpacing(14)
        lay.addWidget(PageHeader(kicker, title, lead))
        return w, lay

    # ------------------------------------------------------------------ 01 Layers
    def page_layers(self):
        w, lay = self.page_frame(tr("01 · COUCHES"), tr("Ce que montre la carte"),
                                 tr("Active les couches à publier. Leur style QGIS est traduit en MapLibre ; "
                                 "choisis les champs des fenêtres d'information et le comportement de chaque couche."))
        split = QHBoxLayout()
        split.setSpacing(22)
        self.layer_tree = QTreeWidget()
        self.layer_tree.setObjectName("layers")
        self.layer_tree.setHeaderHidden(True)
        self.layer_tree.setColumnCount(1)
        self.layer_tree.setIndentation(18)
        self.layer_tree.setMinimumWidth(370)
        self.layer_tree.setMaximumWidth(450)
        self.layer_tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.layer_tree.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.layer_tree.itemSelectionChanged.connect(self.on_layer_selection)
        bulk = row(self._mini(tr("Tout activer"), lambda: self.enable_many(self.all_layer_ids(), True)),
                   self._mini(tr("Tout désactiver"), lambda: self.enable_many(self.all_layer_ids(), False)),
                   self._mini(tr("Comme dans QGIS"), self.enable_like_qgis), spacing=6)
        self.t_folders = Toggle(self.cfg["layout"].get("folders", True), self.cfg["theme"]["accent"])
        self.t_folders.toggled.connect(lambda v: self.set_layout("folders", v))
        folders = row(self.t_folders, label(tr("Garder les dossiers QGIS dans le site"), "muted"), spacing=10)
        self.s_stacked = Segmented(config.STACKED, self.cfg["layout"].get("stacked", "auto"))
        self.s_stacked.changed.connect(lambda v: self.set_layout("stacked", v))
        stacked = vbox(row(label(tr("Cartes superposées"), "muted"), self.s_stacked, spacing=10), label(
            tr("Automatique : les cartes qui se cachent l'une l'autre (mêmes zones, couleurs opaques) s'affichent une à la fois."), "hint", wrap=True), spacing=4)
        left = vbox(section(tr("Couches du projet")), bulk, self.layer_tree, folders, stacked, label(
            tr("Ctrl + clic ou Maj + clic : sélection multiple. Un dossier se règle d'un bloc.\n"
            "Ordre et dossiers : ceux du panneau Couches de QGIS."), "hint", wrap=True), spacing=8)
        left.setMaximumWidth(450)
        split.addWidget(left)

        # Details
        self.l_name = QLineEdit()
        self.l_name.textEdited.connect(lambda t: self.set_layer("name", t))
        self.l_mode = Segmented([("qgis", tr("Style QGIS")), ("proportional", tr("Cercles proportionnels"))])
        self.l_mode.changed.connect(self.set_mode)
        self.l_report = label("", "hint", wrap=True)
        self.p_field = QComboBox()
        self.p_field.currentTextChanged.connect(lambda t: self.set_prop("field", t or None))
        self.p_rmax = QSpinBox()
        self.p_rmax.setRange(6, 80)
        self.p_rmax.setSuffix(" px")
        self.p_rmax.valueChanged.connect(lambda v: self.set_prop("rmax", v))
        self.p_color = ColorSwatch()
        self.p_color.colorChanged.connect(lambda c: self.set_prop("color", c))
        self.prop_box = vbox(form([(tr("Champ (stock)"), self.p_field), (tr("Rayon maximal"), self.p_rmax), (tr("Couleur"), self.p_color)]),
                             label(tr("Surface du cercle proportionnelle à la valeur. Les polygones sont convertis en "
                                   "points intérieurs."), "hint", wrap=True))
        self.pop_title = QComboBox()
        self.pop_title.currentIndexChanged.connect(self.set_popup_title)
        self.pop_table = QTableWidget(0, 4)
        self.pop_table.setHorizontalHeaderLabels(["", tr("CHAMP"), tr("LIBELLÉ AFFICHÉ"), tr("FILTRE")])
        self.pop_table.verticalHeader().setVisible(False)
        self.pop_table.verticalHeader().setDefaultSectionSize(30)
        self.pop_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.pop_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.pop_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.pop_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.pop_table.itemChanged.connect(self.popup_item_changed)
        pop_bulk = row(self._mini(tr("Tous les champs"), lambda: self.popup_current(True)),
                       self._mini(tr("Aucun champ"), lambda: self.popup_current(False)), spacing=6)
        self.l_label = QComboBox()
        self.l_label.currentIndexChanged.connect(self.set_label_field)
        self.t_visible, self.t_toggle, self.t_legend, self.t_download = Toggle(), Toggle(), Toggle(), Toggle()
        self.t_visible.toggled.connect(lambda v: self.set_layer("visible", v))
        self.t_toggle.toggled.connect(lambda v: self.set_layer("toggle", v))
        self.t_legend.toggled.connect(lambda v: self.set_layer("legend", v))
        self.t_download.toggled.connect(lambda v: self.set_layer("download", v))
        self.t_diagrams = Toggle()
        self.t_diagrams.toggled.connect(self.set_diagrams)
        self.diag_box = vbox(form([(tr("Diagrammes de QGIS"), self.t_diagrams)]), spacing=4)
        self.t_cluster = Toggle()
        self.t_cluster.toggled.connect(lambda v: self.set_cluster("on", v))
        self.k_radius = QSpinBox()
        self.k_radius.setRange(10, 120)
        self.k_radius.setSuffix(" px")
        self.k_radius.valueChanged.connect(lambda v: self.set_cluster("radius", v))
        self.k_color = ColorSwatch()
        self.k_color.colorChanged.connect(lambda c: self.set_cluster("color", c))
        self.k_more = form([(tr("Distance de regroupement"), row(self.k_radius)), (tr("Couleur des groupes"), row(self.k_color))])
        self.cluster_box = vbox(form([(tr("Regrouper les points proches"), self.t_cluster)]), self.k_more, spacing=8)
        self.l_simplify = QSpinBox()
        self.l_simplify.setRange(0, 200)
        self.l_simplify.setSuffix(" m")
        self.l_simplify.valueChanged.connect(lambda v: self.set_layer("simplify", v))
        self.l_opacity = QSlider(Horizontal)
        self.l_opacity.setRange(0, 100)
        self.l_opacity_lab = label("", "muted")
        self.l_opacity_lab.setFixedWidth(42)
        self.l_opacity.valueChanged.connect(lambda v: (self.l_opacity_lab.setText("%d %%" % v), self.set_layer("opacity", v)))
        self.l_zmin, self.l_zmax = QDoubleSpinBox(), QDoubleSpinBox()
        for sp, key in ((self.l_zmin, "minzoom"), (self.l_zmax, "maxzoom")):
            sp.setRange(-1, 24)
            sp.setDecimals(1)
            sp.setSingleStep(0.5)
            sp.setSpecialValueText(tr("comme QGIS"))
            sp.setMinimumWidth(120)
            sp.valueChanged.connect(lambda v, k=key: self.set_layer(k, None if v < 0 else v))
        self.l_zoom_hint = label("", "hint", wrap=True)

        self.detail = vbox(
            section(tr("Identité")), form([(tr("Nom affiché"), self.l_name)]),
            section(tr("Rendu")), self.l_mode, self.l_report, self.prop_box, self.diag_box, self.cluster_box,
            section(tr("Fenêtre d'information")), form([(tr("Titre"), self.pop_title)]), pop_bulk, self.pop_table,
            label(tr("Colonne « Filtre » : le site propose au visiteur de filtrer la couche sur ce champ (valeurs à cocher, "
                     "nombres ou dates entre deux bornes, texte)."), "hint", wrap=True),
            section(tr("Affichage")),
            form([(tr("Visible à l'ouverture"), self.t_visible), (tr("Dans la liste des couches"), self.t_toggle),
                  (tr("Dans la légende"), self.t_legend), (tr("Étiquettes"), self.l_label),
                  (tr("Opacité"), row(self.l_opacity, self.l_opacity_lab, stretch=False)),
                  (tr("Visible à partir du zoom"), self.l_zmin), (tr("Jusqu'au zoom"), self.l_zmax)]),
            self.l_zoom_hint,
            section(tr("Données")),
            form([(tr("Simplification"), self.l_simplify), (tr("Téléchargeable (GeoJSON)"), self.t_download)]),
            None, spacing=10)
        self.detail_empty = label(tr("Sélectionne une couche ou un dossier à gauche."), "hint")
        right = QStackedWidget()
        right.addWidget(self.detail_empty)
        right.addWidget(self.detail)
        right.addWidget(self.build_multi())
        right.addWidget(self.build_raster())
        self.detail_stack = right
        split.addWidget(right, 1)
        lay.addLayout(split, 1)
        self.fill_layer_list()
        return w

    def build_multi(self):
        """Settings of a group, or applied at once to every selected layer."""
        self.multi_kicker = section(tr("Sélection multiple"))
        self.multi_title = label("", "pageTitle")
        self.multi_sub = label("", "hint", wrap=True)

        def yes_no(key):
            return row(self._mini(tr("Oui"), lambda: self.set_many(key, True)), self._mini(tr("Non"), lambda: self.set_many(key, False)), spacing=6)
        self.g_name = QLineEdit()
        self.g_name.textEdited.connect(lambda t: self.set_group("name", t))
        self.g_visible, self.g_exclusive, self.g_collapsed = Toggle(), Toggle(), Toggle()
        self.g_visible.toggled.connect(lambda v: self.set_group("visible", v))
        self.g_exclusive.toggled.connect(lambda v: self.set_group("exclusive", v))
        self.g_collapsed.toggled.connect(lambda v: self.set_group("collapsed", v))
        self.group_box = vbox(
            section(tr("Dossier dans le site")),
            form([(tr("Nom affiché"), self.g_name), (tr("Coché à l'ouverture"), self.g_visible),
                  (tr("Un seul élément à la fois"), self.g_exclusive), (tr("Replié à l'ouverture"), self.g_collapsed)]),
            label(tr("« Un seul élément à la fois » : cocher une couche du dossier décoche les autres, comme un dossier "
                  "exclusif dans QGIS. Pratique pour comparer des cartes (avant / après, carte 1 à 4…)."), "hint", wrap=True),
            spacing=10)
        self.m_simplify = QSpinBox()
        self.m_simplify.setRange(0, 200)
        self.m_simplify.setSuffix(" m")
        apply_simp = self._mini(tr("Appliquer"), lambda: self.set_many("simplify", self.m_simplify.value()))
        self.m_opacity = QSpinBox()
        self.m_opacity.setRange(0, 100)
        self.m_opacity.setValue(100)
        self.m_opacity.setSuffix(" %")
        apply_op = self._mini(tr("Appliquer"), lambda: self.set_many("opacity", self.m_opacity.value()))
        return vbox(
            self.multi_kicker, self.multi_title, self.multi_sub, self.group_box,
            section(tr("Publication")),
            row(self._mini(tr("Activer les couches"), lambda: self.enable_many(self.selected_ids(), True)),
                self._mini(tr("Désactiver les couches"), lambda: self.enable_many(self.selected_ids(), False)), spacing=6),
            section(tr("Affichage des couches")),
            form([(tr("Visible à l'ouverture"), yes_no("visible")), (tr("Dans la liste des couches"), yes_no("toggle")),
                  (tr("Dans la légende"), yes_no("legend")), (tr("Opacité"), row(self.m_opacity, apply_op, spacing=6)),
                  (tr("Simplification"), row(self.m_simplify, apply_simp, spacing=6)),
                  (tr("Téléchargeables"), yes_no("download"))]),
            section(tr("Fenêtres d'information")),
            row(self._mini(tr("Afficher tous les champs"), lambda: self.popup_many(True)),
                self._mini(tr("N'afficher aucun champ"), lambda: self.popup_many(False)), spacing=6),
            None, spacing=10)

    # --- tree of layers and groups
    def all_layer_ids(self):
        return [lyr.id() for lyr in self.map_layers()]

    def _key(self, item):
        kind, _, key = (item.data(0, Qt.ItemDataRole.UserRole) or "|").partition("|")
        return kind, key

    def selected_ids(self):
        out = []
        for it in self.layer_tree.selectedItems():
            kind, key = self._key(it)
            out += [key] if kind == "L" else self.group_layers.get(key, [])
        return list(dict.fromkeys(out))

    def enable_many(self, lids, on):
        for lid in lids:
            self.cfg["layers"][lid]["enabled"] = on
            tog = self.layer_toggles.get(lid)
            if tog is not None:
                tog.blockSignals(True)
                tog.setChecked(on)
                tog.blockSignals(False)
                tog.update()
        self.refresh_groups()
        if self.detail_stack.currentIndex() == 2:
            sel = self.selected_ids()
            n_on = sum(1 for x in sel if self.cfg["layers"][x].get("enabled"))
            self.multi_sub.setText(tr("%d couche%s dont %d publiée%s.") % (len(sel), pl(len(sel)), n_on, pl(n_on)))
        self.changed()

    def enable_like_qgis(self):
        root = self.project.layerTreeRoot()
        on = [lyr.id() for lyr in self.map_layers() if (lambda n: bool(n and n.isVisible()))(root.findLayer(lyr.id()))]
        self.enable_many([x for x in self.all_layer_ids() if x not in on], False)
        self.enable_many(on, True)

    def set_many(self, key, value):
        lids = self.selected_ids()
        for lid in lids:
            self.cfg["layers"][lid][key] = value
        self.changed()
        names = {"visible": tr("visible à l'ouverture"), "toggle": tr("liste des couches"), "legend": tr("légende"),
                 "simplify": "simplification", "opacity": tr("opacité"), "download": tr("téléchargeable")}
        val = "oui" if value is True else "non" if value is False else ("%s %%" % value if key == "opacity" else "%s m" % value)
        self.multi_sub.setText(tr("✓ « %s : %s » appliqué à %d couche%s.") % (names.get(key, key), val, len(lids), pl(len(lids))))

    def popup_many(self, show):
        lids = self.selected_ids()
        for lid in lids:
            for p in self.cfg["layers"][lid]["popup"]["fields"]:
                p["show"] = show
        self.changed()
        msg = tr("✓ Fenêtres d'information : tous les champs pour %d couche%s.") if show else \
            tr("✓ Fenêtres d'information : aucun champ pour %d couche%s.")
        self.multi_sub.setText(msg % (len(lids), pl(len(lids))))

    def popup_current(self, show):
        if not self.lc():
            return
        for p in self.lc()["popup"]["fields"]:
            p["show"] = show
        self._loading = True
        for r in range(self.pop_table.rowCount()):
            self.pop_table.item(r, 0).setCheckState(Checked if show else Unchecked)
        self._loading = False
        self.changed()

    def on_layer_selection(self):
        items = self.layer_tree.selectedItems()
        self.current_group = None
        if not items:
            self.detail_stack.setCurrentIndex(0)
            return
        kind, key = self._key(items[0])
        if len(items) == 1 and kind == "L":
            self.select_layer(key)
            return
        self.current_layer = None
        lids = self.selected_ids()
        n_on = sum(1 for x in lids if self.cfg["layers"][x].get("enabled"))
        if len(items) == 1 and kind == "G":
            self.current_group = key
            g = self.group_cfg(key)
            self.multi_kicker.setText(tr("DOSSIER"))
            self.multi_title.setText(g.get("name") or key.split(" / ")[-1])
            self._loading = True
            self.g_name.setText(g.get("name") or "")
            self.g_visible.setChecked(g.get("visible", True))
            self.g_exclusive.setChecked(g.get("exclusive", False))
            self.g_collapsed.setChecked(g.get("collapsed", False))
            self._loading = False
        else:
            self.multi_kicker.setText(tr("SÉLECTION MULTIPLE"))
            self.multi_title.setText(tr("%d couches sélectionnées") % len(lids))
        self.multi_sub.setText(tr("%d couche%s dont %d publiée%s. Les réglages ci-dessous s'appliquent à toutes.") % (
            len(lids), pl(len(lids)), n_on, pl(n_on)))
        self.group_box.setVisible(self.current_group is not None)
        self.detail_stack.setCurrentIndex(2)

    def group_cfg(self, path):
        return self.cfg.setdefault("groups", {}).setdefault(path, {"name": path.split(" / ")[-1]})

    def set_group(self, key, value):
        if self._loading or not self.current_group:
            return
        self.group_cfg(self.current_group)[key] = value
        if key == "name":
            self.multi_title.setText(value or self.current_group.split(" / ")[-1])
        self.refresh_groups()
        self.changed()

    def _folder_pixmap(self):
        from qgis.PyQt.QtGui import QColor, QPainter, QPixmap
        pm = QPixmap(40, 40)
        pm.fill(QColor(0, 0, 0, 0))
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.MUTED))
        p.drawRoundedRect(4, 8, 16, 8, 3, 3)
        p.setBrush(QColor(theme.TEXT).darker(115))
        p.drawRoundedRect(4, 12, 32, 22, 4, 4)
        p.end()
        pm.setDevicePixelRatio(2)
        return pm

    def _row_widget(self, toggle, glyph, title, meta, height):
        roww = QWidget()
        h = QHBoxLayout(roww)
        h.setContentsMargins(10, 0, 12, 0)
        h.setSpacing(10)
        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(2)
        col.addStretch(1)
        col.addWidget(title)
        col.addWidget(meta)
        col.addStretch(1)
        h.addWidget(toggle)
        h.addWidget(glyph)
        h.addLayout(col, 1)
        roww.setFixedHeight(height)
        return roww

    def fill_layer_list(self):
        T = self.layer_tree
        T.clear()
        self.layer_toggles, self.layer_items, self.group_items, self.group_layers = {}, {}, {}, {}
        vec = {lyr.id(): lyr for lyr in self.map_layers()}
        accent = self.cfg["theme"]["accent"]
        folder_pm = self._folder_pixmap()

        def attach(item, parent):
            if parent is None:
                T.addTopLevelItem(item)
            else:
                parent.addChild(item)

        def walk(node, parent):
            lids = []
            for ch in node.children():
                if QgsLayerTree.isGroup(ch):
                    path = config.group_path(ch)
                    it = QTreeWidgetItem()
                    it.setData(0, Qt.ItemDataRole.UserRole, "G|" + path)
                    attach(it, parent)
                    sub = walk(ch, it)
                    if not sub:
                        (parent.removeChild(it) if parent is not None else T.takeTopLevelItem(T.indexOfTopLevelItem(it)))
                        continue
                    lids += sub
                    self.group_layers[path] = sub
                    if path not in self.cfg.setdefault("groups", {}):
                        self.cfg["groups"][path] = config.group_defaults(ch)
                    tog = Toggle(False, accent)
                    tog.toggled.connect(lambda v, p=path: self.enable_many(self.group_layers[p], v))
                    glyph = QLabel()
                    glyph.setFixedSize(20, 20)
                    glyph.setPixmap(folder_pm)
                    name = ElidedLabel(ch.name())
                    name.setStyleSheet("font-weight:700;")
                    meta = label("", "hint")
                    it.setSizeHint(0, QSize(300, 50))
                    T.setItemWidget(it, 0, self._row_widget(tog, glyph, name, meta, 50))
                    it.setExpanded(ch.isExpanded())
                    self.group_items[path] = (it, tog, meta)
                elif QgsLayerTree.isLayer(ch) and ch.layerId() in vec:
                    lyr = vec[ch.layerId()]
                    lids.append(lyr.id())
                    it = QTreeWidgetItem()
                    it.setData(0, Qt.ItemDataRole.UserRole, "L|" + lyr.id())
                    attach(it, parent)
                    lc = self.cfg["layers"][lyr.id()]
                    img = raster.is_raster(lyr)
                    kind = "raster" if img else symbology.geom_kind(lyr)
                    res = symbology.translate(lyr, lyr.name()) if not img and lc.get("mode") != "proportional" else None
                    rtype = {"wms": "WMS", "wmts": "WMTS", "xyz": "XYZ"}.get(raster.service(lyr), tr("fichier")) if img else (lyr.renderer().type() if lyr.renderer() else "?").replace("singleSymbol", tr("unique")) \
                        .replace("pointCluster", tr("points regroupés")).replace("pointDisplacement", tr("points regroupés")).replace("categorizedSymbol", tr("catégorisé")).replace("graduatedSymbol", tr("gradué")) \
                        .replace("RuleRenderer", tr("règles")).replace("nullSymbol", tr("sans symbole")).replace("embeddedSymbol", tr("style du fichier"))
                    status = "⚠ %d" % len(res["warnings"]) if res and res["warnings"] else "✓"
                    if not lyr.isValid():
                        rtype, status = "⚠", tr("source introuvable")
                    elif not img and lyr.featureCount() == 0:
                        rtype, status = "⚠", tr("couche vide")
                    elif not img and lyr.featureCount() > MANY:
                        rtype, status = "⚠", tr("%s entités") % "{:,}".format(lyr.featureCount()).replace(",", "\u202f")
                    tog = Toggle(lc.get("enabled", False), accent)
                    tog.toggled.connect(lambda v, lid=lyr.id(): self.enable_layer(lid, v))
                    self.layer_toggles[lyr.id()] = tog
                    glyph = QLabel()
                    glyph.setFixedSize(20, 20)
                    pix = None if img else symbol_pixmap(lyr)
                    if pix is not None:
                        glyph.setPixmap(pix)
                    else:
                        glyph.setText(GLYPH[kind])
                    name = ElidedLabel(lyr.name())
                    name.setStyleSheet("font-weight:600;")
                    meta = label("%s · %s  %s" % ({"point": tr("points"), "line": tr("lignes"), "polygon": tr("polygones"), "raster": tr("image")}[kind], rtype, status), "hint")
                    it.setSizeHint(0, QSize(300, 52))
                    T.setItemWidget(it, 0, self._row_widget(tog, glyph, name, meta, 52))
                    self.layer_items[lyr.id()] = it
            return lids

        walk(self.project.layerTreeRoot(), None)
        self.refresh_groups()
        first = next(iter(self.layer_items.values()), None)
        if first is not None:
            T.setCurrentItem(first)

    def refresh_groups(self):
        for path, (it, tog, meta) in getattr(self, "group_items", {}).items():
            lids = self.group_layers[path]
            n_on = sum(1 for x in lids if self.cfg["layers"][x].get("enabled"))
            tog.blockSignals(True)
            tog.setChecked(n_on > 0)
            tog.blockSignals(False)
            tog.partial = 0 < n_on < len(lids)
            tog.update()
            g = self.cfg.get("groups", {}).get(path, {})
            bits = [tr("dossier"), tr("%d/%d publiée%s") % (n_on, len(lids), pl(n_on))]
            if g.get("exclusive"):
                bits.append(tr("un à la fois"))
            if not g.get("visible", True):
                bits.append(tr("décoché"))
            meta.setText(" · ".join(bits))

    def enable_layer(self, lid, on):
        self.cfg["layers"][lid]["enabled"] = on
        self.refresh_groups()
        self.changed()

    def lc(self):
        return self.cfg["layers"].get(self.current_layer) if self.current_layer else None

    def select_layer(self, lid):
        self.current_layer = lid
        lyr = self.project.mapLayer(self.current_layer)
        if lyr is None:
            self.detail_stack.setCurrentIndex(0)
            return
        lc = self.lc()
        if raster.is_raster(lyr):
            self.select_raster(lyr, lc)
            return
        self._loading = True
        self.detail_stack.setCurrentIndex(1)
        self.l_name.setText(lc.get("name") or lyr.name())
        self.l_mode.set(lc.get("mode", "qgis"))
        numeric = [f.name() for f in lyr.fields() if f.isNumeric()]
        self.p_field.clear()
        self.p_field.addItems(numeric)
        if lc["prop"].get("field") in numeric:
            self.p_field.setCurrentText(lc["prop"]["field"])
        elif numeric:
            lc["prop"]["field"] = numeric[0]
        self.p_rmax.setValue(int(lc["prop"].get("rmax", 28)))
        self.p_color.set(lc["prop"].get("color", "#3b4994"))
        # popup: every field, checked according to the configuration
        known = {p["name"]: p for p in lc["popup"]["fields"]}
        allf = []
        for idx, f in enumerate(lyr.fields()):
            allf.append(known.get(f.name(), {"name": f.name(), "label": lyr.attributeDisplayName(idx), "show": False}))
        lc["popup"]["fields"] = allf
        self.pop_table.setRowCount(len(allf))
        for r, p in enumerate(allf):
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            chk.setCheckState(Checked if p.get("show") else Unchecked)
            name = QTableWidgetItem(p["name"])
            name.setFlags(Qt.ItemFlag.ItemIsEnabled)
            lab = QTableWidgetItem(p.get("label") or p["name"])
            self.pop_table.setItem(r, 0, chk)
            self.pop_table.setItem(r, 1, name)
            self.pop_table.setItem(r, 2, lab)
            flt = QTableWidgetItem()
            flt.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            flt.setCheckState(Checked if p.get("filter") else Unchecked)
            flt.setToolTip(tr("Le visiteur peut filtrer la couche sur ce champ"))
            self.pop_table.setItem(r, 3, flt)
        # height fitted to the number of fields (no large gap below 4 rows)
        self.fit_popup_table()
        QTimer.singleShot(0, self.fit_popup_table)  # once the QGIS theme has laid out the headers
        names = [f.name() for f in lyr.fields()]
        self.pop_title.clear()
        self.pop_title.addItem(tr("(nom de la couche)"), None)
        for n in names:
            self.pop_title.addItem(n, n)
        self.pop_title.setCurrentIndex(max(0, self.pop_title.findData(lc["popup"].get("title"))))
        self.l_label.clear()
        self.l_label.addItem(tr("Aucune"), None)
        for n in names:
            self.l_label.addItem(n, n)
        self.l_label.setCurrentIndex(max(0, self.l_label.findData(lc.get("label"))))
        self.t_visible.setChecked(lc.get("visible", True))
        self.t_toggle.setChecked(lc.get("toggle", True))
        self.t_legend.setChecked(lc.get("legend", True))
        self.t_download.setChecked(lc.get("download", False))
        self.t_diagrams.setChecked(lc.get("diagrams", True))
        K = lc.setdefault("cluster", {"on": config.is_grouped(lyr), "radius": 45, "color": None})
        self.t_cluster.setChecked(bool(K.get("on")))
        self.k_radius.setValue(int(K.get("radius") or 45))
        self.k_color.set(K.get("color") or self.cfg["theme"]["accent"])
        self.l_simplify.setValue(int(lc.get("simplify", 0)))
        self.l_opacity.setValue(int(lc.get("opacity", 100)))
        self.l_opacity_lab.setText("%d %%" % int(lc.get("opacity", 100)))
        self.l_zmin.setValue(-1 if lc.get("minzoom") is None else float(lc["minzoom"]))
        self.l_zmax.setValue(-1 if lc.get("maxzoom") is None else float(lc["maxzoom"]))
        zq = builder.qgis_zoom_range(lyr)
        self.l_zoom_hint.setText(
            tr("Dans QGIS : visible du zoom %s au zoom %s (visibilité selon l'échelle).") % (
                "%.1f" % zq[0] if zq[0] is not None else "0", "%.1f" % zq[1] if zq[1] is not None else "24")
            if zq != (None, None) else tr("Dans QGIS : visible à toutes les échelles. Le zoom 15 correspond à peu près au 1:17 000, le 18 au 1:2 000."))
        self._loading = False
        self.update_mode_ui()

    def fit_popup_table(self):
        t = self.pop_table
        head = max(t.horizontalHeader().height(), t.horizontalHeader().sizeHint().height())
        rows = t.verticalHeader().length() if t.rowCount() else 30
        need = head + rows + 2 * t.frameWidth() + 10  # margin for the borders added by QGIS themes
        t.setFixedHeight(min(340, need))
        t.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff if need <= 340 else Qt.ScrollBarPolicy.ScrollBarAsNeeded)

    def update_mode_ui(self):
        lc, lyr = self.lc(), self.project.mapLayer(self.current_layer)
        prop = lc.get("mode") == "proportional"
        self.prop_box.setVisible(prop)
        diag = not prop and diagrams.has_diagrams(lyr)
        self.diag_box.setVisible(diag)
        heat = lyr.renderer() is not None and lyr.renderer().type() == "heatmapRenderer"
        self.cluster_box.setVisible(symbology.geom_kind(lyr) == "point" and not prop and not heat and not (diag and lc.get("diagrams", True)))
        self.k_more.setVisible(bool((lc.get("cluster") or {}).get("on")))
        if not lyr.isValid():
            self.l_report.setText(tr("⚠ Source introuvable : QGIS ne trouve plus le fichier ou le service de cette couche, elle ne sera pas exportée. Dans QGIS : clic droit sur la couche > Modifier la source de données."))
            return
        if prop:
            self.l_report.setText(tr("Cercles proportionnels calculés par PubMap (le style QGIS est ignoré)."))
            return
        res = symbology.translate(lyr, lyr.name())
        n = len(res["legend"]["items"])
        txt = tr("✓ Style traduit : %d classe%s, %d couche%s MapLibre.") % (n, pl(n), len(res["parts"]),
                                                                        pl(len(res["parts"])))
        warn = list(res["warnings"])
        if diag and lc.get("diagrams", True):
            dg = symbology.diagrams_of(lyr)
            warn += dg.warnings
            if dg.spec:
                txt += "\n" + tr("✓ Diagrammes repris : %s, %d valeurs.") % (
                    {"pie": tr("camemberts"), "bars": tr("histogrammes"), "stack": tr("barres empilées")}[dg.spec["type"]], len(dg.spec["colors"]))
        if warn:
            txt += "\n⚠ " + "\n⚠ ".join(warn)
        self.l_report.setText(txt)

    def set_layer(self, key, value):
        if self._loading or not self.lc():
            return
        self.lc()[key] = value
        self.changed()

    def set_cluster(self, key, value):
        if self._loading or not self.lc():
            return
        self.lc().setdefault("cluster", {})[key] = value
        if key == "on":
            self.k_more.setVisible(value)
        self.changed()

    # --- raster layers
    def build_raster(self):
        """Settings of a raster layer: file, WMS, WMTS or XYZ."""
        self.i_name = QLineEdit()
        self.i_name.textEdited.connect(lambda t: self.set_layer("name", t))
        self.i_source = Segmented([("direct", tr("Service en direct")), ("image", tr("Image figée"))])
        self.i_source.changed.connect(self.set_raster_source)
        self.i_report = label("", "hint", wrap=True)
        self.i_pixels = Segmented([(str(v), "%d px" % v) for v in raster.SIZES])
        self.i_pixels.changed.connect(lambda v: self.set_layer("pixels", int(v)))
        self.i_px_box = form([(tr("Plus grand côté de l'image"), self.i_pixels)])
        self.i_info, self.i_visible, self.i_toggle, self.i_legend = Toggle(), Toggle(), Toggle(), Toggle()
        for t, key in ((self.i_info, "info"), (self.i_visible, "visible"), (self.i_toggle, "toggle"), (self.i_legend, "legend")):
            t.toggled.connect(lambda v, k=key: self.set_layer(k, v))
        self.i_info_box = form([(tr("Interroger au clic"), self.i_info)])
        self.i_opacity = QSlider(Horizontal)
        self.i_opacity.setRange(0, 100)
        self.i_opacity_lab = label("", "muted")
        self.i_opacity_lab.setFixedWidth(42)
        self.i_opacity.valueChanged.connect(lambda v: (self.i_opacity_lab.setText("%d %%" % v), self.set_layer("opacity", v)))
        return vbox(
            section(tr("Identité")), form([(tr("Nom affiché"), self.i_name)]),
            section(tr("Rendu")), self.i_source, self.i_report, self.i_px_box, self.i_info_box,
            section(tr("Affichage")),
            form([(tr("Visible à l'ouverture"), self.i_visible), (tr("Dans la liste des couches"), self.i_toggle),
                  (tr("Dans la légende"), self.i_legend), (tr("Opacité"), row(self.i_opacity, self.i_opacity_lab, stretch=False))]),
            None, spacing=10)

    def select_raster(self, lyr, lc):
        self._loading = True
        self.detail_stack.setCurrentIndex(3)
        self.i_name.setText(lc.get("name") or lyr.name())
        self.i_source.set(lc.get("source", "direct"))
        self.i_pixels.set(str(lc.get("pixels", 4096)))
        for t, key in ((self.i_info, "info"), (self.i_visible, "visible"), (self.i_toggle, "toggle"), (self.i_legend, "legend")):
            t.setChecked(lc.get(key, True))
        self.i_opacity.setValue(int(lc.get("opacity", 100)))
        self.i_opacity_lab.setText("%d %%" % int(lc.get("opacity", 100)))
        self._loading = False
        self.update_raster_ui()

    def set_raster_source(self, value):
        self.set_layer("source", value)
        if not self._loading:
            self.update_raster_ui()

    def update_raster_ui(self):
        lc, lyr = self.lc(), self.project.mapLayer(self.current_layer)
        spec, why = raster.direct(lyr)
        live = lc.get("source", "direct") == "direct" and spec is not None
        if spec is None and lc.get("source") == "direct":
            lc["source"] = "image"
            self.i_source.set("image")
        self.i_source.setEnabled(spec is not None)
        self.i_px_box.setVisible(not live)
        self.i_info_box.setVisible(live and raster.service(lyr) == "wms")
        if live:
            txt = tr("✓ Le site demande ses images au service %s : toujours à jour, rien à copier.") % raster.service(lyr).upper()
            if raster.SECRET.search(spec["tiles"][0]):
                txt += "\n⚠ " + tr("l'adresse contient une clé, visible par tous dans le site publié")
        else:
            txt = tr("✓ QGIS dessine la couche dans une image à l'export, avec son style.")
            if spec is None and raster.service(lyr) is not None:
                txt += "\n⚠ " + tr("Service en direct impossible : %s.") % why
        self.i_report.setText(txt)

    def set_diagrams(self, on):
        self.set_layer("diagrams", on)
        if not self._loading and self.lc():
            self.update_mode_ui()

    def set_mode(self, mode):
        self.set_layer("mode", mode)
        if not self._loading:
            self.update_mode_ui()

    def set_prop(self, key, value):
        if self._loading or not self.lc():
            return
        self.lc()["prop"][key] = value
        self.changed()

    def set_popup_title(self, _):
        if not self._loading and self.lc():
            self.lc()["popup"]["title"] = self.pop_title.currentData()
            self.changed()

    def set_label_field(self, _):
        if not self._loading and self.lc():
            self.lc()["label"] = self.l_label.currentData()
            self.changed()

    def popup_item_changed(self, item):
        if self._loading or not self.lc():
            return
        p = self.lc()["popup"]["fields"][item.row()]
        if item.column() == 0:
            p["show"] = item.checkState() == Checked
        elif item.column() == 2:
            p["label"] = item.text()
        elif item.column() == 3:
            p["filter"] = item.checkState() == Checked
        self.changed()

    # ------------------------------------------------------------------ 02 Style
    def page_style(self):
        w, lay = self.page_frame(tr("02 · STYLE"), tr("L'allure du site"),
                                 tr("Un thème pour partir, puis tout se règle : couleurs, forme, mise en page, typographie. "
                                 "La maquette à droite suit chaque réglage."))
        T, Lo = self.cfg["theme"], self.cfg["layout"]
        split = QHBoxLayout()
        split.setSpacing(26)
        controls = QVBoxLayout()
        controls.setSpacing(10)

        controls.addWidget(section(tr("Thème de départ")))
        grid = QGridLayout()
        grid.setSpacing(10)
        self.preset_tiles = {}
        for i, (key, p) in enumerate(PRESETS.items()):
            t = Tile(p["label"], "%s · %s" % (FONTS[p["fontTitle"]][0], FONTS[p["fontBody"]][0]),
                     (p["panelBg"], p["accent"], p["mapBg"], p["text"]), theme.fam(p["fontTitle"]))
            t.clicked.connect(lambda _=False, k=key: self.choose_preset(k))
            grid.addWidget(t, i // 2, i % 2)
            self.preset_tiles[key] = t
        gw = QWidget()
        gw.setLayout(grid)
        controls.addWidget(gw)

        controls.addWidget(section(tr("Couleurs")))
        self.swatches = {}
        pairs = []
        for key, text in (("accent", tr("Accent")), ("panelBg", tr("Fond du panneau")), ("text", tr("Texte")),
                          ("muted", tr("Texte secondaire")), ("mapBg", tr("Fond de carte"))):
            s = ColorSwatch(T[key])
            s.colorChanged.connect(lambda c, k=key: self.set_theme(k, c, restyle=(k == "accent")))
            self.swatches[key] = s
            pairs.append((text, s))
        controls.addWidget(form(pairs))

        controls.addWidget(section(tr("Forme")))
        self.s_radius = QSlider(Horizontal)
        self.s_radius.setRange(0, 24)
        self.s_radius_lab = label("", "muted")
        self.s_radius.valueChanged.connect(lambda v: (self.s_radius_lab.setText("%d px" % v), self.set_theme("radius", v)))
        self.s_shadow = Segmented(SHADOWS)
        self.s_shadow.changed.connect(lambda v: self.set_theme("shadow", v))
        self.s_glass = Toggle(T.get("glass", False), T["accent"])
        self.s_glass.toggled.connect(lambda v: self.set_theme("glass", v))
        self.s_dark = Toggle(T.get("dark", False), T["accent"])
        self.s_dark.toggled.connect(lambda v: self.set_theme("dark", v))
        controls.addWidget(form([(tr("Arrondis"), row(self.s_radius, self.s_radius_lab, stretch=False)), (tr("Ombre"), self.s_shadow),
                                 (tr("Panneau en verre"), self.s_glass), (tr("Interface sombre"), self.s_dark)]))

        controls.addWidget(section(tr("Mise en page")))
        self.s_panel = Segmented(LAYOUTS)
        self.s_panel.changed.connect(lambda v: self.set_layout("panel", v))
        self.s_width = QSlider(Horizontal)
        self.s_width.setRange(280, 560)
        self.s_width.setSingleStep(10)
        self.s_width_lab = label("", "muted")
        self.s_width.valueChanged.connect(lambda v: (self.s_width_lab.setText("%d px" % v), self.set_layout("width", v)))
        self.s_mobile = Segmented(MOBILE)
        self.s_mobile.changed.connect(lambda v: self.set_layout("mobile", v))
        self.s_toggles = Segmented(TOGGLES)
        self.s_toggles.changed.connect(lambda v: self.set_layout("toggles", v))
        controls.addWidget(form([(tr("Panneau"), self.s_panel), (tr("Largeur"), row(self.s_width, self.s_width_lab, stretch=False)),
                                 (tr("Sur téléphone"), self.s_mobile), (tr("Boutons des couches"), self.s_toggles)]))

        controls.addWidget(section(tr("Outils de la carte")))
        self.tool_toggles = {}
        pairs = []
        for key, text in TOOLS:
            t = Toggle(False, T["accent"])
            t.toggled.connect(lambda v, k=key: self.set_tool(k, v))
            self.tool_toggles[key] = t
            pairs.append((text, t))
        controls.addWidget(form(pairs))

        self.s_geo = Segmented(GEOCODERS, self.cfg["tools"].get("geocoder", "aucun"))
        self.s_geo.changed.connect(lambda v: self.set_tool("geocoder", v))
        controls.addWidget(form([(tr("Recherche d'adresse"), self.s_geo)]))
        controls.addWidget(label(tr("L'adresse tapée par le visiteur est envoyée au service choisi : IGN (France) ou OpenStreetMap (monde)."), "hint", wrap=True))

        controls.addWidget(section(tr("Outils avancés")))
        self.adv_master = Toggle(True, T["accent"])
        self.adv_master.toggled.connect(self.set_adv_tools)
        self.adv_fold = Toggle(True, T["accent"])
        self.adv_fold.toggled.connect(lambda v: self.set_tool("advancedFolded", v))
        b_all, b_none = QPushButton(tr("Tout activer")), QPushButton(tr("Tout désactiver"))
        for b in (b_all, b_none):
            b.setObjectName("mini")
        b_all.clicked.connect(lambda: self.set_all_adv(True))
        b_none.clicked.connect(lambda: self.set_all_adv(False))
        self.adv_buttons = row(b_all, b_none)
        controls.addWidget(self.adv_buttons)
        pairs = [(tr("Activer les outils avancés"), self.adv_master), (tr("Repliés derrière un bouton"), self.adv_fold)]
        self.adv_toggles = []
        for key, text in ADV_TOOLS:
            t = Toggle(False, T["accent"])
            t.toggled.connect(lambda v, k=key: self.set_tool(k, v))
            self.tool_toggles[key] = t
            self.adv_toggles.append(t)
            pairs.append((text, t))
        controls.addWidget(form(pairs))  # same grid as the other tools: everything stays aligned
        controls.addWidget(label(tr("Désactivés, les outils avancés disparaissent du site sans perdre tes choix. "
                                    "Repliés, ils tiennent dans un seul bouton (clé) que le visiteur ouvre au besoin."), "hint", wrap=True))

        controls.addWidget(section(tr("Typographie")))
        self.s_ftitle, self.s_fbody = QComboBox(), QComboBox()
        for cb in (self.s_ftitle, self.s_fbody):
            for key, (name, _, _, cat) in FONTS.items():
                cb.addItem("%s  ·  %s" % (name, tr(cat)), key)
        self.s_ftitle.currentIndexChanged.connect(lambda _: self.set_theme("fontTitle", self.s_ftitle.currentData()))
        self.s_fbody.currentIndexChanged.connect(lambda _: self.set_theme("fontBody", self.s_fbody.currentData()))
        self.s_tsize, self.s_bsize = QSpinBox(), QSpinBox()
        self.s_tsize.setRange(16, 48)
        self.s_bsize.setRange(11, 19)
        for sp in (self.s_tsize, self.s_bsize):
            sp.setSuffix(" px")
        self.s_tsize.valueChanged.connect(lambda v: self.set_theme("titleSize", v))
        self.s_bsize.valueChanged.connect(lambda v: self.set_theme("bodySize", v))
        controls.addWidget(form([(tr("Titres"), self.s_ftitle), (tr("Texte"), self.s_fbody),
                                 (tr("Taille des titres"), self.s_tsize), (tr("Taille du texte"), self.s_bsize)]))

        controls.addWidget(section(tr("Avancé · CSS et HTML libres")))
        self.s_css = QPlainTextEdit()
        self.s_css.setObjectName("code")
        self.s_css.setPlaceholderText("/* ex. */\n#pm-titre { text-transform: uppercase; }\n.pm-chiffre strong { color: #e63946; }")
        self.s_css.setMinimumHeight(120)
        self.s_css.textChanged.connect(lambda: self.set_adv("css", self.s_css.toPlainText()))
        self.s_html = QPlainTextEdit()
        self.s_html.setObjectName("code")
        self.s_html.setPlaceholderText(tr("<p>HTML ajouté en bas du panneau (logo, mentions, lien…)</p>"))
        self.s_html.setMaximumHeight(90)
        self.s_html.textChanged.connect(lambda: self.set_adv("html", self.s_html.toPlainText()))
        controls.addWidget(self.s_css)
        controls.addWidget(self.s_html)
        controls.addStretch(1)

        cw = QWidget()
        cw.setLayout(controls)
        split.addWidget(cw, 5)
        self.mockup = Mockup()
        self.mockup.setMinimumWidth(420)
        side = vbox(section(tr("Maquette en direct")), self.mockup,
                    label(tr("Proportions indicatives. L'aperçu réel s'ouvre avec « Aperçu »."), "hint", wrap=True), None)
        split.addWidget(side, 6)
        lay.addLayout(split)
        self.load_style_widgets()
        return w

    def load_style_widgets(self):
        T, Lo, A = self.cfg["theme"], self.cfg["layout"], self.cfg["advanced"]
        self._loading = True
        for k, t in self.preset_tiles.items():
            t.setChecked(k == T.get("preset"))
        for k, s in self.swatches.items():
            s.set(T[k])
        self.s_radius.setValue(int(T.get("radius", 10)))
        self.s_radius_lab.setText("%d px" % T.get("radius", 10))
        self.s_shadow.set(T.get("shadow", "douce"))
        self.s_glass.setChecked(T.get("glass", False))
        self.s_dark.setChecked(T.get("dark", False))
        self.s_panel.set(Lo.get("panel", "gauche"))
        self.s_width.setValue(int(Lo.get("width", 380)))
        self.s_width_lab.setText("%d px" % Lo.get("width", 380))
        self.s_mobile.set(Lo.get("mobile", "tiroir"))
        self.s_toggles.set(Lo.get("toggles", "separe"))
        self.s_ftitle.setCurrentIndex(max(0, self.s_ftitle.findData(T["fontTitle"])))
        self.s_fbody.setCurrentIndex(max(0, self.s_fbody.findData(T["fontBody"])))
        self.s_tsize.setValue(int(T.get("titleSize", 26)))
        self.s_bsize.setValue(int(T.get("bodySize", 14)))
        for k, t in self.tool_toggles.items():
            t.setChecked(bool(self.cfg["tools"].get(k)))
        self.adv_master.setChecked(self.cfg["tools"].get("advanced", True) is not False)
        self.adv_fold.setChecked(self.cfg["tools"].get("advancedFolded", True) is not False)
        self.enable_adv(self.adv_master.isChecked())
        self.s_css.setPlainText(A.get("css", ""))
        self.s_html.setPlainText(A.get("html", ""))
        self._loading = False
        self.mockup.update_cfg(self.cfg)

    def choose_preset(self, key):
        config.apply_preset(self.cfg, key)
        self.load_style_widgets()
        self.changed(restyle=True)

    def set_theme(self, key, value, restyle=False):
        if self._loading:
            return
        self.cfg["theme"][key] = value
        if key in ("accent", "panelBg", "text", "muted", "mapBg", "fontTitle", "fontBody", "dark", "glass"):
            self.cfg["theme"]["preset"] = None
            for t in self.preset_tiles.values():
                t.setChecked(False)
        self.changed(restyle=restyle)

    def set_layout(self, key, value):
        if self._loading:
            return
        self.cfg["layout"][key] = value
        self.changed()

    def set_tool(self, key, value):
        if self._loading:
            return
        self.cfg["tools"][key] = value
        self.changed()

    def enable_adv(self, on):
        for w in self.adv_toggles + [self.adv_fold, self.adv_buttons]:
            w.setEnabled(on)

    def set_adv_tools(self, on):
        self.enable_adv(on)
        self.set_tool("advanced", on)

    def set_all_adv(self, on):
        for key, _ in ADV_TOOLS:
            self.tool_toggles[key].setChecked(on)

    def set_adv(self, key, value):
        if self._loading:
            return
        self.cfg["advanced"][key] = value
        self.changed()

    # ------------------------------------------------------------------ 03 Story
    def page_story(self):
        w, lay = self.page_frame(tr("03 · RÉCIT"), tr("Ce que dit la carte"),
                                 tr("Le titre porte le message ; les chiffres clés le prouvent ; les chapitres guident la lecture "
                                 "en déplaçant la carte et en changeant les couches visibles."))
        S = self.cfg["story"]
        self.r_kicker, self.r_title = QLineEdit(S["kicker"]), QLineEdit(S["title"])
        self.r_kicker.setPlaceholderText(tr("Ex. Atelier Tissu · pour le Collectif Parcs pour tous · 2026"))
        self.r_title.setPlaceholderText(tr("Ex. Un parc à moins de 300 m ? Pas pour un habitant sur deux."))
        self.r_kicker.textEdited.connect(lambda t: self.set_story("kicker", t))
        self.r_title.textEdited.connect(lambda t: self.set_story("title", t))
        self.r_intro = QPlainTextEdit(S["intro"])
        self.r_intro.setMaximumHeight(110)
        self.r_intro.setPlaceholderText(tr("Introduction. **gras**, *italique*, [lien](https://…), ligne vide = paragraphe."))
        self.r_intro.textChanged.connect(lambda: self.set_story("intro", self.r_intro.toPlainText()))
        self.r_figs = QTableWidget(4, 2)
        self.r_figs.setHorizontalHeaderLabels([tr("VALEUR"), tr("CE QU'ELLE SIGNIFIE")])
        self.r_figs.verticalHeader().setVisible(False)
        self.r_figs.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.r_figs.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.r_figs.setFixedHeight(4 * 34 + 32)
        for r in range(4):
            f = S["figures"][r] if r < len(S["figures"]) else {"value": "", "label": ""}
            self.r_figs.setItem(r, 0, QTableWidgetItem(f.get("value", "")))
            self.r_figs.setItem(r, 1, QTableWidgetItem(f.get("label", "")))
        self.r_figs.setColumnWidth(0, 120)
        self.r_figs.itemChanged.connect(self.figures_changed)
        self.r_credits = QPlainTextEdit(S["credits"])
        self.r_credits.setMaximumHeight(90)
        self.r_credits.setPlaceholderText(tr("Sources, dates, méthode, limites (affichés dans « Sources et méthode »)."))
        self.r_credits.textChanged.connect(lambda: self.set_story("credits", self.r_credits.toPlainText()))
        self.r_mode = Segmented(STORY_MODES, S.get("mode", "onglets"))
        self.r_mode.changed.connect(lambda v: self.set_story("mode", v))

        # chapters
        self.ch_list = QListWidget()
        self.ch_list.setObjectName("plain")
        self.ch_list.setMaximumWidth(280)
        self.ch_list.setMinimumHeight(260)
        self.ch_list.currentRowChanged.connect(self.select_chapter)
        btns = row(*[self._mini(t, f) for t, f in ((tr("＋ Ajouter"), self.add_chapter), (tr("Supprimer"), self.del_chapter),
                                                  ("↑", lambda: self.move_chapter(-1)), ("↓", lambda: self.move_chapter(1)))],
                   spacing=6)
        self.c_title = QLineEdit()
        self.c_title.textEdited.connect(lambda t: self.set_chapter("title", t))
        self.c_text = QPlainTextEdit()
        self.c_text.setMinimumHeight(110)
        self.c_text.textChanged.connect(lambda: self.set_chapter("text", self.c_text.toPlainText()))
        self.c_bounds = label(tr("Emprise : celle du chapitre précédent"), "hint")
        cap = self._mini(tr("◎ Capturer le canevas QGIS"), self.capture_chapter)
        clr = self._mini(tr("Effacer"), lambda: self.set_chapter("bounds", None, refresh=True))
        self.c_keep = Toggle(True, self.cfg["theme"]["accent"])
        self.c_keep.toggled.connect(self.chapter_keep_layers)
        self.c_layers = QListWidget()
        self.c_layers.setObjectName("plain")
        self.c_layers.setMaximumHeight(210)
        self.c_layers.itemChanged.connect(self.chapter_layers_changed)
        self.ch_editor = vbox(form([(tr("Titre"), self.c_title)]), self.c_text,
                              row(self.c_bounds), row(cap, clr, spacing=6),
                              form([(tr("Garder les couches actuelles"), self.c_keep)]), self.c_layers, spacing=8)
        chap = QHBoxLayout()
        chap.setSpacing(16)
        chap.addWidget(vbox(self.ch_list, btns, spacing=6))
        chap.addWidget(self.ch_editor, 1)
        chapw = QWidget()
        chapw.setLayout(chap)

        for it in (section(tr("En-tête")), form([(tr("Surtitre"), self.r_kicker), (tr("Titre"), self.r_title)]),
                   section(tr("Introduction")), self.r_intro, section(tr("Chiffres clés")), self.r_figs,
                   section(tr("Chapitres")), form([(tr("Présentation"), self.r_mode)]),
                   label(tr("Onglets : un bouton par chapitre. Défilement : la carte suit la lecture (scrollytelling)."), "hint"),
                   chapw, section(tr("Sources et méthode")), self.r_credits):
            lay.addWidget(it)
        lay.addStretch(1)
        self.fill_chapters()
        return w

    def _mini(self, text, fn):
        b = QPushButton(text)
        b.setObjectName("mini")
        b.clicked.connect(fn)
        return b

    def set_story(self, key, value):
        if self._loading:
            return
        self.cfg["story"][key] = value
        self.changed()

    def figures_changed(self, _):
        figs = []
        for r in range(4):
            v, lab = self.r_figs.item(r, 0), self.r_figs.item(r, 1)
            v, lab = (v.text() if v else ""), (lab.text() if lab else "")
            if v or lab:
                figs.append({"value": v, "label": lab})
        self.set_story("figures", figs)

    def fill_chapters(self, select=0):
        self._loading = True
        self.ch_list.clear()
        for i, ch in enumerate(self.cfg["story"]["chapters"]):
            self.ch_list.addItem("%02d  %s" % (i + 1, ch.get("title") or tr("Sans titre")))
        self._loading = False
        has = bool(self.cfg["story"]["chapters"])
        self.ch_editor.setEnabled(has)
        if has:
            self.ch_list.setCurrentRow(min(select, self.ch_list.count() - 1))
        self.changed()

    def add_chapter(self):
        chs = self.cfg["story"]["chapters"]
        chs.append({"title": tr("Chapitre %d") % (len(chs) + 1), "text": "", "bounds": self.canvas_bounds(), "layers": None})
        self.fill_chapters(len(chs) - 1)

    def del_chapter(self):
        i = self.ch_list.currentRow()
        if i >= 0:
            del self.cfg["story"]["chapters"][i]
            self.fill_chapters(max(0, i - 1))

    def move_chapter(self, d):
        i = self.ch_list.currentRow()
        chs = self.cfg["story"]["chapters"]
        j = i + d
        if 0 <= i < len(chs) and 0 <= j < len(chs):
            chs[i], chs[j] = chs[j], chs[i]
            self.fill_chapters(j)

    def chapter(self):
        i = self.current_chapter
        chs = self.cfg["story"]["chapters"]
        return chs[i] if 0 <= i < len(chs) else None

    def select_chapter(self, i):
        if self._loading:
            return
        self.current_chapter = i
        ch = self.chapter()
        if not ch:
            return
        self._loading = True
        self.c_title.setText(ch.get("title", ""))
        self.c_text.setPlainText(ch.get("text", ""))
        b = ch.get("bounds")
        self.c_bounds.setText(tr("Emprise : %.4f, %.4f → %.4f, %.4f") % tuple(b) if b else tr("Emprise : inchangée (celle du moment)"))
        self.c_keep.setChecked(ch.get("layers") is None)
        self._loading = False
        self.refresh_chapter_layers()

    def set_chapter(self, key, value, refresh=False):
        if self._loading or not self.chapter():
            return
        self.chapter()[key] = value
        if key == "title":
            it = self.ch_list.item(self.current_chapter)
            if it:
                it.setText("%02d  %s" % (self.current_chapter + 1, value or tr("Sans titre")))
        if refresh:
            self.select_chapter(self.current_chapter)
        self.changed()

    def capture_chapter(self):
        b = self.canvas_bounds()
        if b:
            self.set_chapter("bounds", b, refresh=True)

    def chapter_keep_layers(self, keep):
        if self._loading or not self.chapter():
            return
        self.chapter()["layers"] = None if keep else [lyr.id() for lyr in self.enabled_layers()]
        self.refresh_chapter_layers()
        self.changed()

    def refresh_chapter_layers(self):
        ch = self.chapter()
        self._loading = True
        self.c_layers.clear()
        if ch is not None:
            for lyr in self.enabled_layers():
                it = QListWidgetItem(self.cfg["layers"][lyr.id()].get("name") or lyr.name())
                it.setData(Qt.ItemDataRole.UserRole, lyr.id())
                it.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
                on = ch.get("layers") is None or lyr.id() in ch["layers"]
                it.setCheckState(Checked if on else Unchecked)
                self.c_layers.addItem(it)
            self.c_layers.setEnabled(ch.get("layers") is not None)
        self._loading = False

    def chapter_layers_changed(self, _):
        if self._loading or not self.chapter() or self.chapter().get("layers") is None:
            return
        self.chapter()["layers"] = [self.c_layers.item(i).data(Qt.ItemDataRole.UserRole)
                                    for i in range(self.c_layers.count()) if self.c_layers.item(i).checkState() == Checked]
        self.changed()

    # ------------------------------------------------------------------ 04 Basemap
    def page_basemap(self):
        w, lay = self.page_frame(tr("04 · FOND"), tr("Sur quoi repose la carte"),
                                 tr("Des fonds publics et sans clé d'API. Les fonds vectoriels peuvent perdre leurs textes "
                                 "pour un rendu épuré. Un territoire peut être souligné par son contour et un voile autour."))
        B = self.cfg["basemap"]
        grid = QGridLayout()
        grid.setSpacing(10)
        self.base_tiles = {}
        for i, (bid, (name, desc, kind, _, _, colors)) in enumerate(BASEMAPS.items()):
            t = Tile(tr(name), tr(desc), colors)
            t.setChecked(bid in basemaps_mod.choices(B))
            t.clicked.connect(lambda _=False, k=bid: self.toggle_basemap(k))
            grid.addWidget(t, i // 3, i % 3)
            self.base_tiles[bid] = t
        i += 1
        t = Tile(tr("Fond personnalisé"), tr("Ton adresse XYZ / WMTS ou un style MapLibre (.json)."), ("#e9e6ff", "#c9c2f5", "#8b7fe0"))
        t.setChecked("perso" in basemaps_mod.choices(B))
        t.clicked.connect(lambda _=False: self.toggle_basemap("perso"))
        grid.addWidget(t, i // 3, i % 3)
        self.base_tiles["perso"] = t
        CU = B.setdefault("custom", {"url": "", "name": "", "attribution": ""})
        self.cu_url, self.cu_name, self.cu_attr = QLineEdit(CU.get("url", "")), QLineEdit(CU.get("name", "")), QLineEdit(CU.get("attribution", ""))
        self.cu_url.setPlaceholderText("https://…/{z}/{x}/{y}.png  ·  https://…/style.json")
        self.cu_name.setPlaceholderText(tr("Fond personnalisé"))
        self.cu_attr.setPlaceholderText("© …")
        for key, fld in (("url", self.cu_url), ("name", self.cu_name), ("attribution", self.cu_attr)):
            fld.textEdited.connect(lambda v, k=key: self.set_custom_base(k, v))
        gw = QWidget()
        gw.setLayout(grid)
        self.b_default = QComboBox()
        self.b_default.currentIndexChanged.connect(self.set_default_basemap)
        self.b_hide = Toggle(B.get("hideLabels", True), self.cfg["theme"]["accent"])
        self.b_hide.toggled.connect(lambda v: self.set_base("hideLabels", v))
        self.b_grey = Toggle(B.get("grey", False), self.cfg["theme"]["accent"])
        self.b_grey.toggled.connect(lambda v: self.set_base("grey", v))
        self.b_opacity = QSlider(Horizontal)
        self.b_opacity.setRange(10, 100)
        self.b_opacity.setValue(int(B.get("opacity", 1) * 100))
        self.b_op_lab = label("%d %%" % self.b_opacity.value(), "muted")
        self.b_opacity.valueChanged.connect(lambda v: (self.b_op_lab.setText("%d %%" % v), self.set_base("opacity", v / 100)))

        T = self.cfg["territory"]
        self.t_layer = QComboBox()
        self.t_layer.currentIndexChanged.connect(self.set_territory_layer)
        self.t_color = ColorSwatch(T.get("outline", "#1d2321"))
        self.t_color.colorChanged.connect(lambda c: self.set_terr("outline", c))
        self.t_width = QDoubleSpinBox()
        self.t_width.setRange(0.5, 8)
        self.t_width.setSingleStep(0.5)
        self.t_width.setSuffix(" px")
        self.t_width.setValue(float(T.get("width", 2)))
        self.t_width.valueChanged.connect(lambda v: self.set_terr("width", v))
        self.t_mask = QSlider(Horizontal)
        self.t_mask.setRange(0, 90)
        self.t_mask.setValue(int(T.get("mask", 0.6) * 100))
        self.t_mask_lab = label("%d %%" % self.t_mask.value(), "muted")
        self.t_mask.valueChanged.connect(lambda v: (self.t_mask_lab.setText("%d %%" % v), self.set_terr("mask", v / 100)))

        Vw = self.cfg["view"]
        self.v_source = Segmented([("canevas", tr("Canevas QGIS")), ("couches", tr("Emprise des couches")), ("territoire", tr("Territoire"))],
                                  Vw.get("source", "canevas"))
        self.v_source.changed.connect(self.set_view_source)
        self.v_min, self.v_max = QSpinBox(), QSpinBox()
        self.v_min.setRange(0, 20)
        self.v_max.setRange(1, 22)
        self.v_min.setValue(int(Vw.get("minZoom", 3)))
        self.v_max.setValue(int(Vw.get("maxZoom", 18)))
        self.v_min.valueChanged.connect(lambda v: self.set_view("minZoom", v))
        self.v_max.valueChanged.connect(lambda v: self.set_view("maxZoom", v))

        self.v_lock = Toggle(Vw.get("restrict", False), self.cfg["theme"]["accent"])
        self.v_lock.toggled.connect(lambda v: self.set_view("restrict", v))

        for it in (section(tr("Fonds de carte")),
                   label(tr("Coche un ou plusieurs fonds : avec plusieurs, le site propose un sélecteur de fond."), "hint"), gw,
                   form([(tr("Fond à l'ouverture"), self.b_default), (tr("Masquer les textes du fond"), self.b_hide), (tr("Niveaux de gris (images)"), self.b_grey),
                         (tr("Opacité (images)"), row(self.b_opacity, self.b_op_lab, stretch=False))]),
                   section(tr("Fond personnalisé")),
                   form([(tr("Adresse (URL)"), self.cu_url), (tr("Nom affiché"), self.cu_name), (tr("Attribution"), self.cu_attr)]),
                   label(tr("Tuiles images : {z}/{x}/{y} (XYZ ou WMTS en Web Mercator). Tuiles vectorielles : adresse d'un style MapLibre en .json. "
                            "Coche ensuite la vignette « Fond personnalisé »."), "hint", wrap=True),
                   section(tr("Territoire")),
                   form([(tr("Couche du territoire"), self.t_layer), (tr("Contour"), self.t_color), (tr("Épaisseur"), self.t_width),
                         (tr("Voile extérieur"), row(self.t_mask, self.t_mask_lab, stretch=False))]),
                   label(tr("Toutes les entités de la couche sont fusionnées en un seul contour."), "hint"),
                   section(tr("Vue initiale")), self.v_source,
                   form([(tr("Zoom minimal"), self.v_min), (tr("Zoom maximal"), self.v_max),
                         (tr("Bloquer la carte sur cette emprise"), self.v_lock)]),
                   label(tr("« Canevas QGIS » reprend l'emprise visible dans QGIS au moment de l'export."), "hint")):
            lay.addWidget(it)
        lay.addStretch(1)
        self.refresh_territory_combo()
        self.refresh_basemaps()
        return w

    def set_custom_base(self, key, value):
        self.cfg["basemap"].setdefault("custom", {})[key] = value.strip()
        self.refresh_basemaps()
        self.changed()

    def toggle_basemap(self, bid):
        chosen = [k for k, t in self.base_tiles.items() if t.isChecked()]
        if not chosen:  # at least one basemap
            self.base_tiles[bid].setChecked(True)
            chosen = [bid]
        B = self.cfg["basemap"]
        if B["id"] not in chosen:
            B["id"] = chosen[0]
        B["choices"] = chosen
        self.refresh_basemaps()
        self.changed()

    def refresh_basemaps(self):
        B = self.cfg["basemap"]
        chosen = basemaps_mod.choices(B)
        for k, t in self.base_tiles.items():
            t.setChecked(k in chosen)
            t.badge = tr("OUVERTURE") if k == B["id"] else (tr("PROPOSÉ") if k in chosen else "")
            t.update()
        self._loading = True
        self.b_default.clear()
        for k in chosen:
            self.b_default.addItem(tr(BASEMAPS[k][0]) if k in BASEMAPS else tr("Fond personnalisé"), k)
        self.b_default.setCurrentIndex(max(0, self.b_default.findData(B["id"])))
        self._loading = False

    def set_default_basemap(self, _):
        if self._loading or self.b_default.currentData() is None:
            return
        B = self.cfg["basemap"]
        B["choices"] = basemaps_mod.choices(B)
        B["id"] = self.b_default.currentData()
        self.refresh_basemaps()
        self.changed()

    def set_base(self, key, value):
        if self._loading:
            return
        self.cfg["basemap"][key] = value
        self.changed()

    def refresh_territory_combo(self):
        self._loading = True
        cur = self.cfg["territory"].get("layer")
        self.t_layer.clear()
        self.t_layer.addItem(tr("Aucun"), None)
        for lyr in self.vector_layers():
            if symbology.geom_kind(lyr) == "polygon":
                self.t_layer.addItem(lyr.name(), lyr.id())
        self.t_layer.setCurrentIndex(max(0, self.t_layer.findData(cur)))
        self._loading = False

    def set_territory_layer(self, _):
        if not self._loading:
            self.cfg["territory"]["layer"] = self.t_layer.currentData()
            self.changed()

    def set_terr(self, key, value):
        if not self._loading:
            self.cfg["territory"][key] = value
            self.changed()

    def set_view_source(self, v):
        self.cfg["view"]["source"] = v
        self.changed()

    def set_view(self, key, value):
        if not self._loading:
            self.cfg["view"][key] = value
            self.changed()

    # ------------------------------------------------------------------ 05 Publish
    def page_publish(self):
        w, lay = self.page_frame(tr("05 · PUBLIER"), tr("Mettre la carte en ligne"),
                                 tr("PubMap écrit un dossier de fichiers statiques : aucun serveur à faire tourner. "
                                 "Dépose-le sur n'importe quel hébergement (Cloudflare Pages, Netlify, GitHub Pages…)."))
        P = self.cfg["publish"]
        self.o_folder = QLineEdit(P.get("folder", ""))
        self.o_folder.setPlaceholderText(tr("Dossier où créer le site"))
        self.o_folder.textEdited.connect(lambda t: self.set_pub("folder", t))
        browse = QPushButton(tr("Choisir…"))
        browse.clicked.connect(self.choose_folder)
        self.o_name = QLineEdit(P.get("name", "ma-carte"))
        self.o_name.textEdited.connect(lambda t: self.set_pub("name", builder.slug(t, "ma-carte")))
        self.o_prec = QSpinBox()
        self.o_prec.setRange(4, 7)
        self.o_prec.setValue(int(P.get("precision", 5)))
        self.o_prec.setSuffix(tr(" décimales"))
        self.o_prec.valueChanged.connect(lambda v: self.set_pub("precision", v))
        self.o_lang = Segmented([("fr", "Français"), ("en", "English")], P.get("lang") or i18n.LANG)
        self.o_lang.changed.connect(lambda v: self.set_pub("lang", v))
        b_prev = QPushButton(tr("◉  Aperçu dans le navigateur"))
        b_prev.setObjectName("ghost")
        b_prev.clicked.connect(lambda: self.export(preview=True))
        b_exp = QPushButton(tr("Exporter le site  →"))
        b_exp.setObjectName("primary")
        b_exp.clicked.connect(lambda: self.export(preview=False))
        self.b_open = QPushButton(tr("Ouvrir le dossier"))
        self.b_open.setObjectName("ghost")
        self.b_open.clicked.connect(self.open_folder)
        self.b_open.setEnabled(False)

        self.sum_layers, self.sum_feats, self.sum_size = label("—", "pageTitle"), label("—", "pageTitle"), label("—", "pageTitle")
        sums = QHBoxLayout()
        for big, cap in ((self.sum_layers, tr("COUCHES")), (self.sum_feats, tr("ENTITÉS")), (self.sum_size, tr("POIDS DU SITE"))):
            sums.addWidget(vbox(big, label(cap, "section"), spacing=0), 1)
        self.sum_warn = label("", "warn", wrap=True)
        self.log = QPlainTextEdit()
        self.log.setObjectName("log")
        self.log.setReadOnly(True)
        self.log.setMinimumHeight(150)
        host = label(tr("<b>Mise en ligne gratuite</b> · Cloudflare Pages → Workers &amp; Pages → Create → Pages → "
                        "<i>Drag and drop your files</i>, puis dépose le dossier exporté.<br>"
                        "En ligne de commande : <code>npx wrangler pages deploy &lt;dossier&gt; --project-name=ma-carte</code><br>"
                        "QR code : génère-le depuis l'URL obtenue, en choisissant un QR <b>statique</b>."), "hint", wrap=True)
        host.setTextFormat(Qt.TextFormat.RichText)
        sumcard = QVBoxLayout()
        sumcard.addLayout(sums)
        sumcard.addWidget(self.sum_warn)
        for it in (section(tr("Destination")),
                   form([(tr("Dossier"), row(self.o_folder, browse, stretch=False)), (tr("Nom du site"), self.o_name),
                         (tr("Précision des coordonnées"), self.o_prec), (tr("Langue du site"), self.o_lang)]),
                   label(tr("5 décimales ≈ 1 m : largement suffisant pour le web, et des fichiers bien plus légers."), "hint"),
                   row(b_prev, b_exp, self.b_open), section(tr("Résultat")), card(sumcard), self.log,
                   section(tr("Et ensuite")), card(vbox(host))):
            lay.addWidget(it)
        lay.addStretch(1)
        return w

    def set_pub(self, key, value):
        self.cfg["publish"][key] = value
        self.changed()

    def choose_folder(self):
        d = QFileDialog.getExistingDirectory(self, tr("Dossier de destination"), self.o_folder.text() or os.path.expanduser("~"))
        if d:
            self.o_folder.setText(d)
            self.set_pub("folder", d)

    def open_folder(self):
        if getattr(self, "last_out", None):
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.last_out))

    def write_log(self, text):
        self.log.appendPlainText(text)
        QApplication.processEvents()

    def heavy_layers(self):
        """Enabled vector layers whose file would be too large for a browser: [(name, features, bytes)]."""
        out = []
        for lyr, lc in builder.ordered_layers(self.cfg, self.project):
            if lyr.type() != 0 or not lyr.isValid():
                continue
            fields = [f for f in lc.get("popup", {}).get("fields", []) if f.get("show") or f.get("filter")]
            size = exporter.estimate_size(lyr, len(fields), int(self.cfg["publish"].get("precision", 5)), lc.get("mode") == "proportional")
            if size > HEAVY:
                out.append((lc.get("name") or lyr.name(), lyr.featureCount(), size))
        return out

    def confirm_heavy(self):
        heavy = self.heavy_layers()
        if not heavy:
            return True
        lines = "\n".join(tr("• %s : %s entités, environ %d Mo") % (n, "{:,}".format(c).replace(",", "\u202f"), b / 1048576) for n, c, b in heavy)
        box = QMessageBox(QMessageBox.Icon.Warning, "PubMap", tr(
            "Ces couches sont très lourdes pour un site web :\n%s\n\nL'export peut être long et la carte risque de ne pas s'afficher, surtout sur un téléphone. "
            "Dans QGIS, garde seulement ta zone d'étude (outil Couper, ou Filtrer), puis réessaie.") % lines,
            QMessageBox.StandardButton.NoButton, self)
        go = box.addButton(tr("Exporter quand même"), QMessageBox.ButtonRole.AcceptRole)
        stop = box.addButton(tr("Annuler"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(stop)
        box.setEscapeButton(stop)
        box.exec()
        return box.clickedButton() is go

    def export(self, preview=False):
        if getattr(self, "_busy", False):  # an export is already running (double click)
            return
        if not self.enabled_layers():
            QMessageBox.information(self, "PubMap", tr("Active au moins une couche (étape 01 · Couches)."))
            self.go(0)
            return
        if not self.confirm_heavy():
            return
        self.go(4)
        if preview:
            out = os.path.join(tempfile.gettempdir(), "pubmap-apercu-%d" % os.getpid())
        else:
            folder = self.cfg["publish"].get("folder")
            if not folder:
                self.choose_folder()
                folder = self.cfg["publish"].get("folder")
                if not folder:
                    return
            out = os.path.join(folder, self.cfg["publish"].get("name") or "ma-carte")
            idx = os.path.join(out, "index.html")
            if os.path.exists(idx):
                with open(idx, encoding="utf-8", errors="ignore") as f:
                    mine = "PubMap" in f.read(2000)
                if not mine and QMessageBox.question(self, "PubMap", tr("Le dossier contient déjà un site qui ne vient pas de PubMap :\n%s\n\n"
                                                     "Écrire par-dessus ?") % out) != QMessageBox.StandardButton.Yes:
                    return
        if self.cfg["view"].get("source") == "canevas":
            self.cfg["view"]["bounds"] = self.canvas_bounds()
        config.save(self.cfg, self.project)
        self.log.clear()
        self.write_log(tr("▶ %s vers %s") % (tr("Aperçu") if preview else tr("Export"), out))
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        self._busy = True
        for b in self.findChildren(QPushButton):  # no second export nor step change while writing
            b.setProperty("_was", b.isEnabled())
            b.setEnabled(False)
        try:
            res = builder.build(self.cfg, out, self.project, self.write_log)
        except Exception as e:  # noqa: BLE001 — the error is shown to the user
            self.write_log(tr("✖ Échec : %s") % e)
            QMessageBox.critical(self, "PubMap", tr("L'export a échoué :\n%s") % e)
            raise
        finally:
            QApplication.restoreOverrideCursor()
            self._busy = False
            for b in self.findChildren(QPushButton):
                b.setEnabled(b.property("_was") is not False)
        self.last_out = out
        self.b_open.setEnabled(True)
        self.sum_layers.setText(str(res["layers"]))
        self.sum_feats.setText("{:,}".format(res["features"]).replace(",", " "))
        self.sum_size.setText(tr("%.1f Mo") % (res["site_bytes"] / 1048576))
        self.sum_warn.setText("\n".join("⚠ " + w for w in res["warnings"]) if res["warnings"] else tr("✓ Tous les styles ont été traduits."))
        self.write_log(tr("✓ Terminé : %d couches, %d entités, %.1f Mo.") % (res["layers"], res["features"], res["site_bytes"] / 1048576))
        if preview and self.server is not None:
            url = self.server.serve(out)
            self.write_log(tr("◉ Aperçu : %s") % url)
            QDesktopServices.openUrl(QUrl(url))
