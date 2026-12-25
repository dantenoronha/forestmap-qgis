# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""F2/F3 — Camadas do QGIS <-> núcleo.

- abrir_projeto: carrega as camadas do .gpkg num grupo "ForestMap — <projeto>"
  (a simbologia do layer_styles é aplicada pelo próprio QGIS) e trava as
  protegidas (setReadOnly + cadeado no nome).
- ler_camada: transforma uma camada aberta em InfoCamada + [Feicao], com a
  geometria reprojetada para SIRGAS 2000 (EPSG:4674) antes de tudo (D7) e o
  veredito de validade (F12).
Só API que existe desde o QGIS 3.0.
"""
import json

from qgis.core import (QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsFillSymbol, QgsGeometry,
                       QgsLayerTree, QgsLineSymbol, QgsMarkerSymbol, QgsPointXY, QgsProject, QgsRectangle,
                       QgsSingleSymbolRenderer, QgsSymbol, QgsVectorLayer, QgsWkbTypes)
from qgis.PyQt.QtCore import QDate, QDateTime, Qt, QTime
from qgis.PyQt.QtGui import QColor

from ..nucleo import gpkg, textos
from ..nucleo.comparar import SRC_ENVIO, InfoCamada
from ..nucleo.feicao import Feicao
from .compat import enum

PROP_PROJETO = "forestmap/projeto_id"
PROP_TABELA = "forestmap/tabela"
PROP_PROTEGIDA = "forestmap/protegida"
PROP_FM_LAYER = "forestmap/fm_layer_id"
# 0.1.14 N1: o grupo de um "Novo projeto" (ainda não na conta). Ficam no .qgz salvo.
# 0.1.16: o grupo "Fazenda Exemplo · Equipe", com um subgrupo por membro.
PROP_EQUIPE = "forestmap/projeto_da_equipe"
PROP_NOVO_NOME = "forestmap/novo_nome"
PROP_NOVO_CHAVE = "forestmap/novo_chave"


# ---- abrir ---------------------------------------------------------------------------
COR_PADRAO = (110, 110, 110)    # S1: cor neutra do estilo padrão do plugin
LARGURA_PADRAO = 0.26           # mm: linha fina


def aplicar_estilo_padrao(camada):
    """S1: o estilo do plugin para camada sem simbologia (ou com ela ignorada por
    segurança): linhas finas, cor neutra. Só API do QGIS 3.0."""
    simbolo = QgsSymbol.defaultSymbol(camada.geometryType())
    if simbolo is None:
        return
    simbolo.setColor(QColor(*COR_PADRAO))
    if isinstance(simbolo, QgsLineSymbol):
        simbolo.setWidth(LARGURA_PADRAO)
    elif isinstance(simbolo, QgsFillSymbol):
        simbolo.setColor(QColor(COR_PADRAO[0], COR_PADRAO[1], COR_PADRAO[2], 50))
        borda = simbolo.symbolLayer(0)
        if hasattr(borda, "setStrokeColor"):
            borda.setStrokeColor(QColor(*COR_PADRAO))
            borda.setStrokeWidth(LARGURA_PADRAO)
    elif isinstance(simbolo, QgsMarkerSymbol):
        simbolo.setSize(2.0)
    camada.setRenderer(QgsSingleSymbolRenderer(simbolo))


def _camada_do_gpkg(caminho_gpkg, c, projeto_id, sem_estilo, estilo_qgis):
    """Uma tabela do .gpkg como camada do projeto (ainda fora da árvore). None = não abriu.
    0.1.15 J5: `estilo_qgis` = a simbologia guardada no .gpkg NÃO é carregada (o QGIS usa
    a dele); a conferência S1 já rodou antes, do mesmo jeito."""
    uri = "%s|layername=%s" % (caminho_gpkg, c["tabela"])
    if estilo_qgis:
        try:
            camada = QgsVectorLayer(uri, c["nome"], "ogr", QgsVectorLayer.LayerOptions(False, False))
        except (AttributeError, TypeError):  # pragma: no cover  (API muito antiga)
            camada = QgsVectorLayer(uri, c["nome"], "ogr", False)
    else:
        camada = QgsVectorLayer(uri, c["nome"], "ogr")
    if not camada.isValid():
        return None
    camada.setCustomProperty(PROP_PROJETO, projeto_id)
    camada.setCustomProperty(PROP_TABELA, c["tabela"])
    camada.setCustomProperty(PROP_FM_LAYER, c["fm_layer_id"])
    camada.setCustomProperty(PROP_PROTEGIDA, 1 if c["protegida"] else 0)
    if c["tabela"] in sem_estilo and not estilo_qgis:
        aplicar_estilo_padrao(camada)
    if c["protegida"]:
        camada.setReadOnly(True)
        camada.setName("%s %s" % (c["nome"], textos.SO_LEITURA))
    return camada


def _grupos(no):
    """Todos os grupos da árvore, de qualquer nível (o findGroups do QGIS 3.0 só vê o primeiro)."""
    for filho in no.children():
        if QgsLayerTree.isGroup(filho):
            yield filho
            for neto in _grupos(filho):
                yield neto


def equipe_do_projeto(projeto_id):
    """(id, nome) do projeto da equipe em cujo grupo este acervo está aberto, ou None."""
    grupo = grupo_do_projeto(projeto_id)
    pai = grupo.parent() if grupo is not None else None
    if pai is None or not pai.customProperty(PROP_EQUIPE):
        return None
    return pai.customProperty(PROP_EQUIPE), pai.name()


def _grupo_da_equipe(equipe):
    chave, rotulo = equipe
    raiz = QgsProject.instance().layerTreeRoot()
    for grupo in _grupos(raiz):
        if grupo.customProperty(PROP_EQUIPE) == chave:
            return grupo
    grupo = raiz.insertGroup(0, rotulo)
    grupo.setCustomProperty(PROP_EQUIPE, chave)
    return grupo


def abrir_projeto(caminho_gpkg, nome_projeto, projeto_id, sem_estilo=(), tabelas=None, estilo_qgis=False,
                  equipe=None):
    """`sem_estilo`: tabelas sem simbologia na cópia de trabalho (S1: a que não era
    segura foi apagada antes de abrir) -> recebem o estilo padrão do plugin.
    0.1.15 I1: `tabelas` = só essas entram no grupo (None = todas); a cópia continua inteira.
    0.1.16: `equipe` = (id, rótulo do grupo) -> o acervo vira um subgrupo (`nome_projeto` é
    então o nome do membro)."""
    projeto = QgsProject.instance()
    if equipe is None:
        grupo = projeto.layerTreeRoot().insertGroup(0, textos.GRUPO_CAMADAS.format(projeto=nome_projeto))
    else:
        grupo = _grupo_da_equipe(equipe).addGroup(nome_projeto)
    grupo.setCustomProperty(PROP_PROJETO, projeto_id)
    abertas = []
    for c in gpkg.ordem_desenho(gpkg.listar_camadas(caminho_gpkg)):
        if tabelas is not None and c["tabela"] not in tabelas:
            continue
        camada = _camada_do_gpkg(caminho_gpkg, c, projeto_id, sem_estilo, estilo_qgis)
        if camada is None:
            continue
        projeto.addMapLayer(camada, False)
        grupo.addLayer(camada)
        abertas.append(camada)
    return abertas


# ---- 0.1.15 I1: camadas do grupo, visibilidade, aproximar --------------------------------
def grupo_do_projeto(projeto_id):
    for grupo in _grupos(QgsProject.instance().layerTreeRoot()):
        if grupo.customProperty(PROP_PROJETO) == projeto_id:
            return grupo
    return None


def camadas_do_grupo(projeto_id):
    """As camadas vetoriais do projeto DENTRO do grupo dele, na ordem da árvore (camada
    do projeto que a pessoa tirou do grupo não conta)."""
    grupo = grupo_do_projeto(projeto_id)
    if grupo is None:
        return []
    return [no.layer() for no in grupo.findLayers()
            if isinstance(no.layer(), QgsVectorLayer) and no.layer().customProperty(PROP_PROJETO) == projeto_id]


def adicionar_camada(caminho_gpkg, projeto_id, tabela, sem_estilo=(), estilo_qgis=False):
    """Abre depois uma tabela que a pessoa não tinha escolhido, no lugar certo do grupo
    (mesma ordem de desenho de sempre). None = não abriu."""
    grupo = grupo_do_projeto(projeto_id)
    if grupo is None:
        return None
    ordem = gpkg.ordem_desenho(gpkg.listar_camadas(caminho_gpkg))
    dados = [c for c in ordem if c["tabela"] == tabela]
    if not dados:
        return None
    camada = _camada_do_gpkg(caminho_gpkg, dados[0], projeto_id, sem_estilo, estilo_qgis)
    if camada is None:
        return None
    antes = [c["tabela"] for c in ordem[:ordem.index(dados[0])]]
    posicao = 0
    for i, filho in enumerate(grupo.children()):
        if QgsLayerTree.isLayer(filho) and filho.layer() is not None \
                and filho.layer().customProperty(PROP_TABELA) in antes:
            posicao = i + 1
    QgsProject.instance().addMapLayer(camada, False)
    grupo.insertLayer(posicao, camada)
    return camada


def _no(camada):
    return QgsProject.instance().layerTreeRoot().findLayer(camada.id())


def esta_visivel(camada):
    """A caixa da camada na árvore do QGIS (o que a pessoa marcou)."""
    no = _no(camada)
    return bool(no is not None and no.itemVisibilityChecked())


def mostrar_camada(camada, visivel):
    no = _no(camada)
    if no is None:
        return
    if visivel and hasattr(no, "setItemVisibilityCheckedParentRecursive"):
        no.setItemVisibilityCheckedParentRecursive(True)      # liga o grupo também
    else:
        no.setItemVisibilityChecked(bool(visivel))


def caixa_no_mapa(camada, crs_mapa):
    """(xmin, ymin, xmax, ymax) da camada no SRC do mapa; None sem extensão."""
    try:
        camada.updateExtents()
        ext = camada.extent()
        if ext is None or ext.isNull():
            return None
        if crs_mapa is not None and crs_mapa.isValid() and camada.crs().isValid() and camada.crs() != crs_mapa:
            ext = QgsCoordinateTransform(camada.crs(), crs_mapa, QgsProject.instance()).transformBoundingBox(ext)
        return (ext.xMinimum(), ext.yMinimum(), ext.xMaximum(), ext.yMaximum())
    except Exception:   # reprojeção impossível: essa camada fica de fora
        return None


def aproximar(canvas, caixa):
    """Leva o mapa até a caixa (já no SRC do mapa). Caixa de um ponto só = centraliza."""
    if canvas is None or caixa is None:
        return
    x0, y0, x1, y1 = caixa
    if x1 - x0 <= 0 and y1 - y0 <= 0:
        canvas.setCenter(QgsPointXY(x0, y0))
    else:
        canvas.setExtent(QgsRectangle(x0, y0, x1, y1))
    canvas.refresh()


def camadas_do_projeto(projeto_id):
    return [c for c in QgsProject.instance().mapLayers().values()
            if c.customProperty(PROP_PROJETO) == projeto_id]


def camadas_vetoriais_do_projeto(projeto_id):
    """0.1.11: só as vetoriais (o grupo "Mapas" tem rasters com o mesmo projeto)."""
    return [c for c in camadas_do_projeto(projeto_id) if isinstance(c, QgsVectorLayer)]


def com_edicao_pendente(projeto_id):
    return [c for c in camadas_do_projeto(projeto_id)
            if isinstance(c, QgsVectorLayer) and c.isEditable() and c.isModified()]


def fechar_projeto(projeto_id):
    """Tira do QGIS as camadas e o grupo (solta o arquivo antes de trocar)."""
    projeto = QgsProject.instance()
    for camada in camadas_do_projeto(projeto_id):
        if isinstance(camada, QgsVectorLayer) and camada.isEditable():
            camada.rollBack()
        projeto.removeMapLayer(camada.id())
    raiz = projeto.layerTreeRoot()
    for grupo in [g for g in _grupos(raiz) if g.customProperty(PROP_PROJETO) == projeto_id]:
        # 0.1.11: camada da pessoa posta no grupo (ex.: imagem para enviar) não
        # some ao atualizar: sai para a raiz antes de o grupo ser tirado.
        for no in list(grupo.findLayers()):
            camada = no.layer()
            if camada is not None and not camada.customProperty(PROP_PROJETO):
                raiz.insertLayer(0, camada)
        pai = grupo.parent() or raiz
        pai.removeChildNode(grupo)
        if pai.customProperty(PROP_EQUIPE) and not pai.children():
            (pai.parent() or raiz).removeChildNode(pai)


# ---- 0.1.14: grupo do "Novo projeto" ------------------------------------------------
def criar_grupo_novo(nome, chave, rotulo=None):
    """Cria (vazio, no topo da árvore) o grupo "ForestMap — <nome>" do projeto novo."""
    raiz = QgsProject.instance().layerTreeRoot()
    grupo = raiz.insertGroup(0, textos.GRUPO_CAMADAS.format(projeto=rotulo or nome))
    grupo.setCustomProperty(PROP_NOVO_NOME, nome)
    grupo.setCustomProperty(PROP_NOVO_CHAVE, chave)
    return grupo


def _grupo_novo(chave):
    for grupo in _grupos(QgsProject.instance().layerTreeRoot()):
        if grupo.customProperty(PROP_NOVO_CHAVE) == chave:
            return grupo
    return None


def achar_grupos_novos():
    """[{nome, chave}] dos grupos de projeto novo abertos (também depois de reabrir o .qgz)."""
    saida = []
    for grupo in _grupos(QgsProject.instance().layerTreeRoot()):
        chave = grupo.customProperty(PROP_NOVO_CHAVE)
        if chave and chave not in [g["chave"] for g in saida]:
            saida.append({"nome": grupo.customProperty(PROP_NOVO_NOME) or grupo.name(), "chave": chave})
    return saida


def camadas_do_grupo_novo(chave):
    """As camadas vetoriais dentro do grupo do projeto novo."""
    grupo = _grupo_novo(chave)
    if grupo is None:
        return []
    return [no.layer() for no in grupo.findLayers()
            if isinstance(no.layer(), QgsVectorLayer) and no.layer().isValid()]


def desfazer_grupo_novo(chave):
    """N4: o projeto novo chegou à conta. As camadas da pessoa saem do grupo para a
    raiz (o arquivo dela não é tocado) e o grupo some — como no fechar_projeto."""
    grupo = _grupo_novo(chave)
    if grupo is None:
        return
    raiz = QgsProject.instance().layerTreeRoot()
    for no in list(grupo.findLayers()):
        if no.layer() is not None:
            raiz.insertLayer(0, no.layer())
    pai = grupo.parent() or raiz
    pai.removeChildNode(grupo)


def projetos_abertos():
    return set(c.customProperty(PROP_PROJETO) for c in QgsProject.instance().mapLayers().values()
               if c.customProperty(PROP_PROJETO))


def camadas_vetoriais():
    """Camadas vetoriais abertas, na ordem da árvore de camadas."""
    saida = []
    for no in QgsProject.instance().layerTreeRoot().findLayers():
        camada = no.layer()
        if isinstance(camada, QgsVectorLayer) and camada.isValid():
            saida.append(camada)
    return saida


def contagem_da_camada(camada):
    """0.1.11 F5: (número de feições, "ponto" | "linha" | "area" | None) para o texto
    "Talhões 2027 · 4 áreas". Sem contagem conhecida -> (None, None)."""
    try:
        n = int(camada.featureCount())
    except (AttributeError, TypeError, ValueError):
        return None, None
    # O enum mudou de lugar (QgsWkbTypes no 3.x, Qgis.GeometryType no 4.x); o
    # valor é o mesmo em todos: 0 ponto, 1 linha, 2 área.
    tipo = camada.geometryType()
    tipo = getattr(tipo, "value", tipo)
    try:
        tipo = int(tipo)
    except (TypeError, ValueError):
        tipo = None
    return (n if n >= 0 else None), {0: "ponto", 1: "linha", 2: "area"}.get(tipo)


def chave_da_camada(camada):
    """Identidade local estável: a tabela do ForestMap, ou o id da camada no projeto."""
    projeto_id = camada.customProperty(PROP_PROJETO)
    tabela = camada.customProperty(PROP_TABELA)
    if projeto_id and tabela:
        return "fm:%s:%s" % (projeto_id, tabela)
    return "qgis:%s" % camada.id()


def nome_limpo(camada):
    nome = camada.name()
    if nome.endswith(" " + textos.SO_LEITURA):
        nome = nome[:-len(textos.SO_LEITURA) - 1]
    return nome


# ---- ler -----------------------------------------------------------------------------
def _tipo_texto(wkb):
    try:
        return QgsWkbTypes.displayString(QgsWkbTypes.flatType(wkb))
    except Exception:  # pragma: no cover  (API diferente numa versão futura)
        return None


def _valor_python(valor):
    if valor is None:
        return None
    if hasattr(valor, "isNull") and valor.isNull():
        return None
    if isinstance(valor, (bool, int, float, str)):
        return valor
    iso = enum(Qt, "DateFormat", "ISODate")
    if isinstance(valor, (QDate, QDateTime, QTime)):
        return valor.toString(iso)
    return str(valor)


def _tipo_campo(campo):
    nome = (campo.typeName() or "").lower()
    if "int" in nome:
        return "inteiro"
    if "real" in nome or "double" in nome or "decimal" in nome or "numeric" in nome:
        return "decimal"
    if "datetime" in nome or "timestamp" in nome:
        return "data_hora"
    if "date" in nome:
        return "data"
    if "bool" in nome:
        return "logico"
    return "texto"


def ler_camada(camada, chave, vinculada_a=None):
    """(InfoCamada, [Feicao]).

    `vinculada_a`: (fm_layer_id, tipo_geom_base) quando a camada é do
    ForestMap E vai para o mesmo projeto de onde veio; senão None (camada nova).
    """
    destino = QgsCoordinateReferenceSystem("EPSG:4674")
    transformacao = QgsCoordinateTransform(camada.crs(), destino, QgsProject.instance())
    campos = camada.fields()
    nomes = [campos.at(i).name() for i in range(campos.count())]
    tem_fm_id = "fm_id" in [n.lower() for n in nomes]
    feicoes = []
    tipo_camada = _tipo_texto(camada.wkbType())
    for feat in camada.getFeatures():
        attrs = dict((n, _valor_python(feat.attribute(n))) for n in nomes)
        g = feat.geometry()
        geom, veredito = None, None
        if g is None or g.isNull() or g.isEmpty():
            veredito = textos.GEOM_VAZIA
        else:
            g = QgsGeometry(g)
            g.transform(transformacao)
            if not g.isGeosValid():
                veredito = textos.GEOM_INVALIDA
            geom = json.loads(g.asJson())
        fm_id = attrs.get("fm_id") if tem_fm_id else None
        feicoes.append(Feicao(feat.id(), geom, attrs, fm_id=fm_id, fm_rev=attrs.get("fm_rev"),
                              veredito=veredito))
    if not tipo_camada and feicoes:
        tipo_camada = next((f.tipo_geom for f in feicoes if f.tipo_geom), None)
    fm_layer_id, tipo_base = vinculada_a if vinculada_a else (None, None)
    info = InfoCamada(chave, nome_limpo(camada), tipo_camada, srid=SRC_ENVIO, fm_layer_id=fm_layer_id,
                      tipo_geom_base=tipo_base, tem_coluna_fm_id=tem_fm_id,
                      protegida=bool(int(camada.customProperty(PROP_PROTEGIDA) or 0)),
                      campos=[(campos.at(i).name(), _tipo_campo(campos.at(i))) for i in range(campos.count())])
    return info, feicoes


def ler_base(caminho_base, tabela):
    """Feições da cópia-base, lidas e reprojetadas do mesmo jeito que a camada."""
    # S1: a cópia-base só serve para ler feições: abre SEM carregar a simbologia
    # dela (o arquivo não muda; só o QML dele não é aplicado).
    uri = "%s|layername=%s" % (caminho_base, tabela)
    try:
        opcoes = QgsVectorLayer.LayerOptions(False, False)   # loadDefaultStyle, readExtentFromXml
        camada = QgsVectorLayer(uri, "base", "ogr", opcoes)
    except (AttributeError, TypeError):  # pragma: no cover  (API muito antiga)
        camada = QgsVectorLayer(uri, "base", "ogr", False)
    if not camada.isValid():
        return None, None
    info, feicoes = ler_camada(camada, "base")
    return feicoes, info.tipo_geom
