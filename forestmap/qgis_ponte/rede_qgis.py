# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""D1 — Transporte pela rede do QGIS (QgsNetworkAccessManager).

- Respeita o proxy configurado no QGIS (é o gerenciador de rede dele).
- Tempo limite explícito em cada pedido (QTimer -> abort).
- TLS sempre verificado: nada de ignoreSslErrors; erro de certificado = falha.
- Só API que existe desde o QGIS 3.0 (QgsNetworkAccessManager.instance(),
  QNetworkRequest, QEventLoop). Os atalhos blockingGet/blockingPost (3.6+)
  não são usados de propósito.
"""
from qgis.core import QgsNetworkAccessManager
from qgis.PyQt.QtCore import QByteArray, QEventLoop, QTimer, QUrl
from qgis.PyQt.QtNetwork import QNetworkReply, QNetworkRequest

from ..nucleo.cliente import ErroRede, Resposta
from .compat import enum, executar

BASE_PADRAO = "https://forestmap-licenca.forestmapgeo.workers.dev"


class TransporteQgis(object):
    def __init__(self, base_url=BASE_PADRAO):
        self.base_url = base_url.rstrip("/")
        if not self.base_url.startswith("https://"):
            raise ValueError("o endereço do ForestMap tem de ser https")

    def enviar(self, pedido):
        url = QUrl(self.base_url + pedido.caminho)
        req = QNetworkRequest(url)
        for nome, valor in pedido.cabecalhos.items():
            req.setRawHeader(QByteArray(nome.encode("latin-1")), QByteArray(str(valor).encode("latin-1")))
        politica = _atributo_redirecionamento()
        if politica is not None:
            req.setAttribute(politica[0], politica[1])

        gerente = QgsNetworkAccessManager.instance()
        corpo = QByteArray(pedido.corpo or b"")
        if pedido.metodo == "GET":
            resposta = gerente.get(req)
        elif pedido.metodo == "POST":
            resposta = gerente.post(req, corpo)
        else:
            resposta = gerente.sendCustomRequest(req, QByteArray(pedido.metodo.encode("ascii")), corpo)

        laco = QEventLoop()
        relogio = QTimer()
        relogio.setSingleShot(True)
        estourou = []

        def tempo_esgotado():
            estourou.append(True)
            resposta.abort()

        relogio.timeout.connect(tempo_esgotado)
        resposta.finished.connect(laco.quit)
        relogio.start(int(pedido.tempo_limite * 1000))
        if not resposta.isFinished():
            executar(laco)
        relogio.stop()

        try:
            atributo_status = enum(QNetworkRequest, "Attribute", "HttpStatusCodeAttribute")
            codigo = resposta.attribute(atributo_status)
            sem_erro = enum(QNetworkReply, "NetworkError", "NoError")
            if estourou:
                raise ErroRede("tempo esgotado")
            if codigo is None:
                # sem resposta HTTP: rede, DNS, proxy ou certificado recusado
                raise ErroRede("falha de rede (%s)" % int(_valor(resposta.error())))
            if resposta.error() != sem_erro and int(codigo) < 400:
                raise ErroRede("falha de rede (%s)" % int(_valor(resposta.error())))
            dados = bytes(resposta.readAll())
            cabecalhos = {}
            for par in resposta.rawHeaderPairs():
                cabecalhos[bytes(par[0]).decode("latin-1")] = bytes(par[1]).decode("latin-1")
            return Resposta(int(codigo), dados, cabecalhos)
        finally:
            resposta.deleteLater()


def _valor(enum_valor):
    """int() de um enum no Qt5 e no Qt6."""
    return getattr(enum_valor, "value", enum_valor)


def _atributo_redirecionamento():
    """Não seguir redirecionamento para outro domínio (QGIS 3.0 já tem Qt >= 5.9)."""
    try:
        atributo = enum(QNetworkRequest, "Attribute", "RedirectPolicyAttribute")
        politica = enum(QNetworkRequest, "RedirectPolicy", "SameOriginRedirectPolicy")
        return atributo, politica
    except AttributeError:
        return None
