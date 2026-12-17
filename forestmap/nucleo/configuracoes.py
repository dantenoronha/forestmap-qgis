# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.15 I5/J7 — Configurações do painel, guardadas por computador.

Ficam sob "forestmap/" (como as outras chaves do plugin) num "guardador" que quem
chama injeta: o QSettings no painel, um dicionário nos testes. Nada vai ao servidor.
Padrão de fábrica = o comportamento de antes da 0.1.15 (tudo ligado, cores do app,
pasta de sempre).
"""
PREFIXO = "forestmap/"

TRAZER_MAPAS = "config/trazer_mapas"            # abrir também os mapas do projeto
ABRIR_TODAS = "config/abrir_todas"              # desligado: ao abrir, escolher as camadas
ESTILO = "config/estilo"                        # ESTILO_APP | ESTILO_QGIS
ATUALIZAR_SOZINHA = "config/atualizar_sozinha"  # lista de projetos (painel visível / QGIS ativo)
PASTA_COPIAS = "config/pasta_copias"            # "" = a pasta de sempre (no perfil do QGIS)
PASTA_COPIAS_DEMO = "config/pasta_copias_demo"  # a demonstração tem a sua, nunca a de verdade
FILTRO = "config/filtro"                        # I3: filtro escolhido em "Meus projetos"
ORDEM = "config/ordem"                          # I3: ordem escolhida

ESTILO_APP = "app"
ESTILO_QGIS = "qgis"

FILTROS = ("todos", "abertos", "mudancas", "mapas")
ORDENS = ("recentes", "nome")

PADROES = {
    TRAZER_MAPAS: True,
    ABRIR_TODAS: True,
    ESTILO: ESTILO_APP,
    ATUALIZAR_SOZINHA: True,
    PASTA_COPIAS: "",
    PASTA_COPIAS_DEMO: "",
    FILTRO: "todos",
    ORDEM: "recentes",
}

_LIGADAS = (TRAZER_MAPAS, ABRIR_TODAS, ATUALIZAR_SOZINHA)
_ESCOLHAS = {ESTILO: (ESTILO_APP, ESTILO_QGIS), FILTRO: FILTROS, ORDEM: ORDENS}


def _como_logico(valor, padrao):
    """O QSettings devolve "true"/"false" (texto) em alguns sistemas."""
    if isinstance(valor, bool):
        return valor
    if isinstance(valor, (int, float)):
        return bool(valor)
    texto = str(valor or "").strip().lower()
    if texto in ("true", "1", "sim", "yes"):
        return True
    if texto in ("false", "0", "nao", "não", "no"):
        return False
    return padrao


class Configuracoes(object):
    """`guardador`: qualquer coisa com value(chave, padrao) e setValue(chave, valor)."""

    def __init__(self, guardador):
        self._g = guardador

    def ler(self, nome):
        padrao = PADROES[nome]
        try:
            valor = self._g.value(PREFIXO + nome, padrao)
        except Exception:   # guardador com defeito: vale o de fábrica
            return padrao
        if nome in _LIGADAS:
            return _como_logico(valor, padrao)
        texto = "" if valor is None else str(valor)
        if nome in _ESCOLHAS and texto not in _ESCOLHAS[nome]:
            return padrao
        return texto

    def gravar(self, nome, valor):
        if nome not in PADROES:
            raise KeyError(nome)
        if nome in _LIGADAS:
            valor = bool(valor)
        elif nome in _ESCOLHAS and valor not in _ESCOLHAS[nome]:
            raise ValueError("valor não permitido para %s" % nome)
        else:
            valor = "" if valor is None else str(valor)
        self._g.setValue(PREFIXO + nome, valor)

    def de_fabrica(self):
        return all(self.ler(nome) == padrao for nome, padrao in PADROES.items())


class GuardadorDicionario(dict):
    """O guardador dos testes (e de quem não tem QSettings)."""

    def value(self, chave, padrao=None):
        return self.get(chave, padrao)

    def setValue(self, chave, valor):  # noqa: N802  (mesmo nome do QSettings)
        self[chave] = valor


# ---- decisões que usam as configurações (puras) --------------------------------------
def deve_trazer_mapas(config):
    """I5: "Trazer os mapas do projeto" desligado = abre só as camadas."""
    return bool(config.ler(TRAZER_MAPAS))


def abrir_escolhendo(config):
    """I5: "Abrir todas as camadas" desligado = "Abrir no QGIS" mostra a lista do I1."""
    return not config.ler(ABRIR_TODAS)


def estilo_do_qgis(config):
    """J5: "Estilo padrão do QGIS" = a simbologia do .gpkg não é aplicada."""
    return config.ler(ESTILO) == ESTILO_QGIS


def chave_da_pasta(demo):
    return PASTA_COPIAS_DEMO if demo else PASTA_COPIAS


def pastas_de_dados(padrao_raiz, padrao_dados, escolhida):
    """(raiz das cópias dos projetos, pasta dos dados: mapas e envios de imagem).

    Sem pasta escolhida = as de sempre (no perfil do QGIS: forestmap e forestmap_dados).
    Com pasta escolhida (J6) = as duas na mesma pasta (projetos/ e mapas/ dentro dela)."""
    escolhida = (escolhida or "").strip()
    if escolhida:
        return escolhida, escolhida
    return padrao_raiz, padrao_dados
