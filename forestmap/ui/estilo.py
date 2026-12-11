# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""Folha de estilo do painel (cores do app, linhas finas de 1 px)."""

VERDE = "#0F4C3A"
VERDE_CLARO = "#2BC48A"
VERDE_ESCURO = "#0A3528"

FOLHA = """
QWidget#fmCorpo { background: #ffffff; }
QScrollArea#fmRolagem, QWidget#fmLista { background: #ffffff; }
QCheckBox { color: #1d2622; }
QCheckBox:disabled { color: #8a9590; }
QLineEdit, QComboBox { background: #ffffff; color: #1d2622; border: 1px solid #c3ccc8; border-radius: 5px;
                       padding: 3px 6px; }
QComboBox QAbstractItemView { background: #ffffff; color: #1d2622; selection-background-color: #e3f6ed;
                              selection-color: %(escuro)s; }
QLabel { color: #1d2622; }
QLabel#fmTitulo { font-size: 15px; font-weight: 600; color: %(escuro)s; }
QLabel#fmNome { font-weight: 600; font-size: 13px; color: %(escuro)s; }
QLabel#fmSuave, QLabel#fmRodape { color: #5c6a64; font-size: 11px; }
QLabel#fmPilula { color: %(verde)s; border: 1px solid %(claro)s; border-radius: 9px;
                  padding: 1px 8px; background: #eefaf4; font-size: 10px; }
QLabel#fmMudou { color: %(verde)s; background: #e3f6ed; border-radius: 8px; padding: 1px 7px;
                 font-size: 10px; font-weight: 600; }
QLabel#fmFaixa { background: #fff7e0; border: 1px solid #e9cf86; border-radius: 6px; padding: 7px;
                 color: #5a4710; }
QLabel#fmAviso { background: #fdecea; border: 1px solid #e9a39b; border-radius: 6px; padding: 6px;
                 color: #6b1d14; }
QLabel#fmDemo { background: #e6f0fd; border: 1px solid #9dbbe6; border-radius: 6px; padding: 4px;
                color: #1d5fb8; font-size: 10px; }
QFrame#fmCartao { border: 1px solid #dde3e0; border-radius: 7px; background: #ffffff; }
QFrame#fmCartaoAberto { border: 1px solid %(claro)s; border-radius: 7px; background: #f6fcf9; }
QPushButton#fmPrimario { background: %(verde)s; color: #ffffff; border: 1px solid %(verde)s;
                         border-radius: 5px; padding: 6px 12px; font-weight: 600; }
QPushButton#fmPrimario:disabled { background: #9fb3aa; border-color: #9fb3aa; }
QPushButton#fmSecundario { background: #ffffff; color: %(verde)s; border: 1px solid #c3ccc8;
                           border-radius: 5px; padding: 5px 10px; }
QPushButton#fmLink { border: none; color: %(verde)s; text-decoration: underline; background: transparent;
                     padding: 2px; }
QLabel[estilo="ok"] { background: #e3f6ed; color: %(verde)s; border-radius: 8px; padding: 1px 6px; }
QLabel[estilo="espera"] { background: #e6f0fd; color: #1d5fb8; border-radius: 8px; padding: 1px 6px; }
QLabel[estilo="pendente"] { background: #eef1f0; color: #4a5852; border-radius: 8px; padding: 1px 6px; }
QLabel[estilo="aviso"] { background: #fff4dc; color: #7a5a00; border: 1px solid #ecd08a; border-radius: 6px;
                         padding: 1px 6px; }
QLabel[estilo="conflito"] { background: #fdecea; color: #8a2a1e; border: 1px solid #e9a39b;
                            border-radius: 6px; padding: 1px 6px; }
QLabel[estilo="nao"] { background: #ffffff; color: #5c6a64; border: 1px dashed #b9c3bf; border-radius: 6px;
                       padding: 1px 6px; }
""" % {"verde": VERDE, "claro": VERDE_CLARO, "escuro": VERDE_ESCURO}
