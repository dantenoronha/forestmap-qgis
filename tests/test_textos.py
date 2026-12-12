# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""P1d — textos do painel com singular e plural de verdade."""
import re

from forestmap.nucleo import textos


def test_botao_enviar_singular_e_plural():
    assert textos.botao_enviar(1) == "Enviar mudanças de 1 camada"
    assert textos.botao_enviar(2) == "Enviar mudanças de 2 camadas"
    # P3a G3 (achado da revisão da P1d): nada marcado ou nada mudado = "Nada para enviar"
    assert textos.botao_enviar(0) == "Nada para enviar"
    assert textos.botao_enviar(2, tem_mudancas=False) == "Nada para enviar"
    assert textos.botao_enviar(1, tem_mudancas=True) == "Enviar mudanças de 1 camada"


def test_s1_aviso_de_estilo_ignorado_e_fila_cheia():
    assert textos.aviso_estilo_ignorado(["Pontos"]) == (
        "A simbologia de Pontos foi ignorada por segurança; a camada abriu com o estilo padrão.")
    assert textos.aviso_estilo_ignorado(["Pontos", "Áreas", "Pontos"]) == (
        "A simbologia de Pontos, Áreas foi ignorada por segurança; as camadas abriram com o estilo padrão.")
    assert textos.aviso_estilo_ignorado([]) == ""
    assert textos.ERRO_FILA_CHEIA == ("Há envios esperando o celular aplicar; abra o app no celular e "
                                      "tente de novo.")


def test_feicoes_recusadas_singular_e_plural():
    assert textos.feicoes_recusadas(1) == "1 feição não vai no envio:"
    assert textos.feicoes_recusadas(3) == "3 feições não vão no envio:"


def test_nenhum_texto_com_plural_entre_parenteses():
    valores = [v for k, v in vars(textos).items() if k.isupper() and isinstance(v, str)]
    assert valores
    assert [v for v in valores if re.search(r"\((s|es|ões|ns)\)", v)] == []


def test_p4_nenhum_texto_da_interface_fala_de_conflito():
    """P4 D1: vale a última mudança; a palavra não aparece em nenhum texto do painel."""
    valores = [v for k, v in vars(textos).items() if k.isupper() and isinstance(v, str)]
    valores += [v for k, v in vars(textos).items() if k.isupper() and isinstance(v, (list, tuple))
                for item in v for v in (item if isinstance(item, (list, tuple)) else (item,))
                if isinstance(v, str)]
    assert valores
    assert [v for v in valores if "conflit" in v.lower()] == []
