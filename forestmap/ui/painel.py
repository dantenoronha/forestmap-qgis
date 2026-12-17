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
import sqlite3
import sys

from qgis.core import Qgis, QgsApplication, QgsMessageLog
from qgis.PyQt.QtCore import QSettings, Qt, QTimer, QUrl
from qgis.PyQt.QtGui import QColor, QCursor, QDesktopServices, QPainter, QPainterPath, QPalette, QPixmap
from qgis.PyQt.QtWidgets import (QApplication, QCheckBox, QComboBox, QDockWidget, QFrame, QHBoxLayout,
                                 QInputDialog, QLabel, QLineEdit, QMessageBox, QPushButton, QScrollArea,
                                 QSizePolicy, QStackedWidget, QTabWidget, QToolButton, QVBoxLayout, QWidget)

from ..nucleo import cofre_sistema, exemplo, gpkg, painel_estado, pkce, textos
from ..nucleo.cliente import (AtualizePlugin, Cliente, CofreMemoria, ErroRede, ErroServidor, FilaCheia,
                              LimiteExcedido,
                              SemAcesso, SemConexao, enviar_mudancas)
from ..nucleo.comparar import EstadoCamada, comparar
from ..nucleo.copia_base import CopiaBase, ErroIntegridade
from ..nucleo.lote import RegistroEnvio, fixar_destino_novo, limpar_apos_atualizar, resumo_de, situacao_do_lote
from ..nucleo.registro import limpar
from ..nucleo.servidor_falso import ServidorFalso
from ..nucleo.versao import VERSAO
from ..qgis_ponte import camadas as ponte
from ..qgis_ponte.compat import enum, texto_versao_qgis
from . import estilo

PASTA_PLUGIN = os.path.dirname(os.path.dirname(__file__))
URL_SITE_PERMITIDA = "https://forestmapgeo.com.br/"
CHAVE_VAZIO_FECHADO = "forestmap/aviso_lista_vazia_fechado"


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


