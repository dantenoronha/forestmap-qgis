# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""C2 — Comparar a camada do QGIS com a cópia-base e listar as mudanças.

Cobre o mapa de falhas do Estudo, seção 13.4:
  nova (sem fm_id)        -> criar, com fm_id novo (uuid4), estável entre comparações
  alterada                -> alterar, com fm_rev_base (só os campos que mudaram)
  sumiu                   -> apagar, com fm_rev_base (vai para a lixeira do app)
  F08 fm_id repetido      -> a que casa com a referência fica (empate: menor fid);
                             as outras viram criar com id novo
  F09 sem a coluna fm_id  -> só "enviar como camada nova"
  F10 campo novo          -> vai nos atributos; campo removido no QGIS não apaga nada
  F11 tipo de geometria   -> recusa a camada (ou a feição de outro tipo)
  F12 geometria inválida  -> recusa a feição e diz qual (veredito vem da ponte)
  H   camada protegida    -> nunca entra no lote

A "referência" de cada feição é a cópia-base, com o que este computador já
enviou por cima (EstadoCamada.enviado). Assim um segundo envio não repete o
primeiro e não cria conflito consigo mesmo.
"""
import unicodedata
import uuid

from . import textos
from .feicao import CAMPOS_INTERNOS, familia, geometria_vazia, geometrias_iguais, valores_iguais

SRC_ENVIO = "EPSG:4674"

ORDEM_OP = {"criar": 0, "alterar": 1, "apagar": 2}

MODO_VINCULADA = "vinculada"   # camada que veio do ForestMap (tem base e fm_id)
MODO_NOVA = "nova"             # vai como camada nova (F09 ou camada do usuário)
MODO_PROTEGIDA = "protegida"   # H: trilha gravada, parcelas, árvores
MODO_RECUSADA = "recusada"     # F11 / sistema de coordenadas errado

PREFIXOS_PROTEGIDOS = ("trilha", "parcela", "arvore")


def novo_uuid():
    return str(uuid.uuid4())


def _sem_acento(texto):
    nfkd = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower()


def protegida_por_nome(tabela, colunas=()):
    """Reserva enquanto o app não marca a camada no .gpkg (a confirmar na P2)."""
    if any((c or "").lower() == "fm_protegida" for c in colunas):
        return True
    nome = _sem_acento(tabela).strip()
    return nome.startswith(PREFIXOS_PROTEGIDOS)


class InfoCamada(object):
    """O que a ponte sabe da camada aberta no QGIS."""

    def __init__(self, chave, nome, tipo_geom, srid=SRC_ENVIO, fm_layer_id=None,
                 tipo_geom_base=None, tem_coluna_fm_id=False, protegida=False, campos=None):
        self.chave = chave                  # identidade local (id da camada no projeto do QGIS)
        self.nome = nome
        self.tipo_geom = tipo_geom          # tipo da camada atual (ex.: "Polygon")
        self.srid = srid
        self.fm_layer_id = fm_layer_id      # None = camada que não veio do ForestMap
        self.tipo_geom_base = tipo_geom_base
        self.tem_coluna_fm_id = bool(tem_coluna_fm_id)
        self.protegida = bool(protegida)
        self.campos = list(campos or [])    # [(nome, tipo)] para nova_camada


class EstadoCamada(object):
    """O que fica guardado entre comparações (persistido em JSON pela cópia-base)."""

    def __init__(self, modo=None, ids_locais=None, enviado=None, fm_layer_id_novo=None,
                 camada_aceita=False):
        self.modo = modo
        self.ids_locais = dict(ids_locais or {})    # str(fid) -> fm_id dado pelo plugin
        self.enviado = dict(enviado or {})          # fm_id -> retrato do que foi aceito
        self.fm_layer_id_novo = fm_layer_id_novo    # id proposto para camada nova
        self.camada_aceita = bool(camada_aceita)

    def preparar_modo(self, modo):
        """Se a camada trocou de modo (ex.: perdeu a coluna fm_id), começa do zero."""
        if self.modo != modo:
            self.modo = modo
            self.ids_locais = {}
            self.enviado = {}
            self.fm_layer_id_novo = None
            self.camada_aceita = False

    def para_dict(self):
        return {"modo": self.modo, "ids_locais": self.ids_locais, "enviado": self.enviado,
                "fm_layer_id_novo": self.fm_layer_id_novo, "camada_aceita": self.camada_aceita}

    @classmethod
    def de_dict(cls, dados):
        dados = dados or {}
        return cls(dados.get("modo"), dados.get("ids_locais"), dados.get("enviado"),
                   dados.get("fm_layer_id_novo"), dados.get("camada_aceita", False))


class Mudanca(object):
    __slots__ = ("op", "fm_id", "fm_rev_base", "lote_anterior", "geometria", "atributos",
                 "fid", "retrato")

    def __init__(self, op, fm_id, fm_rev_base=None, lote_anterior=None, geometria=None,
                 atributos=None, fid=None, retrato=None):
        self.op = op
        self.fm_id = fm_id
        self.fm_rev_base = fm_rev_base
        self.lote_anterior = lote_anterior
        self.geometria = geometria
        self.atributos = atributos
        self.fid = fid
        self.retrato = retrato   # estado completo depois da mudança (não vai ao servidor)

    def para_dict(self):
        d = {"op": self.op, "fm_id": self.fm_id}
        if self.op == "criar":
            d["geometria"] = self.geometria
            d["atributos"] = self.atributos or {}
        elif self.op == "alterar":
            d["fm_rev_base"] = self.fm_rev_base
            d["lote_anterior"] = self.lote_anterior
            d["geometria"] = self.geometria
            d["atributos"] = self.atributos or {}
        else:
            d["fm_rev_base"] = self.fm_rev_base
            d["lote_anterior"] = self.lote_anterior
        return d


class Recusa(object):
    __slots__ = ("fid", "motivo")

    def __init__(self, fid, motivo):
        self.fid = fid
        self.motivo = motivo

    def texto(self):
        return textos.RECUSA_GEOM.format(fid=self.fid, motivo=self.motivo)


class ResultadoCamada(object):
    def __init__(self, info, modo, motivo=None):
        self.info = info
        self.modo = modo
        self.motivo = motivo
        self.mudancas = []
        self.recusas = []
        self.avisos = []
        self.fm_layer_id = info.fm_layer_id
        self.nova_camada = None   # dict quando vai como camada nova ainda não aceita

    def contagem(self):
        novas = sum(1 for m in self.mudancas if m.op == "criar")
        alteradas = sum(1 for m in self.mudancas if m.op == "alterar")
        apagadas = sum(1 for m in self.mudancas if m.op == "apagar")
        return novas, alteradas, apagadas

    def tem_mudancas(self):
        return bool(self.mudancas)

    def cabecalho_lote(self):
        """A parte da camada no lote, sem a lista de mudanças."""
        if self.nova_camada is not None:
            return {"nova_camada": dict(self.nova_camada)}
        return {"fm_layer_id": self.fm_layer_id}


class _Ref(object):
    __slots__ = ("fm_id", "rev", "lote", "geom", "atributos", "apagada")

    def __init__(self, fm_id, rev, lote, geom, atributos, apagada=False):
        self.fm_id = fm_id
        self.rev = rev
        self.lote = lote
        self.geom = geom
        self.atributos = atributos
        self.apagada = apagada


def _decidir_modo(info, base):
    if info.protegida:
        return MODO_PROTEGIDA, textos.RECUSA_PROTEGIDA
    if info.srid != SRC_ENVIO:
        return MODO_RECUSADA, textos.RECUSA_SRC
    if familia(info.tipo_geom) is None:
        return MODO_RECUSADA, textos.RECUSA_TIPO_FEICAO.format(tipo=info.tipo_geom, camada="?")
    vinculada = info.fm_layer_id is not None and base is not None and info.tem_coluna_fm_id
    if vinculada and info.tipo_geom_base and familia(info.tipo_geom_base) != familia(info.tipo_geom):
        return MODO_RECUSADA, textos.RECUSA_TIPO_CAMADA.format(antes=info.tipo_geom_base,
                                                               agora=info.tipo_geom)
    return (MODO_VINCULADA if vinculada else MODO_NOVA), None


def _referencias(base, estado):
    refs = {}
    for f in base or ():
        if f.fm_id:
            refs[f.fm_id] = _Ref(f.fm_id, f.fm_rev or 0, None, f.geom, f.atributos_proprios())
    for fm_id, r in estado.enviado.items():
        anterior = refs.get(fm_id)
        rev = r.get("rev_base")
        if rev is None:
            rev = anterior.rev if anterior else 0
        refs[fm_id] = _Ref(fm_id, rev, r.get("lote"), r.get("geom"), dict(r.get("atributos") or {}),
                           bool(r.get("apagada")))
    return refs


def _id_local(estado, fid, novo_id):
    chave = str(fid)
    fm_id = estado.ids_locais.get(chave)
    if not fm_id:
        fm_id = novo_id()
        estado.ids_locais[chave] = fm_id
    return fm_id


def _validar(f, info):
    """Recusa (F12/F11) ou None."""
    if f.veredito:
        return Recusa(f.fid, f.veredito)
    if geometria_vazia(f.geom):
        return Recusa(f.fid, textos.GEOM_VAZIA)
    if familia(f.tipo_geom) != familia(info.tipo_geom):
        return Recusa(f.fid, textos.RECUSA_TIPO_FEICAO.format(tipo=f.tipo_geom, camada=info.tipo_geom))
    return None


def _diferencas(ref, f):
    """(geometria_mudou, atributos_que_mudaram)."""
    geom_mudou = not geometrias_iguais(ref.geom, f.geom)
    mudaram = {}
    for nome, valor in f.atributos_proprios().items():
        if nome in ref.atributos:
            if not valores_iguais(valor, ref.atributos[nome]):
                mudaram[nome] = valor
        elif valor is not None:
            mudaram[nome] = valor     # F10: campo novo, com valor
    return geom_mudou, mudaram


def _igual_a_referencia(ref, f):
    geom_mudou, mudaram = _diferencas(ref, f)
    return not geom_mudou and not mudaram


def comparar(info, base, atuais, estado, novo_id=novo_uuid):
    """Compara `atuais` (camada do QGIS) com `base` (cópia-base; None se não há).

    Só altera `estado` para registrar ids dados a feições novas (o mesmo id
    volta na próxima comparação: idempotência).
    """
    modo, motivo = _decidir_modo(info, base)
    resultado = ResultadoCamada(info, modo, motivo)
    if modo in (MODO_PROTEGIDA, MODO_RECUSADA):
        return resultado

    estado.preparar_modo(modo)
    if modo == MODO_NOVA:
        if not estado.fm_layer_id_novo:
            estado.fm_layer_id_novo = novo_id()
        resultado.fm_layer_id = estado.fm_layer_id_novo
        if not estado.camada_aceita:
            resultado.nova_camada = {
                "fm_layer_id": estado.fm_layer_id_novo,
                "nome": info.nome,
                "tipo_geometria": familia(info.tipo_geom),
                "campos": [{"nome": n, "tipo": t} for n, t in info.campos
                           if n.lower() not in CAMPOS_INTERNOS],
            }
        base_usada = None
    else:
        base_usada = base

    refs = _referencias(base_usada, estado)
    usa_coluna = modo == MODO_VINCULADA

    # 1) identidade de cada feição atual
    candidatas = {}     # fm_id -> [feições]
    novas = []          # (feição, fm_id ou None)
    sobra = []          # fm_id da coluna não serve (desconhecido ou repetido): tenta o id lembrado
    for f in sorted(atuais, key=lambda x: _chave_fid(x.fid)):
        fm_id = f.fm_id if usa_coluna else None
        if fm_id:
            ref = refs.get(fm_id)
            if ref is not None and not ref.apagada:
                candidatas.setdefault(fm_id, []).append(f)
            else:
                resultado.avisos.append(textos.AVISO_ID_DESCONHECIDO.format(fid=f.fid))
                sobra.append(f)
            continue
        local = estado.ids_locais.get(str(f.fid))
        if local and local in refs and not refs[local].apagada:
            candidatas.setdefault(local, []).append(f)
        else:
            novas.append(f)

    # 2) F08: id repetido -> a que casa com a referência fica; empate = menor fid
    casadas = {}
    for fm_id, grupo in candidatas.items():
        if len(grupo) == 1:
            casadas[fm_id] = grupo[0]
            continue
        ref = refs[fm_id]
        iguais = [g for g in grupo if _igual_a_referencia(ref, g)]
        fica = (iguais or grupo)[0]
        casadas[fm_id] = fica
        for g in grupo:
            if g is not fica:
                resultado.avisos.append(textos.AVISO_ID_REPETIDO.format(fid=g.fid))
                sobra.append(g)

    # 2b) P1d: a cópia colada que já foi enviada como "criar" tem um id lembrado
    # (ids_locais) que está na referência: casa com ele, senão viraria "criar" de
    # novo + "apagar" do mesmo id a cada comparação.
    for g in sobra:
        local = estado.ids_locais.get(str(g.fid))
        if (local and local in refs and not refs[local].apagada
                and local not in casadas and local not in candidatas):
            casadas[local] = g
        else:
            novas.append(g)

    # 3) alteradas
    for fm_id, f in casadas.items():
        recusa = _validar(f, info)
        if recusa:
            resultado.recusas.append(recusa)
            continue
        ref = refs[fm_id]
        geom_mudou, mudaram = _diferencas(ref, f)
        if geom_mudou or mudaram:
            atributos_finais = dict(ref.atributos)
            atributos_finais.update(f.atributos_proprios())
            resultado.mudancas.append(Mudanca(
                "alterar", fm_id, fm_rev_base=ref.rev, lote_anterior=ref.lote,
                geometria=f.geom if geom_mudou else None, atributos=mudaram, fid=f.fid,
                retrato={"geom": f.geom, "atributos": atributos_finais}))

    # 4) apagadas: estavam na referência e sumiram da camada
    for fm_id, ref in refs.items():
        if ref.apagada or fm_id in casadas:
            continue
        resultado.mudancas.append(Mudanca(
            "apagar", fm_id, fm_rev_base=ref.rev, lote_anterior=ref.lote,
            retrato={"apagada": True}))

    # 5) novas
    for f in novas:
        recusa = _validar(f, info)
        if recusa:
            resultado.recusas.append(recusa)
            continue
        fm_id = _id_local(estado, f.fid, novo_id)
        atributos = f.atributos_proprios()
        resultado.mudancas.append(Mudanca(
            "criar", fm_id, geometria=f.geom, atributos=atributos, fid=f.fid,
            retrato={"geom": f.geom, "atributos": atributos}))

    resultado.mudancas.sort(key=lambda m: (ORDEM_OP[m.op], m.fm_id))
    resultado.recusas.sort(key=lambda r: _chave_fid(r.fid))
    resultado.avisos.sort()
    return resultado


def _chave_fid(fid):
    """Ordena fids numéricos como número e o resto como texto."""
    try:
        return (0, int(fid), "")
    except (TypeError, ValueError):
        return (1, 0, str(fid))
