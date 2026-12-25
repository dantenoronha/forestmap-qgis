# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.16 (decisão 49, D-1) — De quem é o acervo aberto no painel, sem Qt.

O projeto da equipe tem o MESMO id na conta de cada membro. Por isso, dentro do
plugin, tudo o que é de um membro usa uma CHAVE com o membro junto:

    <projeto>                 a própria conta (igual a sempre)
    eq:<membro>:<projeto>     o mesmo projeto, no acervo do membro

A chave vai para as camadas (custom property), para as pastas das cópias e para
o registro do envio: a cópia de um nunca cai por cima da de outro. Só na hora de
falar com o servidor ela se divide em conta (cabeçalho) e projeto (id de verdade).
"""
import re

from . import textos

PREFIXO = "eq:"
PREFIXO_GRUPO_NOVO = "novo:"        # o mesmo de painel_estado (origem de grupo novo)
EQUIPE = "@equipe"                  # a escolha "Projetos da equipe" do seletor
_MEMBRO = re.compile(r"^[A-Za-z0-9_-]{22}$")


def membro_valido(membro):
    return isinstance(membro, str) and bool(_MEMBRO.match(membro))


def chave(membro, projeto_id):
    """A chave local de um projeto (ou destino) no acervo de `membro` (None = o próprio)."""
    if membro is None:
        return projeto_id
    if not membro_valido(membro):
        raise ValueError("membro inválido")
    return "%s%s:%s" % (PREFIXO, membro, projeto_id)


def separar(chave_local):
    """-> (membro ou None, id de verdade). Aceita também a origem "novo:<chave>"."""
    texto = "" if chave_local is None else str(chave_local)
    if texto.startswith(PREFIXO_GRUPO_NOVO):
        texto = texto[len(PREFIXO_GRUPO_NOVO):]
    if texto.startswith(PREFIXO):
        membro, sep, projeto = texto[len(PREFIXO):].partition(":")
        if sep and membro_valido(membro):
            return membro, projeto
    return None, texto


def conta_de(chave_local):
    return separar(chave_local)[0]


def projeto_de(chave_local):
    return separar(chave_local)[1]


def mesma_conta(uma, outra):
    return conta_de(uma) == conta_de(outra)


def destino_para_o_servidor(destino):
    """O destino do lote como o contrato pede: o id de verdade, nunca a chave local."""
    destino = dict(destino or {})
    if destino.get("projeto_id"):
        destino["projeto_id"] = projeto_de(destino["projeto_id"])
    return destino


# ---- o que o servidor disse da equipe (GET /qgis/conta, campo `equipe`) -----------------
class Equipe(object):
    def __init__(self, empresa="", estado="", membros=(), projetos=()):
        self.empresa = empresa
        self.estado = estado
        self.membros = list(membros)       # [{id, nome}] por nome
        self.projetos = list(projetos)     # [{id, nome, membros: [ids]}]

    @property
    def pode_enviar(self):
        return self.estado == "liberado"

    def tem(self, membro):
        return any(m["id"] == membro for m in self.membros)

    def nome(self, membro):
        for m in self.membros:
            if m["id"] == membro:
                return m["nome"]
        return ""

    def projeto(self, projeto_id):
        return next((p for p in self.projetos if p["id"] == projeto_id), None)


def equipe_da_conta(conta):
    """A Equipe desta conta, ou None: quem não administra equipe não vê nada novo.
    O que vier fora do formato fica de fora (nunca vira pasta nem cabeçalho)."""
    dados = (conta or {}).get("equipe")
    if not isinstance(dados, dict):
        return None
    membros = [{"id": m["id"], "nome": str(m.get("nome") or "").strip() or textos.MEMBRO_SEM_NOME}
               for m in dados.get("membros") or [] if isinstance(m, dict) and membro_valido(m.get("id"))]
    membros.sort(key=lambda m: (m["nome"].casefold(), m["id"]))
    ids = set(m["id"] for m in membros)
    projetos = [{"id": p["id"], "nome": str(p.get("nome") or p["id"]),
                 "membros": [i for i in p.get("membros") or [] if i in ids]}
                for p in dados.get("projetos") or []
                if isinstance(p, dict) and isinstance(p.get("id"), str) and p["id"]]
    return Equipe(str(dados.get("empresa") or ""), str(dados.get("estado") or ""), membros, projetos)


def opcoes_do_seletor(equipe):
    """[(texto, valor)] de "Acervo de": Minha conta, Projetos da equipe e cada membro.
    [] = o seletor nem aparece."""
    if equipe is None:
        return []
    return ([(textos.ACERVO_MINHA_CONTA, None), (textos.ACERVO_DA_EQUIPE, EQUIPE)]
            + [(m["nome"], m["id"]) for m in equipe.membros])


def escolha_que_vale(escolha, equipe):
    """A escolha continua valendo? O membro saiu, ou a conta deixou de administrar:
    volta para a própria conta."""
    if escolha is None or equipe is None:
        return None
    return escolha if escolha == EQUIPE or equipe.tem(escolha) else None


def projetos_do_membro(lista, membro, nome_do_membro):
    """Os projetos que o servidor devolveu para o acervo de `membro`, já com a chave."""
    if membro is None:
        return list(lista or [])
    return [dict(p, id=chave(membro, p.get("id")), membro=membro, membro_nome=nome_do_membro)
            for p in lista or [] if p.get("id")]


def copias_da_equipe(abertos, equipe):
    """Das chaves abertas no QGIS, as que são cópia de um projeto da equipe:
    [(id do projeto, membro)]."""
    pares = sorted((projeto, membro) for membro, projeto in map(separar, abertos or ()) if membro is not None)
    return [(projeto, membro) for projeto, membro in pares
            if equipe.tem(membro) and equipe.projeto(projeto) is not None]


def nome_no_qgis(projeto):
    """O nome do grupo: "Fazenda Exemplo" ou "Fazenda Exemplo · João Silva"."""
    nome = projeto.get("nome") or projeto_de(projeto.get("id"))
    dono = projeto.get("membro_nome")
    return textos.PROJETO_DE.format(projeto=nome, membro=dono) if dono else nome


def para_quem_vai(chave_do_destino, equipe):
    """A linha da confirmação do envio (D-4). "" na própria conta."""
    membro = conta_de(chave_do_destino)
    if membro is None:
        return ""
    nome = (equipe.nome(membro) if equipe is not None else "") or textos.MEMBRO_SEM_NOME
    return textos.VAI_PARA_O_CELULAR_DE.format(membro=nome)


def sub_do_projeto_da_equipe(projeto):
    n = len(projeto.get("membros") or [])
    if not n:
        return textos.EQUIPE_SEM_MEMBROS
    return textos.EQUIPE_UM_MEMBRO if n == 1 else textos.EQUIPE_N_MEMBROS.format(n=n)
