# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""Folha de estilo ÚNICA do painel: visual do ForestMap em qualquer tema do QGIS.

P1c O-4 (decisão do dono): abas, busca, caixas de marcar, listas, barras de
rolagem, combos e botões com as cores do app; nada herdado do tema (claro ou
escuro). Linhas finas (1 px). 0.1.14 (decisão 47): a identidade do ForestMap
(a do app e do ForestMap Web) — faixa verde-floresta com a marca, superfície
clara, cards de canto 12 px, botões e campos de canto 10 px. Texto com
contraste mínimo de 4,5:1 e controles com 3:1 — as tabelas PARES_TEXTO e
PARES_CONTROLE são conferidas por teste (cálculo em `contraste`).
Sem Qt aqui: só texto; o painel aplica. Os ícones são SVG de texto (traço
1,5 px), gravados no perfil do QGIS: nada binário vai no zip.
"""
import os
import re

VERDE = "#0F4C3A"
VERDE_CLARO = "#2BC48A"
VERDE_ESCURO = "#0A3528"

COR = {
    # identidade (app/ForestMap Web)
    "fundo": "#FFFFFF", "texto": "#14201B", "suave": "#5A655E", "grafite": "#2E3A33",
    "superficie": "#F1F5F2", "superficie2": "#E6ECE7", "borda": "#879189", "fio_card": "#D6DED9",
    "aberto": "#EEF7F2", "aberto_borda": "#8FCDB0", "verde": VERDE, "claro": VERDE_CLARO,
    "escuro": VERDE_ESCURO,
    # faixa do topo
    "topo": VERDE, "topo_texto": "#FFFFFF", "topo_qgis": "#9FDCC0", "topo_suave": "#DCEFE6",
    "avatar_fundo": "#E6F2EC", "pilula_fundo": "#E3F6ED",
    # estados e avisos (os de antes)
    "desligado": "#5F6B65", "verde_fundo": "#E3F6ED", "rolagem_alca": "#B9C3BF",
    "faixa_fundo": "#FFF7E0", "faixa_linha": "#E9CF86", "faixa_texto": "#5A4710",
    "erro_fundo": "#FDECEA", "erro_linha": "#E9A39B", "erro_texto": "#6B1D14",
    "azul_fundo": "#E6F0FD", "azul_linha": "#9DBBE6", "azul_texto": "#1D5FB8",
    "cinza_fundo": "#EEF1F0", "cinza_texto": "#4A5852", "aviso_fundo": "#FFF4DC", "aviso_linha": "#ECD08A",
    "aviso_texto": "#6E5100", "botao_desligado": "#66776F",
    # 0.1.15: botão de ajustes na faixa (realce ao passar o mouse) e o interruptor desligado
    "topo_realce": "#1E5E4B", "interruptor_fundo": "#C9D2CD",
}

# (onde aparece, cor do texto, cor do fundo) — todos precisam de 4,5:1 ou mais
PARES_TEXTO = [
    ("texto", "texto", "fundo"), ("texto na superfície", "texto", "superficie"),
    ("suave e rodapé", "suave", "fundo"), ("suave na superfície", "suave", "superficie"),
    ("contagens do cartão", "grafite", "fundo"), ("contagens do cartão aberto", "grafite", "aberto"),
    ("data do cartão aberto", "suave", "aberto"),
    ("caixa desligada", "desligado", "fundo"), ("link e aba ativa", "verde", "fundo"),
    ("aba inativa", "suave", "fundo"), ("pílula Assinante", "verde", "pilula_fundo"),
    ("marca ForestMap na faixa", "topo_texto", "topo"), ("marca QGIS na faixa", "topo_qgis", "topo"),
    ("iniciais da conta", "verde", "avatar_fundo"),
    ("mudou / enviado", "verde", "verde_fundo"), ("cartão aberto", "escuro", "aberto"),
    ("faixa amarela", "faixa_texto", "faixa_fundo"), ("aviso de erro", "erro_texto", "erro_fundo"),
    ("demonstração", "azul_texto", "azul_fundo"),
    ("pendente", "cinza_texto", "cinza_fundo"), ("aviso", "aviso_texto", "aviso_fundo"),
    ("botão principal", "fundo", "verde"), ("botão principal desligado", "fundo", "botao_desligado"),
    ("botão de contorno", "verde", "fundo"), ("botão neutro", "grafite", "fundo"),
    ("item escolhido no combo", "escuro", "verde_fundo"),
    ("aberto no QGIS (0.1.11)", "verde", "aberto"), ("título da seção", "suave", "superficie"),
    # 0.1.15
    ("filtro escolhido", "fundo", "verde"), ("filtro", "texto", "fundo"), ("ordem e links", "verde", "superficie"),
    ("camada no card aberto", "texto", "aberto"), ("contagem da camada no card aberto", "suave", "aberto"),
    ("Ver camadas / Mostrar menos", "suave", "fundo"), ("título das Configurações", "escuro", "fundo"),
]

# (onde aparece, cor do controle, cor do fundo) — 3:1 ou mais (bordas de controles e foco)
PARES_CONTROLE = [
    ("borda da busca, combo e caixa", "borda", "fundo"), ("foco", "verde", "fundo"),
    ("contorno do botão", "verde", "fundo"), ("botão principal na superfície", "verde", "superficie"),
    ("ícones das contagens", "suave", "fundo"), ("iniciais na faixa", "avatar_fundo", "topo"),
    # 0.1.15
    ("interruptor ligado", "verde", "fundo"), ("borda do filtro", "borda", "fundo"),
    ("ícone de ajustes na faixa", "topo_suave", "topo"), ("lupa do card aberto", "verde", "aberto"),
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


# ---- ícones lineares (traço 1,5 px), do mockup aprovado --------------------------------
_TRACOS = {
    "pasta": '<path d="M1.8 4.2h4.4l1.3 1.5h6.7v7.6H1.8z"/>',
    "pasta_mais": '<path d="M1.8 4.2h4.4l1.3 1.5h6.7v7.6H1.8z"/><path d="M8 7.5v4M6 9.5h4"/>',
    "sem_projeto": '<rect x="2" y="3" width="12" height="10" rx="1.5" stroke-dasharray="2 2"/>',
    "celular": '<rect x="4.5" y="1.5" width="7" height="13" rx="1.5"/><path d="M7 12.3h2"/>',
    "lupa": '<circle cx="7" cy="7" r="4.5"/><path d="M10.4 10.4l3.6 3.6"/>',
    "recarregar": '<path d="M13.2 8a5.2 5.2 0 1 1-1.6-3.8"/><path d="M12.2 1.8v2.8H9.4"/>',
    "mais": '<path d="M8 3v10M3 8h10"/>',
    "ponto": '<circle cx="8" cy="8" r="2.2"/><circle cx="8" cy="8" r="5.3"/>',
    "linha": '<path d="M2 12l4-6 4 3 4-6"/>',
    "area": '<path d="M3 4l7-1.5 3.5 5-3 6L3.5 12z"/>',
    "envio": '<path d="M8 11V2.5M4.5 6L8 2.5 11.5 6"/><path d="M2.5 10.5v3h11v-3"/>',
    "check": '<path d="M3 8.5l3.2 3L13 4.5"/>',
    "seta": '<path d="M4 6l4 4 4-4"/>',
    "cadeado": '<rect x="3.5" y="7" width="9" height="6.5" rx="1.2"/><path d="M5.5 7V5a2.5 2.5 0 0 1 5 0v2"/>',
    # 0.1.15 (mockup Interativo)
    "ajustes": ('<path d="M2 4h6.1M11.3 4H14M2 8h2.1M7.3 8H14M2 12h7.1M12.3 12H14"/>'
                '<circle cx="9.7" cy="4" r="1.6"/><circle cx="5.7" cy="8" r="1.6"/>'
                '<circle cx="10.7" cy="12" r="1.6"/>'),
    "voltar": '<path d="M10 3L5 8l5 5"/>',
    "lupa_mais": '<circle cx="7" cy="7" r="4.5"/><path d="M10.4 10.4l3.6 3.6M7 5v4M5 7h4"/>',
    "olho": ('<path d="M1.5 8s2.4-4.5 6.5-4.5S14.5 8 14.5 8s-2.4 4.5-6.5 4.5S1.5 8 1.5 8z"/>'
             '<circle cx="8" cy="8" r="2"/>'),
    "camadas": ('<path d="M8 2L1.8 5.2 8 8.4l6.2-3.2z"/><path d="M1.8 8L8 11.2 14.2 8"/>'
                '<path d="M1.8 10.8L8 14l6.2-3.2"/>'),
    "globo": ('<circle cx="8" cy="8" r="6.2"/><path d="M1.8 8h12.4M8 1.8c1.8 1.9 2.6 3.9 2.6 6.2S9.8 12.3 8 14.2'
              'C6.2 12.3 5.4 10.3 5.4 8S6.2 3.7 8 1.8z"/>'),
    "baixar": '<path d="M8 2.5V11M4.5 7.5L8 11l3.5-3.5"/><path d="M2.5 10.5v3h11v-3"/>',
    "fechar": '<path d="M4 4l8 8M12 4l-8 8"/>',
    "tres_pontos": '<path d="M8 3.5v.01M8 8v.01M8 12.5v.01" stroke-width="2.4"/>',
    "seta_cima": '<path d="M4 10l4-4 4 4"/>',
}
# nome do arquivo -> (traço, cor)
_VARIANTES = {
    "pasta.svg": ("pasta", VERDE), "pasta_mais.svg": ("pasta_mais", VERDE),
    "sem_projeto.svg": ("sem_projeto", COR["suave"]), "celular.svg": ("celular", VERDE),
    "lupa.svg": ("lupa", COR["suave"]), "recarregar.svg": ("recarregar", VERDE),
    "mais.svg": ("mais", VERDE), "ponto.svg": ("ponto", COR["suave"]), "linha.svg": ("linha", COR["suave"]),
    "area.svg": ("area", COR["suave"]), "envio.svg": ("envio", COR["fundo"]), "check.svg": ("check", VERDE),
    "cadeado.svg": ("cadeado", COR["suave"]), "seta_topo.svg": ("seta", COR["topo_suave"]),
    # 0.1.15
    "ajustes.svg": ("ajustes", COR["topo_suave"]), "voltar.svg": ("voltar", VERDE),
    "lupa_mais.svg": ("lupa_mais", VERDE), "olho.svg": ("olho", VERDE), "camadas.svg": ("camadas", VERDE),
    "globo.svg": ("globo", VERDE), "baixar.svg": ("baixar", VERDE), "fechar.svg": ("fechar", VERDE),
    "recarregar_menu.svg": ("recarregar", VERDE), "tres_pontos.svg": ("tres_pontos", COR["grafite"]),
    "seta_verde.svg": ("seta", VERDE), "seta_suave.svg": ("seta", COR["suave"]),
    "seta_cima_suave.svg": ("seta_cima", COR["suave"]), "ponto_card.svg": ("ponto", COR["suave"]),
}


def svg_icone(nome, cor):
    """O ícone `nome` (16x16, traço 1,5 px) na cor dada, como texto SVG."""
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16" fill="none" '
            'stroke="%s" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">%s</svg>'
            % (cor, _TRACOS[nome]))


SVG_MARCA = ('<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 14 14">'
             '<path d="M3 7.2 L5.8 10 L11 4" fill="none" stroke="#ffffff" stroke-width="1.8" '
             'stroke-linecap="round" stroke-linejoin="round"/></svg>')
SVG_SETA = ('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" viewBox="0 0 10 10">'
            '<path d="M2 3.5 L5 6.5 L8 3.5" fill="none" stroke="#0F4C3A" stroke-width="1.4" '
            'stroke-linecap="round" stroke-linejoin="round"/></svg>')

# 0.1.15 I5: o interruptor (liga/desliga) e a opção redonda da tela de Configurações.
SVG_INTERRUPTOR_LIGADO = ('<svg xmlns="http://www.w3.org/2000/svg" width="34" height="20" viewBox="0 0 34 20">'
                          '<rect x="0" y="0" width="34" height="20" rx="10" fill="%s"/>'
                          '<circle cx="24" cy="10" r="7" fill="%s"/></svg>' % (VERDE, COR["fundo"]))
SVG_INTERRUPTOR_DESLIGADO = ('<svg xmlns="http://www.w3.org/2000/svg" width="34" height="20" viewBox="0 0 34 20">'
                             '<rect x="0.5" y="0.5" width="33" height="19" rx="9.5" fill="%s" stroke="%s"/>'
                             '<circle cx="10" cy="10" r="7" fill="%s" stroke="%s"/></svg>'
                             % (COR["interruptor_fundo"], COR["borda"], COR["fundo"], COR["borda"]))
SVG_OPCAO_LIGADA = ('<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">'
                    '<circle cx="8" cy="8" r="7.25" fill="%s" stroke="%s" stroke-width="1.5"/>'
                    '<circle cx="8" cy="8" r="3.6" fill="%s"/></svg>' % (COR["fundo"], VERDE, VERDE))
SVG_OPCAO_DESLIGADA = ('<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">'
                       '<circle cx="8" cy="8" r="7.25" fill="%s" stroke="%s" stroke-width="1.5"/></svg>'
                       % (COR["fundo"], COR["borda"]))

# ---- a marca "ForestMap QGIS" (N5): texto em curvas, sem arquivo de fonte no pacote ------
# Desenhada uma vez a partir da Sora 600 (licença OFL), 17 px; "QGIS" em verde claro.
MARCA_LARGURA, MARCA_ALTURA = 144.3, 21.4
_MARCA_FORESTMAP = (
    "M1.5 16.5V4.1H3.9V16.5ZM3.6 11.3V9.3L8.6 9.3V11.3ZM3.6 6.1V4.1H8.8V6.1ZM15.3 16.8Q14.1 16.8 13.1 "
    "16.4Q12.2 16 11.6 15.4Q10.9 14.7 10.6 13.8Q10.3 13 10.3 12.1V11.7Q10.3 10.8 10.6 9.9Q10.9 9 11.6 "
    "8.4Q12.3 7.7 13.2 7.3Q14.1 6.9 15.3 6.9Q16.5 6.9 17.4 7.3Q18.3 7.7 19 8.4Q19.7 9 20 9.9Q20.3 10.8 "
    "20.3 11.7V12.1Q20.3 13 20 13.8Q19.7 14.7 19 15.4Q18.4 16 17.4 16.4Q16.5 16.8 15.3 16.8ZM15.3 "
    "14.8Q16.2 14.8 16.8 14.4Q17.4 14 17.7 13.4Q18 12.7 18 11.9Q18 11 17.7 10.4Q17.3 9.7 16.7 9.3Q16.1 9 "
    "15.3 9Q14.5 9 13.9 9.3Q13.3 9.7 12.9 10.4Q12.6 11 12.6 11.9Q12.6 12.7 12.9 13.4Q13.2 14 13.8 "
    "14.4Q14.4 14.8 15.3 14.8ZM22.4 16.5V7.3H24.3V11.2H24.2Q24.2 9.2 25.1 8.2Q25.9 7.1 27.6 "
    "7.1H27.9V9.2H27.3Q26.1 9.2 25.4 9.8Q24.8 10.5 24.8 11.7V16.5ZM33.6 16.8Q32.4 16.8 31.5 16.4Q30.7 16 "
    "30.1 15.3Q29.5 14.6 29.2 13.8Q28.9 12.9 28.9 12V11.7Q28.9 10.8 29.2 9.9Q29.5 9.1 30.1 8.4Q30.7 7.7 "
    "31.5 7.3Q32.4 6.9 33.5 6.9Q35 6.9 36 7.6Q37 8.2 37.6 9.3Q38.1 10.4 38.1 11.6V12.4H29.9V11H36.6L35.9 "
    "11.7Q35.9 10.8 35.6 10.2Q35.3 9.6 34.8 9.2Q34.3 8.9 33.5 8.9Q32.7 8.9 32.2 9.2Q31.7 9.6 31.4 "
    "10.3Q31.1 10.9 31.1 11.9Q31.1 12.8 31.4 13.4Q31.6 14.1 32.2 14.5Q32.8 14.9 33.6 14.9Q34.5 14.9 35 "
    "14.5Q35.6 14.2 35.7 13.7H37.9Q37.7 14.6 37.1 15.3Q36.6 16 35.7 16.4Q34.8 16.8 33.6 16.8ZM43.4 "
    "16.8Q41.5 16.8 40.4 16Q39.3 15.2 39.3 13.7H41.4Q41.4 14.2 41.9 14.6Q42.4 15 43.4 15Q44.3 15 44.8 "
    "14.7Q45.3 14.4 45.3 13.9Q45.3 13.4 44.9 13.1Q44.5 12.9 43.6 12.8L42.8 12.7Q41.2 12.5 40.4 11.8Q39.6 "
    "11.1 39.6 9.9Q39.6 8.9 40 8.3Q40.5 7.7 41.4 7.3Q42.2 7 43.3 7Q45 7 46 7.7Q47.1 8.5 47.1 9.9H45Q45 "
    "9.5 44.5 9.1Q44.1 8.8 43.3 8.8Q42.5 8.8 42.1 9.1Q41.7 9.4 41.7 9.8Q41.7 10.3 42 10.5Q42.4 10.7 43.1 "
    "10.8L43.9 10.9Q45.6 11.1 46.5 11.8Q47.4 12.5 47.4 13.8Q47.4 14.7 46.9 15.4Q46.4 16 45.5 16.4Q44.6 "
    "16.8 43.4 16.8ZM53.4 16.6Q52.1 16.6 51.3 16.3Q50.5 15.9 50 15.2Q49.6 14.4 49.6 13L49.7 4.7H51.9L51.9 "
    "13.2Q51.9 13.9 52.2 14.2Q52.6 14.6 53.3 14.6H54.7V16.6ZM48.2 9V7.3H54.7V9ZM56.9 16.5V4.1H60.2L63.3 "
    "11.5H63.6L66.7 4.1H70V16.5H67.6V5.9L67.9 5.9L64.6 14H62.1L58.8 5.9L59.1 5.9V16.5ZM78.5 "
    "16.5V13.8H78.1V10.7Q78.1 9.9 77.7 9.5Q77.3 9.1 76.5 9.1Q76.1 9.1 75.5 9.1Q74.9 9.2 74.3 9.2Q73.7 9.2 "
    "73.2 9.2V7.2Q73.6 7.2 74.1 7.2Q74.6 7.1 75.1 7.1Q75.6 7.1 76.1 7.1Q77.5 7.1 78.5 7.5Q79.4 7.9 79.9 "
    "8.7Q80.4 9.5 80.4 10.8V16.5ZM75.5 16.7Q74.5 16.7 73.8 16.4Q73 16 72.6 15.4Q72.2 14.7 72.2 13.8Q72.2 "
    "12.7 72.7 12.1Q73.2 11.4 74.1 11.1Q75 10.8 76.2 10.8H78.4V12.2H76.2Q75.4 12.2 74.9 12.6Q74.5 13 74.5 "
    "13.6Q74.5 14.3 74.9 14.7Q75.4 15 76.2 15Q76.7 15 77.1 14.9Q77.5 14.7 77.8 14.3Q78.1 13.8 78.1 "
    "13.1L78.7 13.7Q78.6 14.7 78.2 15.4Q77.8 16 77.2 16.4Q76.5 16.7 75.5 16.7ZM82.9 "
    "19.9V7.3H84.8V11.2L84.5 11.2Q84.6 9.8 85.1 8.9Q85.6 7.9 86.5 7.4Q87.3 7 88.4 7Q89.4 7 90.2 7.3Q91 "
    "7.7 91.5 8.3Q92.1 9 92.4 9.8Q92.7 10.7 92.7 11.7V12Q92.7 13 92.4 13.9Q92.1 14.8 91.6 15.4Q91 16.1 "
    "90.2 16.4Q89.4 16.8 88.4 16.8Q87.4 16.8 86.5 16.4Q85.6 15.9 85.1 15Q84.6 14.1 84.5 12.7L85.3 "
    "13.8V19.9ZM87.8 14.8Q88.6 14.8 89.1 14.4Q89.7 14.1 90 13.4Q90.4 12.7 90.4 11.9Q90.4 11 90 10.3Q89.7 "
    "9.7 89.1 9.3Q88.6 9 87.8 9Q87.1 9 86.5 9.3Q85.9 9.6 85.6 10.2Q85.2 10.8 85.2 11.6V12.3Q85.2 13.1 "
    "85.6 13.6Q86 14.2 86.5 14.5Q87.1 14.8 87.8 14.8Z")
_MARCA_QGIS = (
    "M108.2 20.1Q107.1 20.1 106.3 19.9Q105.5 19.6 105.1 18.9Q104.7 18.2 104.7 17V15.2H106.9V17.1Q106.9 "
    "17.7 107.2 17.9Q107.5 18.2 108 18.2H109.9V20.1ZM105.8 16.8Q104.1 16.8 102.9 16.2Q101.7 15.6 100.9 "
    "14.7Q100 13.7 99.6 12.6Q99.2 11.5 99.2 10.4V10.1Q99.2 8.9 99.7 7.8Q100.1 6.7 100.9 5.7Q101.7 4.8 "
    "102.9 4.3Q104.2 3.7 105.8 3.7Q107.4 3.7 108.7 4.3Q109.9 4.8 110.7 5.7Q111.5 6.7 111.9 7.8Q112.4 8.9 "
    "112.4 10.1V10.4Q112.4 11.5 112 12.6Q111.6 13.7 110.7 14.7Q109.9 15.6 108.7 16.2Q107.5 16.8 105.8 "
    "16.8ZM105.8 14.6Q106.8 14.6 107.5 14.2Q108.3 13.9 108.8 13.3Q109.3 12.7 109.6 11.9Q109.9 11.1 109.9 "
    "10.3Q109.9 9.3 109.6 8.6Q109.3 7.8 108.8 7.2Q108.3 6.6 107.5 6.3Q106.7 6 105.8 6Q104.9 6 104.1 "
    "6.3Q103.3 6.6 102.8 7.2Q102.3 7.8 102 8.6Q101.7 9.3 101.7 10.3Q101.7 11.1 102 11.9Q102.3 12.7 102.8 "
    "13.3Q103.3 13.9 104.1 14.2Q104.9 14.6 105.8 14.6ZM120.5 16.8Q118.9 16.8 117.7 16.3Q116.4 15.7 115.6 "
    "14.8Q114.8 13.9 114.4 12.8Q114 11.6 114 10.4V10Q114 8.8 114.4 7.7Q114.8 6.6 115.6 5.7Q116.3 4.8 "
    "117.5 4.3Q118.7 3.7 120.2 3.7Q121.8 3.7 123.1 4.3Q124.3 4.9 125.1 6Q125.9 7.1 126 8.5H123.6Q123.5 "
    "7.7 123 7.1Q122.5 6.6 121.8 6.3Q121.1 6 120.2 6Q119.3 6 118.6 6.3Q117.9 6.6 117.4 7.1Q116.9 7.7 "
    "116.7 8.5Q116.4 9.3 116.4 10.2Q116.4 11.3 116.7 12.1Q117 12.9 117.5 13.5Q118 14 118.8 14.3Q119.5 "
    "14.6 120.5 14.6Q121.7 14.6 122.6 14.1Q123.6 13.6 124 12.8L123.6 14.7V11.5H125.8V14.3Q125 15.5 123.6 "
    "16.1Q122.2 16.8 120.5 16.8ZM120.1 12V10.2H126.8V12ZM128.9 16.5V4.1H131.3V16.5ZM138.6 16.8Q137 16.8 "
    "135.8 16.3Q134.7 15.8 134.1 14.8Q133.5 13.9 133.5 12.7H135.9Q135.9 13.2 136.1 13.7Q136.4 14.2 137 "
    "14.5Q137.6 14.7 138.6 14.7Q139.5 14.7 140.1 14.5Q140.7 14.2 141 13.8Q141.3 13.4 141.3 12.9Q141.3 "
    "12.2 140.7 11.8Q140.1 11.4 139 11.3L137.9 11.2Q136.1 11.1 135 10.1Q134 9.1 134 7.6Q134 6.4 134.5 "
    "5.5Q135.1 4.7 136.1 4.2Q137.1 3.7 138.5 3.7Q139.9 3.7 140.9 4.2Q141.9 4.7 142.5 5.6Q143 6.5 143 "
    "7.7H140.7Q140.7 7.2 140.4 6.8Q140.2 6.3 139.7 6.1Q139.2 5.8 138.5 5.8Q137.8 5.8 137.3 6Q136.8 6.3 "
    "136.6 6.7Q136.3 7.1 136.3 7.6Q136.3 8.1 136.8 8.6Q137.2 9 138.1 9.1L139.2 9.2Q140.5 9.3 141.5 "
    "9.7Q142.5 10.2 143.1 11Q143.6 11.8 143.6 12.9Q143.6 14 143 14.9Q142.4 15.8 141.3 16.3Q140.1 16.8 "
    "138.6 16.8Z")


def svg_marca_topo():
    """A marca da faixa do topo como SVG (curvas; nenhuma fonte é carregada)."""
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%s" height="%s" viewBox="0 0 %s %s">'
            '<path fill="%s" d="%s"/><path fill="%s" d="%s"/></svg>'
            % (MARCA_LARGURA, MARCA_ALTURA, MARCA_LARGURA, MARCA_ALTURA, COR["topo_texto"], _MARCA_FORESTMAP,
               COR["topo_qgis"], _MARCA_QGIS))


_MODELO = """
QWidget#fmCorpo { background: %(superficie)s; color: %(texto)s; }
QWidget#fmPagina, QScrollArea#fmRolagem, QWidget#fmLista, QStackedWidget, QTabWidget > QWidget {
    background: %(superficie)s; }
