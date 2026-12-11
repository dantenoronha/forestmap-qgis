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
