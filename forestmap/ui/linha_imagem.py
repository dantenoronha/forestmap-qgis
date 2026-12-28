# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.19 — A linha de uma imagem na aba Enviar: lê a camada, mostra as escolhas e monta
o trabalho que a tarefa em segundo plano faz.

A decisão está em nucleo/imagens.py. Tudo aqui roda na linha principal, menos as funções
devolvidas por `trabalho`, que só recebem cópia ou texto (nunca a camada).
"""
import os

from qgis.core import QgsCoordinateReferenceSystem
from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtWidgets import QComboBox, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout, QWidget

from ..nucleo import imagens, mapas, textos
from ..qgis_ponte import camadas as ponte
from ..qgis_ponte import gerar_imagem, ler_imagem, mapas_qgis


# ---- ler --------------------------------------------------------------------------------------------
def ler_linha(camada, info, tela, relevo_na_conta, escolha, faixas):
    """Tudo o que imagens.planejar usa, o plano e a marca do "enviado".
    [faixas] = {chave do arquivo: (mínimo, máximo)}: a amostra é lida uma vez só."""
    especie = imagens.especie(info)
    crs = camada.crs()
    r = {"camada": camada, "info": info, "nome": ponte.nome_limpo(camada), "especie": especie,
         "linha": ponte.chave_da_camada(camada), "caminho": info["caminho"], "tamanho": 0,
         "no_grupo": info["no_grupo"], "tem_sistema": crs.isValid(), "relevo_na_conta": relevo_na_conta,
         "sistema_aceito": imagens.sistema_aceito_pelo_app(crs.authid())}
    if especie == imagens.ONLINE:
        r["mundo"] = imagens.cobre_o_mundo(ler_imagem.extensao_em_graus(camada))
        area = imagens.TELA if r["mundo"] else (escolha.get("area") or imagens.TELA)
        r["area"] = ler_imagem.area_online(camada, tela, area) if r["tem_sistema"] else None
    elif especie != imagens.SEM_CONFERIR:
        _ler_arquivo(r, camada, info, especie, faixas)
    r["plano"] = imagens.planejar(r, escolha)
    r["chave"] = _marca_do_envio(r)
    return r


def _ler_arquivo(r, camada, info, especie, faixas):
    base = ""
    if especie == imagens.ARQUIVO:
        caminho = info["caminho"]
        r["tamanho"] = os.path.getsize(caminho)
        base = mapas.chave_do_raster(caminho, r["tamanho"], os.path.getmtime(caminho))
        r["pdf"] = mapas.tipo_do_envio(caminho) == "geopdf" and not mapas.precisa_converter(caminho)
        r["vira_geotiff"] = mapas.precisa_converter(caminho)
        r["converter"] = mapas_qgis.sistema_do_envio(camada, caminho)[0] == mapas.GRAVAR_SISTEMA
    r["base"] = base
    if r.get("pdf"):
        return
    retrato = ler_imagem.ler_retrato(camada, especie)
    r["largura"], r["altura"] = camada.width(), camada.height()
    r["igual"] = especie == imagens.ARQUIVO and imagens.app_mostra_igual(retrato)
    # em banco de dados o GDAL do complemento não lê os valores: vai com as cores
    r["tem_valores"] = imagens.tem_valores(retrato) and camada.providerType() == mapas.PROVEDOR_DE_ARQUIVO
    if not r["tem_valores"]:
        return
    r["metros_do_pixel"] = ler_imagem.metros_do_pixel(camada)
    if especie == imagens.ARQUIVO and imagens.sugestao(r["nome"], None) is None:
        if base not in faixas:
            faixas[base] = ler_imagem.faixa_de_valores(camada)
        r["faixa"] = faixas[base]


def _marca_do_envio(r):
    plano, camada = r["plano"], r["camada"]
    if plano["acao"] in (imagens.SUBIR, imagens.CONVERTER):
        return r["base"]                               # a mesma marca de antes da 0.1.19
    if plano["acao"] == imagens.GRAVAR_RELEVO:
        return imagens.chave_gerada(camada.id(), r["base"], "relevo")
    estilo = ler_imagem.marca_do_estilo(camada) if plano["acao"] else ""
    if plano["acao"] == imagens.BAIXAR:
        caixa = ["%.3f" % (v * (100000 if camada.crs().isGeographic() else 1)) for v in r["area"]["caixa"]]
        return imagens.chave_gerada(camada.id(), "online", ",".join(caixa), plano["detalhe"], estilo)
    return imagens.chave_gerada(camada.id(), r.get("base") or "", plano["acao"] or "", estilo)


# ---- o trabalho da tarefa -----------------------------------------------------------------------------
def trabalho(r, temporario):
    """(funcao(progresso, cancelado) -> caminho do arquivo que sobe, tipo do envio)."""
    plano, camada = r["plano"], r["camada"]
    acao = plano["acao"]
    if acao == imagens.SUBIR:
        caminho = r["caminho"]
        return (lambda _p, _c: caminho), mapas.tipo_do_envio(caminho)
    if acao == imagens.CONVERTER:
        caminho, wkt = r["caminho"], mapas_qgis.wkt_da_camada(camada)
        return (lambda _p, _c: mapas_qgis.converter_para_geotiff(caminho, temporario, wkt)), "geotiff"
    if acao == imagens.GRAVAR_RELEVO:
        relevo = {"fonte": ler_imagem.fonte_do_gdal(camada), "wkt": camada.crs().toWkt()}
        if not r["sistema_aceito"]:
            relevo["epsg_final"] = ler_imagem.sistema_de_saida(camada)
        return (lambda p, c: gerar_imagem.gravar_relevo(relevo, temporario, p, c)), "relevo"
    if acao == imagens.BAIXAR:
        online = pedido_online(r)
        return (lambda p, c: gerar_imagem.baixar_online(online, temporario, p, c)), "geotiff"
    copia = ler_imagem.copia_para_a_tarefa(camada)
    return (lambda p, c: gerar_imagem.pintar(copia, temporario, p, c)), "geotiff"


def pedido_online(r):
    camada, area = r["camada"], r["area"]
    fonte, crs = camada.source(), camada.crs()
    servico = imagens.servico_da_fonte(camada.providerType(), fonte)
    parametros = imagens.parametros_do_arcgis(fonte) if servico == imagens.SERVICO_ARCGIS \
        else imagens.parametros_da_fonte(fonte)
    largura, altura = imagens.tamanho_em_pixels(area["largura_m"], area["altura_m"], r["plano"]["detalhe"])
    final = None if r["sistema_aceito"] else QgsCoordinateReferenceSystem(ler_imagem.sistema_de_saida(camada))
    return {"servico": servico, "parametros": parametros, "caixa": area["caixa"], "largura": largura,
            "altura": altura, "epsg": crs.authid(), "wkt": crs.toWkt(), "eixo_trocado": crs.hasAxisInverted(),
            "ee": imagens.e_earth_engine(r["info"]), "autenticacao": parametros.get("authcfg") or "",
            "cabecalhos": imagens.cabecalhos_da_fonte(parametros),
            "wkt_final": final.toWkt() if final is not None else None}


# ---- as escolhas da pessoa -------------------------------------------------------------------------------
def _combo(itens, atual, ao_mudar, nome):
    combo = QComboBox()
    combo.setAccessibleName(nome)
    combo.setMinimumContentsLength(8)
    for texto, dado, aceso in itens:
        combo.addItem(texto, dado)
        if not aceso:
            combo.model().item(combo.count() - 1).setEnabled(False)
    combo.setCurrentIndex([dado for _t, dado, _a in itens].index(atual))
    combo.activated.connect(lambda i: ao_mudar(combo.itemData(i)))
    return combo


def _campo(rotulo, editor, depois=None):
    linha = QHBoxLayout()
    linha.setSpacing(6)
    nome = QLabel(rotulo)
    nome.setObjectName("fmSuave")
    linha.addWidget(nome)
    linha.addWidget(editor, 1)
    if depois:
        resto = QLabel(depois)
        resto.setObjectName("fmSuave")
        linha.addWidget(resto)
    return linha


def escolhas(r, mudou):
    """O quadro com "Enviar como" ou "Área" e "Detalhe", ou None. `mudou({chave: valor})`
    é chamado fora do evento (a linha é refeita)."""
    plano = r["plano"]

    def avisar(novo):
        QTimer.singleShot(0, lambda: mudou(novo))

    quadro = QWidget()
    quadro.setObjectName("fmTransparente")
    coluna = QVBoxLayout(quadro)
    coluna.setContentsMargins(0, 0, 0, 0)
    coluna.setSpacing(5)
    r["campo_detalhe"] = None
    if plano["mostra_como"]:
        itens = [(textos.RELEVO_OPCAO, imagens.RELEVO, plano["relevo_aceso"]),
                 (textos.RELEVO_OPCAO_IMAGEM, imagens.IMAGEM, True)]
        if plano["como"] is None:
            itens.insert(0, ("", None, True))
        coluna.addLayout(_campo(textos.RELEVO_COMO, _combo(
            itens, plano["como"], lambda v: v and avisar({"como": v}), textos.RELEVO_COMO)))
    elif plano["area"]:
        itens = [(textos.IMAGEM_TELA_ATUAL, imagens.TELA, True)]
        if not r["mundo"]:
            itens.append((textos.IMAGEM_INTEIRA, imagens.INTEIRA, True))
        coluna.addLayout(_campo(textos.IMAGEM_AREA, _combo(
            itens, plano["area"], lambda v: avisar({"area": v}), textos.IMAGEM_AREA)))
        if plano["detalhe"] is not None:
            campo = QLineEdit(imagens.numero(plano["detalhe"]))
            campo.setAccessibleName("%s, %s" % (textos.IMAGEM_DETALHE, textos.IMAGEM_METROS))
            campo.setMinimumWidth(48)
            r["campo_detalhe"] = campo

            def digitou():
                if campo.isModified():
                    campo.setModified(False)
                    # vazio ou texto que não é número: volta ao detalhe sugerido
                    avisar({"detalhe": imagens.ler_detalhe(campo.text())})

            campo.editingFinished.connect(digitou)
            coluna.addLayout(_campo(textos.IMAGEM_DETALHE, campo, textos.IMAGEM_METROS))
    else:
        quadro.deleteLater()
        return None
    return quadro