QScrollArea { border: none; background: %(superficie)s; }
QScrollBar:vertical { background: %(superficie2)s; width: 8px; margin: 0; border: none; }
QScrollBar::handle:vertical { background: %(rolagem_alca)s; border-radius: 4px; min-height: 24px; }
QScrollBar:horizontal { background: %(superficie2)s; height: 8px; margin: 0; border: none; }
QScrollBar::handle:horizontal { background: %(rolagem_alca)s; border-radius: 4px; min-width: 24px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; border: none; background: none; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }
QFrame#fmTopo { background: %(topo)s; border: none; }
QFrame#fmTopo QLabel { color: %(topo_texto)s; background: transparent; }
QLabel#fmMarcaTexto { color: %(topo_texto)s; font-size: 17px; font-weight: 600; }
QToolButton#fmConta { background: %(avatar_fundo)s; color: %(verde)s; border: 1px solid %(avatar_fundo)s;
                      border-radius: 13px; font-size: 11px; font-weight: 600; padding: 0; }
QToolButton#fmConta:focus { border: 2px solid %(topo_qgis)s; }
QToolButton#fmConta::menu-indicator { image: none; width: 0; }
QToolButton#fmContaSeta { border: none; background: transparent; }
QToolButton#fmAjustes { border: 1px solid %(topo)s; background: transparent; border-radius: 13px; padding: 0; }
QToolButton#fmAjustes:hover { background: %(topo_realce)s; border-color: %(topo_realce)s; }
QToolButton#fmAjustes:focus { border: 2px solid %(topo_qgis)s; }
QMenu { background: %(fundo)s; color: %(texto)s; border: 1px solid %(fio_card)s; padding: 4px 0; }
QMenu::item { padding: 6px 16px; background: transparent; color: %(texto)s; }
QMenu::item:disabled { color: %(desligado)s; }
QMenu::item:selected { background: %(verde_fundo)s; color: %(escuro)s; }
QMenu::separator { height: 1px; background: %(fio_card)s; margin: 4px 8px; }
QMenu QLabel#fmMenuNome { color: %(texto)s; font-weight: 600; font-size: 13px; padding: 2px 16px; }
QMenu QLabel#fmMenuSuave { color: %(suave)s; font-size: 12px; padding: 2px 16px; }
QWidget#fmTransparente { background: transparent; }
QFrame#fmRodapeBarra { background: %(fundo)s; border: none; border-top: 1px solid %(fio_card)s; }
QTabWidget::pane { border: none; border-top: 1px solid %(fio_card)s; background: %(superficie)s; top: -1px; }
QTabBar { background: %(fundo)s; }
QTabBar::tab { background: %(fundo)s; color: %(suave)s; border: none; border-bottom: 1px solid %(fio_card)s;
               padding: 9px 10px 8px 10px; margin: 0; font-size: 13px; }
