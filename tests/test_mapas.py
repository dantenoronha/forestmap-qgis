# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.11 M4: decisões puras dos mapas (nucleo/mapas.py)."""
import os
import zipfile

import pytest

from forestmap.nucleo import geotiff_demo
from forestmap.nucleo import imagens
from forestmap.nucleo import mapas as m

SHA = "a" * 64
GB = 1024 ** 3
MB = 1024 ** 2


# ---- textos de tamanho e plural ----------------------------------------------------------
def test_tamanho_legivel():
    assert m.tamanho_legivel(240 * MB) == "240 MB"
    assert m.tamanho_legivel(int(1.2 * GB)) == "1,2 GB"
    assert m.tamanho_legivel(2 * GB) == "2 GB"
    assert m.tamanho_legivel(800 * 1024) == "800 KB"
    assert m.tamanho_legivel(12) == "12 B"


def test_textos_do_plano_com_plural_de_verdade():
    assert m.texto_mapas(3, int(1.2 * GB)) == "3 mapas · 1,2 GB"
    assert m.texto_mapas(1, 240 * MB) == "1 mapa · 240 MB"
    assert m.texto_mapas(0, 0) == ""
    assert m.texto_baixando(1, 3, 240 * MB) == "Baixando mapa 1 de 3 (240 MB)…"
    assert m.texto_imagem(240 * MB) == "Imagem · 240 MB"
    assert m.texto_falta_espaco(int(1.09 * GB)) == "Falta espaço no computador para este mapa (precisa de 1,2 GB)."
    assert m.texto_imagens(1) == "1 imagem" and m.texto_imagens(2) == "2 imagens"


# ---- baixar ----------------------------------------------------------------------------------
def _mapa(na_nuvem=True, tipo="geotiff", papel="original", sha=SHA):
    return {"mapaId": "m1", "nome": "Orto", "tipo": tipo, "naNuvem": na_nuvem,
            "arquivos": [{"sha256": "b" * 64, "tamanho": 5, "papel": "apoio"},
                         {"sha256": sha, "tamanho": 10, "papel": papel}]}


def test_decidir_mapa():
    assert m.decidir_mapa(_mapa(na_nuvem=False), False) == m.SEM_NUVEM
    assert m.decidir_mapa(_mapa(), False) == m.BAIXAR
    assert m.decidir_mapa(_mapa(), True) == m.JA_NO_COMPUTADOR
    assert m.decidir_mapa(_mapa(papel="apoio"), False) == m.SEM_ARQUIVO
    assert m.decidir_mapa(_mapa(tipo="mapa_base_online"), False) == m.SEM_ARQUIVO
    assert m.decidir_mapa(_mapa(sha="../../x"), False) == m.SEM_ARQUIVO


def test_arquivo_original_e_nome_local():
    assert m.arquivo_original(_mapa())["sha256"] == SHA
    assert m.nome_no_computador(SHA, "satelite") == SHA + ".tif"
    assert m.nome_no_computador(SHA, "geopdf") == SHA + ".pdf"
    assert m.nome_no_computador(SHA, "imagem") == SHA + ".zip"
    with pytest.raises(ValueError):
        m.nome_no_computador("../evil", "geotiff")


def test_cabe_no_disco_com_margem_de_10_por_cento():
    assert m.cabe_no_disco(1000, 1100)
    assert not m.cabe_no_disco(1000, 1099)
    assert m.espaco_necessario(1000) == 1100


def test_url_de_arquivo_permitida():
    assert m.url_de_arquivo_permitida("https://abc.r2.cloudflarestorage.com/b/u/x?X-Amz=1")
    for ruim in ("http://abc.r2.cloudflarestorage.com/x", "https://evil.com/x",
                 "https://r2.cloudflarestorage.com.evil.com/x", "https://user@abc.r2.cloudflarestorage.com/x",
                 "https://.r2.cloudflarestorage.com/x", "file:///c:/x", None):
        assert not m.url_de_arquivo_permitida(ruim), ruim


# ---- enviar ----------------------------------------------------------------------------------
@pytest.mark.parametrize("provedor,fonte", [
    ("wms", "type=xyz&url=https://tile.example/{z}/{x}/{y}.png"),
    ("wms", "crs=EPSG:3857&format=image/png&layers=a&url=https://x/wms"),
    ("wcs", "url=https://x/wcs"), ("arcgismapserver", "url=https://x/MapServer"),
    ("vectortile", "type=xyz&url=https://x"), ("gdal", "https://x/cog.tif"),
    ("gdal", "/vsicurl/https://x/cog.tif"), ("gdal", "C:/mapas/servico_wms.xml"), ("gdal", "WMS:https://x"),
])
def test_servico_online_nunca_sobe(provedor, fonte):
    assert m.classificar_raster(provedor, fonte) == m.RASTER_ONLINE
    # 0.1.19: nunca sobe COMO ARQUIVO; o que vai é a imagem gerada (test_imagens.test_especie)
    info = {"provedor": provedor, "fonte": fonte, "existe": True}
    assert imagens.especie(info) != imagens.ARQUIVO


