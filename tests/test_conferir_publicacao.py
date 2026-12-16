# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""R2 — as checagens do repositório oficial pegam cada problema do pacote."""
import os
import sys
import zipfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "ferramentas"))
import conferir_publicacao as cp  # noqa: E402

META = """[general]
name=Teste
qgisMinimumVersion=3.0
description=d
about=a
version=1.2.3
author=x
email=x@example.com
repository=%s
tracker=https://example.com/t
homepage=https://example.com
tags=a
category=Web
icon=icon.png
changelog=1.2.3 - ok
experimental=True
"""


def _zip(tmp_path, nome="p.zip", repositorio="https://example.com/r", extra=None, sem=()):
    arquivos = {"plug/__init__.py": b"x = 1\n", "plug/metadata.txt": (META % repositorio).encode(),
                "plug/LICENSE": b"GNU GENERAL PUBLIC LICENSE\nVersion 2\n", "plug/icon.png": b"\x89PNG\x00\xff"}
    arquivos.update(extra or {})
    for s in sem:
        arquivos.pop(s)
    caminho = str(tmp_path / nome)
    with zipfile.ZipFile(caminho, "w") as z:
        for n, d in arquivos.items():
            z.writestr(n, d)
    return caminho


def _falhas(caminho):
    return sorted(r["checagem"] for r in cp.checar_zip(caminho) if not r["ok"])


def test_pacote_bom_passa(tmp_path):
    assert _falhas(_zip(tmp_path)) == []


def test_cada_problema_e_apontado(tmp_path):
    assert _falhas(_zip(tmp_path, "a.zip", repositorio="A_DEFINIR")) == ["metadata: campos obrigatórios"]
    assert "uma pasta só no topo" in _falhas(_zip(tmp_path, "b.zip", extra={"solto.py": b"y = 2\n"}))
    assert _falhas(_zip(tmp_path, "c.zip", extra={"plug/__pycache__/x.cpython-312.pyc": b"abc"})) == [
        "sem __pycache__/.pyc/.git/__MACOSX"]
    macosx = _falhas(_zip(tmp_path, "c2.zip", extra={"__MACOSX/plug/._x.py": b"abc"}))
    assert "sem __pycache__/.pyc/.git/__MACOSX" in macosx and "uma pasta só no topo" in macosx
    assert _falhas(_zip(tmp_path, "d.zip", extra={"plug/lib.dll": b"MZ\x90\x00\xff\xfe"})) == [
        "sem binário além do ícone"]
    assert _falhas(_zip(tmp_path, "e.zip", sem=("plug/LICENSE",))) == [
        "LICENSE sem extensão na pasta do plugin", "licença GPL"]


def test_o_zip_do_plugin_so_falha_no_que_falta_do_dono(tmp_path):
    import empacotar
    saida = str(tmp_path / "forestmap.zip")
    empacotar.main(saida)
    falhas = dict((r["checagem"], r["detalhe"]) for r in cp.checar_zip(saida) if not r["ok"])
    assert set(falhas) <= {"metadata: campos obrigatórios", "metadata: campos recomendados"}
    assert "repository" in falhas.get("metadata: campos obrigatórios", "repository")
