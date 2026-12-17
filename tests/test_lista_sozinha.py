# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.11 Parte L: a lista "Meus projetos" se atualiza sozinha (marca + 304)."""
import io
import os

import pytest

from forestmap.nucleo import painel_estado as pe
from forestmap.nucleo.cliente import Cliente, CofreMemoria
from forestmap.nucleo.servidor_falso import ServidorFalso

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _painel():
    with io.open(os.path.join(RAIZ, "forestmap", "ui", "painel.py"), encoding="utf-8") as f:
        return f.read()


def _conectado():
    srv = ServidorFalso()
    cli = Cliente(srv, CofreMemoria(), "0.1.11", "3.40")
    cli.conectar_por_codigo(srv.gerar_codigo_reserva(), "ESCRITORIO-01")
    srv.adicionar_projeto({"id": "p1", "nome": "Fazenda", "atualizado_em": "2026-12-16T10:00:00"}, b"gpkg-1")
    return srv, cli


# ---- deve_consultar (pura) -------------------------------------------------------
@pytest.mark.parametrize("motivo", pe.MOTIVOS_DA_LISTA)
def test_os_quatro_eventos_consultam(motivo):
    assert pe.deve_consultar(motivo, consultando=False, conectado=True, na_principal=True, painel_visivel=True)


@pytest.mark.parametrize("motivo", pe.MOTIVOS_DA_LISTA)
def test_um_pedido_por_vez(motivo):
    assert not pe.deve_consultar(motivo, consultando=True, conectado=True, na_principal=True, painel_visivel=True)


@pytest.mark.parametrize("motivo", pe.MOTIVOS_DA_LISTA)
def test_desconectado_ou_fora_da_principal_nao_consulta(motivo):
    assert not pe.deve_consultar(motivo, False, conectado=False, na_principal=True, painel_visivel=True)
    assert not pe.deve_consultar(motivo, False, conectado=True, na_principal=False, painel_visivel=True)


def test_painel_escondido_so_o_recarregar():
    for motivo in (pe.MOTIVO_VISIVEL, pe.MOTIVO_ATIVO, pe.MOTIVO_DEPOIS_ENVIO):
        assert not pe.deve_consultar(motivo, False, True, True, painel_visivel=False)
    assert pe.deve_consultar(pe.MOTIVO_RECARREGAR, False, True, True, painel_visivel=False)


def test_motivo_desconhecido_relogio_nunca():
    assert not pe.deve_consultar("relogio", False, True, True, True)


def test_0_1_15_atualizar_sozinha_desligado():
    """I5: desligado, o painel visível e o QGIS ativo não consultam; o Recarregar e a
    consulta depois de um envio continuam."""
    for motivo in (pe.MOTIVO_VISIVEL, pe.MOTIVO_ATIVO):
        assert not pe.deve_consultar(motivo, False, True, True, True, atualizar_sozinha=False)
        assert pe.deve_consultar(motivo, False, True, True, True, atualizar_sozinha=True)
    assert pe.deve_consultar(pe.MOTIVO_RECARREGAR, False, True, True, True, atualizar_sozinha=False)
    assert pe.deve_consultar(pe.MOTIVO_DEPOIS_ENVIO, False, True, True, True, atualizar_sozinha=False)


# ---- marca + 304 (cliente com o servidor falso) -----------------------------------
def test_nada_mudou_e_304_sem_corpo():
    srv, cli = _conectado()
    assert [p["id"] for p in cli.projetos()] == ["p1"]
    assert cli.marca_projetos and cli.marca_projetos.startswith('"')
    assert cli.projetos_se_mudou() is None
    assert srv.historico[-1][2] == 304


def test_mudou_no_celular_volta_a_lista_e_a_marca_nova():
    srv, cli = _conectado()
    cli.projetos()
    marca = cli.marca_projetos
    srv.adicionar_projeto({"id": "p2", "nome": "Talhão", "atualizado_em": "2026-12-16T11:00:00"}, b"gpkg-2")
    lista = cli.projetos_se_mudou()
    assert sorted(p["id"] for p in lista) == ["p1", "p2"]
    assert cli.marca_projetos != marca
    assert cli.projetos_se_mudou() is None


def test_sem_marca_pede_a_lista_inteira():
    srv, cli = _conectado()
    assert cli.marca_projetos is None
    assert [p["id"] for p in cli.projetos_se_mudou()] == ["p1"]
    assert srv.historico[-1][2] == 200


# ---- guardas de fonte do painel ----------------------------------------------------
def test_painel_liga_os_eventos_e_nao_tem_relogio():
    painel = _painel()
    assert "self.visibilityChanged.connect(self._visibilidade_mudou)" in painel
    assert "applicationStateChanged.connect(self._estado_do_app_mudou)" in painel
    assert "ApplicationActive" in painel
    assert "consultar_lista(painel_estado.MOTIVO_DEPOIS_ENVIO)" in painel
    assert "setInterval" not in painel and "QTimer()" not in painel   # nada de consulta por relógio


def test_painel_redesenha_mantendo_busca_e_rolagem():
    painel = _painel()
    trecho = painel[painel.index("def _desenhar_cartoes"):]
    trecho = trecho[:trecho.index("\n    def ")]
    assert "self.busca.text()" in trecho and "setText" not in trecho
    assert "manter_rolagem" in trecho and "barra.setValue" in trecho
    assert "self._atualizar_aviso_vazio()" in trecho     # regra 0.1.8 do aviso fechado
