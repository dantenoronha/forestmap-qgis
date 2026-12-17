# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.14 (decisão 47, R5 e N1-N4) — "Novo projeto" sem Qt (testável com pytest).

"Criar e abrir no QGIS" só cria o grupo "ForestMap — <nome>" no QGIS. O projeto
passa a existir na conta (e no celular) no PRIMEIRO envio, pelo destino "projeto
novo" de sempre (novo_projeto_nome + novo_projeto_id gerado uma vez). Nada aqui
fala com o servidor.
"""
import unicodedata

from . import textos

LIMITE_NOME = 80            # o mesmo limite do destino novo (servidor e painel)
PREFIXO_CHAVE = "novo_"     # a chave do envio do destino novo (painel._chave_destino)

SEM_ENVIO = "sem_envio"     # grupo criado, nada enviado ainda
ENVIADO = "enviado"         # o servidor aceitou um envio; a lista da conta ainda não o mostra
NA_CONTA = "na_conta"       # já está na lista: o grupo vira projeto normal


def limpar_nome(nome):
    return (nome or "").strip()


def _comparavel(nome):
    nfkd = unicodedata.normalize("NFKD", limpar_nome(nome))
    return " ".join("".join(c for c in nfkd if not unicodedata.combining(c)).casefold().split())


def validar_nome(nome, nomes_da_conta):
    """N3: (ok, aviso). Obrigatório, sem espaços nas pontas, até 80 caracteres e
    diferente dos projetos que já existem (sem acento e sem caixa)."""
    limpo = limpar_nome(nome)
    if not limpo:
        return False, textos.NOVO_NOME_VAZIO
    if len(limpo) > LIMITE_NOME:
        return False, textos.NOVO_NOME_LONGO
    alvo = _comparavel(limpo)
    if any(_comparavel(n) == alvo for n in nomes_da_conta or () if n):
        return False, textos.NOVO_NOME_REPETIDO
    return True, ""


def chave_destino_novo(nome):
    """A chave do envio do destino novo — a mesma que o painel já usava."""
    return PREFIXO_CHAVE + limpar_nome(nome)


def estado_do_grupo_novo(novo_projeto_id, enviado, ids_da_conta):
    """N1/N4: o que o grupo novo é agora. O id é guardado ANTES do primeiro envio
    (para as partes levarem o mesmo), então ter id não quer dizer que foi enviado."""
    if novo_projeto_id and novo_projeto_id in set(ids_da_conta or ()):
        return NA_CONTA
    return ENVIADO if enviado else SEM_ENVIO


def cartao_do_grupo_novo(estado):
    """N1: (etiqueta, estilo) do card do projeto novo no topo de "Meus projetos";
    None quando já virou projeto normal (o card dele é o de sempre)."""
    if estado == SEM_ENVIO:
        return textos.NOVO_AINDA_NAO_ENVIADO, "pendente"
    if estado == ENVIADO:
        return textos.NOVO_ENVIADO, "espera"
    return None
