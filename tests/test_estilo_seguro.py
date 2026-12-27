# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""S1 — estilo seguro: só passa a simbologia do modelo fixo do app; código de
formulário, ações, DOCTYPE/ENTITY e XML quebrado são barrados."""
import pytest

from forestmap.nucleo import gpkg
from forestmap.nucleo.estilo_seguro import _ler_elementos, estilo_seguro

DOCTYPE = '<!DOCTYPE qgis PUBLIC "http://mrcc.com/qgis.dtd" "SYSTEM">'

# Exatamente o que o modelo do app escreve (qmlSimples / qmlCategorizado).
APP_PONTO = (DOCTYPE + '<qgis version="3.34.0"><renderer-v2 type="singleSymbol"><symbols>'
             '<symbol type="marker" name="0"><layer class="SimpleMarker">'
             '<prop k="color" v="46,125,50,255"/><prop k="outline_color" v="46,125,50,255"/>'
             '<prop k="size" v="2.4"/><prop k="name" v="circle"/></layer></symbol>'
             '</symbols></renderer-v2></qgis>')
APP_LINHA = (DOCTYPE + '<qgis version="3.34.0"><renderer-v2 type="singleSymbol"><symbols>'
             '<symbol type="line" name="0"><layer class="SimpleLine">'
             '<prop k="line_color" v="255,0,0,255"/><prop k="line_width" v="0.6"/></layer></symbol>'
             '</symbols></renderer-v2></qgis>')
APP_CATEGORIZADO = (DOCTYPE + '<qgis version="3.34.0"><renderer-v2 type="categorizedSymbol" attr="classe">'
                    '<categories><category render="true" symbol="0" value="Mata &amp; capoeira" '
                    'label="Mata &amp; capoeira"/><category render="true" symbol="1" value="" '
                    'label="Outros valores"/></categories><symbols>'
                    '<symbol type="fill" name="0"><layer class="SimpleFill"><prop k="color" v="0,128,0,89"/>'
                    '<prop k="outline_color" v="0,128,0,255"/><prop k="outline_width" v="0.6"/></layer></symbol>'
                    '<symbol type="fill" name="1"><layer class="SimpleFill"><prop k="color" v="0,0,0,0"/>'
                    '<prop k="outline_color" v="9,9,9,255"/><prop k="outline_width" v="0.6"/></layer></symbol>'
                    '</symbols></renderer-v2></qgis>')


def _com(trecho, antes="</renderer-v2>"):
    return APP_LINHA.replace(antes, antes + trecho)


@pytest.mark.parametrize("qml", [APP_PONTO, APP_LINHA, APP_CATEGORIZADO,
                                 gpkg.QML_PONTO.format(cor="1,2,3,255", tamanho="2"),
                                 gpkg.QML_LINHA.format(cor="1,2,3,255"),
                                 gpkg.QML_AREA.format(cor="1,2,3,90", borda="1,2,3,255"),
                                 "<?xml version='1.0' encoding='UTF-8'?>" + APP_LINHA,
                                 APP_LINHA.replace(DOCTYPE, ""),
                                 _com('<layerOpacity>0.8</layerOpacity><aliases>'
                                      '<alias field="nome" name="Nome" index="0"/></aliases>')])
def test_modelo_do_app_passa(qml):
    assert estilo_seguro(qml) == (True, None)


def test_0_1_17_arvore_substituta_passa_com_a_cor_do_app():
    """A cor vem no estilo que o app grava no arquivo: o plugin não tem lista de categorias."""
    qml = (APP_CATEGORIZADO.replace('attr="classe"', 'attr="categoria"')
           .replace("Mata &amp; capoeira", "Substituta").replace("0,128,0,", "79,42,110,"))
    assert "79,42,110,255" in qml
    assert estilo_seguro(qml) == (True, None)


def test_codigo_python_de_formulario_barrado():
    for trecho in ('<editforminit>abrir</editforminit>',
                   '<editforminitcode><![CDATA[import os\nos.system("calc")]]></editforminitcode>',
                   '<editforminitcodesource>2</editforminitcodesource>',
                   '<editforminitfilepath>C:/x.py</editforminitfilepath>',
                   '<editforminitusecode>1</editforminitusecode>'):
        ok, motivo = estilo_seguro(_com(trecho))
        assert not ok, trecho
        assert motivo


def test_python_em_qualquer_lugar_barrado():
    ok, motivo = estilo_seguro(APP_LINHA.replace('v="0.6"', 'v="Python"'))
    assert (ok, motivo) == (False, "estilo com código Python")


def test_acoes_e_macros_barradas():
    for trecho in ('<attributeactions><actionsetting type="1" action="rm -rf"/></attributeactions>',
                   '<actions/>', '<macros/>', '<editform>x.ui</editform>',
                   '<data_defined_properties/>'):
        assert estilo_seguro(_com(trecho))[0] is False, trecho


def test_doctype_e_entity_barrados():
    bomba = ('<!DOCTYPE qgis [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;">]>'
             '<qgis><renderer-v2 type="singleSymbol"/>&b;</qgis>')
    externa = ('<!DOCTYPE qgis [<!ENTITY x SYSTEM "file:///C:/Windows/win.ini">]>'
               '<qgis><renderer-v2 type="singleSymbol"/>&x;</qgis>')
    outro_doctype = APP_LINHA.replace(DOCTYPE, '<!DOCTYPE qgis SYSTEM "http://golpe.example/x.dtd">')
    dois = DOCTYPE + APP_LINHA
    for qml in (bomba, externa, outro_doctype, dois):
        assert estilo_seguro(qml) == (False, "estilo com DOCTYPE ou ENTITY")
    # 2a camada: o parser sozinho (entidades desligadas) também recusa
    for qml in (bomba, externa, '<!DOCTYPE qgis SYSTEM "x.dtd"><qgis/>', "<?pi x?><qgis/>"):
        assert _ler_elementos(qml) is None, qml
    assert _ler_elementos("<qgis><prop k='a' v='b'/></qgis>") == [("qgis", {}), ("prop", {"k": "a", "v": "b"})]


def test_xml_quebrado_vazio_e_outros_barrados():
    assert estilo_seguro(APP_LINHA[:-8])[1] == "estilo com XML que não abre"
    assert estilo_seguro("")[0] is False
    assert estilo_seguro(None)[0] is False
    assert estilo_seguro(APP_LINHA.replace("</qgis>", "<?xml-stylesheet href='x'?></qgis>"))[0] is False
    assert estilo_seguro(APP_LINHA.replace('class="SimpleLine"', 'class="GeometryGenerator"'))[0] is False
    assert estilo_seguro(APP_LINHA.replace('type="singleSymbol"', 'type="RuleRenderer"'))[0] is False
    assert estilo_seguro("<style><qgis/></style>")[0] is False
    assert estilo_seguro(APP_LINHA + " " * (1024 * 1024))[1] == "estilo grande demais"
