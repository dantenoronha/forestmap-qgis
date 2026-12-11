# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""Diálogo "Sobre". Cinco cliques no ícone ligam/desligam o modo demonstração."""
import os

from qgis.PyQt.QtGui import QPixmap
from qgis.PyQt.QtWidgets import QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QVBoxLayout

from ..nucleo import textos
from ..nucleo.versao import VERSAO
from ..qgis_ponte.compat import enum

CLIQUES_PARA_DEMO = 5


class _IconeClicavel(QLabel):
    def __init__(self, dialogo):
        QLabel.__init__(self)
        self._dialogo = dialogo

    def mousePressEvent(self, evento):  # noqa: N802
        self._dialogo.clicou_icone()
        QLabel.mousePressEvent(self, evento)


class DialogoSobre(QDialog):
    def __init__(self, pai=None):
        QDialog.__init__(self, pai)
        self.setWindowTitle(textos.SOBRE_TITULO)
        self.pediu_demo = False
        self._cliques = 0

        icone = _IconeClicavel(self)
        icone.setPixmap(QPixmap(os.path.join(os.path.dirname(os.path.dirname(__file__)), "icon.png")))
        texto = QLabel(textos.SOBRE_TEXTO.format(versao=VERSAO))
        texto.setWordWrap(True)
        self._aviso = QLabel("")

        linha = QHBoxLayout()
        linha.addWidget(icone)
        linha.addWidget(texto, 1)
        botoes = QDialogButtonBox(enum(QDialogButtonBox, "StandardButton", "Close"))
        botoes.rejected.connect(self.reject)
        botoes.accepted.connect(self.accept)

        caixa = QVBoxLayout(self)
        caixa.addLayout(linha)
        caixa.addWidget(self._aviso)
        caixa.addWidget(botoes)
        self.setMinimumWidth(380)

    def clicou_icone(self):
        self._cliques += 1
        if self._cliques >= CLIQUES_PARA_DEMO:
            self._cliques = 0
            self.pediu_demo = not self.pediu_demo
            self._aviso.setText(textos.DEMO_ALTERNAR if self.pediu_demo else "")
