# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""Guardas de fonte: regras D2/D5/G1 conferidas no código do plugin."""
import ast
import io
import os

import pytest

from forestmap.nucleo.versao import VERSAO

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACOTE = os.path.join(RAIZ, "forestmap")
CABECALHO = "Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later"


def _arquivos_py():
    saida = []
    for pasta, subpastas, arquivos in os.walk(PACOTE):
        subpastas[:] = [s for s in subpastas if s != "__pycache__"]
        for nome in arquivos:
            if nome.endswith(".py"):
                saida.append(os.path.join(pasta, nome))
    return sorted(saida)


ARQUIVOS = _arquivos_py()


def _ler(caminho):
    with io.open(caminho, "r", encoding="utf-8", newline="") as f:
        return f.read()


def _modulos_importados(arvore):
    for no in ast.walk(arvore):
        if isinstance(no, ast.Import):
            for nome in no.names:
                yield nome.name
        elif isinstance(no, ast.ImportFrom):
            if no.level == 0 and no.module:
                yield no.module


def test_ha_arquivos_para_conferir():
    # guarda contra "verde falso": se a busca não achar nada, os testes abaixo
    # passariam sem conferir coisa alguma
    assert len(ARQUIVOS) >= 10


@pytest.mark.parametrize("caminho", ARQUIVOS, ids=lambda c: os.path.relpath(c, PACOTE))
def test_cabecalho_gpl(caminho):
    assert CABECALHO in _ler(caminho)[:400]


@pytest.mark.parametrize("caminho", ARQUIVOS, ids=lambda c: os.path.relpath(c, PACOTE))
def test_imports_permitidos(caminho):
    arvore = ast.parse(_ler(caminho))
    proibidos = ("PyQt5", "PyQt6", "sip", "pickle", "subprocess", "requests",
                 "urllib.request", "urllib3", "http.client", "socket", "marshal",
                 "dataclasses", "shelve")
    no_nucleo = os.sep + "nucleo" + os.sep in caminho
    for modulo in _modulos_importados(arvore):
        raiz = modulo.split(".")[0]
        assert modulo not in proibidos and raiz not in proibidos, (caminho, modulo)
        if no_nucleo:
            assert raiz not in ("qgis", "PyQt5", "PyQt6"), (caminho, modulo)


@pytest.mark.parametrize("caminho", ARQUIVOS, ids=lambda c: os.path.relpath(c, PACOTE))
def test_sem_construcoes_perigosas_ou_novas_demais(caminho):
    """eval/exec proibidos (G1); construções que não existem no Python 3.6 (QGIS 3.0)."""
    texto = _ler(caminho)
    arvore = ast.parse(texto)
    assert "verify=False" not in texto
    for no in ast.walk(arvore):
        if isinstance(no, ast.Call) and isinstance(no.func, ast.Name):
            assert no.func.id not in ("eval", "exec", "compile", "__import__"), (caminho, no.lineno)
        assert type(no).__name__ not in ("NamedExpr", "Match", "TypeAlias"), (caminho, no.lineno)
        if isinstance(no, ast.arguments):
            assert not getattr(no, "posonlyargs", []), (caminho, "posonly")
        if isinstance(no, (ast.AnnAssign,)):
            raise AssertionError("anotação de variável (evitar): %s:%s" % (caminho, no.lineno))
        if isinstance(no, ast.Attribute):
            assert no.attr not in ("removeprefix", "removesuffix", "fromisoformat"), (caminho, no.lineno)
        if isinstance(no, ast.ImportFrom) and no.module == "__future__":
            nomes = [n.name for n in no.names]
            assert "annotations" not in nomes, caminho


def test_versao_igual_ao_metadata():
    texto = _ler(os.path.join(PACOTE, "metadata.txt"))
    linhas = dict(lin.split("=", 1) for lin in texto.splitlines() if "=" in lin)
    assert linhas["version"].strip() == VERSAO
    assert linhas["qgisMinimumVersion"].strip() == "3.0"
    assert linhas["qgisMaximumVersion"].strip() == "4.99"
    # 0.1.12: o repositório oficial avisa que supportsQt6 é obsoleto (vale o qgisMaximumVersion).
    assert "supportsQt6" not in linhas
    assert linhas["category"].strip() == "Web"
    assert linhas["icon"].strip() == "icon.png"
    assert "Professional plan" in linhas["about"]   # 0.1.10: sem "subscription"
    assert "forestmapgeo.com.br" in linhas["about"]


def test_licenca_gpl2_sem_extensao():
    caminho = os.path.join(PACOTE, "LICENSE")
    assert os.path.isfile(caminho)
    texto = _ler(caminho)
    assert "GNU GENERAL PUBLIC LICENSE" in texto and "Version 2, June 1991" in texto
