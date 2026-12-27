# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""P1d — textos do painel com singular e plural de verdade."""
import re

from forestmap.nucleo import textos


def test_botao_enviar_singular_e_plural():
    assert textos.botao_enviar(1) == "Enviar mudanças de 1 camada"
    assert textos.botao_enviar(2) == "Enviar mudanças de 2 camadas"
    # P3a G3 (achado da revisão da P1d): nada marcado ou nada mudado = "Nada para enviar"
    assert textos.botao_enviar(0) == "Nada para enviar"
    assert textos.botao_enviar(2, tem_mudancas=False) == "Nada para enviar"
    assert textos.botao_enviar(1, tem_mudancas=True) == "Enviar mudanças de 1 camada"


def test_s1_aviso_de_estilo_ignorado_e_fila_cheia():
    assert textos.aviso_estilo_ignorado(["Pontos"]) == (
        "A simbologia de Pontos foi ignorada por segurança; a camada abriu com o estilo padrão.")
    assert textos.aviso_estilo_ignorado(["Pontos", "Áreas", "Pontos"]) == (
        "A simbologia de Pontos, Áreas foi ignorada por segurança; as camadas abriram com o estilo padrão.")
    assert textos.aviso_estilo_ignorado([]) == ""
    assert textos.ERRO_FILA_CHEIA == ("Há envios esperando o celular aplicar; abra o app no celular e "
                                      "tente de novo.")


def test_feicoes_recusadas_singular_e_plural():
    assert textos.feicoes_recusadas(1) == "1 feição não vai no envio:"
    assert textos.feicoes_recusadas(3) == "3 feições não vão no envio:"


def test_nenhum_texto_com_plural_entre_parenteses():
    valores = [v for k, v in vars(textos).items() if k.isupper() and isinstance(v, str)]
    assert valores
    assert [v for v in valores if re.search(r"\((s|es|ões|ns)\)", v)] == []


def test_p4_nenhum_texto_da_interface_fala_de_conflito():
    """P4 D1: vale a última mudança; a palavra não aparece em nenhum texto do painel."""
    valores = [v for k, v in vars(textos).items() if k.isupper() and isinstance(v, str)]
    valores += [v for k, v in vars(textos).items() if k.isupper() and isinstance(v, (list, tuple))
                for item in v for v in (item if isinstance(item, (list, tuple)) else (item,))
                if isinstance(v, str)]
    assert valores
    assert [v for v in valores if "conflit" in v.lower()] == []


# ---- 0.1.10 (F6): textos públicos certos -----------------------------------------
def _ler_raiz(*partes):
    import io
    import os
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with io.open(os.path.join(raiz, *partes), encoding="utf-8") as f:
        return f.read()


def _metadata():
    campos = {}
    for linha in _ler_raiz("forestmap", "metadata.txt").splitlines():
        if "=" in linha and not linha.startswith((" ", "\t")):
            k, v = linha.split("=", 1)
            campos[k.strip()] = v.strip()
    return campos


def test_sobre_fala_do_cofre_do_profissional_e_do_que_abre():
    s = textos.SOBRE_TEXTO
    assert "assinatura ativa" not in s
    assert "plano Profissional" in s and "teste grátis do Profissional" in s
    assert "cofre do próprio sistema" in s and "Nenhuma senha é digitada no QGIS" in s
    assert "pontos, linhas, áreas, caminhos, parcelas e árvores do inventário" in s
    assert "só para leitura" in s and "forestmapgeo.com.br" in s and "depois que você" in s
    assert "{versao}" in s


def test_link_de_assinar_igual_ao_ver_planos():
    assert textos.C_URL_ASSINAR == textos.SO_PRO_URL == "https://forestmapgeo.com.br/conta"


def test_metadata_publico():
    m = _metadata()
    about = m["about"]
    assert "active subscription" not in about
    assert "Professional plan" in about and "free trial" in about
    assert "operating system's own vault" in about and "not in the QGIS authentication database" in about
    assert "read-only" in about and "only after you connect" in about
    assert m["experimental"] == "False"
    assert m["homepage"] == "https://forestmapgeo.com.br/"
    # 0.1.18: imagem PNG/JPG com o sistema de coordenadas
    assert m["changelog"].startswith("0.1.18 - Images (PNG/JPG) open and are sent with their coordinate system")
    # 0.1.17: a árvore Substituta com a cor do app
    assert "\n    0.1.17 - Inventory trees marked as 'Substituta'" in _ler_raiz("forestmap", "metadata.txt")
    # 0.1.16: modo Equipe (seletor "Acervo de")
    assert ("\n    0.1.16 - Teams: whoever manages a team can choose whose account to "
            "open") in _ler_raiz("forestmap", "metadata.txt")
    assert "with separate local copies per account" in _ler_raiz("forestmap", "metadata.txt")
    # 0.1.15: painel mais interativo
    assert ("\n    0.1.15 - More interactive panel: project cards show their layers (choose "
            "which to open, show/hide, zoom); project menu (zoom, close, save a copy, "
            "open on the web); filters and sorting; settings; right-click 'Send to "
            "ForestMap' and drag a layer onto a project; visual fixes") in _ler_raiz("forestmap", "metadata.txt")
    # 0.1.14: visual novo e "Novo projeto"
    assert ("\n    0.1.14 - New panel look with the ForestMap identity; account menu; compact project cards; "
            "'New project' creates the project group in QGIS (the project reaches the account on the first "
            "send); destination shown before the layers") in _ler_raiz("forestmap", "metadata.txt")
    # 0.1.13: camadas de outro projeto fora da aba Enviar; destino pelas mudanças
    assert ("\n    0.1.13 - Send to phone: layers opened from another ForestMap project are no longer listed "
            "(they are already in the account, sending them would duplicate them); the destination now "
            "defaults to the open project that has changes") in _ler_raiz("forestmap", "metadata.txt")
    # 0.1.12: sem mudança de função (varredura de segredos do repositório)
    assert ("\n    0.1.12 - no functional change: code adjusted for the repository security scan (no secrets "
            "were involved); removed the obsolete supportsQt6 flag") in _ler_raiz("forestmap", "metadata.txt")
    assert "\n    0.1.11 - project maps" in _ler_raiz("forestmap", "metadata.txt")
    assert "\n    0.1.10 - fix: QGIS no longer keeps retrying" in _ler_raiz("forestmap", "metadata.txt")
    # 0.1.11 F6: agora os mapas aparecem no texto público
    assert "GeoTIFF" in about and "satellite" in about and "online basemaps are never" in about


def test_readmes_sem_assinatura_ativa():
    pt = _ler_raiz("README.md")
    en = _ler_raiz("README_en.md")
    assert "assinatura ativa" not in pt and "active subscription" not in en
    assert "cofre do próprio sistema" in pt and "operating system's own vault" in en
    assert "Profissional" in pt and "Professional" in en


def test_textos_da_demo_e_do_atualizar_em_textos_py():
    painel = _ler_raiz("forestmap", "ui", "painel.py")
    for texto in ("Atualizar mesmo assim?", "Simular celular sincronizando",
                  "aqui o navegador abriria", "o celular sincronizou"):
        assert texto not in painel
    assert textos.ATUALIZAR_MESMO_ASSIM == "Atualizar mesmo assim?"
    assert textos.DEMO_SIMULAR_CELULAR == "Simular celular sincronizando"
