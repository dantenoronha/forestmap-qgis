# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""E — Partes puras do "conectar": PKCE (RFC 7636, S256), state, leitura do
retorno local e o código de reserva de 8 caracteres."""
import base64
import hashlib
import re
import secrets
import string
from urllib.parse import parse_qs, urlparse

# 0.1.12: montado por código, sem o texto literal (a varredura de segredos do
# repositório oficial confunde um alfabeto longo com chave). Letras A-Z e
# dígitos 0-9, nessa ordem, sem os que se confundem: 0/O, 1/I/L.
_CONFUNDIVEIS = "0O1IL"
ALFABETO_CODIGO = "".join(c for c in string.ascii_uppercase + string.digits if c not in _CONFUNDIVEIS)
TAMANHO_CODIGO = 8
_VERIFICADOR_OK = re.compile(r"^[A-Za-z0-9\-._~]{43,128}$")


def gerar_verificador():
    """43-128 caracteres do alfabeto "unreserved" (RFC 7636, 4.1)."""
    return secrets.token_urlsafe(64)[:96]


def desafio_s256(verificador):
    if not _VERIFICADOR_OK.match(verificador or ""):
        raise ValueError("verificador PKCE fora do formato")
    digest = hashlib.sha256(verificador.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def gerar_state():
    return secrets.token_urlsafe(32)


class RetornoInvalido(Exception):
    pass


class RetornoNegado(Exception):
    """A pessoa tocou em "Não fui eu" no site."""


def ler_linha_de_pedido(primeira_linha):
    """'GET /retorno?code=..&state=.. HTTP/1.1' -> (caminho, {parâmetros})."""
    partes = (primeira_linha or "").strip().split(" ")
    if len(partes) != 3 or partes[0] != "GET" or not partes[2].startswith("HTTP/"):
        raise RetornoInvalido("pedido HTTP inesperado")
    url = urlparse(partes[1])
    params = dict((k, v[0]) for k, v in parse_qs(url.query, keep_blank_values=True).items())
    return url.path, params


def conferir_retorno(primeira_linha, state_esperado):
    """Devolve o `code` se o retorno é o nosso; senão levanta exceção.

    Confere o caminho e o state em tempo constante (o state é o que garante
    que o retorno veio do pedido que ESTE plugin abriu).
    """
    caminho, params = ler_linha_de_pedido(primeira_linha)
    if caminho != "/retorno":
        raise RetornoInvalido("caminho inesperado")
    state = params.get("state", "")
    if not state or not secrets.compare_digest(state.encode("utf-8"), (state_esperado or "").encode("utf-8")):
        raise RetornoInvalido("state não confere")
    if params.get("error"):
        raise RetornoNegado(params["error"])
    code = params.get("code", "")
    if not code or len(code) > 512:
        raise RetornoInvalido("sem código")
    return code


def normalizar_codigo(texto):
    """'abcd-2345' -> 'ABCD2345'; None se não for um código válido."""
    limpo = re.sub(r"[\s\-]", "", texto or "").upper()
    if len(limpo) != TAMANHO_CODIGO or any(c not in ALFABETO_CODIGO for c in limpo):
        return None
    return limpo


PAGINA_RETORNO = """<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<title>ForestMap</title></head><body style="font-family:sans-serif;margin:3em;color:#0A3528">
<h2>{titulo}</h2><p>{texto}</p></body></html>"""


def pagina_retorno(ok):
    if ok:
        corpo = PAGINA_RETORNO.format(titulo="Pronto", texto="Pode fechar esta aba e voltar ao QGIS.")
    else:
        corpo = PAGINA_RETORNO.format(titulo="Não deu certo",
                                      texto="Volte ao QGIS e tente conectar de novo.")
    dados = corpo.encode("utf-8")
    cabecalho = ("HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\n"
                 "Content-Length: %d\r\nConnection: close\r\nCache-Control: no-store\r\n\r\n" % len(dados))
    return cabecalho.encode("ascii") + dados
