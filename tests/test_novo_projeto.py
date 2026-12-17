# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.14 (decisão 47, R5/N1-N4): "Novo projeto" — nome, chave, estado do card e a
demonstração criando o projeto na conta depois do primeiro envio."""
from forestmap.nucleo import exemplo, novo_projeto as npj
from forestmap.nucleo.lote import fixar_destino_novo
from forestmap.nucleo.servidor_falso import ServidorFalso

CONTA = ["Faz. Camilotti", "Lotes Alisson", "Talhão 12 — Inventário"]


def test_nome_obrigatorio_sem_espacos_ate_80():
    assert npj.validar_nome("", CONTA) == (False, "Digite o nome do projeto.")
    assert npj.validar_nome("    ", CONTA) == (False, "Digite o nome do projeto.")
    assert npj.validar_nome(None, CONTA)[0] is False
    assert npj.validar_nome("x" * 81, CONTA) == (False, "Use até 80 letras no nome.")
    assert npj.validar_nome("x" * 80, CONTA) == (True, "")
    assert npj.validar_nome("  " + "x" * 80 + "  ", CONTA) == (True, "")   # pontas não contam
    assert npj.limpar_nome("  Fazenda Nova  ") == "Fazenda Nova"


def test_nome_igual_a_projeto_da_conta_sem_acento_e_sem_caixa():
    repetido = (False, "Já existe um projeto com esse nome.")
    assert npj.validar_nome("faz. camilotti", CONTA) == repetido
    assert npj.validar_nome("TALHAO 12 — INVENTARIO", CONTA) == repetido       # sem acento
    assert npj.validar_nome("  Lotes   Alisson ", CONTA) == repetido            # espaços a mais
    assert npj.validar_nome("Lotes Alisson 2", CONTA) == (True, "")
    assert npj.validar_nome("Fazenda Nova", []) == (True, "")
    assert npj.validar_nome("Fazenda Nova", [None, ""]) == (True, "")


def test_chave_do_destino_novo_e_a_de_sempre():
    assert npj.chave_destino_novo("Fazenda Nova") == "novo_Fazenda Nova"
    assert npj.chave_destino_novo("  Fazenda Nova ") == "novo_Fazenda Nova"


def test_estado_e_card_do_grupo_novo():
    e = npj.estado_do_grupo_novo
    assert e(None, False, ["a"]) == npj.SEM_ENVIO
    assert e("uuid-1", False, ["a"]) == npj.SEM_ENVIO          # id guardado antes do envio: ainda não enviou
    assert e("uuid-1", True, ["a"]) == npj.ENVIADO             # aceito, a lista ainda não mostra
    assert e("uuid-1", True, ["a", "uuid-1"]) == npj.NA_CONTA
    assert npj.cartao_do_grupo_novo(npj.SEM_ENVIO) == ("Ainda não enviado", "pendente")
    assert npj.cartao_do_grupo_novo(npj.ENVIADO)[1] == "espera"
    assert npj.cartao_do_grupo_novo(npj.NA_CONTA) is None      # vira o card normal do projeto


def test_id_do_projeto_novo_e_gerado_uma_vez():
    ids = iter(["uuid-1", "uuid-2"])
    destino, guardar = fixar_destino_novo({"novo_projeto_nome": "Fazenda Nova"}, None, lambda: next(ids))
    assert guardar == "uuid-1" and destino["novo_projeto_id"] == "uuid-1"
    destino, guardar = fixar_destino_novo({"novo_projeto_nome": "Fazenda Nova"}, "uuid-1", lambda: next(ids))
    assert guardar == "uuid-1"                                 # o segundo envio leva o mesmo id


def test_demonstracao_cria_o_projeto_na_conta_so_depois_de_aplicado(tmp_path):
    srv = ServidorFalso()
    pid = "d79a6026-9920-46a2-a2ff-11cc396742ef"
    srv.lotes["L1"] = {"id_lote": "L1", "situacao": "recebido", "ordem": 1, "corpo": {
        "destino": {"novo_projeto_nome": "Fazenda Nova", "novo_projeto_id": pid},
        "camadas": [{"nova_camada": {"nome": "Rascunho", "tipo_geometria": "Point"},
                     "mudancas": [{"op": "criar", "fm_id": "f1", "atributos": {"nome": "P1"},
                                   "geometria": {"type": "Point", "coordinates": [-55.4, -11.8]}}]}]}}
    assert exemplo.criar_projetos_novos(srv, str(tmp_path)) == []          # ainda não aplicado
    assert pid not in [p["id"] for p in srv.projetos]
    srv.aplicar_todos()
    assert exemplo.criar_projetos_novos(srv, str(tmp_path), "2026-12-17T10:00:00") == [pid]
    p = [x for x in srv.projetos if x["id"] == pid][0]
    assert p["nome"] == "Fazenda Nova" and p["contagens"]["pontos"] == 1 and srv.arquivos[pid]
    assert exemplo.criar_projetos_novos(srv, str(tmp_path)) == []          # uma vez só


def test_criar_de_novo_com_o_mesmo_nome_comeca_do_zero_se_nunca_enviou():
    """Visto no teste do QGIS: restos de um destino "novo_<nome>" que nunca foi aceito
    (id proposto, camadas lembradas) não podem valer para o grupo criado agora."""
    nunca = {"novo_projeto_id": "uuid-velho", "camadas": {"qgis:a": {}}, "registro": {"aceitos": {}}}
    assert npj.envio_ao_criar(nunca) == {}
    assert npj.envio_ao_criar(None) == {}
    aceito = {"novo_projeto_id": "uuid-1", "registro": {"aceitos": {"L1": {"hora": "x"}}}}
    assert npj.envio_ao_criar(aceito) == aceito                 # já enviado: mesmo projeto, mesmo id
    assert npj.foi_enviado(aceito) and not npj.foi_enviado(nunca)


def test_virar_projeto_junta_o_envio_sem_perder_nada():
    """N4: o que foi enviado ao destino novo passa a valer para o projeto (nada sai em
    dobro), mesmo que o projeto já tenha envio guardado; o do projeto prevalece."""
    novo = {"novo_projeto_id": "uuid-1", "camadas": {"qgis:rascunho": {"x": 1}, "qgis:solta": {"x": 2}},
            "registro": {"pendentes": {}, "aceitos": {"L1": {"hora": "h1"}}}}
    projeto = {"camadas": {"fm:uuid-1:pontos": {"y": 1}, "qgis:solta": {"x": 9}},
               "registro": {"pendentes": {}, "aceitos": {"L2": {"hora": "h2"}}}}
    junto = npj.juntar_envio(novo, projeto)
    assert junto["camadas"] == {"qgis:rascunho": {"x": 1}, "qgis:solta": {"x": 9}, "fm:uuid-1:pontos": {"y": 1}}
    assert set(junto["registro"]["aceitos"]) == {"L1", "L2"}
    assert npj.juntar_envio(novo, {})["camadas"] == novo["camadas"]
    assert npj.juntar_envio({}, {}) == {"camadas": {}, "registro": {"pendentes": {}, "aceitos": {}}}
