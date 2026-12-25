# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.16 (D-1, D-3, D-4) — o acervo de cada membro, sem misturar com o de outro."""
import os

import pytest

from ajuda import F, ponto
from forestmap.nucleo import contas, painel_estado, textos
from forestmap.nucleo.cliente import (Cliente, CofreMemoria, ContaErrada, ErroRede, SemAcesso,
                                      SemPermissaoDaEquipe, enviar_mudancas)
from forestmap.nucleo.comparar import EstadoCamada, InfoCamada, comparar
from forestmap.nucleo.copia_base import CopiaBase
from forestmap.nucleo.lote import RegistroEnvio
from forestmap.nucleo.servidor_falso import ServidorFalso

JOAO = "J" * 22
MARIA = "M" * 22
FORA = "X" * 22
PROJETO = "1733900000000000_0a1b2c3d"


@pytest.fixture
def mundo():
    srv = ServidorFalso()
    srv.adicionar_projeto({"id": PROJETO, "nome": "Meu"}, b"MEU")
    for membro, nome, dados in ((MARIA, "Maria Souza", b"DA MARIA"), (JOAO, "João Silva", b"DO JOAO")):
        srv.adicionar_membro(membro, nome).adicionar_projeto({"id": PROJETO, "nome": "Fazenda Exemplo"}, dados)
    srv.projetos_da_equipe = [{"id": PROJETO, "nome": "Fazenda Exemplo", "membros": [JOAO, MARIA, FORA]}]
    cli = Cliente(srv, CofreMemoria(), "0.1.16", "3.40.2")
    cli.conectar_por_codigo(srv.gerar_codigo_reserva(), "PC")
    return srv, cli


# ---- a chave ------------------------------------------------------------------------------
def test_chave_vai_e_volta_e_a_propria_conta_nao_muda():
    assert contas.chave(None, PROJETO) == PROJETO
    assert contas.separar(PROJETO) == (None, PROJETO)
    k = contas.chave(JOAO, PROJETO)
    assert contas.separar(k) == (JOAO, PROJETO)
    assert contas.separar("novo:" + contas.chave(JOAO, "novo_Mata: norte")) == (JOAO, "novo_Mata: norte")
    assert contas.separar("novo:novo_eq") == (None, "novo_eq")
    for ruim in ("../../x", "", "J" * 21, "J" * 21 + "/"):
        with pytest.raises(ValueError):
            contas.chave(ruim, PROJETO)


# ---- as cópias -------------------------------------------------------------------------------
def test_copias_do_mesmo_projeto_ficam_em_pastas_separadas(tmp_path):
    copia = CopiaBase(str(tmp_path))
    chaves = [PROJETO, contas.chave(JOAO, PROJETO), contas.chave(MARIA, PROJETO)]
    for k, dados in zip(chaves, (b"meu", b"joao", b"maria")):
        copia.gravar_base(k, dados, "Fazenda Exemplo")
        copia.gravar_envio(k, {"de": dados.decode()})
    assert copia.pasta(PROJETO) == os.path.join(str(tmp_path), "projetos", PROJETO)      # a de sempre
    assert copia.pasta(chaves[1]) == os.path.join(str(tmp_path), "contas", JOAO, "projetos", PROJETO)
    for k, dados in zip(chaves, (b"meu", b"joao", b"maria")):
        with open(copia.caminho_base(k), "rb") as f:
            assert f.read() == dados
        assert copia.ler_envio(k) == {"de": dados.decode()}
        assert copia.base_valida(k)


# ---- o servidor --------------------------------------------------------------------------------
def test_cada_cliente_le_a_conta_dele(mundo):
    _srv, cli = mundo
    assert cli.baixar_gpkg(PROJETO)[0] == b"MEU"
    assert cli.para_membro(JOAO).baixar_gpkg(PROJETO)[0] == b"DO JOAO"
    assert cli.para_membro(MARIA).baixar_gpkg(PROJETO)[0] == b"DA MARIA"
    assert cli.baixar_gpkg(PROJETO)[0] == b"MEU"


