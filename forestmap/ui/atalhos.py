# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.15 I4/J8 — "Enviar ao ForestMap" no clique direito do painel Camadas do QGIS.

O submenu lista os projetos da conta + "Sem projeto" + "Projeto novo…". Escolher só
PREPARA a aba Enviar (camada marcada, destino escolhido): o envio continua só no botão
Enviar, com a confirmação de sempre.

Compatibilidade (J8), pelo que existir na versão:
- QGIS 3.6 ou mais novo: o sinal contextMenuAboutToShow do painel Camadas — a opção
  entra no menu na hora e só para a camada que pode (camada da pessoa).
- QGIS 3.0 a 3.4: addCustomActionForLayerType + addCustomActionForLayer, ligada a cada
  camada da pessoa (vetorial ou imagem) quando ela entra no projeto.
Sem nenhum dos dois, a opção simplesmente não aparece (nada quebra).
"""
import os

from qgis.core import QgsProject, QgsRasterLayer, QgsVectorLayer
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QMenu

try:                                            # Qt5: QtWidgets; Qt6: QtGui
    from qgis.PyQt.QtWidgets import QAction
except ImportError:  # pragma: no cover
    from qgis.PyQt.QtGui import QAction

from ..nucleo import imagens, painel_estado, textos
from ..qgis_ponte import camadas as ponte
from ..qgis_ponte import ler_imagem
from ..qgis_ponte.compat import enum

PASTA = os.path.dirname(os.path.dirname(__file__))

MODO_SINAL = "sinal"        # QGIS >= 3.6
MODO_ACAO = "acao"          # QGIS 3.0 a 3.4
MODO_NENHUM = "nenhum"


def decidir_camada(camada, alvo=None):
    """(aceita, motivo): a decisão do clique direito e do arrasto. Vetor: camada da pessoa,
    não a travada nem a de outro projeto do ForestMap. Imagem: a mesma função da lista da
    aba Enviar (0.1.19)."""
    if isinstance(camada, QgsRasterLayer):
        return imagens.aceita(ler_imagem.ler_info(camada, alvo))
    return _vetorial_pode(camada), None


def camada_pode(camada):
    return decidir_camada(camada)[0]


def _vetorial_pode(camada):
    if camada is None:
        return False
    vetorial = isinstance(camada, QgsVectorLayer)
    so_leitura = bool(vetorial and hasattr(camada, "readOnly") and camada.readOnly())
    return painel_estado.pode_enviar_ao_forestmap(
        vetorial, vetorial and camada.isValid(), camada.customProperty(ponte.PROP_PROJETO),
        bool(int(camada.customProperty(ponte.PROP_PROTEGIDA) or 0)) if vetorial else False, so_leitura)


class Atalhos(object):
    """`destinos()` -> [(rótulo, destino)] (painel_estado.destinos_do_atalho);
    `preparar(id_da_camada, destino)` abre a aba Enviar pronta (nunca envia)."""

    def __init__(self, iface, destinos, preparar):
        self.iface = iface
        self._destinos = destinos
        self._preparar = preparar
        self.modo = MODO_NENHUM
        self._acao = None
        self._ligadas = set()

    # ---- ligar / desligar --------------------------------------------------------------
    def ligar(self):
        vista = self.iface.layerTreeView() if hasattr(self.iface, "layerTreeView") else None
        if vista is not None and hasattr(vista, "contextMenuAboutToShow"):
            vista.contextMenuAboutToShow.connect(self._menu_vai_abrir)
            self.modo = MODO_SINAL
            return self.modo
        if hasattr(self.iface, "addCustomActionForLayerType") and hasattr(self.iface, "addCustomActionForLayer"):
            self._acao = QAction(self._icone(), textos.ENVIAR_AO_FORESTMAP, self.iface.mainWindow())
            sub = QMenu(self.iface.mainWindow())
            sub.aboutToShow.connect(lambda: self._preencher(sub, self._camada_atual()))
            self._acao.setMenu(sub)
            for tipo in ("VectorLayer", "RasterLayer"):
                self.iface.addCustomActionForLayerType(self._acao, "", _tipo_de_camada(tipo), False)
            QgsProject.instance().layersAdded.connect(self._camadas_entraram)
            self._camadas_entraram(list(QgsProject.instance().mapLayers().values()))
            self.modo = MODO_ACAO
        return self.modo

    def desligar(self):
        """unload: nada fica para trás (nem sinal ligado, nem ação órfã no menu)."""
        if self.modo == MODO_SINAL:
            try:
                self.iface.layerTreeView().contextMenuAboutToShow.disconnect(self._menu_vai_abrir)
            except (TypeError, RuntimeError, AttributeError):
                pass
        elif self.modo == MODO_ACAO and self._acao is not None:
            try:
                QgsProject.instance().layersAdded.disconnect(self._camadas_entraram)
            except (TypeError, RuntimeError):
                pass
            self.iface.removeCustomActionForLayerType(self._acao)
            self._acao.deleteLater()
        self._acao = None
        self._ligadas = set()
        self.modo = MODO_NENHUM

    # ---- QGIS >= 3.6 -------------------------------------------------------------------
    def _menu_vai_abrir(self, menu):
        camada = self._camada_atual()
        if not camada_pode(camada):
            return
        sub = QMenu(textos.ENVIAR_AO_FORESTMAP, menu)
        sub.setIcon(self._icone())
        sub.aboutToShow.connect(lambda: self._preencher(sub, camada))
        acoes = menu.actions()
        antes = acoes[-1] if acoes else None          # antes de "Propriedades…", como no mockup D
        if antes is not None:
            menu.insertSeparator(antes)
            menu.insertMenu(antes, sub)
            menu.insertSeparator(antes)
        else:
            menu.addMenu(sub)

    # ---- QGIS 3.0 a 3.4 ----------------------------------------------------------------
    def _camadas_entraram(self, camadas):
        for camada in camadas or []:
            if camada is not None and camada.id() not in self._ligadas and camada_pode(camada):
                self.iface.addCustomActionForLayer(self._acao, camada)
                self._ligadas.add(camada.id())

    # ---- comum -------------------------------------------------------------------------
    def _camada_atual(self):
        vista = self.iface.layerTreeView() if hasattr(self.iface, "layerTreeView") else None
        if vista is not None and hasattr(vista, "currentLayer"):
            return vista.currentLayer()
        return self.iface.activeLayer() if hasattr(self.iface, "activeLayer") else None

    def _preencher(self, sub, camada):
        sub.clear()
        if camada is None or not camada_pode(camada):
            return
        for rotulo, destino in self._destinos():
            if destino is None:
                sub.addSeparator()
                continue
            acao = QAction(rotulo, sub)
            acao.triggered.connect(lambda _=False, d=destino, cid=camada.id(): self._preparar(
                cid, None if d == "novo" else d))
            sub.addAction(acao)

    @staticmethod
    def _icone():
        return QIcon(os.path.join(PASTA, "icon.png"))


def _tipo_de_camada(nome):
    """O enum do tipo de camada mudou de lugar: QgsMapLayer.VectorLayer (3.x) e
    Qgis.LayerType.Vector (3.30 em diante e 4.x)."""
    from qgis.core import Qgis, QgsMapLayer
    if hasattr(Qgis, "LayerType"):
        return enum(Qgis, "LayerType", nome[:-len("Layer")])
    return enum(QgsMapLayer, "LayerType", nome)
