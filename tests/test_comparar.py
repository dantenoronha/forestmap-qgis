# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""Parte C — comparar a camada com a cópia-base (mapa de falhas, Estudo 13.4)."""
import random

from ajuda import Contador, F, area, base_pontos, copia, estado, info_pontos, linha, ponto
from forestmap.nucleo import comparar as cmp
from forestmap.nucleo.comparar import EstadoCamada, comparar, protegida_por_nome
from forestmap.nucleo.feicao import geometrias_iguais, valores_iguais


def _ops(res):
    return [(m.op, m.fm_id) for m in res.mudancas]


def _rodar(atuais, base=None, est=None, info=None, ids=None):
    return comparar(info or info_pontos(), base_pontos() if base is None else base, atuais,
                    est if est is not None else estado(), ids or Contador())


# ---- o básico ----------------------------------------------------------------
def test_sem_mudanca_nao_gera_nada():
    res = _rodar(copia(base_pontos()))
    assert res.modo == cmp.MODO_VINCULADA
    assert res.mudancas == [] and res.recusas == [] and res.avisos == []


def test_nova_sem_fm_id_vira_criar_com_id_novo():
    atuais = copia(base_pontos()) + [F(10, ponto(-55.40, -11.80), nome="Cocho")]
    res = _rodar(atuais)
    assert _ops(res) == [("criar", "id-1")]
    m = res.mudancas[0].para_dict()
    assert m == {"op": "criar", "fm_id": "id-1", "geometria": ponto(-55.40, -11.80),
                 "atributos": {"nome": "Cocho"}}


def test_alterada_so_geometria():
    atuais = copia(base_pontos())
    atuais[0].geom = ponto(-55.4701, -11.86)
    res = _rodar(atuais)
    assert res.mudancas[0].para_dict() == {
        "op": "alterar", "fm_id": "a", "fm_rev_base": 3, "lote_anterior": None,
        "geometria": ponto(-55.4701, -11.86), "atributos": {}}


def test_alterada_so_atributo_manda_so_o_campo_mudado():
    atuais = copia(base_pontos())
    atuais[2].atributos["nome"] = "Sede nova"
    res = _rodar(atuais)
    d = res.mudancas[0].para_dict()
    assert d["op"] == "alterar" and d["fm_id"] == "c" and d["fm_rev_base"] == 7
    assert d["geometria"] is None
    assert d["atributos"] == {"nome": "Sede nova"}


def test_sumiu_vira_apagar_com_revisao():
    atuais = copia(base_pontos())[:2]
    res = _rodar(atuais)
    assert [m.para_dict() for m in res.mudancas] == [
        {"op": "apagar", "fm_id": "c", "fm_rev_base": 7, "lote_anterior": None}]


def test_contagem():
    atuais = copia(base_pontos())[1:]
    atuais[0].atributos["nome"] = "X"
    atuais.append(F(20, ponto(-55.0, -11.0)))
    atuais.append(F(21, ponto(-55.1, -11.0)))
    assert _rodar(atuais).contagem() == (2, 1, 1)


# ---- F08: fm_id repetido ------------------------------------------------------
def test_f08_copia_colada_a_que_casa_com_a_base_fica():
    atuais = copia(base_pontos())
    colada = F(0, ponto(-55.30, -11.70), fm_id="a", rev=3, nome="Nascente", descricao="olho d'água")
    atuais.append(colada)       # fid 0 < fid 1, mas a original (fid 1) é a que casa com a base
    res = _rodar(atuais)
    assert _ops(res) == [("criar", "id-1")]
    assert res.mudancas[0].fid == 0
    assert any("0" in a for a in res.avisos)


def test_f08_empate_fica_a_de_menor_fid():
    atuais = copia(base_pontos())
    atuais[0].geom = ponto(-55.48, -11.86)                       # fid 1 mexida
    atuais.append(F(9, ponto(-55.49, -11.86), fm_id="a", rev=3))  # cópia também mexida
    res = _rodar(atuais)
    assert sorted(_ops(res)) == [("alterar", "a"), ("criar", "id-1")]
    alterar = [m for m in res.mudancas if m.op == "alterar"][0]
    assert alterar.fid == 1