QTabBar::tab:selected { color: %(verde)s; font-weight: 600; border-bottom: 2px solid %(verde)s; }
QTabBar::tab:hover { color: %(verde)s; }
QTabBar::tab:focus { color: %(verde)s; }
QCheckBox { color: %(texto)s; background: transparent; spacing: 6px; }
QCheckBox:disabled { color: %(desligado)s; }
QCheckBox::indicator { width: 15px; height: 15px; border: 1px solid %(borda)s; border-radius: 4px;
                       background: %(fundo)s; }
QCheckBox::indicator:checked { background: %(verde)s; border-color: %(verde)s; image: url(%(icones)s/marca.svg); }
QCheckBox::indicator:disabled { background: %(cinza_fundo)s; border-color: %(fio_card)s; }
QCheckBox::indicator:focus { border: 2px solid %(claro)s; }
QLineEdit, QComboBox { background: %(fundo)s; color: %(texto)s; border: 1px solid %(borda)s; border-radius: 10px;
                       padding: 6px 9px; font-size: 13px; selection-background-color: %(verde_fundo)s;
                       selection-color: %(escuro)s; }
QLineEdit:focus, QComboBox:focus { border: 1px solid %(verde)s; }
QComboBox#fmDestino { font-size: 14px; font-weight: 600; padding: 7px 9px; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox::down-arrow { width: 10px; height: 10px; image: url(%(icones)s/seta.svg); }
QComboBox QAbstractItemView { background: %(fundo)s; color: %(texto)s; border: 1px solid %(borda)s;
                              selection-background-color: %(verde_fundo)s; selection-color: %(escuro)s;
                              outline: none; }
