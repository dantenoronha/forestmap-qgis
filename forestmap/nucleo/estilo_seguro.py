# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""S1 — Estilo seguro: a simbologia (QML) que vem dentro do .gpkg é conferida
ANTES de a camada abrir.

O QGIS aplica sozinho o estilo da tabela layer_styles. Um QML pode levar
código Python de formulário e ações de camada; o app só grava o modelo fixo
dele (só cores, espessuras e tamanho), mas o plugin confere de novo o que
recebe (princípio I): se alguém subir um .gpkg feito à mão, nada roda no
computador da pessoa.

LISTA DE PERMITIDOS (não de proibidos): só os elementos de simbologia, rótulo,
opacidade e nome de campo. Qualquer outro elemento (formulário, ações, macros,
efeitos, propriedades por expressão…), "python" em qualquer texto, DOCTYPE
que não seja o padrão do QGIS, ENTITY, instrução de processamento ou XML que
não abre = NÃO OK.
"""
import re
from xml.parsers import expat

TAMANHO_MAXIMO = 1024 * 1024

# O único DOCTYPE aceito: o que o QGIS (e o app) escrevem, sem subconjunto interno.
_DOCTYPE_PADRAO = re.compile(
    r"^\s*(<\?xml[^>]*\?>\s*)?<!DOCTYPE\s+qgis\s+PUBLIC\s+(['\"])http://mrcc\.com/qgis\.dtd\2\s+"
    r"(['\"])SYSTEM\3\s*>", re.IGNORECASE)
_DECLARACAO_XML = re.compile(r"^\s*<\?xml[^>]*\?>")

ELEMENTOS_PERMITIDOS = frozenset([
    # simbologia (renderer-v2 / símbolos / cores / espessuras / tracejado)
    "qgis", "renderer-v2", "symbols", "symbol", "layer", "prop", "Option", "categories", "category",
    "rotation", "sizescale",
    # opacidade e mistura
    "layerOpacity", "blendMode", "featureBlendMode",
    # rótulos
    "labeling", "settings", "text-style", "text-format", "text-buffer", "text-mask", "background",
    "shadow", "placement", "rendering", "substitutions",
    # nome dos campos
    "aliases", "alias",
])
RENDERERS_PERMITIDOS = frozenset(["singleSymbol", "categorizedSymbol"])
CAMADAS_DE_SIMBOLO_PERMITIDAS = frozenset(["SimpleMarker", "SimpleLine", "SimpleFill"])


def estilo_seguro(qml):
    """(True, None) se o QML só tem o que é permitido; senão (False, motivo)."""
    if not isinstance(qml, str) or not qml.strip():
        return False, "estilo vazio"
    if len(qml) > TAMANHO_MAXIMO:
        return False, "estilo grande demais"
    if re.search(r"python", qml, re.IGNORECASE):
        return False, "estilo com código Python"
    texto = qml
    m = _DOCTYPE_PADRAO.match(texto)
    if m:
        texto = texto[m.end():]
    else:
        texto = _DECLARACAO_XML.sub("", texto, count=1)
    # Sem DOCTYPE extra, sem ENTITY/ELEMENT/ATTLIST, sem instrução de
    # processamento: o parser não tem o que expandir nem buscar fora.
    if re.search(r"<!\s*(DOCTYPE|ENTITY|ELEMENT|ATTLIST|NOTATION)", texto, re.IGNORECASE):
        return False, "estilo com DOCTYPE ou ENTITY"
    if "<?" in texto:
        return False, "estilo com instrução de processamento"
    elementos = _ler_elementos(texto)
    if elementos is None:
        return False, "estilo com XML que não abre"
    if not elementos or elementos[0][0] != "qgis":
        return False, "estilo sem a raiz qgis"
    for tag, atributos in elementos:
        if tag not in ELEMENTOS_PERMITIDOS:
            return False, "elemento não permitido: %s" % tag
        if tag == "renderer-v2" and atributos.get("type") not in RENDERERS_PERMITIDOS:
            return False, "tipo de simbologia não permitido: %s" % atributos.get("type")
        if tag == "layer" and atributos.get("class") not in CAMADAS_DE_SIMBOLO_PERMITIDAS:
            return False, "símbolo não permitido: %s" % atributos.get("class")
    return True, None


class _Recusado(Exception):
    pass


def _recusar(*_args):
    raise _Recusado()


def _ler_elementos(texto):
    """[(tag, atributos)] na ordem do documento, ou None se o XML não abre ou traz
    DOCTYPE/ENTITY/instrução de processamento. Parser de baixo nível da biblioteca
    padrão, com as entidades DESLIGADAS: nada é expandido nem buscado fora."""
    elementos = []
    p = expat.ParserCreate()
    p.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    p.StartDoctypeDeclHandler = _recusar
    p.EntityDeclHandler = _recusar
    p.UnparsedEntityDeclHandler = _recusar
    p.NotationDeclHandler = _recusar
    p.ProcessingInstructionHandler = _recusar
    p.ExternalEntityRefHandler = _recusar
    p.SkippedEntityHandler = _recusar
    p.StartElementHandler = lambda tag, atributos: elementos.append((tag, atributos))
    try:
        p.Parse(texto, True)
    except (expat.ExpatError, _Recusado):
        return None
    return elementos