def test_a_marca_da_lista_de_um_nao_vale_para_o_outro(mundo):
    _srv, cli = mundo
    cli.projetos()
    joao = cli.para_membro(JOAO)
    assert [p["nome"] for p in joao.projetos_se_mudou()] == ["Fazenda Exemplo"]
    assert joao.projetos_se_mudou() is None
    assert cli.projetos_se_mudou() is None


def test_resposta_de_outra_conta_e_recusada(mundo):
    srv, cli = mundo
    original = srv._no_acervo_do_membro
    for conta in (None, MARIA):          # servidor que ignora o cabeçalho; resposta trocada
        def trocada(membro, rota, pedido, cab, conta=conta):
            r = original(membro, rota, pedido, cab)
            r.cabecalhos.pop("x-forestmap-conta")
            if conta:
                r.cabecalhos["x-forestmap-conta"] = conta
            return r
        srv._no_acervo_do_membro = trocada
        with pytest.raises(ContaErrada):
            cli.para_membro(JOAO).projetos()


def test_quem_saiu_da_equipe_nao_leva_a_tela_sem_acesso(mundo):
    srv, cli = mundo
    joao = cli.para_membro(JOAO)
    del srv.acervos[JOAO]
    with pytest.raises(SemPermissaoDaEquipe) as e:
        joao.projetos()
    assert not isinstance(e.value, SemAcesso)
    assert cli.projetos()                # a própria conta segue igual


def test_a_chave_vencida_renova_tambem_no_acervo_do_membro(mundo):
    srv, cli = mundo
    srv.vencer_chaves_de_acesso()
    assert cli.para_membro(JOAO).baixar_gpkg(PROJETO)[0] == b"DO JOAO"
    renovou = [c for _m, c, _x in srv.historico]
    assert "/qgis/renovar" in renovou


def _enviar(cli, chave, **kw):
    info = InfoCamada("qgis:1", "Pontos", "Point")
    estados, registro = {"qgis:1": EstadoCamada()}, RegistroEnvio()

    def tudo():
        return [comparar(info, None, [F(1, ponto(-55.1, -11.1), nome="A")], estados["qgis:1"])]
    cliente = cli if contas.conta_de(chave) is None else cli.para_membro(contas.conta_de(chave))
    return enviar_mudancas(cliente, tudo, contas.destino_para_o_servidor({"projeto_id": chave}), "PC", estados,
                           registro, lambda: "2026-12-24T10:00:00", **kw)


def test_o_envio_vai_para_o_celular_do_membro_com_o_id_de_verdade(mundo):
    srv, cli = mundo
    r = _enviar(cli, contas.chave(JOAO, PROJETO))
    assert r.completo and len(r.aceitos) == 1
    assert srv.lotes == {} and srv.acervos[MARIA].lotes == {}
    lote = list(srv.acervos[JOAO].lotes.values())[0]
    assert lote["corpo"]["destino"] == {"projeto_id": PROJETO}
    assert JOAO not in str(lote["corpo"])


def test_contrato_vencido_abre_mas_nao_envia(mundo):
    srv, cli = mundo
    srv.equipe["estado"] = "soBaixar"
    assert cli.para_membro(JOAO).baixar_gpkg(PROJETO)[0] == b"DO JOAO"
    r = _enviar(cli, contas.chave(JOAO, PROJETO))
    assert isinstance(r.erro, SemPermissaoDaEquipe)
    assert contas.equipe_da_conta(cli.conta()).pode_enviar is False


def test_rede_caiu_nada_muda_de_conta(mundo):
    srv, cli = mundo
    srv.falhar_proximos(1)
    with pytest.raises(ErroRede):
        cli.para_membro(JOAO).projetos()


# ---- o que o painel decide ------------------------------------------------------------------------
def test_seletor_so_para_quem_administra(mundo):
    srv, cli = mundo
    equipe = contas.equipe_da_conta(cli.conta())
    assert contas.opcoes_do_seletor(equipe) == [
        ("Minha conta", None), ("Projetos da equipe", contas.EQUIPE), ("João Silva", JOAO), ("Maria Souza", MARIA)]
    assert equipe.projetos[0]["membros"] == [JOAO, MARIA]          # quem não é mais membro não entra
    srv.equipe = None
    assert contas.equipe_da_conta(cli.conta()) is None
    assert contas.opcoes_do_seletor(None) == []