QLabel { color: %(texto)s; background: transparent; }
QLabel#fmTitulo { font-size: 15px; font-weight: 600; color: %(escuro)s; }
QLabel#fmNome { font-weight: 600; font-size: 14px; color: %(texto)s; }
QLabel#fmNomeCamada { font-weight: 600; font-size: 13px; color: %(texto)s; }
QLabel#fmSecao { color: %(suave)s; font-size: 11px; font-weight: 600; }
QLabel#fmSecaoDireita { color: %(suave)s; font-size: 11px; }
QLabel#fmContagem { color: %(grafite)s; font-size: 12px; }
QLabel#fmData { color: %(suave)s; font-size: 12px; }
QLabel#fmSuave, QLabel#fmRodape { color: %(suave)s; font-size: 11px; }
QLabel#fmTextoForm { color: %(grafite)s; font-size: 12px; }
QLabel#fmPilula, QFrame#fmTopo QLabel#fmPilula { color: %(verde)s; border: 1px solid %(pilula_fundo)s;
                  border-radius: 8px; padding: 1px 8px; background: %(pilula_fundo)s; font-size: 11px;
                  font-weight: 600; }
QLabel#fmMudou { color: %(verde)s; background: %(verde_fundo)s; border-radius: 8px; padding: 1px 7px;
                 font-size: 10px; font-weight: 600; }
