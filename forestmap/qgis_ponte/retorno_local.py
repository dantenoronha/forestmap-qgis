# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""E1 — Retorno local do "Conectar pelo site".

Um QTcpServer que escuta SÓ em 127.0.0.1, numa porta escolhida pelo sistema,
recebe UM pedido (o navegador voltando do site), confere o state e fecha.
Fecha sozinho em 5 minutos se nada chegar.
"""
from qgis.PyQt.QtCore import QObject, QTimer, pyqtSignal
from qgis.PyQt.QtNetwork import QHostAddress, QTcpServer

from ..nucleo import pkce
from .compat import enum

TEMPO_MAXIMO_MS = 5 * 60 * 1000
TAMANHO_MAXIMO = 8192


class RetornoLocal(QObject):
    recebeu_codigo = pyqtSignal(str)
    falhou = pyqtSignal(str)        # "negado", "tempo", "invalido"

    def __init__(self, state, pai=None):
        QObject.__init__(self, pai)
        self._state = state
        self._servidor = QTcpServer(self)
        self._servidor.newConnection.connect(self._nova_conexao)
        self._relogio = QTimer(self)
        self._relogio.setSingleShot(True)
        self._relogio.timeout.connect(self._tempo_esgotado)
        self._terminou = False

    def iniciar(self):
        """Abre a porta e devolve o número dela (0 = não conseguiu)."""
        local = QHostAddress(enum(QHostAddress, "SpecialAddress", "LocalHost"))
        if not self._servidor.listen(local, 0):
            return 0
        self._relogio.start(TEMPO_MAXIMO_MS)
        return int(self._servidor.serverPort())

    def fechar(self):
        self._terminou = True
        self._relogio.stop()
        if self._servidor.isListening():
            self._servidor.close()

    def _tempo_esgotado(self):
        if not self._terminou:
            self.fechar()
            self.falhou.emit("tempo")

    def _nova_conexao(self):
        while self._servidor.hasPendingConnections():
            soquete = self._servidor.nextPendingConnection()
            if self._terminou:
                soquete.close()
                continue
            soquete.readyRead.connect(lambda s=soquete: self._ler(s))

    def _ler(self, soquete):
        if self._terminou:
            soquete.close()
            return
        if soquete.bytesAvailable() > TAMANHO_MAXIMO or not soquete.canReadLine():
            if soquete.bytesAvailable() > TAMANHO_MAXIMO:
                soquete.close()
            return
        primeira = bytes(soquete.readLine()).decode("latin-1", "replace")
        try:
            code = pkce.conferir_retorno(primeira, self._state)
        except pkce.RetornoNegado:
            self._responder(soquete, False)
            self.fechar()
            self.falhou.emit("negado")
            return
        except pkce.RetornoInvalido:
            # pedido estranho (ex.: /favicon.ico): responde e continua esperando o certo
            self._responder(soquete, False)
            return
        self._responder(soquete, True)
        self.fechar()
        self.recebeu_codigo.emit(code)

    @staticmethod
    def _responder(soquete, ok):
        soquete.write(pkce.pagina_retorno(ok))
        soquete.flush()
        soquete.disconnectFromHost()
