# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.11 M1..M3: guardas de fonte do painel e da ponte (o QGIS não roda no pytest).

A decisão está no núcleo (test_mapas.py, test_mapas_servidor.py); aqui se confere
que o painel e a ponte usam aquelas decisões e o caminho decidido (QgsTask, um por
vez, grupo Mapas só leitura, serviço online fora)."""
import io
import os

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _ler(*partes):
    with io.open(os.path.join(RAIZ, *partes), encoding="utf-8") as f:
        return f.read()


PAINEL = _ler("forestmap", "ui", "painel.py")
PONTE = _ler("forestmap", "qgis_ponte", "mapas_qgis.py")
CAMADAS = _ler("forestmap", "qgis_ponte", "camadas.py")


def _funcao(texto, nome):
    trecho = texto[texto.index("def %s" % nome):]
    fim = trecho.find("\n    def ", 1)
    return trecho if fim < 0 else trecho[:fim]


def test_m1_cartao_mostra_os_mapas():
    assert "mapas.texto_mapas(p.get(\"mapas\"), p.get(\"mapas_bytes\"))" in _funcao(PAINEL, "_cartao")


def test_m2_abrir_baixa_em_segundo_plano_um_por_vez():
    assert "self._abrir_mapas(p)" in _funcao(PAINEL, "abrir_projeto")
    abrir = _funcao(PAINEL, "_abrir_mapas")
    assert "mapas.decidir_mapa(" in abrir and "self._enfileirar(" in abrir
    assert "mapas.SEM_NUVEM" in abrir and "self._sem_nuvem[pid].append" in abrir
    plano = _funcao(PAINEL, "_em_segundo_plano")
    assert "mapas_qgis.TarefaFuncao(" in plano and "taskManager().addTask(" in plano
    assert "_ocupado" not in plano                         # transferência não trava o painel
    fila = _funcao(PAINEL, "_enfileirar")
    assert "if not self._trabalhando:" in fila             # um por vez
    baixar = _funcao(PAINEL, "_baixar_mapa")
    assert "mapas.cabe_no_disco(" in baixar and "baixar_arquivo(" in baixar
    assert baixar.count("self._proximo()") >= 4            # todo caminho segue a fila


def test_m2_mapas_no_grupo_mapas_so_leitura_abaixo_das_vetoriais():
    assert "grupo_projeto.addGroup(textos.GRUPO_MAPAS)" in PONTE      # addGroup = no fim do grupo
    adicionar = _funcao(PONTE, "adicionar_mapa")
    assert "setReadOnly(True)" in adicionar and "textos.SO_LEITURA" in adicionar
    assert "PROP_MAPA_SHA" in adicionar


def test_m2_rede_so_https_do_armazenamento_e_sem_redirecionar_para_fora():
    pedido = _funcao(PONTE, "_pedido")
    assert "mapas.url_de_arquivo_permitida(url)" in pedido and "SameOriginRedirectPolicy" in pedido
    assert "ignoreSslErrors" not in PONTE


def test_confere_o_tipo_real_antes_de_abrir():
    por = _funcao(PAINEL, "_por_no_qgis")
    assert por.index("mapas.preparar_para_abrir(") < por.index("mapas_qgis.leitor_permitido(") \
        < por.index("mapas_qgis.adicionar_mapa(")
    assert PAINEL.count("mapas_qgis.adicionar_mapa(") == 1      # nenhum outro caminho abre mapa
    assert "textos.MAPA_TIPO_INESPERADO" in por


def test_m3_servico_online_nunca_aparece_e_raster_marcado():
    linhas = _funcao(PAINEL, "_linhas_de_raster")
    assert "mapas.enviavel(" in linhas
    assert "if not pode and motivo != mapas.MOTIVO_GRANDE_DEMAIS:\n                continue" in linhas
    desenho = _funcao(PAINEL, "_desenhar_raster")
    assert "pode = marcada = self._pode_enviar()" in desenho
    assert "return bool(self.tela.envio_ligado)" in _funcao(PAINEL, "_pode_enviar")
    assert "textos.MAPA_SERA_GEOTIFF" in desenho and "textos.MAPA_GRANDE_DEMAIS" in desenho


def test_m3_envio_converte_e_sobe_em_partes_em_segundo_plano():
    envio = _funcao(PAINEL, "_enviar_raster")
    assert "mapas_qgis.converter_para_geotiff(" in envio and "enviar_partes(" in envio
    # 0.1.16: pela conta da CHAVE, nunca pela que está escolhida na tela
    assert "self._cliente_de(pid).pedir_envio(" in envio and "self._cliente_de(pid).confirmar_envio(" in envio
    assert "self.cliente." not in envio and "self.cliente." not in _funcao(PAINEL, "_baixar_mapa")
    assert "except NuvemRecusou" in envio and envio.count("self._em_segundo_plano(") == 2
    assert "COMPRESS=DEFLATE" in PONTE


def test_atualizar_compara_so_vetoriais_e_nao_perde_camada_da_pessoa():
    assert "ponte.camadas_vetoriais_do_projeto(pid)" in _funcao(PAINEL, "atualizar_projeto")
    fechar = CAMADAS[CAMADAS.index("def fechar_projeto"):CAMADAS.index("def projetos_abertos")]
    assert "raiz.insertLayer(0, camada)" in fechar and "not camada.customProperty(PROP_PROJETO)" in fechar


def test_encerrar_cancela_a_tarefa():
    encerrar = _funcao(PAINEL, "encerrar")
    assert "self._tarefa.cancel()" in encerrar and "self._encerrado = True" in encerrar