QLabel#fmFaixa, QFrame#fmFaixa { background: %(faixa_fundo)s; border: 1px solid %(faixa_linha)s;
                                 border-radius: 10px; padding: 7px; color: %(faixa_texto)s; }
QFrame#fmAvisoQuadro { background: %(erro_fundo)s; border: 1px solid %(erro_linha)s; border-radius: 10px; }
QLabel#fmAviso { background: transparent; border: none; padding: 2px; color: %(erro_texto)s; }
QFrame#fmAvisoQuadro QToolButton { color: %(erro_texto)s; border: none; background: transparent; }
QLabel#fmAberto { color: %(verde)s; font-size: 12px; font-weight: 600; }
QLabel#fmDemo { background: %(azul_fundo)s; border: 1px solid %(azul_linha)s; border-radius: 10px; padding: 4px;
                color: %(azul_texto)s; font-size: 10px; }
QFrame#fmCartao { border: 1px solid %(fio_card)s; border-radius: 12px; background: %(fundo)s; }
QFrame#fmCartaoAberto { border: 1px solid %(aberto_borda)s; border-radius: 12px; background: %(aberto)s; }
QFrame#fmFormulario { border: 1px solid %(verde)s; border-radius: 12px; background: %(fundo)s; }
QFrame#fmResumo { border: 1px solid %(fio_card)s; border-radius: 12px; background: %(fundo)s; }
QLabel#fmResumoTitulo { font-weight: 600; font-size: 13px; color: %(texto)s; }
QLabel#fmResumoTexto { font-size: 12px; color: %(grafite)s; }
QPushButton { background: %(fundo)s; color: %(verde)s; border: 1px solid %(borda)s; border-radius: 10px;
              padding: 6px 12px; font-size: 13px; font-weight: 600; }
