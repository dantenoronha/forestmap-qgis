# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.11 M2/M3 — Transferência dos arquivos de mapa, sem Qt.

Roda DENTRO da tarefa de segundo plano (QgsTask): só mexe com bytes e arquivos.
Os pedidos ao servidor (pedir a url, pedir/confirmar o envio) ficam no painel,
antes e depois da tarefa. O "transporte de arquivos" é injetado:
  baixar(url, destino, progresso, cancelado)  -> grava o arquivo
  enviar_parte(url, dados)                     -> ETag da parte
No QGIS é a rede dele (qgis_ponte/mapas_qgis.py); na demonstração e nos testes,
o servidor falso (TransferenciaFalsa).
"""
import os

from .cliente import ErroRede
from .copia_base import ErroIntegridade, sha256_de_arquivo
from .mapas import partes_do_envio

TENTATIVAS_POR_PARTE = 3


class Cancelado(Exception):
    """A pessoa (ou o QGIS ao fechar) cancelou a tarefa."""


def _apagar(caminho):
    try:
        os.remove(caminho)
    except OSError:
        pass


def baixar_arquivo(url, destino, sha256, baixar, progresso=None, cancelado=None):
    """Baixa para <destino>.parcial, confere o sha256 e só então dá o nome final.
    Sha diferente = apaga e ErroIntegridade (nada pela metade fica com o nome certo)."""
    parcial = destino + ".parcial"
    pasta = os.path.dirname(destino)
    if pasta and not os.path.isdir(pasta):
        os.makedirs(pasta)
    try:
        baixar(url, parcial, progresso, cancelado)
        if cancelado is not None and cancelado():
            raise Cancelado()
        if sha256_de_arquivo(parcial) != sha256:
            raise ErroIntegridade("o mapa baixado não confere com o sha256")
    except BaseException:
        _apagar(parcial)
        raise
    os.replace(parcial, destino)
    return destino


def enviar_partes(caminho, tamanho, tamanho_da_parte, partes, enviar_parte, progresso=None, cancelado=None,
                  tentativas=TENTATIVAS_POR_PARTE):
    """PUT de cada parte; a que falhar pela rede é repetida sozinha (até
    [tentativas]); as que já foram não voltam. -> [{numero, etag}]."""
    urls = dict((int(p["numero"]), p["url"]) for p in partes)
    feitas = []
    pedacos = partes_do_envio(tamanho, tamanho_da_parte)
    if sorted(urls) != [n for n, _i, _f in pedacos]:
        raise ValueError("as partes do servidor não batem com o tamanho do arquivo")
    with open(caminho, "rb") as f:
        for numero, inicio, fim in pedacos:
            if cancelado is not None and cancelado():
                raise Cancelado()
            f.seek(inicio)
            dados = f.read(fim - inicio)
            for tentativa in range(1, tentativas + 1):
                try:
                    etag = enviar_parte(urls[numero], dados)
                    break
                except ErroRede:
                    if tentativa == tentativas:
                        raise
            # o armazenamento manda a ETag entre aspas e só reconhece a parte sem elas
            feitas.append({"numero": numero, "etag": etag.strip().strip('"')})
            if progresso is not None:
                progresso(100.0 * fim / max(1, tamanho))
    return feitas


class TransferenciaFalsa(object):
    """Os arquivos do servidor falso (demonstração e testes): nada sai do computador."""

    def __init__(self, servidor):
        self.servidor = servidor

    def baixar(self, url, destino, progresso=None, cancelado=None):
        dados = self.servidor.ler_url(url)
        with open(destino, "wb") as f:
            f.write(dados)
        if progresso is not None:
            progresso(100.0)

    def enviar_parte(self, url, dados):
        return self.servidor.receber_parte(url, dados)
