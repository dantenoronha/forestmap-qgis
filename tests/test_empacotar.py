# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""Parte G — o zip sai limpo e o GeoPackage de exemplo não aceita SQL livre."""
import os
import sys
import zipfile

import pytest

from forestmap.nucleo import gpkg
from forestmap.nucleo.versao import VERSAO

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "ferramentas"))
import empacotar  # noqa: E402


def test_zip_limpo(tmp_path, capsys):
    saida = str(tmp_path / "plugin.zip")
    empacotar.main(saida)
    with zipfile.ZipFile(saida) as z:
        nomes = z.namelist()
    assert "forestmap/__init__.py" in nomes and "forestmap/metadata.txt" in nomes
    assert "forestmap/LICENSE" in nomes and "forestmap/icon.png" in nomes
    assert all(n.startswith("forestmap/") for n in nomes)
    assert not any("__pycache__" in n or n.endswith(".pyc") or "/tests/" in n for n in nomes)
    binarios = [n for n in nomes if not n.endswith((".py", ".txt", ".md")) and not n.endswith("LICENSE")]
    assert binarios == ["forestmap/icon.png"]
    assert os.path.getsize(saida) < 25 * 1024 * 1024
    assert "version=%s" % VERSAO in capsys.readouterr().out  # metadata e versao.py juntos


@pytest.mark.parametrize("tabela,tipo", [('x"; DROP TABLE y; --', "POINT"), ("Pontos", "POINT"),
                                         ("pontos", "POINT); DROP TABLE x; --")])
def test_gravar_camada_recusa_nome_livre(tmp_path, tabela, tipo):
    with pytest.raises(ValueError):
        gpkg.gravar_gpkg(str(tmp_path / "x.gpkg"), [
            {"tabela": tabela, "nome": "n", "tipo": tipo, "qml": "", "feicoes": []}])