def test_f08_tres_copias():
    atuais = copia(base_pontos())
    for fid in (30, 31):
        atuais.append(F(fid, ponto(-55.47, -11.86), fm_id="a", rev=3, nome="Nascente",
                        descricao="olho d'água"))
    res = _rodar(atuais)
    assert _ops(res) == [("criar", "id-1"), ("criar", "id-2")]
    assert sorted(m.fid for m in res.mudancas) == [30, 31]


# ---- F09: sem a coluna fm_id --------------------------------------------------
def test_f09_sem_coluna_so_como_camada_nova():
    atuais = [F(f.fid, f.geom, **f.atributos_proprios()) for f in base_pontos()]
    res = _rodar(atuais, info=info_pontos(tem_coluna_fm_id=False))
    assert res.modo == cmp.MODO_NOVA
    assert [m.op for m in res.mudancas] == ["criar"] * 3
    assert res.nova_camada["nome"] == "Pontos"
    assert res.nova_camada["tipo_geometria"] == "Point"
    assert res.cabecalho_lote() == {"nova_camada": res.nova_camada}
    assert all(m.op != "apagar" for m in res.mudancas)


def test_camada_do_usuario_sem_base_vai_como_nova():
    campos = [("talhao", "texto"), ("fid", "inteiro")]
    info = cmp.InfoCamada("minha", "Talhões 2027", "MultiPolygon", campos=campos)
    res = comparar(info, None, [F(1, area(-55, -11))], estado(), Contador())
    assert res.modo == cmp.MODO_NOVA
    assert res.nova_camada["tipo_geometria"] == "Polygon"
    assert res.nova_camada["campos"] == [{"nome": "talhao", "tipo": "texto"}]


# ---- F10: campos ----------------------------------------------------------------
def test_f10_campo_novo_com_valor_vai():
    atuais = copia(base_pontos())
    atuais[1].atributos["altura_m"] = 3.5
    res = _rodar(atuais)
    assert res.mudancas[0].para_dict()["atributos"] == {"altura_m": 3.5}


def test_f10_campo_novo_vazio_nao_marca_tudo_como_alterado():
    atuais = copia(base_pontos())
    for f in atuais:
        f.atributos["observacao"] = None
    assert _rodar(atuais).mudancas == []


def test_f10_campo_removido_nao_manda_apagar_valor():
    atuais = copia(base_pontos())
    for f in atuais:
        del f.atributos["descricao"]
    assert _rodar(atuais).mudancas == []


# ---- F11: tipo de geometria -----------------------------------------------------
def test_f11_tipo_da_camada_mudou_recusa():
    res = _rodar(copia(base_pontos()), info=info_pontos(tipo_geom="Polygon"))
    assert res.modo == cmp.MODO_RECUSADA
    assert "Point" in res.motivo and "Polygon" in res.motivo
    assert res.mudancas == []


def test_f11_multi_da_mesma_familia_passa():
    res = _rodar(copia(base_pontos()), info=info_pontos(tipo_geom="MultiPoint"))
    assert res.modo == cmp.MODO_VINCULADA


def test_f11_feicao_de_outro_tipo_e_recusada():
    atuais = copia(base_pontos()) + [F(40, linha((-55, -11), (-55.1, -11.1)))]
    res = _rodar(atuais)
    assert res.mudancas == []
    assert [r.fid for r in res.recusas] == [40]


def test_src_diferente_de_4674_recusa():
    res = _rodar(copia(base_pontos()), info=info_pontos(srid="EPSG:31982"))
    assert res.modo == cmp.MODO_RECUSADA and "4674" in res.motivo


# ---- F12: geometria inválida/vazia --------------------------------------------
def test_f12_invalida_e_recusada_e_nao_vira_apagar():
    atuais = copia(base_pontos())
    atuais[0].veredito = "anel se cruza"
    atuais[0].geom = ponto(-55.0, -11.0)
    res = _rodar(atuais)
    assert res.mudancas == []
    assert len(res.recusas) == 1 and res.recusas[0].fid == 1
    assert "anel se cruza" in res.recusas[0].texto()


def test_f12_vazia_e_recusada():
    atuais = copia(base_pontos()) + [F(50, None), F(51, {"type": "Point", "coordinates": []})]
    res = _rodar(atuais)
    assert res.mudancas == []
    assert [r.fid for r in res.recusas] == [50, 51]


