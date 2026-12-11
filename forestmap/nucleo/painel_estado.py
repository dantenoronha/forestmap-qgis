# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""F — Decisões da tela que não precisam de Qt (testáveis com pytest).

Qual tela mostrar, textos de data, contagens, busca, "mudou" e a situação
de cada camada em "Enviar ao celular".
"""
import datetime
import re
import unicodedata

from . import textos
from .lote import resumo

TELA_A = "A"                  # primeira vez / desconectado
TELA_C = "C"                  # sem assinatura
TELA_PRINCIPAL = "principal"  # (com faixa E quando soBaixar)

ESTILO_OK, ESTILO_ESPERA, ESTILO_PENDENTE, ESTILO_AVISO, ESTILO_NAO, ESTILO_CONFLITO = (
    "ok", "espera", "pendente", "aviso", "nao", "conflito")

_DATA = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?")


class Tela(object):
    def __init__(self, nome, faixa=None, envio_ligado=False, assinante=False):
        self.nome = nome
        self.faixa = faixa
        self.envio_ligado = envio_ligado
        self.assinante = assinante


def decidir_tela(conta):
    """A decisão é do servidor (D1); aqui só se traduz o estado em tela."""
    if not conta:
        return Tela(TELA_A)
    estado = conta.get("estado")
    if estado == "liberado":
        return Tela(TELA_PRINCIPAL, envio_ligado=True, assinante=True)
    if estado == "soBaixar":
        faixa = textos.E_FAIXA.format(fim=formatar_data(conta.get("assinatura_fim")),
                                      limite=formatar_data(conta.get("baixar_ate")))
        return Tela(TELA_PRINCIPAL, faixa=faixa, envio_ligado=False)
    return Tela(TELA_C)       # fechado, teste de 30 dias, ou estado desconhecido


def _partes(iso):
    m = _DATA.match(iso or "")
    if not m:
        return None
    ano, mes, dia = int(m.group(1)), int(m.group(2)), int(m.group(3))
    hora = int(m.group(4)) if m.group(4) else None
    minuto = int(m.group(5)) if m.group(5) else None
    return ano, mes, dia, hora, minuto


def formatar_data(iso):
    """'2026-11-30' -> '30/11/2026'; vazio/estranho -> '—'."""
    p = _partes(iso)
    if not p:
        return "—"
    return "%02d/%02d/%04d" % (p[2], p[1], p[0])


def quando(iso, hoje):
    """'hoje 17:31', 'ontem 16:05' ou '02/12/2026'. `hoje` é um datetime.date."""
    p = _partes(iso)
    if not p:
        return "—"
    data = datetime.date(p[0], p[1], p[2])
    hora = "%02d:%02d" % (p[3], p[4]) if p[3] is not None else ""
    if data == hoje:
        return textos.HOJE.format(hora=hora).strip()
    if data == hoje - datetime.timedelta(days=1):
        return textos.ONTEM.format(hora=hora).strip()
    return formatar_data(iso)


def texto_contagens(contagens):
    partes = []
    for chave, um, varios in textos.CONTAGENS:
        n = int((contagens or {}).get(chave) or 0)
        if n:
            partes.append("%d %s" % (n, um if n == 1 else varios))
    return " · ".join(partes)


def _sem_acento(texto):
    nfkd = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower()


def filtrar_projetos(projetos, busca):
    alvo = _sem_acento(busca).strip()
    if not alvo:
        return list(projetos)
    return [p for p in projetos if alvo in _sem_acento(p.get("nome"))]


def ordenar_projetos(projetos):
    """Mais recente primeiro; "Sem projeto" sempre por último."""
    comuns = sorted([p for p in projetos if not p.get("sem_projeto")],
                    key=lambda p: p.get("atualizado_em") or "", reverse=True)
    return comuns + [p for p in projetos if p.get("sem_projeto")]


def mudou(projeto, manifesto):
    """Aberto antes e o .gpkg no servidor é outro."""
    if not manifesto:
        return False
    return (projeto.get("hash") or "").lower() != (manifesto.get("hash") or "").lower()


def marcacao_inicial(envio_ligado, resultado, projeto_da_camada, projeto_destino):
    """(pode_marcar, comeca_marcada) da caixa da camada em "Enviar ao celular".

    P1c O-1 (decisão do dono): camada do ForestMap aberta (`projeto_da_camada`) indo
    para OUTRO projeto começa desmarcada — só vai se a pessoa marcar; evita copiar o
    projeto inteiro sem querer. Camada da própria pessoa (sem projeto de origem) e
    camada indo para o próprio projeto começam marcadas quando têm mudanças.
    """
    pode = bool(envio_ligado and resultado is not None
                and resultado.modo not in ("protegida", "recusada") and resultado.tem_mudancas())
    if not pode:
        return False, False
    if projeto_da_camada and projeto_da_camada != projeto_destino:
        return True, False
    return True, True


def conflitos_pendentes(registro, chave):
    """P1c O-2: conflitos ainda abertos no app desta camada, somando TODOS os lotes
    dela (não só o último). Continua depois de Atualizar; zera quando o servidor
    disser que foi resolvido (situação "aplicado", conflitos 0)."""
    total = 0
    for dados in (registro.aceitos if registro else {}).values():
        if chave in (dados.get("camadas") or []):
            total += max(0, int(dados.get("conflitos") or 0))
    return total


def texto_conflitos(n):
    return textos.SIT_CONFLITO_UM if n == 1 else textos.SIT_CONFLITO_VARIOS.format(n=n)


def lotes_para_consultar(registro, limite=10):
    """Lotes cuja situação ainda pode mudar no servidor: "recebido" (o celular não
    aplicou) e "aplicado_com_conflito" (conflito ainda não resolvido). Mais novos primeiro."""
    abertos = sorted([(d.get("hora") or "", i) for i, d in registro.aceitos.items()
                      if d.get("situacao") in ("recebido", "aplicado_com_conflito")], reverse=True)
    return [i for _hora, i in abertos[:limite]]


def situacao_camada(resultado, registro, chave, hoje, aguardando=False):
    """(texto, estilo) da camada em "Enviar ao celular".

    `aguardando` = a última tentativa de envio desta camada caiu (rede).
    """
    if resultado is None:
        return textos.SIT_SEM_MUDANCA, ESTILO_NAO
    if resultado.modo == "protegida":
        return textos.SIT_EVIDENCIA, ESTILO_NAO
    if resultado.modo == "recusada":
        return textos.SIT_RECUSADA.format(motivo=resultado.motivo), ESTILO_AVISO
    ultimo = None
    for id_lote, dados in (registro.aceitos if registro else {}).items():
        if chave in (dados.get("camadas") or []):
            if ultimo is None or (dados.get("hora") or "") >= (ultimo.get("hora") or ""):
                ultimo = dados
    n, a, d = resultado.contagem()
    if not (n or a or d):
        conflitos = conflitos_pendentes(registro, chave)
        if conflitos:
            return texto_conflitos(conflitos), ESTILO_CONFLITO
        if ultimo is None:
            return textos.SIT_SEM_MUDANCA, ESTILO_NAO
        return textos.SIT_ENVIADO.format(hora=quando(ultimo.get("hora"), hoje)), ESTILO_OK
    texto_resumo = resumo(n, a, d)
    if aguardando:
        return textos.SIT_AGUARDANDO, ESTILO_AVISO
    if ultimo is not None:
        return textos.SIT_ALTERADA.format(resumo=texto_resumo), ESTILO_AVISO
    if resultado.modo == "nova" and resultado.info.fm_layer_id is not None:
        return textos.SIT_SEM_IDENTIDADE, ESTILO_AVISO
    return textos.SIT_NAO_ENVIADO.format(resumo=texto_resumo), ESTILO_PENDENTE
