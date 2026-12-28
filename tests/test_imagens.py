# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.19 — As decisões das imagens que vão ao celular (nucleo/imagens.py).

O que só dá para ver com o QGIS (gerar o arquivo, os pedaços da imagem online, a
altitude) está em prova_no_qgis.py."""
import pytest

from forestmap.nucleo import imagens as im
from forestmap.nucleo import mapas as m
from forestmap.nucleo import textos
from forestmap.nucleo.cliente import Cliente, CofreMemoria
from forestmap.nucleo.servidor_falso import ServidorFalso

GOOGLE = "type=xyz&url=https://mt1.google.com/vt/lyrs%3Ds%26x%3D{x}%26y%3D{y}%26z%3D{z}&zmax=19&zmin=0"
EARTH = ("type=xyz&url=https://earthengine.googleapis.com/v1/projects/x/maps/abc-123/tiles/{z}/{x}/{y}"
         "&zmin=0&zmax=24")


def info(provedor="gdal", fonte="C:/img/orto.tif", xml="", **mais):
    dados = {"raster": True, "valida": True, "provedor": provedor, "fonte": fonte, "ee": False,
             "dominios": im.dominios_da_fonte(fonte, xml), "veio_do_app": False, "outro_projeto": False,
             "existe": True}
    dados.update(mais)
    return dados


# ---- QGI-A2, QGI-T1: o mapa de fundo ------------------------------------------------------------
@pytest.mark.parametrize("provedor,fonte,xml", [
    ("wms", GOOGLE, ""),
    ("wms", "type=xyz&url=https://tile.openstreetmap.org/{z}/{x}/{y}.png", ""),
    ("wms", "type=xyz&url=https://a.tile.openstreetmap.org/{z}/{x}/{y}.png", ""),
    ("wms", "type=xyz&url=https%3A%2F%2Fserver.arcgisonline.com%2FArcGIS%2Frest%2F{z}%2F{y}%2F{x}", ""),
    ("wms", "type=xyz&url=http://ecn.t3.tiles.virtualearth.net/tiles/a{q}.jpeg?g%3D1", ""),
    ("wms", "type=xyz&url=https://{switch:a,b,c}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}.png", ""),
    ("wms", "type=xyz&url=https://API.MapTiler.com./maps/{z}/{x}/{y}.png?key%3Dabc", ""),
    ("arcgismapserver", "crs='EPSG:3857' url='https://services.arcgisonline.com/rest/X/MapServer'", ""),
    ("wms", "crs=EPSG:3857&layers=a&url=https://wayback.maptiles.arcgis.com/WMTSCapabilities.xml&tileMatrixSet=x", ""),
    ("gdal", "C:/mapas/fundo.xml", "<GDAL_WMS><ServerUrl>http://mt.google.com/vt/x=${x}</ServerUrl></GDAL_WMS>"),
    ("gdal", "/vsicurl/https://tiles.stadiamaps.com/a.tif", ""),
])
def test_mapa_de_fundo_conhecido_nao_entra(provedor, fonte, xml):
    assert im.aceita(info(provedor, fonte, xml)) == (False, im.MOTIVO_FUNDO)


@pytest.mark.parametrize("fonte", [
    "type=xyz&url=https://naogoogle.com/{z}/{x}/{y}.png",
    "type=xyz&url=https://google.com.voos.example/{z}/{x}/{y}.png",
    "type=xyz&url=https://voos.example/google.com/{z}/{x}/{y}.png",
    "type=xyz&url=https://meumapbox.com/{z}/{x}/{y}.png",
    "type=xyz&url=https://voos.example/{z}/{x}/{y}.png&http-header:referer=https://www.google.com/",
    "type=xyz&url=https://tiles.arcgis.com/tiles/abc/arcgis/rest/services/Voo/MapServer/tile/{z}/{y}/{x}",
    "type=xyz&url=https://storage.googleapis.com/voo/{z}/{x}/{y}.png",
])
def test_dominio_parecido_de_outro_dono_entra(fonte):
    assert im.aceita(info("wms", fonte)) == (True, None)


def test_earth_engine_nunca_e_fundo():
    assert im.aceita(info("wms", EARTH)) == (True, None)
    assert im.aceita(info("wms", GOOGLE, ee=True)) == (True, None)     # a propriedade vem primeiro
    assert not im.e_earth_engine(info("wms", GOOGLE))


def test_o_que_mais_fica_fora_da_lista():
    assert im.aceita(info(veio_do_app=True)) == (False, im.MOTIVO_DO_APP)
    assert im.aceita(info(outro_projeto=True)) == (False, im.MOTIVO_OUTRO_PROJETO)
    assert im.aceita(info(valida=False)) == (False, im.MOTIVO_NAO_E_IMAGEM)
    assert im.aceita({"raster": False}) == (False, im.MOTIVO_NAO_E_IMAGEM)


def test_cobre_o_mundo():
    assert im.cobre_o_mundo([-180, -85, 180, 85]) and im.cobre_o_mundo(None)
    assert im.cobre_o_mundo([float("nan"), 0, 1, 1])
    assert not im.cobre_o_mundo([-56, -13, -55, -12])


# ---- a espécie: sobe, gera, baixa os pedaços ou pede para exportar ------------------------------
@pytest.mark.parametrize("provedor,fonte,existe,especie", [
    ("gdal", "C:/img/orto.tif", True, im.ARQUIVO),
    ("gdal", "C:/img/orto.tif|overview=1", True, im.ARQUIVO),
    ("gdal", "GPKG:C:/img/base.gpkg:orto", False, im.REMOTA),
    ("postgresraster", "dbname=x", False, im.REMOTA),
    ("gdal", "/vsicurl/https://x/cbers.tif", False, im.REMOTA),
    ("gdal", "https://x/cog.tif", False, im.REMOTA),
    ("wms", "type=xyz&url=https://voo.example/{z}/{x}/{y}.png", False, im.ONLINE),
    ("wms", EARTH, False, im.ONLINE),
    ("wms", "crs=EPSG:4674&format=image/png&layers=a&styles=&url=https://x/wms", False, im.ONLINE),
    ("arcgismapserver", "crs='EPSG:3857' layer='0' url='https://x/MapServer'", False, im.ONLINE),
    ("wms", "crs=EPSG:3857&layers=a&url=https://x/wmts&tileMatrixSet=g", False, im.SEM_CONFERIR),
    ("wms", "type=mbtiles&url=file:///C:/voo.mbtiles", False, im.SEM_CONFERIR),
    ("wcs", "url=https://x/wcs&identifier=a", False, im.SEM_CONFERIR),
    ("gdal", "C:/mapas/servico_wms.xml", True, im.SEM_CONFERIR),
    ("gdal", "WMS:https://x", False, im.SEM_CONFERIR),
])
def test_especie(provedor, fonte, existe, especie):
    assert im.especie(info(provedor, fonte, existe=existe)) == especie


# ---- QGI-B1: o app mostra igual? ----------------------------------------------------------------
def retrato(**mais):
    base = {"bandas": 3, "tipos": ["Byte"] * 3, "nbits": 8, "geotiff": True, "compressao": "JPEG",
            "planos_separados": False, "estilo": im.COLORIDA, "bandas_do_estilo": (1, 2, 3)}
    base.update(mais)
    return base


def test_o_app_mostra_igual():
    assert im.app_mostra_igual(retrato())
    assert im.app_mostra_igual(retrato(compressao=""))
    assert im.app_mostra_igual(retrato(bandas=4, tipos=["Byte"] * 4, compressao="LZW"))
    assert im.app_mostra_igual(retrato(bandas=1, tipos=["Byte"], estilo=im.CINZA, bandas_do_estilo=(1,)))
    assert im.app_mostra_igual(retrato(bandas=1, tipos=["Byte"], nbits=1, estilo=im.CINZA, bandas_do_estilo=(1,)))


@pytest.mark.parametrize("mais", [
    {"tipos": ["UInt16"] * 3}, {"tipos": ["Float32"] * 3}, {"nbits": 4},
    {"bandas": 12, "tipos": ["Byte"] * 12}, {"planos_separados": True}, {"compressao": "ZSTD"},
    {"compressao": "WEBP"}, {"bandas": 6, "tipos": ["Byte"] * 6, "bandas_do_estilo": (4, 3, 2)},
    {"estilo": im.OUTRO_ESTILO}, {"outras_cores": True}, {"tipos": []},
    {"bandas": 1, "tipos": ["Byte"], "estilo": im.OUTRO_ESTILO, "bandas_do_estilo": (1,)},
    {"estilo": im.CINZA, "bandas_do_estilo": (1,)},
])
def test_o_app_nao_mostra_igual(mais):
    assert not im.app_mostra_igual(retrato(**mais))


# ---- QGI-B2 -------------------------------------------------------------------------------------
def test_sistema_do_app_e_fuso():
    for bom in ("EPSG:4326", "EPSG:4674", "EPSG:3857", "EPSG:31978", "EPSG:31985", "EPSG:32721", "epsg:32622"):
        assert im.sistema_aceito_pelo_app(bom), bom
    for fora in ("EPSG:29191", "EPSG:5880", "EPSG:31986", "EPSG:4618", "USER:100000", "", None, "ESRI:102033"):
        assert not im.sistema_aceito_pelo_app(fora), fora
    assert im.utm_do_centro(-55.5, -11.8) == "EPSG:31981"
    assert im.utm_do_centro(-39.2, -17.5) == "EPSG:31984"
    assert im.utm_do_centro(-60.7, 2.8) == "EPSG:32620"
    assert im.utm_do_centro(18.0, -20.0) == "EPSG:32734"
    assert all(im.sistema_aceito_pelo_app(im.utm_do_centro(lon, lat)) for lon in range(-180, 181, 3)
               for lat in (-30, 5))


# ---- QGI-C1, QGI-C2 -----------------------------------------------------------------------------
def test_detalhe_sugerido():
    assert im.sugerir_detalhe(2.5, 5000, 5000) == (2.5, True)
    assert im.sugerir_detalhe(60, 5000, 5000) == (10.0, True)          # nunca pior que 10 m
    assert im.sugerir_detalhe(0.306, 1000, 1000)[0] <= 0.306           # nunca pior que a tela
    detalhe, coube = im.sugerir_detalhe(30, 400000, 400000)
    assert not coube and detalhe > 10


@pytest.mark.parametrize("w,h", [(400000, 400000), (123456.7, 9876.5), (3, 900000), (1, 1)])
def test_o_mais_fino_cabe_no_teto(w, h):
    d = im.detalhe_mais_fino(w, h)
    a, b = im.tamanho_em_pixels(w, h, d)
    assert a * b <= im.MAX_PIXELS


def test_recorte_numero_e_leitura():
    assert im.recortar((0, 0, 10, 10), (5, 5, 20, 20)) == (5, 5, 10, 10)
    assert im.recortar((0, 0, 1, 1), (5, 5, 20, 20)) is None
    assert im.recortar((0, 0, 1, 1), None) == (0, 0, 1, 1)
    assert [im.numero(v) for v in (10, 0.5, 2.384, 100)] == ["10", "0,5", "2,38", "100"]
    assert im.ler_detalhe(" 2,5 ") == 2.5
    assert [im.ler_detalhe(t) for t in ("", "abc", "0", "-1", "nan", "inf", None)] == [None] * 7


# ---- QGI-C3: os pedaços -------------------------------------------------------------------------
PNG, JPG, WEBP = b"\x89PNG\r\n\x1a\nxxxx", b"\xff\xd8\xff\xe0xx", b"RIFF\0\0\0\0WEBPVP8 "


@pytest.mark.parametrize("codigo,inicio,ee,juizo", [
    (200, PNG, False, im.PEDACO_BOM), (200, JPG, True, im.PEDACO_BOM), (200, WEBP, False, im.PEDACO_BOM),
    (200, b"<ServiceException", False, im.PEDACO_DE_NOVO),
    (200, b"", False, im.PEDACO_DE_NOVO),
    (403, b"", False, im.PEDACO_RUIM), (404, PNG, False, im.PEDACO_RUIM), (204, b"", False, im.PEDACO_RUIM),
    (None, b"", False, im.PEDACO_DE_NOVO), (429, b"", False, im.PEDACO_DE_NOVO),
    (503, b"", True, im.PEDACO_DE_NOVO),
    (403, b"", True, im.PEDACO_VENCIDO), (404, b"", True, im.PEDACO_VENCIDO),
    (400, b"", True, im.PEDACO_VENCIDO),
])
def test_julgar_pedaco(codigo, inicio, ee, juizo):
    assert im.julgar_pedaco(codigo, inicio, ee) == juizo


def test_enderecos_dos_pedacos():
    assert im.endereco_xyz("https://x/{z}/{x}/{y}.png", 3, 5, 4) == "https://x/4/3/5.png"
    assert im.endereco_xyz("https://x/{z}/{x}/{-y}.png", 3, 5, 4) == "https://x/4/3/10.png"
    assert im.endereco_xyz("https://x/%7Bz%7D/%7Bx%7D/%7By%7D?k=a%2Fb", 3, 5, 4) == "https://x/4/3/5?k=a%2Fb"
    assert im.endereco_xyz("https://{switch:a,b}.x/{q}", 3, 5, 3) == "https://a.x/213"
    p = im.parametros_da_fonte("crs=EPSG:4674&format=image/png&layers=a&layers=b&styles=&styles="
                               "&url=https://x/wms?map%3D/m.map%26chave%3D1")
    assert p["layers"] == "a,b" and p["url"] == "https://x/wms?map=/m.map&chave=1"
    um = im.endereco_wms(p, (-56, -12, -55, -11), 100, 80, "EPSG:4674", True)
    assert "BBOX=-12.0,-56.0,-11.0,-55.0" in um and "CRS=EPSG:4674" in um and "map=/m.map" in um and "chave=1" in um
    velho = im.endereco_wms(p, (-56, -12, -55, -11), 100, 80, "EPSG:4674", True, "1.1.1")
    assert "BBOX=-56.0,-12.0,-55.0,-11.0" in velho and "SRS=EPSG:4674" in velho
    a = im.parametros_do_arcgis("crs='EPSG:3857' format='PNG32' layer='2' url='https://x/A/MapServer'")
    fim = im.endereco_arcgis(a, (0, 0, 1, 1), 10, 20, "3857")
    assert fim.startswith("https://x/A/MapServer/export?") and "layers=show:2" in fim and "size=10,20" in fim


def test_quadradinhos_cobrem_a_area():
    t = 2 * im.RAIO / 2 ** 15
    x, y = -im.RAIO + 100 * t, im.RAIO - 200 * t
    assert im.quadradinhos((x, y - 2 * t, x + 3 * t, y), 15) == (100, 200, 102, 201)      # na divisa exata
    assert im.quadradinhos((x + 1, y - t - 1, x + t + 1, y - 1), 15) == (100, 200, 101, 201)
    assert im.zoom_para(t / 256, 0, 20) == 15 and im.zoom_para(t / 256, 0, 12) == 12
    assert im.zoom_para(t / 300, 0, 20) == 16                       # nunca mais grosso do que o pedido


# ---- QGI-R1, QGI-R2, QGI-R5 ---------------------------------------------------------------------
@pytest.mark.parametrize("nome,faixa,esperado", [
    ("MDE Fazenda", (200, 400), im.RELEVO), ("srtm_30m", None, im.RELEVO), ("Elevação", None, im.RELEVO),
    ("mdt2024", None, im.RELEVO), ("Modelo", (200, 400), None), ("Modelo", None, None),
    ("demanda", None, None), ("academia", (0, 255), None), ("NDVI", (-0.3, 0.9), im.IMAGEM),
    ("Declividade do MDE", (0, 45), im.IMAGEM), ("slope_dem", None, im.IMAGEM),
])
def test_sugestao(nome, faixa, esperado):
    assert im.sugestao(nome, faixa) == esperado


def test_tem_valores():
    for tipo in ("Float32", "Float64", "Int16", "UInt16", "Int32", "UInt32"):
        assert im.tem_valores({"tipos": [tipo], "paleta": False}), tipo
    assert not im.tem_valores({"tipos": ["Byte"]}) and not im.tem_valores({"tipos": ["Float32"] * 2})
    assert not im.tem_valores({"tipos": ["Int16"], "paleta": True})


def test_altitude_e_reducao():
    assert im.parece_altitude(200, 500) and im.parece_altitude(-5000, 300)
    assert not im.parece_altitude(1e6, 2e6) and not im.parece_altitude(-9000, -2000)
    assert im.reducao_do_relevo(3000, 3000) == 1.0
    f = im.reducao_do_relevo(12000, 9000)
    assert int(12000 / f) * int(9000 / f) <= im.MAX_PIXELS_DO_RELEVO


def test_relevo_na_conta_pelo_que_o_servidor_disse():
    assert im.relevo_na_conta({}) == im.RELEVO_ATUALIZE == im.relevo_na_conta(None)
    assert im.relevo_na_conta({"recebe_relevo": False, "versao_do_app_conhecida": True}) == im.RELEVO_ATUALIZE
    assert im.relevo_na_conta({"recebe_relevo": False, "versao_do_app_conhecida": False}) == im.RELEVO_ABRA
    srv = ServidorFalso()
    cli = Cliente(srv, CofreMemoria(), "0.1.19", "3.40")
    cli.conectar_por_codigo(srv.gerar_codigo_reserva(), "ESCRITORIO-01")
    cli.projetos()
    assert im.relevo_na_conta(cli.o_que_recebe) == im.RELEVO_SIM
    assert cli.projetos_se_mudou() is None and im.relevo_na_conta(cli.o_que_recebe) == im.RELEVO_SIM
    srv.o_que_o_app_recebe = {"recebe_relevo": False, "versao_do_app_conhecida": False}
    assert cli.projetos_se_mudou() is not None
    assert im.relevo_na_conta(cli.o_que_recebe) == im.RELEVO_ABRA
    srv.o_que_o_app_recebe = {}
    cli.projetos()
    assert im.relevo_na_conta(cli.o_que_recebe) == im.RELEVO_ATUALIZE


# ---- a linha da aba Enviar ----------------------------------------------------------------------
def linha(**mais):
    r = {"nome": "Orto", "especie": im.ARQUIVO, "tem_sistema": True, "sistema_aceito": True, "tamanho": 5 * 1024 ** 2,
         "largura": 1000, "altura": 1000, "metros_do_pixel": 1.0, "igual": True, "tem_valores": False,
         "relevo_na_conta": im.RELEVO_SIM}
    r.update(mais)
    return r


def test_arquivo_igual_sobe_como_esta():
    p = im.planejar(linha(), {})
    assert p["acao"] == im.SUBIR and p["texto"] == "Imagem · 5 MB" and p["notas"] == []
    p = im.planejar(linha(converter=True, vira_geotiff=True), {})
    assert p["acao"] == im.CONVERTER and textos.MAPA_SERA_GEOTIFF in p["texto"]
    assert im.planejar(linha(pdf=True, igual=False, sistema_aceito=False), {})["acao"] == im.SUBIR
    assert im.planejar(linha(tamanho=m.MAX_BYTES_ENVIO + 1), {})["bloqueio"] == textos.MAPA_GRANDE_DEMAIS
    assert im.planejar(linha(tamanho=m.MAX_BYTES_ENVIO), {})["bloqueio"] is None


def test_o_que_o_app_nao_mostra_vai_com_as_cores_da_tela():
    for mudanca in ({"igual": False}, {"sistema_aceito": False}, {"especie": im.REMOTA, "igual": False}):
        p = im.planejar(linha(**mudanca), {})
        assert p["acao"] == im.PINTAR and textos.IMAGEM_CORES_DA_TELA in p["notas"]


def test_linha_parada_diz_o_porque():
    assert im.planejar(linha(especie=im.SEM_CONFERIR), {})["bloqueio"] == textos.IMAGEM_EXPORTE
    assert im.planejar(linha(tem_sistema=False), {})["bloqueio"] == textos.MAPA_ENVIO_SEM_SISTEMA


def test_relevo_na_linha():
    mde = linha(nome="MDE", igual=False, tem_valores=True)
    p = im.planejar(mde, {})
    assert p["acao"] == im.GRAVAR_RELEVO and p["mostra_como"] and p["relevo_aceso"]
    assert im.planejar(mde, {"como": im.IMAGEM})["acao"] == im.PINTAR
    duvida = im.planejar(linha(nome="Grade", igual=False, tem_valores=True, faixa=(100, 200)), {})
    assert duvida["acao"] is None and duvida["bloqueio"] == textos.RELEVO_ESCOLHA and duvida["mostra_como"]
    grande = im.planejar(linha(nome="MDE", tem_valores=True, largura=6000, altura=6000), {})
    assert grande["notas"] == ["Vai com 2 m por pixel."]


def test_relevo_apagado_ate_o_celular_receber():
    for conta, texto in ((im.RELEVO_ATUALIZE, textos.RELEVO_ATUALIZE_O_APP),
                         (im.RELEVO_ABRA, textos.RELEVO_ABRA_O_APP)):
        mde = linha(nome="MDE", igual=False, tem_valores=True, relevo_na_conta=conta)
        for escolha in ({}, {"como": im.RELEVO}):
            p = im.planejar(mde, escolha)
            assert p["acao"] is None and not p["relevo_aceso"] and texto in p["notas"]
        assert im.planejar(mde, {"como": im.IMAGEM})["acao"] == im.PINTAR


def test_declividade_nunca_vai_como_altitude():
    p = im.planejar(linha(nome="Declividade", igual=False, tem_valores=True), {"como": im.RELEVO})
    assert p["acao"] == im.PINTAR and not p["mostra_como"] and textos.RELEVO_DECLIVIDADE in p["notas"]


AREA = {"largura_m": 5000.0, "altura_m": 4000.0, "da_tela": 4.0, "caixa": (0, 0, 1, 1)}


def test_online_na_linha():
    online = linha(especie=im.ONLINE, igual=False, mundo=False, area=AREA)
    p = im.planejar(online, {})
    assert (p["acao"], p["area"], p["detalhe"], p["notas"]) == (im.BAIXAR, im.TELA, 4.0, [])
    assert "cerca de" in p["texto"]
    assert im.planejar(online, {"area": im.INTEIRA})["area"] == im.INTEIRA
    assert im.planejar(dict(online, mundo=True), {"area": im.INTEIRA})["area"] == im.TELA     # mundo todo: só a tela
    assert im.planejar(dict(online, area=None), {})["bloqueio"] == textos.IMAGEM_FORA_DA_TELA
    assert textos.RELEVO_ONLINE in im.planejar(dict(online, nome="SRTM"), {})["notas"]


def test_online_acima_do_teto_mostra_antes():
    grande = linha(especie=im.ONLINE, mundo=False,
                   area=dict(AREA, largura_m=400000.0, altura_m=400000.0, da_tela=300.0))
    p = im.planejar(grande, {})
    assert p["detalhe"] == 50.0 and p["notas"] == ["Vai com 50 m por pixel."]
    p = im.planejar(grande, {"detalhe": 10.0})
    assert p["bloqueio"] == "O mais fino que cabe nesta área é 50 m por pixel." and p["detalhe"] == 10.0


def test_so_imagem_em_projeto_novo():
    assert im.so_imagem_em_projeto_novo(True, False, [], ["img"])
    assert not im.so_imagem_em_projeto_novo(True, False, ["camada"], ["img"])
    assert not im.so_imagem_em_projeto_novo(True, True, [], ["img"])          # o projeto já foi criado
    assert not im.so_imagem_em_projeto_novo(False, False, [], ["img"])


# ---- QGI-C5: a marca não mostra o endereço ------------------------------------------------------
def test_marca_do_envio_sem_endereco():
    a = im.chave_gerada("camada", "https://x/?key=SEGREDO", 10.0, "estilo")
    assert "SEGREDO" not in a and "http" not in a and a.startswith("gerada|")
    assert a != im.chave_gerada("camada", "https://x/?key=SEGREDO", 5.0, "estilo")
    assert a == im.chave_gerada("camada", "https://x/?key=SEGREDO", 10.0, "estilo")
    assert im.nome_do_erro(ValueError("C:/pasta/x.tif")) == "ValueError"


def test_cabecalhos_da_conexao():
    p = im.parametros_da_fonte("type=xyz&url=https://x/{z}&http-header:referer=https://meu.site&referer=")
    assert im.cabecalhos_da_fonte(p) == {"referer": "https://meu.site"}
    assert im.cabecalhos_da_fonte({"http-header:a": "b\r\nc: d"}) == {}