def _botao_fechar(acao):
    fechar = QToolButton()
    fechar.setText("\u00d7")
    fechar.setToolTip(textos.FECHAR)
    fechar.setAccessibleName(textos.FECHAR)
    fechar.setAutoRaise(True)
    fechar.clicked.connect(acao)
    return fechar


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
        self.projetos = []
        self._linhas = []
        self._destino_novo = None
        self._ocupado_n = 0
        self._consultando = False
        self._montar_servicos()
        self._montar_interface()
        # 0.1.11 L1: a lista se atualiza sozinha quando o painel fica visível e
        # quando a janela do QGIS volta a ficar ativa (nada de relógio).
        self.visibilityChanged.connect(self._visibilidade_mudou)
        app = QgsApplication.instance()
        if app is not None and hasattr(app, "applicationStateChanged"):
            app.applicationStateChanged.connect(self._estado_do_app_mudou)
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
            transporte, cofre, raiz = self.servidor_demo, CofreMemoria(), os.path.join(pasta, "perfil")
        else:
            from ..qgis_ponte.rede_qgis import BASE_PADRAO, TransporteQgis
            self.servidor_demo = None
            base = QSettings().value("forestmap/base_url", BASE_PADRAO) or BASE_PADRAO
            from ..qgis_ponte.processo_qgis import rodar
            cofre = cofre_sistema.cofre_do_sistema(rodar)
            self._migrar_chave_antiga(cofre)
            transporte, raiz = TransporteQgis(base), os.path.join(perfil, "forestmap")
        self.cofre = cofre
        self.cliente = Cliente(transporte, cofre, VERSAO, texto_versao_qgis())
        self.copia = CopiaBase(raiz)

    def _migrar_chave_antiga(self, cofre):
        """0.1.7 -> 0.1.8: a chave do cofre do QGIS vem para o do sistema SÓ se
        aquele já estiver aberto; nunca pede a senha mestra."""
        try:
            from ..qgis_ponte.chave_antiga_qgis import esquecer_chave_antiga, ler_chave_antiga
            r = cofre_sistema.migrar_chave_antiga(cofre, ler_chave_antiga, esquecer_chave_antiga)
        except Exception as erro:   # nunca impede o painel de abrir
            QgsMessageLog.logMessage("chave antiga: %s" % type(erro).__name__, "ForestMap", Qgis.Info)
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
        app = QgsApplication.instance()
        if app is not None and hasattr(app, "applicationStateChanged"):
            try:
                app.applicationStateChanged.disconnect(self._estado_do_app_mudou)
            except (TypeError, RuntimeError):
                pass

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
        corpo.setStyleSheet(estilo.folha(icones))
        caixa = QVBoxLayout(corpo)
        caixa.setContentsMargins(8, 8, 8, 8)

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
        caixa.addWidget(self.aviso_quadro)

        self.pilha = QStackedWidget()
        self.pg_a = self._montar_tela_a()
        self.pg_aguardando = self._montar_tela_aguardando()
        self.pg_c = self._montar_tela_c()
        self.pg_principal = self._montar_tela_principal()
        for pg in (self.pg_a, self.pg_aguardando, self.pg_c, self.pg_principal):
            self.pilha.addWidget(pg)
        caixa.addWidget(self.pilha, 1)
        self.setWidget(corpo)
        self.setMinimumWidth(300)

    def _montar_barra_demo(self):
        barra = QFrame()
        lin = QVBoxLayout(barra)
        lin.setContentsMargins(0, 0, 0, 4)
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
        c = QVBoxLayout(pg)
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
        c = QVBoxLayout(pg)
        c.addSpacing(16)
        c.addWidget(_rotulo(textos.AGUARDANDO_TITULO, "fmTitulo"))
        c.addWidget(_rotulo(textos.AGUARDANDO_TEXTO))
        c.addWidget(_botao(textos.AGUARDANDO_CANCELAR, acao=self._cancelar_conexao))
        c.addWidget(_botao(textos.A_LINK_CODIGO, "fmLink", self.usar_codigo))
        c.addStretch(1)
        return pg

    def _cabecalho(self):
        caixa = QHBoxLayout()
        caixa.addWidget(_icone(30))
        textos_col = QVBoxLayout()
        nome = _rotulo("", "fmNome")
        email = _rotulo("", "fmSuave")
        textos_col.addWidget(nome)
        textos_col.addWidget(email)
        caixa.addLayout(textos_col, 1)
        pilula = _rotulo(textos.PILULA_ASSINANTE, "fmPilula", quebra=False)
        caixa.addWidget(pilula, 0, enum(Qt, "AlignmentFlag", "AlignVCenter"))  # pílula baixa, como no mockup
        return caixa, nome, email, pilula

    def _montar_tela_c(self):
        pg = QWidget()
        c = QVBoxLayout(pg)
        cab, self.c_nome, self.c_email, pilula = self._cabecalho()
        pilula.hide()
        c.addLayout(cab)
        c.addSpacing(12)
        self.c_titulo = _rotulo(textos.C_TITULO, "fmTitulo")
        self.c_texto1 = _rotulo(textos.C_TEXTO1)
        self.c_texto2 = _rotulo(textos.C_TEXTO2)
        self.c_url = textos.C_URL_ASSINAR
        self.c_botao = _botao(textos.C_BOTAO_ASSINAR, "fmPrimario",
                              lambda: QDesktopServices.openUrl(QUrl(self.c_url)))
        for w in (self.c_titulo, self.c_texto1, self.c_texto2, self.c_botao):
            c.addWidget(w)
        c.addWidget(_botao(textos.C_BOTAO_ATUALIZAR, acao=self.atualizar_tela))
        c.addStretch(1)
        self.c_rodape = _rotulo("", "fmRodape")
        c.addWidget(self.c_rodape)
        c.addWidget(_botao(textos.DESCONECTAR, "fmLink", self.desconectar))
        return pg

    def _montar_tela_principal(self):
        pg = QWidget()
        c = QVBoxLayout(pg)
        c.setContentsMargins(0, 0, 0, 0)
        cab, self.p_nome, self.p_email, self.p_pilula = self._cabecalho()
        c.addLayout(cab)
        self.faixa_e = _rotulo("", "fmFaixa")
        self.faixa_e.hide()
        c.addWidget(self.faixa_e)

        self.abas = QTabWidget()
        self.abas.addTab(self._montar_aba_projetos(), textos.ABA_PROJETOS)
        self.abas.addTab(self._montar_aba_enviar(), textos.ABA_ENVIAR)
        self.abas.currentChanged.connect(self._aba_mudou)
        c.addWidget(self.abas, 1)

        rodape = QHBoxLayout()
        self.p_computador = _rotulo(textos.ESTE_COMPUTADOR.format(nome=self.computador), "fmRodape")
        rodape.addWidget(self.p_computador, 1)
        rodape.addWidget(_botao(textos.DESCONECTAR, "fmLink", self.desconectar))
        c.addLayout(rodape)
        return pg

    def _montar_aba_projetos(self):
        aba = QWidget()
        c = QVBoxLayout(aba)
        self.busca = QLineEdit()
        self.busca.setPlaceholderText(textos.BUSCAR)
        paleta = self.busca.palette()
        if hasattr(QPalette, "ColorRole") and hasattr(QPalette.ColorRole, "PlaceholderText"):
            paleta.setColor(QPalette.ColorRole.PlaceholderText, QColor(estilo.COR["suave"]))
        elif hasattr(QPalette, "PlaceholderText"):   # Qt5 >= 5.12; no 5.9 fica o do tema
            paleta.setColor(QPalette.PlaceholderText, QColor(estilo.COR["suave"]))
        self.busca.setPalette(paleta)
        self.busca.textChanged.connect(self._desenhar_cartoes)
        topo = QHBoxLayout()
        topo.addWidget(self.busca, 1)
        # 0.1.11 F3: "Recarregar", fino, ao lado da busca.
        topo.addWidget(_botao(textos.BOTAO_RECARREGAR, acao=self.atualizar_tela))
        c.addLayout(topo)
        # 0.1.8: lista vazia = um aviso com X; fechado, só volta se a lista mudar.
        self.aviso_vazio = QFrame()
        self.aviso_vazio.setObjectName("fmFaixa")
        linha = QHBoxLayout(self.aviso_vazio)
        linha.setContentsMargins(8, 6, 4, 6)
        linha.addWidget(_rotulo(textos.LISTA_VAZIA), 1)
        linha.addWidget(_botao_fechar(self._fechar_aviso_vazio), 0, enum(Qt, "AlignmentFlag", "AlignTop"))
        self.aviso_vazio.setVisible(False)
        c.addWidget(self.aviso_vazio)
        rolagem = QScrollArea()
        rolagem.setObjectName("fmRolagem")
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(enum(QFrame, "Shape", "NoFrame"))
        self.rolagem_cartoes = rolagem
        dentro = QWidget()
        dentro.setObjectName("fmLista")
        self.lista_cartoes = QVBoxLayout(dentro)
        self.lista_cartoes.setContentsMargins(0, 0, 0, 0)
        rolagem.setWidget(dentro)
        c.addWidget(rolagem, 1)
        c.addWidget(_rotulo(textos.RODAPE_PROJETOS, "fmRodape"))
        return aba

    def _montar_aba_enviar(self):
        aba = QWidget()
        c = QVBoxLayout(aba)
        topo = QHBoxLayout()
        topo.addWidget(_rotulo(textos.ENVIAR_CAMADAS_ABERTAS, quebra=False), 1)
        topo.addWidget(_botao(textos.BOTAO_CONFERIR_DE_NOVO, acao=self._calcular_envio))
        c.addLayout(topo)
        self.envio_desligado = _rotulo(textos.E_ENVIO_DESLIGADO, "fmFaixa")
        self.envio_desligado.hide()
        c.addWidget(self.envio_desligado)
        rolagem = QScrollArea()
        rolagem.setObjectName("fmRolagem")
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(enum(QFrame, "Shape", "NoFrame"))
        dentro = QWidget()
        dentro.setObjectName("fmLista")
        self.lista_camadas = QVBoxLayout(dentro)
        self.lista_camadas.setContentsMargins(0, 0, 0, 0)
        rolagem.setWidget(dentro)
        c.addWidget(rolagem, 1)
        linha = QHBoxLayout()
        linha.addWidget(_rotulo(textos.VAI_PARA, quebra=False))
        self.combo_destino = QComboBox()
        self.combo_destino.activated.connect(self._destino_escolhido)
        linha.addWidget(self.combo_destino, 1)
        c.addLayout(linha)
        self.lbl_resumo = _rotulo("", "fmSuave")
        c.addWidget(self.lbl_resumo)
        self.btn_enviar = _botao(textos.botao_enviar(0), "fmPrimario", self.enviar)
        c.addWidget(self.btn_enviar)
        c.addWidget(_rotulo(textos.NOTA_LIXEIRA, "fmRodape"))
        return aba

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
                   painel_estado.TELA_C: self.pg_c, painel_estado.TELA_PRINCIPAL: self.pg_principal}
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
        self.p_nome.setText(nome)
        self.p_email.setText(email)
        self.p_pilula.setVisible(self.tela.assinante)
        self.faixa_e.setText(self.tela.faixa or "")
        self.faixa_e.setVisible(bool(self.tela.faixa))
        self.envio_desligado.setVisible(not self.tela.envio_ligado)
        self._mostrar_tela(painel_estado.TELA_PRINCIPAL)
        self.carregar_projetos()
        if self.abas.currentIndex() == 1:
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
        self.projetos = []
        self._mostrar_tela(painel_estado.TELA_A)

    # ======================================================================
    # Meus projetos
    # ======================================================================
    def carregar_projetos(self):
        try:
            with self._ocupado():
                self.projetos = painel_estado.ordenar_projetos(self.cliente.projetos())
        except (ErroRede, ErroServidor) as erro:
            self._tratar_erro(erro)
            return
        self._sem_acesso.deu_certo()
        self._desenhar_cartoes()
        self._preencher_destinos()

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
        if not painel_estado.deve_consultar(motivo, self._consultando, self.cliente.conectado(),
                                            na_principal, self.isVisible()):
            return
        self._consultando = True
        try:
            lista = self.cliente.projetos_se_mudou()
        except ErroRede as erro:
            self._log("lista (%s): %s" % (motivo, erro), "Warning")
            return
        except ErroServidor as erro:
            self._tratar_erro(erro)
            return
        finally:
            self._consultando = False
        if lista is None:
            return
        self._sem_acesso.deu_certo()
        self.projetos = painel_estado.ordenar_projetos(lista)
        self._desenhar_cartoes(manter_rolagem=True)
        self._preencher_destinos()

    def _fechar_aviso_vazio(self):
        QSettings().setValue(CHAVE_VAZIO_FECHADO, painel_estado.assinatura_da_lista(self.projetos))
        self.aviso_vazio.setVisible(False)

    def _atualizar_aviso_vazio(self):
        fechado = QSettings().value(CHAVE_VAZIO_FECHADO, None)
        mostrar, fechado = painel_estado.aviso_de_vazio(self.projetos, fechado)
        if fechado is None:
            QSettings().remove(CHAVE_VAZIO_FECHADO)
        self.aviso_vazio.setVisible(mostrar)

    def _desenhar_cartoes(self, *_args, manter_rolagem=False):
        """L2: redesenha mantendo a busca (o texto não é tocado) e, quando a lista
        mudou sozinha, a rolagem. O aviso de lista vazia segue a regra da 0.1.8."""
        barra = self.rolagem_cartoes.verticalScrollBar()
        posicao = barra.value()
        self._atualizar_aviso_vazio()
        _limpar_layout(self.lista_cartoes)
        abertos = ponte.projetos_abertos()
        hoje = datetime.date.today()
        for p in painel_estado.filtrar_projetos(self.projetos, self.busca.text()):
            self.lista_cartoes.addWidget(self._cartao(p, p["id"] in abertos, hoje))
        self.lista_cartoes.addStretch(1)
        if manter_rolagem:
            QTimer.singleShot(0, lambda: barra.setValue(min(posicao, barra.maximum())))

    def _cartao(self, p, aberto, hoje):
        quadro = QFrame()
        quadro.setObjectName("fmCartaoAberto" if aberto else "fmCartao")
        # 0.1.11 F2: a altura vem do conteúdo (os rótulos com quebra de linha):
        # o cartão nunca fica menor que o texto dele.
        quadro.setSizePolicy(enum(QSizePolicy, "Policy", "Preferred"), enum(QSizePolicy, "Policy", "Minimum"))
        c = QVBoxLayout(quadro)
        c.setContentsMargins(10, 8, 10, 8)
        linha = QHBoxLayout()
        linha.addWidget(_rotulo(p.get("nome") or "", "fmNome"), 1)
        manifesto = self.copia.ler_manifesto(p["id"])
        if painel_estado.mudou(p, manifesto):
            linha.addWidget(_rotulo(textos.CARTAO_MUDOU, "fmMudou", quebra=False))
        c.addLayout(linha)
        if p.get("sem_projeto"):
            c.addWidget(_rotulo(textos.SEM_PROJETO_SUB, "fmSuave"))
        else:
            c.addWidget(_rotulo(textos.CARTAO_ATUALIZADO.format(
                quando=painel_estado.quando(p.get("atualizado_em"), hoje), aparelho=p.get("aparelho") or "—"),
                "fmSuave"))
        c.addWidget(_rotulo(painel_estado.texto_contagens(p.get("contagens")), "fmSuave"))
        botoes = QHBoxLayout()
        if aberto:
            botoes.addWidget(_rotulo(textos.CARTAO_ABERTO, "fmAberto", quebra=False), 1)
            botoes.addWidget(_botao(textos.BOTAO_ATUALIZAR, acao=lambda _=False, pr=p: self.atualizar_projeto(pr)))
        else:
            botoes.addWidget(_botao(textos.BOTAO_ABRIR, "fmPrimario", lambda _=False, pr=p: self.abrir_projeto(pr)))
            botoes.addStretch(1)
        c.addLayout(botoes)
        return quadro

    def abrir_projeto(self, p):
        """Baixa (se mudou) e abre. True só se a cópia de trabalho foi refeita."""
        pid = p["id"]
        nome = p.get("nome") or pid
        try:
            hash_local = (self.copia.ler_manifesto(pid) or {}).get("hash") if self.copia.base_valida(pid) else None
            with self._ocupado():
                dados, etag = self.cliente.baixar_gpkg(pid, hash_local)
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
        ponte.abrir_projeto(caminho, nome, pid, estilos["sem_estilo"])
        if estilos["ignoradas"]:
            nomes = dict((c["tabela"], c["nome"]) for c in gpkg.listar_camadas(caminho))
            aviso = textos.aviso_estilo_ignorado([nomes.get(t, t) for t, _m in estilos["ignoradas"]])
            self._log("simbologia ignorada por segurança: %s" % "; ".join(
                "%s (%s)" % (t, m) for t, m in estilos["ignoradas"]), "Warning")
            self._mostrar_aviso(aviso)
        self._log("projeto aberto: %s" % pid)
        self._desenhar_cartoes()
        return refeita

    def atualizar_projeto(self, p):
        pid = p["id"]
        pendentes = [c.name() for c in ponte.com_edicao_pendente(pid)]
        destino_chave = pid
        estados, registro = self._ler_envio(destino_chave)
        for linha in self._comparar_camadas(ponte.camadas_do_projeto(pid), pid, estados):
            if linha["resultado"] is not None and linha["resultado"].tem_mudancas():
                pendentes.append(linha["camada"].name())
        if pendentes:
            sim = enum(QMessageBox, "StandardButton", "Yes")
            nao = enum(QMessageBox, "StandardButton", "No")
            texto = "\n".join(textos.ATUALIZAR_COM_PENDENCIA.format(camada=n) for n in sorted(set(pendentes)))
            pergunta = texto + "\n\n" + textos.ATUALIZAR_MESMO_ASSIM
            if QMessageBox.question(self, textos.NOME, pergunta, sim | nao, nao) != sim:
                return
        self._atualizar_situacao_lotes(registro)
        aplicados = [i for i, d in registro.aceitos.items() if d.get("situacao") == "aplicado"]
        # P1b Q-14: só esquece o que foi enviado DEPOIS que a base nova entrou;
        # se a troca falhar, o envio guardado continua valendo (nada sai em dobro).
        if not self.abrir_projeto(p):
            self._gravar_envio(destino_chave, estados, registro)
            return
        for estado in estados.values():
            limpar_apos_atualizar(estado, aplicados)
        self._gravar_envio(destino_chave, estados, registro)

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
        for p in self.projetos:
            if not p.get("sem_projeto"):
                self.combo_destino.addItem(p.get("nome") or p["id"], {"projeto_id": p["id"]})
        self.combo_destino.addItem(textos.DESTINO_SEM_PROJETO, {"sem_projeto": True})
        if self._destino_novo:
            self.combo_destino.addItem(self._destino_novo, {"novo_projeto_nome": self._destino_novo})
        self.combo_destino.addItem(textos.DESTINO_NOVO, None)
        padrao = atual
        if padrao is None:
            abertos = ponte.projetos_abertos()
            for p in self.projetos:
                if p["id"] in abertos:
                    padrao = {"sem_projeto": True} if p.get("sem_projeto") else {"projeto_id": p["id"]}
                    break
        for i in range(self.combo_destino.count()):
            if padrao is not None and self.combo_destino.itemData(i) == padrao:
                self.combo_destino.setCurrentIndex(i)
                break
        self.combo_destino.blockSignals(False)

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
        return dict(dados) if dados else {"sem_projeto": True}

    @staticmethod
    def _chave_destino(destino):
        if destino.get("projeto_id"):
            return destino["projeto_id"]
        if destino.get("novo_projeto_nome"):
            return "novo_" + destino["novo_projeto_nome"]
        return "sem_projeto"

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

    def _atualizar_situacao_lotes(self, registro):
        """Pergunta ao servidor como ficaram os lotes ainda abertos (até 10)."""
        with self._ocupado():
            for id_lote in painel_estado.lotes_para_consultar(registro):
                try:
                    s = self.cliente.situacao_lote(id_lote)
                except (ErroRede, ErroServidor):
                    return
                registro.aceitos[id_lote]["situacao"] = situacao_do_lote(s)

    def _calcular_envio(self):
        _limpar_layout(self.lista_camadas)
        self._linhas = []
        if self.tela is None or self.tela.nome != painel_estado.TELA_PRINCIPAL:
            return
        destino = self._destino()
        chave_destino = self._chave_destino(destino)
        estados, registro = self._ler_envio(chave_destino)
        self._atualizar_situacao_lotes(registro)
        hoje = datetime.date.today()
        projeto_destino = destino.get("projeto_id") or ("sem_projeto" if destino.get("sem_projeto") else None)
        linhas = self._comparar_camadas(ponte.camadas_vetoriais(), projeto_destino, estados)
        self._gravar_envio(chave_destino, estados, registro)
        for linha in linhas:
            r = linha["resultado"]
            texto, tipo = painel_estado.situacao_camada(r, registro, linha["chave"], hoje,
                                                        aguardando=linha["chave"] in self._falhou)
            quadro = QFrame()
            c = QVBoxLayout(quadro)
            c.setContentsMargins(0, 4, 0, 4)
            n, tipo_geom = ponte.contagem_da_camada(linha["camada"])
            nome = painel_estado.texto_camada_com_contagem(ponte.nome_limpo(linha["camada"]), n, tipo_geom)
            chk = QCheckBox(nome)
            pode, marcada = painel_estado.marcacao_inicial(
                self.tela.envio_ligado, r, linha["camada"].customProperty(ponte.PROP_PROJETO), projeto_destino)
            chk.setEnabled(pode)
            chk.setChecked(marcada)
            chk.toggled.connect(self._atualizar_resumo)
            c.addWidget(chk)
            situacao = _rotulo(texto)
            situacao.setProperty("estilo", tipo)
            c.addWidget(situacao)
            if r.recusas:
                c.addWidget(_rotulo(textos.feicoes_recusadas(len(r.recusas)) + " "
                                    + "; ".join(x.texto() for x in r.recusas[:5]), "fmSuave"))
            linha["checkbox"] = chk
            self._linhas.append(linha)
            self.lista_camadas.addWidget(quadro)
        self.lista_camadas.addStretch(1)
        self._atualizar_resumo()

    def _marcadas(self):
        return [lin for lin in self._linhas if lin["checkbox"].isChecked() and lin["checkbox"].isEnabled()]

    def _atualizar_resumo(self, *_):
        marcadas = self._marcadas()
        self.lbl_resumo.setText(textos.RESUMO.format(resumo=resumo_de([m["resultado"] for m in marcadas])))
        tem = any(m["resultado"].tem_mudancas() for m in marcadas)
        self.btn_enviar.setText(textos.botao_enviar(len(marcadas), tem))
        self.btn_enviar.setEnabled(bool(marcadas) and tem and bool(self.tela and self.tela.envio_ligado))

    def enviar(self):
        marcadas = self._marcadas()
        if not marcadas or not self.tela.envio_ligado:
            return
        texto = resumo_de([m["resultado"] for m in marcadas])
        recusas = [x.texto() for m in marcadas for x in m["resultado"].recusas]
        if recusas:
            texto += "\n\n" + textos.feicoes_recusadas(len(recusas)) + "\n" + "\n".join(recusas[:10])
        sim = enum(QMessageBox, "StandardButton", "Yes")
        nao = enum(QMessageBox, "StandardButton", "No")
        if QMessageBox.question(self, textos.NOME, textos.CONFIRMAR_ENVIO.format(resumo=texto), sim | nao,
                                nao) != sim:
            return
        destino = self._destino()
        chave_destino = self._chave_destino(destino)
        projeto_destino = destino.get("projeto_id") or ("sem_projeto" if destino.get("sem_projeto") else None)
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
            resultado = enviar_mudancas(self.cliente, comparar_tudo, destino, self.computador, estados, registro,
                                        _agora_local_iso)
        self._gravar_envio(chave_destino, estados, registro)
        chaves = set(m["chave"] for m in marcadas)
        if resultado.completo:
            self._falhou -= chaves
            self._mensagem(textos.ENVIO_OK, "Success")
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
        self._calcular_envio()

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
