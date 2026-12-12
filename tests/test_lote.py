# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""Parte C — resumo, montagem do lote, divisão, aceite e idempotência."""
import json

import pytest

from ajuda import Contador, F, base_pontos, copia, info_pontos, ponto
from forestmap.nucleo.comparar import EstadoCamada, InfoCamada, comparar
from forestmap.nucleo.lote import (RegistroEnvio, limpar_apos_atualizar, montar_lotes, registrar_aceite,
                                   situacao_do_lote,
                                   resumo, resumo_de)

AGORA = "2026-12-11T10:00:00Z"
DESTINO = {"projeto_id": "p1"}


def test_resumo_legivel():
    assert resumo(6, 1, 1) == "6 novas · 1 alterada · 1 apagada"
    assert resumo(1, 0, 2) == "1 nova · 2 apagadas"
    assert resumo(0, 3, 0) == "3 alteradas"
    assert resumo(0, 0, 0) == "nada a enviar"


def _resultado(n_novas, est=None, ids=None, chave="camada-pontos"):
    atuais = copia(base_pontos()) + [F(100 + i, ponto(-55 + i * 1e-4, -11), nome="n%d" % i)
                                     for i in range(n_novas)]
    return comparar(info_pontos(chave=chave), base_pontos(), atuais, est or EstadoCamada(),
                    ids or Contador())


def test_lote_tem_o_formato_do_contrato():
    r = _resultado(2)
    lotes = montar_lotes([r], DESTINO, "ESCRITORIO-01", RegistroEnvio(), AGORA, novo_id=Contador("L"))
    assert len(lotes) == 1
    c = json.loads(lotes[0].corpo().decode("utf-8"))
    assert c["versao_formato"] == 1
    assert c["id_lote"] == "L-1" and c["criado_em"] == AGORA
    assert c["computador"] == "ESCRITORIO-01"
    assert c["destino"] == DESTINO
    assert c["parte"] == 1 and c["total_partes"] == 1
    assert c["camadas"][0]["fm_layer_id"] == "pontos"
    assert [m["op"] for m in c["camadas"][0]["mudancas"]] == ["criar", "criar"]


def test_resumo_de_varias_camadas():
    r1 = _resultado(2)
    atuais = copia(base_pontos())[:1]
    r2 = comparar(info_pontos(chave="outra"), base_pontos(), atuais, EstadoCamada(), Contador("o"))
    assert resumo_de([r1, r2]) == "2 novas · 2 apagadas"


def test_camada_sem_mudanca_nao_entra_e_sem_nada_nao_ha_lote():
    r = _resultado(0)
    assert montar_lotes([r], DESTINO, "PC", RegistroEnvio(), AGORA) == []


def test_montar_duas_vezes_mesmo_lote_mesmo_id():
    est, ids, reg = EstadoCamada(), Contador(), RegistroEnvio()
    l1 = montar_lotes([_resultado(3, est, ids)], DESTINO, "PC", reg, AGORA, novo_id=Contador("L"))
    l2 = montar_lotes([_resultado(3, est, ids)], DESTINO, "PC", reg, "2026-12-11T11:00:00Z",
                      novo_id=Contador("X"))
    assert l1[0].corpo() == l2[0].corpo()
    assert l2[0].id_lote == "L-1"


def test_conteudo_diferente_id_diferente():
    est, ids, reg = EstadoCamada(), Contador(), RegistroEnvio()
    l1 = montar_lotes([_resultado(3, est, ids)], DESTINO, "PC", reg, AGORA, novo_id=Contador("L"))
    l2 = montar_lotes([_resultado(4, est, ids)], DESTINO, "PC", reg, AGORA, novo_id=Contador("X"))
    assert l1[0].id_lote != l2[0].id_lote


def test_divisao_pelo_numero_de_mudancas():
    r = _resultado(12)
    lotes = montar_lotes([r], DESTINO, "PC", RegistroEnvio(), AGORA, novo_id=Contador("L"),
                         max_mudancas=5)
    assert [lt.total_mudancas() for lt in lotes] == [5, 5, 2]
    assert [lt.conteudo["parte"] for lt in lotes] == [1, 2, 3]
    assert all(lt.conteudo["total_partes"] == 3 for lt in lotes)
    ids = [m["fm_id"] for lt in lotes for c in lt.conteudo["camadas"] for m in c["mudancas"]]
    assert sorted(ids) == sorted(m.fm_id for m in r.mudancas)   # nenhuma perdida, nenhuma repetida
    assert len(set(lt.id_lote for lt in lotes)) == 3


