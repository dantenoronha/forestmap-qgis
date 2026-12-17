# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.15 I5/J7 — Configurações do painel (puras, guardador injetado)."""
import pytest

from forestmap.nucleo import configuracoes as cf


def _config(**guardado):
    g = cf.GuardadorDicionario()
    for chave, valor in guardado.items():
        g[cf.PREFIXO + chave] = valor
    return cf.Configuracoes(g), g


def test_padroes_de_fabrica_sao_o_comportamento_de_antes():
    config, g = _config()
    assert config.ler(cf.TRAZER_MAPAS) is True
    assert config.ler(cf.ABRIR_TODAS) is True
    assert config.ler(cf.ESTILO) == cf.ESTILO_APP
    assert config.ler(cf.ATUALIZAR_SOZINHA) is True
    assert config.ler(cf.PASTA_COPIAS) == ""
    assert (config.ler(cf.FILTRO), config.ler(cf.ORDEM)) == ("todos", "recentes")
    assert config.de_fabrica()
    assert g == {}                                  # ler não grava nada
    assert cf.deve_trazer_mapas(config) and not cf.abrir_escolhendo(config) and not cf.estilo_do_qgis(config)


def test_gravar_e_ler_de_novo_com_o_prefixo_do_plugin():
    config, g = _config()
    config.gravar(cf.TRAZER_MAPAS, False)
    config.gravar(cf.ABRIR_TODAS, False)
    config.gravar(cf.ESTILO, cf.ESTILO_QGIS)
    config.gravar(cf.ATUALIZAR_SOZINHA, False)
    config.gravar(cf.PASTA_COPIAS, "D:/copias")
    config.gravar(cf.FILTRO, "mapas")
    config.gravar(cf.ORDEM, "nome")
    assert all(chave.startswith("forestmap/") for chave in g)
    outra = cf.Configuracoes(g)                     # "fechou e abriu o QGIS"
    assert outra.ler(cf.TRAZER_MAPAS) is False and outra.ler(cf.ABRIR_TODAS) is False
    assert outra.ler(cf.ESTILO) == cf.ESTILO_QGIS and outra.ler(cf.ATUALIZAR_SOZINHA) is False
    assert outra.ler(cf.PASTA_COPIAS) == "D:/copias"
    assert (outra.ler(cf.FILTRO), outra.ler(cf.ORDEM)) == ("mapas", "nome")
    assert not outra.de_fabrica()
    assert cf.abrir_escolhendo(outra) and cf.estilo_do_qgis(outra)


def test_valores_do_qsettings_em_texto_e_lixo_viram_o_padrao():
    config, _g = _config(**{cf.TRAZER_MAPAS: "false", cf.ABRIR_TODAS: "true", cf.ATUALIZAR_SOZINHA: "talvez",
                            cf.ESTILO: "neon", cf.FILTRO: 3, cf.ORDEM: None})
    assert config.ler(cf.TRAZER_MAPAS) is False
    assert config.ler(cf.ABRIR_TODAS) is True
    assert config.ler(cf.ATUALIZAR_SOZINHA) is True       # desconhecido = padrão
    assert config.ler(cf.ESTILO) == cf.ESTILO_APP
    assert config.ler(cf.FILTRO) == "todos" and config.ler(cf.ORDEM) == "recentes"


def test_gravar_recusa_chave_ou_valor_fora_da_lista():
    config, g = _config()
    with pytest.raises(KeyError):
        config.gravar("config/senha", "x")
    with pytest.raises(ValueError):
        config.gravar(cf.ESTILO, "neon")
    assert g == {}


def test_guardador_com_defeito_vale_o_de_fabrica():
    class Quebrado(object):
        def value(self, *_a):
            raise RuntimeError("perfil travado")

    assert cf.Configuracoes(Quebrado()).ler(cf.TRAZER_MAPAS) is True


def test_mapas_desligado_pula_os_mapas():
    config, _g = _config()
    assert cf.deve_trazer_mapas(config)
    config.gravar(cf.TRAZER_MAPAS, False)
    assert not cf.deve_trazer_mapas(config)


def test_pastas_de_dados_padrao_e_trocada():
    assert cf.pastas_de_dados("P/forestmap", "P/forestmap_dados", "") == ("P/forestmap", "P/forestmap_dados")
    assert cf.pastas_de_dados("P/forestmap", "P/forestmap_dados", "  ") == ("P/forestmap", "P/forestmap_dados")
    assert cf.pastas_de_dados("P/forestmap", "P/forestmap_dados", "D:/fm") == ("D:/fm", "D:/fm")
    # a demonstração guarda a pasta numa chave própria: nunca move as cópias de verdade
    assert cf.chave_da_pasta(True) != cf.chave_da_pasta(False)
