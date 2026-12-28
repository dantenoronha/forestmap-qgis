# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.11 Parte F: consertos F2..F6 (funções puras + guardas de fonte do painel)."""
import io
import os

from forestmap.nucleo import painel_estado as pe
from forestmap.nucleo import textos
from forestmap.ui import estilo

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _ler(*partes):
    with io.open(os.path.join(RAIZ, *partes), encoding="utf-8") as f:
        return f.read()


PAINEL = _ler("forestmap", "ui", "painel.py")


# ---- F5: contagem ao lado da camada ------------------------------------------------
def test_contagem_singular_e_plural_por_geometria():
    assert pe.texto_camada_com_contagem("Talhões 2027", 4, "area") == "Talhões 2027 · 4 áreas"
    assert pe.texto_camada_com_contagem("Talhões 2027", 1, "area") == "Talhões 2027 · 1 área"
    assert pe.texto_camada_com_contagem("Marcos", 0, "ponto") == "Marcos · 0 pontos"
    assert pe.texto_camada_com_contagem("Estradas", 2, "linha") == "Estradas · 2 linhas"
    assert pe.texto_camada_com_contagem("Tabela", 3, None) == "Tabela · 3 itens"
    assert pe.texto_camada_com_contagem("Sem conta", None, "ponto") == "Sem conta"


def test_f5_botoes_e_aberto_verde():
    assert textos.BOTAO_CONFERIR_DE_NOVO == "Conferir de novo"
    assert "textos.BOTAO_CONFERIR_DE_NOVO, acao=self._calcular_envio" in PAINEL
    assert "textos.BOTAO_ATUALIZAR, acao=self._calcular_envio" not in PAINEL
    assert '_rotulo(textos.CARTAO_ABERTO, "fmAberto"' in PAINEL
    assert textos.CARTAO_ABERTO.startswith("✓")
    folha = estilo.folha("")
    assert "QLabel#fmAberto { color: %s" % estilo.VERDE in folha


def test_f5_aviso_de_erro_tem_x_e_icone_arredondado():
    assert "fmAvisoQuadro" in PAINEL and '_botao_fechar(lambda: self._mostrar_aviso(""))' in PAINEL
    assert "self.aviso_quadro.setVisible(bool(texto))" in PAINEL
    assert "addRoundedRect" in PAINEL and "setClipPath" in PAINEL
    assert "QFrame#fmAvisoQuadro" in estilo.folha("")


# ---- F3: Recarregar ao lado da busca -------------------------------------------------
def test_f3_recarregar_ao_lado_da_busca():
    assert textos.BOTAO_RECARREGAR == "Recarregar"
    trecho = PAINEL[PAINEL.index("def _montar_aba_projetos"):PAINEL.index("def _montar_aba_enviar")]
    assert "topo.addWidget(self.busca, 1)" in trecho
    assert "_botao(textos.BOTAO_RECARREGAR, acao=self.atualizar_tela)" in trecho


# ---- F4: painel ocupado com cursor de espera, liberado no finally ---------------------
def test_f4_ocupado_libera_no_finally():
    trecho = PAINEL[PAINEL.index("def _ocupado"):PAINEL.index("def _tratar_erro")]
    assert "setOverrideCursor" in trecho and "WaitCursor" in trecho
    assert "finally:" in trecho
    fim = trecho[trecho.index("finally:"):]
    assert "restoreOverrideCursor()" in fim and "setEnabled(True)" in fim


def test_f4_pedidos_curtos_passam_pelo_ocupado():
    for chamada in ("self.conta = self.cliente.conta()", "lista = self._lista_do_acervo()",
                    "self._cliente_de(pid).baixar_gpkg(contas.projeto_de(pid), hash_local)",
                    "enviar_mudancas(self._cliente_de(chave_destino)"):
        antes = PAINEL[:PAINEL.index(chamada)]
        ultima = antes.rstrip().splitlines()[-1].strip()
        assert ultima.startswith("with self._ocupado():") or "_ocupado" in antes[-200:], chamada


# ---- F2: cartão com altura pelo conteúdo -----------------------------------------------
def test_f2_cartao_nao_encolhe_abaixo_do_conteudo():
    trecho = PAINEL[PAINEL.index("def _cartao"):]
    trecho = trecho[:trecho.index("\n    def ")]
    assert 'enum(QSizePolicy, "Policy", "Minimum")' in trecho


# ---- F6: textos públicos com os mapas --------------------------------------------------
def test_f6_textos_publicos_falam_dos_mapas():
    s = textos.SOBRE_TEXTO
    assert "GeoPDF, GeoTIFF, satélite e relevo" in s and "vão ao celular" in s
    assert "Só o mapa de fundo do mundo todo não vai" in s        # 0.1.19
    pt, en = _ler("README.md"), _ler("README_en.md")
    assert "GeoPDF, GeoTIFF" in pt and "chegam ao celular" in pt
    assert "GeoPDF, GeoTIFF" in en and "sent to the phone" in en
