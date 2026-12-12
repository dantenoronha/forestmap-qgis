# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""Parte D — cliente contra o servidor falso (F01, F02, 401, 403, 413, 426, 429)."""
import pytest

from ajuda import Contador, F, base_pontos, copia, info_pontos, ponto
from forestmap.nucleo.cliente import (AtualizePlugin, Cliente, CofreMemoria, ErroRede, ErroServidor,
                                      FilaCheia, LimiteExcedido, SemAcesso, SemConexao, enviar_mudancas)
from forestmap.nucleo.comparar import EstadoCamada, comparar
from forestmap.nucleo.lote import RegistroEnvio, fixar_destino_novo, montar_lotes, situacao_do_lote
from forestmap.nucleo.servidor_falso import ServidorFalso


class Relogio(object):
    def __init__(self):
        self.t = 1_000_000.0

    def __call__(self):
        return self.t


@pytest.fixture
def mundo():
    relogio = Relogio()
    srv = ServidorFalso(relogio)
    srv.adicionar_projeto({"id": "p1", "nome": "Fazenda Exemplo", "atualizado_em": "2026-12-09T17:31:00",
                           "aparelho": "Galaxy A11", "contagens": {"pontos": 3}}, b"GPKG-FALSO")
    cli = Cliente(srv, CofreMemoria(), "0.1.0", "3.40.2", relogio)
    cli.conectar_por_codigo(srv.gerar_codigo_reserva(), "ESCRITORIO-01")
    return srv, cli, relogio


def test_conectado_lista_e_baixa(mundo):
    srv, cli, _ = mundo
    assert cli.conectado()
    assert cli.conta()["estado"] == "liberado"
    assert [p["id"] for p in cli.projetos()] == ["p1"]
    dados, etag = cli.baixar_gpkg("p1")
    assert dados == b"GPKG-FALSO" and len(etag) == 64
    assert cli.baixar_gpkg("p1", etag) == (None, etag)        # 304: não mudou


def test_cabecalhos_e_chave_no_pedido(mundo):
    srv, cli, _ = mundo
    pedidos = []
    original = srv.enviar

    def espiao(p):
        pedidos.append(p)
        return original(p)
    srv.enviar = espiao
    cli.conta()
    cab = pedidos[-1].cabecalhos
    assert cab["X-ForestMap-Plugin"] == "0.1.0" and cab["X-ForestMap-QGIS"] == "3.40.2"
    assert cab["Authorization"].startswith("Bearer ")
    assert pedidos[-1].tempo_limite == 30


# ---- 401: renova e repete uma vez ---------------------------------------------------
def test_401_renova_e_repete_uma_vez(mundo):
    srv, cli, _ = mundo
    srv.vencer_chaves_de_acesso()          # o servidor recusa a chave; o cliente acha que vale
    assert cli.conta()["estado"] == "liberado"
    rotas = [(m, c.split("/qgis")[1], cod) for m, c, cod in srv.historico[-3:]]
    assert rotas == [("GET", "/conta", 401), ("POST", "/renovar", 200), ("GET", "/conta", 200)]


def test_chave_vencida_no_relogio_renova_antes(mundo):
    srv, cli, relogio = mundo
    relogio.t += 3600
    cli.conta()
    assert [c for _m, c, _x in srv.historico[-2:]] == ["/qgis/renovar", "/qgis/conta"]


def test_renovacao_revogada_volta_ao_estado_a(mundo):
    srv, cli, _ = mundo
    srv.revogar_tudo()
    with pytest.raises(SemConexao):
        cli.conta()
    assert not cli.conectado()


def test_401_duas_vezes_nao_entra_em_laco(mundo):
    srv, cli, _ = mundo
    original = srv._autenticar
    srv._autenticar = lambda cab: None       # toda chave é recusada, mesmo a renovada
    with pytest.raises(SemConexao):
        cli.conta()
    srv._autenticar = original
    assert sum(1 for _m, c, _x in srv.historico if c == "/qgis/renovar") == 1


