# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.8 — a chave de acesso no cofre do PRÓPRIO sistema, nunca senha mestra;
sem cofre, só a memória da sessão; a chave da 0.1.7 migra só se o cofre do
QGIS já estiver aberto; o aviso da lista vazia com X."""
import sys

import pytest

from forestmap.nucleo import cofre_sistema as cs
from forestmap.nucleo import painel_estado, textos

CHAVES = {"chave": "a.b.c" * 40, "renovacao": "r" * 43, "expira_em": 1765000000}


def test_escolher_cofre_por_sistema():
    assert cs.escolher_cofre("win32", False) == "windows"
    assert cs.escolher_cofre("darwin", False) == "macos"
    assert cs.escolher_cofre("linux", True) == "linux"
    assert cs.escolher_cofre("linux", False) is None, "Linux sem chaveiro: sem cofre"
    assert cs.escolher_cofre("freebsd13", True) is None


class _Programa(object):
    """Um /usr/bin/security ou secret-tool de mentira, com memória."""

    def __init__(self):
        self.chamadas = []
        self.guardado = None

    def __call__(self, argumentos, entrada=None):
        self.chamadas.append((list(argumentos), entrada))
        texto = " ".join(argumentos)
        if argumentos[:2] == ["/usr/bin/security", "-i"]:
            hexa = entrada.split(" -X ")[1].strip()
            self.guardado = bytes.fromhex(hexa).decode("utf-8")
            return 0, ""
        if "find-generic-password" in texto or argumentos[:2] == ["secret-tool", "lookup"]:
            return (0, self.guardado + "\n") if self.guardado else (44, "")
        if argumentos[:2] == ["secret-tool", "store"]:
            self.guardado = entrada
            return 0, ""
        if "delete-generic-password" in texto or argumentos[:2] == ["secret-tool", "clear"]:
            self.guardado = None
            return 0, ""
        return 1, ""


@pytest.mark.parametrize("classe", [cs.CofreMac, cs.CofreLinux])
def test_mac_e_linux_guardam_le_e_apagam_sem_o_segredo_na_linha_de_comando(classe):
    prog = _Programa()
    cofre = classe(rodar=prog)
    assert cofre.ler() is None
    cofre.gravar(CHAVES)
    assert cofre.ler() == CHAVES
    segredo = CHAVES["renovacao"]
    formas = (segredo, segredo.encode("utf-8").hex())
    for argumentos, _ in prog.chamadas:
        linha = " ".join(argumentos)
        assert not any(f in linha for f in formas), "segredo (nem em hexa) nunca no argv"
    cofre.apagar()
    assert cofre.ler() is None
    assert cofre.persistente


def test_mac_recusou_gravar_vira_erro():
    with pytest.raises(cs.CofreFalhou):
        cs.CofreMac(rodar=lambda a, entrada=None: (1, "")).gravar(CHAVES)


def test_sem_cofre_vale_so_a_sessao_e_nada_vai_para_arquivo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    a, b = cs.CofreDaSessao(), cs.CofreDaSessao()
    a.gravar(CHAVES)
    assert b.ler() == CHAVES, "reabrir o painel na mesma sessão não perde"
    assert list(tmp_path.iterdir()) == []
    assert not a.persistente
    a.apagar()
    assert b.ler() is None


def test_cofre_do_sistema_sem_chaveiro_no_linux_e_o_da_sessao():
    nada = lambda a, entrada=None: (127, "")  # noqa: E731
    assert isinstance(cs.cofre_do_sistema(nada, "linux", tem_secret_tool=False), cs.CofreDaSessao)
    assert isinstance(cs.cofre_do_sistema(nada, "linux"), cs.CofreDaSessao), "sem secret-tool"
    assert isinstance(cs.cofre_do_sistema(nada, "linux", tem_secret_tool=True), cs.CofreLinux)
    assert isinstance(cs.cofre_do_sistema(nada, "darwin"), cs.CofreMac)


@pytest.mark.skipif(not sys.platform.startswith("win"), reason="Gerenciador de Credenciais só no Windows")
def test_windows_gerenciador_de_credenciais_de_verdade():
    cofre = cs.CofreWindows(alvo="ForestMap (QGIS) TESTE pytest")
    try:
        cofre.apagar()
        assert cofre.ler() is None
        cofre.gravar(CHAVES)
        assert cofre.ler() == CHAVES
        with pytest.raises(cs.CofreFalhou):
            cofre.gravar({"chave": "x" * (cs.TETO_DO_WINDOWS + 1)})
    finally:
        cofre.apagar()
    assert cofre.ler() is None


class _Novo(object):
    def __init__(self, falha=False):
        self.gravado, self.falha = None, falha

    def gravar(self, chaves):
        if self.falha:
            raise cs.CofreFalhou("x")
        self.gravado = chaves


def test_migracao_da_0_1_7():
    esquecidas = []
    esquecer = lambda: esquecidas.append(1)  # noqa: E731
    novo = _Novo()
    assert cs.migrar_chave_antiga(novo, lambda: CHAVES, esquecer) == "migrada"
    assert novo.gravado == CHAVES and esquecidas == [1]

    def sem_chave():
        raise LookupError

    assert cs.migrar_chave_antiga(_Novo(), sem_chave, esquecer) == "nada"
    assert esquecidas == [1], "sem chave antiga, nada é mexido"
    # cofre do QGIS fechado (ler devolve None): conecta de novo, sem pedir senha
    assert cs.migrar_chave_antiga(_Novo(), lambda: None, esquecer) == "conectar_de_novo"
    assert cs.migrar_chave_antiga(_Novo(falha=True), lambda: CHAVES, esquecer) == "conectar_de_novo"


def test_a_ponte_antiga_nunca_pede_a_senha_mestra():
    import pathlib
    raiz = pathlib.Path(cs.__file__).resolve().parents[1]
    codigo = "\n".join(p.read_text(encoding="utf-8") for p in raiz.rglob("*.py"))
    assert "setMasterPassword(" not in codigo


def test_textos_sem_senha_mestra_e_nota_por_sistema():
    valores = [v for k, v in vars(textos).items() if k.isupper() and isinstance(v, str)]
    assert [v for v in valores if "senha mestra" in v.lower()] == []
    assert "Gerenciador de Credenciais do Windows" in textos.nota_do_cofre("windows")
    assert "Chaves do macOS" in textos.nota_do_cofre("macos")
    assert textos.nota_do_cofre(None) == textos.A_SEM_COFRE


def test_aviso_da_lista_vazia_fecha_e_so_volta_se_a_lista_mudar():
    mostrar, fechado = painel_estado.aviso_de_vazio([], None)
    assert mostrar and fechado is None
    fechado = painel_estado.assinatura_da_lista([])       # a pessoa clicou no X
    assert painel_estado.aviso_de_vazio([], fechado) == (False, fechado)
    mostrar, fechado = painel_estado.aviso_de_vazio([{"id": "p1"}], fechado)
    assert not mostrar and fechado is None, "a lista mudou: a marca cai"
    assert painel_estado.aviso_de_vazio([], fechado)[0], "ficou vazia de novo: volta"
    assert not painel_estado.aviso_de_vazio([{"id": "p1"}], None)[0]