QPushButton#fmPrimario { background: %(verde)s; color: %(fundo)s; border: 1px solid %(verde)s;
                         border-radius: 10px; padding: 7px 13px; font-weight: 600; }
QPushButton#fmPrimario:disabled { background: %(botao_desligado)s; border-color: %(botao_desligado)s; }
QPushButton#fmPrimario:focus { border: 2px solid %(claro)s; }
QPushButton#fmEnviar { background: %(verde)s; color: %(fundo)s; border: 1px solid %(verde)s;
                       border-radius: 10px; padding: 10px 13px; font-size: 14px; font-weight: 600; }
QPushButton#fmEnviar:disabled { background: %(botao_desligado)s; border-color: %(botao_desligado)s; }
QPushButton#fmEnviar:focus { border: 2px solid %(claro)s; }
QPushButton#fmSecundario, QPushButton#fmContorno { background: %(fundo)s; color: %(verde)s;
                                                   border: 1px solid %(verde)s; border-radius: 10px;
                                                   padding: 6px 12px; }
QPushButton#fmNeutro { background: %(fundo)s; color: %(grafite)s; border: 1px solid %(borda)s;
                       border-radius: 10px; padding: 6px 12px; }
QPushButton#fmSecundario:hover, QPushButton#fmContorno:hover, QPushButton#fmNeutro:hover, QPushButton:hover {
    background: %(aberto)s; }
