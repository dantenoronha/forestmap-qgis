# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.19 — Gera o GeoTIFF que o celular abre (roda DENTRO da tarefa, fora da tela).

- pintar: o que a pessoa vê no QGIS (cores do estilo), em RGB + transparência, 8 bits;
- baixar_online: a imagem de um serviço, pedaço por pedaço, com a resposta de cada um
  conferida (o gravador do QGIS deixa em branco o pedaço que falhou, sem avisar);
- gravar_relevo: uma banda de altitude, com os VALORES, nunca com as cores.
Recebe só cópia ou texto; nunca a camada.
"""
import math
import os
from html import escape

from qgis.core import QgsNetworkAccessManager, QgsRasterBlockFeedback, QgsRectangle
from qgis.PyQt.QtCore import QEventLoop, QTimer, QUrl
from qgis.PyQt.QtGui import QImage
from qgis.PyQt.QtNetwork import QNetworkRequest

from ..nucleo import imagens
from ..nucleo.transferencia import Cancelado
from .compat import enum, executar
from .mapas_qgis import guardar_pronto

BLOCO = 1024
JUNTOS = 4                  # pedidos ao mesmo tempo: poucos, para o serviço não barrar
TENTATIVAS = 3
SEM_RESPOSTA_SEG = 60
TETO_DOS_PEDACOS = 85.0     # o resto do andamento é juntar e recortar


class PedacoFalhou(Exception):
    """Um pedaço da imagem não veio: nada é enviado."""


class LinkVencido(PedacoFalhou):
    """O endereço temporário do Earth Engine não vale mais."""


class NaoPareceAltitude(ValueError):
    """Tudo fora de -1.000 a 20.000 m."""


def _gdal():
    from osgeo import gdal, osr       # vem com o QGIS
    return gdal, osr


def _criar_colorida(destino, largura, altura, caixa, wkt):
    gdal, _osr = _gdal()
    pasta = os.path.dirname(destino)
    if pasta and not os.path.isdir(pasta):
        os.makedirs(pasta)
    saida = gdal.GetDriverByName("GTiff").Create(
        destino, largura, altura, 4, gdal.GDT_Byte,
        ["PHOTOMETRIC=RGB", "ALPHA=YES", "INTERLEAVE=PIXEL", "TILED=YES", "COMPRESS=DEFLATE", "BIGTIFF=IF_SAFER"])
    if saida is None:
        raise ValueError("o arquivo não foi criado")
    saida.SetProjection(wkt)
    saida.SetGeoTransform([caixa[0], (caixa[2] - caixa[0]) / largura, 0,
                           caixa[3], 0, -(caixa[3] - caixa[1]) / altura])
    return saida


def _rgba(imagem):
    """(bytes, bytes por linha) da QImage em R, G, B, A sem multiplicar pela transparência."""
    imagem = imagem.convertToFormat(enum(QImage, "Format", "Format_RGBA8888"))
    dados = imagem.constBits()
    tamanho = imagem.sizeInBytes() if hasattr(imagem, "sizeInBytes") else imagem.byteCount()
    dados.setsize(tamanho)
    return bytes(dados), imagem.bytesPerLine()


def _escrever(saida, x, y, imagem):
    dados, linha = _rgba(imagem)
    erro = saida.WriteRaster(x, y, imagem.width(), imagem.height(), dados, imagem.width(), imagem.height(),
                             buf_pixel_space=4, buf_line_space=linha, buf_band_space=1, band_list=[1, 2, 3, 4])
    if erro:
        raise IOError("a imagem não foi gravada")


def _guardar(saida):
    """O que falta ir para o disco. Quem chama solta o arquivo em seguida (no Windows não dá
    para renomear nem apagar um arquivo aberto)."""
    gdal, _osr = _gdal()
    gdal.ErrorReset()
    saida.FlushCache()
    if gdal.GetLastErrorType() >= gdal.CE_Failure:
        raise IOError("a imagem não foi gravada")


def _limpar(caminho):
    for resto in (caminho, caminho + ".aux.xml"):
        try:
            os.remove(resto)
        except OSError:
            pass


# ---- o que a pessoa vê (QGI-B1, B2, B3) --------------------------------------------------------------------
def pintar(copia, destino, progresso, cancelado):
    """[copia] = ler_imagem.copia_para_a_tarefa. Bloco que não veio = não envia."""
    gdal, _osr = _gdal()
    caixa, largura, altura = copia["caixa"], copia["largura"], copia["altura"]
    ultimo = copia["canos"].last()
    parcial = destino + ".parcial.tif"
    px, py = (caixa[2] - caixa[0]) / largura, (caixa[3] - caixa[1]) / altura
    saida = _criar_colorida(parcial, largura, altura, caixa, copia["wkt"])
    try:
        total = int(math.ceil(largura / float(BLOCO))) * int(math.ceil(altura / float(BLOCO)))
        feitos = 0
        for y in range(0, altura, BLOCO):
            for x in range(0, largura, BLOCO):
                if cancelado():
                    raise Cancelado()
                w, h = min(BLOCO, largura - x), min(BLOCO, altura - y)
                area = QgsRectangle(caixa[0] + x * px, caixa[3] - (y + h) * py,
                                    caixa[0] + (x + w) * px, caixa[3] - y * py)
                gdal.ErrorReset()
                aviso = QgsRasterBlockFeedback()
                bloco = ultimo.block(1, area, w, h, aviso)
                if bloco is None or not bloco.isValid() or aviso.errors() \
                        or gdal.GetLastErrorType() >= gdal.CE_Failure:
                    raise PedacoFalhou("bloco")
                _escrever(saida, x, y, bloco.image())
                feitos += 1
                progresso(100.0 * feitos / total)
        _guardar(saida)
        saida = None
        guardar_pronto(parcial, destino)
        return destino
    finally:
        saida = None
        _limpar(parcial)


# ---- a imagem online (QGI-C) --------------------------------------------------------------------------------
def _pedido(endereco, cabecalhos, autenticacao):
    pedido = QNetworkRequest(QUrl(endereco))
    try:
        pedido.setAttribute(enum(QNetworkRequest, "Attribute", "RedirectPolicyAttribute"),
                            enum(QNetworkRequest, "RedirectPolicy", "NoLessSafeRedirectPolicy"))
    except AttributeError:   # pragma: no cover
        pass
    for nome, valor in (cabecalhos or {}).items():
        pedido.setRawHeader(nome.encode("latin-1", "replace"), valor.encode("latin-1", "replace"))
    if autenticacao:
        from qgis.core import QgsApplication
        QgsApplication.authManager().updateNetworkRequest(pedido, autenticacao)
    return pedido


def _baixar_juntos(enderecos, cabecalhos, autenticacao, cancelado):
    """[(codigo ou None, bytes)] na ordem pedida; espera todos."""
    gerente = QgsNetworkAccessManager.instance()
    respostas = [gerente.get(_pedido(e, cabecalhos, autenticacao)) for e in enderecos]
    laco, relogio, olho = QEventLoop(), QTimer(), QTimer()
    relogio.setSingleShot(True)
    parou = []

    def conferir():
        if cancelado():
            parou.append(True)
        if parou or all(r.isFinished() for r in respostas):
            laco.quit()

    relogio.timeout.connect(laco.quit)
    olho.timeout.connect(conferir)
    for r in respostas:
        r.finished.connect(conferir)
    relogio.start(SEM_RESPOSTA_SEG * 1000)
    olho.start(250)
    if not all(r.isFinished() for r in respostas):
        executar(laco)
    relogio.stop()
    olho.stop()
    saida = []
    for r in respostas:
        if r.isFinished():
            codigo = r.attribute(enum(QNetworkRequest, "Attribute", "HttpStatusCodeAttribute"))
            saida.append((int(codigo) if codigo is not None else None, bytes(r.readAll())))
        else:
            r.abort()
            saida.append((None, b""))
        r.deleteLater()
    if parou:
        raise Cancelado()
    return saida


def _esperar(segundos, cancelado):
    laco, relogio = QEventLoop(), QTimer()
    relogio.setSingleShot(True)
    relogio.timeout.connect(laco.quit)
    relogio.start(int(segundos * 1000))
    executar(laco)
    if cancelado():
        raise Cancelado()


def _trazer(enderecos, online, cancelado):
    """As imagens (QImage) dos [enderecos], todas conferidas; senão levanta."""
    prontas, faltam = {}, list(range(len(enderecos)))
    for tentativa in range(TENTATIVAS):
        if tentativa:
            _esperar(2 ** tentativa, cancelado)
        de_novo = []
        respostas = _baixar_juntos([enderecos[i] for i in faltam], online.get("cabecalhos"),
                                   online.get("autenticacao"), cancelado)
        for i, (codigo, dados) in zip(faltam, respostas):
            juizo = imagens.julgar_pedaco(codigo, dados[:16], online.get("ee"))
            if juizo == imagens.PEDACO_VENCIDO:
                raise LinkVencido("HTTP %s" % codigo)
            if juizo == imagens.PEDACO_RUIM:
                raise PedacoFalhou("HTTP %s, %d bytes" % (codigo, len(dados)))
            if juizo == imagens.PEDACO_DE_NOVO:
                de_novo.append(i)
                continue
            imagem = QImage.fromData(dados)
            if imagem.isNull():
                raise PedacoFalhou("imagem ilegível")
            prontas[i] = imagem
        faltam = de_novo
        if not faltam:
            return [prontas[i] for i in range(len(enderecos))]
    raise PedacoFalhou("sem resposta")


def _baixar_grade(lista, online, parcial, largura, altura, caixa, progresso, cancelado):
    """[lista] = [(x, y, endereço, w, h)] em pixels da grade. Escreve tudo em [parcial]."""
    from qgis.PyQt.QtCore import Qt
    saida = _criar_colorida(parcial, largura, altura, caixa, online["wkt"])
    try:
        for i in range(0, len(lista), JUNTOS):
            grupo = lista[i:i + JUNTOS]
            for (x, y, _e, w, h), imagem in zip(grupo, _trazer([g[2] for g in grupo], online, cancelado)):
                if imagem.width() != w or imagem.height() != h:       # quadradinho de 512 px (retina)
                    imagem = imagem.scaled(w, h, enum(Qt, "AspectRatioMode", "IgnoreAspectRatio"),
                                           enum(Qt, "TransformationMode", "SmoothTransformation"))
                _escrever(saida, x, y, imagem)
            progresso(TETO_DOS_PEDACOS * min(len(lista), i + JUNTOS) / len(lista))
        _guardar(saida)
    finally:
        saida = None                # também quando falha: senão o arquivo fica preso


def baixar_online(online, destino, progresso, cancelado):
    """[online]: servico, parametros, caixa (no sistema da camada), largura, altura, epsg, wkt,
    eixo_trocado, ee, cabecalhos, autenticacao, wkt_final (None = o mesmo)."""
    parcial, final = destino + ".pedacos.tif", destino + ".parcial.tif"
    gdal, _osr = _gdal()
    caixa, largura, altura = online["caixa"], online["largura"], online["altura"]
    try:
        if online["servico"] == imagens.SERVICO_XYZ:
            grade = _grade_xyz(online)
            _baixar_grade(grade["lista"], online, parcial, grade["largura"], grade["altura"],
                          grade["caixa"], progresso, cancelado)
        else:
            lista = _grade_de_area(online, online.get("versao") or "1.3.0")
            try:
                _baixar_grade(lista, online, parcial, largura, altura, caixa, progresso, cancelado)
            except LinkVencido:
                raise
            except PedacoFalhou:
                if online["servico"] != imagens.SERVICO_WMS:
                    raise
                # servidor que só fala a versão antiga
                _baixar_grade(_grade_de_area(online, "1.1.1"), online, parcial, largura, altura, caixa,
                              progresso, cancelado)
        igual = online["servico"] != imagens.SERVICO_XYZ and not online.get("wkt_final")
        if igual:
            guardar_pronto(parcial, destino)
            return destino
        opcoes = dict(format="GTiff", resampleAlg="average" if online["servico"] == imagens.SERVICO_XYZ
                      else "bilinear", multithread=False,
                      creationOptions=["TILED=YES", "COMPRESS=DEFLATE", "BIGTIFF=IF_SAFER"],
                      callback=_andar(progresso, cancelado, TETO_DOS_PEDACOS, 100.0 - TETO_DOS_PEDACOS))
        if online.get("wkt_final"):
            opcoes["dstSRS"] = online["wkt_final"]
        else:
            opcoes.update(outputBounds=caixa, width=largura, height=altura)
        gdal.ErrorReset()
        saida = gdal.Warp(final, parcial, options=gdal.WarpOptions(**opcoes))
        if cancelado():
            raise Cancelado()
        if saida is None or gdal.GetLastErrorType() >= gdal.CE_Failure:
            raise IOError("a imagem não foi gravada")
        saida = None
        guardar_pronto(final, destino)
        return destino
    finally:
        saida = None
        _limpar(parcial)
        _limpar(final)


def _andar(progresso, cancelado, base, parte):
    def andou(fracao, _texto, _dados):
        progresso(base + parte * fracao)
        return 0 if cancelado() else 1
    return andou


def _grade_xyz(online):
    p, caixa = online["parametros"], online["caixa"]
    detalhe = min((caixa[2] - caixa[0]) / online["largura"], (caixa[3] - caixa[1]) / online["altura"])
    z = imagens.zoom_para(detalhe, _inteiro(p.get("zmin"), 0), _inteiro(p.get("zmax"), 18))
    x0, y0, x1, y1 = imagens.quadradinhos(caixa, z)
    lado, t = imagens.LADO, 2 * imagens.RAIO / 2 ** z
    lista = [((x - x0) * lado, (y - y0) * lado, imagens.endereco_xyz(p["url"], x, y, z), lado, lado)
             for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)]
    return {"lista": lista, "largura": (x1 - x0 + 1) * lado, "altura": (y1 - y0 + 1) * lado,
            "caixa": (-imagens.RAIO + x0 * t, imagens.RAIO - (y1 + 1) * t,
                      -imagens.RAIO + (x1 + 1) * t, imagens.RAIO - y0 * t)}


def _grade_de_area(online, versao):
    caixa, largura, altura, lado = online["caixa"], online["largura"], online["altura"], imagens.LADO_WMS
    px, py = (caixa[2] - caixa[0]) / largura, (caixa[3] - caixa[1]) / altura
    lista = []
    for y in range(0, altura, lado):
        for x in range(0, largura, lado):
            w, h = min(lado, largura - x), min(lado, altura - y)
            area = (caixa[0] + x * px, caixa[3] - (y + h) * py, caixa[0] + (x + w) * px, caixa[3] - y * py)
            if online["servico"] == imagens.SERVICO_WMS:
                endereco = imagens.endereco_wms(online["parametros"], area, w, h, online["epsg"],
                                                online.get("eixo_trocado"), versao)
            else:
                endereco = imagens.endereco_arcgis(online["parametros"], area, w, h, online["epsg"].split(":")[-1])
            lista.append((x, y, endereco, w, h))
    return lista


def _inteiro(texto, padrao):
    try:
        return int(texto)
    except (TypeError, ValueError):
        return padrao


# ---- o relevo (QGI-R3, R4) ---------------------------------------------------------------------------------------
def _valores_em_metros(fonte):
    """Um arquivo virtual (na memória) com a banda 1 em Float32: escala e deslocamento já
    aplicados e o "sem dado" = -9999. -> (caminho, dados abertos)."""
    gdal, _osr = _gdal()
    dados = gdal.OpenEx(fonte, gdal.OF_RASTER)
    if dados is None:
        raise ValueError("o arquivo não abriu")
    banda = dados.GetRasterBand(1)
    escala, soma, vazio = banda.GetScale(), banda.GetOffset(), banda.GetNoDataValue()
    w, h = dados.RasterXSize, dados.RasterYSize
    corpo = ["<SourceFilename relativeToVRT=\"0\">%s</SourceFilename><SourceBand>1</SourceBand>" % escape(fonte),
             "<SrcRect xOff=\"0\" yOff=\"0\" xSize=\"%d\" ySize=\"%d\"/><DstRect xOff=\"0\" yOff=\"0\" "
             "xSize=\"%d\" ySize=\"%d\"/>" % (w, h, w, h)]
    if vazio is None and banda.GetMaskFlags() & gdal.GMF_PER_DATASET:
        corpo.append("<UseMaskBand>true</UseMaskBand>")
    corpo.append("<ScaleOffset>%r</ScaleOffset><ScaleRatio>%r</ScaleRatio>" % (
        float(soma or 0.0), float(1.0 if escala is None else escala)))
    if vazio is not None:
        corpo.append("<NODATA>%s</NODATA>" % ("nan" if vazio != vazio else repr(vazio)))
    afim = dados.GetGeoTransform()
    texto = ("<VRTDataset rasterXSize=\"%d\" rasterYSize=\"%d\"><SRS>%s</SRS><GeoTransform>%s</GeoTransform>"
             "<VRTRasterBand dataType=\"Float32\" band=\"1\"><NoDataValue>-9999</NoDataValue><ComplexSource>%s"
             "</ComplexSource></VRTRasterBand></VRTDataset>" % (
                 w, h, escape(dados.GetProjection() or ""), ",".join(repr(v) for v in afim), "".join(corpo)))
    caminho = "/vsimem/forestmap_relevo_%d.vrt" % id(dados)
    gdal.FileFromMemBuffer(caminho, texto.encode("utf-8"))
    return caminho, dados


def gravar_relevo(relevo, destino, progresso, cancelado):
    """[relevo]: fonte (texto do GDAL), wkt (o sistema da camada), epsg_final (ou None = o mesmo)."""
    gdal, _osr = _gdal()
    parcial = destino + ".parcial.tif"
    pasta = os.path.dirname(destino)
    if pasta and not os.path.isdir(pasta):
        os.makedirs(pasta)
    virtual, dados = _valores_em_metros(relevo["fonte"])
    try:
        criacao = ["TILED=YES", "COMPRESS=DEFLATE", "BIGTIFF=IF_SAFER"]
        largura, altura = dados.RasterXSize, dados.RasterYSize
        comum = dict(format="GTiff", srcSRS=relevo["wkt"], srcNodata=imagens.SEM_DADO, dstNodata=imagens.SEM_DADO,
                     outputType=gdal.GDT_Float32, creationOptions=criacao, multithread=False,
                     errorThreshold=0.05, callback=_andar(progresso, cancelado, 0.0, 95.0))
        gdal.ErrorReset()
        if relevo.get("epsg_final"):
            previa = gdal.Warp("", virtual, options=gdal.WarpOptions(
                format="VRT", srcSRS=relevo["wkt"], dstSRS=relevo["epsg_final"]))
            fator = imagens.reducao_do_relevo(previa.RasterXSize, previa.RasterYSize)
            passo = previa.GetGeoTransform()[1] * fator
            previa = None
            saida = gdal.Warp(parcial, virtual, options=gdal.WarpOptions(
                dstSRS=relevo["epsg_final"], xRes=passo, yRes=passo,
                resampleAlg="average" if fator > 1 else "bilinear", **comum))
        else:
            fator = imagens.reducao_do_relevo(largura, altura)
            if fator > 1:
                saida = gdal.Warp(parcial, virtual, options=gdal.WarpOptions(
                    width=int(largura / fator), height=int(altura / fator), resampleAlg="average", **comum))
            else:                                           # nenhum valor é refeito
                saida = gdal.Translate(parcial, virtual, options=gdal.TranslateOptions(
                    format="GTiff", outputSRS=relevo["wkt"], creationOptions=criacao,
                    callback=comum["callback"]))
        if cancelado():
            raise Cancelado()
        if saida is None or gdal.GetLastErrorType() >= gdal.CE_Failure:
            raise IOError("o relevo não foi gravado")
        saida = None
        _conferir_relevo(parcial)
        guardar_pronto(parcial, destino)
        return destino
    finally:
        saida = None
        dados = None
        gdal.Unlink(virtual)
        _limpar(parcial)


def _conferir_relevo(caminho):
    """Depois de gravar: uma banda Float32, com o "sem dado" e valores de altitude."""
    gdal, _osr = _gdal()
    dados = gdal.OpenEx(caminho, gdal.OF_RASTER)
    banda = dados.GetRasterBand(1) if dados is not None and dados.RasterCount == 1 else None
    try:
        if banda is None or banda.DataType != gdal.GDT_Float32 or banda.GetNoDataValue() != imagens.SEM_DADO \
                or not dados.GetProjection():
            raise ValueError("o relevo gravado não confere")
        try:
            menor, maior = banda.ComputeRasterMinMax(False)
        except (RuntimeError, TypeError, ValueError):
            raise NaoPareceAltitude("sem valores")
    finally:
        banda = dados = None        # aberto, o Windows não deixa apagar o recusado
    if not imagens.parece_altitude(menor, maior):
        raise NaoPareceAltitude("fora da faixa")
