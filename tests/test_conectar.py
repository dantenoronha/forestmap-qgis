# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""Parte E — PKCE, state, retorno local, código de reserva e logs sem segredo."""
import base64
import hashlib

import pytest

from forestmap.nucleo import pkce
from forestmap.nucleo.cliente import Cliente, CofreMemoria, ErroServidor
from forestmap.nucleo.registro import limpar, mascarar_email
from forestmap.nucleo.servidor_falso import ServidorFalso, ler_retorno


def test_verificador_e_desafio_s256():
    v = pkce.gerar_verificador()
    assert 43 <= len(v) <= 128
    d = pkce.desafio_s256(v)
    esperado = base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()).decode().rstrip("=")
    assert d == esperado and "=" not in d
    assert pkce.gerar_verificador() != v


def test_vetor_da_rfc_7636():
    # Apêndice B da RFC 7636
    v = "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"
    assert pkce.desafio_s256(v) == "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"


def test_verificador_curto_recusado():
    with pytest.raises(ValueError):
        pkce.desafio_s256("curto")


def test_retorno_certo_devolve_o_codigo():
    st = pkce.gerar_state()
    linha = "GET /retorno?code=abc123&state=%s HTTP/1.1\r\n" % st
    assert pkce.conferir_retorno(linha, st) == "abc123"


@pytest.mark.parametrize("linha", [
    "GET /retorno?code=abc123&state=OUTRO HTTP/1.1",
    "GET /retorno?code=abc123 HTTP/1.1",
    "GET /favicon.ico HTTP/1.1",
    "POST /retorno?code=abc&state=S HTTP/1.1",
    "lixo",
    "",
    "GET /retorno?state=S HTTP/1.1",
])
def test_retorno_invalido(linha):
    with pytest.raises(pkce.RetornoInvalido):
        pkce.conferir_retorno(linha, "S")


def test_retorno_negado():
    with pytest.raises(pkce.RetornoNegado):
        pkce.conferir_retorno("GET /retorno?error=negado&state=S HTTP/1.1", "S")


def test_pagina_de_retorno_e_http_valido():
    r = pkce.pagina_retorno(True)
    cab, corpo = r.split(b"\r\n\r\n", 1)
    assert cab.startswith(b"HTTP/1.1 200 OK")
    assert b"Content-Length: %d" % len(corpo) in cab


def test_codigo_de_reserva():
    assert pkce.normalizar_codigo("abcd-2345") == "ABCD2345"
    assert pkce.normalizar_codigo(" ABCD 2345 ") == "ABCD2345"
    assert pkce.normalizar_codigo("ABCD234") is None          # curto
    assert pkce.normalizar_codigo("ABCD2340") is None         # 0 não existe no alfabeto
    assert pkce.normalizar_codigo("ABCDI345") is None         # I também não


# ---- fluxo completo contra o servidor falso --------------------------------------
def test_fluxo_pkce_completo():
    srv = ServidorFalso()
    cli = Cliente(srv, CofreMemoria(), "0.1.0", "3.40")
    v, st = pkce.gerar_verificador(), pkce.gerar_state()
    inicio = cli.iniciar_conexao(pkce.desafio_s256(v), st, 51234, "ESCRITORIO-01")
    assert inicio["url"].startswith("https://forestmapgeo.com.br/conta/qgis")
    retorno = srv.aprovar_no_site(inicio["pedido"])
    assert retorno.startswith("http://127.0.0.1:51234/retorno?")
    linha = "GET %s HTTP/1.1" % retorno[len("http://127.0.0.1:51234"):]
    code = pkce.conferir_retorno(linha, st)
    cli.trocar_codigo(code, v)
    assert cli.conectado() and cli.conta()["estado"] == "liberado"
    assert srv.computadores == ["ESCRITORIO-01"]


def test_verificador_errado_nao_conecta():
    srv = ServidorFalso()
    cli = Cliente(srv, CofreMemoria(), "0.1.0", "3.40")
    v, st = pkce.gerar_verificador(), pkce.gerar_state()
    inicio = cli.iniciar_conexao(pkce.desafio_s256(v), st, 1, "PC")
    code = ler_retorno(srv.aprovar_no_site(inicio["pedido"]))["code"]
    with pytest.raises(ErroServidor) as e:
        cli.trocar_codigo(code, pkce.gerar_verificador())
    assert e.value.codigo == 400 and not cli.conectado()


def test_codigo_de_retorno_e_de_uso_unico():
    srv = ServidorFalso()
    cli = Cliente(srv, CofreMemoria(), "0.1.0", "3.40")
    v, st = pkce.gerar_verificador(), pkce.gerar_state()
    inicio = cli.iniciar_conexao(pkce.desafio_s256(v), st, 1, "PC")
    code = ler_retorno(srv.aprovar_no_site(inicio["pedido"]))["code"]
    cli.trocar_codigo(code, v)
    with pytest.raises(ErroServidor):
        cli.trocar_codigo(code, v)


def test_codigo_de_reserva_uso_unico_e_validade():
    t = [1000.0]
    srv = ServidorFalso(lambda: t[0])
    cli = Cliente(srv, CofreMemoria(), "0.1.0", "3.40", lambda: t[0])
    codigo = srv.gerar_codigo_reserva()
    cli.conectar_por_codigo(codigo, "PC")
    with pytest.raises(ErroServidor):
        cli.conectar_por_codigo(codigo, "PC")
    vencido = srv.gerar_codigo_reserva()
    t[0] += 601
    with pytest.raises(ErroServidor):
        cli.conectar_por_codigo(vencido, "PC")


# ---- logs ---------------------------------------------------------------------------
def test_email_mascarado():
    assert mascarar_email("joao.campo@example.com") == "j***@example.com"


def test_log_sem_segredo():
    texto = ('Authorization: Bearer abcDEF123-_.xyz | code=Zx9_kk22 state=qwerty123 '
             '{"chave": "segredo123456", "renovacao": "outrosegredo99"} codigo=ABCD2345 '
             'maria.ss@example.com')
    limpo = limpar(texto)
    for segredo in ("abcDEF123", "Zx9_kk22", "qwerty123", "segredo123456", "outrosegredo99", "ABCD2345",
                    "maria.ss@"):
        assert segredo not in limpo, segredo
    assert "m***@example.com" in limpo
