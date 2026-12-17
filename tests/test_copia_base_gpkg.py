# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""Parte C4 — cópia-base e leitura/gravação de GeoPackage em Python puro."""
import os
import sqlite3
import struct

import pytest

from ajuda import area, linha, ponto
from forestmap.nucleo import gpkg
from forestmap.nucleo.copia_base import CopiaBase, ErroIntegridade, nome_seguro, sha256_de_bytes


def test_gravar_base_e_manifesto(tmp_path):
    cb = CopiaBase(str(tmp_path))
    dados = b"conteudo do gpkg"
    m = cb.gravar_base("p1", dados, "Fazenda Exemplo", sha256_de_bytes(dados), "2026-12-11T10:00:00Z")
    assert m["hash"] == sha256_de_bytes(dados)
    assert cb.ler_manifesto("p1")["nome"] == "Fazenda Exemplo"
    assert cb.base_valida("p1")
    assert not cb.precisa_baixar("p1", m["hash"])
    assert cb.precisa_baixar("p1", "outrohash")
    assert cb.precisa_baixar("p2", m["hash"])
    assert not os.path.exists(cb.caminho_base("p1") + ".parcial")


def test_base_nova_com_a_velha_ainda_aberta(tmp_path):
    """P1b Q-14: no QGIS a base velha fica aberta uns segundos depois da comparação;
    no Windows um arquivo aberto não pode ser substituído. A base nova não pode depender disso."""
    cb = CopiaBase(str(tmp_path))
    m1 = cb.gravar_base("p1", b"versao 1", "X")
    velha = cb.caminho_base("p1")
    with open(velha, "rb"):
        m2 = cb.gravar_base("p1", b"versao 2", "X")
        nova = cb.caminho_base("p1")
        assert nova != velha
        assert cb.base_valida("p1") and m2["hash"] != m1["hash"]
        with open(nova, "rb") as f:
            assert f.read() == b"versao 2"
        destino = cb.criar_copia_trabalho("p1", "Fazenda")
        with open(destino, "rb") as f:
            assert f.read() == b"versao 2"
    # depois que a velha foi solta, a próxima gravação a apaga
    cb.gravar_base("p1", b"versao 3", "X")
    sobras = sorted(n for n in os.listdir(cb.pasta("p1")) if n.startswith("base"))
    assert sobras == [os.path.basename(cb.caminho_base("p1"))]


def test_nome_da_base_no_manifesto_nao_sai_da_pasta(tmp_path):
    cb = CopiaBase(str(tmp_path))
    cb.gravar_base("p1", b"abc", "X")
    caminho_manifesto = os.path.join(cb.pasta("p1"), "manifesto.json")
    with open(caminho_manifesto, "r", encoding="utf-8") as f:
        texto = f.read()
    import json
    dados = json.loads(texto)
    dados["arquivo"] = "..\\..\\fora.gpkg"
    with open(caminho_manifesto, "w", encoding="utf-8") as f:
        json.dump(dados, f)
    assert cb.caminho_base("p1") == os.path.join(cb.pasta("p1"), "base.gpkg")


def test_hash_que_nao_bate_nao_grava(tmp_path):
    cb = CopiaBase(str(tmp_path))
    with pytest.raises(ErroIntegridade):
        cb.gravar_base("p1", b"abc", "X", "0" * 64)
    assert not os.path.exists(cb.caminho_base("p1"))


def test_base_corrompida_precisa_baixar(tmp_path):
    cb = CopiaBase(str(tmp_path))
    m = cb.gravar_base("p1", b"abc", "X")
    with open(cb.caminho_base("p1"), "ab") as f:
        f.write(b"!")
    assert not cb.base_valida("p1")
    assert cb.precisa_baixar("p1", m["hash"])


def test_copia_de_trabalho_e_envio(tmp_path):
    cb = CopiaBase(str(tmp_path))
    cb.gravar_base("p1", b"abc", "X")
    caminho = cb.criar_copia_trabalho("p1", "Fazenda Exemplo")
    assert caminho.endswith("Fazenda Exemplo.gpkg")
    with open(caminho, "rb") as f:
        assert f.read() == b"abc"
    assert cb.ler_envio("p1") == {}
    cb.gravar_envio("p1", {"camadas": {"x": {"modo": "nova"}}})
    assert cb.ler_envio("p1")["camadas"]["x"]["modo"] == "nova"


