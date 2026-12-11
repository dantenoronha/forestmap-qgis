# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""P3a, Parte 0.4 — LOTES DE OURO: lotes de verdade montados pelo código REAL
do plugin (comparar + montar_lotes), com ids uuid4 previsíveis, para o Worker
(P3a) e o app (P2) testarem contra o que o plugin realmente manda.

São DADOS (JSON), não código: podem ser copiados para o repositório do app.

Gravar de novo (só quando o formato mudar de propósito):
    py -3.14 tests/gerar_lotes_de_ouro.py --gravar
O teste tests/test_lote.py::test_lotes_de_ouro_batem confere que o código de
hoje gera exatamente o que está gravado.
"""
import hashlib
import json
import os
import sys
import uuid

AQUI = os.path.dirname(os.path.abspath(__file__))
if os.path.dirname(AQUI) not in sys.path:
    sys.path.insert(0, os.path.dirname(AQUI))
if AQUI not in sys.path:
    sys.path.insert(0, AQUI)

from ajuda import F, area, copia, linha, ponto  # noqa: E402
from forestmap.nucleo import lote as modulo_lote  # noqa: E402
from forestmap.nucleo import textos  # noqa: E402
from forestmap.nucleo.comparar import EstadoCamada, InfoCamada, comparar  # noqa: E402
from forestmap.nucleo.lote import RegistroEnvio, montar_lotes  # noqa: E402

PASTA = os.path.join(AQUI, "lotes_de_ouro")
AGORA = "2026-12-11T10:00:00Z"
COMPUTADOR = "ESCRITORIO-01"
# Formato real do id de projeto do app (lib/utils/id_gen.dart: micros_hex8).
PROJETO = "1733900000000000_0a1b2c3d"
OUTRO_PROJETO = "1733900000000001_0e0f1011"


class Uuids(object):
    """uuid4 VÁLIDO e previsível (mesma semente = mesma sequência)."""

    def __init__(self, semente):
        self.semente = semente
        self.n = 0

    def __call__(self):
        self.n += 1
        h = hashlib.sha256(("%s-%d" % (self.semente, self.n)).encode("utf-8")).digest()[:16]
        return str(uuid.UUID(bytes=h, version=4))


def _fm(n):
    """fm_id no formato do app (DrawingFeature.id)."""
    return "17339000000%05d_%08x" % (n, n)


def _base_pontos():
    return [
        F(1, ponto(-55.47, -11.86), fm_id=_fm(1), rev=3, nome="Nascente", descricao="olho d'água"),
        F(2, ponto(-55.46, -11.85), fm_id=_fm(2), rev=1, nome="Porteira", descricao=None),
        F(3, ponto(-55.45, -11.84), fm_id=_fm(3), rev=7, nome="Sede", descricao="casa"),
    ]


def _info_pontos(**kw):
    dados = dict(chave="camada-pontos", nome="Pontos", tipo_geom="Point", fm_layer_id="pontos",
                 tipo_geom_base="Point", tem_coluna_fm_id=True)
    dados.update(kw)
    return InfoCamada(**dados)


def _montar(resultados, destino, semente, **limites):
    return montar_lotes(resultados, destino, COMPUTADOR, RegistroEnvio(), AGORA,
                        novo_id=Uuids(semente + "-lote"), **limites)


def _criar_alterar_apagar(destino, semente):
    atuais = copia(_base_pontos())
    atuais[0].atributos["nome"] = "Nascente do córrego"      # alterar (atributo)
    atuais[2].geom = ponto(-55.4501, -11.8401)                # alterar (geometria)
    del atuais[1]                                             # apagar
    atuais.append(F(10, ponto(-55.44, -11.83), nome="Ponto novo", descricao=None))   # criar
    r = comparar(_info_pontos(), _base_pontos(), atuais, EstadoCamada(), Uuids(semente))
    return _montar([r], destino, semente)


def casos():
    """[(nome do arquivo, lote como dict, nota)] — tudo do código real do plugin."""
    saida = []

    def um(nome, lotes, nota):
        assert len(lotes) == 1, nome
        saida.append((nome, lotes[0].conteudo, nota))

    um("01_criar_alterar_apagar.json", _criar_alterar_apagar({"projeto_id": PROJETO}, "c01"),
       "projeto existente: 1 criar, 2 alterar (atributo e geometria), 1 apagar")

    info = InfoCamada("talhoes", "Talhões 2027", "Polygon",
                      campos=[("fid", "inteiro"), ("talhao", "texto"), ("area_ha", "decimal")])
    r = comparar(info, None, [F(1, area(-55.40, -11.80), talhao="T1", area_ha=12.5),
                              F(2, area(-55.39, -11.80), talhao="T2", area_ha=8.25)],
                 EstadoCamada(), Uuids("c02"))
    um("02_camada_nova.json", _montar([r], {"projeto_id": PROJETO}, "c02"),
       "camada criada no QGIS: nova_camada com fm_layer_id uuid4 proposto pelo plugin")

    um("03_destino_sem_projeto.json", _criar_alterar_apagar({"sem_projeto": True}, "c03"),
       "destino 'Sem projeto' ({sem_projeto: true})")

    um("04_destino_novo_projeto.json",
       _criar_alterar_apagar({"novo_projeto_nome": "Fazenda Nova", "novo_projeto_id": Uuids("c04-projeto")()},
                             "c04"),
       "destino projeto NOVO (E6): novo_projeto_nome + novo_projeto_id uuid4 proposto pelo plugin")

    info = InfoCamada("pontos-apoio", "Pontos de apoio", "Point", campos=[("nome", "texto")])
    r = comparar(info, None, [F(i, ponto(-55.3 + i * 1e-3, -11.7), nome="P%d" % i) for i in range(1, 6)],
                 EstadoCamada(), Uuids("c05"))
    partes = _montar([r], {"projeto_id": PROJETO}, "c05", max_mudancas=3)
    assert len(partes) == 2
    for i, lt in enumerate(partes, 1):
        saida.append(("05_dividido_parte%d.json" % i, lt.conteudo,
                      "envio dividido em 2 partes (5 mudancas, max 3): cada parte e um lote independente; "
                      "as duas repetem o cabecalho nova_camada com o MESMO fm_layer_id"))

    # F13: plugin COM DEFEITO que não marcou a trilha como protegida. O plugin
    # certo nunca manda isso; o Worker aceita (não julga camada) e o app ignora.
    info = InfoCamada("trilha", "Trilha 2026-12-10", "LineString", fm_layer_id="trilha_1733900000000002",
                      tipo_geom_base="LineString", tem_coluna_fm_id=True, protegida=False)
    base = [F(1, linha((-55.47, -11.86), (-55.46, -11.85)), fm_id=_fm(20), rev=1, nome="Trilha")]
    atuais = copia(base)
    atuais[0].geom = linha((-55.47, -11.86), (-55.455, -11.85))
    r = comparar(info, base, atuais, EstadoCamada(), Uuids("c06"))
    um("06_camada_protegida_defeito_F13.json", _montar([r], {"projeto_id": PROJETO}, "c06"),
       "SIMULA plugin com defeito (F13): alterar numa trilha gravada; o Worker aceita, o app ignora e registra")

    atuais = copia(_base_pontos())
    atuais.append(F(16, ponto(-55.30, -11.70), fm_id=_fm(2), rev=1, nome="Porteira", descricao=None))
    r = comparar(_info_pontos(), _base_pontos(), atuais, EstadoCamada(), Uuids("c07"))
    um("07_fm_id_repetido_F08.json", _montar([r], {"projeto_id": PROJETO}, "c07"),
       "copia colada no QGIS com o fm_id da original (F08): vai como criar com fm_id NOVO; a original fica")

    atuais = copia(_base_pontos())
    atuais.append(F(30, area(-55.2, -11.6), veredito=textos.GEOM_INVALIDA, nome="Laço"))
    atuais.append(F(31, ponto(-55.21, -11.61), nome="Valido", descricao=None))
    r = comparar(_info_pontos(tipo_geom="Point"), _base_pontos(), atuais, EstadoCamada(), Uuids("c08"))
    assert len(r.recusas) == 1
    um("08_geometria_invalida_F12.json", _montar([r], {"projeto_id": PROJETO}, "c08"),
       "F12: a feicao invalida (fid 30) foi RECUSADA no plugin e NAO esta no lote; so a valida vai")

    original = modulo_lote.VERSAO_FORMATO_LOTE
    modulo_lote.VERSAO_FORMATO_LOTE = 2
    try:
        um("09_versao_formato_2_F16.json", _criar_alterar_apagar({"projeto_id": PROJETO}, "c09"),
           "F16: versao_formato 2 (plugin mais novo que o app): o Worker aceita (>= 1); app antigo deixa esperando")
    finally:
        modulo_lote.VERSAO_FORMATO_LOTE = original

    # Camada do ForestMap enviada para OUTRO projeto (DECISOES 8/23): sem
    # vínculo, vai como camada nova e as feições levam fm_id NOVO (a coluna
    # fm_id da original é ignorada e não viaja nem como atributo).
    info = InfoCamada("camada-pontos", "Pontos", "Point", tem_coluna_fm_id=True,
                      campos=[("fid", "inteiro"), ("fm_id", "texto"), ("fm_rev", "inteiro"),
                              ("nome", "texto"), ("descricao", "texto")])
    r = comparar(info, None, copia(_base_pontos()), EstadoCamada(), Uuids("c10"))
    um("10_camada_do_forestmap_outro_projeto.json", _montar([r], {"projeto_id": OUTRO_PROJETO}, "c10"),
       "camada do ForestMap para OUTRO projeto: nova_camada; fm_id NOVO em cada feicao (o da original nao viaja)")
    return saida


def texto_json(conteudo):
    return json.dumps(conteudo, ensure_ascii=False, sort_keys=True, indent=2) + "\n"


def gravar(pasta=PASTA):
    if not os.path.isdir(pasta):
        os.makedirs(pasta)
    notas = {}
    for nome, conteudo, nota in casos():
        with open(os.path.join(pasta, nome), "w", encoding="utf-8", newline="\n") as f:
            f.write(texto_json(conteudo))
        notas[nome] = nota
    with open(os.path.join(pasta, "LEIAME.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(texto_json({
            "o_que_e": "Lotes montados pelo codigo REAL do plugin (tests/gerar_lotes_de_ouro.py). "
                       "Dados, nao codigo. Todos tem estrutura valida: o Worker responde 202 a cada um.",
            "arquivos": notas}))


if __name__ == "__main__":
    if "--gravar" in sys.argv:
        gravar()
        print("gravados em %s" % PASTA)
    else:
        print(__doc__)
