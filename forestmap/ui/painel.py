# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""Painel ForestMap (esqueleto da Parte A; as telas completas vêm na Parte F)."""
from qgis.PyQt.QtWidgets import QDockWidget, QLabel, QVBoxLayout, QWidget

from ..nucleo import textos


class PainelForestMap(QDockWidget):
    def __init__(self, iface, pai=None):
        QDockWidget.__init__(self, textos.NOME, pai)
        self.iface = iface
        self.setObjectName("ForestMapPainel")
        corpo = QWidget()
        caixa = QVBoxLayout(corpo)
        caixa.addWidget(QLabel(textos.A_TITULO))
        caixa.addStretch(1)
        self.setWidget(corpo)

    def alternar_demonstracao(self):
        pass

    def encerrar(self):
        pass