def test_nome_seguro_nao_sai_da_pasta(tmp_path):
    for perigoso in ("../../etc", "..\\..\\Windows", "a/b", "C:\\x", "", "...", "con?*"):
        nome = nome_seguro(perigoso)
        assert "/" not in nome and "\\" not in nome and ".." not in nome and ":" not in nome
        assert nome
    cb = CopiaBase(str(tmp_path))
    assert os.path.dirname(cb.pasta("../../fora")) == os.path.join(str(tmp_path), "projetos")


# ---- GeoPackage ---------------------------------------------------------------
def _exemplo(caminho):
    gpkg.gravar_gpkg(caminho, [
        {"tabela": "pontos", "nome": "Pontos", "tipo": "POINT", "qml": gpkg.QML_PONTO,
         "feicoes": [{"geom": ponto(-55.47, -11.86), "fm_id": "a", "fm_rev": 2,
                      "atributos": {"nome": "Nascente"}}]},
        {"tabela": "areas", "nome": "Áreas", "tipo": "POLYGON", "qml": gpkg.QML_AREA,
         "feicoes": [{"geom": area(-55.4, -11.8), "atributos": {}}]},
        {"tabela": "trilhas", "nome": "Trilhas", "tipo": "LINESTRING", "qml": gpkg.QML_LINHA,
         "protegida": True,
         "feicoes": [{"geom": linha((-55.4, -11.8), (-55.41, -11.81)), "atributos": {}}]},
    ])


def test_s1_estilo_inseguro_sai_da_copia_de_trabalho_e_a_base_nao_muda(tmp_path):
    origem = str(tmp_path / "origem.gpkg")
    _exemplo(origem)
    con = sqlite3.connect(origem)
    perigoso = gpkg.QML_PONTO.replace(
        "</renderer-v2>", "</renderer-v2><editforminitcode>import os</editforminitcode>")
    con.execute("UPDATE layer_styles SET styleQML = ? WHERE f_table_name = 'pontos'", (perigoso,))
    con.execute("UPDATE layer_styles SET styleQML = ? WHERE f_table_name = 'areas'",
                (gpkg.QML_AREA.replace("</qgis>", "<attributeactions/></qgis>"),))
    con.commit()
    con.close()
    with open(origem, "rb") as f:
        dados = f.read()
    cb = CopiaBase(str(tmp_path / "perfil"))
    cb.gravar_base("p1", dados, "Fazenda")
    trabalho = cb.criar_copia_trabalho("p1", "Fazenda")
    r = gpkg.limpar_estilos_inseguros(trabalho)
    assert sorted(t for t, _m in r["ignoradas"]) == ["areas", "pontos"]
    assert all(m for _t, m in r["ignoradas"])
    assert r["sem_estilo"] == {"areas", "pontos"}          # recebem o estilo padrão do plugin
    con = sqlite3.connect(trabalho)
    restantes = [x[0] for x in con.execute("SELECT f_table_name FROM layer_styles")]
    con.close()
    assert restantes == ["trilhas"]                         # o estilo seguro fica
    with open(cb.caminho_base("p1"), "rb") as f:
        assert f.read() == dados                            # a cópia-base não muda
    # de novo (cópia já limpa): nada a ignorar, as mesmas sem estilo
    r2 = gpkg.limpar_estilos_inseguros(trabalho)
    assert r2 == {"ignoradas": [], "sem_estilo": {"areas", "pontos"}}


def test_gravar_e_listar_camadas(tmp_path):
    caminho = str(tmp_path / "exemplo.gpkg")
    _exemplo(caminho)
    camadas = dict((c["tabela"], c) for c in gpkg.listar_camadas(caminho))
    assert set(camadas) == {"pontos", "areas", "trilhas"}
    assert camadas["pontos"]["tipo_geom"] == "Point"
    assert camadas["areas"]["nome"] == "Áreas"
    assert camadas["pontos"]["tem_fm_id"] and camadas["pontos"]["srs_id"] == 4674
    assert camadas["trilhas"]["protegida"] and not camadas["areas"]["protegida"]