def _info(provedor="gdal", fonte="C:/img/orto.tif", existe=True, **mais):
    return dict({"raster": True, "valida": True, "provedor": provedor, "fonte": fonte, "existe": existe}, **mais)


def test_arquivo_local_sobe():
    for fonte in ("C:/img/orto.tif", "C:/img/orto.tif|overview=1"):
        assert imagens.aceita(_info(fonte=fonte)) == (True, None)
        assert imagens.especie(_info(fonte=fonte)) == imagens.ARQUIVO


def test_regras_do_que_nao_sobe():
    assert imagens.aceita(_info(outro_projeto=True)) == (False, imagens.MOTIVO_OUTRO_PROJETO)
    assert imagens.aceita(_info(veio_do_app=True)) == (False, imagens.MOTIVO_DO_APP)
    assert imagens.especie(_info(existe=False)) != imagens.ARQUIVO
    assert imagens.especie(_info("postgresraster", "dbname=x")) != imagens.ARQUIVO
    linha = {"nome": "orto", "especie": imagens.ARQUIVO, "tem_sistema": True, "sistema_aceito": True, "igual": True}
    assert imagens.planejar(dict(linha, tamanho=4 * GB + 1), {})["acao"] == imagens.SUBIR
    assert imagens.planejar(dict(linha, tamanho=4 * GB + 1), {})["bloqueio"]
    assert imagens.planejar(dict(linha, tamanho=4 * GB), {})["bloqueio"] is None


def test_converter_tipo_e_nome():
    assert not m.precisa_converter("a.tif") and not m.precisa_converter("a.TIFF") and not m.precisa_converter("a.pdf")
    for outro in ("a.jpg", "a.png", "a.ecw", "a.vrt", "a.img", "a.jp2"):
        assert m.precisa_converter(outro)
    assert m.tipo_do_envio("a.pdf") == "geopdf" and m.tipo_do_envio("a.tif") == "geotiff"
    assert m.nome_do_envio("Orto 2027", "C:/t/x.tiff") == "Orto 2027.tif"
    assert m.nome_do_envio("a/b:c\x01", "x.pdf") == "a_b_c_.pdf"
    assert m.nome_do_envio("", "x.tif") == "imagem.tif"


def test_partes_do_envio():
    assert m.partes_do_envio(70, 32) == [(1, 0, 32), (2, 32, 64), (3, 64, 70)]
    assert m.partes_do_envio(64, 32) == [(1, 0, 32), (2, 32, 64)]
    with pytest.raises(ValueError):
        m.partes_do_envio(10, 0)


def test_situacao_raster_lembra_o_enviado():
    chave = m.chave_do_raster("C:/x/orto.tif", 10, 1700000000)
    assert m.situacao_raster(chave, {}) == ("nao_enviado", None)
    assert m.situacao_raster(chave, {chave: {"sha": SHA, "hora": "2026-12-16T10:00"}}) == (
        "enviado", "2026-12-16T10:00")
    assert m.chave_do_raster("C:/x/orto.tif", 11, 1700000000) != chave   # arquivo mudou = enviar de novo


# ---- o .zip da imagem ------------------------------------------------------------------------
def test_membros_do_zip_so_nomes_seguros():
    assert m.membros_do_zip(["../evil.jpg", "/abs.png", "C:x.png", "pasta\\x.jpg"]) == (None, [])
    imagem, membros = m.membros_do_zip(["foto.jpg", "foto.jgw", "foto.prj", "outra.prj", "leia.txt"])
    assert imagem == "foto.jpg" and membros == ["foto.jpg", "foto.jgw", "foto.prj"]
    assert m.membros_do_zip(["leia.txt"]) == (None, [])


def test_desempacotar_imagem(tmp_path):
    z = tmp_path / "img.zip"
    with zipfile.ZipFile(str(z), "w") as f:
        f.writestr("foto.png", b"PNG")
        f.writestr("foto.pgw", b"1\n0\n0\n-1\n0\n0\n")
        f.writestr("../fora.png.prj", b"x")
    saida = m.desempacotar_imagem(str(z), str(tmp_path / "fora_nao"))
    assert os.path.basename(saida) == "foto.png"
    assert sorted(os.listdir(str(tmp_path / "fora_nao"))) == ["foto.pgw", "foto.png"]
    assert not (tmp_path / "fora.png.prj").exists()
    vazio = tmp_path / "vazio.zip"
    with zipfile.ZipFile(str(vazio), "w") as f:
        f.writestr("leia.txt", b"x")
    with pytest.raises(ValueError):
        m.desempacotar_imagem(str(vazio), str(tmp_path / "v"))


