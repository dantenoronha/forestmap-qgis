# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.19 — O retrato de uma camada de imagem aberta no QGIS (só na linha principal).

Daqui sai só texto e número: nucleo/imagens.py decide e gerar_imagem.py gera, sem
tocar na camada. Nada aqui baixa a imagem.
"""
import hashlib
import math
import os

from qgis.core import (QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsMapLayer, QgsProject,
                       QgsRasterLayer, QgsRasterPipe, QgsRectangle, QgsUnitTypes)
from qgis.PyQt.QtXml import QDomDocument

from ..nucleo import imagens, mapas
from . import camadas as ponte
from .compat import enum
from .mapas_qgis import PROP_MAPA_SHA

_MAX_XML = 64 * 1024
_AMOSTRA = 40000           # pixels lidos para saber a faixa de valores


# ---- o que a lista, o arrasto e o clique direito precisam (rápido) --------------------------------
def _texto_do_servico(camada, fonte):
    """O XML de serviço do GDAL (arquivo local ou o próprio texto da fonte)."""
    if camada.providerType() != "gdal":
        return ""
    if fonte.lstrip().startswith("<"):
        return fonte[:_MAX_XML]
    caminho = mapas.caminho_da_fonte(fonte)
    if imagens.extensao_local(caminho) not in (".xml", ".wms", ".vrt") or not os.path.isfile(caminho):
        return ""
    with open(caminho, "rb") as f:
        return f.read(_MAX_XML).decode("utf-8", "replace")


def _projeto_do_grupo(camada):
    """O projeto do ForestMap (ou "novo:<chave>") do grupo em que a camada está, ou None."""
    no = QgsProject.instance().layerTreeRoot().findLayer(camada.id())
    grupo = no.parent() if no is not None else None
    while grupo is not None:
        if grupo.customProperty(ponte.PROP_PROJETO):
            return grupo.customProperty(ponte.PROP_PROJETO)
        if grupo.customProperty(ponte.PROP_NOVO_CHAVE):
            return "novo:" + grupo.customProperty(ponte.PROP_NOVO_CHAVE)
        grupo = grupo.parent()
    return None


def ler_info(camada, alvo=None):
    """O que imagens.aceita precisa. [alvo] = o projeto de destino (None no arrasto e no
    clique direito: a camada pode ir para qualquer um)."""
    if camada is None or not isinstance(camada, QgsRasterLayer):
        return {"raster": False, "valida": False}
    fonte = camada.source()
    caminho = mapas.caminho_da_fonte(fonte)
    grupo = _projeto_do_grupo(camada)
    return {
        "raster": True, "valida": camada.isValid(), "provedor": camada.providerType(), "fonte": fonte,
        "dominios": imagens.dominios_da_fonte(fonte, _texto_do_servico(camada, fonte)),
        "ee": bool(camada.customProperty("ee-layer")),
        "veio_do_app": bool(camada.customProperty(PROP_MAPA_SHA)),
        "caminho": caminho, "existe": os.path.isfile(caminho),
        "no_grupo": bool(alvo) and grupo == alvo,
        "outro_projeto": bool(alvo) and bool(grupo) and grupo != alvo}


def rasters_para_enviar(alvo):
    """[(camada, info)] de todas as imagens abertas que podem ir (QGI-A1)."""
    saida = []
    for no in QgsProject.instance().layerTreeRoot().findLayers():
        camada = no.layer()
        info = ler_info(camada, alvo)
        if info["raster"] and imagens.aceita(info)[0]:
            saida.append((camada, info))
    return saida


# ---- extensão, detalhe e sistema -----------------------------------------------------------------------
def _transformar(caixa, de, para):
    if de == para:
        return QgsRectangle(caixa)
    return QgsCoordinateTransform(de, para, QgsProject.instance()).transformBoundingBox(caixa)


def _tupla(caixa):
    return (caixa.xMinimum(), caixa.yMinimum(), caixa.xMaximum(), caixa.yMaximum())


def extensao_em_graus(camada):
    """[oeste, sul, leste, norte], ou None se não dá para saber."""
    if not camada.crs().isValid() or camada.extent().isEmpty():
        return None
    try:
        return _tupla(_transformar(camada.extent(), camada.crs(), QgsCoordinateReferenceSystem("EPSG:4326")))
    except Exception:       # extensão fora do que o sistema alcança
        return None


def metros_por_unidade(crs, lat):
    """Quantos metros no chão vale uma unidade do sistema, (em x, em y)."""
    cos = max(0.05, math.cos(math.radians(lat)))
    if crs.isGeographic():
        return 111320.0 * cos, 110574.0
    if crs.authid() in ("EPSG:3857", "EPSG:900913", "EPSG:3785"):
        return cos, cos
    fator = QgsUnitTypes.fromUnitToUnitFactor(crs.mapUnits(), enum(QgsUnitTypes, "DistanceUnit", "DistanceMeters"))
    return fator, fator


def metros_do_pixel(camada):
    """O lado do pixel no chão, em metros (o maior dos dois)."""
    mx, my = metros_por_unidade(camada.crs(), _centro_em_graus(camada.extent(), camada.crs())[1])
    return max(camada.rasterUnitsPerPixelX() * mx, camada.rasterUnitsPerPixelY() * my)


def _centro_em_graus(caixa, crs):
    p = _transformar(caixa, crs, QgsCoordinateReferenceSystem("EPSG:4326")).center()
    return p.x(), p.y()


def sistema_de_saida(camada):
    """O sistema em que a imagem vai: o dela, se o app aceita; senão UTM do centro."""
    crs = camada.crs()
    if not crs.isValid() or imagens.sistema_aceito_pelo_app(crs.authid()):
        return crs.authid()
    return imagens.utm_do_centro(*_centro_em_graus(camada.extent(), crs))


def area_online(camada, tela, area):
    """A área pedida, no sistema da camada: {caixa, largura_m, altura_m, da_tela} ou None
    (a tela não mostra a imagem). [tela] = o mapa do QGIS (iface.mapCanvas())."""
    crs = camada.crs()
    extensao = imagens.cobre_o_mundo(extensao_em_graus(camada))
    limite = None if extensao else _tupla(camada.extent())
    ajustes = tela.mapSettings()
    try:
        vista = _transformar(ajustes.visibleExtent(), ajustes.destinationCrs(), crs)
    except Exception:       # a tela está fora do alcance do sistema da camada
        return None
    if not vista.isFinite():
        return None
    caixa = limite if area == imagens.INTEIRA and limite else imagens.recortar(_tupla(vista), limite)
    if caixa is None:
        return None
    lat = _centro_em_graus(QgsRectangle(*caixa), crs)[1]
    mx, my = metros_por_unidade(crs, lat)
    da_tela = vista.width() * mx / max(1, ajustes.outputSize().width())
    return {"caixa": caixa, "largura_m": (caixa[2] - caixa[0]) * mx, "altura_m": (caixa[3] - caixa[1]) * my,
            "da_tela": da_tela, "metros": (mx, my)}


# ---- o arquivo por dentro ---------------------------------------------------------------------------------
def fonte_do_gdal(camada):
    """O texto com que o GDAL abre a mesma fonte ("arquivo.tif|option:..." -> "arquivo.tif")."""
    return mapas.caminho_da_fonte(camada.source())


def _nome_do_tipo(tipo):
    """O tipo da banda no QGIS com o nome do GDAL."""
    from qgis.core import Qgis
    for nome in ("Byte", "UInt16", "Int16", "UInt32", "Int32", "Float32", "Float64"):
        if tipo == enum(Qgis, "DataType", nome):
            return nome
    return "outro"


def ler_retrato(camada, especie=imagens.ARQUIVO):
    """O que imagens.app_mostra_igual e imagens.tem_valores precisam."""
    desenho = camada.renderer()
    nome = desenho.type() if desenho is not None else ""
    estilo = {"multibandcolor": imagens.COLORIDA, "singlebandgray": imagens.CINZA}.get(nome, imagens.OUTRO_ESTILO)
    dados = camada.dataProvider()
    retrato = {"bandas": camada.bandCount(), "estilo": estilo, "paleta": nome == "paletted",
               "bandas_do_estilo": tuple(b for b in (desenho.usesBands() if desenho is not None else []) if b > 0),
               "tipos": [_nome_do_tipo(dados.sourceDataType(b)) for b in range(1, camada.bandCount() + 1)],
               "geotiff": False}
    if estilo == imagens.COLORIDA:       # a ordem vermelho, verde, azul (usesBands não garante)
        retrato["bandas_do_estilo"] = (desenho.redBand(), desenho.greenBand(), desenho.blueBand())
    elif estilo == imagens.CINZA:
        retrato["bandas_do_estilo"] = (desenho.grayBand() if hasattr(desenho, "grayBand") else 1,)
    if especie != imagens.ARQUIVO:      # na internet ou em banco: nada além do que o QGIS já leu
        return retrato
    from osgeo import gdal       # vem com o QGIS
    try:
        dados = gdal.OpenEx(fonte_do_gdal(camada), gdal.OF_RASTER)
    except RuntimeError:
        dados = None
    if dados is None:
        return retrato
    bandas = [dados.GetRasterBand(i) for i in range(1, dados.RasterCount + 1)]
    estrutura = dados.GetMetadata("IMAGE_STRUCTURE") or {}
    retrato.update({
        "bandas": len(bandas), "tipos": [gdal.GetDataTypeName(b.DataType) for b in bandas],
        "nbits": (bandas[0].GetMetadataItem("NBITS", "IMAGE_STRUCTURE") if bandas else None) or 8,
        "geotiff": dados.GetDriver().ShortName in ("GTiff", "COG"),
        "compressao": estrutura.get("COMPRESSION", ""),
        "planos_separados": len(bandas) > 1 and estrutura.get("INTERLEAVE") == "BAND",
        "outras_cores": any(gdal.GCI_CyanBand <= b.GetColorInterpretation() <= gdal.GCI_YCbCr_CrBand
                            for b in bandas) and "YCBCR" not in estrutura.get("COMPRESSION", "").upper(),
        "paleta": bool(bandas and bandas[0].GetColorTable() is not None) or nome == "paletted",
        "largura": dados.RasterXSize, "altura": dados.RasterYSize})
    return retrato


def faixa_de_valores(camada):
    """(mínimo, máximo) de uma amostra da banda 1, ou None."""
    from osgeo import gdal
    try:
        dados = gdal.OpenEx(fonte_do_gdal(camada), gdal.OF_RASTER)
        banda = dados.GetRasterBand(1)
        passo = max(1.0, math.sqrt(dados.RasterXSize * dados.RasterYSize / float(_AMOSTRA)))
        reduzida = gdal.Translate("", dados, format="MEM", width=max(1, int(dados.RasterXSize / passo)),
                                  height=max(1, int(dados.RasterYSize / passo)), bandList=[1])
        menor, maior = reduzida.GetRasterBand(1).ComputeRasterMinMax(False)
        escala, soma = banda.GetScale() or 1.0, banda.GetOffset() or 0.0
        pontas = sorted((menor * escala + soma, maior * escala + soma))
        return (pontas[0], pontas[1]) if all(math.isfinite(v) for v in pontas) else None
    except Exception:       # tudo sem dado, ou o GDAL não leu: sem faixa, a pessoa escolhe
        return None


def marca_do_estilo(camada):
    """Muda quando a pessoa muda as cores da camada."""
    doc = QDomDocument("qgis")
    simbolos = enum(QgsMapLayer, "StyleCategory", "Symbology") if hasattr(QgsMapLayer, "StyleCategory") else None
    if simbolos is not None:
        from qgis.core import QgsReadWriteContext
        camada.exportNamedStyle(doc, QgsReadWriteContext(), simbolos)
    else:  # pragma: no cover  (QGIS 3.0 a 3.8)
        camada.exportNamedStyle(doc)
    return hashlib.sha256(doc.toString().encode("utf-8")).hexdigest()[:16]


# ---- a cópia que a tarefa recebe (QGI-B4) ----------------------------------------------------------------------
def copia_para_a_tarefa(camada):
    """O caminho de desenho da camada, copiado aqui na linha principal. Com o sistema de
    saída já dentro, se for outro."""
    from qgis.core import QgsRasterProjector
    canos = QgsRasterPipe()
    for parte in (camada.dataProvider(), camada.renderer(), camada.brightnessFilter(),
                  camada.hueSaturationFilter()):
        if parte is not None:
            canos.set(parte.clone())
    saida = sistema_de_saida(camada)
    caixa, largura, altura = camada.extent(), camada.width(), camada.height()
    if saida != camada.crs().authid():
        destino = QgsCoordinateReferenceSystem(saida)
        projetor = QgsRasterProjector()
        projetor.setCrs(camada.crs(), destino, QgsProject.instance().transformContext())
        nova = _transformar(caixa, camada.crs(), destino)
        # o mesmo número de pixels na diagonal: nem perde detalhe nem incha
        passo = math.hypot(nova.width(), nova.height()) / max(1.0, math.hypot(largura, altura))
        caixa, largura, altura = nova, max(1, int(round(nova.width() / passo))), max(1, int(round(
            nova.height() / passo)))
        canos.insert(2, projetor)
    return {"canos": canos, "caixa": _tupla(caixa), "largura": largura, "altura": altura,
            "wkt": QgsCoordinateReferenceSystem(saida).toWkt() if saida else camada.crs().toWkt()}