# ---- 403 / 426 / 429 --------------------------------------------------------------
def test_403_fechado(mundo):
    srv, cli, _ = mundo
    srv.conta["estado"] = "fechado"
    assert cli.conta()["estado"] == "fechado"
    with pytest.raises(SemAcesso) as e:
        cli.projetos()
    assert e.value.estado == "fechado"
    with pytest.raises(SemAcesso):
        cli.baixar_gpkg("p1")


def test_so_baixar_lista_e_baixa_mas_nao_envia(mundo):
    srv, cli, _ = mundo
    srv.conta.update(estado="soBaixar", assinatura_fim="2026-11-30", baixar_ate="2027-02-28")
    assert cli.projetos()
    assert cli.baixar_gpkg("p1")[0]
    lote = _lotes(1)[0]
    with pytest.raises(SemAcesso) as e:
        cli.enviar_lote(lote)
    assert e.value.estado == "soBaixar"


def test_426_atualize_o_plugin(mundo):
    srv, cli, _ = mundo
    srv.versao_minima = "0.2.0"
    with pytest.raises(AtualizePlugin):
        cli.conta()


def test_429_limite(mundo):
    srv, cli, _ = mundo
    srv.limite_pedidos = 0
    with pytest.raises(LimiteExcedido):
        cli.conta()


# ---- lotes -------------------------------------------------------------------------
def _comparador(n_novas, est, ids):
    def comparar_tudo():
        atuais = copia(base_pontos()) + [F(100 + i, ponto(-55 + i * 1e-4, -11)) for i in range(n_novas)]
        return [comparar(info_pontos(), base_pontos(), atuais, est, ids)]
    return comparar_tudo


def _lotes(n):
    est = EstadoCamada()
    return montar_lotes(_comparador(n, est, Contador())(), {"projeto_id": "p1"}, "PC", RegistroEnvio(),
                        "2026-12-11T10:00:00Z")


def _agora():
    return "2026-12-11T10:00:00Z"


def test_envio_normal(mundo):
    srv, cli, _ = mundo
    est, reg = EstadoCamada(), RegistroEnvio()
    r = enviar_mudancas(cli, _comparador(3, est, Contador()), {"projeto_id": "p1"}, "PC",
                        {"camada-pontos": est}, reg, _agora)
    assert r.completo and len(r.aceitos) == 1 and not r.repetidos
    assert srv.lotes[r.aceitos[0]]["situacao"] == "recebido"
    assert reg.pendentes == {}
    # nada mudou: o segundo envio não manda nada
    r2 = enviar_mudancas(cli, _comparador(3, est, Contador()), {"projeto_id": "p1"}, "PC",
                         {"camada-pontos": est}, reg, _agora)
    assert r2.completo and r2.aceitos == []
    assert len(srv.lotes) == 1


def test_f01_rede_cai_antes_fica_nao_enviado_e_reenvia_com_o_mesmo_id(mundo):
    srv, cli, _ = mundo
    est, reg, ids = EstadoCamada(), RegistroEnvio(), Contador()
    srv.falhar_proximos(1)
    r = enviar_mudancas(cli, _comparador(2, est, ids), {"projeto_id": "p1"}, "PC",
                        {"camada-pontos": est}, reg, _agora)
    assert isinstance(r.erro, ErroRede) and r.aceitos == []
    assert len(reg.pendentes) == 1 and not srv.lotes
    id_pendente = list(reg.pendentes.values())[0]["id_lote"]
    r2 = enviar_mudancas(cli, _comparador(2, est, ids), {"projeto_id": "p1"}, "PC",
                         {"camada-pontos": est}, reg, _agora)
    assert r2.completo and r2.aceitos == [id_pendente]
    assert list(srv.lotes) == [id_pendente]


def test_f01_resposta_perdida_depois_de_gravar_409_e_sucesso(mundo):
    srv, cli, _ = mundo
    est, reg, ids = EstadoCamada(), RegistroEnvio(), Contador()
    srv.cair_depois_de_gravar(1)
    r = enviar_mudancas(cli, _comparador(2, est, ids), {"projeto_id": "p1"}, "PC",
                        {"camada-pontos": est}, reg, _agora)
    assert isinstance(r.erro, ErroRede)
    assert len(srv.lotes) == 1                # o servidor gravou, o plugin não soube
    r2 = enviar_mudancas(cli, _comparador(2, est, ids), {"projeto_id": "p1"}, "PC",
                         {"camada-pontos": est}, reg, _agora)
    assert r2.completo and r2.repetidos == r2.aceitos and len(r2.aceitos) == 1
    assert len(srv.lotes) == 1                # nada duplicado
    assert est.enviado                        # virou "Enviado"


