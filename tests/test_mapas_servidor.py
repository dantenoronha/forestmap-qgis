# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.11 M2/M3/M5: mapas pelo contrato (cliente + servidor falso + transferência)."""
import hashlib
import os

import pytest

from forestmap.nucleo import exemplo, geotiff_demo
from forestmap.nucleo import mapas as m
from forestmap.nucleo.cliente import Cliente, CofreMemoria, ErroRede, NuvemRecusou, SemAcesso
from forestmap.nucleo.copia_base import CopiaBase, ErroIntegridade
from forestmap.nucleo.servidor_falso import ServidorFalso
from forestmap.nucleo.transferencia import TransferenciaFalsa, baixar_arquivo, enviar_partes


def _conectado(srv=None):
    srv = srv or ServidorFalso()
    cli = Cliente(srv, CofreMemoria(), "0.1.11", "3.40")
    cli.conectar_por_codigo(srv.gerar_codigo_reserva(), "ESCRITORIO-01")
    return srv, cli


def _demo(tmp_path):
    srv = ServidorFalso()
    exemplo.preparar(srv, str(tmp_path / "servidor"))
    return _conectado(srv)


# ---- GeoTIFF da demonstração --------------------------------------------------------------
def test_geotiff_tem_georreferencia_em_4326():
    dados = geotiff_demo.geotiff(4, 3, 3, -55.0, -11.0, 0.5)
    e = geotiff_demo.ler_etiquetas(dados)
    assert e[256] == [4] and e[257] == [3] and e[277] == [3] and e[258] == [8, 8, 8] and e[262] == [2]
    assert e[33550][:2] == [0.5, 0.5] and e[33922][3:5] == [-55.0, -11.0]
    assert e[34735][-1] == 4326
    inicio, n = e[273][0], e[279][0]
    assert n == 4 * 3 * 3 and len(dados) == inicio + n
    assert geotiff_demo.ler_etiquetas(geotiff_demo.geotiff(2, 2, 1, 0, 0, 1))[262] == [1]
    with pytest.raises(ValueError):
        geotiff_demo.geotiff(2, 2, 2, 0, 0, 1)


# ---- demonstração: 2 mapas na nuvem + 1 que não está --------------------------------------
def test_demo_tem_dois_mapas_na_nuvem_e_um_sem(tmp_path):
    srv, cli = _demo(tmp_path)
    fazenda = [p for p in cli.projetos() if p["id"] == "demo-fazenda"][0]
    assert fazenda["mapas"] == 3 and fazenda["mapas_bytes"] > 0 and fazenda["mapas_hash"]
    assert m.texto_mapas(fazenda["mapas"], fazenda["mapas_bytes"]).startswith("3 mapas · ")
    lista = cli.mapas_do_projeto("demo-fazenda")
    decisoes = sorted((x["tipo"], m.decidir_mapa(x, False)) for x in lista)
    assert decisoes == [("geopdf", m.SEM_NUVEM), ("geotiff", m.BAIXAR), ("satelite", m.BAIXAR)]
    assert cli.mapas_do_projeto("demo-talhao") == []


def test_baixar_confere_sha_e_grava_no_nome_do_sha(tmp_path):
    srv, cli = _demo(tmp_path)
    orto = [x for x in cli.mapas_do_projeto("demo-fazenda") if x["tipo"] == "geotiff"][0]
    original = m.arquivo_original(orto)
    resposta = cli.url_para_baixar(original["sha256"])
    destino = str(tmp_path / "mapas" / m.nome_no_computador(original["sha256"], orto["tipo"]))
    baixar_arquivo(resposta["url"], destino, original["sha256"], TransferenciaFalsa(srv).baixar)
    with open(destino, "rb") as f:
        assert hashlib.sha256(f.read()).hexdigest() == original["sha256"]
    assert not os.path.exists(destino + ".parcial")


def test_sha_diferente_nao_fica_com_o_nome_certo(tmp_path):
    srv, cli = _demo(tmp_path)
    orto = [x for x in cli.mapas_do_projeto("demo-fazenda") if x["tipo"] == "geotiff"][0]
    sha = m.arquivo_original(orto)["sha256"]
    url = cli.url_para_baixar(sha)["url"]
    srv.blobs[sha] = b"outro conteudo"
    destino = str(tmp_path / "mapas" / (sha + ".tif"))
    with pytest.raises(ErroIntegridade):
        baixar_arquivo(url, destino, sha, TransferenciaFalsa(srv).baixar)
    assert not os.path.exists(destino) and not os.path.exists(destino + ".parcial")


def test_baixar_sha_fora_do_manifesto_ou_sem_nuvem_404(tmp_path):
    srv, cli = _demo(tmp_path)
    planta = [x for x in cli.mapas_do_projeto("demo-fazenda") if x["tipo"] == "geopdf"][0]
    for sha in (m.arquivo_original(planta)["sha256"], "c" * 64):
        with pytest.raises(Exception) as e:
            cli.url_para_baixar(sha)
        assert getattr(e.value, "codigo", None) == 404