# ---- o tipo real do arquivo ------------------------------------------------------------------
VRT = (b'<VRTDataset rasterXSize="8" rasterYSize="8"><VRTRasterBand dataType="Byte" band="1">'
       b'<SimpleSource><SourceFilename>outro.tif</SourceFilename></SimpleSource></VRTRasterBand></VRTDataset>')
TIFF = geotiff_demo.geotiff(8, 8, 1, -55.0, -11.0, 0.001)
PNG = b"\x89PNG\r\n\x1a\n" + b"\0\0\0\rIHDR" + b"\0" * 20
JPEG = b"\xff\xd8\xff\xe0\0\x10JFIF\0" + b"\0" * 20


@pytest.mark.parametrize("nome,dados", [
    ("a.tif", TIFF), ("a.tiff", b"MM\0*\0\0\0\x08" + b"\0" * 20), ("a.tif", b"II+\0\x08\0\0\0" + b"\0" * 20),
    ("a.tif", b"MM\0+\0\x08\0\0" + b"\0" * 20), ("a.pdf", b"%PDF-1.7\n"), ("a.pdf", b"\n" * 900 + b"%PDF-1.4\n"),
    ("a.png", PNG), ("a.jpg", JPEG), ("a.jpeg", JPEG), ("foto.png", JPEG)])
def test_formato_valido_abre(tmp_path, nome, dados):
    arq = tmp_path / nome
    arq.write_bytes(dados)
    assert m.preparar_para_abrir("geotiff", str(arq), str(tmp_path / "x")) == str(arq)
    assert arq.exists()


@pytest.mark.parametrize("nome,dados", [
    ("a.tif", VRT), ("a.png", VRT), ("a.pdf", VRT), ("a.jpg", VRT),
    ("a.pdf", b"<!-- %PDF-1.4 -->" + VRT), ("a.pdf", b"%PDF-1.4\n" + VRT), ("a.jpg", b"\xff\xd8\xff\xfe  " + VRT),
    ("a.tif", b""), ("a.pdf", b""), ("a.png", b""), ("a.tif", TIFF[:3]), ("a.tif", TIFF[:6]), ("a.png", PNG[:5]),
    ("a.jpg", JPEG[:2]), ("a.pdf", b"%PD"), ("a.pdf", b"\n" * 1100 + b"%PDF-1.4\n"),
    ("a.tif", b"%PDF-1.4\n"), ("a.pdf", TIFF), ("a.vrt", TIFF)])
def test_conteudo_que_nao_confere_nao_abre_e_apaga_a_copia(tmp_path, nome, dados):
    arq = tmp_path / nome
    arq.write_bytes(dados)
    with pytest.raises(m.TipoInesperado):
        m.preparar_para_abrir("geotiff", str(arq), str(tmp_path / "x"))
    assert not arq.exists()


@pytest.mark.parametrize("dados,abre", [(PNG, True), (VRT, False), (b"", False)])
def test_confere_a_imagem_que_sai_do_zip(tmp_path, dados, abre):
    z, pasta = tmp_path / "img.zip", tmp_path / "extraida"
    with zipfile.ZipFile(str(z), "w") as f:
        f.writestr("foto.png", dados)
        f.writestr("foto.pgw", "1")
    if abre:
        assert m.preparar_para_abrir("imagem", str(z), str(pasta)) == str(pasta / "foto.png")
        return
    with pytest.raises(m.TipoInesperado):
        m.preparar_para_abrir("imagem", str(z), str(pasta))
    assert not z.exists() and not pasta.exists()


# ---- 0.1.18: o sistema de coordenadas e a imagem que já está na pasta -----------------------
UTM = 'PROJCS["SIRGAS_2000_UTM_Zone_21S",GEOGCS["GCS_SIRGAS_2000"]]'
GRAUS = 'GEOGCS["WGS 84"]'


def _aux(wkt):
    return "<PAMDataset>\n  <SRS dataAxisToSRSAxisMapping=\"1,2\">%s</SRS>\n</PAMDataset>" % wkt.replace('"', "&quot;")


def _pasta(tmp_path, **arquivos):
    for nome, texto in arquivos.items():
        (tmp_path / nome.replace("__", ".")).write_bytes(texto.encode("utf-8"))
    return str(tmp_path / "Foto.png")


