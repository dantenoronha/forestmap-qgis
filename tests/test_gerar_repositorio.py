# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""R3 — o plugins.xml do repositório próprio sai no formato que o QGIS lê."""
import os
import sys
import xml.etree.ElementTree as ET  # nosec B405 - só lê o arquivo que o próprio teste gerou

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "ferramentas"))
import empacotar  # noqa: E402
import gerar_repositorio as gr  # noqa: E402

from forestmap.nucleo.versao import VERSAO  # noqa: E402


def test_xml_com_os_campos_e_caracteres_especiais():
    meta = {"name": "A & B <x>", "version": "1.0.0", "description": "um \"teste\" & <mais>",
            "about": "sobre", "qgisminimumversion": "3.0", "qgismaximumversion": "4.99", "icon": "icon.png",
            "author": "Fulano", "experimental": "True", "homepage": "https://example.com"}
    texto = gr.montar_xml("plug", meta, "https://example.com/qgis/", "2026-12-11")
    raiz = ET.fromstring(texto.encode("utf-8"))  # nosec B314
    p = raiz.find("pyqgis_plugin")
    assert p.get("name") == "A & B <x>" and p.get("version") == "1.0.0" and p.get("plugin_id") == "plug"
    assert p.findtext("description") == "um \"teste\" & <mais>"
    assert p.findtext("download_url") == "https://example.com/qgis/plug.1.0.0.zip"
    assert p.findtext("file_name") == "plug.1.0.0.zip"
    assert p.findtext("qgis_minimum_version") == "3.0" and p.findtext("qgis_maximum_version") == "4.99"
    assert p.findtext("experimental") == "True" and p.findtext("deprecated") == "False"


def test_gera_a_pasta_com_o_zip_do_plugin(tmp_path):
    zip_plugin = str(tmp_path / "forestmap.zip")
    empacotar.main(zip_plugin)
    saida = tmp_path / "repo"
    assert gr.main(["--zip", zip_plugin, "--base", "https://example.com/q", "--saida", str(saida)]) == 0
    arquivo = "forestmap.%s.zip" % VERSAO
    assert sorted(os.listdir(str(saida))) == sorted([arquivo, "plugins.xml", "README.txt"])
    p = ET.parse(str(saida / "plugins.xml")).getroot().find("pyqgis_plugin")  # nosec B314
    assert p.findtext("download_url") == "https://example.com/q/" + arquivo
    assert p.findtext("version") == VERSAO and p.get("name") == "ForestMap"
    assert "https://example.com/q/plugins.xml" in (saida / "README.txt").read_text(encoding="utf-8")
