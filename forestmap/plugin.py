# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""Classe principal: botão na barra, menu "ForestMap" e o painel à direita."""
import os

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QIcon

try:
    from qgis.PyQt.QtWidgets import QAction
except ImportError:  # Qt6 sem o atalho de compatibilidade
    from qgis.PyQt.QtGui import QAction

from .nucleo import textos
from .qgis_ponte.compat import enum

PASTA = os.path.dirname(__file__)
MENU = "&ForestMap"


class ForestMapPlugin(object):
    def __init__(self, iface):
        self.iface = iface
        self.acao_painel = None
        self.acao_sobre = None
        self.painel = None

    # ---- ciclo de vida exigido pelo QGIS ---------------------------------
    def initGui(self):  # noqa: N802
        icone = QIcon(os.path.join(PASTA, "icon.png"))
        self.acao_painel = QAction(icone, textos.MENU_PAINEL, self.iface.mainWindow())
        self.acao_painel.setCheckable(True)
        self.acao_painel.triggered.connect(self.alternar_painel)
        self.iface.addToolBarIcon(self.acao_painel)
        self.iface.addPluginToWebMenu(MENU, self.acao_painel)

        self.acao_sobre = QAction(textos.MENU_SOBRE, self.iface.mainWindow())
        self.acao_sobre.triggered.connect(self.mostrar_sobre)
        self.iface.addPluginToWebMenu(MENU, self.acao_sobre)

    def unload(self):
        if self.painel is not None:
            self.painel.encerrar()
            self.iface.removeDockWidget(self.painel)
            self.painel.deleteLater()
            self.painel = None
        for acao in (self.acao_painel, self.acao_sobre):
            if acao is not None:
                self.iface.removePluginWebMenu(MENU, acao)
        if self.acao_painel is not None:
            self.iface.removeToolBarIcon(self.acao_painel)
        self.acao_painel = None
        self.acao_sobre = None

    # ---- ações -----------------------------------------------------------
    def _criar_painel(self):
        from .ui.painel import PainelForestMap
        self.painel = PainelForestMap(self.iface, self.iface.mainWindow())
        self.painel.visibilityChanged.connect(self._painel_visivel)
        area = enum(Qt, "DockWidgetArea", "RightDockWidgetArea")
        self.iface.addDockWidget(area, self.painel)

    def alternar_painel(self):
        if self.painel is None:
            self._criar_painel()
            self.painel.show()
        elif self.painel.isVisible():
            self.painel.hide()
        else:
            self.painel.show()
            self.painel.raise_()

    def _painel_visivel(self, visivel):
        if self.acao_painel is not None:
            self.acao_painel.setChecked(bool(visivel))

    def mostrar_sobre(self):
        from .ui.sobre import DialogoSobre
        from .qgis_ponte.compat import executar
        dialogo = DialogoSobre(self.iface.mainWindow())
        executar(dialogo)
        if dialogo.pediu_demo:
            if self.painel is None:
                self._criar_painel()
            self.painel.alternar_demonstracao()
            self.painel.show()
