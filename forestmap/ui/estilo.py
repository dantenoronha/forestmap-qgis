# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""Folha de estilo ÚNICA do painel: visual do ForestMap em qualquer tema do QGIS.

P1c O-4 (decisão do dono): abas, busca, caixas de marcar, listas, barras de
rolagem, combos e botões com as cores do app; nada herdado do tema (claro ou
escuro). Linhas finas (1 px). Texto com contraste mínimo de 4,5:1 — a tabela
PARES_TEXTO é conferida por teste (nucleo de cálculo em `contraste`).
Sem Qt aqui: só texto; o painel aplica.
"""
import os
import re

VERDE = "#0F4C3A"
VERDE_CLARO = "#2BC48A"
VERDE_ESCURO = "#0A3528"

COR = {
    "fundo": "#ffffff", "texto": "#1d2622", "suave": "#56625d", "desligado": "#68746f",
    "linha": "#c3ccc8", "linha_clara": "#dde3e0", "verde": VERDE, "claro": VERDE_CLARO,
    "escuro": VERDE_ESCURO, "verde_fundo": "#e3f6ed", "pilula_fundo": "#eefaf4",
    "cartao_aberto": "#f6fcf9", "rolagem": "#f1f4f3", "rolagem_alca": "#b9c3bf",
    "faixa_fundo": "#fff7e0", "faixa_linha": "#e9cf86", "faixa_texto": "#5a4710",
    "erro_fundo": "#fdecea", "erro_linha": "#e9a39b", "erro_texto": "#6b1d14",
    "azul_fundo": "#e6f0fd", "azul_linha": "#9dbbe6", "azul_texto": "#1d5fb8",
    "cinza_fundo": "#eef1f0", "cinza_texto": "#4a5852", "aviso_fundo": "#fff4dc", "aviso_linha": "#ecd08a",
    "aviso_texto": "#6e5100", "botao_desligado": "#66776f",
}

# (onde aparece, cor do texto, cor do fundo) — todos precisam de 4,5:1 ou mais
PARES_TEXTO = [
    ("texto", "texto", "fundo"), ("suave e rodapé", "suave", "fundo"),
    ("caixa desligada", "desligado", "fundo"), ("link e aba ativa", "verde", "fundo"),
    ("aba inativa", "suave", "fundo"), ("pílula Assinante", "verde", "pilula_fundo"),
    ("mudou / enviado", "verde", "verde_fundo"), ("cartão aberto", "escuro", "cartao_aberto"),
    ("faixa amarela", "faixa_texto", "faixa_fundo"), ("aviso de erro", "erro_texto", "erro_fundo"),
    ("demonstração", "azul_texto", "azul_fundo"),
    ("pendente", "cinza_texto", "cinza_fundo"), ("aviso", "aviso_texto", "aviso_fundo"),
    ("botão principal", "fundo", "verde"), ("botão principal desligado", "fundo", "botao_desligado"),
    ("item escolhido no combo", "escuro", "verde_fundo"),
    ("aberto no QGIS (0.1.11)", "verde", "cartao_aberto"),
]


def _luminancia(cor):
    cor = cor.lstrip("#")
    canais = [int(cor[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canais]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contraste(cor_a, cor_b):
    """Razão de contraste (fórmula das diretrizes de acessibilidade da web), 1 a 21."""
    a, b = sorted((_luminancia(cor_a), _luminancia(cor_b)), reverse=True)
    return (a + 0.05) / (b + 0.05)


SVG_MARCA = ('<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 14 14">'
             '<path d="M3 7.2 L5.8 10 L11 4" fill="none" stroke="#ffffff" stroke-width="1.8" '
             'stroke-linecap="round" stroke-linejoin="round"/></svg>')
SVG_SETA = ('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" viewBox="0 0 10 10">'
            '<path d="M2 3.5 L5 6.5 L8 3.5" fill="none" stroke="#0F4C3A" stroke-width="1.4" '
            'stroke-linecap="round" stroke-linejoin="round"/></svg>')

_MODELO = """
QWidget#fmCorpo { background: %(fundo)s; color: %(texto)s; }
QScrollArea#fmRolagem, QWidget#fmLista, QStackedWidget, QTabWidget > QWidget { background: %(fundo)s; }
QScrollArea { border: none; background: %(fundo)s; }
QScrollBar:vertical { background: %(rolagem)s; width: 8px; margin: 0; border: none; }
QScrollBar::handle:vertical { background: %(rolagem_alca)s; border-radius: 4px; min-height: 24px; }
QScrollBar:horizontal { background: %(rolagem)s; height: 8px; margin: 0; border: none; }
QScrollBar::handle:horizontal { background: %(rolagem_alca)s; border-radius: 4px; min-width: 24px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; border: none; background: none; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }
QTabWidget::pane { border: none; border-top: 1px solid %(linha_clara)s; background: %(fundo)s; top: -1px; }
QTabBar { background: %(fundo)s; }
QTabBar::tab { background: %(fundo)s; color: %(suave)s; border: none; border-bottom: 1px solid %(linha_clara)s;
               padding: 6px 12px; margin: 0; }
QTabBar::tab:selected { color: %(verde)s; font-weight: 600; border-bottom: 2px solid %(verde)s; }
QTabBar::tab:hover { color: %(verde)s; }
QCheckBox { color: %(texto)s; background: transparent; spacing: 6px; }
QCheckBox:disabled { color: %(desligado)s; }
QCheckBox::indicator { width: 14px; height: 14px; border: 1px solid %(linha)s; border-radius: 3px;
                       background: %(fundo)s; }
