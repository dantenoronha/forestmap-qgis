# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.15 J6 — Trocar a pasta das cópias: tudo ou nada, conferindo cada arquivo."""
import os

import pytest

from forestmap.nucleo import pasta_copias as pc
from forestmap.nucleo.copia_base import sha256_de_arquivo

MUITO = 10 ** 12


def _gravar(caminho, dados):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "wb") as f:
        f.write(dados)


def _montar(tmp_path):
    raiz = str(tmp_path / "perfil" / "forestmap")
    dados = str(tmp_path / "perfil" / "forestmap_dados")
    arquivos = {
        os.path.join(raiz, "projetos", "p1", "base-0123456789abcdef.gpkg"): b"base" * 1000,
        os.path.join(raiz, "projetos", "p1", "Fazenda.gpkg"): b"trabalho" * 500,
        os.path.join(raiz, "projetos", "p1", "envio.json"): b"{}",
        os.path.join(raiz, "projetos", "sem_projeto", "envio.json"): b'{"camadas": {}}',
        os.path.join(dados, "mapas", "aa.tif"): b"tif" * 3000,
    }
    for caminho, conteudo in arquivos.items():
        _gravar(caminho, conteudo)
    itens = [(os.path.join(raiz, "projetos"), "projetos"), (os.path.join(dados, "mapas"), "mapas")]
    return itens, arquivos


def _no_destino(destino, arquivos, tmp_path):
    saida = {}
    for caminho, conteudo in arquivos.items():
        rel = os.path.relpath(caminho, str(tmp_path / "perfil"))
        rel = rel.split(os.sep, 1)[1]              # tira forestmap/ ou forestmap_dados/
        saida[os.path.join(destino, rel)] = conteudo
    return saida


def test_move_tudo_conferido_e_tira_da_antiga(tmp_path):
    itens, arquivos = _montar(tmp_path)
    destino = str(tmp_path / "novo")
    n, total = pc.mover_copias(itens, destino, lambda _d: MUITO)
    assert n == len(arquivos) and total == sum(len(v) for v in arquivos.values())
    for caminho, conteudo in _no_destino(destino, arquivos, tmp_path).items():
        with open(caminho, "rb") as f:
            assert f.read() == conteudo
    for caminho in arquivos:
        assert not os.path.exists(caminho)
    assert not os.path.exists(itens[0][0]) and not os.path.exists(itens[1][0])     # pastas vazias saem
    sobras = [nome for _r, _s, nomes in os.walk(destino) for nome in nomes if nome.endswith(pc.SUFIXO_TEMPORARIO)]
    assert sobras == []


def test_falha_no_meio_deixa_tudo_na_antiga_e_desfaz_a_nova(tmp_path):
    itens, arquivos = _montar(tmp_path)
    destino = str(tmp_path / "novo")
    os.makedirs(destino)
    vistos = []

    def conferir_com_defeito(caminho):
        """O 3º arquivo copiado sai diferente (disco com defeito, simulado)."""
        h = sha256_de_arquivo(caminho)
        if caminho.endswith(pc.SUFIXO_TEMPORARIO):
            vistos.append(caminho)
            if len(vistos) == 3:
                return "0" * 64
        return h

    with pytest.raises(pc.ErroMover) as erro:
        pc.mover_copias(itens, destino, lambda _d: MUITO, conferir=conferir_com_defeito)
    assert erro.value.motivo == pc.MOTIVO_CONFERENCIA
    for caminho, conteudo in arquivos.items():                 # nada saiu da antiga
        with open(caminho, "rb") as f:
            assert f.read() == conteudo
    assert os.listdir(destino) == []                           # a nova ficou como estava


def test_sem_espaco_para_tudo_mais_10_por_cento_nao_comeca(tmp_path):
    itens, arquivos = _montar(tmp_path)
    total = sum(len(v) for v in arquivos.values())
    destino = str(tmp_path / "novo")
    with pytest.raises(pc.ErroMover) as erro:
        pc.mover_copias(itens, destino, lambda _d: int(total * 1.05))
    assert erro.value.motivo == pc.MOTIVO_ESPACO
    assert all(os.path.exists(c) for c in arquivos)
    pc.mover_copias(itens, destino, lambda _d: int(total * 1.11))      # com folga, vai


def test_destino_recusado(tmp_path):
    itens, arquivos = _montar(tmp_path)
    with pytest.raises(pc.ErroMover) as erro:                 # dentro da pasta atual
        pc.mover_copias(itens, os.path.join(itens[0][0], "sub"), lambda _d: MUITO)
    assert erro.value.motivo == pc.MOTIVO_DENTRO
    with pytest.raises(pc.ErroMover) as erro:                 # em volta da pasta atual
        pc.mover_copias(itens, str(tmp_path), lambda _d: MUITO)
    assert erro.value.motivo == pc.MOTIVO_DENTRO
    ocupado = str(tmp_path / "ocupado")
    _gravar(os.path.join(ocupado, "projetos", "x", "envio.json"), b"{}")
    with pytest.raises(pc.ErroMover) as erro:                 # já tem cópias do ForestMap
        pc.mover_copias(itens, ocupado, lambda _d: MUITO)
    assert erro.value.motivo == pc.MOTIVO_OCUPADA
    with pytest.raises(pc.ErroMover) as erro:
        pc.mover_copias(itens, "relativa", lambda _d: MUITO)
    assert erro.value.motivo == pc.MOTIVO_PASTA_INVALIDA
    assert all(os.path.exists(c) for c in arquivos)


def test_sem_nada_para_mover(tmp_path):
    destino = str(tmp_path / "novo")
    assert pc.mover_copias([(str(tmp_path / "nao_existe"), "projetos")], destino, lambda _d: MUITO) == (0, 0)
