# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.19 — Prova das imagens com o QGIS de verdade, sem janela e sem internet.

    "C:\\Program Files\\QGIS 4.0.2\\bin\\python-qgis.bat" tests\\prova_no_qgis.py

Cobre o que o pytest não alcança: ler a camada, gerar o arquivo dentro de uma QgsTask,
cada pedaço da imagem online com a resposta conferida, cores e cantos, e a altitude.
Só fala com um servidor desta própria máquina. Saída 0 = tudo certo.
"""
import http.server
import math
import os
import struct
import sys
import tempfile
import threading
import zlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from osgeo import gdal, osr  # noqa: E402
from qgis.core import (QgsApplication, QgsContrastEnhancement, QgsMultiBandColorRenderer, QgsPointXY,  # noqa: E402
                       QgsProject, QgsRaster, QgsRasterLayer)

from forestmap.nucleo import imagens  # noqa: E402
from forestmap.qgis_ponte import gerar_imagem, ler_imagem  # noqa: E402
from forestmap.qgis_ponte.mapas_qgis import TarefaFuncao  # noqa: E402

gdal.UseExceptions()
FALHAS = []
PASTA = tempfile.mkdtemp(prefix="fm_prova_")
VERDE = (10, 200, 30)


def conferir(nome, certo, detalhe=""):
    print(("ok      " if certo else "FALHOU  ") + nome + (" " + str(detalhe) if detalhe != "" else ""), flush=True)
    if not certo:
        FALHAS.append(nome)


def png(cor, alfa=255, w=256, h=256):
    linha = b"\0" + bytes(cor + (alfa,)) * w

    def parte(tipo, dados):
        return struct.pack(">I", len(dados)) + tipo + dados + struct.pack(">I", zlib.crc32(tipo + dados) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + parte(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + parte(b"IDAT", zlib.compress(linha * h)) + parte(b"IEND", b""))


class Servidor(http.server.BaseHTTPRequestHandler):
    modo, ruim, pedidos, vezes = "ok", None, [], 0

    def log_message(self, *_):
        pass

    def _mandar(self, codigo, tipo, dados):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def do_GET(self):  # noqa: N802
        eu = Servidor
        eu.pedidos.append(self.path)
        ruim = eu.modo != "ok" and (eu.ruim is None or eu.ruim in self.path)
        w = h = 256
        for p in self.path.split("?")[-1].split("&"):
            if p.upper().startswith("WIDTH="):
                w = int(p[6:])
            if p.upper().startswith("HEIGHT="):
                h = int(p[7:])
        if ruim and eu.modo == "queda":
            self.connection.close()
            return
        if ruim and eu.modo == "uma_vez":
            eu.vezes += 1
            if eu.vezes == 1:
                self._mandar(503, "text/plain", b"ocupado")
                return
        if ruim and eu.modo == "texto":
            self._mandar(200, "text/xml", b"<ServiceException/>")
            return
        if ruim and eu.modo.isdigit():
            self._mandar(int(eu.modo), "text/plain", b"nao")
            return
        self._mandar(200, "image/png", png(VERDE, 0 if ruim and eu.modo == "transparente" else 255, w, h))


def na_tarefa(funcao):
    """Como o painel faz: dentro de uma QgsTask. -> (ok, resultado, erro)"""
    fim = []
    tarefa = TarefaFuncao("prova", funcao, lambda ok, r, e: fim.append((ok, r, e)))
    QgsApplication.taskManager().addTask(tarefa)
    while not fim:
        QgsApplication.processEvents()
    return fim[0]


def ref(epsg):
    s = osr.SpatialReference()
    s.ImportFromEPSG(epsg)
    return s.ExportToWkt()


def tiff(nome, bandas, tipo, valor, epsg=31981, w=300, h=200, passo=10.0, canto=(600000.0, 8700000.0), opcoes=(),
         vazio=None, escala=None, soma=None):
    caminho = os.path.join(PASTA, nome)
    d = gdal.GetDriverByName("GTiff").Create(caminho, w, h, bandas, tipo, list(opcoes))
    d.SetGeoTransform([canto[0], passo, 0, canto[1], 0, -passo])
    d.SetProjection(ref(epsg))
    letra = {gdal.GDT_Byte: "B", gdal.GDT_UInt16: "H", gdal.GDT_Int16: "h", gdal.GDT_Float32: "f",
             gdal.GDT_Int32: "i"}[tipo]
    for b in range(1, bandas + 1):
        linhas = [struct.pack("<%d%s" % (w, letra), *[valor(b, x, y) for x in range(w)]) for y in range(h)]
        d.GetRasterBand(b).WriteRaster(0, 0, w, h, b"".join(linhas))
        if vazio is not None:
            d.GetRasterBand(b).SetNoDataValue(vazio)
        if escala is not None:
            d.GetRasterBand(b).SetScale(escala)
            d.GetRasterBand(b).SetOffset(soma or 0.0)
    d = None
    return caminho


def camada(fonte, provedor="gdal", nome="x"):
    c = QgsRasterLayer(fonte, nome, provedor)
    QgsProject.instance().addMapLayer(c)
    return c


def cor(caminho, x, y):
    d = gdal.OpenEx(caminho)
    return tuple(struct.unpack("B", d.GetRasterBand(i).ReadRaster(x, y, 1, 1))[0] for i in range(1, 5))


def cor_no_qgis(c, x, y):
    """A cor da tela do QGIS no pixel (x, y) do arquivo."""
    e, px = c.extent(), c.rasterUnitsPerPixelX()
    from qgis.core import QgsRectangle
    caixa = QgsRectangle(e.xMinimum() + x * px, e.yMaximum() - (y + 1) * px, e.xMinimum() + (x + 1) * px,
                         e.yMaximum() - y * px)
    q = c.renderer().block(1, caixa, 1, 1).image().pixelColor(0, 0)
    return q.red(), q.green(), q.blue(), q.alpha()


# ---- a imagem do arquivo ----------------------------------------------------------------------------------
def prova_pintar():
    def v16(b, x, y):
        return 200 * b + x * 9 + y * 5

    casos = [("16 bits", tiff("a16.tif", 4, gdal.GDT_UInt16, v16)),
             ("12 bandas", tiff("a12.tif", 12, gdal.GDT_UInt16, v16)),
             ("planos separados", tiff("plano.tif", 3, gdal.GDT_Byte, lambda b, x, y: (b * 40 + x) % 256,
                                       opcoes=["INTERLEAVE=BAND"])),
             ("float", tiff("ndvi.tif", 1, gdal.GDT_Float32, lambda b, x, y: x / 300.0))]
    for nome, caminho in casos:
        c = camada(caminho)
        if nome == "12 bandas":
            c.setRenderer(QgsMultiBandColorRenderer(c.dataProvider(), 4, 3, 2))
            c.setContrastEnhancement(enum_realce())
        retrato = ler_imagem.ler_retrato(c)
        conferir(nome + ": o app não mostra igual", not imagens.app_mostra_igual(retrato), retrato.get("tipos")[:1])
        copia, destino = ler_imagem.copia_para_a_tarefa(c), os.path.join(PASTA, "saida_%s.tif" % nome.replace(" ", ""))
        ok, _r, erro = na_tarefa(lambda p, k, co=copia, d=destino: gerar_imagem.pintar(co, d, p, k))
        conferir(nome + ": gerou", ok, erro or "")
        if not ok:
            continue
        d = gdal.OpenEx(destino)
        e = d.GetMetadata("IMAGE_STRUCTURE")
        conferir(nome + ": RGBA de 8 bits, DEFLATE", d.RasterCount == 4
                 and gdal.GetDataTypeName(d.GetRasterBand(1).DataType) == "Byte" and e.get("COMPRESSION") == "DEFLATE"
                 and e.get("INTERLEAVE") == "PIXEL")
        g, o = d.GetGeoTransform(), gdal.OpenEx(caminho).GetGeoTransform()
        conferir(nome + ": cantos iguais", all(abs(a - b) < 1e-6 for a, b in zip(g, o)))
        pontos = [(5, 5), (150, 100), (290, 190)]
        dif = max(abs(a - b) for p in pontos for a, b in zip(cor(destino, *p), cor_no_qgis(c, *p)))
        conferir(nome + ": cores da tela do QGIS", dif <= 1, dif)
        d = None
    comum = camada(tiff("rgb.tif", 3, gdal.GDT_Byte, lambda b, x, y: (b * 40 + x) % 256, opcoes=["INTERLEAVE=PIXEL"]))
    conferir("RGB comum: sobe sem mudar", imagens.app_mostra_igual(ler_imagem.ler_retrato(comum)))
    comum.setContrastEnhancement(enum_realce())
    conferir("RGB com outro contraste: sobe sem mudar", imagens.app_mostra_igual(ler_imagem.ler_retrato(comum)))
    # sistema fora da lista (SAD69): vai em UTM SIRGAS, no lugar
    velho = camada(tiff("sad.tif", 3, gdal.GDT_Byte, lambda b, x, y: 90 if 140 <= x < 160 and 90 <= y < 110 else 250,
                        epsg=29191, opcoes=["INTERLEAVE=PIXEL"]))
    conferir("SAD69: sai em SIRGAS UTM", ler_imagem.sistema_de_saida(velho) == "EPSG:31981",
             ler_imagem.sistema_de_saida(velho))
    copia, destino = ler_imagem.copia_para_a_tarefa(velho), os.path.join(PASTA, "sad_saida.tif")
    ok, _r, erro = na_tarefa(lambda p, k: gerar_imagem.pintar(copia, destino, p, k))
    conferir("SAD69: gerou", ok, erro or "")
    if ok:
        d = gdal.OpenEx(destino)
        g = d.GetGeoTransform()
        alvo = ler_imagem._transformar(velho.extent(), velho.crs(), ler_imagem.QgsCoordinateReferenceSystem(
            "EPSG:31981")).center()
        x, y = (alvo.x() - g[0]) / g[1], (alvo.y() - g[3]) / g[5]
        conferir("SAD69: o centro está no lugar", cor(destino, int(x), int(y))[0] == 90
                 and abs(g[1] - 10.0) < 0.1, "%.3f m" % g[1])
    # GeoPackage com imagem dentro
    gpkg = os.path.join(PASTA, "img.gpkg")
    gdal.Translate(gpkg, os.path.join(PASTA, "rgb.tif"), format="GPKG", outputSRS="EPSG:31981")
    c = camada("GPKG:%s:img" % gpkg if not QgsRasterLayer(gpkg, "g", "gdal").isValid() else gpkg)
    conferir("GPKG: abre e é aceita", c.isValid() and imagens.aceita(ler_imagem.ler_info(c))[0])
    copia = ler_imagem.copia_para_a_tarefa(c)
    ok, _r, erro = na_tarefa(lambda p, k: gerar_imagem.pintar(copia, os.path.join(PASTA, "g.tif"), p, k))
    conferir("GPKG: gerou", ok, erro or "")
    # cancelar
    ok, _r, erro = na_tarefa(lambda p, k: gerar_imagem.pintar(copia, os.path.join(PASTA, "c.tif"), p, lambda: True))
    conferir("cancelar para e não deixa resto", not ok and type(erro).__name__ == "Cancelado"
             and not [n for n in os.listdir(PASTA) if n.startswith("c.tif")])


def enum_realce():
    grupo = getattr(QgsContrastEnhancement, "ContrastEnhancementAlgorithm", QgsContrastEnhancement)
    return grupo.StretchToMinimumMaximum


# ---- a imagem online --------------------------------------------------------------------------------------
def _online(servico, parametros, caixa, largura, altura, ee=False):
    return {"servico": servico, "parametros": parametros, "caixa": caixa, "largura": largura, "altura": altura,
            "epsg": "EPSG:3857", "wkt": ref(3857), "ee": ee}


def prova_online(porta):
    t = 2 * imagens.RAIO / 2 ** 15
    x0, y1 = -imagens.RAIO + 11320 * t, imagens.RAIO - 17520 * t
    caixa = (x0 + 0.3 * t, y1 - 2.4 * t, x0 + 2.5 * t, y1 - 0.2 * t)
    xyz = {"type": "xyz", "url": "http://127.0.0.1:%d/t/{z}/{x}/{y}.png" % porta, "zmin": "0", "zmax": "20"}
    wms = {"layers": "a", "styles": "", "format": "image/png", "url": "http://127.0.0.1:%d/w?chave=1" % porta}
    arc = {"url": "http://127.0.0.1:%d/MapServer" % porta, "layer": "0"}
    detalhe = t / 256
    n = int((caixa[2] - caixa[0]) / detalhe)
    destino = os.path.join(PASTA, "online.tif")

    def baixar(online):
        if os.path.exists(destino):
            os.remove(destino)
        Servidor.pedidos, Servidor.vezes = [], 0
        return na_tarefa(lambda p, k: gerar_imagem.baixar_online(online, destino, p, k))

    for nome, servico, par, ruim, lado in (("XYZ", imagens.SERVICO_XYZ, xyz, "/11321/", n),
                                           ("WMS", imagens.SERVICO_WMS, wms, None, 1500),
                                           ("ArcGIS", imagens.SERVICO_ARCGIS, arc, None, 1500)):
        for modo in ("ok", "transparente", "uma_vez", "403", "404", "500", "queda", "texto"):
            Servidor.modo, Servidor.ruim = modo, ruim
            ok, _r, erro = baixar(_online(servico, par, caixa, lado, lado))
            bom = modo in ("ok", "transparente", "uma_vez")
            conferir("%s, resposta %s: %s" % (nome, modo, "envia" if bom else "não envia"),
                     ok == bom and os.path.exists(destino) == bom, "" if ok == bom else erro)
            if modo == "ok" and ok:
                d = gdal.OpenEx(destino)
                g = d.GetGeoTransform()
                conferir("%s: tamanho e cantos" % nome, (d.RasterXSize, d.RasterYSize) == (lado, lado)
                         and abs(g[0] - caixa[0]) < g[1] and abs(g[3] - caixa[3]) < g[1])
                conferir("%s: a cor" % nome, cor(destino, 100, 100) == VERDE + (255,), cor(destino, 100, 100))
                d = None
    Servidor.modo, Servidor.ruim = "403", "/11321/"
    ok, _r, erro = baixar(_online(imagens.SERVICO_XYZ, xyz, caixa, n, n, ee=True))
    conferir("Earth Engine com link vencido", not ok and type(erro).__name__ == "LinkVencido", type(erro).__name__)
    Servidor.modo = "ok"
    # pela camada aberta no QGIS, com a tela
    c = camada("type=xyz&url=http://127.0.0.1:%d/t/{z}/{x}/{y}.png&zmin=0&zmax=20" % porta, "wms")
    info = ler_imagem.ler_info(c)
    conferir("XYZ desconhecido do mundo todo: aceito, só a tela", imagens.aceita(info)[0]
             and imagens.cobre_o_mundo(ler_imagem.extensao_em_graus(c)))
    google = camada("type=xyz&url=https://mt1.google.com/vt/lyrs%3Ds%26x%3D{x}%26y%3D{y}%26z%3D{z}&zmax=19", "wms")
    conferir("Google: fora", imagens.aceita(ler_imagem.ler_info(google)) == (False, imagens.MOTIVO_FUNDO))
    google.setCustomProperty("ee-layer", True)
    conferir("Earth Engine nunca é fundo", imagens.aceita(ler_imagem.ler_info(google))[0])


# ---- o relevo -------------------------------------------------------------------------------------------------
def altitude(caminho, x, y, epsg=None):
    c = QgsRasterLayer(caminho, "r", "gdal")
    formato = getattr(QgsRaster, "IdentifyFormat", QgsRaster).IdentifyFormatValue
    return c.dataProvider().identify(QgsPointXY(x, y), formato).results()[1]


def prova_relevo():
    def z(_b, x, y):
        return 300 + x * 0.5 + y * 0.25

    pontos = [(600055.0 + 500 * i, 8699945.0 - 300 * i) for i in range(5)]
    casos = [("float com sem dado", dict(tipo=gdal.GDT_Float32, vazio=-32768.0), z, 1.0, 0.0),
             ("float sem sem-dado", dict(tipo=gdal.GDT_Float32), z, 1.0, 0.0),
             ("inteiro", dict(tipo=gdal.GDT_Int16, vazio=-32768), lambda b, x, y: int(z(b, x, y)), 1.0, 0.0),
             ("inteiro com escala", dict(tipo=gdal.GDT_Int16, vazio=-32768, escala=0.1, soma=100.0),
              lambda b, x, y: int(z(b, x, y) * 10) - 1000, 0.1, 100.0)]
    for nome, op, valor, escala, soma in casos:
        def com_buraco(b, x, y, valor=valor, op=op):
            return op["vazio"] if op.get("vazio") is not None and x < 3 and y < 3 else valor(b, x, y)
        caminho = tiff("mde_%s.tif" % nome.replace(" ", ""), 1, op["tipo"], com_buraco, vazio=op.get("vazio"),
                       escala=op.get("escala"), soma=op.get("soma"))
        c = camada(caminho)
        retrato = ler_imagem.ler_retrato(c)
        conferir(nome + ": tem valores", imagens.tem_valores(retrato), ler_imagem.faixa_de_valores(c))
        destino = os.path.join(PASTA, "r_%s.tif" % nome.replace(" ", ""))
        ok, _r, erro = na_tarefa(lambda p, k: gerar_imagem.gravar_relevo(
            {"fonte": caminho, "wkt": c.crs().toWkt()}, destino, p, k))
        conferir(nome + ": gravou", ok, erro or "")
        if not ok:
            continue
        dif = 0.0
        for x, y in pontos:
            col, lin = int((x - 600000) / 10), int((8700000 - y) / 10)
            dif = max(dif, abs(altitude(destino, x, y) - (valor(1, col, lin) * escala + soma)))
        conferir(nome + ": altitude em 5 pontos", dif < 0.01, "%.4f m" % dif)
        d = gdal.OpenEx(destino)
        canto = struct.unpack("<f", d.GetRasterBand(1).ReadRaster(1, 1, 1, 1))[0]
        conferir(nome + ": Float32, -9999, DEFLATE", d.GetRasterBand(1).DataType == gdal.GDT_Float32
                 and d.GetRasterBand(1).GetNoDataValue() == -9999
                 and d.GetMetadata("IMAGE_STRUCTURE").get("COMPRESSION") == "DEFLATE"
                 and (canto == -9999 if op.get("vazio") is not None else canto > 0), canto)
        d = None
    # grande demais: a média, igual à do GDAL
    grande = os.path.join(PASTA, "grande.tif")
    origem = os.path.join(PASTA, "mde_floatcomsemdado.tif")
    gdal.Warp(grande, origem, width=4000, height=3000, resampleAlg="cubic", dstNodata=-32768)
    destino = os.path.join(PASTA, "r_grande.tif")
    ok, _r, erro = na_tarefa(lambda p, k: gerar_imagem.gravar_relevo({"fonte": grande, "wkt": ref(31981)}, destino,
                                                                     p, k))
    conferir("grande: gravou", ok, erro or "")
    if ok:
        d = gdal.OpenEx(destino)
        conferir("grande: até 9 milhões", d.RasterXSize * d.RasterYSize <= imagens.MAX_PIXELS_DO_RELEVO,
                 (d.RasterXSize, d.RasterYSize))
        sozinho = gdal.Warp("", grande, format="MEM", width=d.RasterXSize, height=d.RasterYSize,
                            resampleAlg="average", dstNodata=-9999, outputType=gdal.GDT_Float32)
        a, b = (x.GetRasterBand(1).ReadRaster(500, 500, 50, 50) for x in (d, sozinho))
        dif = max(abs(p - q) for p, q in zip(struct.unpack("<2500f", a), struct.unpack("<2500f", b)))
        conferir("grande: igual à média do GDAL", dif < 0.01, "%.5f m" % dif)
        d = sozinho = None
    # outro sistema: UTM, sobre os valores
    velho = tiff("mde_sad.tif", 1, gdal.GDT_Float32, z, epsg=29191, vazio=-32768.0)
    destino = os.path.join(PASTA, "r_sad.tif")
    ok, _r, erro = na_tarefa(lambda p, k: gerar_imagem.gravar_relevo(
        {"fonte": velho, "wkt": ref(29191), "epsg_final": "EPSG:31981"}, destino, p, k))
    conferir("relevo SAD69: gravou em UTM", ok, erro or "")
    if ok:
        c = QgsRasterLayer(velho, "v", "gdal")
        meio = ler_imagem._transformar(c.extent(), c.crs(), ler_imagem.QgsCoordinateReferenceSystem(
            "EPSG:31981")).center()
        conferir("relevo SAD69: altitude no centro", abs(altitude(destino, meio.x(), meio.y()) - z(1, 150, 100)) < 0.6,
                 altitude(destino, meio.x(), meio.y()))
    ruim = tiff("ruim.tif", 1, gdal.GDT_Float32, lambda b, x, y: 1e6 + x)
    ok, _r, erro = na_tarefa(lambda p, k: gerar_imagem.gravar_relevo({"fonte": ruim, "wkt": ref(31981)}, destino + "x",
                                                                     p, k))
    conferir("fora da faixa: não envia", not ok and type(erro).__name__ == "NaoPareceAltitude", type(erro).__name__)


def prova_dos_blocos():
    """O app até a 1.210 recusa bloco maior que a imagem: o que foi gravado acima não pode ter."""
    from forestmap.qgis_ponte.mapas_qgis import converter_para_geotiff
    cor = tiff("estreita.tif", 4, gdal.GDT_Byte, lambda b, x, y: 255 if b == 4 else (x + y * b) % 250, w=709, h=203)
    for nome, origem in (("estreita", cor), ("grande", os.path.join(PASTA, "grande.tif"))):
        converter_para_geotiff(origem, os.path.join(PASTA, "c_%s.tif" % nome), ref(31981))
    a, b = gdal.OpenEx(cor), gdal.OpenEx(os.path.join(PASTA, "c_estreita.tif"))
    conferir("estreita: os mesmos pontos", a.ReadRaster() == b.ReadRaster() and b.GetProjection() != "")
    a = b = None
    vistos = 0
    for nome in sorted(n for n in os.listdir(PASTA)
                       if n.endswith(".tif") and n.startswith(("saida_", "sad_saida", "online", "r_", "c_"))):
        d = gdal.OpenEx(os.path.join(PASTA, nome))
        x, y = d.GetRasterBand(1).GetBlockSize()
        conferir("bloco cabe na imagem: " + nome, x <= d.RasterXSize and y <= d.RasterYSize,
                 (x, y, d.RasterXSize, d.RasterYSize))
        vistos += 1
        d = None
    conferir("blocos: viu os arquivos", vistos > 8, vistos)
    d = gdal.OpenEx(os.path.join(PASTA, "c_grande.tif"))
    conferir("grande: continua em blocos", d.GetRasterBand(1).GetBlockSize() == [256, 256])
    d = None
    conferir("blocos: nada sobrou", not [n for n in os.listdir(PASTA) if ".faixas" in n or ".parcial" in n])


def main():
    app = QgsApplication([], False)
    app.initQgis()
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Servidor)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    assert math.isclose(imagens.RAIO, 20037508.342789244)
    try:
        prova_pintar()
        prova_online(srv.server_port)
        prova_relevo()
        prova_dos_blocos()
    finally:
        srv.shutdown()
    print("FALHAS: %d %s" % (len(FALHAS), FALHAS), flush=True)
    QgsProject.instance().clear()
    sys.stdout.flush()
    os._exit(1 if FALHAS else 0)       # o encerramento do QGIS sem janela às vezes derruba o processo


if __name__ == "__main__":
    main()
