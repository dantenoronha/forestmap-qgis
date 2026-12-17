# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""P1c O-4 — visual próprio do painel: contraste do texto e folha única."""
import os
import re

from forestmap.ui import estilo


def test_contraste_da_formula():
    assert round(estilo.contraste("#000000", "#ffffff"), 1) == 21.0
    assert round(estilo.contraste("#ffffff", "#ffffff"), 1) == 1.0
    assert round(estilo.contraste("#767676", "#ffffff"), 2) == 4.54     # cinza-limite conhecido


def test_todo_texto_do_painel_tem_contraste_de_leitura():
    baixos = [(onde, round(estilo.contraste(estilo.COR[t], estilo.COR[f]), 2))
              for onde, t, f in estilo.PARES_TEXTO if estilo.contraste(estilo.COR[t], estilo.COR[f]) < 4.5]
    assert baixos == []


def test_folha_cobre_os_widgets_e_usa_so_cores_da_tabela(tmp_path):
    pasta = estilo.gravar_icones(str(tmp_path / "estilo"))
    for nome in ("marca.svg", "seta.svg"):
        with open(os.path.join(pasta, nome)) as f:
            assert f.read().startswith("<svg")
    texto = estilo.folha(pasta)
    for seletor in ("QTabBar::tab", "QTabWidget::pane", "QLineEdit", "QCheckBox::indicator:checked",
                    "QScrollBar:vertical", "QComboBox QAbstractItemView", "QComboBox::down-arrow",
                    "QScrollArea", "QPushButton"):
        assert seletor in texto
    assert "url(%s/marca.svg)" % pasta in texto and "url(%s/seta.svg)" % pasta in texto
    cores = set(c.lower() for c in re.findall(r"#[0-9a-fA-F]{6}\b", texto))
    assert cores <= set(c.lower() for c in estilo.COR.values())
    larguras = set(re.findall(r"border(?:-(?:top|bottom|left|right))?:\s*(\d+)px", texto))
    assert larguras <= {"1", "2"}                                            # linhas finas
    assert "url()" not in estilo.folha("")


# ---- 0.1.14 (decisão 47): identidade do ForestMap ---------------------------------------
def test_0_1_14_cores_da_identidade():
    c = estilo.COR
    assert (c["verde"], c["escuro"], c["claro"]) == ("#0F4C3A", "#0A3528", "#2BC48A")
    assert (c["texto"], c["suave"], c["grafite"]) == ("#14201B", "#5A655E", "#2E3A33")
    assert (c["superficie"], c["superficie2"], c["borda"], c["fio_card"]) == ("#F1F5F2", "#E6ECE7", "#879189",
                                                                              "#D6DED9")
    assert (c["aberto"], c["aberto_borda"], c["topo_qgis"]) == ("#EEF7F2", "#8FCDB0", "#9FDCC0")
    assert "#F4661E" not in [v.upper() for v in c.values()]        # laranja = só ação de campo (app)


def test_0_1_14_controles_tem_contraste_de_3_para_1():
    baixos = [(onde, round(estilo.contraste(estilo.COR[a], estilo.COR[b]), 2))
              for onde, a, b in estilo.PARES_CONTROLE if estilo.contraste(estilo.COR[a], estilo.COR[b]) < 3.0]
    assert baixos == []
    usados = set(k for _o, a, b in estilo.PARES_TEXTO + estilo.PARES_CONTROLE for k in (a, b))
    assert usados <= set(estilo.COR)                                  # nenhuma chave faltando