QPushButton:focus, QPushButton#fmContorno:focus, QPushButton#fmNeutro:focus { border: 2px solid %(verde)s; }
QPushButton#fmIcone { background: %(fundo)s; border: 1px solid %(borda)s; border-radius: 10px; padding: 0; }
QPushButton#fmIcone:focus { border: 2px solid %(verde)s; }
QPushButton#fmLink { border: none; color: %(verde)s; text-decoration: underline; background: transparent;
                     padding: 2px; font-size: 12px; }
QPushButton#fmLinkForte { border: none; color: %(verde)s; background: transparent; padding: 2px;
                          font-size: 12px; font-weight: 600; }
QPushButton#fmLink:hover, QPushButton#fmLinkForte:hover { background: transparent; text-decoration: underline; }
QPushButton#fmLink:focus, QPushButton#fmLinkForte:focus { border: 1px solid %(verde)s; }
QFrame#fmCabecalho { background: %(fundo)s; border: none; border-bottom: 1px solid %(fio_card)s; }
QToolButton#fmVoltar { border: none; background: transparent; border-radius: 8px; padding: 2px; }
QToolButton#fmVoltar:hover { background: %(aberto)s; }
QToolButton#fmVoltar:focus { border: 1px solid %(verde)s; }
QLabel#fmOpcaoTitulo { font-weight: 600; font-size: 13px; color: %(texto)s; }
QLabel#fmCaminho { color: %(grafite)s; font-size: 12px; }
QFrame#fmFio { background: %(fio_card)s; border: none; min-height: 1px; max-height: 1px; }
QCheckBox#fmInterruptor { spacing: 0; }
QCheckBox#fmInterruptor::indicator { width: 34px; height: 20px; border: none; border-radius: 10px;
                                     background: %(interruptor_fundo)s; image: url(%(icones)s/interruptor_off.svg); }
