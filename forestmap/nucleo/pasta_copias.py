# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.15 J6 — Trocar a pasta das cópias: mover TUDO ou NADA.

Cada arquivo é copiado para a pasta nova e conferido (tamanho + hash) ANTES de sair da
antiga. Falhou um: o que já foi copiado sai da pasta nova e tudo fica na antiga. Só
depois de todos conferidos os da antiga são apagados. A pasta nova precisa ter espaço
para tudo + 10% (como nos mapas).
"""
import contextlib
import os
import shutil

from .copia_base import sha256_de_arquivo

FOLGA = 1.10
SUFIXO_TEMPORARIO = ".movendo"

MOTIVO_PASTA_INVALIDA = "pasta_invalida"
MOTIVO_DENTRO = "dentro"
MOTIVO_OCUPADA = "ocupada"
MOTIVO_ESPACO = "espaco"
MOTIVO_CONFERENCIA = "conferencia"


class ErroMover(Exception):
    def __init__(self, motivo, detalhe=""):
        Exception.__init__(self, "%s %s" % (motivo, detalhe))
        self.motivo = motivo
        self.detalhe = detalhe


def _normal(caminho):
    return os.path.normcase(os.path.realpath(os.path.abspath(caminho)))


def _dentro(filho, pai):
    filho, pai = _normal(filho), _normal(pai)
    try:
        return os.path.commonpath([filho, pai]) == pai
    except ValueError:      # discos diferentes no Windows
        return False


def _arquivos(pasta):
    saida = []
    for raiz, _subpastas, nomes in os.walk(pasta):
        for nome in sorted(nomes):
            caminho = os.path.join(raiz, nome)
            if os.path.isfile(caminho):
                saida.append(os.path.relpath(caminho, pasta))
    return sorted(saida)


def _vazia_ou_ausente(pasta):
    return not os.path.exists(pasta) or (os.path.isdir(pasta) and not os.listdir(pasta))


def conferir_destino(itens, destino):
    """Recusa (ErroMover) destino vazio/relativo, dentro (ou em volta) da pasta atual, ou
    que já tenha cópias com o mesmo nome. `itens` = [(pasta de origem, nome da subpasta)]."""
    if not destino or not os.path.isabs(destino):
        raise ErroMover(MOTIVO_PASTA_INVALIDA)
    for origem, sub in itens:
        if _dentro(destino, origem) or _dentro(origem, destino):
            raise ErroMover(MOTIVO_DENTRO, origem)
        if not _vazia_ou_ausente(os.path.join(destino, sub)):
            raise ErroMover(MOTIVO_OCUPADA, sub)


def mover_copias(itens, destino, espaco_livre, conferir=sha256_de_arquivo):
    """Move as pastas `itens` = [(origem, sub)] para destino/sub, tudo ou nada.
    `espaco_livre(pasta)` -> bytes livres. `conferir(caminho)` -> hash do arquivo.
    -> (número de arquivos, bytes). ErroMover em qualquer recusa ou falha (nada sai da antiga)."""
    itens = [(origem, sub) for origem, sub in itens if os.path.isdir(origem)]
    conferir_destino(itens, destino)
    lista = []
    for origem, sub in itens:
        for rel in _arquivos(origem):
            lista.append((os.path.join(origem, rel), os.path.join(destino, sub, rel)))
    total = sum(os.path.getsize(o) for o, _d in lista)
    if not os.path.isdir(destino):
        os.makedirs(destino)
    if total * FOLGA > espaco_livre(destino):
        raise ErroMover(MOTIVO_ESPACO, str(total))
    criados, pastas_criadas = [], []
    try:
        for origem, final in lista:
            pasta = os.path.dirname(final)
            if not os.path.isdir(pasta):
                novas, p = [], pasta
                while not os.path.isdir(p):
                    novas.append(p)
                    p = os.path.dirname(p)
                os.makedirs(pasta)
                pastas_criadas.extend(novas)
            temporario = final + SUFIXO_TEMPORARIO
            criados.append(temporario)
            shutil.copyfile(origem, temporario)
            if os.path.getsize(temporario) != os.path.getsize(origem) or conferir(temporario) != conferir(origem):
                raise ErroMover(MOTIVO_CONFERENCIA, os.path.basename(origem))
            os.replace(temporario, final)
            criados[-1] = final
    except (OSError, ErroMover) as erro:
        for caminho in criados:                         # desfaz: a pasta nova fica como estava
            with contextlib.suppress(OSError):
                os.remove(caminho)
        for pasta in sorted(set(pastas_criadas), key=len, reverse=True):
            with contextlib.suppress(OSError):
                os.rmdir(pasta)
        if isinstance(erro, ErroMover):
            raise
        raise ErroMover(MOTIVO_CONFERENCIA, str(erro))
    # todos conferidos: só agora saem da antiga
    for origem, _final in lista:
        with contextlib.suppress(OSError):
            os.remove(origem)
    for origem, _sub in itens:
        for raiz, _subpastas, _nomes in sorted(os.walk(origem), key=lambda x: len(x[0]), reverse=True):
            with contextlib.suppress(OSError):
                os.rmdir(raiz)
    return len(lista), total
