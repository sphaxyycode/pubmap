"""PubMap integration in QGIS: Web menu, toolbar, life cycle."""
import os

from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction

from .core.preview import PreviewServer
from .i18n import tr

HERE = os.path.dirname(os.path.abspath(__file__))


class PubMapPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.action = None
        self.dialog = None
        self.server = PreviewServer()

    def initGui(self):  # noqa: N802
        self.action = QAction(QIcon(os.path.join(HERE, "resources", "logo.png")), tr("PubMap — publier la carte…"),
                              self.iface.mainWindow())
        self.action.setToolTip(tr("PubMap : publier la carte en site web MapLibre"))
        self.action.triggered.connect(self.open)
        self.iface.addPluginToWebMenu("&PubMap", self.action)
        self.iface.addWebToolBarIcon(self.action)

    def unload(self):
        self.server.stop()
        import shutil
        import tempfile
        shutil.rmtree(os.path.join(tempfile.gettempdir(), "pubmap-apercu-%d" % os.getpid()), ignore_errors=True)
        if self.dialog is not None:
            self.dialog.close()
            self.dialog.deleteLater()
            self.dialog = None
        if self.action is not None:
            self.iface.removePluginWebMenu("&PubMap", self.action)
            self.iface.removeWebToolBarIcon(self.action)
            self.action = None

    def open(self):
        from .ui.dialog import PubMapDialog
        # Always start from the state of the open project (added layers, another project…)
        if self.dialog is not None:
            self.dialog.close()
            self.dialog.deleteLater()
        self.dialog = PubMapDialog(self.iface, self.server, self.iface.mainWindow())
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()