QCheckBox#fmInterruptor::indicator:checked { background: %(verde)s; border: none;
                                             image: url(%(icones)s/interruptor_on.svg); }
QCheckBox#fmInterruptor::indicator:focus { border: 2px solid %(claro)s; }
QRadioButton { color: %(texto)s; background: transparent; spacing: 8px; font-size: 13px; font-weight: 600; }
QRadioButton::indicator { width: 16px; height: 16px; border: 1px solid %(borda)s; border-radius: 8px;
                          background: %(fundo)s; image: url(%(icones)s/opcao_off.svg); }
QRadioButton::indicator:checked { border: 1px solid %(verde)s; image: url(%(icones)s/opcao_on.svg); }
QRadioButton:focus { color: %(verde)s; }
QPushButton#fmFiltro { background: %(fundo)s; color: %(texto)s; border: 1px solid %(borda)s; border-radius: 12px;
                       padding: 3px 10px; min-height: 18px; font-size: 13px; font-weight: 400; }
QPushButton#fmFiltro:checked { background: %(verde)s; color: %(fundo)s; border: 1px solid %(verde)s; font-weight: 600; }
QPushButton#fmFiltro:hover { background: %(aberto)s; }
QPushButton#fmFiltro:checked:hover { background: %(escuro)s; }
QPushButton#fmFiltro:focus { border: 2px solid %(claro)s; }
QToolButton#fmOrdem { border: none; background: transparent; color: %(verde)s; font-size: 12px; font-weight: 600;
                      padding: 2px; }
QToolButton#fmOrdem::menu-indicator { image: none; width: 0; }
QToolButton#fmOrdem:focus { border: 1px solid %(verde)s; }
QToolButton#fmMenuCartao, QToolButton#fmLupa { border: none; background: transparent; border-radius: 8px;
                                               padding: 2px; }
QToolButton#fmMenuCartao::menu-indicator { image: none; width: 0; }
QToolButton#fmMenuCartao:hover, QToolButton#fmLupa:hover { background: %(superficie2)s; }
QToolButton#fmMenuCartao:focus, QToolButton#fmLupa:focus { border: 1px solid %(verde)s; }
QPushButton#fmLinkSuave { border: none; color: %(suave)s; background: transparent; padding: 2px; font-size: 12px;
                          font-weight: 400; }
QPushButton#fmLinkSuave:hover { background: transparent; color: %(verde)s; }
QPushButton#fmLinkSuave:focus { border: 1px solid %(verde)s; }
QLabel#fmCamada { color: %(texto)s; font-size: 13px; }
QLabel#fmCamadaFora { color: %(suave)s; font-size: 13px; }
QLabel#fmCamadaConta { color: %(suave)s; font-size: 12px; }
QFrame#fmCartao[soltar="sim"], QFrame#fmCartaoAberto[soltar="sim"] { border: 2px dashed %(verde)s; }
QLabel[estilo="ok"] { background: %(verde_fundo)s; color: %(verde)s; border-radius: 8px; padding: 2px 8px;
                      font-size: 12px; }
QLabel[estilo="espera"] { background: %(azul_fundo)s; color: %(azul_texto)s; border-radius: 8px;
                          padding: 2px 8px; font-size: 12px; }
QLabel[estilo="pendente"] { background: %(cinza_fundo)s; color: %(cinza_texto)s; border-radius: 8px;
                            padding: 2px 8px; font-size: 12px; }
QLabel[estilo="aviso"] { background: %(aviso_fundo)s; color: %(aviso_texto)s; border: 1px solid %(aviso_linha)s;
                         border-radius: 8px; padding: 2px 8px; font-size: 12px; }
QLabel[estilo="nao"] { background: %(fundo)s; color: %(suave)s; border: 1px dashed %(rolagem_alca)s;
                       border-radius: 8px; padding: 2px 8px; font-size: 12px; }
"""


def _icones():
    icones = {"marca.svg": SVG_MARCA, "seta.svg": SVG_SETA, "marca_topo.svg": svg_marca_topo(),
              "interruptor_on.svg": SVG_INTERRUPTOR_LIGADO, "interruptor_off.svg": SVG_INTERRUPTOR_DESLIGADO,
              "opcao_on.svg": SVG_OPCAO_LIGADA, "opcao_off.svg": SVG_OPCAO_DESLIGADA}
    for arquivo, (traco, cor) in _VARIANTES.items():
        icones[arquivo] = svg_icone(traco, cor)
    return icones


ICONES = _icones()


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