def test_servidor_antigo_sem_rota_de_mapas_nao_quebra(tmp_path):
    srv, cli = _demo(tmp_path)
    srv.rota_de_mapas = False
    assert cli.mapas_do_projeto("demo-fazenda") == []
    assert "mapas" not in cli.projetos()[0]


def test_conta_fechada_403_e_sem_acesso(tmp_path):
    srv, cli = _demo(tmp_path)
    srv.conta["estado"] = "fechado"
    with pytest.raises(SemAcesso):
        cli.mapas_do_projeto("demo-fazenda")


# ---- enviar uma imagem do QGIS ------------------------------------------------------------
def _envio(caminho, projeto="demo-fazenda"):
    with open(caminho, "rb") as f:
        dados = f.read()
    return {"sha256": hashlib.sha256(dados).hexdigest(), "tamanho": len(dados),
            "nome": m.nome_do_envio("Orto QGIS", caminho), "tipo": m.tipo_do_envio(caminho), "projeto_id": projeto}


def _arquivo(tmp_path, tamanho=70):
    caminho = str(tmp_path / "orto.tif")
    with open(caminho, "wb") as f:
        f.write(bytes(range(256)) * (tamanho // 256) + bytes(tamanho % 256))
    return caminho


def test_envio_em_partes_que_volta_ao_celular(tmp_path):
    srv, cli = _demo(tmp_path)
    srv.tamanho_da_parte = 32
    caminho = _arquivo(tmp_path, 70)
    envio = _envio(caminho)
    pedido = cli.pedir_envio(envio)
    assert len(pedido["partes"]) == 3
    srv.falhar_partes = 1                           # a 1a parte cai uma vez: repete só ela
    progresso = []
    etags = enviar_partes(caminho, envio["tamanho"], pedido["tamanhoDaParte"], pedido["partes"],
                          TransferenciaFalsa(srv).enviar_parte, progresso.append)
    assert [e["numero"] for e in etags] == [1, 2, 3] and progresso[-1] == 100.0
    r = cli.confirmar_envio(envio, pedido["uploadId"], etags)
    assert r["ok"] and r["nome"] == "imported_pdfs/Orto QGIS_%s.tif" % envio["sha256"][:16]
    assert srv.pedidos[-1]["acao"] == "baixar" and srv.pedidos[-1]["projetoId"] == "demo-fazenda"
    # o mesmo arquivo de novo = jaGuardado, nada sobe
    assert cli.pedir_envio(envio).get("jaGuardado") is True
    # o celular importa e o mapa aparece no projeto (lista nova)
    srv.celular_importa_pedidos()
    assert any(x["arquivos"][0]["sha256"] == envio["sha256"] for x in cli.mapas_do_projeto("demo-fazenda"))


def test_parte_que_cai_sempre_desiste_sem_laco(tmp_path):
    srv, cli = _demo(tmp_path)
    srv.tamanho_da_parte = 32
    caminho = _arquivo(tmp_path, 40)
    envio = _envio(caminho)
    pedido = cli.pedir_envio(envio)
    srv.falhar_partes = 99
    with pytest.raises(ErroRede):
        enviar_partes(caminho, envio["tamanho"], 32, pedido["partes"], TransferenciaFalsa(srv).enviar_parte)
    assert srv.falhar_partes == 96                 # 3 tentativas e para


def test_cota_cheia_e_recusa_da_nuvem_nao_tela_c(tmp_path):
    srv, cli = _demo(tmp_path)
    srv.cota = 1
    with pytest.raises(NuvemRecusou) as e:
        cli.pedir_envio(_envio(_arquivo(tmp_path)))
    assert e.value.motivo == "cota"
    srv.conta["estado"] = "soBaixar"
    with pytest.raises(NuvemRecusou):
        cli.pedir_envio(_envio(_arquivo(tmp_path)))


def test_mais_de_4gb_413_e_formato(tmp_path):
    srv, cli = _demo(tmp_path)
    envio = _envio(_arquivo(tmp_path))
    with pytest.raises(Exception) as e:
        cli.pedir_envio(dict(envio, tamanho=4 * 1024 ** 3 + 1))
    assert e.value.codigo == 413
    with pytest.raises(Exception) as e:
        cli.pedir_envio(dict(envio, tipo="xyz"))
    assert e.value.codigo == 400


def test_partes_que_nao_batem_com_o_tamanho_recusa(tmp_path):
    caminho = _arquivo(tmp_path, 70)
    with pytest.raises(ValueError):
        enviar_partes(caminho, 70, 32, [{"numero": 1, "url": "x"}], lambda u, d: '"e"')


def test_copia_lembra_imagens_enviadas(tmp_path):
    copia = CopiaBase(str(tmp_path))
    assert copia.ler_mapas_enviados("demo-fazenda") == {}
    copia.gravar_mapas_enviados("demo-fazenda", {"k": {"sha": "a" * 64, "hora": "h"}})
    assert copia.ler_mapas_enviados("demo-fazenda")["k"]["hora"] == "h"
