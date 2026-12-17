# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.11 M4: decisões puras dos mapas (nucleo/mapas.py)."""
import os
import zipfile

import pytest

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
    assert m.enviavel(provedor, fonte, True, 10, True, False) == (False, m.MOTIVO_ONLINE)


def test_arquivo_local_no_grupo_sobe():
    assert m.enviavel("gdal", "C:/img/orto.tif", True, 10, True, False) == (True, None)
    assert m.enviavel("gdal", "C:/img/orto.tif|overview=1", True, 10, True, False) == (True, None)


def test_regras_do_que_nao_sobe():
    assert m.enviavel("gdal", "C:/img/orto.tif", True, 10, False, False) == (False, m.MOTIVO_FORA_DO_GRUPO)
    assert m.enviavel("gdal", "C:/img/orto.tif", True, 10, True, True) == (False, m.MOTIVO_VEIO_DO_APP)
    assert m.enviavel("gdal", "C:/img/orto.tif", False, 10, True, False) == (False, m.MOTIVO_NAO_ARQUIVO)
    assert m.enviavel("postgresraster", "dbname=x", True, 10, True, False) == (False, m.MOTIVO_NAO_ARQUIVO)
    assert m.enviavel("gdal", "C:/img/orto.tif", True, 4 * GB + 1, True, False) == (False, m.MOTIVO_GRANDE_DEMAIS)
    assert m.enviavel("gdal", "C:/img/orto.tif", True, 4 * GB, True, False) == (True, None)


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