QCheckBox::indicator:checked { background: %(verde)s; border-color: %(verde)s; image: url(%(icones)s/marca.svg); }
QCheckBox::indicator:disabled { background: %(cinza_fundo)s; border-color: %(linha_clara)s; }
QLineEdit, QComboBox { background: %(fundo)s; color: %(texto)s; border: 1px solid %(linha)s; border-radius: 5px;
                       padding: 4px 6px; selection-background-color: %(verde_fundo)s;
                       selection-color: %(escuro)s; }
QLineEdit:focus, QComboBox:focus { border-color: %(verde)s; }
QComboBox::drop-down { border: none; width: 18px; }
QComboBox::down-arrow { width: 10px; height: 10px; image: url(%(icones)s/seta.svg); }
QComboBox QAbstractItemView { background: %(fundo)s; color: %(texto)s; border: 1px solid %(linha)s;
                              selection-background-color: %(verde_fundo)s; selection-color: %(escuro)s;
                              outline: none; }
QLabel { color: %(texto)s; background: transparent; }
QLabel#fmTitulo { font-size: 15px; font-weight: 600; color: %(escuro)s; }
QLabel#fmNome { font-weight: 600; font-size: 13px; color: %(escuro)s; }
QLabel#fmSuave, QLabel#fmRodape { color: %(suave)s; font-size: 11px; }
QLabel#fmPilula { color: %(verde)s; border: 1px solid %(claro)s; border-radius: 9px;
                  padding: 1px 8px; background: %(pilula_fundo)s; font-size: 10px; }
QLabel#fmMudou { color: %(verde)s; background: %(verde_fundo)s; border-radius: 8px; padding: 1px 7px;
                 font-size: 10px; font-weight: 600; }
QLabel#fmFaixa { background: %(faixa_fundo)s; border: 1px solid %(faixa_linha)s; border-radius: 6px; padding: 7px;
                 color: %(faixa_texto)s; }
QFrame#fmAvisoQuadro { background: %(erro_fundo)s; border: 1px solid %(erro_linha)s; border-radius: 6px; }
QLabel#fmAviso { background: transparent; border: none; padding: 2px; color: %(erro_texto)s; }
QFrame#fmAvisoQuadro QToolButton { color: %(erro_texto)s; border: none; background: transparent; }
QLabel#fmAberto { color: %(verde)s; font-size: 11px; font-weight: 600; }
QLabel#fmDemo { background: %(azul_fundo)s; border: 1px solid %(azul_linha)s; border-radius: 6px; padding: 4px;
                color: %(azul_texto)s; font-size: 10px; }
QFrame#fmCartao { border: 1px solid %(linha_clara)s; border-radius: 7px; background: %(fundo)s; }
QFrame#fmCartaoAberto { border: 1px solid %(claro)s; border-radius: 7px; background: %(cartao_aberto)s; }
QPushButton { background: %(fundo)s; color: %(verde)s; border: 1px solid %(linha)s; border-radius: 5px;
              padding: 5px 10px; }
QPushButton#fmPrimario { background: %(verde)s; color: %(fundo)s; border: 1px solid %(verde)s;
                         border-radius: 5px; padding: 6px 12px; font-weight: 600; }
QPushButton#fmPrimario:disabled { background: %(botao_desligado)s; border-color: %(botao_desligado)s; }
QPushButton#fmSecundario { background: %(fundo)s; color: %(verde)s; border: 1px solid %(linha)s;
                           border-radius: 5px; padding: 5px 10px; }
QPushButton#fmSecundario:hover, QPushButton:hover { border-color: %(verde)s; }
QPushButton#fmLink { border: none; color: %(verde)s; text-decoration: underline; background: transparent;
                     padding: 2px; }
QLabel[estilo="ok"] { background: %(verde_fundo)s; color: %(verde)s; border-radius: 8px; padding: 1px 6px; }
QLabel[estilo="espera"] { background: %(azul_fundo)s; color: %(azul_texto)s; border-radius: 8px;
                          padding: 1px 6px; }
QLabel[estilo="pendente"] { background: %(cinza_fundo)s; color: %(cinza_texto)s; border-radius: 8px;
                            padding: 1px 6px; }
QLabel[estilo="aviso"] { background: %(aviso_fundo)s; color: %(aviso_texto)s; border: 1px solid %(aviso_linha)s;
                         border-radius: 6px; padding: 1px 6px; }
QLabel[estilo="nao"] { background: %(fundo)s; color: %(suave)s; border: 1px dashed %(rolagem_alca)s;
                       border-radius: 6px; padding: 1px 6px; }
"""


ICONES = {"marca.svg": SVG_MARCA, "seta.svg": SVG_SETA}


def gravar_icones(pasta):
    """Grava os ícones de texto (SVG) na pasta dada e devolve a pasta com "/".
    Nada binário vai no zip: os ícones nascem do texto acima."""
    if not os.path.isdir(pasta):
        os.makedirs(pasta)
    for nome, conteudo in ICONES.items():
        caminho = os.path.join(pasta, nome)
        atual = None
        if os.path.isfile(caminho):
            with open(caminho, "r") as f:
                atual = f.read()
        if atual != conteudo:
            with open(caminho, "w") as f:
                f.write(conteudo)
    return pasta.replace("\\", "/")


def folha(pasta_icones=""):
    valores = dict(COR)
    valores["icones"] = pasta_icones
    texto = _MODELO % valores
    if not pasta_icones:   # sem os ícones: caixa marcada fica verde cheia, combo sem seta própria
        texto = re.sub(r" image: url\([^)]*\);", "", texto)
    return texto