def test_sem_tabela_de_marcas_usa_o_nome(tmp_path):
    caminho = str(tmp_path / "exemplo.gpkg")
    _exemplo(caminho)
    con = sqlite3.connect(caminho)
    con.execute("DROP TABLE fm_camadas")
    con.commit()
    con.close()
    camadas = dict((c["tabela"], c) for c in gpkg.listar_camadas(caminho))
    assert camadas["trilhas"]["protegida"] and not camadas["pontos"]["protegida"]
    assert camadas["pontos"]["fm_layer_id"] == "pontos"


def test_cabecalho_de_geometria_gpkg():
    blob = gpkg.geometria_gpkg(ponto(-55.5, -11.5))
    assert blob[:2] == b"GP"
    versao, flags, srs = struct.unpack("<BBi", blob[2:8])
    assert (versao, flags, srs) == (0, 1, 4674)
    ordem, tipo, x, y = struct.unpack("<BIdd", blob[8:])
    assert (ordem, tipo, x, y) == (1, 1, -55.5, -11.5)


def test_arquivo_inexistente():
    with pytest.raises(IOError):
        gpkg.listar_camadas("nao_existe_123.gpkg")


def test_gpkg_do_exemplo_tem_fid_autoincremento(tmp_path):
    """P1d: o QGIS cola/cria feição deixando o fid para o arquivo gerar; o .gpkg
    (do exemplo e, na P2, do app) precisa de fid INTEGER PRIMARY KEY AUTOINCREMENT."""
    from forestmap.nucleo import exemplo
    from forestmap.nucleo.servidor_falso import ServidorFalso
    exemplo.preparar(ServidorFalso(), str(tmp_path))
    con = sqlite3.connect(str(tmp_path / "demo-fazenda.gpkg"))
    try:
        for tabela in ("pontos", "trilhas", "areas", "parcelas", "arvores"):
            sql = con.execute("SELECT sql FROM sqlite_master WHERE name = ?", (tabela,)).fetchone()[0]
            assert "fid INTEGER PRIMARY KEY AUTOINCREMENT" in sql
            con.execute('INSERT INTO "%s" (fm_id) VALUES (?)' % tabela, ("novo",))  # nosec B608
            repetidos = con.execute('SELECT fid FROM "%s" GROUP BY fid HAVING COUNT(*) > 1' % tabela)  # nosec B608
            assert repetidos.fetchall() == []
    finally:
        con.close()


# ---- 0.1.15 J2: Salvar cópia (.gpkg) = a versão da conta ---------------------------------
def test_0_1_15_salvar_copia_grava_a_versao_da_conta_e_nunca_a_base_nem_o_trabalho(tmp_path):
    from forestmap.nucleo.copia_base import salvar_copia
    c = CopiaBase(str(tmp_path / "perfil"))
    dados = b"GPKG-da-conta" * 50
    man = c.gravar_base("p1", dados, "Fazenda")
    trabalho = c.criar_copia_trabalho("p1", "Fazenda")
    with open(trabalho, "ab") as f:
        f.write(b"mudanca-nao-enviada")
    base = c.caminho_base("p1")
    for proibido in (base, trabalho, trabalho.upper() if os.name == "nt" else trabalho):
        with pytest.raises(ValueError):
            salvar_copia(base, proibido, [base, trabalho], man["hash"])
    with open(base, "rb") as f:
        assert f.read() == dados                                     # a base não mudou
    destino = salvar_copia(base, str(tmp_path / "minha_copia"), [base, trabalho], man["hash"])
    assert destino.endswith("minha_copia.gpkg")                       # .gpkg sempre
    with open(destino, "rb") as f:
        assert f.read() == dados                                     # a da conta, sem a mudança local
    assert not os.path.exists(destino + ".parcial")


def test_0_1_15_salvar_copia_que_nao_confere_nao_fica(tmp_path):
    from forestmap.nucleo.copia_base import salvar_copia
    base = str(tmp_path / "base.gpkg")
    with open(base, "wb") as f:
        f.write(b"x" * 100)
    with pytest.raises(ErroIntegridade):
        salvar_copia(base, str(tmp_path / "saida.gpkg"), [], "0" * 64)
    assert not os.path.exists(str(tmp_path / "saida.gpkg"))
    assert not os.path.exists(str(tmp_path / "saida.gpkg.parcial"))
