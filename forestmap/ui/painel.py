# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""F — Painel ForestMap (dock à direita), igual ao mockup aprovado.

Telas: A (primeira vez), aguardando o navegador, C (sem assinatura) e a
principal com as abas "Meus projetos" e "Enviar ao celular" (com a faixa E
quando a assinatura terminou). Toda decisão de acesso vem do servidor (D1).
"""
import contextlib
import datetime
import os
import platform
import shutil
import sqlite3
import sys
import uuid

from qgis.core import Qgis, QgsApplication, QgsLayerTree, QgsMessageLog, QgsProject
from qgis.PyQt.QtCore import QDir, QPoint, QRect, QSettings, QSize, Qt, QTimer, QUrl
from qgis.PyQt.QtGui import (QColor, QCursor, QDesktopServices, QFont, QFontMetrics, QIcon, QPainter, QPainterPath,
                             QPalette, QPixmap)
from qgis.PyQt.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QDockWidget, QFileDialog, QFrame,
                                 QHBoxLayout, QInputDialog, QLabel, QLayout, QLineEdit, QMenu, QMessageBox, QPushButton,
                                 QRadioButton, QScrollArea, QSizePolicy, QStackedWidget, QStyle, QStyleOptionTab,
                                 QStylePainter, QTabBar, QTabWidget, QToolButton, QVBoxLayout, QWidget,
                                 QWidgetAction)

try:                                            # Qt5: QtWidgets; Qt6: QtGui
    from qgis.PyQt.QtWidgets import QAction
except ImportError:  # pragma: no cover
    from qgis.PyQt.QtGui import QAction

from ..nucleo import (cofre_sistema, configuracoes, contas, exemplo, gpkg, imagens, mapas, novo_projeto,
                      painel_estado, pasta_copias, pkce, textos)
from ..nucleo.cliente import (AtualizePlugin, Cliente, CofreMemoria, ContaErrada, ErroRede, ErroServidor, FilaCheia,
                              LimiteExcedido, NuvemRecusou,
                              SemAcesso, SemConexao, SemPermissaoDaEquipe, enviar_mudancas)
from ..nucleo.comparar import EstadoCamada, comparar
from ..nucleo.copia_base import (PASTA_DAS_CONTAS, CopiaBase, ErroIntegridade, nome_seguro, salvar_copia,
                                 sha256_de_arquivo)
from ..nucleo.transferencia import Cancelado, TransferenciaFalsa, baixar_arquivo, enviar_partes
from ..nucleo.lote import RegistroEnvio, fixar_destino_novo, limpar_apos_atualizar, resumo_de, situacao_do_lote
from ..nucleo.registro import limpar
from ..nucleo.servidor_falso import ServidorFalso
from ..nucleo.versao import VERSAO
from ..qgis_ponte import camadas as ponte
from ..qgis_ponte import gerar_imagem, ler_imagem, mapas_qgis
from ..qgis_ponte.compat import enum, texto_versao_qgis
from . import estilo, linha_imagem

PASTA_PLUGIN = os.path.dirname(os.path.dirname(__file__))
URL_SITE_PERMITIDA = "https://forestmapgeo.com.br/"
CHAVE_VAZIO_FECHADO = "forestmap/aviso_lista_vazia_fechado"
TELA_CONFIG = "config"


def _agora_iso():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _agora_local_iso():
    return datetime.datetime.now().replace(microsecond=0).isoformat()


def _rotulo(texto="", nome=None, quebra=True):
    r = QLabel(texto)
    if nome:
        r.setObjectName(nome)
    r.setWordWrap(quebra)
    return r


def _botao(texto, nome="fmSecundario", acao=None):
    b = QPushButton(texto)
    b.setObjectName(nome)
    cursor = enum(Qt, "CursorShape", "PointingHandCursor")
    b.setCursor(cursor)
    if acao is not None:
        b.clicked.connect(acao)
    return b


def _limpar_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w is not None:
            w.deleteLater()
        elif item.layout() is not None:
            _limpar_layout(item.layout())


def _icone(tamanho):
    """0.1.11 F5: o ícone com cantos arredondados (~6 px no grande), como no mockup."""
    r = QLabel()
    pix = QPixmap(os.path.join(PASTA_PLUGIN, "icon.png"))
    suave = enum(Qt, "TransformationMode", "SmoothTransformation")
    pix = pix.scaled(tamanho, tamanho, enum(Qt, "AspectRatioMode", "KeepAspectRatio"), suave)
    redondo = QPixmap(pix.size())
    redondo.fill(QColor(0, 0, 0, 0))
    pintor = QPainter(redondo)
    pintor.setRenderHint(enum(QPainter, "RenderHint", "Antialiasing"))
    caminho = QPainterPath()
    raio = 6.0 if tamanho >= 48 else 4.0
    caminho.addRoundedRect(0.0, 0.0, float(pix.width()), float(pix.height()), raio, raio)
    pintor.setClipPath(caminho)
    pintor.drawPixmap(0, 0, pix)
    pintor.end()
    r.setPixmap(redondo)
    return r


class _Fluxo(QLayout):
    """0.1.14: itens que fluem para a linha de baixo quando falta largura (contagens,
    botões do formulário): nada cortado e sem rolagem horizontal em 300 px."""

    def __init__(self, pai=None, espaco_h=12, espaco_v=4, direita=False):
        QLayout.__init__(self, pai)
        self._itens = []
        self._h, self._v, self._direita = espaco_h, espaco_v, direita
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._itens.append(item)

    def count(self):
        return len(self._itens)

    def itemAt(self, i):
        return self._itens[i] if 0 <= i < len(self._itens) else None

    def takeAt(self, i):
        return self._itens.pop(i) if 0 <= i < len(self._itens) else None

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, largura):
        return self._arrumar(QRect(0, 0, largura, 0), True)

    def setGeometry(self, retangulo):
        QLayout.setGeometry(self, retangulo)
        self._arrumar(retangulo, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        tamanho = QSize(0, 0)
        for item in self._itens:
            tamanho = tamanho.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        return QSize(tamanho.width() + m.left() + m.right(), tamanho.height() + m.top() + m.bottom())

    def _arrumar(self, r, so_medir):
        m = self.contentsMargins()
        x0, limite = r.x() + m.left(), r.right() - m.right()
        linhas, linha, x = [], [], x0
        for item in self._itens:
            dica = item.sizeHint()
            if linha and x + dica.width() > limite + 1:
                linhas.append(linha)
                linha, x = [], x0
            linha.append((item, dica))
            x += dica.width() + self._h
        if linha:
            linhas.append(linha)
        y = r.y() + m.top()
        for i, linha in enumerate(linhas):
            altura = max(d.height() for _it, d in linha)
            usado = sum(d.width() for _it, d in linha) + self._h * (len(linha) - 1)
            x = x0 + max(0, (limite - x0 + 1) - usado) if self._direita else x0
            if not so_medir:
                for item, dica in linha:
                    item.setGeometry(QRect(QPoint(x, y + (altura - dica.height()) // 2), dica))
                    x += dica.width() + self._h
            y += altura + (self._v if i < len(linhas) - 1 else 0)
        return y - r.y() + m.bottom()


class _RotuloDaCaixa(QLabel):
    """O nome da camada ao lado da caixa de marcar: clicar nele marca/desmarca."""

    def __init__(self, texto, caixa):
        QLabel.__init__(self, texto)
        self._caixa = caixa
        self.setObjectName("fmNomeCamada")
        self.setWordWrap(True)
        self.setCursor(enum(Qt, "CursorShape", "PointingHandCursor"))

    def mousePressEvent(self, evento):  # noqa: N802
        evento.accept()          # 0.1.15: o clique fica aqui (não abre/fecha o card de fora)

    def mouseReleaseEvent(self, evento):  # noqa: N802
        if self._caixa.isEnabled():
            self._caixa.toggle()
        evento.accept()


class _Cartao(QFrame):
    """0.1.15 I1: clicar no card (fora dos botões) abre/fecha a lista de camadas.
    I4: soltar ali uma camada arrastada do painel Camadas prepara o envio a este projeto."""

    def __init__(self, ao_clicar=None, ao_soltar=None, aceita=None):
        QFrame.__init__(self)
        self._ao_clicar = ao_clicar
        self._ao_soltar = ao_soltar
        self._aceita = aceita
        if ao_clicar is not None:
            self.setCursor(enum(Qt, "CursorShape", "PointingHandCursor"))
        if ao_soltar is not None:
            self.setAcceptDrops(True)

    def _ids(self, evento):
        dados = evento.mimeData()
        if dados is None or not dados.hasFormat(painel_estado.TIPO_DO_ARRASTO):
            return []
        ids = painel_estado.ids_do_arrasto(bytes(dados.data(painel_estado.TIPO_DO_ARRASTO)))
        return [i for i in ids if self._aceita is None or self._aceita(i)]

    def _realce(self, ligado):
        self.setProperty("soltar", "sim" if ligado else "")
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, evento):  # noqa: N802
        if self._ids(evento):
            evento.acceptProposedAction()
            self._realce(True)
        else:
            evento.ignore()

    def dragMoveEvent(self, evento):  # noqa: N802
        if self._ids(evento):
            evento.acceptProposedAction()
        else:
            evento.ignore()

    def dragLeaveEvent(self, evento):  # noqa: N802
        self._realce(False)
        QFrame.dragLeaveEvent(self, evento)

    def dropEvent(self, evento):  # noqa: N802
        self._realce(False)
        ids = self._ids(evento)
        if not ids:
            evento.ignore()
            return
        evento.acceptProposedAction()
        QTimer.singleShot(0, lambda i=ids[0]: self._ao_soltar(i))      # nunca envia: só prepara

    def mousePressEvent(self, evento):  # noqa: N802
        if self._ao_clicar is not None and evento.button() == enum(Qt, "MouseButton", "LeftButton"):
            evento.accept()
            return
        QFrame.mousePressEvent(self, evento)

    def mouseReleaseEvent(self, evento):  # noqa: N802
        if self._ao_clicar is not None and evento.button() == enum(Qt, "MouseButton", "LeftButton"):
            ponto = evento.position().toPoint() if hasattr(evento, "position") else evento.pos()
            if self.rect().contains(ponto):
                QTimer.singleShot(0, self._ao_clicar)      # o card é redesenhado: fora do evento
            evento.accept()
            return
        QFrame.mouseReleaseEvent(self, evento)


class _Bloco(QWidget):
    """Parte do card que segura os cliques (lista de camadas): clicar ali não fecha o card."""

    def __init__(self):
        QWidget.__init__(self)
        self.setObjectName("fmTransparente")
        self.setCursor(enum(Qt, "CursorShape", "ArrowCursor"))

    def mousePressEvent(self, evento):  # noqa: N802
        evento.accept()

    def mouseReleaseEvent(self, evento):  # noqa: N802
        evento.accept()


class _CaixaFluxo(QWidget):
    """Contêiner do _Fluxo que ajusta a própria altura mínima pela largura (a lista
    rolável do painel não pergunta a altura pela largura sozinha: sem isto os cartões
    se sobrepõem quando as contagens quebram linha)."""

    def __init__(self, espaco_h=12, espaco_v=4, direita=False):
        QWidget.__init__(self)
        self.setObjectName("fmTransparente")
        self.fluxo = _Fluxo(self, espaco_h, espaco_v, direita)

    def addWidget(self, w):
        self.fluxo.addWidget(w)

    def resizeEvent(self, evento):
        QWidget.resizeEvent(self, evento)
        altura = self.fluxo.heightForWidth(self.width())
        if altura != self.minimumHeight():
            self.setMinimumHeight(altura)


class _BarraDeAbas(QTabBar):
    """0.1.15 I6(a): o ícone da aba fica COLADO ao nome (o desenho padrão do Qt põe o
    ícone na borda esquerda da aba esticada, longe do texto). A forma da aba (fundo e
    sublinhado) continua vindo da folha de estilo; aqui só o ícone + nome, centrados."""

    def paintEvent(self, _evento):  # noqa: N802
        pintor = QStylePainter(self)
        forma = enum(QStyle, "ControlElement", "CE_TabBarTabShape")
        passando = enum(QStyle, "StateFlag", "State_MouseOver")
        meio = enum(Qt, "AlignmentFlag", "AlignVCenter") | enum(Qt, "AlignmentFlag", "AlignLeft")
        for i in range(self.count()):
            opcao = QStyleOptionTab()
            self.initStyleOption(opcao, i)
            pintor.drawControl(forma, opcao)
            escolhida = i == self.currentIndex()
            fonte = QFont(self.font())
            fonte.setPixelSize(13)
            fonte.setBold(escolhida)
            metrica = QFontMetrics(fonte)
            icone = self.tabIcon(i)
            lado = 0 if icone.isNull() else 16 + 7
            r = opcao.rect
            texto = metrica.elidedText(self.tabText(i), enum(Qt, "TextElideMode", "ElideRight"),
                                       max(10, r.width() - lado - 16))
            largura = lado + (metrica.horizontalAdvance(texto) if hasattr(metrica, "horizontalAdvance")
                              else metrica.width(texto))
            x = r.x() + max(8, (r.width() - largura) // 2)
            if lado:
                pintor.drawPixmap(x, r.y() + (r.height() - 16) // 2, icone.pixmap(QSize(16, 16)))
            realce = escolhida or bool(opcao.state & passando)
            pintor.setFont(fonte)
            pintor.setPen(QColor(estilo.COR["verde"] if realce else estilo.COR["suave"]))
            pintor.drawText(QRect(x + lado, r.y(), r.right() - x - lado, r.height()), meio, texto)


class _Abas(QTabWidget):
    def __init__(self):
        QTabWidget.__init__(self)
        self.setTabBar(_BarraDeAbas())


class _Faixa(QFrame):
    """A faixa verde do topo. 0.1.15: em painel estreito (300 px) a pílula "Assinante" e
    depois a setinha da conta saem sozinhas quando não cabem (o botão com as iniciais abre
    o mesmo menu); nada é cortado e o painel não força rolagem lateral."""

    def __init__(self):
        QFrame.__init__(self)
        self.setObjectName("fmTopo")
        self.pilula = None
        self.seta = None
        self._pilula_ligada = False

    def mostrar_pilula(self, ligada):
        self._pilula_ligada = bool(ligada)
        self._ajustar()

    def resizeEvent(self, evento):  # noqa: N802
        QFrame.resizeEvent(self, evento)
        self._ajustar()

    def _ajustar(self):
        if self.seta is None:
            return
        lin = self.layout()
        m = lin.contentsMargins()
        opcionais = [w for w, ligado in ((self.pilula, self._pilula_ligada), (self.seta, True)) if ligado]
        fixos = []
        for i in range(lin.count()):
            w = lin.itemAt(i).widget()
            if w is not None and w not in (self.pilula, self.seta) and not w.isHidden():
                fixos.append(w.sizeHint().width())
        mostrar = list(opcionais)
        while mostrar:
            larguras = fixos + [w.sizeHint().width() for w in mostrar]
            if self.width() >= sum(larguras) + lin.spacing() * (len(larguras) - 1) + m.left() + m.right():
                break
            mostrar.pop(0)          # sai primeiro a pílula, depois a setinha
        for w in (self.pilula, self.seta):
            w.setVisible(w in mostrar)


class _AlvoPreparo(object):
    """O que painel_estado.aplicar_preparo usa do painel (e nada mais: não há como enviar)."""

    def __init__(self, painel):
        self._p = painel

    def escolher_destino(self, destino):
        if not self._p._escolher_destino(destino) and destino.get("novo_projeto_nome"):
            self._p._destino_novo = destino["novo_projeto_nome"]
            self._p._preencher_destinos()
            self._p._escolher_destino(destino)

    def mostrar_aba_enviar(self):
        if self._p.abas.currentIndex() != 1:
            self._p.abas.setCurrentIndex(1)       # _aba_mudou recalcula a lista
        else:
            self._p._calcular_envio()

    def chaves_marcaveis(self):
        saida = [(lin["chave"], lin["checkbox"].isEnabled()) for lin in self._p._linhas]
        return saida + [(r["linha"], r["checkbox"].isEnabled()) for r in self._p._rasters]

    def marcar(self, chave, marcada):
        for item in list(self._p._linhas) + list(self._p._rasters):
            if item.get("linha", item["chave"]) == chave and item["checkbox"].isEnabled():
                item["checkbox"].setChecked(marcada)


def _botao_fechar(acao):
    fechar = QToolButton()
    fechar.setText("\u00d7")
    fechar.setToolTip(textos.FECHAR)
    fechar.setAccessibleName(textos.FECHAR)
    fechar.setAutoRaise(True)
    fechar.clicked.connect(acao)
    return fechar


# 0.1.19: por que a imagem arrastada não vai (o resto nem é aceito)
_POR_QUE_NAO_VAI = {imagens.MOTIVO_FUNDO: textos.IMAGEM_FUNDO,
                    imagens.MOTIVO_DO_APP: textos.IMAGEM_VEIO_DO_APP,
                    imagens.MOTIVO_OUTRO_PROJETO: textos.IMAGEM_DE_OUTRO_PROJETO}


class PainelForestMap(QDockWidget):
    def __init__(self, iface, pai=None):
        QDockWidget.__init__(self, textos.NOME, pai)
        self.iface = iface
        self.setObjectName("ForestMapPainel")
        self.demo = os.environ.get("FORESTMAP_DEMO") == "1"
        self._retorno = None
        self._verificador = None
        self._falhou = set()
        self.conta = None
        self.tela = None
        self._sem_acesso = painel_estado.ControleSemAcesso()   # 0.1.10 F1
        self.equipe = None              # 0.1.16: contas.Equipe de quem administra; None = nada muda
        self._acervo = None             # None = a própria conta | contas.EQUIPE | id do membro
        self._clientes = {}             # id do membro -> Cliente (o mesmo acesso, outra conta)
        self.projetos = []
        self._lista_carregada = False   # 0.1.13 E1: a lista veio do servidor sem erro
        self._linhas = []
        self._destino_novo = None
        self._ocupado_n = 0
        self._consultando = False
        # 0.1.11 M: fila de transferências de mapa (uma por vez, em QgsTask)
        self._fila = []
        self._trabalhando = False
        self._tarefa = None
        self._encerrado = False
        self._sem_nuvem = {}          # projeto_id -> [nomes dos mapas que não estão na nuvem]
        self._enviando = set()        # chaves das imagens em envio
        self._escolhas_da_imagem = {}   # 0.1.19: {id da camada: o que a pessoa escolheu na linha}
        self._faixas = {}             # {arquivo: (mínimo, máximo)} da amostra
        self._relogio_da_tela = QTimer(self)
        self._relogio_da_tela.setSingleShot(True)
        self._relogio_da_tela.timeout.connect(self._tela_do_mapa_mudou)
        self.iface.mapCanvas().extentsChanged.connect(self._mapa_andou)
        self._rasters = []
        self.config = configuracoes.Configuracoes(QSettings())     # 0.1.15 I5/J7: por computador
        self._faixas_conta = []
        self._mudancas = None          # 0.1.15 J1: ids "com camada mudada" (só abertos; ao redesenhar)
        self._botoes_filtro = {}
        self._camada_pendente = None   # 0.1.15 I4: "Projeto novo…" do atalho (espera o formulário)
        self._preparo_pendente = None  # 0.1.15 I4: atalho usado antes de a tela principal aparecer
        self._expandidos = set()       # 0.1.15 I1: cards que mostram as camadas
        self._escolha = {}             # pid (fechado) -> {"camadas": [...], "marcadas": set()}
        self._caixas_visiveis = {}     # id da camada -> caixa do card (visível no QGIS)
        self._redesenho_marcado = False
        self._montar_servicos()
        self._montar_interface()
        # 0.1.11 L1: a lista se atualiza sozinha quando o painel fica visível e
        # quando a janela do QGIS volta a ficar ativa (nada de relógio).
        self.visibilityChanged.connect(self._visibilidade_mudou)
        app = QgsApplication.instance()
        if app is not None and hasattr(app, "applicationStateChanged"):
            app.applicationStateChanged.connect(self._estado_do_app_mudou)
        self._ligar_sinais_da_arvore(True)
        QTimer.singleShot(0, self.atualizar_tela)

    # ======================================================================
    # serviços
    # ======================================================================
    def _montar_servicos(self):
        perfil = QgsApplication.qgisSettingsDirPath()
        self.computador = (platform.node() or "computador")[:60]
        if self.demo:
            self.servidor_demo = ServidorFalso()
            pasta = os.path.join(perfil, "forestmap_demo")
            self._pasta_demo_servidor = os.path.join(pasta, "servidor")
            exemplo.preparar(self.servidor_demo, self._pasta_demo_servidor)
            transporte, cofre = self.servidor_demo, CofreMemoria()
            padrao = (os.path.join(pasta, "perfil"), os.path.join(pasta, "forestmap_dados"))
            self.transferencia = TransferenciaFalsa(self.servidor_demo)
        else:
            from ..qgis_ponte.rede_qgis import BASE_PADRAO, TransporteQgis
            self.servidor_demo = None
            base = QSettings().value("forestmap/base_url", BASE_PADRAO) or BASE_PADRAO
            from ..qgis_ponte.processo_qgis import rodar
            cofre = cofre_sistema.cofre_do_sistema(rodar)
            self._migrar_chave_antiga(cofre)
            transporte = TransporteQgis(base)
            padrao = (os.path.join(perfil, "forestmap"), os.path.join(perfil, "forestmap_dados"))
            self.transferencia = mapas_qgis.TransferenciaQgis()
        # 0.1.15 J6: a pasta das cópias pode ter sido trocada (a demonstração tem a sua).
        self._pastas_padrao = padrao
        escolhida = self.config.ler(configuracoes.chave_da_pasta(self.demo))
        raiz, self.pasta_dados = configuracoes.pastas_de_dados(padrao[0], padrao[1], escolhida)
        self.cofre = cofre
        self.cliente = Cliente(transporte, cofre, VERSAO, texto_versao_qgis())
        self.copia = CopiaBase(raiz)
        self._clientes = {}

    # ======================================================================
    # 0.1.16 (D-1): de quem é o acervo na tela
    # ======================================================================
    @property
    def _membro(self):
        """O membro do acervo escolhido; None na própria conta e nos projetos da equipe."""
        return None if self._acervo == contas.EQUIPE else self._acervo

    @property
    def _na_equipe(self):
        return self._acervo == contas.EQUIPE

    def _cliente_de(self, chave):
        """Quem fala com o servidor sobre esta chave. A conta vem da CHAVE, nunca do que
        está escolhido na tela: download e envio em andamento não mudam de conta."""
        membro = contas.conta_de(chave)
        if membro is None:
            return self.cliente
        if membro not in self._clientes:
            self._clientes[membro] = self.cliente.para_membro(membro)
        return self._clientes[membro]

    def _pode_enviar(self):
        """Na própria conta manda a assinatura; no acervo da equipe, o acesso da empresa."""
        if self.tela is None:
            return False
        if self._acervo is None:
            return bool(self.tela.envio_ligado)
        return bool(self.equipe is not None and self.equipe.pode_enviar)

    def _lista_do_servidor(self, membro):
        cliente = self.cliente if membro is None else self._cliente_de(contas.chave(membro, ""))
        nome = self.equipe.nome(membro) if membro is not None and self.equipe is not None else ""
        return contas.projetos_do_membro(cliente.projetos(), membro, nome)

    def _itens_da_equipe(self, pares):
        """As cópias [(id do projeto da equipe, membro)] no acervo de cada membro (UM
        pedido por membro). -> (itens, nomes dos membros a que o projeto ainda não chegou)"""
        itens, faltam = [], []
        for membro in sorted(set(m for _p, m in pares), key=self.equipe.nome):
            lista = dict((contas.projeto_de(p["id"]), p) for p in self._lista_do_servidor(membro))
            for pid in [p for p, m in pares if m == membro]:
                if pid in lista:
                    itens.append(lista[pid])
                else:
                    faltam.append(self.equipe.nome(membro))
        return itens, faltam

    def _lista_do_acervo(self):
        """A lista do que está escolhido em "Acervo de". Nos projetos da equipe: só as
        cópias que já estão abertas no QGIS (o resto vem ao abrir)."""
        if self._na_equipe:
            return self._itens_da_equipe(contas.copias_da_equipe(ponte.projetos_abertos(), self.equipe))[0]
        return self._lista_do_servidor(self._membro)

    def _sair_do_acervo(self):
        """O acervo da equipe deixou de valer: volta para a própria conta, com a lista de
        membros nova."""
        self._acervo = None
        self.projetos = []
        self._lista_carregada = False
        self.combo_destino.clear()
        self.atualizar_tela()

    def _preencher_seletor(self):
        opcoes = contas.opcoes_do_seletor(self.equipe)
        self.combo_acervo.blockSignals(True)
        self.combo_acervo.clear()
        for texto, valor in opcoes:
            icone = "sem_projeto.svg" if valor is None else "pasta.svg"
            self.combo_acervo.addItem(self._icone_svg(icone), texto, valor)
        for i, (_texto, valor) in enumerate(opcoes):
            if valor == self._acervo:
                self.combo_acervo.setCurrentIndex(i)
        self.combo_acervo.blockSignals(False)
        self.quadro_acervo.setVisible(bool(opcoes))
        self.btn_novo.setVisible(not self._na_equipe)
        self.abas.setTabText(0, textos.ABA_PROJETOS if self._acervo is None else textos.ABA_PROJETOS_EQUIPE)
        self._mostrar_envio_desligado()

    def _mostrar_envio_desligado(self):
        texto = textos.E_ENVIO_DESLIGADO
        if self._acervo is not None and self.equipe is not None:
            texto = (textos.EQUIPE_SO_PROFISSIONAL if self.equipe.estado == "so_profissional"
                     else textos.EQUIPE_SO_BAIXAR)
        self.envio_desligado.setText(texto)
        self.envio_desligado.setVisible(not self._pode_enviar())

    def _acervo_escolhido(self, indice):
        self._abrir_acervo(self.combo_acervo.itemData(indice))

    def _abrir_acervo(self, escolha):
        """Troca de quem é o acervo. A lista anterior sai ANTES do pedido: se a rede cair,
        a tela fica vazia, nunca com o projeto de outra pessoa."""
        if escolha == self._acervo:
            return
        self._acervo = escolha
        self.projetos = []
        self._lista_carregada = False
        self._mudancas = None
        self._expandidos = set()
        self._escolha = {}
        self._destino_novo = None
        self._mostrar_aviso("")
        self._fechar_formulario_novo()
        self.combo_destino.clear()
        self._preencher_seletor()
        self._desenhar_cartoes()
        self.carregar_projetos()
        if self.abas.currentIndex() == 1:
            self._calcular_envio()

    def _abrir_projeto_da_equipe(self, projeto):
        """Abre a cópia de cada membro num subgrupo com o nome dele. A que já está aberta
        fica como está (pode ter mudança não enviada)."""
        try:
            with self._ocupado():
                itens, faltam = self._itens_da_equipe([(projeto["id"], m) for m in projeto["membros"]])
        except (ErroRede, ErroServidor) as erro:
            self._tratar_erro(erro)
            return
        ids = set(p["id"] for p in itens)
        self.projetos = [p for p in self.projetos if p["id"] not in ids] + itens
        equipe = (projeto["id"], textos.PROJETO_DA_EQUIPE.format(projeto=projeto["nome"]))
        abertos = ponte.projetos_abertos()
        for item in itens:
            if item["id"] not in abertos:
                self.abrir_projeto(item, equipe=equipe)
            if not self._na_equipe:         # o servidor recusou no meio: já voltou para a própria conta
                return
        if faltam:
            self._mostrar_aviso(textos.EQUIPE_NAO_CHEGOU.format(projeto=projeto["nome"], membros=", ".join(faltam)))
        self._desenhar_cartoes(manter_rolagem=True, recalcular=True)
        self._preencher_destinos()

    def _quadro_da_equipe(self, projeto, tem_aberto):
        quadro = _Cartao()
        quadro.setObjectName("fmCartaoAberto" if tem_aberto else "fmCartao")
        quadro.setSizePolicy(enum(QSizePolicy, "Policy", "Preferred"), enum(QSizePolicy, "Policy", "Minimum"))
        c = QVBoxLayout(quadro)
        c.setContentsMargins(12, 11, 12, 11)
        c.setSpacing(6)
        linha = QHBoxLayout()
        linha.setSpacing(7)
        linha.addWidget(self._icone_rotulo("pasta.svg"), 0, enum(Qt, "AlignmentFlag", "AlignTop"))
        linha.addWidget(_rotulo(projeto["nome"], "fmNome"), 1)
        c.addLayout(linha)
        pe = QHBoxLayout()
        pe.setContentsMargins(23, 2, 0, 0)
        pe.setSpacing(8)
        coluna = QVBoxLayout()
        coluna.setSpacing(3)
        coluna.addWidget(_rotulo(contas.sub_do_projeto_da_equipe(projeto), "fmData"))
        if tem_aberto:
            coluna.addWidget(_rotulo(textos.CARTAO_ABERTO, "fmAberto", quebra=False))
        pe.addLayout(coluna, 1)
        botao = _botao(textos.BOTAO_ABRIR, "fmContorno" if tem_aberto else "fmPrimario",
                       lambda _=False, pr=projeto: self._abrir_projeto_da_equipe(pr))
        botao.setEnabled(bool(projeto["membros"]))
        pe.addWidget(botao, 0, enum(Qt, "AlignmentFlag", "AlignBottom"))
        c.addLayout(pe)
        return quadro

    def _desenhar_equipe(self):
        """ "Projetos da equipe": um cartão por projeto e, embaixo, o de cada cópia aberta."""
        hoje = datetime.date.today()
        busca = self.busca.text()
        abertos = ponte.projetos_abertos()
        mostrados = painel_estado.filtrar_projetos(self.equipe.projetos, busca)
        for projeto in mostrados:
            copias = [p for p in self.projetos if contas.projeto_de(p["id"]) == projeto["id"] and p["id"] in abertos]
            self.lista_cartoes.addWidget(self._quadro_da_equipe(projeto, bool(copias)))
            for p in copias:
                self.lista_cartoes.addWidget(self._cartao(p, True, hoje))
        if not self.equipe.projetos:
            self.lista_cartoes.addWidget(_rotulo(textos.EQUIPE_SEM_PROJETOS, "fmData"))
        self._mostrar_sem_resultado(painel_estado.estado_da_lista(len(self.equipe.projetos), len(mostrados), busca))

    def _migrar_chave_antiga(self, cofre):
        """0.1.7 -> 0.1.8: a chave do cofre do QGIS vem para o do sistema SÓ se
        aquele já estiver aberto; nunca pede a senha mestra."""
        try:
            from ..qgis_ponte.chave_antiga_qgis import esquecer_chave_antiga, ler_chave_antiga
            r = cofre_sistema.migrar_chave_antiga(cofre, ler_chave_antiga, esquecer_chave_antiga)
        except Exception as erro:   # nunca impede o painel de abrir
            QgsMessageLog.logMessage("chave antiga: %s" % type(erro).__name__, "ForestMap",
                                     enum(Qgis, "MessageLevel", "Info"))
            return
        self._conectar_de_novo = r == "conectar_de_novo"

    def alternar_demonstracao(self):
        self._cancelar_retorno()
        self.demo = not self.demo
        self._montar_servicos()
        self.barra_demo.setVisible(self.demo)
        self._mensagem(textos.DEMO_LIGADO if self.demo else textos.DEMO_DESLIGADO)
        self.atualizar_tela()

    def encerrar(self):
        self._cancelar_retorno()
        self._encerrado = True
        self._fila = []
        if self._tarefa is not None:
            try:
                self._tarefa.cancel()
            except RuntimeError:
                pass
        try:
            self.iface.mapCanvas().extentsChanged.disconnect(self._mapa_andou)
        except (TypeError, RuntimeError):
            pass
        app = QgsApplication.instance()
        if app is not None and hasattr(app, "applicationStateChanged"):
            try:
                app.applicationStateChanged.disconnect(self._estado_do_app_mudou)
            except (TypeError, RuntimeError):
                pass
        self._ligar_sinais_da_arvore(False)

    # ---- 0.1.15 I1: a árvore de camadas do QGIS <-> cards ---------------------------------
    def _sinais_da_arvore(self):
        projeto = QgsProject.instance()
        raiz = projeto.layerTreeRoot()
        return [(raiz.visibilityChanged, self._visibilidade_na_arvore),
                (projeto.layersAdded, self._marcar_redesenho), (projeto.layersRemoved, self._marcar_redesenho),
                (raiz.addedChildren, self._marcar_redesenho), (raiz.removedChildren, self._marcar_redesenho)]

    def _ligar_sinais_da_arvore(self, ligar):
        for sinal, funcao in self._sinais_da_arvore():
            try:
                if ligar:
                    sinal.connect(funcao)
                else:
                    sinal.disconnect(funcao)
            except (TypeError, RuntimeError):
                pass

    def _visibilidade_na_arvore(self, no):
        """Marcou/desmarcou na árvore -> a caixa do card acompanha (sem voltar o sinal)."""
        if not QgsLayerTree.isLayer(no):
            return
        caixa = self._caixas_visiveis.get(no.layerId())
        if caixa is None:
            return
        try:
            caixa.blockSignals(True)
            caixa.setChecked(no.itemVisibilityChecked())
            caixa.blockSignals(False)
        except RuntimeError:          # o card já foi redesenhado
            self._caixas_visiveis.pop(no.layerId(), None)

    def _marcar_redesenho(self, *_args):
        """Camadas entraram/saíram da árvore: UM redesenho depois (nada de varredura em laço)."""
        if self._redesenho_marcado or self._encerrado:
            return
        self._redesenho_marcado = True

        def redesenhar():
            self._redesenho_marcado = False
            if not self._encerrado and self.tela is not None and self.tela.nome == painel_estado.TELA_PRINCIPAL:
                self._desenhar_cartoes(manter_rolagem=True)
        QTimer.singleShot(0, redesenhar)

    # ======================================================================
    # interface
    # ======================================================================
    def _montar_interface(self):
        corpo = QWidget()
        corpo.setObjectName("fmCorpo")
        try:
            icones = estilo.gravar_icones(os.path.join(QgsApplication.qgisSettingsDirPath(), "forestmap_estilo"))
        except OSError:
            icones = ""   # sem os ícones a caixa marcada fica só verde cheia (ainda legível)
        self._pasta_icones = icones
        self._folha = estilo.folha(icones)
        corpo.setStyleSheet(self._folha)
        caixa = QVBoxLayout(corpo)
        # 0.1.14: a faixa verde do topo vai de borda a borda (sem margem no corpo).
        caixa.setContentsMargins(0, 0, 0, 0)
        caixa.setSpacing(0)

        self.barra_demo = self._montar_barra_demo()
        self.barra_demo.setVisible(self.demo)
        caixa.addWidget(self.barra_demo)
        # 0.1.11 F5: o aviso de erro tem um X para fechar.
        self.aviso_quadro = QFrame()
        self.aviso_quadro.setObjectName("fmAvisoQuadro")
        linha_aviso = QHBoxLayout(self.aviso_quadro)
        linha_aviso.setContentsMargins(6, 4, 2, 4)
        self.aviso = _rotulo("", "fmAviso")
        linha_aviso.addWidget(self.aviso, 1)
        linha_aviso.addWidget(_botao_fechar(lambda: self._mostrar_aviso("")), 0,
                              enum(Qt, "AlignmentFlag", "AlignTop"))
        self.aviso_quadro.hide()
        margem_aviso = QHBoxLayout()
        margem_aviso.setContentsMargins(8, 6, 8, 0)
        margem_aviso.addWidget(self.aviso_quadro)
        caixa.addLayout(margem_aviso)

        self.pilha = QStackedWidget()
        self.pg_a = self._montar_tela_a()
        self.pg_aguardando = self._montar_tela_aguardando()
        self.pg_c = self._montar_tela_c()
        self.pg_principal = self._montar_tela_principal()
        self.pg_config = self._montar_tela_config()
        for pg in (self.pg_a, self.pg_aguardando, self.pg_c, self.pg_principal, self.pg_config):
            self.pilha.addWidget(pg)
        caixa.addWidget(self.pilha, 1)
        self.setWidget(corpo)
        self.setMinimumWidth(300)

    # ---- 0.1.14: ícones SVG de texto e a faixa do topo ---------------------------------
    def _icone_svg(self, arquivo):
        if not self._pasta_icones:
            return QIcon()
        return QIcon(os.path.join(self._pasta_icones, arquivo))

    def _icone_rotulo(self, arquivo, tamanho=16):
        r = QLabel()
        r.setPixmap(self._icone_svg(arquivo).pixmap(QSize(tamanho, tamanho)))
        r.setFixedSize(tamanho, tamanho)
        return r

    def _marca(self):
        """ "ForestMap QGIS" em curvas (SVG, N5); sem os ícones, texto na fonte do sistema."""
        marca = QLabel()
        marca.setAccessibleName("%s %s" % (textos.NOME, textos.MARCA_QGIS))
        icone = self._icone_svg("marca_topo.svg")
        if not icone.isNull():
            largura, altura = int(round(estilo.MARCA_LARGURA)), int(round(estilo.MARCA_ALTURA))
            marca.setPixmap(icone.pixmap(QSize(largura, altura)))
        else:
            marca.setObjectName("fmMarcaTexto")
            cor = estilo.COR["topo_qgis"]
            marca.setText('%s <span style="color:%s">%s</span>' % (textos.NOME, cor, textos.MARCA_QGIS))
        return marca

    def _faixa(self, com_conta, ajustes=False):
        """R1/R2: faixa verde com o ícone e a marca; com conta, a pílula "Assinante" e o
        botão redondo com as iniciais (menu: nome, e-mail, este computador, Desconectar)."""
        topo = _Faixa()
        lin = QHBoxLayout(topo)
        lin.setContentsMargins(12, 12, 10, 12)
        lin.setSpacing(6)
        meio = enum(Qt, "AlignmentFlag", "AlignVCenter")
        lin.addWidget(_icone(30), 0, meio)
        lin.addWidget(self._marca(), 0, meio)
        lin.addStretch(1)
        if not com_conta:
            return topo, None
        pilula = _rotulo(textos.PILULA_ASSINANTE, "fmPilula", quebra=False)
        pilula.setMinimumWidth(1)          # a faixa decide se cabe (nunca força o painel a alargar)
        topo.pilula = pilula
        pilula.hide()
        lin.addWidget(pilula, 0, meio)
        if ajustes:     # 0.1.15 I5: o botão de ajustes abre as Configurações
            botao = QToolButton()
            botao.setObjectName("fmAjustes")
            botao.setIcon(self._icone_svg("ajustes.svg"))
            botao.setIconSize(QSize(18, 18))
            botao.setFixedSize(26, 26)
            if botao.icon().isNull():
                botao.setText("\u2699")
            botao.setToolTip(textos.CONFIG_DICA)
            botao.setAccessibleName(textos.CONFIG_DICA)
            botao.setCursor(enum(Qt, "CursorShape", "PointingHandCursor"))
            botao.clicked.connect(self._abrir_configuracoes)
            lin.addWidget(botao, 0, meio)
        conta = QToolButton()
        conta.setObjectName("fmConta")
        conta.setFixedSize(26, 26)
        conta.setToolTip(textos.MENU_CONTA)
        conta.setAccessibleName(textos.MENU_CONTA)
        conta.setCursor(enum(Qt, "CursorShape", "PointingHandCursor"))
        conta.setPopupMode(enum(QToolButton, "ToolButtonPopupMode", "InstantPopup"))
        menu = QMenu(conta)
        menu.setStyleSheet(self._folha)
        partes = {"pilula": pilula, "botao": conta, "faixa": topo}
        for chave, nome_obj in (("nome", "fmMenuNome"), ("email", "fmMenuSuave"), ("computador", "fmMenuSuave")):
            rotulo = _rotulo("", nome_obj, quebra=False)
            item = QWidgetAction(menu)
            item.setDefaultWidget(rotulo)
            menu.addAction(item)
            partes[chave] = rotulo
        partes["computador"].setText(textos.ESTE_COMPUTADOR.format(nome=self.computador))
        menu.addSeparator()
        sair = QAction(textos.DESCONECTAR, menu)
        sair.triggered.connect(self.desconectar)
        menu.addAction(sair)
        conta.setMenu(menu)
        lin.addWidget(conta, 0, meio)
        seta = QToolButton()
        seta.setObjectName("fmContaSeta")
        seta.setIcon(self._icone_svg("seta_topo.svg"))
        seta.setIconSize(QSize(12, 12))
        seta.setAutoRaise(True)
        seta.setToolTip(textos.MENU_CONTA)
        seta.setAccessibleName(textos.MENU_CONTA)
        seta.clicked.connect(conta.showMenu)
        seta.setMinimumWidth(1)
        topo.seta = seta
        lin.addWidget(seta, 0, meio)
        self._faixas_conta.append(partes)
        return topo, partes

    def _montar_barra_demo(self):
        barra = QFrame()
        lin = QVBoxLayout(barra)
        lin.setContentsMargins(8, 6, 8, 4)
        lin.addWidget(_rotulo(textos.DEMO_FAIXA, "fmDemo"))
        linha = QHBoxLayout()
        linha.addWidget(_rotulo(textos.DEMO_ESTADO, "fmSuave", quebra=False))
        self.combo_demo = QComboBox()
        self.combo_demo.addItems(["liberado", "soBaixar", "fechado"])
        self.combo_demo.currentIndexChanged.connect(self._demo_mudou_estado)
        linha.addWidget(self.combo_demo, 1)
        lin.addLayout(linha)
        lin.addWidget(_botao(textos.DEMO_SIMULAR_CELULAR, acao=self._demo_simular_celular))
        return barra

    def _montar_tela_a(self):
        pg = QWidget()
        pg.setObjectName("fmPagina")
        fora = QVBoxLayout(pg)
        fora.setContentsMargins(0, 0, 0, 0)
        fora.addWidget(self._faixa(False)[0])      # tela A: sem pílula e sem menu
        c = QVBoxLayout()
        c.setContentsMargins(16, 8, 16, 12)
        fora.addLayout(c, 1)
        centro = enum(Qt, "AlignmentFlag", "AlignHCenter")
        icone = _icone(56)
        c.addSpacing(16)
        c.addWidget(icone, 0, centro)
        titulo = _rotulo(textos.A_TITULO, "fmTitulo")
        titulo.setAlignment(enum(Qt, "AlignmentFlag", "AlignCenter"))
        c.addWidget(titulo)
        texto = _rotulo(textos.A_TEXTO)
        texto.setAlignment(enum(Qt, "AlignmentFlag", "AlignCenter"))
        c.addWidget(texto)
        c.addWidget(_botao(textos.A_BOTAO, "fmPrimario", self.conectar))
        c.addWidget(_botao(textos.A_LINK_CODIGO, "fmLink", self.usar_codigo), 0, centro)
        self.nota_cofre = _rotulo("", "fmSuave")
        c.addWidget(self.nota_cofre)
        c.addStretch(1)
        c.addWidget(_rotulo(textos.A_RODAPE, "fmRodape"))
        return pg

    def _montar_tela_aguardando(self):
        pg = QWidget()
        pg.setObjectName("fmPagina")
        fora = QVBoxLayout(pg)
        fora.setContentsMargins(0, 0, 0, 0)
        fora.addWidget(self._faixa(False)[0])
        c = QVBoxLayout()
        c.setContentsMargins(16, 8, 16, 12)
        fora.addLayout(c, 1)
        c.addSpacing(16)
        c.addWidget(_rotulo(textos.AGUARDANDO_TITULO, "fmTitulo"))
        c.addWidget(_rotulo(textos.AGUARDANDO_TEXTO))
        c.addWidget(_botao(textos.AGUARDANDO_CANCELAR, "fmNeutro", self._cancelar_conexao))
        c.addWidget(_botao(textos.A_LINK_CODIGO, "fmLink", self.usar_codigo))
        c.addStretch(1)
        return pg

    def _rodape(self, rotulo):
        """Rodapé branco com fio de 1 px: "Este computador" (ou e-mail) + Desconectar."""
        barra = QFrame()
        barra.setObjectName("fmRodapeBarra")
        lin = QHBoxLayout(barra)
        lin.setContentsMargins(12, 6, 12, 6)
        lin.addWidget(rotulo, 1)
        lin.addWidget(_botao(textos.DESCONECTAR, "fmLink", self.desconectar))
        return barra

    def _montar_tela_c(self):
        pg = QWidget()
        pg.setObjectName("fmPagina")
        fora = QVBoxLayout(pg)
        fora.setContentsMargins(0, 0, 0, 0)
        fora.setSpacing(0)
        topo, conta = self._faixa(True)
        self._faixas_conta.remove(conta)     # a tela C cuida do próprio topo (sem pílula)
        conta["faixa"].mostrar_pilula(False)
        self.c_nome, self.c_email, self.c_conta = conta["nome"], conta["email"], conta["botao"]
        fora.addWidget(topo)
        c = QVBoxLayout()
        c.setContentsMargins(16, 16, 16, 12)
        c.setSpacing(10)
        fora.addLayout(c, 1)
        self.c_titulo = _rotulo(textos.C_TITULO, "fmTitulo")
        self.c_texto1 = _rotulo(textos.C_TEXTO1)
        self.c_texto2 = _rotulo(textos.C_TEXTO2)
        self.c_url = textos.C_URL_ASSINAR
        self.c_botao = _botao(textos.C_BOTAO_ASSINAR, "fmPrimario",
                              lambda: QDesktopServices.openUrl(QUrl(self.c_url)))
        for w in (self.c_titulo, self.c_texto1, self.c_texto2, self.c_botao):
            c.addWidget(w)
        c.addWidget(_botao(textos.C_BOTAO_ATUALIZAR, "fmContorno", self.atualizar_tela))
        c.addStretch(1)
        self.c_rodape = _rotulo("", "fmRodape")
        fora.addWidget(self._rodape(self.c_rodape))
        return pg

    def _montar_tela_principal(self):
        pg = QWidget()
        pg.setObjectName("fmPagina")
        c = QVBoxLayout(pg)
        c.setContentsMargins(0, 0, 0, 0)
        c.setSpacing(0)
        topo, conta = self._faixa(True, ajustes=True)
        self.p_pilula = conta["pilula"]
        c.addWidget(topo)
        self.faixa_e = _rotulo("", "fmFaixa")
        self.faixa_e.hide()
        margem = QHBoxLayout()
        margem.setContentsMargins(10, 8, 10, 0)
        margem.addWidget(self.faixa_e)
        c.addLayout(margem)

        self.abas = _Abas()
        self.abas.setDocumentMode(True)
        self.abas.tabBar().setExpanding(True)
        self.abas.setIconSize(QSize(16, 16))
        self.abas.addTab(self._montar_aba_projetos(), self._icone_svg("pasta.svg"), textos.ABA_PROJETOS)
        self.abas.addTab(self._montar_aba_enviar(), self._icone_svg("celular.svg"), textos.ABA_ENVIAR)
        self.abas.currentChanged.connect(self._aba_mudou)
        c.addWidget(self.abas, 1)
        # 0.1.11 M2: "Baixando mapa 1 de 3 (240 MB)…" (o painel continua usável). 0.1.19: vale
        # para as duas abas, com Cancelar.
        self.quadro_transferencia = QWidget()
        self.quadro_transferencia.setObjectName("fmTransparente")
        andamento = QHBoxLayout(self.quadro_transferencia)
        andamento.setContentsMargins(12, 4, 12, 8)
        self.lbl_transferencia = _rotulo("", "fmSuave")
        andamento.addWidget(self.lbl_transferencia, 1)
        self.btn_cancelar = _botao(textos.AGUARDANDO_CANCELAR, "fmLinkForte", self._cancelar_transferencia)
        andamento.addWidget(self.btn_cancelar)
        self.quadro_transferencia.hide()
        c.addWidget(self.quadro_transferencia)

        self.p_computador = _rotulo(textos.ESTE_COMPUTADOR.format(nome=self.computador), "fmRodape")
        c.addWidget(self._rodape(self.p_computador))
        return pg

    # ---- 0.1.15 I5: Configurações -------------------------------------------------------
    def _montar_tela_config(self):
        """Mockup C: faixa (sem o botão de ajustes), "‹ Configurações" e os cartões das
        opções; o rodapé com a versão e Ajuda. Tudo por computador (J7)."""
        pg = QWidget()
        pg.setObjectName("fmPagina")
        fora = QVBoxLayout(pg)
        fora.setContentsMargins(0, 0, 0, 0)
        fora.setSpacing(0)
        fora.addWidget(self._faixa(True)[0])
        cabecalho = QFrame()
        cabecalho.setObjectName("fmCabecalho")
        lin = QHBoxLayout(cabecalho)
        lin.setContentsMargins(8, 8, 12, 8)
        lin.setSpacing(4)
        voltar = QToolButton()
        voltar.setObjectName("fmVoltar")
        voltar.setIcon(self._icone_svg("voltar.svg"))
        voltar.setIconSize(QSize(18, 18))
        if voltar.icon().isNull():
            voltar.setText("\u2039")
        voltar.setToolTip(textos.CONFIG_VOLTAR)
        voltar.setAccessibleName(textos.CONFIG_VOLTAR)
        voltar.setCursor(enum(Qt, "CursorShape", "PointingHandCursor"))
        voltar.clicked.connect(self._voltar_das_configuracoes)
        lin.addWidget(voltar)
        lin.addWidget(_rotulo(textos.CONFIG_TITULO, "fmTitulo"), 1)
        fora.addWidget(cabecalho)

        rolagem = QScrollArea()
        rolagem.setObjectName("fmRolagem")
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(enum(QFrame, "Shape", "NoFrame"))
        rolagem.setHorizontalScrollBarPolicy(enum(Qt, "ScrollBarPolicy", "ScrollBarAlwaysOff"))
        dentro = QWidget()
        dentro.setObjectName("fmLista")
        c = QVBoxLayout(dentro)
        c.setContentsMargins(12, 12, 12, 8)
        c.setSpacing(8)
        rolagem.setWidget(dentro)
        fora.addWidget(rolagem, 1)

        c.addWidget(_rotulo(textos.CONFIG_SECAO_ABRIR, "fmSecao", quebra=False))
        cartao, col = self._quadro_config()
        self.cfg_mapas = self._linha_interruptor(col, textos.CONFIG_MAPAS, textos.CONFIG_MAPAS_TEXTO,
                                                 configuracoes.TRAZER_MAPAS)
        col.addWidget(self._fio())
        self.cfg_todas = self._linha_interruptor(col, textos.CONFIG_TODAS, textos.CONFIG_TODAS_TEXTO,
                                                 configuracoes.ABRIR_TODAS)
        c.addWidget(cartao)

        c.addSpacing(4)
        c.addWidget(_rotulo(textos.CONFIG_SECAO_ESTILO, "fmSecao", quebra=False))
        cartao, col = self._quadro_config()
        self.cfg_estilo_app = QRadioButton(textos.CONFIG_ESTILO_APP)
        self.cfg_estilo_qgis = QRadioButton(textos.CONFIG_ESTILO_QGIS)
        grupo = QButtonGroup(cartao)
        grupo.addButton(self.cfg_estilo_app)
        grupo.addButton(self.cfg_estilo_qgis)
        col.addWidget(self.cfg_estilo_app)
        texto_app = _rotulo(textos.CONFIG_ESTILO_APP_TEXTO, "fmData")
        texto_app.setContentsMargins(24, 0, 0, 0)
        col.addWidget(texto_app)
        col.addWidget(self._fio())
        col.addWidget(self.cfg_estilo_qgis)
        self.cfg_estilo_qgis.toggled.connect(self._estilo_escolhido)
        c.addWidget(cartao)

        c.addSpacing(4)
        c.addWidget(_rotulo(textos.CONFIG_SECAO_LISTA, "fmSecao", quebra=False))
        cartao, col = self._quadro_config()
        self.cfg_sozinha = self._linha_interruptor(col, textos.CONFIG_SOZINHA, textos.CONFIG_SOZINHA_TEXTO,
                                                   configuracoes.ATUALIZAR_SOZINHA)
        c.addWidget(cartao)

        c.addSpacing(4)
        c.addWidget(_rotulo(textos.CONFIG_SECAO_PASTA, "fmSecao"))
        cartao, col = self._quadro_config()
        self.cfg_pasta = _rotulo("", "fmCaminho")
        col.addWidget(self.cfg_pasta)
        botoes = _CaixaFluxo(espaco_h=8, espaco_v=6)
        botoes.addWidget(_botao(textos.CONFIG_ABRIR_PASTA, "fmNeutro", self._abrir_pasta_copias))
        self.cfg_trocar = _botao(textos.CONFIG_TROCAR_PASTA, "fmNeutro", self._trocar_pasta_copias)
        botoes.addWidget(self.cfg_trocar)
        col.addWidget(botoes)
        c.addWidget(cartao)

        rodape = QHBoxLayout()
        rodape.setContentsMargins(2, 4, 2, 0)
        rodape.setSpacing(4)
        rodape.addWidget(_rotulo(textos.CONFIG_RODAPE.format(versao=VERSAO) + " ·", "fmSuave", quebra=False))
        rodape.addWidget(_botao(textos.CONFIG_AJUDA, "fmLink",
                                lambda: QDesktopServices.openUrl(QUrl(textos.CONFIG_AJUDA_URL))))
        rodape.addStretch(1)
        c.addLayout(rodape)
        c.addStretch(1)
        fora.addWidget(self._rodape(_rotulo(textos.ESTE_COMPUTADOR.format(nome=self.computador), "fmRodape")))
        return pg

    @staticmethod
    def _quadro_config():
        cartao = QFrame()
        cartao.setObjectName("fmCartao")
        cartao.setSizePolicy(enum(QSizePolicy, "Policy", "Preferred"), enum(QSizePolicy, "Policy", "Minimum"))
        col = QVBoxLayout(cartao)
        col.setContentsMargins(14, 12, 14, 12)
        col.setSpacing(8)
        return cartao, col

    @staticmethod
    def _fio():
        fio = QFrame()
        fio.setObjectName("fmFio")
        fio.setFixedHeight(1)
        return fio

    def _linha_interruptor(self, col, titulo, texto, chave):
        """Título forte + texto suave à esquerda; o interruptor (liga/desliga) à direita."""
        linha = QHBoxLayout()
        linha.setSpacing(10)
        textos_col = QVBoxLayout()
        textos_col.setSpacing(2)
        textos_col.addWidget(_rotulo(titulo, "fmOpcaoTitulo"))
        textos_col.addWidget(_rotulo(texto, "fmData"))
        linha.addLayout(textos_col, 1)
        chave_w = QCheckBox()
        chave_w.setObjectName("fmInterruptor")
        chave_w.setAccessibleName(titulo)
        chave_w.setToolTip(titulo)
        chave_w.setCursor(enum(Qt, "CursorShape", "PointingHandCursor"))
        chave_w.toggled.connect(lambda ligado, k=chave: self.config.gravar(k, ligado))
        linha.addWidget(chave_w, 0, enum(Qt, "AlignmentFlag", "AlignTop"))
        col.addLayout(linha)
        return chave_w

    def _preencher_configuracoes(self):
        for caixa, chave in ((self.cfg_mapas, configuracoes.TRAZER_MAPAS),
                             (self.cfg_todas, configuracoes.ABRIR_TODAS),
                             (self.cfg_sozinha, configuracoes.ATUALIZAR_SOZINHA)):
            caixa.blockSignals(True)
            caixa.setChecked(bool(self.config.ler(chave)))
            caixa.blockSignals(False)
        qgis = configuracoes.estilo_do_qgis(self.config)
        for radio, ligado in ((self.cfg_estilo_app, not qgis), (self.cfg_estilo_qgis, qgis)):
            radio.blockSignals(True)
            radio.setChecked(ligado)
            radio.blockSignals(False)
        # o caminho pode quebrar em qualquer barra (nunca alarga o painel)
        self.cfg_pasta.setText(self.copia.raiz.replace("\\", "\\\u200b").replace("/", "/\u200b"))
        self.cfg_pasta.setToolTip(self.copia.raiz)

    def _abrir_configuracoes(self):
        self._preencher_configuracoes()
        self.pilha.setCurrentWidget(self.pg_config)

    def _voltar_das_configuracoes(self):
        if self.tela is not None and self.tela.nome == painel_estado.TELA_PRINCIPAL:
            self.pilha.setCurrentWidget(self.pg_principal)
        else:
            self.atualizar_tela()

    def _estilo_escolhido(self, qgis):
        self.config.gravar(configuracoes.ESTILO, configuracoes.ESTILO_QGIS if qgis else configuracoes.ESTILO_APP)
        self._mensagem(textos.CONFIG_ESTILO_MUDOU)      # J5: vale para os próximos abertos

    def _abrir_pasta_copias(self):
        pasta = self.copia.raiz
        if not os.path.isdir(pasta):
            os.makedirs(pasta)
        QDesktopServices.openUrl(QUrl.fromLocalFile(pasta))

    def _trocar_pasta_copias(self):
        """J6: só com nenhum projeto do ForestMap aberto e nada baixando/enviando. Move as
        cópias (projetos e mapas) conferindo cada arquivo; falhou um, tudo fica na antiga."""
        if ponte.projetos_abertos():
            self._mostrar_aviso(textos.PASTA_FECHE_ANTES)
            return
        if self._trabalhando:
            self._mostrar_aviso(textos.PASTA_ESPERE)
            return
        destino = QFileDialog.getExistingDirectory(self, textos.PASTA_TITULO, self.copia.raiz)
        if not destino:
            return
        destino = os.path.normpath(destino)
        if os.path.normcase(destino) == os.path.normcase(os.path.normpath(self.copia.raiz)):
            return
        itens = [(os.path.join(self.copia.raiz, "projetos"), "projetos"),
                 (os.path.join(self.copia.raiz, PASTA_DAS_CONTAS), PASTA_DAS_CONTAS),
                 (os.path.join(self.pasta_dados, "mapas"), "mapas")]
        try:
            with self._ocupado():
                n, total = pasta_copias.mover_copias(itens, destino, lambda d: shutil.disk_usage(d).free)
        except pasta_copias.ErroMover as erro:
            self._log("trocar pasta: %s" % erro, "Warning")
            self._mostrar_aviso(textos.PASTA_ERRO.get(erro.motivo, textos.PASTA_ERRO["conferencia"]))
            return
        except OSError as erro:
            self._log("trocar pasta: %s" % erro, "Warning")
            self._mostrar_aviso(textos.PASTA_ERRO["pasta_invalida"])
            return
        self.config.gravar(configuracoes.chave_da_pasta(self.demo), destino)
        self.copia = CopiaBase(destino)
        self.pasta_dados = destino
        self._log("pasta das copias trocada: %d arquivos, %d bytes" % (n, total))
        self._mensagem(textos.PASTA_MOVIDA.format(pasta=destino), "Success")
        self._preencher_configuracoes()

    def _montar_aba_projetos(self):
        aba = QWidget()
        aba.setObjectName("fmPagina")
        c = QVBoxLayout(aba)
        c.setContentsMargins(12, 12, 12, 6)
        c.setSpacing(8)
        # 0.1.16 (E9): de quem é o acervo. Só aparece para quem administra uma equipe.
        self.quadro_acervo = QWidget()
        self.quadro_acervo.setObjectName("fmTransparente")
        lin = QVBoxLayout(self.quadro_acervo)
        lin.setContentsMargins(0, 0, 0, 0)
        lin.setSpacing(4)
        lin.addWidget(_rotulo(textos.ACERVO_DE, "fmSecao", quebra=False))
        self.combo_acervo = QComboBox()
        self.combo_acervo.setObjectName("fmDestino")
        self.combo_acervo.setAccessibleName(textos.ACERVO_DE)
        self.combo_acervo.setIconSize(QSize(16, 16))
        self.combo_acervo.setSizeAdjustPolicy(
            enum(QComboBox, "SizeAdjustPolicy", "AdjustToMinimumContentsLengthWithIcon"))
        self.combo_acervo.setMinimumContentsLength(8)
        self.combo_acervo.activated.connect(self._acervo_escolhido)
        lin.addWidget(self.combo_acervo)
        self.quadro_acervo.hide()
        c.addWidget(self.quadro_acervo)
        self.busca = QLineEdit()
        self.busca.setPlaceholderText(textos.BUSCAR)
        self.busca.setAccessibleName(textos.BUSCAR)
        lupa = self._icone_svg("lupa.svg")
        if not lupa.isNull():
            self.busca.addAction(lupa, enum(QLineEdit, "ActionPosition", "LeadingPosition"))
        paleta = self.busca.palette()
        try:
            papel = enum(QPalette, "ColorRole", "PlaceholderText")
        except AttributeError:                       # Qt 5.9: fica o do tema
            papel = None
        if papel is not None:
            paleta.setColor(papel, QColor(estilo.COR["suave"]))
        self.busca.setPalette(paleta)
        self.busca.textChanged.connect(lambda _t: self._desenhar_cartoes())
        topo = QHBoxLayout()
        topo.setSpacing(8)
        topo.addWidget(self.busca, 1)
        # 0.1.11 F3 / 0.1.14 R3: "Recarregar" ao lado da busca, agora botão de ícone com dica.
        recarregar = _botao(textos.BOTAO_RECARREGAR, acao=self.atualizar_tela)
        self._so_icone(recarregar, "recarregar.svg", textos.BOTAO_RECARREGAR)
        topo.addWidget(recarregar)
        # 0.1.14 R5: "+ Novo projeto" abre o formulário curto no topo da lista.
        self.btn_novo = _botao(textos.BOTAO_NOVO_PROJETO, "fmContorno", self._abrir_formulario_novo)
        self.btn_novo.setIcon(self._icone_svg("mais.svg"))
        self.btn_novo.setIconSize(QSize(16, 16))
        topo.addWidget(self.btn_novo)
        c.addLayout(topo)
        self.form_novo = self._montar_formulario_novo()
        c.addWidget(self.form_novo)
        # 0.1.8: lista vazia = um aviso com X; fechado, só volta se a lista mudar.
        self.aviso_vazio = QFrame()
        self.aviso_vazio.setObjectName("fmFaixa")
        linha = QHBoxLayout(self.aviso_vazio)
        linha.setContentsMargins(8, 6, 4, 6)
        linha.addWidget(_rotulo(textos.LISTA_VAZIA), 1)
        linha.addWidget(_botao_fechar(self._fechar_aviso_vazio), 0, enum(Qt, "AlignmentFlag", "AlignTop"))
        self.aviso_vazio.setVisible(False)
        c.addWidget(self.aviso_vazio)
        # 0.1.15 I3: Todos / Abertos / Com mudanças / Com mapas (com a quantidade) e a ordem.
        filtros = _CaixaFluxo(espaco_h=6, espaco_v=6)
        grupo = QButtonGroup(filtros)
        grupo.setExclusive(True)
        escolhido = self.config.ler(configuracoes.FILTRO)
        for chave, rotulo in textos.FILTRO_ROTULOS:
            b = _botao(rotulo, "fmFiltro")
            b.setCheckable(True)
            b.setChecked(chave == escolhido)
            b.clicked.connect(lambda _=False, k=chave: self._filtro_escolhido(k))
            grupo.addButton(b)
            filtros.addWidget(b)
            self._botoes_filtro[chave] = b
        self._grupo_filtros = grupo
        self._quadro_filtros = filtros
        c.addWidget(filtros)
        secao = QHBoxLayout()
        secao.setContentsMargins(2, 2, 0, 0)
        secao.addWidget(_rotulo(textos.SECAO_PROJETOS, "fmSecao", quebra=False))
        secao.addStretch(1)
        self.btn_ordem = QToolButton()
        self.btn_ordem.setObjectName("fmOrdem")
        self.btn_ordem.setToolTip(textos.ORDEM_DICA)
        self.btn_ordem.setAccessibleName(textos.ORDEM_DICA)
        self.btn_ordem.setCursor(enum(Qt, "CursorShape", "PointingHandCursor"))
        self.btn_ordem.setPopupMode(enum(QToolButton, "ToolButtonPopupMode", "InstantPopup"))
        self.btn_ordem.setToolButtonStyle(enum(Qt, "ToolButtonStyle", "ToolButtonTextBesideIcon"))
        self.btn_ordem.setLayoutDirection(enum(Qt, "LayoutDirection", "RightToLeft"))   # seta depois do texto
        self.btn_ordem.setIcon(self._icone_svg("seta_verde.svg"))
        self.btn_ordem.setIconSize(QSize(12, 12))
        menu = QMenu(self.btn_ordem)
        menu.setStyleSheet(self._folha)
        self._acoes_ordem = {}
        for chave, rotulo in textos.ORDEM_ROTULOS:
            acao = QAction(rotulo, menu)
            acao.setCheckable(True)
            acao.triggered.connect(lambda _=False, k=chave: self._ordem_escolhida(k))
            menu.addAction(acao)
            self._acoes_ordem[chave] = acao
        self.btn_ordem.setMenu(menu)
        self._mostrar_ordem()
        secao.addWidget(self.btn_ordem)
        c.addLayout(secao)
        # 0.1.14: busca sem resultado é diferente de lista vazia.
        self.sem_resultado = QWidget()
        self.sem_resultado.setObjectName("fmTransparente")
        linha = QHBoxLayout(self.sem_resultado)
        linha.setContentsMargins(2, 0, 2, 0)
        self.lbl_sem_resultado = _rotulo(textos.BUSCA_SEM_RESULTADO, "fmData")
        linha.addWidget(self.lbl_sem_resultado, 1)
        self.btn_sem_resultado = _botao(textos.LIMPAR_BUSCA, "fmLinkForte", self._limpar_busca_ou_filtro)
        linha.addWidget(self.btn_sem_resultado)
        self.sem_resultado.setVisible(False)
        c.addWidget(self.sem_resultado)
        rolagem = QScrollArea()
        rolagem.setObjectName("fmRolagem")
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(enum(QFrame, "Shape", "NoFrame"))
        rolagem.setHorizontalScrollBarPolicy(enum(Qt, "ScrollBarPolicy", "ScrollBarAlwaysOff"))
        self.rolagem_cartoes = rolagem
        dentro = QWidget()
        dentro.setObjectName("fmLista")
        self.lista_cartoes = QVBoxLayout(dentro)
        self.lista_cartoes.setContentsMargins(0, 0, 0, 0)
        self.lista_cartoes.setSpacing(8)
        rolagem.setWidget(dentro)
        c.addWidget(rolagem, 1)
        # 0.1.11 M2: "Baixando mapa 1 de 3 (240 MB)…" (o painel continua usável)
        c.addWidget(_rotulo(textos.RODAPE_PROJETOS, "fmRodape"))
        return aba

    def _montar_formulario_novo(self):
        """Mockup B: título, texto curto, "Nome do projeto", Cancelar e "Criar e abrir no QGIS"."""
        form = QFrame()
        form.setObjectName("fmFormulario")
        form.setSizePolicy(enum(QSizePolicy, "Policy", "Preferred"), enum(QSizePolicy, "Policy", "Minimum"))
        c = QVBoxLayout(form)
        c.setContentsMargins(12, 13, 12, 13)
        c.setSpacing(8)
        titulo = QHBoxLayout()
        titulo.setSpacing(7)
        titulo.addWidget(self._icone_rotulo("pasta_mais.svg"))
        titulo.addWidget(_rotulo(textos.NOVO_TITULO, "fmTitulo"), 1)
        c.addLayout(titulo)
        c.addWidget(_rotulo(textos.NOVO_TEXTO, "fmTextoForm"))
        self.campo_novo = QLineEdit()
        self.campo_novo.setPlaceholderText(textos.NOVO_CAMPO)
        self.campo_novo.setAccessibleName(textos.NOVO_CAMPO)
        self.campo_novo.setMaxLength(novo_projeto.LIMITE_NOME)
        self.campo_novo.returnPressed.connect(self._criar_projeto_novo)
        self.campo_novo.textChanged.connect(lambda _t: self.aviso_novo.hide())
        c.addWidget(self.campo_novo)
        self.aviso_novo = _rotulo("")
        self.aviso_novo.setProperty("estilo", painel_estado.ESTILO_AVISO)
        self.aviso_novo.hide()
        c.addWidget(self.aviso_novo)
        acoes = _CaixaFluxo(espaco_h=8, espaco_v=6, direita=True)
        acoes.addWidget(_botao(textos.NOVO_CANCELAR, "fmNeutro", self._fechar_formulario_novo))
        acoes.addWidget(_botao(textos.NOVO_CRIAR, "fmPrimario", self._criar_projeto_novo))
        c.addWidget(acoes)
        form.hide()
        return form

    def _abrir_formulario_novo(self):
        self.form_novo.show()
        self.aviso_novo.hide()
        self.campo_novo.setFocus()

    def _fechar_formulario_novo(self):
        self._camada_pendente = None
        self.campo_novo.clear()
        self.aviso_novo.hide()
        self.form_novo.hide()

    def _criar_projeto_novo(self):
        """R5/N3: valida o nome, cria o grupo "ForestMap — <nome>" vazio no QGIS e deixa
        o "Vai para" nele. Nada vai ao servidor: o projeto nasce na conta no 1º envio."""
        nome = self.campo_novo.text()
        nomes = [p.get("nome") for p in self.projetos] + [g["nome"] for g in self._grupos_novos_da_conta()]
        ok, aviso = novo_projeto.validar_nome(nome, nomes)
        if not ok:
            self.aviso_novo.setText(aviso)
            self.aviso_novo.show()
            return
        nome = novo_projeto.limpar_nome(nome)
        chave = contas.chave(self._membro, novo_projeto.chave_destino_novo(nome))
        # restos de um destino com o mesmo nome que nunca foi aceito não valem aqui
        self.copia.gravar_envio(chave, novo_projeto.envio_ao_criar(self.copia.ler_envio(chave)))
        dono = self.equipe.nome(self._membro) if self._membro is not None else ""
        ponte.criar_grupo_novo(nome, chave, contas.nome_no_qgis({"nome": nome, "membro_nome": dono}))
        self._destino_novo = nome
        pendente = self._camada_pendente           # 0.1.15 I4: veio do "Projeto novo…" do atalho
        self._fechar_formulario_novo()
        self._desenhar_cartoes()
        self._preencher_destinos()
        self._escolher_destino({"novo_projeto_nome": nome})
        self._log("projeto novo criado no QGIS (ainda não na conta)")
        self._mensagem(textos.NOVO_CRIADO.format(nome=nome), "Success")
        if pendente:
            self.preparar_envio(pendente, {"novo_projeto_nome": nome})

    def _grupos_novos_da_conta(self):
        """0.1.16: só os do acervo na tela (os de outra conta continuam no QGIS)."""
        if self._na_equipe:
            return []
        return [g for g in ponte.achar_grupos_novos() if contas.conta_de(g["chave"]) == self._membro]

    def _grupos_novos(self):
        """N1: os grupos de projeto novo abertos que ainda não viraram projeto da conta,
        com o estado de cada um (sem envio / enviado)."""
        ids = [contas.projeto_de(p.get("id")) for p in self.projetos]
        saida = []
        for g in self._grupos_novos_da_conta():
            dados = self.copia.ler_envio(g["chave"])
            enviado = novo_projeto.foi_enviado(dados)
            g = dict(g, novo_projeto_id=dados.get("novo_projeto_id"),
                     estado=novo_projeto.estado_do_grupo_novo(dados.get("novo_projeto_id"), enviado, ids))
            saida.append(g)
        return saida

    def _quadro_grupo_novo(self, g):
        """N1: card do projeto novo no topo da lista: etiqueta, sem contagens, sem botão."""
        quadro = _Cartao(ao_soltar=lambda cid, n=g["nome"]: self.preparar_envio(cid, {"novo_projeto_nome": n}),
                         aceita=self._camada_aceita)
        quadro.setObjectName("fmCartao")
        quadro.setSizePolicy(enum(QSizePolicy, "Policy", "Preferred"), enum(QSizePolicy, "Policy", "Minimum"))
        c = QVBoxLayout(quadro)
        c.setContentsMargins(12, 11, 12, 11)
        c.setSpacing(6)
        linha = QHBoxLayout()
        linha.setSpacing(7)
        linha.addWidget(self._icone_rotulo("pasta.svg"), 0, enum(Qt, "AlignmentFlag", "AlignTop"))
        linha.addWidget(_rotulo(g["nome"], "fmNome"), 1)
        c.addLayout(linha)
        etiqueta, estilo_e = novo_projeto.cartao_do_grupo_novo(g["estado"])
        baixo = QHBoxLayout()
        baixo.setContentsMargins(23, 0, 0, 0)
        situacao = _rotulo(etiqueta)
        situacao.setProperty("estilo", estilo_e)
        baixo.addWidget(situacao)
        baixo.addStretch(1)
        c.addLayout(baixo)
        sub = _rotulo(textos.NOVO_SUB, "fmData")
        sub.setContentsMargins(23, 0, 0, 0)
        c.addWidget(sub)
        return quadro

    def _converter_grupos_novos(self):
        """N4: o projeto novo apareceu na lista da conta -> vira projeto normal. O que foi
        enviado ao destino novo passa a valer para o projeto (nada sai em dobro); as
        camadas da pessoa saem do grupo para a raiz; abre pelo "Abrir no QGIS" de sempre.
        Ainda não listado: o grupo fica e tenta de novo no próximo Recarregar."""
        por_id = dict((p.get("id"), p) for p in self.projetos)
        for g in self._grupos_novos():
            if g["estado"] != novo_projeto.NA_CONTA:
                continue
            pid = contas.chave(contas.conta_de(g["chave"]), g["novo_projeto_id"])
            self.copia.gravar_envio(pid, novo_projeto.juntar_envio(self.copia.ler_envio(g["chave"]),
                                                                   self.copia.ler_envio(pid)))
            ponte.desfazer_grupo_novo(g["chave"])
            if self._destino_novo == g["nome"]:
                self._destino_novo = None
            self._log("projeto novo já na conta, aberto como projeto: %s" % pid)
            self.abrir_projeto(por_id[pid])
            self._preencher_destinos()
            self._escolher_destino({"projeto_id": pid})

    def _so_icone(self, botao, arquivo, dica):
        """Botão só de ícone (34 x 34) com dica e nome para leitor de tela."""
        icone = self._icone_svg(arquivo)
        if icone.isNull():
            return botao
        botao.setText("")
        botao.setIcon(icone)
        botao.setIconSize(QSize(16, 16))
        botao.setObjectName("fmIcone")
        botao.setFixedSize(34, 34)
        botao.setToolTip(dica)
        botao.setAccessibleName(dica)
        return botao

    def _montar_aba_enviar(self):
        """R4 (mockup C): "VAI PARA" + combo ANTES da lista; "CAMADAS ABERTAS NO QGIS"
        com "Conferir de novo"; lista rolável de cards; "Resumo do envio"; o botão de
        envio fixo embaixo (nunca some em altura curta) e a nota da lixeira."""
        aba = QWidget()
        aba.setObjectName("fmPagina")
        c = QVBoxLayout(aba)
        c.setContentsMargins(12, 12, 12, 6)
        c.setSpacing(6)
        c.addWidget(_rotulo(textos.VAI_PARA, "fmSecao", quebra=False))
        self.combo_destino = QComboBox()
        self.combo_destino.setObjectName("fmDestino")
        self.combo_destino.setAccessibleName(textos.VAI_PARA)
        self.combo_destino.setIconSize(QSize(16, 16))
        self.combo_destino.setSizeAdjustPolicy(
            enum(QComboBox, "SizeAdjustPolicy", "AdjustToMinimumContentsLengthWithIcon"))
        self.combo_destino.setMinimumContentsLength(8)
        self.combo_destino.activated.connect(self._destino_escolhido)
        c.addWidget(self.combo_destino)
        c.addSpacing(6)
        self.envio_desligado = _rotulo(textos.E_ENVIO_DESLIGADO, "fmFaixa")
        self.envio_desligado.hide()
        c.addWidget(self.envio_desligado)
        secao = QHBoxLayout()
        secao.setContentsMargins(2, 0, 0, 0)
        secao.addWidget(_rotulo(textos.ENVIAR_CAMADAS_ABERTAS, "fmSecao"), 1)
        secao.addWidget(_botao(textos.BOTAO_CONFERIR_DE_NOVO, acao=self._calcular_envio, nome="fmLinkForte"))
        c.addLayout(secao)
        rolagem = QScrollArea()
        rolagem.setObjectName("fmRolagem")
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(enum(QFrame, "Shape", "NoFrame"))
        rolagem.setHorizontalScrollBarPolicy(enum(Qt, "ScrollBarPolicy", "ScrollBarAlwaysOff"))
        rolagem.setMinimumHeight(60)
        dentro = QWidget()
        dentro.setObjectName("fmLista")
        self.lista_camadas = QVBoxLayout(dentro)
        self.lista_camadas.setContentsMargins(0, 0, 0, 0)
        self.lista_camadas.setSpacing(8)
        rolagem.setWidget(dentro)
        c.addWidget(rolagem, 1)
        resumo = QFrame()
        resumo.setObjectName("fmResumo")
        lin = QVBoxLayout(resumo)
        lin.setContentsMargins(12, 9, 12, 9)
        lin.setSpacing(2)
        lin.addWidget(_rotulo(textos.RESUMO_TITULO, "fmResumoTitulo"))
        self.lbl_resumo = _rotulo("", "fmResumoTexto")
        lin.addWidget(self.lbl_resumo)
        c.addWidget(resumo)
        self.btn_enviar = _botao(textos.botao_enviar(0), "fmEnviar", self.enviar)
        self.btn_enviar.setIcon(self._icone_svg("envio.svg"))
        self.btn_enviar.setIconSize(QSize(16, 16))
        c.addWidget(self.btn_enviar)
        c.addWidget(_rotulo(textos.NOTA_LIXEIRA, "fmRodape"))
        return aba

    def _quadro_camada(self, nome, texto, estilo_s, pode, marcada, protegida=False, extra=None, miolo=None):
        """R4: card da camada — caixa nativa, nome · contagem e a situação em etiqueta.
        Protegida: cadeado e caixa desligada. -> (quadro, caixa)"""
        quadro = QFrame()
        quadro.setObjectName("fmCartao")
        quadro.setSizePolicy(enum(QSizePolicy, "Policy", "Preferred"), enum(QSizePolicy, "Policy", "Minimum"))
        lin = QHBoxLayout(quadro)
        lin.setContentsMargins(9, 10, 9, 10)      # 0.1.18: a etiqueta mais larga cabe em 300 px
        lin.setSpacing(7)
        chk = QCheckBox()
        chk.setAccessibleName(nome)
        chk.setEnabled(pode)
        chk.setChecked(marcada)
        lin.addWidget(chk, 0, enum(Qt, "AlignmentFlag", "AlignTop"))
        col = QVBoxLayout()
        col.setSpacing(5)
        topo = QHBoxLayout()
        topo.setSpacing(5)
        if protegida:
            topo.addWidget(self._icone_rotulo("cadeado.svg", 14), 0, enum(Qt, "AlignmentFlag", "AlignTop"))
        topo.addWidget(_RotuloDaCaixa(nome, chk), 1)
        col.addLayout(topo)
        etiqueta = QHBoxLayout()
        # etiqueta curta numa linha só (pílula); texto longo quebra e ocupa a largura.
        curta = len(texto) <= 34
        situacao = _rotulo(texto, quebra=not curta)
        situacao.setProperty("estilo", estilo_s)
        etiqueta.addWidget(situacao, 0 if curta else 1)
        if curta:
            etiqueta.addStretch(1)
        col.addLayout(etiqueta)
        if extra:
            col.addWidget(_rotulo(extra, "fmSuave"))
        if miolo is not None:
            col.addWidget(miolo)
        lin.addLayout(col, 1)
        return quadro, chk

    # ======================================================================
    # mensagens e log
    # ======================================================================
    def _mensagem(self, texto, nivel="Info"):
        self.iface.messageBar().pushMessage(textos.NOME, texto, enum(Qgis, "MessageLevel", nivel), 6)
        self._log(texto, nivel)

    @staticmethod
    def _log(texto, nivel="Info"):
        QgsMessageLog.logMessage(limpar(texto), textos.NOME, enum(Qgis, "MessageLevel", nivel))

    def _mostrar_aviso(self, texto):
        self.aviso.setText(texto or "")
        self.aviso_quadro.setVisible(bool(texto))

    @contextlib.contextmanager
    def _ocupado(self):
        """0.1.11 F4: durante um pedido curto o painel fica desligado, com o cursor
        de espera; liberado SEMPRE no fim (finally). Aninhado = conta (um só cursor).
        A transferência de mapa (QgsTask) NÃO passa por aqui: não trava o painel."""
        self._ocupado_n += 1
        if self._ocupado_n == 1:
            self.widget().setEnabled(False)
            QApplication.setOverrideCursor(QCursor(enum(Qt, "CursorShape", "WaitCursor")))
        try:
            yield
        finally:
            self._ocupado_n -= 1
            if self._ocupado_n == 0:
                QApplication.restoreOverrideCursor()
                self.widget().setEnabled(True)

    def _tratar_erro(self, erro, rota=None):
        """Erros do servidor viram tela ou aviso. Nunca mostra chave nem código.
        `rota` = painel_estado.ROTA_CONTA quando o erro veio do pedido da conta."""
        self._log("erro: %s %s" % (type(erro).__name__, getattr(erro, "dados", "")), "Warning")
        if isinstance(erro, SemConexao):
            self._mostrar_tela(painel_estado.TELA_A)
            self._mostrar_aviso(textos.ERRO_SESSAO)
        elif isinstance(erro, SemPermissaoDaEquipe):
            if self._acervo is not None:
                self._sair_do_acervo()
            self._mostrar_aviso(textos.EQUIPE_SO_PROFISSIONAL if erro.dados.get("estado") == "so_profissional"
                                else textos.EQUIPE_SEM_PERMISSAO)
        elif isinstance(erro, ContaErrada):
            self._mostrar_aviso(textos.ERRO_SERVIDOR.format(codigo="conta"))
        elif isinstance(erro, SemAcesso):
            # 0.1.10 (F1): recarregar a conta no máximo UMA vez; 403 de novo -> tela C, sem outro pedido.
            self._mostrar_aviso("")
            if self._sem_acesso.decidir(rota) == painel_estado.ACAO_RECARREGAR_CONTA:
                self.atualizar_tela()
            else:
                self._mostrar_tela_c(painel_estado.tela_do_sem_acesso(erro.estado))
        elif isinstance(erro, AtualizePlugin):
            self._mostrar_aviso(textos.ERRO_ATUALIZAR_PLUGIN)
        elif isinstance(erro, LimiteExcedido):
            self._mostrar_aviso(textos.ERRO_LIMITE)
        elif isinstance(erro, FilaCheia):
            self._mostrar_aviso(textos.ERRO_FILA_CHEIA)
        elif isinstance(erro, ErroRede):
            self._mostrar_aviso(textos.ERRO_REDE)
        elif isinstance(erro, ErroServidor):
            self._mostrar_aviso(textos.ERRO_SERVIDOR.format(codigo=erro.codigo))
        else:
            self._mostrar_aviso(textos.ERRO_SERVIDOR.format(codigo="?"))

    # ======================================================================
    # telas
    # ======================================================================
    def _mostrar_tela(self, nome):
        paginas = {painel_estado.TELA_A: self.pg_a, "aguardando": self.pg_aguardando,
                   painel_estado.TELA_C: self.pg_c, painel_estado.TELA_PRINCIPAL: self.pg_principal,
                   TELA_CONFIG: self.pg_config}
        self.pilha.setCurrentWidget(paginas[nome])
        self.nota_cofre.setText(self._texto_do_cofre())
        self.nota_cofre.setVisible(not self.demo)

    def _texto_do_cofre(self):
        if getattr(self, "_conectar_de_novo", False):
            return textos.A_CONECTAR_DE_NOVO
        tipo = cofre_sistema.escolher_cofre(
            sys.platform, isinstance(self.cofre, cofre_sistema.CofreLinux))
        if not getattr(self.cofre, "persistente", False):
            tipo = None
        return textos.nota_do_cofre(tipo)

    def _mostrar_tela_c(self, tela):
        """Tela C com os textos da tela (fechado ou só Profissional). Não faz pedido."""
        self.tela = tela
        conta = self.conta or {}
        nome = conta.get("nome") or ""
        email = conta.get("email") or ""
        titulo, t1, t2, botao, self.c_url = painel_estado.textos_da_tela_c(tela)
        self.c_titulo.setText(titulo)
        self.c_texto1.setText(t1)
        self.c_texto2.setText(t2)
        self.c_texto2.setVisible(bool(t2))
        self.c_botao.setText(botao)
        self.c_nome.setText(nome)
        self.c_email.setText(email)
        self.c_conta.setText(painel_estado.iniciais(nome, email))
        self.c_rodape.setText(textos.CONECTADO_COMO.format(email=email))
        self._mostrar_tela(painel_estado.TELA_C)

    def atualizar_tela(self):
        if not self.cliente.conectado():
            self.conta = None
            self._mostrar_tela(painel_estado.TELA_A)
            return
        try:
            with self._ocupado():
                self.conta = self.cliente.conta()
        except (ErroRede, ErroServidor) as erro:
            self._tratar_erro(erro, painel_estado.ROTA_CONTA)
            if isinstance(erro, (SemConexao, SemAcesso)):
                return
            if self.conta is None:
                return
        self._mostrar_aviso("")
        self.tela = painel_estado.decidir_tela(self.conta)
        nome = self.conta.get("nome") or ""
        email = self.conta.get("email") or ""
        if self.tela.nome == painel_estado.TELA_C:
            self._mostrar_tela_c(self.tela)
            return
        for partes in self._faixas_conta:          # 0.1.14 R2 (principal e Configurações)
            partes["nome"].setText(nome)
            partes["email"].setText(email)
            partes["botao"].setText(painel_estado.iniciais(nome, email))
            partes["faixa"].mostrar_pilula(self.tela.assinante)
        self.faixa_e.setText(self.tela.faixa or "")
        self.faixa_e.setVisible(bool(self.tela.faixa))
        self.equipe = contas.equipe_da_conta(self.conta)
        if contas.escolha_que_vale(self._acervo, self.equipe) != self._acervo:
            self._acervo = None         # saiu da equipe: a lista dele não fica na tela
            self.projetos = []
            self.combo_destino.clear()
        self._preencher_seletor()
        if self.pilha.currentWidget() is not self.pg_config:
            self._mostrar_tela(painel_estado.TELA_PRINCIPAL)
        self.carregar_projetos()
        if self._preparo_pendente is not None:          # 0.1.15 I4
            cid, destino = self._preparo_pendente
            self._preparo_pendente = None
            self.preparar_envio(cid, destino)
        elif self.abas.currentIndex() == 1:
            self._calcular_envio()

    # ======================================================================
    # conectar / desconectar
    # ======================================================================
    def conectar(self):
        self._mostrar_aviso("")
        self._conectar_de_novo = False
        self._verificador = pkce.gerar_verificador()
        state = pkce.gerar_state()
        desafio = pkce.desafio_s256(self._verificador)
        try:
            if self.demo:
                # P3a: o servidor exige porta 1024..65535 (E5); na demonstração
                # nada escuta nela, é só o número que vai no pedido.
                inicio = self.cliente.iniciar_conexao(desafio, state, 51234, self.computador)
                retorno = self.servidor_demo.aprovar_no_site(inicio["pedido"])
                caminho = retorno.split("127.0.0.1", 1)[1].split("/", 1)[1]
                code = pkce.conferir_retorno("GET /%s HTTP/1.1" % caminho, state)
                QMessageBox.information(self, textos.NOME, textos.DEMO_NAVEGADOR)
                self._recebeu_codigo(code)
                return
            from ..qgis_ponte.retorno_local import RetornoLocal
            self._cancelar_retorno()
            self._retorno = RetornoLocal(state, self)
            porta = self._retorno.iniciar()
            if not porta:
                self._cancelar_retorno()
                self._mostrar_aviso(textos.ERRO_REDE)
                return
            self._retorno.recebeu_codigo.connect(self._recebeu_codigo)
            self._retorno.falhou.connect(self._retorno_falhou)
            inicio = self.cliente.iniciar_conexao(desafio, state, porta, self.computador)
            url = inicio.get("url") or ""
            if not url.startswith(URL_SITE_PERMITIDA):
                self._cancelar_retorno()
                self._mostrar_aviso(textos.ERRO_SERVIDOR.format(codigo="url"))
                return
            QDesktopServices.openUrl(QUrl(url))
            self._mostrar_tela("aguardando")
        except (ErroRede, ErroServidor, pkce.RetornoInvalido) as erro:
            self._cancelar_retorno()
            self._tratar_erro(erro)

    def _recebeu_codigo(self, code):
        try:
            self.cliente.trocar_codigo(code, self._verificador)
        except (ErroRede, ErroServidor) as erro:
            self._tratar_erro(erro)
            self._mostrar_tela(painel_estado.TELA_A)
            return
        finally:
            self._verificador = None
            self._cancelar_retorno()
        self.atualizar_tela()

    def _retorno_falhou(self, motivo):
        self._cancelar_retorno()
        self._mostrar_tela(painel_estado.TELA_A)
        if motivo != "negado":
            self._mostrar_aviso(textos.ERRO_REDE)

    def _cancelar_retorno(self):
        if self._retorno is not None:
            self._retorno.fechar()
            self._retorno.deleteLater()
            self._retorno = None

    def _cancelar_conexao(self):
        self._cancelar_retorno()
        self._verificador = None
        self._mostrar_tela(painel_estado.TELA_A)

    def usar_codigo(self):
        sugestao = self.servidor_demo.gerar_codigo_reserva() if self.demo else ""
        normal = enum(QLineEdit, "EchoMode", "Normal")
        texto, ok = QInputDialog.getText(self, textos.CODIGO_TITULO, textos.CODIGO_TEXTO, normal, sugestao)
        if not ok:
            return
        codigo = pkce.normalizar_codigo(texto)
        if not codigo:
            self._mostrar_aviso(textos.CODIGO_INVALIDO)
            return
        try:
            self.cliente.conectar_por_codigo(codigo, self.computador)
        except (ErroRede, ErroServidor) as erro:
            if isinstance(erro, ErroServidor) and erro.codigo == 400:
                self._mostrar_aviso(textos.CODIGO_INVALIDO)
            else:
                self._tratar_erro(erro)
            return
        self._cancelar_retorno()
        self.atualizar_tela()

    def desconectar(self):
        self.cliente.desconectar()
        self.conta = None
        self.equipe = None
        self._acervo = None
        self._clientes = {}
        self.projetos = []
        self._lista_carregada = False
        self.combo_destino.clear()
        self._preencher_seletor()
        self._mostrar_tela(painel_estado.TELA_A)

    # ======================================================================
    # Meus projetos
    # ======================================================================
    def carregar_projetos(self):
        try:
            with self._ocupado():
                lista = self._lista_do_acervo()
                self.projetos = painel_estado.ordenar_projetos(lista)
        except (ErroRede, ErroServidor) as erro:
            self._tratar_erro(erro)
            return
        self._lista_carregada = True
        self._sem_acesso.deu_certo()
        self._desenhar_cartoes(recalcular=True)
        self._preencher_destinos()
        self._converter_grupos_novos()

    # ---- 0.1.11 L1/L2: a lista se atualiza sozinha -------------------------------
    def _visibilidade_mudou(self, visivel):
        if visivel:
            self.consultar_lista(painel_estado.MOTIVO_VISIVEL)

    def _estado_do_app_mudou(self, estado):
        if estado == enum(Qt, "ApplicationState", "ApplicationActive"):
            self.consultar_lista(painel_estado.MOTIVO_ATIVO)

    def consultar_lista(self, motivo):
        """Pergunta ao servidor se a lista mudou (304 = nada). Um pedido por vez.
        Consulta de fundo: sem cursor de espera; falta de rede só vai para o log."""
        na_principal = self.tela is not None and self.tela.nome == painel_estado.TELA_PRINCIPAL
        na_principal = na_principal and self.pilha.currentWidget() in (self.pg_principal, self.pg_config)
        if not painel_estado.deve_consultar(motivo, self._consultando, self.cliente.conectado(),
                                            na_principal, self.isVisible(),
                                            self.config.ler(configuracoes.ATUALIZAR_SOZINHA)):
            return
        if self._na_equipe:
            return                      # a lista da equipe vem com a conta (Recarregar)
        self._consultando = True
        acervo = self._acervo
        try:
            lista = self._cliente_de(contas.chave(self._membro, "")).projetos_se_mudou()
        except ErroRede as erro:
            self._log("lista (%s): %s" % (motivo, erro), "Warning")
            return
        except ErroServidor as erro:
            self._tratar_erro(erro)
            return
        finally:
            self._consultando = False
        if lista is None or acervo != self._acervo:     # trocou de acervo no meio do pedido
            return
        lista = contas.projetos_do_membro(lista, self._membro,
                                          self.equipe.nome(self._membro) if self._membro is not None else "")
        self._sem_acesso.deu_certo()
        self._lista_carregada = True
        self.projetos = painel_estado.ordenar_projetos(lista)
        self._desenhar_cartoes(manter_rolagem=True, recalcular=True)
        self._preencher_destinos()
        self._converter_grupos_novos()

    def _fechar_aviso_vazio(self):
        QSettings().setValue(CHAVE_VAZIO_FECHADO, painel_estado.assinatura_da_lista(self.projetos))
        self.aviso_vazio.setVisible(False)

    def _atualizar_aviso_vazio(self):
        fechado = QSettings().value(CHAVE_VAZIO_FECHADO, None)
        if self._acervo is not None:
            self.aviso_vazio.setVisible(False)
            return
        mostrar, fechado = painel_estado.aviso_de_vazio(self.projetos, fechado)
        if fechado is None:
            QSettings().remove(CHAVE_VAZIO_FECHADO)
        self.aviso_vazio.setVisible(mostrar)

    # ---- 0.1.15 I3: filtros e ordem -----------------------------------------------------
    def _filtro_escolhido(self, chave):
        self.config.gravar(configuracoes.FILTRO, chave)
        self._desenhar_cartoes(recalcular=chave == painel_estado.FILTRO_MUDANCAS)

    def _ordem_escolhida(self, chave):
        self.config.gravar(configuracoes.ORDEM, chave)
        self._mostrar_ordem()
        self._desenhar_cartoes()

    def _mostrar_ordem(self):
        ordem = self.config.ler(configuracoes.ORDEM)
        for chave, acao in self._acoes_ordem.items():
            acao.setChecked(chave == ordem)
        self.btn_ordem.setText(dict(textos.ORDEM_ROTULOS).get(ordem, ""))

    def _limpar_busca_ou_filtro(self):
        if self.busca.text().strip():
            self.busca.clear()
        else:
            self._botoes_filtro[painel_estado.FILTRO_TODOS].setChecked(True)
            self._filtro_escolhido(painel_estado.FILTRO_TODOS)

    def _mostrar_filtros(self, contagens, filtro):
        """ "Todos 3", "Abertos 1"… (a busca nunca é tocada aqui)."""
        rotulos = dict(textos.FILTRO_ROTULOS)
        for chave, n in contagens.items():
            self._botoes_filtro[chave].setText(textos.FILTRO_COM_NUMERO.format(rotulo=rotulos[chave], n=n))
            self._botoes_filtro[chave].setChecked(chave == filtro)

    def _mostrar_sem_resultado(self, estado):
        """Busca sem resultado ("Limpar busca") x filtro vazio ("Ver todos")."""
        sem_busca = estado == painel_estado.LISTA_FILTRO_VAZIO
        self.lbl_sem_resultado.setText(textos.FILTRO_SEM_RESULTADO if sem_busca else textos.BUSCA_SEM_RESULTADO)
        self.btn_sem_resultado.setText(textos.FILTRO_VER_TODOS if sem_busca else textos.LIMPAR_BUSCA)
        self.sem_resultado.setVisible(estado in (painel_estado.LISTA_SEM_RESULTADO, painel_estado.LISTA_FILTRO_VAZIO))

    def _ids_com_camada_mudada(self, abertos):
        """J1: os projetos ABERTOS com camada alterada ainda não enviada (a comparação
        da 0.1.13). Só quando a lista é redesenhada de verdade (nunca em laço)."""
        saida = set()
        for pid in abertos:
            try:
                if self.copia.base_valida(pid) and self._camadas_com_mudanca(
                        pid, ponte.camadas_vetoriais_do_projeto(pid)):
                    saida.add(pid)
            except Exception as erro:   # nunca impede a lista de aparecer
                self._log("com mudancas (%s): %s" % (pid, type(erro).__name__), "Warning")
        return saida

    def _desenhar_cartoes(self, manter_rolagem=False, recalcular=False):
        """L2: redesenha mantendo a busca (o texto não é tocado) e, quando a lista
        mudou sozinha, a rolagem. O aviso de lista vazia segue a regra da 0.1.8.
        0.1.15: filtro + busca + ordem; "Com mudanças" é recalculado só com
        `recalcular` (lista nova, projeto aberto/atualizado, clique no filtro)."""
        barra = self.rolagem_cartoes.verticalScrollBar()
        posicao = barra.value()
        self._atualizar_aviso_vazio()
        _limpar_layout(self.lista_cartoes)
        self._caixas_visiveis = {}
        self._quadro_filtros.setVisible(not self._na_equipe)
        self.btn_ordem.setVisible(not self._na_equipe)
        if self._na_equipe:
            self._desenhar_equipe()
            self.lista_cartoes.addStretch(1)
            if manter_rolagem:
                QTimer.singleShot(0, lambda: barra.setValue(min(posicao, barra.maximum())))
            return
        ids = set(p.get("id") for p in self.projetos)
        abertos = ponte.projetos_abertos() & ids
        if recalcular or self._mudancas is None:
            self._mudancas = self._ids_com_camada_mudada(abertos)
        manifestos = dict((p.get("id"), self.copia.ler_manifesto(p.get("id"))) for p in self.projetos)
        mudancas = painel_estado.com_mudancas(self.projetos, abertos, self._mudancas, manifestos)
        filtro = self.config.ler(configuracoes.FILTRO)
        self._mostrar_filtros(painel_estado.contagens_por_filtro(self.projetos, abertos, mudancas), filtro)
        hoje = datetime.date.today()
        busca = self.busca.text()
        mostrados = painel_estado.lista_mostrada(self.projetos, busca, filtro, self.config.ler(configuracoes.ORDEM),
                                                 abertos, mudancas)
        if filtro in (painel_estado.FILTRO_TODOS, painel_estado.FILTRO_ABERTOS):
            for g in painel_estado.filtrar_projetos(self._grupos_novos(), busca):      # 0.1.14 N1
                if novo_projeto.cartao_do_grupo_novo(g["estado"]):
                    self.lista_cartoes.addWidget(self._quadro_grupo_novo(g))
        for p in mostrados:
            self.lista_cartoes.addWidget(self._cartao(p, p["id"] in abertos, hoje))
        self._mostrar_sem_resultado(painel_estado.estado_da_lista(len(self.projetos), len(mostrados), busca, filtro))
        if self._membro is not None and self._lista_carregada and not self.projetos:
            self.lista_cartoes.addWidget(_rotulo(textos.EQUIPE_ACERVO_VAZIO, "fmData"))
        self.lista_cartoes.addStretch(1)
        if manter_rolagem:
            QTimer.singleShot(0, lambda: barra.setValue(min(posicao, barra.maximum())))

    def _cartao(self, p, aberto, hoje):
        """R3 (mockup A): pasta + nome; contagens com ícones finos; "Atualizado <data>";
        aberto = fundo verde-claro, "✓ Aberto no QGIS" e "Atualizar" com contorno;
        os outros com o botão cheio "Abrir no QGIS". 0.1.15 I1: clicar no card (fora dos
        botões) mostra as camadas dentro dele; "Mostrar menos" fecha."""
        pid = p["id"]
        expandido = pid in self._expandidos and (aberto or pid in self._escolha)
        destino = {"sem_projeto": True} if p.get("sem_projeto") else {"projeto_id": pid}
        quadro = _Cartao(lambda pr=p: self._alternar_camadas(pr),
                         ao_soltar=lambda cid, d=destino: self.preparar_envio(cid, d), aceita=self._camada_aceita)
        quadro.setObjectName("fmCartaoAberto" if aberto else "fmCartao")
        quadro.setProperty("projeto_id", pid)
        quadro.setToolTip(textos.SOLTE_AQUI)
        # 0.1.11 F2: a altura vem do conteúdo (os rótulos com quebra de linha):
        # o cartão nunca fica menor que o texto dele.
        quadro.setSizePolicy(enum(QSizePolicy, "Policy", "Preferred"), enum(QSizePolicy, "Policy", "Minimum"))
        c = QVBoxLayout(quadro)
        c.setContentsMargins(12, 11, 12, 11)
        c.setSpacing(6)
        recuo = 23                  # o texto alinha depois do ícone da pasta
        linha = QHBoxLayout()
        linha.setSpacing(7)
        linha.addWidget(self._icone_rotulo("sem_projeto.svg" if p.get("sem_projeto") else "pasta.svg"), 0,
                        enum(Qt, "AlignmentFlag", "AlignTop"))
        nome_do_cartao = contas.nome_no_qgis(p) if self._na_equipe else p.get("nome") or ""
        linha.addWidget(_rotulo(nome_do_cartao, "fmNome"), 1)
        manifesto = self.copia.ler_manifesto(pid)
        if painel_estado.mudou(p, manifesto):
            linha.addWidget(_rotulo(textos.CARTAO_MUDOU, "fmMudou", quebra=False), 0,
                            enum(Qt, "AlignmentFlag", "AlignTop"))
        self._por_menu_do_cartao(linha, p, aberto)
        c.addLayout(linha)
        itens = painel_estado.itens_de_contagem(p.get("contagens"))
        if itens:                   # sem contagem positiva: nenhuma linha (nunca "0 pontos")
            caixa = _CaixaFluxo(espaco_h=12, espaco_v=4)
            caixa.fluxo.setContentsMargins(recuo, 0, 0, 0)
            for icone, texto in itens:
                caixa.addWidget(self._contagem(icone, texto))
            c.addWidget(caixa)
        texto_mapas = mapas.texto_mapas(p.get("mapas"), p.get("mapas_bytes"))      # 0.1.11 M1
        for texto in ([texto_mapas] if texto_mapas else []):
            rotulo = _rotulo(texto, "fmContagem")
            rotulo.setContentsMargins(recuo, 0, 0, 0)
            c.addWidget(rotulo)
        for nome in self._sem_nuvem.get(pid, []) if aberto else []:
            linha_sem = _rotulo(textos.MAPA_SEM_NUVEM_LINHA.format(nome=nome, aviso=textos.MAPA_SEM_NUVEM))
            linha_sem.setProperty("estilo", painel_estado.ESTILO_AVISO)
            c.addWidget(linha_sem)
        if p.get("sem_projeto"):
            data = textos.SEM_PROJETO_SUB
        else:
            data = painel_estado.texto_atualizado(p.get("atualizado_em"), p.get("aparelho"), hoje)
        if expandido:
            self._camadas_no_cartao(c, p, aberto, data)
            return quadro
        pe = QHBoxLayout()
        pe.setContentsMargins(recuo, 2, 0, 0)
        pe.setSpacing(8)
        coluna = QVBoxLayout()
        coluna.setSpacing(3)
        coluna.addWidget(_rotulo(data, "fmData"))
        if aberto:
            coluna.addWidget(_rotulo(textos.CARTAO_ABERTO, "fmAberto", quebra=False))
        pe.addLayout(coluna, 1)
        if aberto:
            botao = _botao(textos.BOTAO_ATUALIZAR, "fmContorno", lambda _=False, pr=p: self.atualizar_projeto(pr))
        else:
            botao = _botao(textos.BOTAO_ABRIR, "fmPrimario", lambda _=False, pr=p: self._clicou_abrir(pr))
        pe.addWidget(botao, 0, enum(Qt, "AlignmentFlag", "AlignBottom"))
        c.addLayout(pe)
        ver = self._link_seta(textos.VER_CAMADAS, "seta_suave.svg", lambda _=False, pr=p: self._alternar_camadas(pr))
        ver_linha = QHBoxLayout()
        ver_linha.setContentsMargins(recuo - 6, 0, 0, 0)
        ver_linha.addWidget(ver)
        ver_linha.addStretch(1)
        c.addLayout(ver_linha)
        return quadro

    _ICONES_DO_MENU = {"abrir": "pasta.svg", "aproximar": "lupa_mais.svg", "mostrar": "olho.svg",
                       "escolher": "camadas.svg", "atualizar": "recarregar_menu.svg", "web": "globo.svg",
                       "salvar": "baixar.svg", "fechar": "fechar.svg"}

    def _por_menu_do_cartao(self, linha, p, aberto):
        """0.1.15 I2: o menu ⋮ do card (aberto x fechado), com o visual dos menus da 0.1.14."""
        botao = QToolButton()
        botao.setObjectName("fmMenuCartao")
        botao.setIcon(self._icone_svg("tres_pontos.svg"))
        botao.setIconSize(QSize(16, 16))
        if botao.icon().isNull():
            botao.setText("\u22ee")
        botao.setFixedSize(24, 20)          # da altura do nome: a pasta e o nome ficam alinhados
        botao.setToolTip(textos.MENU_PROJETO_DICA)
        botao.setAccessibleName("%s: %s" % (textos.MENU_PROJETO_DICA, p.get("nome") or ""))
        botao.setCursor(enum(Qt, "CursorShape", "PointingHandCursor"))
        botao.setPopupMode(enum(QToolButton, "ToolButtonPopupMode", "InstantPopup"))
        menu = QMenu(botao)
        menu.setStyleSheet(self._folha)
        acoes = {"abrir": lambda pr=p: self._clicou_abrir(pr),
                 "aproximar": lambda pr=p: self._aproximar_projeto(pr["id"]),
                 "mostrar": lambda pr=p: self._mostrar_ou_ocultar(pr["id"]),
                 "escolher": lambda pr=p: self._escolher_camadas(pr),
                 "atualizar": lambda pr=p: self.atualizar_projeto(pr),
                 "web": lambda pr=p: QDesktopServices.openUrl(QUrl(painel_estado.endereco_web(pr))),
                 "salvar": lambda pr=p: self._salvar_copia(pr), "fechar": lambda pr=p: self._fechar_do_qgis(pr)}
        for item in painel_estado.itens_do_menu(aberto):
            if item is None:
                menu.addSeparator()
                continue
            acao = QAction(self._icone_svg(self._ICONES_DO_MENU[item]), textos.MENU_ITENS[item], menu)
            acao.triggered.connect(lambda _=False, f=acoes[item]: QTimer.singleShot(0, f))
            menu.addAction(acao)
        botao.setMenu(menu)
        linha.addWidget(botao, 0, enum(Qt, "AlignmentFlag", "AlignTop"))
        return botao

    # ---- 0.1.15 I2/J2/J3: ações do menu ⋮ --------------------------------------------------
    def _escolher_camadas(self, p):
        pid = p["id"]
        if pid in ponte.projetos_abertos():
            self._expandidos.add(pid)
            self._desenhar_cartoes(manter_rolagem=True)
        elif pid in self._escolha:
            self._expandidos.add(pid)
            self._desenhar_cartoes(manter_rolagem=True)
        else:
            self._ver_camadas(p)

    def _mostrar_ou_ocultar(self, pid):
        camadas = ponte.camadas_do_grupo(pid)
        mostrar = painel_estado.mostrar_todas([ponte.esta_visivel(c) for c in camadas])
        for camada in camadas:
            ponte.mostrar_camada(camada, mostrar)

    def _pendencias(self, pid):
        """Nomes das camadas do projeto com edição aberta ou mudança ainda não enviada."""
        pendentes = [c.name() for c in ponte.com_edicao_pendente(pid)]
        if self.copia.base_valida(pid):
            pendentes += [c.name() for c in self._camadas_com_mudanca(pid, ponte.camadas_vetoriais_do_projeto(pid))]
        return sorted(set(pendentes))

    def _salvar_copia(self, p):
        """J2: salva a VERSÃO DA CONTA (a cópia-base) num arquivo escolhido pela pessoa.
        Fechado: baixa antes, se a conta mudou. Nunca escreve na base nem na de trabalho."""
        pid = p["id"]
        nome = p.get("nome") or pid
        aberto = pid in ponte.projetos_abertos()
        if aberto:
            if not self.copia.base_valida(pid):
                self._mostrar_aviso(textos.SALVAR_COPIA_FALHOU)
                return
        elif not self._baixar_base(p):
            return
        pendente = bool(aberto and self._pendencias(pid))
        titulo = painel_estado.titulo_salvar_copia(nome, pendente)
        sugestao = os.path.join(QDir.homePath(), nome_seguro(nome) + ".gpkg")
        destino, _filtro = QFileDialog.getSaveFileName(self, titulo, sugestao, textos.SALVAR_COPIA_FILTRO)
        if not destino:
            return
        proibidos = [self.copia.caminho_base(pid), self.copia.caminho_trabalho(pid, nome)]
        try:
            final = salvar_copia(self.copia.caminho_base(pid), destino, proibidos,
                                 (self.copia.ler_manifesto(pid) or {}).get("hash"))
        except ValueError:
            self._mostrar_aviso(textos.SALVAR_COPIA_PROIBIDA)
            return
        except (OSError, ErroIntegridade) as erro:
            self._log("salvar copia: %s" % erro, "Warning")
            self._mostrar_aviso(textos.SALVAR_COPIA_FALHOU)
            return
        texto = textos.SALVAR_COPIA_OK.format(caminho=final)
        self._mensagem(texto + (" " + textos.SALVAR_COPIA_AVISO if pendente else ""), "Success")

    def _fechar_do_qgis(self, p):
        """J3: tira o projeto do QGIS (ponte.fechar_projeto: camada da pessoa no grupo vai
        para a raiz). Com mudança não enviada, pergunta antes."""
        pid = p["id"]
        pendentes = self._pendencias(pid)
        if pendentes:
            sim = enum(QMessageBox, "StandardButton", "Yes")
            nao = enum(QMessageBox, "StandardButton", "No")
            texto = "\n".join(textos.FECHAR_COM_PENDENCIA.format(camada=n) for n in pendentes)
            if QMessageBox.question(self, textos.NOME, texto + "\n\n" + textos.FECHAR_MESMO_ASSIM, sim | nao,
                                    nao) != sim:
                return
        ponte.fechar_projeto(pid)
        self._sem_nuvem.pop(pid, None)
        self._expandidos.discard(pid)
        self._log("projeto fechado do QGIS: %s" % pid)
        self._mensagem(textos.FECHADO.format(nome=p.get("nome") or pid))
        self._desenhar_cartoes(manter_rolagem=True, recalcular=True)

    def _link_seta(self, texto, icone, acao):
        """ "⌄ Ver camadas" / "⌃ Mostrar menos": link suave com a seta antes do texto."""
        link = _botao(texto, "fmLinkSuave", acao)
        link.setIcon(self._icone_svg(icone))
        link.setIconSize(QSize(12, 12))
        return link

    # ---- 0.1.15 I1: lista de camadas dentro do card -----------------------------------------
    def _alternar_camadas(self, p):
        pid = p["id"]
        if pid in self._expandidos:
            self._expandidos.discard(pid)
            self._escolha.pop(pid, None)
            self._desenhar_cartoes(manter_rolagem=True)
            return
        if pid in ponte.projetos_abertos() or pid in self._escolha:
            self._expandidos.add(pid)
            self._desenhar_cartoes(manter_rolagem=True)
            return
        self._ver_camadas(p)

    def _clicou_abrir(self, p):
        """ "Abrir no QGIS": com "Abrir todas as camadas" desligado (I5), mostra a lista
        para escolher (o mesmo fluxo do "Ver camadas")."""
        if configuracoes.abrir_escolhendo(self.config):
            self._ver_camadas(p)
        else:
            self.abrir_projeto(p)

    def _ver_camadas(self, p):
        """Projeto FECHADO: baixa o .gpkg como sempre e lista as camadas, todas marcadas."""
        pid = p["id"]
        if not self._baixar_base(p):
            return
        try:
            camadas = gpkg.ordem_desenho(gpkg.listar_camadas(self.copia.caminho_base(pid)))
        except (sqlite3.Error, OSError, IOError) as erro:
            self._log("lista de camadas: %s" % erro, "Warning")
            self._mostrar_aviso(textos.ERRO_ARQUIVO_EM_USO)
            return
        self._escolha[pid] = {"camadas": camadas, "marcadas": set(c["tabela"] for c in camadas)}
        self._expandidos.add(pid)
        self._desenhar_cartoes(manter_rolagem=True)

    def _camadas_no_cartao(self, c, p, aberto, data):
        bloco = _Bloco()
        col = QVBoxLayout(bloco)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(6)
        col.addWidget(self._fio())
        if aberto:
            self._linhas_abertas(col, p)
            acoes = QHBoxLayout()
            acoes.setSpacing(8)
            aproximar = _botao(textos.APROXIMAR_PROJETO, "fmLinkForte", lambda _=False, pid=p["id"]:
                               self._aproximar_projeto(pid))
            aproximar.setIcon(self._icone_svg("lupa_mais.svg"))
            aproximar.setIconSize(QSize(16, 16))
            acoes.addWidget(aproximar)
            acoes.addStretch(1)
            acoes.addWidget(_botao(textos.BOTAO_ATUALIZAR, "fmContorno", lambda _=False, pr=p:
                                   self.atualizar_projeto(pr)))
            col.addLayout(acoes)
            col.addWidget(_rotulo(textos.CARTAO_ABERTO_ATUALIZADO.format(atualizado=data), "fmAberto"))
        else:
            botao = self._linhas_escolha(col, p)
            col.addWidget(botao)
            col.addWidget(_rotulo(data, "fmData"))
        menos = QHBoxLayout()
        menos.addStretch(1)
        menos.addWidget(self._link_seta(textos.MOSTRAR_MENOS, "seta_cima_suave.svg",
                                        lambda _=False, pr=p: self._alternar_camadas(pr)))
        menos.addStretch(1)
        col.addLayout(menos)
        c.addWidget(bloco)

    def _linha_camada(self, col, icone, nome, marcada, ao_mudar, protegida=False, fora=False, conta=None,
                      ao_aproximar=None):
        """Caixa · ícone · nome (e "🔒 só leitura") · quantidade · lupa."""
        linha = QHBoxLayout()
        linha.setSpacing(8)
        chk = QCheckBox()
        chk.setAccessibleName(nome)
        chk.setChecked(marcada)
        chk.toggled.connect(ao_mudar)
        linha.addWidget(chk, 0, enum(Qt, "AlignmentFlag", "AlignTop"))
        if icone:
            linha.addWidget(self._icone_rotulo(icone + ".svg", 14), 0, enum(Qt, "AlignmentFlag", "AlignTop"))
        nomes = QVBoxLayout()
        nomes.setSpacing(1)
        rotulo = _RotuloDaCaixa(nome, chk)
        rotulo.setObjectName("fmCamadaFora" if fora else "fmCamada")
        nomes.addWidget(rotulo)
        if protegida or fora:
            sub = QHBoxLayout()
            sub.setSpacing(4)
            if protegida:
                sub.addWidget(self._icone_rotulo("cadeado.svg", 12))
            sub.addWidget(_rotulo(textos.CAMADA_SO_LEITURA if protegida and not fora else textos.CAMADA_NAO_ABERTA,
                                  "fmCamadaConta"), 1)
            nomes.addLayout(sub)
        linha.addLayout(nomes, 1)
        if conta is not None:
            linha.addWidget(_rotulo(str(conta), "fmCamadaConta", quebra=False), 0,
                            enum(Qt, "AlignmentFlag", "AlignTop"))
        if ao_aproximar is not None:
            lupa = QToolButton()
            lupa.setObjectName("fmLupa")
            lupa.setIcon(self._icone_svg("lupa_mais.svg"))
            lupa.setIconSize(QSize(16, 16))
            lupa.setToolTip(textos.APROXIMAR_CAMADA)
            lupa.setAccessibleName("%s %s" % (textos.APROXIMAR_CAMADA, nome))
            lupa.setCursor(enum(Qt, "CursorShape", "PointingHandCursor"))
            lupa.clicked.connect(ao_aproximar)
            linha.addWidget(lupa, 0, enum(Qt, "AlignmentFlag", "AlignTop"))
        col.addLayout(linha)
        return chk

    def _linhas_abertas(self, col, p):
        """Projeto ABERTO: as camadas do grupo; a caixa = visível no QGIS (nos dois sentidos).
        Tabela que a pessoa não abriu aparece sem marcar: marcar abre."""
        pid = p["id"]
        caminho = self.copia.caminho_trabalho(pid, p.get("nome") or pid)
        try:
            tabelas = gpkg.ordem_desenho(gpkg.listar_camadas(caminho)) if os.path.isfile(caminho) else []
        except (sqlite3.Error, OSError, IOError) as erro:
            self._log("camadas do card: %s" % erro, "Warning")
            tabelas = []
        abertas = {}
        for camada in ponte.camadas_do_grupo(pid):
            n, tipo = ponte.contagem_da_camada(camada)
            abertas[camada.customProperty(ponte.PROP_TABELA) or camada.id()] = {
                "camada": camada, "nome": ponte.nome_limpo(camada), "n": n, "icone": tipo,
                "protegida": bool(int(camada.customProperty(ponte.PROP_PROTEGIDA) or 0))}
        for lin in painel_estado.linhas_de_camadas(tabelas, abertas):
            info = lin["info"]
            if lin["aberta"]:
                camada = info["camada"]
                chk = self._linha_camada(
                    col, lin["icone"] or info.get("icone"), info["nome"], ponte.esta_visivel(camada),
                    lambda v, cm=camada: ponte.mostrar_camada(cm, v), protegida=lin["protegida"], conta=info["n"],
                    ao_aproximar=lambda _=False, cm=camada: self._aproximar([cm]))
                self._caixas_visiveis[camada.id()] = chk
            else:
                self._linha_camada(col, lin["icone"], lin["nome"], False,
                                   lambda v, pr=p, tb=lin["tabela"]: v and self._abrir_tabela(pr, tb),
                                   protegida=lin["protegida"], fora=True)

    def _linhas_escolha(self, col, p):
        """Projeto FECHADO depois do "Ver camadas": caixas (todas marcadas) e "Abrir as
        marcadas no QGIS". -> o botão"""
        escolha = self._escolha[p["id"]]
        botao = _botao(textos.ABRIR_MARCADAS, "fmPrimario")

        def mudou(tabela, marcada):
            (escolha["marcadas"].add if marcada else escolha["marcadas"].discard)(tabela)
            botao.setEnabled(painel_estado.tabelas_escolhidas(escolha["camadas"], escolha["marcadas"]) != [])

        for cam in escolha["camadas"]:
            self._linha_camada(col, painel_estado.icone_do_tipo(cam.get("tipo_geom")), cam.get("nome") or cam["tabela"],
                               cam["tabela"] in escolha["marcadas"], lambda v, tb=cam["tabela"]: mudou(tb, v),
                               protegida=bool(cam.get("protegida")))
        botao.setEnabled(painel_estado.tabelas_escolhidas(escolha["camadas"], escolha["marcadas"]) != [])
        botao.clicked.connect(lambda _=False, pr=p: self._abrir_marcadas(pr))
        return botao

    def _abrir_marcadas(self, p):
        escolha = self._escolha.get(p["id"])
        if not escolha:
            return
        tabelas = painel_estado.tabelas_escolhidas(escolha["camadas"], escolha["marcadas"])
        if tabelas == []:
            return
        if self.abrir_projeto(p, tabelas) or p["id"] in ponte.projetos_abertos():
            self._escolha.pop(p["id"], None)
            self._expandidos.add(p["id"])
            self._desenhar_cartoes(manter_rolagem=True)

    def _abrir_tabela(self, p, tabela):
        """Projeto aberto: marcar uma camada que não tinha sido aberta abre só ela."""
        pid = p["id"]
        caminho = self.copia.caminho_trabalho(pid, p.get("nome") or pid)
        try:
            estilos = gpkg.limpar_estilos_inseguros(caminho)       # S1 (de novo: nada muda se já limpo)
            camada = ponte.adicionar_camada(caminho, pid, tabela, estilos["sem_estilo"],
                                            configuracoes.estilo_do_qgis(self.config))
        except (sqlite3.Error, OSError, IOError) as erro:
            self._log("abrir camada %s: %s" % (tabela, erro), "Warning")
            camada = None
        if camada is None:
            self._mostrar_aviso(textos.CAMADA_NAO_ABRIU.format(nome=tabela))
        self._marcar_redesenho()

    def _aproximar(self, camadas):
        canvas = self.iface.mapCanvas()
        crs = canvas.mapSettings().destinationCrs() if canvas is not None else None
        caixa = painel_estado.somar_extensoes([ponte.caixa_no_mapa(cm, crs) for cm in camadas])
        ponte.aproximar(canvas, caixa)

    def _aproximar_projeto(self, pid):
        self._aproximar(ponte.camadas_do_grupo(pid))

    def _contagem(self, icone, texto):
        """ "44 pontos" com o ícone fino (ponto, linha, área); os outros tipos só texto."""
        w = QWidget()
        w.setObjectName("fmTransparente")
        lin = QHBoxLayout(w)
        lin.setContentsMargins(0, 0, 0, 0)
        lin.setSpacing(4)
        if icone:
            lin.addWidget(self._icone_rotulo(icone + ".svg", 14))
        lin.addWidget(_rotulo(texto, "fmContagem", quebra=False))
        return w

    def _baixar_base(self, p):
        """Baixa o .gpkg da conta se mudou (a cópia-base). True = a base está boa."""
        pid = p["id"]
        try:
            hash_local = (self.copia.ler_manifesto(pid) or {}).get("hash") if self.copia.base_valida(pid) else None
            with self._ocupado():
                dados, etag = self._cliente_de(pid).baixar_gpkg(contas.projeto_de(pid), hash_local)
            if dados is not None:
                self.copia.gravar_base(pid, dados, p.get("nome"), p.get("hash") or etag, _agora_iso())
        except (ErroRede, ErroServidor) as erro:
            self._tratar_erro(erro)
            return False
        except ErroIntegridade:
            self._mostrar_aviso(textos.ERRO_SERVIDOR.format(codigo="hash"))
            return False
        except OSError as erro:
            self._log("erro ao gravar a base: %s" % erro, "Warning")
            self._mostrar_aviso(textos.ERRO_ARQUIVO_EM_USO)
            return False
        return True

    def abrir_projeto(self, p, tabelas=None, equipe=None):
        """Baixa (se mudou) e abre. True só se a cópia de trabalho foi refeita.
        0.1.15 I1: `tabelas` = só essas entram no grupo (None = todas)."""
        pid = p["id"]
        nome = p.get("nome") or pid
        if not self._baixar_base(p):
            return False
        equipe = equipe or ponte.equipe_do_projeto(pid)       # 0.1.16: atualizar mantém o subgrupo
        ponte.fechar_projeto(pid)
        refeita = True
        try:
            caminho = self.copia.criar_copia_trabalho(pid, nome)
        except OSError as erro:
            self._log("erro ao refazer a cópia de trabalho: %s" % erro, "Warning")
            self._mostrar_aviso(textos.ERRO_ARQUIVO_EM_USO)
            caminho = self.copia.caminho_trabalho(pid, nome)
            refeita = False
            if not os.path.isfile(caminho):
                self._desenhar_cartoes()
                return False
        # S1: a simbologia do .gpkg é conferida ANTES de abrir; a que não for
        # segura sai da cópia de trabalho (a cópia-base não muda). Sem conseguir
        # conferir, não abre (o QGIS aplicaria o estilo sozinho).
        try:
            estilos = gpkg.limpar_estilos_inseguros(caminho)
        except (sqlite3.Error, OSError) as erro:
            self._log("erro ao conferir a simbologia: %s" % erro, "Warning")
            self._mostrar_aviso(textos.ERRO_ARQUIVO_EM_USO)
            self._desenhar_cartoes()
            return False
        rotulo = p.get("membro_nome") if equipe else contas.nome_no_qgis(p)
        ponte.abrir_projeto(caminho, rotulo or nome, pid, estilos["sem_estilo"], tabelas,
                            configuracoes.estilo_do_qgis(self.config), equipe)
        if estilos["ignoradas"]:
            nomes = dict((c["tabela"], c["nome"]) for c in gpkg.listar_camadas(caminho))
            aviso = textos.aviso_estilo_ignorado([nomes.get(t, t) for t, _m in estilos["ignoradas"]])
            self._log("simbologia ignorada por segurança: %s" % "; ".join(
                "%s (%s)" % (t, m) for t, m in estilos["ignoradas"]), "Warning")
            self._mostrar_aviso(aviso)
        self._log("projeto aberto: %s" % pid)
        if configuracoes.deve_trazer_mapas(self.config):      # 0.1.15 I5
            self._abrir_mapas(p)
        self._desenhar_cartoes(recalcular=True)
        return refeita

    def _camadas_com_mudanca(self, pid, camadas, estados=None):
        """As camadas (vetoriais) que mudaram em relação à cópia-base do projeto `pid`
        (a mesma comparação do envio). `estados` None = lidos do envio, sem gravar."""
        if estados is None:
            estados = self._ler_envio(pid)[0]
        linhas = self._comparar_camadas(camadas, pid, estados)
        return [lin["camada"] for lin in linhas if lin["resultado"] is not None and lin["resultado"].tem_mudancas()]

    def atualizar_projeto(self, p):
        pid = p["id"]
        pendentes = [c.name() for c in ponte.com_edicao_pendente(pid)]
        destino_chave = pid
        estados, registro = self._ler_envio(destino_chave)
        pendentes += [c.name() for c in self._camadas_com_mudanca(pid, ponte.camadas_vetoriais_do_projeto(pid),
                                                                  estados)]
        if pendentes:
            sim = enum(QMessageBox, "StandardButton", "Yes")
            nao = enum(QMessageBox, "StandardButton", "No")
            texto = "\n".join(textos.ATUALIZAR_COM_PENDENCIA.format(camada=n) for n in sorted(set(pendentes)))
            pergunta = texto + "\n\n" + textos.ATUALIZAR_MESMO_ASSIM
            if QMessageBox.question(self, textos.NOME, pergunta, sim | nao, nao) != sim:
                return
        self._atualizar_situacao_lotes(registro, pid)
        aplicados = [i for i, d in registro.aceitos.items() if d.get("situacao") == "aplicado"]
        # 0.1.15 I1: quem abriu só algumas camadas continua com as mesmas depois de atualizar.
        reabrir = None
        caminho = self.copia.caminho_trabalho(pid, p.get("nome") or pid)
        try:
            if os.path.isfile(caminho):
                no_grupo = [c.customProperty(ponte.PROP_TABELA) for c in ponte.camadas_do_grupo(pid)]
                reabrir = painel_estado.tabelas_para_reabrir(gpkg.listar_camadas(caminho), no_grupo)
        except (sqlite3.Error, OSError, IOError):
            reabrir = None
        # P1b Q-14: só esquece o que foi enviado DEPOIS que a base nova entrou;
        # se a troca falhar, o envio guardado continua valendo (nada sai em dobro).
        if not self.abrir_projeto(p, reabrir):
            self._gravar_envio(destino_chave, estados, registro)
            return
        for estado in estados.values():
            limpar_apos_atualizar(estado, aplicados)
        self._gravar_envio(destino_chave, estados, registro)

    # ======================================================================
    # 0.1.11 M2: mapas do projeto (só leitura) — fila de uma transferência por vez
    # ======================================================================
    def _pasta_mapas(self):
        pasta = os.path.join(self.pasta_dados, "mapas")
        if not os.path.isdir(pasta):
            os.makedirs(pasta)
        return pasta

    def _caminho_local(self, mapa):
        original = mapas.arquivo_original(mapa)
        return os.path.join(self._pasta_mapas(), mapas.nome_no_computador(original["sha256"], mapa.get("tipo")))

    def _abrir_mapas(self, p):
        """Depois do .gpkg: o que está no computador entra na hora; o que falta vai
        para a fila (QgsTask); o que não está na nuvem vira uma linha com aviso."""
        pid = p["id"]
        try:
            with self._ocupado():
                lista = self._cliente_de(pid).mapas_do_projeto(contas.projeto_de(pid))
        except (ErroRede, ErroServidor) as erro:
            self._tratar_erro(erro)
            return
        self._sem_nuvem[pid] = []
        baixar = []
        for mapa in lista:
            original = mapas.arquivo_original(mapa)
            caminho = self._caminho_local(mapa) if original else None
            pronto = bool(caminho and os.path.isfile(caminho)
                          and os.path.getsize(caminho) == int(original.get("tamanho") or -1))
            decisao = mapas.decidir_mapa(mapa, pronto)
            if decisao == mapas.SEM_NUVEM:
                self._sem_nuvem[pid].append(mapa.get("nome") or "")
            elif decisao == mapas.JA_NO_COMPUTADOR:
                self._por_no_qgis(pid, mapa, caminho)
            elif decisao == mapas.BAIXAR:
                baixar.append(mapa)
        for i, mapa in enumerate(baixar, 1):
            self._enfileirar(lambda mp=mapa, i=i, n=len(baixar): self._baixar_mapa(pid, mp, i, n))

    def _por_no_qgis(self, pid, mapa, caminho):
        original = mapas.arquivo_original(mapa)
        nome = mapa.get("nome") or mapa.get("tipo") or ""
        tipo, pasta_da_imagem = mapa.get("tipo"), os.path.join(self._pasta_mapas(), original["sha256"])
        try:
            arquivo = mapas.preparar_para_abrir(tipo, caminho, pasta_da_imagem)
            if not mapas_qgis.leitor_permitido(arquivo):
                mapas.apagar_copia(tipo, caminho, pasta_da_imagem)
                raise mapas.TipoInesperado("o QGIS abriria com outro leitor")
            camada = mapas_qgis.adicionar_mapa(pid, nome, arquivo, original["sha256"])
        except mapas.TipoInesperado as erro:
            self._log("mapa %s: %s" % (nome, erro), "Warning")
            self._mostrar_aviso(textos.MAPA_TIPO_INESPERADO.format(nome=nome))
            return
        except (OSError, ValueError) as erro:
            self._log("mapa %s: %s" % (nome, erro), "Warning")
            camada = None
        if camada is None:
            self._mostrar_aviso(textos.MAPA_NAO_ABRIU.format(nome=nome))
        elif not camada.crs().isValid():
            self._mostrar_aviso(textos.MAPA_SEM_SISTEMA.format(nome=nome))

    def _enfileirar(self, trabalho):
        self._fila.append(trabalho)
        if not self._trabalhando:
            self._proximo()

    def _proximo(self):
        """Cada trabalho da fila chama _proximo() no fim (deu certo ou não)."""
        self._tarefa = None
        if self._encerrado or not self._fila:
            self._trabalhando = False
            self._fila = []
            self.quadro_transferencia.hide()
            return
        self._trabalhando = True
        QTimer.singleShot(0, self._fila.pop(0))

    def _em_segundo_plano(self, descricao, funcao, ao_terminar):
        self.lbl_transferencia.setText(descricao)
        self.btn_cancelar.setEnabled(True)
        self.quadro_transferencia.show()

        def fim(ok, resultado, erro):
            self._tarefa = None
            if self._encerrado:
                return
            ao_terminar(ok, resultado, erro)

        self._tarefa = mapas_qgis.TarefaFuncao(descricao, funcao, fim)
        self._tarefa.progressChanged.connect(lambda p: self._andou(descricao, p))
        QgsApplication.taskManager().addTask(self._tarefa)

    def _andou(self, descricao, parte):
        if self._tarefa is not None and self.btn_cancelar.isEnabled() and parte >= 1:
            self.lbl_transferencia.setText("%s %d%%" % (descricao, int(parte)))

    def _cancelar_transferencia(self):
        """Para o que está andando; o resto da fila segue."""
        if self._tarefa is not None:
            self.btn_cancelar.setEnabled(False)
            self._tarefa.cancel()

    def _baixar_mapa(self, pid, mapa, i, n):
        original = mapas.arquivo_original(mapa)
        sha, tamanho = original["sha256"], int(original.get("tamanho") or 0)
        nome = mapa.get("nome") or mapa.get("tipo") or ""
        if mapas_qgis.grupo_do_projeto(pid) is None:      # o projeto saiu do QGIS no meio
            self._proximo()
            return
        if not mapas.cabe_no_disco(tamanho, shutil.disk_usage(self._pasta_mapas()).free):
            self._mostrar_aviso(mapas.texto_falta_espaco(tamanho))
            self._proximo()
            return
        try:
            with self._ocupado():
                url = self._cliente_de(pid).url_para_baixar(sha).get("url") or ""
        except (ErroRede, ErroServidor) as erro:
            self._tratar_erro(erro)
            self._proximo()
            return
        destino = self._caminho_local(mapa)
        baixar = self.transferencia.baixar

        def trabalho(progresso, cancelado):
            return baixar_arquivo(url, destino, sha, baixar, progresso, cancelado)

        def terminou(ok, _resultado, erro):
            if ok:
                self._por_no_qgis(pid, mapa, destino)
            else:
                self._log("mapa %s: %s" % (nome, type(erro).__name__), "Warning")
                if not (erro is None or isinstance(erro, Cancelado)):
                    self._mostrar_aviso(textos.MAPA_FALHOU.format(nome=nome))
            self._proximo()

        self._em_segundo_plano(mapas.texto_baixando(i, n, tamanho), trabalho, terminou)

    # ======================================================================
    # 0.1.11 M3 / 0.1.19: as imagens abertas no QGIS vão para a conta
    # ======================================================================
    def _alvo_das_imagens(self, destino):
        """A quem a imagem de um grupo tem de pertencer para aparecer neste destino."""
        if destino.get("novo_projeto_nome"):
            return painel_estado.PREFIXO_GRUPO_NOVO + self._chave_destino(destino)
        return self._projeto_do_destino(destino)

    def _linhas_de_raster(self, destino):
        """Todas as imagens abertas que podem ir (imagens.aceita), dentro ou fora do grupo."""
        saida = []
        for camada, info in ler_imagem.rasters_para_enviar(self._alvo_das_imagens(destino)):
            try:
                saida.append(self._ler_raster(camada, info, destino))
            except Exception as erro:      # uma imagem com defeito não derruba a lista
                self._log("imagem: %s" % imagens.nome_do_erro(erro), "Warning")
        return saida

    def _ler_raster(self, camada, info, destino):
        chave_destino = self._chave_destino(destino)
        conta = imagens.relevo_na_conta(self._cliente_de(chave_destino).o_que_recebe)
        r = linha_imagem.ler_linha(camada, info, self.iface.mapCanvas(), conta,
                                   self._escolhas_da_imagem.get(camada.id(), {}), self._faixas)
        r["destino"] = destino
        r["situacao"], r["hora"] = mapas.situacao_raster(r["chave"], self.copia.ler_mapas_enviados(chave_destino))
        return r

    def _montar_raster(self, r, marcada=None):
        """O card da imagem. [marcada] None = a marcação inicial: dentro do grupo do projeto."""
        plano, hoje = r["plano"], datetime.date.today()
        notas = list(plano["notas"])
        texto, estilo_r, pode = plano["texto"], painel_estado.ESTILO_PENDENTE, self._pode_enviar()
        if r["chave"] in self._enviando:
            texto, estilo_r, pode = textos.IMAGEM_PREPARANDO.format(nome=r["nome"]), painel_estado.ESTILO_ESPERA, False
        elif plano["bloqueio"]:
            texto, estilo_r, pode = plano["bloqueio"], painel_estado.ESTILO_AVISO, False
        elif r["situacao"] == "enviado":
            texto = textos.MAPA_ENVIADO.format(hora=painel_estado.quando(r["hora"], hoje))
            estilo_r, pode = painel_estado.ESTILO_OK, False
        marcada = bool(pode and (r["no_grupo"] if marcada is None else marcada))
        miolo = None if r["chave"] in self._enviando else linha_imagem.escolhas(
            r, lambda novo, r=r: self._escolheu_na_imagem(r, novo))
        quadro, chk = self._quadro_camada(r["nome"], texto, estilo_r, pode, marcada, extra="\n".join(notas),
                                          miolo=miolo)
        chk.toggled.connect(self._atualizar_resumo)
        r["checkbox"], r["quadro"] = chk, quadro
        return quadro

    def _desenhar_raster(self, r):
        self._rasters.append(r)
        self.lista_camadas.addWidget(self._montar_raster(r))

    def _escolheu_na_imagem(self, r, novo):
        escolha = dict(self._escolhas_da_imagem.get(r["camada"].id(), {}), **novo)
        self._escolhas_da_imagem[r["camada"].id()] = escolha
        # quem escolhe relevo ou imagem numa linha parada quer enviar
        self._refazer_raster(r, True if "como" in novo else r["checkbox"].isChecked())

    def _refazer_raster(self, r, marcada):
        """Troca só este card, no mesmo lugar (as outras linhas não são lidas de novo)."""
        if r not in self._rasters:      # a lista foi refeita no meio
            return
        try:
            novo = self._ler_raster(r["camada"], r["info"], r["destino"])
        except RuntimeError:            # a camada saiu do QGIS
            self._calcular_envio()
            return
        lugar = self.lista_camadas.indexOf(r["quadro"])
        self.lista_camadas.takeAt(lugar)
        r["quadro"].hide()
        r["quadro"].deleteLater()
        self._rasters[self._rasters.index(r)] = novo
        self.lista_camadas.insertWidget(lugar, self._montar_raster(novo, marcada))
        self._atualizar_resumo()

    def _mapa_andou(self):
        if any(r["especie"] == imagens.ONLINE for r in self._rasters):
            self._relogio_da_tela.start(400)

    def _tela_do_mapa_mudou(self):
        """A "Tela atual" mostrada (área e tamanho) é sempre a que vai."""
        if self._encerrado or self.abas.currentIndex() != 1 or self._ocupado_n:
            return
        for r in [x for x in self._rasters if x["especie"] == imagens.ONLINE]:
            campo = r.get("campo_detalhe")
            if campo is None or not campo.isModified():      # não apaga o que está sendo digitado
                self._refazer_raster(r, r["checkbox"].isChecked() if r["checkbox"].isEnabled() else None)

    def _rasters_marcados(self):
        return [r for r in self._rasters if r["checkbox"].isChecked() and r["checkbox"].isEnabled()]

    def _enviar_raster(self, pid, chave_destino, r):
        nome, chave, gerar, tipo, temporario = r["nome"], r["chave"], r["gerar"], r["tipo"], r["temporario"]
        self._enviando.add(chave)
        if self.abas.currentIndex() == 1:
            self._calcular_envio()

        def fim():
            try:
                os.remove(temporario)
            except OSError:
                pass
            self._enviando.discard(chave)
            if self.abas.currentIndex() == 1:
                self._calcular_envio()
            self._proximo()

        def falhou(erro):
            self._log("imagem: %s" % imagens.nome_do_erro(erro), "Warning")
            if erro is None or isinstance(erro, Cancelado):
                self._mensagem(textos.IMAGEM_CANCELADA.format(nome=nome))
            elif isinstance(erro, gerar_imagem.LinkVencido):
                self._mostrar_aviso(textos.IMAGEM_LINK_VENCIDO)
            elif isinstance(erro, gerar_imagem.PedacoFalhou):
                self._mostrar_aviso(textos.IMAGEM_FALTOU_PEDACO.format(nome=nome))
            elif isinstance(erro, gerar_imagem.NaoPareceAltitude):
                self._mostrar_aviso("%s: %s" % (nome, textos.RELEVO_NAO_PARECE))
            else:
                self._mostrar_aviso(textos.MAPA_ENVIO_FALHOU.format(nome=nome))
            fim()

        def registrar(sha):
            enviados = self.copia.ler_mapas_enviados(chave_destino)
            enviados[chave] = {"sha": sha, "hora": _agora_local_iso()}
            self.copia.gravar_mapas_enviados(chave_destino, enviados)

        def preparar(progresso, cancelado):
            arquivo = gerar(progresso, cancelado)
            tamanho = os.path.getsize(arquivo)
            if tamanho > mapas.MAX_BYTES_ENVIO:
                return arquivo, tamanho, None
            return arquivo, tamanho, sha256_de_arquivo(arquivo)

        def preparado(ok, resultado, erro):
            if not ok:
                falhou(erro)
                return
            arquivo, tamanho, sha = resultado
            if sha is None:
                self._mostrar_aviso(textos.MAPA_GRANDE_DEMAIS)
                fim()
                return
            envio = {"sha256": sha, "tamanho": tamanho, "nome": mapas.nome_do_envio(nome, arquivo),
                     "tipo": tipo, "projeto_id": contas.projeto_de(pid)}
            try:
                with self._ocupado():
                    pedido = self._cliente_de(pid).pedir_envio(envio)
            except NuvemRecusou as recusa:
                self._mostrar_aviso(textos.NUVEM_RECUSOU.get(recusa.motivo, textos.ERRO_SERVIDOR.format(codigo=403)))
                fim()
                return
            except (ErroRede, ErroServidor) as erro_pedido:
                self._tratar_erro(erro_pedido)
                fim()
                return
            if pedido.get("jaGuardado"):
                registrar(sha)
                fim()
                return
            parte = self.transferencia.enviar_parte

            def subir(progresso, cancelado):
                return enviar_partes(arquivo, tamanho, pedido["tamanhoDaParte"], pedido["partes"], parte,
                                     progresso, cancelado)

            def subiu(ok_partes, etags, erro_partes):
                if not ok_partes:
                    falhou(erro_partes)
                    return
                try:
                    with self._ocupado():
                        self._cliente_de(pid).confirmar_envio(envio, pedido["uploadId"], etags)
                except NuvemRecusou as recusa:
                    self._mostrar_aviso(textos.NUVEM_RECUSOU.get(recusa.motivo,
                                                                 textos.ERRO_SERVIDOR.format(codigo=403)))
                    fim()
                    return
                except (ErroRede, ErroServidor) as erro_confirmar:
                    self._tratar_erro(erro_confirmar)
                    fim()
                    return
                registrar(sha)
                self._mensagem(textos.MAPA_ENVIO_OK, "Success")
                QTimer.singleShot(0, lambda: self.consultar_lista(painel_estado.MOTIVO_DEPOIS_ENVIO))
                fim()

            self._em_segundo_plano(textos.MAPA_ENVIANDO.format(nome=nome, tamanho=mapas.tamanho_legivel(tamanho)),
                                   subir, subiu)

        self._em_segundo_plano(textos.IMAGEM_PREPARANDO.format(nome=nome), preparar, preparado)

    # ======================================================================
    # Enviar ao celular
    # ======================================================================
    def _aba_mudou(self, indice):
        if indice == 1:
            self._calcular_envio()

    def _preencher_destinos(self):
        atual = self.combo_destino.currentData()
        self.combo_destino.blockSignals(True)
        self.combo_destino.clear()
        pasta = self._icone_svg("pasta.svg")
        for p in self.projetos:
            if not p.get("sem_projeto"):
                self.combo_destino.addItem(pasta, contas.nome_no_qgis(p), {"projeto_id": p["id"]})
        if self._na_equipe:         # 0.1.16: aqui só se muda o que está aberto; projeto novo é no site
            if self.combo_destino.count() == 0:
                self.combo_destino.addItem(textos.EQUIPE_ABRIR_ANTES, {"nenhum": True})
            self._escolher_destino(atual)
            self.combo_destino.blockSignals(False)
            return
        dono = self.equipe.nome(self._membro) if self._membro is not None else ""
        self.combo_destino.addItem(self._icone_svg("sem_projeto.svg"),
                                   contas.nome_no_qgis({"nome": textos.DESTINO_SEM_PROJETO, "membro_nome": dono}),
                                   {"sem_projeto": True})
        novos = [g["nome"] for g in self._grupos_novos() if g["estado"] != novo_projeto.NA_CONTA]
        if self._destino_novo and self._destino_novo not in novos:
            novos.append(self._destino_novo)
        for nome in novos:
            self.combo_destino.addItem(pasta, nome, {"novo_projeto_nome": nome})
        self.combo_destino.addItem(textos.DESTINO_NOVO, None)
        padrao = atual
        if padrao is None:
            # 0.1.13 D3 (+ 0.1.14: grupo novo com camada mudada conta como aberto com
            # mudança). Escolha manual nunca é trocada.
            ordem, abertos, com_mudanca = self._abertos_e_com_mudanca()
            pid = painel_estado.destino_padrao(ordem, abertos, com_mudanca)
            if pid is not None and pid.startswith(painel_estado.PREFIXO_GRUPO_NOVO):
                nome = [g["nome"] for g in ordem if g.get("id") == pid][0]
                padrao = {"novo_projeto_nome": nome}
            elif pid is not None:
                sem = any(p.get("sem_projeto") for p in self.projetos if p.get("id") == pid)
                padrao = {"sem_projeto": True} if sem else {"projeto_id": pid}
        self._escolher_destino(padrao)
        self.combo_destino.blockSignals(False)

    def _escolher_destino(self, dados):
        for i in range(self.combo_destino.count()):
            if dados is not None and self.combo_destino.itemData(i) == dados:
                self.combo_destino.setCurrentIndex(i)
                return True
        return False

    def _abertos_e_com_mudanca(self):
        """(ordem, abertos, abertos com mudança). Os grupos de projeto novo entram no
        topo da ordem ("novo:<chave>"). Com um aberto só, não compara à toa."""
        ids = set(p.get("id") for p in self.projetos)
        grupos = [dict(g, id=painel_estado.PREFIXO_GRUPO_NOVO + g["chave"]) for g in self._grupos_novos()
                  if g["estado"] != novo_projeto.NA_CONTA]
        ordem = grupos + list(self.projetos)
        abertos = [pid for pid in ponte.projetos_abertos() if pid in ids] + [g["id"] for g in grupos]
        if len(abertos) < 2:
            return ordem, abertos, []
        com_mudanca = []
        for pid in abertos:
            try:
                if pid.startswith(painel_estado.PREFIXO_GRUPO_NOVO):
                    chave = pid[len(painel_estado.PREFIXO_GRUPO_NOVO):]
                    mudou = self._camadas_com_mudanca(None, ponte.camadas_do_grupo_novo(chave),
                                                      self._ler_envio(chave)[0])
                else:
                    mudou = self.copia.base_valida(pid) and self._camadas_com_mudanca(
                        pid, ponte.camadas_vetoriais_do_projeto(pid))
                if mudou:
                    com_mudanca.append(pid)
            except Exception as erro:   # nunca impede o painel de escolher o destino
                self._log("destino padrao (%s): %s" % (pid, type(erro).__name__), "Warning")
        return ordem, abertos, com_mudanca

    def _destino_escolhido(self, indice):
        if self.combo_destino.itemData(indice) is None:
            nome, ok = QInputDialog.getText(self, textos.NOME, textos.DESTINO_NOVO_NOME)
            nome = (nome or "").strip()
            if ok and nome:
                self._destino_novo = nome[:80]
                self._preencher_destinos()
                for i in range(self.combo_destino.count()):
                    if self.combo_destino.itemData(i) == {"novo_projeto_nome": self._destino_novo}:
                        self.combo_destino.setCurrentIndex(i)
            else:
                self.combo_destino.setCurrentIndex(0)
        self._calcular_envio()

    def _destino(self):
        dados = self.combo_destino.currentData()
        if dados:
            return dict(dados)
        return {"nenhum": True} if self._na_equipe else {"sem_projeto": True}

    def _chave_destino(self, destino):
        """A chave local do destino, já com a conta (0.1.16)."""
        if destino.get("projeto_id"):
            return destino["projeto_id"]
        if destino.get("novo_projeto_nome"):
            return contas.chave(self._membro, novo_projeto.chave_destino_novo(destino["novo_projeto_nome"]))
        return contas.chave(self._membro, "sem_projeto")

    def _projeto_do_destino(self, destino):
        """O projeto (chave local) a que as mudanças pertencem; None = projeto novo."""
        return self._chave_destino(destino) if destino.get("projeto_id") or destino.get("sem_projeto") else None

    def _ler_envio(self, chave_destino):
        dados = self.copia.ler_envio(chave_destino)
        estados = dict((k, EstadoCamada.de_dict(v)) for k, v in (dados.get("camadas") or {}).items())
        return estados, RegistroEnvio.de_dict(dados.get("registro"))

    def _gravar_envio(self, chave_destino, estados, registro, novo_projeto_id=None):
        dados = {"camadas": dict((k, e.para_dict()) for k, e in estados.items()),
                 "registro": registro.para_dict()}
        # P3a E6: o id do projeto novo fica guardado com o envio (nunca se perde
        # numa gravação que não o conhece).
        guardado = novo_projeto_id or self.copia.ler_envio(chave_destino).get("novo_projeto_id")
        if guardado:
            dados["novo_projeto_id"] = guardado
        self.copia.gravar_envio(chave_destino, dados)

    def _camadas_do_envio(self, destino):
        """0.1.13 D1/D2/E1 + 0.1.14 N2: as camadas vetoriais que aparecem para este destino.
        Camada da pessoa dentro do grupo de um projeto novo pertence a ele (origem
        "novo:<chave>") e só aparece quando o destino é esse projeto novo."""
        ids = [p.get("id") for p in self.projetos]
        no_grupo = {}
        for g in ponte.achar_grupos_novos():
            for camada in ponte.camadas_do_grupo_novo(g["chave"]):
                no_grupo[camada.id()] = painel_estado.PREFIXO_GRUPO_NOVO + g["chave"]
        if destino.get("novo_projeto_nome"):
            alvo = painel_estado.PREFIXO_GRUPO_NOVO + self._chave_destino(destino)
        else:
            alvo = self._projeto_do_destino(destino)
        saida = []
        for c in ponte.camadas_vetoriais():
            origem = c.customProperty(ponte.PROP_PROJETO) or no_grupo.get(c.id())
            if painel_estado.camada_entra_no_envio(origem, alvo, ids, self._lista_carregada):
                saida.append(c)
        return saida

    def _comparar_camadas(self, lista, projeto_destino, estados):
        """Lê cada camada (reprojetada para 4674) e compara com a cópia-base."""
        linhas = []
        for camada in lista:
            chave = ponte.chave_da_camada(camada)
            pid = camada.customProperty(ponte.PROP_PROJETO)
            tabela = camada.customProperty(ponte.PROP_TABELA)
            base, vinculo = None, None
            if pid and tabela and pid == projeto_destino and self.copia.base_valida(pid):
                base, tipo_base = ponte.ler_base(self.copia.caminho_base(pid), tabela)
                if base is not None:
                    vinculo = (camada.customProperty(ponte.PROP_FM_LAYER) or tabela, tipo_base)
            info, feicoes = ponte.ler_camada(camada, chave, vinculo)
            estado = estados.setdefault(chave, EstadoCamada())
            resultado = comparar(info, base if vinculo else None, feicoes, estado)
            linhas.append({"camada": camada, "chave": chave, "resultado": resultado})
        return linhas

    def _atualizar_situacao_lotes(self, registro, chave_destino):
        """Pergunta ao servidor como ficaram os lotes ainda abertos (até 10)."""
        with self._ocupado():
            for id_lote in painel_estado.lotes_para_consultar(registro):
                try:
                    s = self._cliente_de(chave_destino).situacao_lote(id_lote)
                except (ErroRede, ErroServidor):
                    return
                registro.aceitos[id_lote]["situacao"] = situacao_do_lote(s)

    def _calcular_envio(self):
        _limpar_layout(self.lista_camadas)
        self._linhas = []
        self._rasters = []
        if self.tela is None or self.tela.nome != painel_estado.TELA_PRINCIPAL:
            return
        destino = self._destino()
        if destino.get("nenhum"):
            self.lista_camadas.addWidget(_rotulo(textos.EQUIPE_ABRIR_ANTES, "fmData"))
            self.lista_camadas.addStretch(1)
            self._atualizar_resumo()
            return
        chave_destino = self._chave_destino(destino)
        estados, registro = self._ler_envio(chave_destino)
        self._atualizar_situacao_lotes(registro, chave_destino)
        hoje = datetime.date.today()
        projeto_destino = self._projeto_do_destino(destino)
        # 0.1.13 D1/E1: camada de outro projeto do ForestMap nem é lida (já está na conta).
        linhas = self._comparar_camadas(self._camadas_do_envio(destino), projeto_destino, estados)
        self._gravar_envio(chave_destino, estados, registro)
        for linha in linhas:
            r = linha["resultado"]
            texto, tipo = painel_estado.situacao_camada(r, registro, linha["chave"], hoje,
                                                        aguardando=linha["chave"] in self._falhou)
            n, tipo_geom = ponte.contagem_da_camada(linha["camada"])
            nome = painel_estado.texto_camada_com_contagem(ponte.nome_limpo(linha["camada"]), n, tipo_geom)
            pode, marcada = painel_estado.marcacao_inicial(self._pode_enviar(), r)
            recusas = None
            if r is not None and r.recusas:
                recusas = (textos.feicoes_recusadas(len(r.recusas)) + " "
                           + "; ".join(x.texto() for x in r.recusas[:5]))
            protegida = bool(r is not None and r.modo == "protegida")
            quadro, chk = self._quadro_camada(nome, texto, tipo, pode, marcada, protegida, recusas)
            chk.toggled.connect(self._atualizar_resumo)
            linha["checkbox"] = chk
            self._linhas.append(linha)
            self.lista_camadas.addWidget(quadro)
        self._rasters = []
        for r in self._linhas_de_raster(destino):
            self._desenhar_raster(r)
        if not self._linhas and not self._rasters:      # 0.1.13 E2
            self.lista_camadas.addWidget(_rotulo(textos.NADA_PARA_ESTE_PROJETO, "fmData"))
        self.lista_camadas.addStretch(1)
        self._atualizar_resumo()

    def _marcadas(self):
        return [lin for lin in self._linhas if lin["checkbox"].isChecked() and lin["checkbox"].isEnabled()]

    def _texto_do_resumo(self, marcadas, rasters):
        partes = [resumo_de([m["resultado"] for m in marcadas])] if marcadas or not rasters else []
        if rasters:
            partes.append(mapas.texto_imagens(len(rasters)))
        return " · ".join(partes)

    def _atualizar_resumo(self, *_):
        marcadas = self._marcadas()
        rasters = self._rasters_marcados()
        self.lbl_resumo.setText(self._texto_do_resumo(marcadas, rasters))
        tem = any(m["resultado"].tem_mudancas() for m in marcadas) or bool(rasters)
        n = len(marcadas) + len(rasters)
        self.btn_enviar.setText(textos.botao_enviar(n, tem))
        self.btn_enviar.setEnabled(bool(n) and tem and self._pode_enviar())

    def enviar(self):
        marcadas = self._marcadas()
        rasters = self._rasters_marcados()
        destino = self._destino()
        if not (marcadas or rasters) or not self._pode_enviar() or destino.get("nenhum"):
            return
        chave_destino = self._chave_destino(destino)
        com_mudanca = [m for m in marcadas if m["resultado"].tem_mudancas()]
        if imagens.so_imagem_em_projeto_novo(self._projeto_do_destino(destino) is None, novo_projeto.foi_enviado(
                self.copia.ler_envio(chave_destino)), com_mudanca, rasters):
            self._mostrar_aviso(textos.IMAGEM_PROJETO_NOVO)
            return
        texto = self._texto_do_resumo(marcadas, rasters)
        recusas = [x.texto() for m in marcadas for x in m["resultado"].recusas]
        if recusas:
            texto += "\n\n" + textos.feicoes_recusadas(len(recusas)) + "\n" + "\n".join(recusas[:10])
        para_quem = contas.para_quem_vai(chave_destino, self.equipe)
        if para_quem:                   # 0.1.16 (D-4): de quem é o celular, antes de enviar
            texto = para_quem + "\n\n" + texto
        sim = enum(QMessageBox, "StandardButton", "Yes")
        nao = enum(QMessageBox, "StandardButton", "No")
        if QMessageBox.question(self, textos.NOME, textos.CONFIRMAR_ENVIO.format(resumo=texto), sim | nao,
                                nao) != sim:
            return
        projeto_destino = self._projeto_do_destino(destino)
        if not marcadas:
            self._enfileirar_rasters(rasters, destino)
            self._calcular_envio()
            return
        estados, registro = self._ler_envio(chave_destino)
        # P3a E6: projeto novo = id proposto UMA vez e guardado ANTES de enviar
        # (as partes e o reenvio depois de a rede cair levam o mesmo id).
        destino, id_novo = fixar_destino_novo(destino, self.copia.ler_envio(chave_destino).get("novo_projeto_id"))
        if id_novo:
            self._gravar_envio(chave_destino, estados, registro, novo_projeto_id=id_novo)
        camadas = [m["camada"] for m in marcadas]

        def comparar_tudo():
            return [lin["resultado"] for lin in self._comparar_camadas(camadas, projeto_destino, estados)]

        with self._ocupado():
            resultado = enviar_mudancas(self._cliente_de(chave_destino), comparar_tudo,
                                        contas.destino_para_o_servidor(destino), self.computador, estados,
                                        registro, _agora_local_iso)
        self._gravar_envio(chave_destino, estados, registro)
        chaves = set(m["chave"] for m in marcadas)
        if resultado.completo:
            self._falhou -= chaves
            membro = contas.conta_de(chave_destino)
            self._mensagem(textos.ENVIO_OK if membro is None or self.equipe is None
                           else textos.ENVIO_OK_MEMBRO.format(membro=self.equipe.nome(membro)), "Success")
            QTimer.singleShot(0, lambda: self.consultar_lista(painel_estado.MOTIVO_DEPOIS_ENVIO))
            self._log("lotes aceitos: %d (repetidos: %d)" % (len(resultado.aceitos), len(resultado.repetidos)))
        else:
            erro = resultado.erro
            if isinstance(erro, ErroRede):
                self._falhou |= chaves
                self._mostrar_aviso(textos.ENVIO_FALHOU_REDE)
                self._log("envio interrompido pela rede", "Warning")
            else:
                self._tratar_erro(erro)
        self._enfileirar_rasters(rasters, destino)
        self._calcular_envio()
        self._desenhar_cartoes(recalcular=True)      # 0.1.15 J1: "Com mudanças" depois do envio

    # ======================================================================
    # 0.1.15 I4: atalhos (clique direito e arrastar) só PREPARAM o envio
    # ======================================================================
    def destinos_do_atalho(self):
        grupos = [g for g in self._grupos_novos() if g["estado"] != novo_projeto.NA_CONTA]
        projetos = self.projetos if self._lista_carregada else []
        if self._na_equipe:
            return [(contas.nome_no_qgis(p), {"projeto_id": p["id"]}) for p in projetos]
        return painel_estado.destinos_do_atalho(projetos, grupos)

    def _camada_aceita(self, id_da_camada):
        """O arrasto. O mapa de fundo também entra: a recusa é explicada ao soltar."""
        from .atalhos import decidir_camada
        aceita, motivo = decidir_camada(QgsProject.instance().mapLayer(id_da_camada))
        return aceita or motivo in _POR_QUE_NAO_VAI

    def preparar_envio(self, id_da_camada, destino):
        """Abre a aba Enviar com a camada marcada e o "Vai para" no destino. NUNCA envia:
        o envio só acontece no botão Enviar, com a confirmação de sempre.
        `destino` None = "Projeto novo…" (abre o formulário da 0.1.14 e depois segue)."""
        camada = QgsProject.instance().mapLayer(id_da_camada)
        from .atalhos import decidir_camada
        aceita, motivo = decidir_camada(camada, self._alvo_das_imagens(destino) if destino else None)
        if not aceita:
            if motivo in _POR_QUE_NAO_VAI:
                self._mostrar_aviso(_POR_QUE_NAO_VAI[motivo])
            return False
        if self.tela is None or self.tela.nome != painel_estado.TELA_PRINCIPAL:
            self._preparo_pendente = (id_da_camada, destino)     # segue quando a tela principal abrir
            return False
        if self.pilha.currentWidget() is not self.pg_principal:
            self.pilha.setCurrentWidget(self.pg_principal)
        if destino is None:
            self.abas.setCurrentIndex(0)
            self._abrir_formulario_novo()
            self._camada_pendente = id_da_camada
            return False
        self._preencher_destinos()
        marcada = painel_estado.aplicar_preparo(_AlvoPreparo(self), destino, ponte.chave_da_camada(camada))
        nome = ponte.nome_limpo(camada)
        if marcada:
            self._mensagem(textos.PREPARADO.format(camada=nome))
        else:
            parada = [r["plano"]["bloqueio"] for r in self._rasters
                      if r["linha"] == ponte.chave_da_camada(camada) and r["plano"]["bloqueio"]]
            self._mostrar_aviso(parada[0] if parada else textos.PREPARADO_SEM_MUDANCA.format(camada=nome))
        return marcada

    def _enfileirar_rasters(self, rasters, destino):
        """0.1.11 M3: as imagens vão em segundo plano, uma por vez, depois das camadas.
        Projeto novo (0.1.19): só depois de uma camada ter criado o projeto na conta."""
        chave_destino = self._chave_destino(destino)
        projeto = self._projeto_do_destino(destino)
        if projeto is None and rasters:
            envio = self.copia.ler_envio(chave_destino)
            if not novo_projeto.foi_enviado(envio):      # a camada não chegou: já há aviso na tela
                return
            projeto = contas.chave(self._membro, envio["novo_projeto_id"])
        for r in rasters:
            # 0.1.18: a camada pode ter mudado no QGIS depois que a lista foi montada
            try:
                r = self._ler_raster(r["camada"], r["info"], r["destino"])
                if r["plano"]["bloqueio"]:
                    self._mostrar_aviso(r["plano"]["bloqueio"])
                    continue
                r["temporario"] = os.path.join(self.pasta_dados, "envio", "%s.tif" % uuid.uuid4().hex)
                r["gerar"], r["tipo"] = linha_imagem.trabalho(r, r["temporario"])
            except Exception as erro:
                self._log("imagem: %s" % imagens.nome_do_erro(erro), "Warning")
                self._mostrar_aviso(textos.MAPA_ENVIO_FALHOU.format(nome=r["nome"]))
                continue
            self._enfileirar(lambda r=r: self._enviar_raster(projeto, chave_destino, r))

    # ======================================================================
    # modo demonstração
    # ======================================================================
    def _demo_mudou_estado(self, _indice):
        if not self.demo or self.servidor_demo is None:
            return
        estado = self.combo_demo.currentText()
        hoje = datetime.date.today()
        fim = hoje - datetime.timedelta(days=11)
        self.servidor_demo.conta.update({
            "estado": estado,
            "assinatura_fim": fim.isoformat() if estado != "liberado" else None,
            "baixar_ate": (fim + datetime.timedelta(days=90)).isoformat() if estado != "liberado" else None})
        self.atualizar_tela()

    def _demo_simular_celular(self):
        if not self.demo or self.servidor_demo is None:
            return
        exemplo.simular_celular(self.servidor_demo, self._pasta_demo_servidor, agora_iso=_agora_local_iso())
        self._mensagem(textos.DEMO_CELULAR_SINCRONIZOU)
        if self.cliente.conectado():
            self.atualizar_tela()