def test_divisao_pelo_tamanho():
    r = _resultado(40)
    lotes = montar_lotes([r], DESTINO, "PC", RegistroEnvio(), AGORA, max_bytes=2048 + 1500)
    assert len(lotes) > 1
    for lt in lotes:
        assert len(lt.corpo()) <= 2048 + 1500
    assert sum(lt.total_mudancas() for lt in lotes) == 40


def test_divisao_camada_nova_repete_o_cabecalho():
    info = InfoCamada("nova", "Talhões", "Point")
    r = comparar(info, None, [F(i, ponto(-55 + i * 1e-3, -11)) for i in range(7)], EstadoCamada(),
                 Contador())
    lotes = montar_lotes([r], DESTINO, "PC", RegistroEnvio(), AGORA, max_mudancas=3)
    cabecalhos = [lt.conteudo["camadas"][0]["nova_camada"]["fm_layer_id"] for lt in lotes]
    assert len(lotes) == 3 and len(set(cabecalhos)) == 1


def test_feicao_maior_que_o_limite_avisa():
    r = _resultado(1)
    with pytest.raises(ValueError):
        montar_lotes([r], DESTINO, "PC", RegistroEnvio(), AGORA, max_bytes=2100)


# ---- depois do aceite ------------------------------------------------------------
def _enviar(resultados, estados, reg, ids_lote):
    lotes = montar_lotes(resultados, DESTINO, "PC", reg, AGORA, novo_id=ids_lote)
    for lt in lotes:
        registrar_aceite(lt, estados, reg, {"situacao": "recebido", "ordem": 1}, AGORA)
    return lotes


def test_depois_do_aceite_nada_se_repete():
    est, ids, reg = EstadoCamada(), Contador(), RegistroEnvio()
    atuais = copia(base_pontos())
    atuais[0].atributos["nome"] = "Mina"
    del atuais[1]
    atuais.append(F(70, ponto(-55.2, -11.2), nome="Novo"))
    r = comparar(info_pontos(), base_pontos(), atuais, est, ids)
    lotes = _enviar([r], {"camada-pontos": est}, reg, Contador("L"))
    assert reg.pendentes == {} and lotes[0].id_lote in reg.aceitos
    r2 = comparar(info_pontos(), base_pontos(), atuais, est, ids)
    assert r2.mudancas == []


def test_mexer_de_novo_depois_do_envio_usa_lote_anterior():
    est, ids, reg = EstadoCamada(), Contador(), RegistroEnvio()
    atuais = copia(base_pontos())
    atuais[0].atributos["nome"] = "Mina"
    atuais.append(F(70, ponto(-55.2, -11.2), nome="Novo"))
    r = comparar(info_pontos(), base_pontos(), atuais, est, ids)
    _enviar([r], {"camada-pontos": est}, reg, Contador("L"))

    atuais[0].atributos["nome"] = "Mina 2"     # feição da base, já enviada uma vez
    atuais[-1].atributos["nome"] = "Novo 2"    # feição criada pelo lote L-1
    r2 = comparar(info_pontos(), base_pontos(), atuais, est, ids)
    d = dict((m.fm_id, m.para_dict()) for m in r2.mudancas)
    assert d["a"]["fm_rev_base"] == 3 and d["a"]["lote_anterior"] == "L-1"
    assert d["a"]["atributos"] == {"nome": "Mina 2"}
    assert d["id-1"]["op"] == "alterar" and d["id-1"]["fm_rev_base"] == 0
    assert d["id-1"]["lote_anterior"] == "L-1"


def test_apagar_o_que_foi_criado_por_lote_anterior():
    est, ids, reg = EstadoCamada(), Contador(), RegistroEnvio()
    atuais = copia(base_pontos()) + [F(70, ponto(-55.2, -11.2))]
    _enviar([comparar(info_pontos(), base_pontos(), atuais, est, ids)], {"camada-pontos": est}, reg,
            Contador("L"))
    r = comparar(info_pontos(), base_pontos(), atuais[:-1], est, ids)
    assert [m.para_dict() for m in r.mudancas] == [
        {"op": "apagar", "fm_id": "id-1", "fm_rev_base": 0, "lote_anterior": "L-1"}]


