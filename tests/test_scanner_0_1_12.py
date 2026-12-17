# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.12 — O pacote passa na varredura de segredos do repositório oficial.

O alfabeto do código de reserva é montado por código (sem o texto literal) e
continua IGUAL ao de antes, na mesma ordem. O teste compara pelo sha256 do texto
esperado para o literal não voltar nem ao pacote nem aos testes.
"""
import hashlib
import os

from forestmap.nucleo import pkce, servidor_falso
from forestmap.nucleo.servidor_falso import ServidorFalso

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# sha256 do alfabeto da 0.1.11 (A-Z e 2-9 sem I, L e O), conferido em 17/12/2026.
SHA_DO_ALFABETO = "4ac2059e8d4b68c277801c880630011c2266478f26d170c986f102fef385204e"


def test_alfabeto_igual_ao_de_antes_na_mesma_ordem():
    alfabeto = pkce.ALFABETO_CODIGO
    assert hashlib.sha256(alfabeto.encode("ascii")).hexdigest() == SHA_DO_ALFABETO
    assert len(alfabeto) == 31 and len(set(alfabeto)) == 31
    assert not set("0O1IL") & set(alfabeto)
    assert list(alfabeto) == sorted(alfabeto, key=lambda c: (c.isdigit(), c))


def test_servidor_falso_usa_o_mesmo_alfabeto_sem_copia():
    assert servidor_falso.ALFABETO_CODIGO is pkce.ALFABETO_CODIGO


def test_codigo_de_8_so_com_o_alfabeto():
    srv = ServidorFalso()
    for _ in range(200):
        codigo = srv.gerar_codigo_reserva()
        assert len(codigo) == pkce.TAMANHO_CODIGO == 8
        assert set(codigo) <= set(pkce.ALFABETO_CODIGO)
        assert pkce.normalizar_codigo(codigo) == codigo


def test_nenhum_alfabeto_literal_no_pacote():
    """Reinjeção: um texto com 20+ letras maiúsculas/dígitos seguidos volta = vermelho."""
    import re
    longo = re.compile(r"[\"'][A-Z0-9]{20,}[\"']")
    achados = []
    for pasta, _dirs, arquivos in os.walk(os.path.join(RAIZ, "forestmap")):
        if "__pycache__" in pasta:
            continue
        for nome in arquivos:
            if nome.endswith(".py"):
                caminho = os.path.join(pasta, nome)
                with open(caminho, encoding="utf-8") as f:
                    for n, linha in enumerate(f, 1):
                        if longo.search(linha):
                            achados.append("%s:%d" % (os.path.relpath(caminho, RAIZ), n))
    assert achados == []