# ---- H: camada protegida --------------------------------------------------------
def test_h_camada_protegida_nunca_entra():
    atuais = [F(1, linha((-55, -11), (-55.2, -11.2)))]
    res = _rodar(atuais, info=info_pontos(tipo_geom="LineString", protegida=True))
    assert res.modo == cmp.MODO_PROTEGIDA and res.mudancas == []


def test_protegida_por_nome():
    for nome in ("trilhas", "Trilhas gravadas", "parcelas", "Árvores", "arvores_2026"):
        assert protegida_por_nome(nome), nome
    for nome in ("pontos", "areas", "linhas", "talhoes"):
        assert not protegida_por_nome(nome), nome
    assert protegida_por_nome("qualquer", ["fid", "FM_PROTEGIDA"])


# ---- tolerância ------------------------------------------------------------------
def test_tolerancia_de_coordenada_nao_gera_alterada_falsa():
    atuais = copia(base_pontos())
    atuais[0].geom = ponto(-55.47 + 4e-10, -11.86 - 4e-10)
    assert _rodar(atuais).mudancas == []
    atuais[0].geom = ponto(-55.47 + 1e-7, -11.86)
    assert _ops(_rodar(atuais)) == [("alterar", "a")]


def test_tolerancia_de_numero():
    assert valores_iguais(1, 1.0)
    assert valores_iguais(0.1 + 0.2, 0.3)
    assert not valores_iguais(1.0, 1.001)
    assert not valores_iguais(True, 1)
    assert valores_iguais(None, None) and not valores_iguais(None, 0)
    assert geometrias_iguais(ponto(1, 2), ponto(1 + 1e-10, 2))
    assert not geometrias_iguais(ponto(1, 2), {"type": "MultiPoint", "coordinates": [[1, 2]]})


# ---- id desconhecido ---------------------------------------------------------
def test_id_de_fora_da_camada_vai_como_nova():
    atuais = copia(base_pontos()) + [F(60, ponto(-55, -11), fm_id="zzz", rev=9)]
    res = _rodar(atuais)
    assert _ops(res) == [("criar", "id-1")]
    assert res.avisos


# ---- embaralhamento e idempotência -------------------------------------------
def _cenario_misto():
    atuais = copia(base_pontos())
    atuais[0].geom = ponto(-55.475, -11.86)
    del atuais[1]
    atuais.append(F(7, ponto(-55.3, -11.7), nome="Nova 1"))
    atuais.append(F(8, ponto(-55.2, -11.6), nome="Nova 2"))
    atuais.append(F(9, ponto(-55.47, -11.86), fm_id="a", rev=3, nome="Nascente"))  # cópia
    return atuais


def test_embaralhar_a_ordem_nao_muda_o_resultado():
    ref = None
    for semente in range(8):
        rnd = random.Random(semente)
        atuais = _cenario_misto()
        base = base_pontos()
        rnd.shuffle(atuais)
        rnd.shuffle(base)
        res = comparar(info_pontos(), base, atuais, EstadoCamada(), Contador())
        saida = ([m.para_dict() for m in res.mudancas], [r.fid for r in res.recusas], res.avisos)
        if ref is None:
            ref = saida
        assert saida == ref, semente


def test_comparar_duas_vezes_da_os_mesmos_ids():
    est = EstadoCamada()
    ids = Contador()
    r1 = comparar(info_pontos(), base_pontos(), _cenario_misto(), est, ids)
    r2 = comparar(info_pontos(), base_pontos(), _cenario_misto(), est, ids)
    assert [m.para_dict() for m in r1.mudancas] == [m.para_dict() for m in r2.mudancas]
    assert ids.n == 3   # 3 novas (2 + a cópia); nenhum id gerado na 2ª vez


def test_estado_vai_e_volta_em_dict():
    est = EstadoCamada()
    comparar(info_pontos(), base_pontos(), _cenario_misto(), est, Contador())
    outro = EstadoCamada.de_dict(est.para_dict())
    r = comparar(info_pontos(), base_pontos(), _cenario_misto(), outro, Contador("x"))
    assert all(not m.fm_id.startswith("x") for m in r.mudancas)


def test_trocar_de_modo_zera_o_estado():
    est = EstadoCamada()
    comparar(info_pontos(), base_pontos(), _cenario_misto(), est, Contador())
    assert est.ids_locais
    comparar(info_pontos(tem_coluna_fm_id=False), base_pontos(), _cenario_misto(), est, Contador())
    assert est.modo == cmp.MODO_NOVA and est.fm_layer_id_novo