def test_0_1_14_folha_tem_os_componentes_novos_e_cantos(tmp_path):
    texto = estilo.folha(str(tmp_path))
    for seletor in ("QFrame#fmTopo", "QToolButton#fmConta", "QMenu", "QFrame#fmCartao", "QFrame#fmCartaoAberto",
                    "QFrame#fmFormulario", "QFrame#fmResumo", "QPushButton#fmPrimario", "QPushButton#fmContorno",
                    "QPushButton#fmNeutro", "QPushButton#fmIcone", "QPushButton#fmEnviar", "QLabel#fmSecao",
                    "QFrame#fmRodapeBarra", ":focus"):
        assert seletor in texto, seletor
    assert re.search(r"QFrame#fmCartao \{[^}]*border-radius: 12px", texto)
    assert re.search(r"QLineEdit, QComboBox \{[^}]*border-radius: 10px", texto)
    assert re.search(r"QPushButton#fmPrimario \{[^}]*border-radius: 10px", texto)
    assert re.search(r"QTabBar::tab:selected \{[^}]*border-bottom: 2px solid", texto)


def test_0_1_14_icones_sao_svg_de_texto_com_traco_fino(tmp_path):
    import xml.dom.minidom
    pasta = estilo.gravar_icones(str(tmp_path / "ic"))
    for nome in ("pasta.svg", "celular.svg", "lupa.svg", "recarregar.svg", "mais.svg", "ponto.svg", "linha.svg",
                 "area.svg", "envio.svg", "check.svg", "cadeado.svg", "pasta_mais.svg", "marca_topo.svg"):
        with open(os.path.join(pasta, nome)) as f:
            conteudo = f.read()
        xml.dom.minidom.parseString(conteudo)                          # SVG bem formado
        if nome != "marca_topo.svg":
            assert 'stroke-width="1.5"' in conteudo, nome
    marca = estilo.svg_marca_topo()
    assert estilo.COR["topo_qgis"] in marca and "<text" not in marca and "font" not in marca   # curvas, sem fonte


# ---- 0.1.15 ---------------------------------------------------------------------------------
def test_0_1_15_pilula_assinante_com_fundo_verde_claro_dentro_da_faixa(tmp_path):
    """I6(b): a regra da faixa (texto branco, fundo transparente) pintava a pílula; a regra
    da pílula agora é mais específica que a da faixa."""
    texto = estilo.folha(str(tmp_path))
    regra = re.search(r"QFrame#fmTopo QLabel#fmPilula \{([^}]*)\}", texto)
    assert regra is not None
    assert "background: %s" % estilo.COR["pilula_fundo"] in regra.group(1)
    assert "color: %s" % estilo.COR["verde"] in regra.group(1)


def test_0_1_15_icones_e_controles_novos(tmp_path):
    import xml.dom.minidom
    pasta = estilo.gravar_icones(str(tmp_path / "ic"))
    for nome in ("ajustes.svg", "voltar.svg", "lupa_mais.svg", "olho.svg", "camadas.svg", "globo.svg", "baixar.svg",
                 "fechar.svg", "tres_pontos.svg", "seta_verde.svg", "seta_suave.svg", "seta_cima_suave.svg",
                 "interruptor_on.svg", "interruptor_off.svg", "opcao_on.svg", "opcao_off.svg"):
        with open(os.path.join(pasta, nome)) as f:
            xml.dom.minidom.parseString(f.read())
    texto = estilo.folha(pasta)
    for seletor in ("QToolButton#fmAjustes", "QCheckBox#fmInterruptor::indicator:checked", "QRadioButton::indicator",
                    "QPushButton#fmFiltro:checked", "QToolButton#fmOrdem", "QToolButton#fmMenuCartao",
                    "QToolButton#fmLupa", "QPushButton#fmLinkSuave", "QFrame#fmCabecalho"):
        assert seletor in texto, seletor
    assert "url(%s/interruptor_on.svg)" % pasta in texto
    sem_icones = estilo.folha("")
    assert "url(" not in sem_icones
    # sem os ícones o interruptor continua legível (fundo verde quando ligado)
    assert re.search(r"QCheckBox#fmInterruptor::indicator:checked \{[^}]*background: %s" % estilo.COR["verde"],
                     sem_icones)
