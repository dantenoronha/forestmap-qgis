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


# ---- 0.1.12: a varredura de segredos igual à do repositório oficial ---------------
def _tem_detect_secrets():
    import importlib.util
    return importlib.util.find_spec("detect_secrets") is not None


def _pasta(tmp_path, nome, conteudo):
    pasta = tmp_path / nome
    (pasta / "plug").mkdir(parents=True)
    (pasta / "plug" / "x.py").write_text(conteudo, encoding="utf-8")
    return str(pasta)


def test_segredos_acusa_texto_de_alta_entropia_com_arquivo_e_linha(tmp_path, monkeypatch):
    import pytest
    if not _tem_detect_secrets():
        pytest.skip("detect-secrets não instalado")
    import random
    import string
    # Montado aqui (sem literal no repositório): os 62 caracteres A-Z/a-z/0-9
    # embaralhados (entropia ~5,95, acima do limite 4,5 do Base64HighEntropyString).
    letras = list(string.ascii_letters + string.digits)
    random.Random(7).shuffle(letras)
    texto = "".join(letras)
    pasta = _pasta(tmp_path, "ruim", 'y = 1\nCHAVE = "%s"\n' % texto)
    # Chamado de OUTRA pasta (o caso que deixou a 0.1.11 passar aqui): tem de achar igual.
    outra = tmp_path / "outra"
    outra.mkdir()
    monkeypatch.chdir(str(outra))
    r = cp.checar_segredos(pasta)
    assert not r["ok"]
    assert "plug/x.py:2" in r["detalhe"] and "1 achado" in r["detalhe"]


def test_segredos_pasta_limpa_passa_e_mostra_a_versao(tmp_path):
    import pytest
    if not _tem_detect_secrets():
        pytest.skip("detect-secrets não instalado")
    r = cp.checar_segredos(_pasta(tmp_path, "boa", "x = 1\n"))
    assert r["ok"] and r["detalhe"].startswith("v") and "0 achado" in r["detalhe"]


def test_segredos_sem_os_plugins_de_entropia_falha(tmp_path, monkeypatch):
    saida = '{"version": "9", "plugins_used": [{"name": "AWSKeyDetector"}], "results": {}}'
    monkeypatch.setattr(cp, "_rodar", lambda args, cwd=None: (0, "9.9.9" if "--version" in args else saida))
    r = cp.checar_segredos(str(tmp_path))
    assert not r["ok"] and "Base64HighEntropyString" in r["detalhe"] and "HexHighEntropyString" in r["detalhe"]


def test_segredos_sem_detect_secrets_falha(tmp_path, monkeypatch):
    monkeypatch.setattr(cp, "_rodar", lambda args, cwd=None: (1, "No module named detect_secrets"))
    r = cp.checar_segredos(str(tmp_path))
    assert not r["ok"] and "não instalado" in r["detalhe"]