def test_camada_nova_aceita_passa_a_ser_referenciada_pelo_id():
    est, reg = EstadoCamada(), RegistroEnvio()
    info = InfoCamada("nova", "Talhões", "Point")
    atuais = [F(1, ponto(-55, -11))]
    r = comparar(info, None, atuais, est, Contador())
    assert "nova_camada" in r.cabecalho_lote()
    _enviar([r], {"nova": est}, reg, Contador("L"))
    atuais.append(F(2, ponto(-55.1, -11)))
    r2 = comparar(info, None, atuais, est, Contador("y"))
    assert r2.cabecalho_lote() == {"fm_layer_id": est.fm_layer_id_novo}
    assert [m.op for m in r2.mudancas] == ["criar"]


def test_409_tambem_registra_e_limpar_apos_atualizar():
    est, ids, reg = EstadoCamada(), Contador(), RegistroEnvio()
    atuais = copia(base_pontos()) + [F(70, ponto(-55.2, -11.2))]
    lotes = montar_lotes([comparar(info_pontos(), base_pontos(), atuais, est, ids)], DESTINO, "PC",
                         reg, AGORA, novo_id=Contador("L"))
    registrar_aceite(lotes[0], {"camada-pontos": est}, reg,
                     {"situacao": "aplicado_com_conflito", "ordem": 5, "conflitos": 1}, AGORA)
    assert reg.aceitos["L-1"]["situacao"] == "aplicado"      # P4 D1: lote antigo = aplicado
    assert "conflitos" not in reg.aceitos["L-1"]
    assert est.enviado and est.ids_locais
    limpar_apos_atualizar(est, ["L-1"])
    assert est.enviado == {} and est.ids_locais == {}


def test_registro_vai_e_volta_em_dict():
    reg = RegistroEnvio({"h": {"id_lote": "L", "criado_em": AGORA}}, {"L0": {"ordem": 1}})
    assert RegistroEnvio.de_dict(json.loads(json.dumps(reg.para_dict()))).para_dict() == reg.para_dict()


def test_fixar_destino_novo_gera_uma_vez_e_reaproveita():
    from forestmap.nucleo.lote import fixar_destino_novo
    ids = Contador("proj")
    d, pid = fixar_destino_novo({"novo_projeto_nome": "Fazenda Nova"}, None, novo_id=ids)
    assert d == {"novo_projeto_nome": "Fazenda Nova", "novo_projeto_id": "proj-1"} and pid == "proj-1"
    d2, pid2 = fixar_destino_novo({"novo_projeto_nome": "Fazenda Nova"}, pid, novo_id=ids)
    assert d2 == d and pid2 == pid and ids.n == 1                 # guardado: não gera outro
    assert fixar_destino_novo({"projeto_id": "p1"}, "x") == ({"projeto_id": "p1"}, None)
    assert fixar_destino_novo({"sem_projeto": True}) == ({"sem_projeto": True}, None)
    # as partes de um envio dividido levam o MESMO id (vai no destino de cada lote)
    r = _resultado(7)
    lotes = montar_lotes([r], d, "PC", RegistroEnvio(), AGORA, novo_id=Contador("L"), max_mudancas=3)
    assert len(lotes) == 3
    assert set(lt.conteudo["destino"]["novo_projeto_id"] for lt in lotes) == {"proj-1"}


