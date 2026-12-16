# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.10 (F1): um 403 repetido não pode virar pedido sem fim (travava o QGIS).

O painel (ui/painel.py) segue o mesmo caminho do `PainelSemQt` abaixo:
atualizar_tela -> conta() -> carregar_projetos -> projetos(); qualquer erro vai a
_tratar_erro(erro, rota), que pergunta a painel_estado.ControleSemAcesso o que fazer.
Uma guarda de fonte confere que o painel continua usando esse caminho.
"""
import io
import os
import re

from forestmap.nucleo import painel_estado as pe
from forestmap.nucleo.cliente import Cliente, CofreMemoria, ErroServidor, Resposta, SemAcesso

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TETO = 50   # se passar disso, é o laço sem fim


class Transporte403(object):
    """Servidor falso que responde 403 a tudo (ou só fora de /conta)."""

    def __init__(self, conta_ok=False):
        self.pedidos = []
        self.conta_ok = conta_ok

    def enviar(self, pedido):
        self.pedidos.append(pedido.caminho)
        if len(self.pedidos) > TETO:
            raise RuntimeError("laço sem fim")
        if self.conta_ok and pedido.caminho.endswith("/conta"):
            return Resposta(200, b'{"estado":"liberado","email":"a@b.c"}')
        return Resposta(403, b'{"erro":"sem_acesso","estado":"fechado"}')


def _cliente(transporte):
    cofre = CofreMemoria()
    cofre.gravar({"chave": "k", "expira_ts": 10 ** 12, "renovacao": "r", "renovacao_expira_ts": 10 ** 12})
    return Cliente(transporte, cofre, "0.1.10", "3.40", relogio=lambda: 1000.0)


class PainelSemQt(object):
    """O mesmo fluxo do painel, sem Qt."""

    def __init__(self, cliente):
        self.cliente = cliente
        self.controle = pe.ControleSemAcesso()
        self.tela = None
        self.conta = None

    def atualizar_tela(self):
        try:
            self.conta = self.cliente.conta()
        except ErroServidor as erro:
            self._tratar_erro(erro, pe.ROTA_CONTA)
            return
        self.tela = pe.decidir_tela(self.conta)
        if self.tela.nome == pe.TELA_PRINCIPAL:
            self.carregar_projetos()

    def carregar_projetos(self):
        try:
            self.cliente.projetos()
        except ErroServidor as erro:
            self._tratar_erro(erro)
            return
        self.controle.deu_certo()

    def _tratar_erro(self, erro, rota=None):
        if isinstance(erro, SemAcesso):
            if self.controle.decidir(rota) == pe.ACAO_RECARREGAR_CONTA:
                self.atualizar_tela()
            else:
                self.tela = pe.tela_do_sem_acesso(erro.estado)


def test_decisao_pura():
    assert pe.tela_para_erro(pe.ROTA_CONTA, False) == pe.ACAO_TELA_C
    assert pe.tela_para_erro(pe.ROTA_CONTA, True) == pe.ACAO_TELA_C
    assert pe.tela_para_erro(None, False) == pe.ACAO_RECARREGAR_CONTA
    assert pe.tela_para_erro(None, True) == pe.ACAO_TELA_C
    c = pe.ControleSemAcesso()
    assert c.decidir(None) == pe.ACAO_RECARREGAR_CONTA
    assert c.decidir(None) == pe.ACAO_TELA_C
    c.deu_certo()
    assert c.decidir(None) == pe.ACAO_RECARREGAR_CONTA
    assert pe.tela_do_sem_acesso("so_profissional").so_profissional
    assert pe.tela_do_sem_acesso("fechado").nome == pe.TELA_C


def test_403_sempre_no_maximo_2_pedidos_e_tela_c():
    t = Transporte403()
    painel = PainelSemQt(_cliente(t))
    painel.carregar_projetos()               # 403 num pedido de fora da conta
    assert len(t.pedidos) <= 2
    assert t.pedidos == ["/qgis/projetos", "/qgis/conta"]
    assert painel.tela.nome == pe.TELA_C

    t2 = Transporte403()
    painel2 = PainelSemQt(_cliente(t2))
    painel2.atualizar_tela()                 # 403 na própria conta: tela C direto
    assert t2.pedidos == ["/qgis/conta"]
    assert painel2.tela.nome == pe.TELA_C


def test_conta_liberada_mas_projetos_403_para():
    """Servidor contraditório (conta liberada, projetos 403): para em tela C."""
    t = Transporte403(conta_ok=True)
    painel = PainelSemQt(_cliente(t))
    painel.atualizar_tela()
    assert t.pedidos == ["/qgis/conta", "/qgis/projetos", "/qgis/conta", "/qgis/projetos"]
    assert painel.tela.nome == pe.TELA_C


def test_reinjecao_sem_limite_volta_o_laco(monkeypatch):
    """Tirando o limite (sempre recarregar), o laço volta: o teste acima ficaria vermelho."""
    monkeypatch.setattr(pe, "tela_para_erro", lambda rota, ja: pe.ACAO_RECARREGAR_CONTA)
    t = Transporte403()
    painel = PainelSemQt(_cliente(t))
    try:
        painel.carregar_projetos()
        estourou = False
    except (RuntimeError, RecursionError):
        estourou = True
    assert estourou and len(t.pedidos) > 2


def test_painel_usa_o_controle():
    """Guarda de fonte: o painel não recarrega a conta sem perguntar ao controle."""
    with io.open(os.path.join(RAIZ, "forestmap", "ui", "painel.py"), encoding="utf-8") as f:
        fonte = f.read()
    bloco = fonte.split("elif isinstance(erro, SemAcesso):", 1)[1].split("elif isinstance", 1)[0]
    assert "self._sem_acesso.decidir(rota)" in bloco
    assert "ACAO_RECARREGAR_CONTA" in bloco
    assert "_mostrar_tela_c(" in bloco
    assert re.search(r"self\._tratar_erro\(erro, painel_estado\.ROTA_CONTA\)", fonte)
    assert "self._sem_acesso.deu_certo()" in fonte