def test_membro_com_id_estranho_nunca_entra():
    e = contas.equipe_da_conta({"equipe": {"estado": "liberado", "membros": [
        {"id": "../../fora", "nome": "X"}, {"id": JOAO, "nome": ""}, "lixo"], "projetos": ["lixo", {"id": 3}]}})
    assert [m["id"] for m in e.membros] == [JOAO] and e.nome(JOAO) == textos.MEMBRO_SEM_NOME
    assert e.projetos == []


def test_escolha_volta_para_a_propria_conta_quando_o_membro_sai(mundo):
    srv, cli = mundo
    equipe = contas.equipe_da_conta(cli.conta())
    assert contas.escolha_que_vale(JOAO, equipe) == JOAO
    assert contas.escolha_que_vale(contas.EQUIPE, equipe) == contas.EQUIPE
    assert contas.escolha_que_vale(FORA, equipe) is None
    assert contas.escolha_que_vale(JOAO, None) is None


def test_camada_de_uma_conta_nunca_entra_no_envio_de_outra():
    """Sem isto, o projeto que não está na lista da tela pareceria apagado (E1) e a camada
    do João iria para a conta de quem está no QGIS."""
    joao, maria = contas.chave(JOAO, PROJETO), contas.chave(MARIA, PROJETO)
    entra = painel_estado.camada_entra_no_envio
    assert entra(joao, joao, [joao], True) is True
    assert entra(joao, "outro", ["outro"], True) is False
    assert entra(joao, maria, [maria], True) is False
    assert entra(PROJETO, joao, [joao], True) is False
    assert entra(contas.chave(JOAO, "sem_projeto"), contas.chave(JOAO, "p2"), [], True) is False
    assert entra("novo:" + contas.chave(JOAO, "novo_x"), "sem_projeto", [], True) is False
    assert entra(None, joao, [joao], True) is True                 # camada da pessoa: sim
    assert entra("apagado", PROJETO, [PROJETO], True) is True      # E1 na mesma conta: igual a antes
    assert entra(contas.chave(JOAO, "apagado"), joao, [joao], True) is True


def test_a_confirmacao_diz_de_quem_e_o_celular(mundo):
    equipe = contas.equipe_da_conta(mundo[1].conta())
    assert contas.para_quem_vai(contas.chave(JOAO, PROJETO), equipe) == "Vai para o celular de João Silva."
    assert contas.para_quem_vai(PROJETO, equipe) == ""


def test_nomes_dos_grupos_e_copias_abertas(mundo):
    equipe = contas.equipe_da_conta(mundo[1].conta())
    item = contas.projetos_do_membro([{"id": PROJETO, "nome": "Fazenda Exemplo"}], JOAO, "João Silva")[0]
    assert item["id"] == contas.chave(JOAO, PROJETO)
    assert contas.nome_no_qgis(item) == "Fazenda Exemplo · João Silva"
    assert contas.nome_no_qgis({"id": "p", "nome": "Meu"}) == "Meu"
    abertos = {PROJETO, contas.chave(MARIA, PROJETO), contas.chave(JOAO, PROJETO), contas.chave(JOAO, "so-dele"),
               contas.chave(FORA, PROJETO)}
    assert contas.copias_da_equipe(abertos, equipe) == [(PROJETO, JOAO), (PROJETO, MARIA)]
    assert contas.sub_do_projeto_da_equipe({"membros": [JOAO]}) == "1 membro"
    assert contas.sub_do_projeto_da_equipe({"membros": []}) == textos.EQUIPE_SEM_MEMBROS


def test_o_projeto_do_membro_abre_na_equipe_do_site():
    assert painel_estado.endereco_web({"id": contas.chave(JOAO, PROJETO)}) == painel_estado.URL_CONTA + "#equipe"
    assert painel_estado.endereco_web({"id": "p1"}).endswith("#projetos/p1")