def test_f02_mesmo_lote_duas_vezes(mundo):
    srv, cli, _ = mundo
    lote = _lotes(2)[0]
    d1 = cli.enviar_lote(lote)
    d2 = cli.enviar_lote(lote)
    assert d1["situacao"] == "recebido" and not d1.get("ja_recebido")
    assert d2["ja_recebido"] and d2["ordem"] == d1["ordem"]
    assert len(srv.lotes) == 1


def test_413_divide_e_envia(mundo):
    srv, cli, _ = mundo
    srv.max_mudancas = 4
    est, reg = EstadoCamada(), RegistroEnvio()
    r = enviar_mudancas(cli, _comparador(10, est, Contador()), {"projeto_id": "p1"}, "PC",
                        {"camada-pontos": est}, reg, _agora)
    assert r.completo and r.dividiu
    assert len(r.aceitos) >= 3
    total = sum(len(c["mudancas"]) for lt in srv.lotes.values() for c in lt["corpo"]["camadas"])
    assert total == 10


def test_p4_lote_antigo_com_conflito_no_servidor_aparece_como_aplicado(mundo):
    """P4 D1: o Worker ainda pode devolver um registro antigo "aplicado_com_conflito";
    o plugin trata como "aplicado". A demonstração não cria mais conflito."""
    srv, cli, _ = mundo
    d = cli.enviar_lote(_lotes(1)[0])
    assert situacao_do_lote(cli.situacao_lote(d["id_lote"])) == "recebido"
    srv.lotes[d["id_lote"]].update(situacao="aplicado_com_conflito", conflitos=1)   # registro antigo
    assert situacao_do_lote(cli.situacao_lote(d["id_lote"])) == "aplicado"


def test_p4_demonstracao_sem_controle_de_conflito(mundo):
    srv, cli, _ = mundo
    assert not hasattr(srv, "conflitos_proximo_lote") and not hasattr(srv, "resolver_conflitos")
    d = cli.enviar_lote(_lotes(1)[0])
    assert "conflitos" not in cli.situacao_lote(d["id_lote"])
    srv.aplicar_todos()
    assert cli.situacao_lote(d["id_lote"])["situacao"] == "aplicado"


# ---- P3a: projeto novo (E6) e a ordem de conferência do servidor -----------------
def test_e6_projeto_novo_sem_id_e_recusado(mundo):
    srv, cli, _ = mundo
    lote = _lotes(1)[0]
    lote.conteudo["destino"] = {"novo_projeto_nome": "Fazenda Nova"}
    with pytest.raises(ErroServidor) as e:
        cli.enviar_lote(lote)
    assert e.value.codigo == 400 and e.value.dados == {"erro": "formato_invalido", "detalhe": "destino"}
    assert not srv.lotes