def test_lotes_de_ouro_batem():
    """P3a 0.4/G: o montador de hoje gera EXATAMENTE os lotes de ouro gravados
    (o Worker e o app testam contra eles). Mudou de propósito -> regravar."""
    import os
    import gerar_lotes_de_ouro as ouro
    casos = ouro.casos()
    assert len(casos) == 11
    nomes = set()
    for nome, conteudo, _nota in casos:
        nomes.add(nome)
        with open(os.path.join(ouro.PASTA, nome), encoding="utf-8") as f:
            assert json.load(f) == conteudo, nome
    gravados = set(n for n in os.listdir(ouro.PASTA) if n.endswith(".json") and n != "LEIAME.json")
    assert gravados == nomes
    # o que a P2 precisa saber, conferido no lote real:
    por_nome = dict((n, c) for n, c, _ in casos)
    outro = por_nome["10_camada_do_forestmap_outro_projeto.json"]["camadas"][0]
    assert "nova_camada" in outro
    assert all(not m["fm_id"].startswith("1733") for m in outro["mudancas"])   # fm_id NOVO
    assert all("fm_id" not in m["atributos"] for m in outro["mudancas"])
    novo = por_nome["04_destino_novo_projeto.json"]["destino"]
    assert set(novo) == {"novo_projeto_nome", "novo_projeto_id"}
    p1, p2 = por_nome["05_dividido_parte1.json"], por_nome["05_dividido_parte2.json"]
    assert p1["id_lote"] != p2["id_lote"]
    assert (p1["camadas"][0]["nova_camada"]["fm_layer_id"]
            == p2["camadas"][0]["nova_camada"]["fm_layer_id"])


def test_p1d_copia_colada_depois_de_enviada_fica_enviada():
    """P1d (achado no QGIS): a cópia colada leva o fm_id da original. O 1º envio manda
    "criar" com id novo; na comparação seguinte ela tem de casar com esse id lembrado —
    antes virava "criar" de novo + "apagar" do mesmo id e nunca ficava "Enviado"."""
    est, ids, reg = EstadoCamada(), Contador(), RegistroEnvio()
    colada = F(16, ponto(-55.30, -11.70), fm_id="b", rev=1, nome="Porteira", descricao=None)
    atuais = copia(base_pontos()) + [colada]
    r1 = comparar(info_pontos(), base_pontos(), atuais, est, ids)
    assert [(m.op, m.fm_id) for m in r1.mudancas] == [("criar", "id-1")]
    lotes = montar_lotes([r1], DESTINO, "PC", reg, AGORA, novo_id=Contador("L"))
    registrar_aceite(lotes[0], {"camada-pontos": est}, reg, {"situacao": "recebido", "ordem": 1}, AGORA)
    r2 = comparar(info_pontos(), base_pontos(), atuais, est, ids)
    assert r2.mudancas == [] and r2.contagem() == (0, 0, 0)
    colada.geom = ponto(-55.31, -11.70)                     # mexeu de novo na cópia
    r3 = comparar(info_pontos(), base_pontos(), atuais, est, ids)
    assert [(m.op, m.fm_id) for m in r3.mudancas] == [("alterar", "id-1")]
    assert r3.mudancas[0].fid == 16
    atuais.remove(colada)                                    # apagou a cópia
    r4 = comparar(info_pontos(), base_pontos(), atuais, est, ids)
    assert [(m.op, m.fm_id) for m in r4.mudancas] == [("apagar", "id-1")]


# ---- P4 D1: vale a última mudança; "conflito" não existe mais no plugin ----------
def test_p4_situacao_do_lote_antigo_com_conflito_vira_aplicado():
    assert situacao_do_lote({"situacao": "aplicado_com_conflito", "conflitos": 2}) == "aplicado"
    assert situacao_do_lote({"situacao": "aplicado", "conflitos": 0}) == "aplicado"
    assert situacao_do_lote({"situacao": "recebido"}) == "recebido"
    assert situacao_do_lote({"situacao": "recusado", "motivo": "x"}) == "recusado"
    assert situacao_do_lote({}) == "recebido"
    assert situacao_do_lote(None) == "recebido"


def test_p4_registro_guardado_antes_da_p4_abre_sem_conflito():
    reg = RegistroEnvio.de_dict({"pendentes": {}, "aceitos": {
        "L-1": {"hora": "2026-12-11T10:00:00", "camadas": ["k"], "situacao": "aplicado_com_conflito",
                "conflitos": 2},
        "L-2": {"hora": "2026-12-11T11:00:00", "camadas": ["k"], "situacao": "recebido", "conflitos": 0}}})
    assert reg.aceitos["L-1"] == {"hora": "2026-12-11T10:00:00", "camadas": ["k"], "situacao": "aplicado"}
    assert reg.aceitos["L-2"]["situacao"] == "recebido" and "conflitos" not in reg.aceitos["L-2"]
    assert RegistroEnvio.de_dict(reg.para_dict()).aceitos == reg.aceitos
