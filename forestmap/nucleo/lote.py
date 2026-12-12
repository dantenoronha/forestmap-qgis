# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""C3 — Resumo legível, montagem do LOTE e divisão pelo limite.

Idempotência: o id de cada lote (uuid4) é lembrado pelo conteúdo. Comparar e
montar de novo, sem nada ter mudado, devolve o MESMO lote com o MESMO id —
então reenviar depois de a rede cair nunca duplica (F01/F02).
"""
import hashlib
import json

from . import textos
from .comparar import novo_uuid
from .versao import VERSAO_FORMATO_LOTE

MAX_MUDANCAS = 5000
MAX_BYTES = 20 * 1024 * 1024


def _plural(n, formas):
    return "%d %s" % (n, formas[0] if n == 1 else formas[1])


def resumo(novas, alteradas, apagadas):
    """"6 novas · 1 alterada · 1 apagada" (zeros ficam de fora)."""
    partes = []
    if novas:
        partes.append(_plural(novas, textos.NOVAS))
    if alteradas:
        partes.append(_plural(alteradas, textos.ALTERADAS))
    if apagadas:
        partes.append(_plural(apagadas, textos.APAGADAS))
    return " · ".join(partes) if partes else textos.NADA_A_ENVIAR


def resumo_de(resultados):
    n = a = d = 0
    for r in resultados:
        x, y, z = r.contagem()
        n += x
        a += y
        d += z
    return resumo(n, a, d)


def _json(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _tamanho(obj):
    return len(_json(obj).encode("utf-8"))


class RegistroEnvio(object):
    """Lembra os lotes montados e ainda não aceitos (por conteúdo) e os aceitos."""

    def __init__(self, pendentes=None, aceitos=None):
        self.pendentes = dict(pendentes or {})   # hash do conteúdo -> {id_lote, criado_em}
        self.aceitos = dict(aceitos or {})       # id_lote -> {ordem, hora, situacao, camadas}

    def para_dict(self):
        return {"pendentes": self.pendentes, "aceitos": self.aceitos}

    @classmethod
    def de_dict(cls, dados):
        dados = dados or {}
        aceitos = {}
        for id_lote, d in (dados.get("aceitos") or {}).items():
            d = dict(d)
            d.pop("conflitos", None)                 # registro de antes da P4
            if "situacao" in d:
                d["situacao"] = situacao_do_lote(d)
            aceitos[id_lote] = d
        return cls(dados.get("pendentes"), aceitos)


def situacao_do_lote(resposta):
    """Situação do lote como o plugin a usa: "recebido", "aplicado" ou "recusado".

    P4 D1: desde o app 1.192.1 vale a última mudança (a versão que perde vai para a
    Lixeira do app). Lote antigo que o servidor ainda devolva como
    "aplicado_com_conflito" conta como "aplicado"; o campo "conflitos" é ignorado.
    """
    situacao = (resposta or {}).get("situacao") or "recebido"
    return "aplicado" if situacao == "aplicado_com_conflito" else situacao


class Lote(object):
    """Um lote pronto para ir: o JSON e, por camada, as mudanças com retrato."""

    def __init__(self, conteudo, hash_conteudo, partes_camadas):
        self.conteudo = conteudo                  # dict que vai ao servidor
        self.hash_conteudo = hash_conteudo
        self.partes_camadas = partes_camadas      # [(chave_local, [Mudanca])]

    @property
    def id_lote(self):
        return self.conteudo["id_lote"]

    def corpo(self):
        return _json(self.conteudo).encode("utf-8")

    def total_mudancas(self):
        return sum(len(m) for _c, m in self.partes_camadas)


def _dividir(resultados, max_mudancas, max_bytes):
    """Lista de partes; cada parte = [(resultado, [Mudanca])]. Ordem preservada."""
    folga = 2048    # cabeçalho do lote
    partes, atual, n_atual, bytes_atual = [], [], 0, folga
    for r in resultados:
        cabecalho = _tamanho(r.cabecalho_lote()) + 32
        bloco = []
        for m in r.mudancas:
            tam = _tamanho(m.para_dict()) + 1
            if folga + cabecalho + tam > max_bytes:
                raise ValueError("feição %s sozinha passa do limite de tamanho do lote" % m.fid)
            extra = tam + (cabecalho if not bloco else 0)
            if n_atual + 1 > max_mudancas or bytes_atual + extra > max_bytes:
                if bloco:
                    atual.append((r, bloco))
                if atual:
                    partes.append(atual)
                atual, bloco, n_atual, bytes_atual = [], [], 0, folga
                extra = tam + cabecalho
            bloco.append(m)
            n_atual += 1
            bytes_atual += extra
        if bloco:
            atual.append((r, bloco))
    if atual:
        partes.append(atual)
    return partes


def montar_lotes(resultados, destino, computador, registro, agora_iso,
                 novo_id=novo_uuid, max_mudancas=MAX_MUDANCAS, max_bytes=MAX_BYTES):
    """Monta os lotes das camadas com mudanças. `destino` é um dict do contrato."""
    com_mudanca = [r for r in resultados if r.tem_mudancas()]
    partes = _dividir(com_mudanca, max_mudancas, max_bytes)
    lotes = []
    total = len(partes)
    for i, parte in enumerate(partes, 1):
        camadas = []
        for r, mudancas in parte:
            entrada = r.cabecalho_lote()
            entrada["mudancas"] = [m.para_dict() for m in mudancas]
            camadas.append(entrada)
        nucleo = {"versao_formato": VERSAO_FORMATO_LOTE, "computador": computador,
                  "destino": destino, "parte": i, "total_partes": total, "camadas": camadas}
        h = hashlib.sha256(_json(nucleo).encode("utf-8")).hexdigest()
        lembrado = registro.pendentes.get(h)
        if not lembrado:
            lembrado = {"id_lote": novo_id(), "criado_em": agora_iso}
            registro.pendentes[h] = lembrado
        conteudo = dict(nucleo)
        conteudo["id_lote"] = lembrado["id_lote"]
        conteudo["criado_em"] = lembrado["criado_em"]
        lotes.append(Lote(conteudo, h, [(r.info.chave, m) for r, m in parte]))
    return lotes


def fixar_destino_novo(destino, guardado=None, novo_id=novo_uuid):
    """P3a E6: projeto NOVO leva o id que o plugin propõe (uuid4), gerado UMA vez
    por destino e guardado junto do envio. As partes de um envio dividido e o
    reenvio depois de a rede cair levam o MESMO id (senão nasceriam dois
    projetos com o mesmo nome). Devolve (destino, id_para_guardar ou None)."""
    destino = dict(destino or {})
    if not destino.get("novo_projeto_nome"):
        return destino, None
    pid = destino.get("novo_projeto_id") or guardado or novo_id()
    destino["novo_projeto_id"] = pid
    return destino, pid


def registrar_aceite(lote, estados, registro, resposta, hora_iso):
    """Lote aceito pelo servidor (202 ou 409): vira "Enviado" e passa a ser a
    referência das próximas comparações. `estados`: chave_local -> EstadoCamada."""
    id_lote = lote.id_lote
    chaves = []
    for chave, mudancas in lote.partes_camadas:
        estado = estados[chave]
        chaves.append(chave)
        for m in mudancas:
            retrato = dict(m.retrato or {})
            anterior = estado.enviado.get(m.fm_id, {})
            if m.op == "criar":
                rev_base = 0
            else:
                rev_base = m.fm_rev_base if anterior.get("rev_base") is None else anterior["rev_base"]
            estado.enviado[m.fm_id] = {
                "rev_base": rev_base,
                "lote": id_lote,
                "apagada": bool(retrato.get("apagada")),
                "geom": retrato.get("geom"),
                "atributos": retrato.get("atributos") or {},
            }
        if estado.modo == "nova":
            estado.camada_aceita = True
    registro.pendentes.pop(lote.hash_conteudo, None)
    registro.aceitos[id_lote] = {
        "ordem": resposta.get("ordem"),
        "hora": hora_iso,
        "situacao": situacao_do_lote(resposta),
        "camadas": sorted(set(chaves)),
    }


def limpar_apos_atualizar(estado, ids_aplicados):
    """Depois de baixar o .gpkg novo: o que já foi aplicado pelo app está na base."""
    aplicados = set(ids_aplicados)
    for fm_id in list(estado.enviado):
        if estado.enviado[fm_id].get("lote") in aplicados:
            del estado.enviado[fm_id]
    estado.ids_locais = {}