def test_e6_partes_e_reenvio_levam_o_mesmo_novo_projeto_id(mundo):
    """G1: o id do projeto novo é gerado UMA vez e guardado; as partes de um envio
    dividido (413) e o reenvio depois de a rede cair levam o MESMO id."""
    srv, cli, _ = mundo
    srv.max_mudancas = 4
    est, reg = EstadoCamada(), RegistroEnvio()
    guardado = {}
    destino, pid = fixar_destino_novo({"novo_projeto_nome": "Fazenda Nova"}, guardado.get("id"))
    guardado["id"] = pid
    srv.falhar_proximos(0)
    srv.cair_depois_de_gravar(0)
    comparador = _comparador(10, est, Contador())
    # 1ª tentativa: divide (413) e a rede cai depois da 1ª parte aceita
    original = srv.enviar
    contagem = {"lotes": 0}

    def cai_na_segunda_parte(p):
        if p.caminho.endswith("/lotes") and p.metodo == "POST":
            contagem["lotes"] += 1
            if contagem["lotes"] == 3:          # 1 = 413, 2 = parte 1, 3 = parte 2
                raise ErroRede("caiu")
        return original(p)
    srv.enviar = cai_na_segunda_parte
    r = enviar_mudancas(cli, comparador, destino, "PC", {"camada-pontos": est}, reg, _agora)
    assert isinstance(r.erro, ErroRede) and r.dividiu
    srv.enviar = original
    # reenvio: o plugin relê o id guardado
    destino2, pid2 = fixar_destino_novo({"novo_projeto_nome": "Fazenda Nova"}, guardado.get("id"))
    assert pid2 == pid
    r2 = enviar_mudancas(cli, comparador, destino2, "PC", {"camada-pontos": est}, reg, _agora,
                         limites={"max_mudancas": 2})
    assert r2.completo
    ids = set(lt["corpo"]["destino"]["novo_projeto_id"] for lt in srv.lotes.values())
    assert ids == {pid}
    total = sum(len(c["mudancas"]) for lt in srv.lotes.values() for c in lt["corpo"]["camadas"])
    assert total == 10                         # nada perdido, nada em dobro


def test_ordem_do_servidor_403_antes_de_413_e_de_400(mundo):
    """Mesma ordem do Worker: chave -> liberado (403) -> tamanho (413) -> estrutura (400)."""
    srv, cli, _ = mundo
    srv.conta["estado"] = "soBaixar"
    lixo = _lotes(1)[0]
    lixo.conteudo["versao_formato"] = 0
    with pytest.raises(SemAcesso):
        cli.enviar_lote(lixo)
    srv.conta["estado"] = "liberado"
    srv.max_bytes = 10
    with pytest.raises(ErroServidor) as e:
        cli.enviar_lote(lixo)
    assert e.value.codigo == 413 and e.value.dados["max_bytes"] == 10
    srv.max_bytes = 20 * 1024 * 1024
    with pytest.raises(ErroServidor) as e:
        cli.enviar_lote(lixo)
    assert e.value.codigo == 400 and e.value.dados["detalhe"] == "versao_formato"


def test_s1_fila_cheia_nao_divide_e_vira_erro_proprio(mundo):
    """413 "fila_cheia": dividir não adianta (é esperar o celular aplicar)."""
    srv, cli, _ = mundo
    srv.max_fila_lotes = 1
    assert cli.enviar_lote(_lotes(1)[0])["situacao"] == "recebido"
    with pytest.raises(FilaCheia) as e:
        cli.enviar_lote(_lotes(2)[0])
    assert e.value.dados == {"erro": "fila_cheia", "max_bytes": 200 * 1024 * 1024, "max_lotes": 1}
    est, reg = EstadoCamada(), RegistroEnvio()
    r = enviar_mudancas(cli, _comparador(3, est, Contador()), {"projeto_id": "p1"}, "PC",
                        {"camada-pontos": est}, reg, _agora)
    assert isinstance(r.erro, FilaCheia) and not r.dividiu
    srv.aplicar_todos()                                   # o celular aplicou: libera a fila
    r2 = enviar_mudancas(cli, _comparador(3, est, Contador()), {"projeto_id": "p1"}, "PC",
                         {"camada-pontos": est}, reg, _agora)
    assert r2.completo


def test_lote_responde_aplicado_em(mundo):
    srv, cli, relogio = mundo
    d = cli.enviar_lote(_lotes(1)[0])
    assert d["aplicado_em"] is None
    srv.aplicar_todos()
    s = cli.situacao_lote(d["id_lote"])
    assert s["situacao"] == "aplicado" and s["aplicado_em"].endswith("Z")


def test_desconectar_apaga_mesmo_sem_rede(mundo):
    srv, cli, _ = mundo
    srv.falhar_proximos(1)
    cli.desconectar()
    assert not cli.conectado()


def test_desconectar_revoga_no_servidor(mundo):
    srv, cli, _ = mundo
    renovacao = cli.cofre.ler()["renovacao"]
    cli.desconectar()
    assert srv._renovacoes[renovacao]["revogada"]