def test_sistema_na_ordem_do_app(tmp_path):
    caminho = _pasta(tmp_path, Foto__png="x", foto__PRJ="\ufeff" + UTM + "\n", Foto__png__aux__xml=_aux(GRAUS),
                     outra__prj="nao")
    assert m.sistemas_da_imagem(caminho) == [UTM, GRAUS]


def test_sistema_so_no_aux_xml_ou_em_nenhum(tmp_path):
    caminho = _pasta(tmp_path, Foto__png="x", Foto__prj="  ", Foto__aux__xml=_aux(GRAUS))
    assert m.sistemas_da_imagem(caminho) == [GRAUS]
    os.remove(str(tmp_path / "Foto.aux.xml"))
    assert m.sistemas_da_imagem(caminho) == []
    assert m.wkt_do_aux_xml("<PAMDataset><Metadata/></PAMDataset>") == ""


def test_geotiff_e_geopdf_com_sistema_nao_mudam(tmp_path):
    caminho = _pasta(tmp_path, Foto__png="x", Foto__prj=UTM)
    for ext in (".tif", ".pdf"):
        assert m.sistemas_para_aplicar(caminho[:-4] + ext, True) == []
        assert m.sistemas_para_aplicar(caminho[:-4] + ext, False) == [UTM]
    assert m.sistemas_para_aplicar(caminho, True) == [UTM]       # PNG: o .prj vale mais que o .aux.xml


def test_decidir_sistema_do_envio():
    assert m.decidir_sistema("a.tif", True, "") == m.SOBE_COMO_ESTA
    assert m.decidir_sistema("a.tif", True, UTM) == m.SOBE_COMO_ESTA
    assert m.decidir_sistema("a.pdf", False, "") == m.SOBE_COMO_ESTA
    assert m.decidir_sistema("a.TIFF", False, UTM) == m.GRAVAR_SISTEMA
    assert m.decidir_sistema("a.png", False, UTM) == m.GRAVAR_SISTEMA
    for sem in ("a.tif", "a.png", "a.jpg"):
        assert m.decidir_sistema(sem, False, "") == m.SEM_SISTEMA


def _zip_da_foto(tmp_path):
    z = tmp_path / "img.zip"
    with zipfile.ZipFile(str(z), "w") as f:
        for nome, dados in (("foto.png", PNG), ("foto.pgw", b"1"), ("foto.prj", b"P"), ("foto.png.aux.xml", b"A")):
            f.writestr(nome, dados)
    return str(z), tmp_path / "x"


def test_imagem_ja_extraida_nao_e_trocada(tmp_path, monkeypatch):
    """O QGIS segura o arquivo aberto: no Windows a troca falha com "Acesso negado"."""
    z, pasta = _zip_da_foto(tmp_path)
    m.desempacotar_imagem(z, str(pasta))
    (pasta / "foto.png.aux.xml").write_bytes(b"estatisticas do QGIS")

    def acesso_negado(_de, para):
        raise PermissionError(13, "Acesso negado", para)
    monkeypatch.setattr(m.os, "replace", acesso_negado)
    assert m.preparar_para_abrir("imagem", z, str(pasta)) == str(pasta / "foto.png")
    assert (pasta / "foto.png.aux.xml").read_bytes() == b"estatisticas do QGIS"


@pytest.mark.parametrize("estrago", [PNG[:9], PNG[:-1] + b"\x07", None])
def test_extracao_interrompida_ou_alterada_e_refeita(tmp_path, estrago):
    z, pasta = _zip_da_foto(tmp_path)
    m.desempacotar_imagem(z, str(pasta))
    if estrago is None:
        os.remove(str(pasta / "foto.png"))
        (pasta / "foto.png.parcial").write_bytes(PNG[:5])
    else:
        (pasta / "foto.png").write_bytes(estrago)
    os.remove(str(pasta / "foto.pgw"))
    (pasta / "foto.prj").write_bytes(b"Q")
    m.desempacotar_imagem(z, str(pasta))
    assert (pasta / "foto.png").read_bytes() == PNG
    assert (pasta / "foto.pgw").read_bytes() == b"1" and (pasta / "foto.prj").read_bytes() == b"P"
    assert not (pasta / "foto.png.parcial").exists()


def test_tipo_real_conferido_mesmo_com_a_imagem_ja_na_pasta(tmp_path):
    z, pasta = tmp_path / "img.zip", tmp_path / "x"
    with zipfile.ZipFile(str(z), "w") as f:
        f.writestr("foto.png", VRT)
    m.desempacotar_imagem(str(z), str(pasta))
    with pytest.raises(m.TipoInesperado):
        m.preparar_para_abrir("imagem", str(z), str(pasta))
    assert not z.exists() and not pasta.exists()
