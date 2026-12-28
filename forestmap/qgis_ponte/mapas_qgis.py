# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.11 M2/M3 — Mapas no QGIS: tarefa de segundo plano, rede, camadas raster.

- TarefaFuncao: roda uma função do núcleo numa QgsTask (não trava o QGIS); o
  resultado volta na linha principal (finished).
- TransferenciaQgis: baixa (em pedaços, direto para o arquivo) e envia partes
  pela rede do QGIS, DENTRO da tarefa (o gerenciador de rede do QGIS dá uma
  instância por linha de execução). Só url https do armazenamento do ForestMap.
- Camadas: grupo "Mapas" (só leitura) dentro do grupo do projeto, abaixo das
  camadas vetoriais; os rasters de arquivo local do grupo do projeto para enviar.
Só API que existe desde o QGIS 3.0 (QgsTask, QgsRasterLayer, QgsLayerTreeGroup).
"""
import os

from qgis.core import (QgsCoordinateReferenceSystem, QgsNetworkAccessManager, QgsProject, QgsRasterLayer,
                       QgsTask)
from qgis.PyQt.QtCore import QByteArray, QEventLoop, QTimer, QUrl
from qgis.PyQt.QtNetwork import QNetworkReply, QNetworkRequest

from ..nucleo import mapas, textos
from ..nucleo.cliente import ErroRede
from ..nucleo.transferencia import Cancelado
from .camadas import PROP_PROJETO, grupo_do_projeto
from .compat import enum, executar

PROP_MAPA_SHA = "forestmap/mapa_sha"
PROP_GRUPO_MAPAS = "forestmap/grupo_mapas"
SEM_DADOS_SEG = 60          # baixar/enviar parado por 60 s sem um byte = desiste (rede caiu)


# ---- tarefa de segundo plano -------------------------------------------------------------
class TarefaFuncao(QgsTask):
    """funcao(progresso, cancelado) roda fora da linha principal; ao_terminar(ok,
    resultado, erro) roda na principal. Nada de Qt de tela dentro da função."""

    def __init__(self, descricao, funcao, ao_terminar):
        QgsTask.__init__(self, descricao, enum(QgsTask, "Flag", "CanCancel"))
        self._funcao = funcao
        self._ao_terminar = ao_terminar
        self.resultado = None
        self.erro = None

    def run(self):
        try:
            self.resultado = self._funcao(self.setProgress, self.isCanceled)
            return True
        except Exception as erro:   # volta para a linha principal como resultado
            self.erro = erro
            return False

    def finished(self, ok):
        self._ao_terminar(bool(ok), self.resultado, self.erro)


# ---- rede (dentro da tarefa) -----------------------------------------------------------------
def _pedido(url):
    if not mapas.url_de_arquivo_permitida(url):
        raise ErroRede("endereço de arquivo recusado")
    req = QNetworkRequest(QUrl(url))
    try:
        req.setAttribute(enum(QNetworkRequest, "Attribute", "RedirectPolicyAttribute"),
                         enum(QNetworkRequest, "RedirectPolicy", "SameOriginRedirectPolicy"))
    except AttributeError:   # pragma: no cover
        pass
    return req


def _esperar(resposta, cancelado, ao_ler=None):
    """Espera a resposta com um relógio de inatividade e o cancelar da tarefa."""
    laco = QEventLoop()
    parado = QTimer()
    parado.setSingleShot(True)
    olho = QTimer()
    motivo = []

    def sem_dados():
        motivo.append("tempo")
        resposta.abort()

    def conferir_cancelar():
        if cancelado is not None and cancelado():
            motivo.append("cancelado")
            resposta.abort()

    def chegou():
        parado.start(SEM_DADOS_SEG * 1000)
        if ao_ler is not None:
            ao_ler()

    parado.timeout.connect(sem_dados)
    olho.timeout.connect(conferir_cancelar)
    resposta.finished.connect(laco.quit)
    resposta.readyRead.connect(chegou)
    if hasattr(resposta, "uploadProgress"):
        resposta.uploadProgress.connect(lambda *_: parado.start(SEM_DADOS_SEG * 1000))
    parado.start(SEM_DADOS_SEG * 1000)
    olho.start(500)
    if not resposta.isFinished():
        executar(laco)
    parado.stop()
    olho.stop()
    if "cancelado" in motivo:
        raise Cancelado()
    if "tempo" in motivo:
        raise ErroRede("tempo esgotado")
    codigo = resposta.attribute(enum(QNetworkRequest, "Attribute", "HttpStatusCodeAttribute"))
    if codigo is None or resposta.error() != enum(QNetworkReply, "NetworkError", "NoError"):
        raise ErroRede("falha de rede")
    return int(codigo)


class TransferenciaQgis(object):
    def baixar(self, url, destino, progresso=None, cancelado=None):
        gerente = QgsNetworkAccessManager.instance()
        resposta = gerente.get(_pedido(url))
        try:
            with open(destino, "wb") as f:
                def ler():
                    f.write(bytes(resposta.readAll()))

                def andou(recebido, tamanho):
                    if progresso is not None and tamanho and tamanho > 0:
                        progresso(100.0 * recebido / tamanho)

                resposta.downloadProgress.connect(andou)
                codigo = _esperar(resposta, cancelado, ler)
                ler()
            if codigo != 200:
                raise ErroRede("o armazenamento respondeu %d" % codigo)
        finally:
            resposta.deleteLater()

    def enviar_parte(self, url, dados):
        gerente = QgsNetworkAccessManager.instance()
        resposta = gerente.sendCustomRequest(_pedido(url), QByteArray(b"PUT"), QByteArray(dados))
        try:
            codigo = _esperar(resposta, None)
            if codigo != 200:
                raise ErroRede("o armazenamento respondeu %d" % codigo)
            etag = bytes(resposta.rawHeader(QByteArray(b"ETag"))).decode("latin-1")
            if not etag:
                raise ErroRede("parte sem ETag")
            return etag
        finally:
            resposta.deleteLater()


# ---- converter (dentro da tarefa) ------------------------------------------------------------
def guardar_pronto(parcial, destino):
    """O arquivo gravado vira o definitivo. Com um lado menor que o bloco (256), vai em faixas:
    o app até a 1.210 recusa bloco maior que a imagem."""
    from osgeo import gdal   # vem com o QGIS
    dados = gdal.OpenEx(parcial, gdal.OF_RASTER)
    largura, altura = dados.RasterXSize, dados.RasterYSize
    bloco_x, bloco_y = dados.GetRasterBand(1).GetBlockSize()
    if bloco_x > largura or bloco_y > altura:
        faixas = destino + ".faixas.tif"
        saida = None
        try:
            saida = gdal.Translate(faixas, dados, options=gdal.TranslateOptions(
                format="GTiff", creationOptions=["TILED=NO", "BLOCKYSIZE=%d" % min(16, altura),
                                                 "COMPRESS=DEFLATE", "INTERLEAVE=PIXEL"]))
            if saida is None:
                raise IOError("a imagem não foi gravada")
            saida = None   # fecha antes de renomear
            os.replace(faixas, destino)
        finally:
            saida = dados = None
            for resto in (faixas, parcial):
                if os.path.exists(resto):
                    os.remove(resto)
        return
    dados = None
    os.replace(parcial, destino)


def converter_para_geotiff(origem, destino, wkt):
    """A imagem -> GeoTIFF DEFLATE com o sistema de coordenadas [wkt] (o da camada)
    gravado dentro. [wkt] é texto: a tarefa nunca toca no objeto da camada."""
    from osgeo import gdal   # vem com o QGIS
    pasta = os.path.dirname(destino)
    if pasta and not os.path.isdir(pasta):
        os.makedirs(pasta)
    criacao = ["COMPRESS=DEFLATE", "TILED=YES", "BIGTIFF=IF_SAFER"]
    opcoes = gdal.TranslateOptions(format="GTiff", creationOptions=criacao, outputSRS=wkt)
    saida = gdal.Translate(destino + ".parcial.tif", origem, options=opcoes)
    if saida is None:
        raise ValueError("o GDAL não converteu a imagem")
    saida = None   # fecha o arquivo antes de renomear
    guardar_pronto(destino + ".parcial.tif", destino)
    return destino


# ---- o sistema de coordenadas do que sobe (linha principal) -----------------------------------
def wkt_da_camada(camada):
    """O sistema da camada em WKT, ou "" se ela não tem."""
    crs = camada.crs()
    return crs.toWkt() if crs.isValid() else ""


def _sistema_dentro_do_tiff(caminho):
    """O GeoTIFF tem o sistema DENTRO do arquivo? O que está ao lado (.aux.xml) não sobe."""
    from osgeo import gdal   # vem com o QGIS
    try:
        dados = gdal.OpenEx(caminho, gdal.OF_RASTER, allowed_drivers=["GTiff"],
                            open_options=["GEOREF_SOURCES=INTERNAL"])
        return bool(dados is not None and dados.GetProjection())
    except RuntimeError:     # o GDAL no modo de exceções
        return False


def sistema_do_envio(camada, caminho):
    """(decisão de mapas.decidir_sistema, wkt da camada)."""
    dentro = mapas.tipo_do_envio(caminho) == "geotiff" and not mapas.precisa_converter(caminho) \
        and _sistema_dentro_do_tiff(caminho)
    wkt = wkt_da_camada(camada)
    return mapas.decidir_sistema(caminho, dentro, wkt), wkt


# ---- camadas -----------------------------------------------------------------------------------
def _grupo_mapas(grupo_projeto, criar):
    for filho in grupo_projeto.children():
        if hasattr(filho, "findLayers") and filho.customProperty(PROP_GRUPO_MAPAS):
            return filho
    if not criar:
        return None
    novo = grupo_projeto.addGroup(textos.GRUPO_MAPAS)      # no fim = abaixo das vetoriais
    novo.setCustomProperty(PROP_GRUPO_MAPAS, 1)
    return novo


def _mapas_abertos(projeto_id):
    """{sha: camada} do grupo "Mapas" do projeto."""
    grupo = grupo_do_projeto(projeto_id)
    sub = _grupo_mapas(grupo, False) if grupo is not None else None
    if sub is None:
        return {}
    return dict((no.layer().customProperty(PROP_MAPA_SHA), no.layer()) for no in sub.findLayers()
                if no.layer() is not None)


def shas_dos_mapas_abertos(projeto_id):
    return set(_mapas_abertos(projeto_id))


def leitor_permitido(caminho):
    """O leitor que o GDAL escolheria (pelo conteúdo, sem abrir) é de imagem ou PDF?
    Nenhum leitor = True: o QGIS não abre e o painel avisa como antes."""
    from osgeo import gdal   # vem com o QGIS
    leitor = gdal.IdentifyDriver(caminho)
    return leitor is None or leitor.ShortName in mapas.LEITORES_PERMITIDOS


def _aplicar_sistema(camada, caminho):
    """0.1.18: o primeiro sistema VÁLIDO dos que acompanham a imagem. Nenhum = fica como
    o GDAL abriu; nada é adivinhado."""
    for wkt in mapas.sistemas_para_aplicar(caminho, camada.crs().isValid()):
        crs = QgsCoordinateReferenceSystem()
        if crs.createFromWkt(wkt) and crs.isValid():
            camada.setCrs(crs)
            return


def adicionar_mapa(projeto_id, nome, caminho, sha):
    """Põe o mapa no grupo "Mapas" do projeto, só leitura. Devolve a camada, ou None se
    o QGIS não abriu."""
    grupo = grupo_do_projeto(projeto_id)
    if grupo is None:
        return None
    aberta = _mapas_abertos(projeto_id).get(sha)
    if aberta is not None:
        return aberta
    opcoes = QgsRasterLayer.LayerOptions()
    if hasattr(opcoes, "skipCrsValidation"):      # sem sistema: nem pergunta, nem o padrão do QGIS
        opcoes.skipCrsValidation = True
    camada = QgsRasterLayer(caminho, "%s %s" % (nome, textos.SO_LEITURA), "gdal", opcoes)
    if not camada.isValid():
        return None
    _aplicar_sistema(camada, caminho)
    camada.setCustomProperty(PROP_PROJETO, projeto_id)
    camada.setCustomProperty(PROP_MAPA_SHA, sha)
    if hasattr(camada, "setReadOnly"):
        camada.setReadOnly(True)
    QgsProject.instance().addMapLayer(camada, False)
    _grupo_mapas(grupo, True).addLayer(camada)
    return camada
