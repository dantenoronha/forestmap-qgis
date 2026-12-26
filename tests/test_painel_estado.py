# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""Parte F — decisões de tela (sem Qt) e o exemplo do modo demonstração."""
import datetime

from ajuda import Contador, F, base_pontos, copia, info_pontos, ponto
from forestmap.nucleo import exemplo, gpkg, painel_estado as pe
from forestmap.nucleo.cliente import Cliente, CofreMemoria
from forestmap.nucleo.comparar import EstadoCamada, InfoCamada, comparar
from forestmap.nucleo.lote import RegistroEnvio
from forestmap.nucleo.servidor_falso import ServidorFalso

HOJE = datetime.date(2026, 12, 11)


def test_decidir_tela():
    assert pe.decidir_tela(None).nome == pe.TELA_A
    t = pe.decidir_tela({"estado": "liberado"})
    assert t.nome == pe.TELA_PRINCIPAL and t.envio_ligado and t.assinante and t.faixa is None
    t = pe.decidir_tela({"estado": "soBaixar", "assinatura_fim": "2026-11-30", "baixar_ate": "2027-02-28"})
    assert t.nome == pe.TELA_PRINCIPAL and not t.envio_ligado and not t.assinante
    assert t.faixa == ("Sua assinatura terminou em 30/11/2026. Seus dados ficam disponíveis para baixar "
                       "até 28/02/2027.")
    assert pe.decidir_tela({"estado": "fechado"}).nome == pe.TELA_C
    assert pe.decidir_tela({"estado": "teste"}).nome == pe.TELA_C          # desconhecido = fechado


def test_conta_do_campo_ve_o_texto_do_profissional():
    """0.1.9 (app 1.195.0): o plugin é só do Profissional."""
    t = pe.decidir_tela({"estado": "so_profissional"})
    assert t.nome == pe.TELA_C and t.so_profissional and not t.envio_ligado
    titulo, t1, t2, botao, url = pe.textos_da_tela_c(t)
    assert t1 == ("O plugin do ForestMap faz parte do plano Profissional. Assine o "
                  "Profissional para conectar este computador.")
    assert (botao, url, t2) == ("Ver planos", "https://forestmapgeo.com.br/conta", "")
    # a conta fechada continua com a tela C de sempre
    assert pe.textos_da_tela_c(pe.decidir_tela({"estado": "fechado"}))[3] == "Como assinar"
    assert "Campo" not in pe.textos_da_tela_c(pe.decidir_tela({"estado": "fechado"}))[1]


def test_datas():
    assert pe.formatar_data("2026-11-30") == "30/11/2026"
    assert pe.formatar_data(None) == "—"
    assert pe.quando("2026-12-11T17:31:00", HOJE) == "hoje 17:31"
    assert pe.quando("2026-12-10T16:05:00-04:00", HOJE) == "ontem 16:05"
    assert pe.quando("2026-12-02T10:00:00", HOJE) == "02/12/2026"


def test_contagens_na_ordem_do_mockup():
    c = {"pontos": 14, "trilhas": 2, "areas": 3, "parcelas": 3, "arvores": 126, "linhas": 0}
    assert pe.texto_contagens(c) == "14 pontos · 2 caminhos · 3 áreas · 3 parcelas · 126 árvores"
    assert pe.texto_contagens({"pontos": 1, "arvores": 1}) == "1 ponto · 1 árvore"


def test_busca_sem_acento_e_ordem():
    ps = [{"id": "s", "nome": "Sem projeto", "sem_projeto": True, "atualizado_em": "2026-12-11"},
          {"id": "a", "nome": "Talhão 12", "atualizado_em": "2026-12-10"},
          {"id": "b", "nome": "Fazenda", "atualizado_em": "2026-12-11"}]
    assert [p["id"] for p in pe.ordenar_projetos(ps)] == ["b", "a", "s"]
    assert [p["id"] for p in pe.filtrar_projetos(ps, "talhao")] == ["a"]
    assert len(pe.filtrar_projetos(ps, "  ")) == 3


def test_mudou():
    assert not pe.mudou({"hash": "abc"}, None)
    assert not pe.mudou({"hash": "ABC"}, {"hash": "abc"})
    assert pe.mudou({"hash": "def"}, {"hash": "abc"})


# ---- situação da camada ---------------------------------------------------------
def _res(atuais, est=None, **kw):
    return comparar(info_pontos(**kw), base_pontos(), atuais, est or EstadoCamada(), Contador())


def test_situacoes():
    reg = RegistroEnvio()
    texto, estilo = pe.situacao_camada(_res(copia(base_pontos()) + [F(9, ponto(-55, -11))]), reg, "k", HOJE)
    assert texto == "Ainda não enviado · 1 nova" and estilo == pe.ESTILO_PENDENTE
    texto, _ = pe.situacao_camada(_res(copia(base_pontos())), reg, "k", HOJE)
    assert texto == "Sem mudanças"
    texto, _ = pe.situacao_camada(_res(copia(base_pontos()), protegida=True), reg, "k", HOJE)
    assert texto == "Evidência de campo · não é enviada"
    texto, estilo = pe.situacao_camada(_res(copia(base_pontos()), tipo_geom="Polygon"), reg, "k", HOJE)
    assert texto.startswith("Não pode ser enviada") and estilo == pe.ESTILO_AVISO


def test_situacao_depois_do_envio():
    reg = RegistroEnvio(aceitos={"L1": {"hora": "2026-12-11T18:20:00", "camadas": ["k"]}})
    texto, estilo = pe.situacao_camada(_res(copia(base_pontos())), reg, "k", HOJE)
    assert texto == "✓ Enviado · na sua conta · hoje 18:20" and estilo == pe.ESTILO_OK
    atuais = copia(base_pontos())
    atuais[0].atributos["nome"] = "x"
    del atuais[1]
    texto, _ = pe.situacao_camada(_res(atuais), reg, "k", HOJE)
    assert texto == "Alterada depois do envio · 1 alterada · 1 apagada"
    texto, _ = pe.situacao_camada(_res(atuais), reg, "k", HOJE, aguardando=True)
    assert texto == "Não enviado · tentar de novo"
    reg.aceitos["L1"].update(situacao="aplicado_com_conflito", conflitos=1)   # P4 D1: registro antigo
    reg = RegistroEnvio.de_dict(reg.para_dict())
    texto, estilo = pe.situacao_camada(_res(copia(base_pontos())), reg, "k", HOJE)
    assert texto == "✓ Enviado · na sua conta · hoje 18:20" and estilo == pe.ESTILO_OK


def test_situacao_f09_sem_identidade():
    atuais = [F(f.fid, f.geom, **f.atributos_proprios()) for f in base_pontos()]
    texto, _ = pe.situacao_camada(_res(atuais, tem_coluna_fm_id=False), RegistroEnvio(), "k", HOJE)
    assert texto == "Sem a coluna fm_id · só vai como camada nova"


def test_situacao_camada_do_usuario():
    r = comparar(InfoCamada("u", "Talhões", "Point"), None, [F(1, ponto(-55, -11))], EstadoCamada(), Contador())
    assert pe.situacao_camada(r, RegistroEnvio(), "u", HOJE)[0] == "Ainda não enviado · 1 nova"


# ---- modo demonstração ------------------------------------------------------------
def test_exemplo_monta_os_projetos(tmp_path):
    srv = ServidorFalso()
    exemplo.preparar(srv, str(tmp_path), HOJE)
    assert [p["id"] for p in srv.projetos] == ["demo-fazenda", "demo-talhao", "demo-vistoria", "sem_projeto"]
    camadas = dict((c["tabela"], c) for c in gpkg.listar_camadas(str(tmp_path / "demo-fazenda.gpkg")))
    assert set(camadas) == {"pontos", "trilhas", "areas", "parcelas", "arvores"}
    assert [t for t, c in sorted(camadas.items()) if c["protegida"]] == ["arvores", "parcelas", "trilhas"]
    # P1b Q-11: no QGIS a área não pode ficar por cima de ponto e trilha
    ordem = [c["tabela"] for c in gpkg.ordem_desenho(gpkg.listar_camadas(str(tmp_path / "demo-fazenda.gpkg")))]
    assert ordem == ["arvores", "pontos", "trilhas", "parcelas", "areas"]
    cli = Cliente(srv, CofreMemoria(), "0.1.0", "3.40")
    cli.conectar_por_codigo(srv.gerar_codigo_reserva(), "PC")
    dados, etag = cli.baixar_gpkg("demo-fazenda")
    assert dados[:16] == b"SQLite format 3\x00"


def test_exemplo_e_deterministico_e_simular_muda_o_hash(tmp_path):
    a = exemplo.camadas_exemplo(1, 3, 1, 1, 1, 5)
    b = exemplo.camadas_exemplo(1, 4, 1, 1, 1, 5)
    ids = lambda cs, t: [f["fm_id"] for c in cs if c["tabela"] == t for f in c["feicoes"]]  # noqa: E731
    assert ids(b, "pontos")[:3] == ids(a, "pontos")       # acrescentar não troca os ids antigos
    assert ids(b, "areas") == ids(a, "areas")
    srv = ServidorFalso()
    exemplo.preparar(srv, str(tmp_path), HOJE)
    antes = [p["hash"] for p in srv.projetos if p["id"] == "demo-fazenda"][0]
    exemplo.simular_celular(srv, str(tmp_path))
    depois = [p for p in srv.projetos if p["id"] == "demo-fazenda"][0]
    assert depois["hash"] != antes and depois["contagens"]["pontos"] == 15


def test_religar_a_demonstracao_nao_mostra_mudou(tmp_path):
    """P1c O-3: religar o plugin refaz o servidor falso; o cartão de um projeto já aberto
    só pode dizer "mudou" se o .gpkg do servidor for outro que a cópia-base guardada."""
    import time
    from forestmap.nucleo.copia_base import CopiaBase
    srv1 = ServidorFalso()
    exemplo.preparar(srv1, str(tmp_path / "srv1"), HOJE)
    cli = Cliente(srv1, CofreMemoria(), "0.1.0", "3.40")
    cli.conectar_por_codigo(srv1.gerar_codigo_reserva(), "PC")
    dados, etag = cli.baixar_gpkg("demo-fazenda")
    copia_local = CopiaBase(str(tmp_path / "perfil"))
    copia_local.gravar_base("demo-fazenda", dados, "Fazenda Exemplo", etag)
    time.sleep(1.1)                                   # religou depois de um tempo, em outro dia
    srv2 = ServidorFalso()
    exemplo.preparar(srv2, str(tmp_path / "srv2"), HOJE + datetime.timedelta(days=1))
    p = [x for x in srv2.projetos if x["id"] == "demo-fazenda"][0]
    assert not pe.mudou(p, copia_local.ler_manifesto("demo-fazenda"))
    exemplo.simular_celular(srv2, str(tmp_path / "srv2"))
    p = [x for x in srv2.projetos if x["id"] == "demo-fazenda"][0]
    assert pe.mudou(p, copia_local.ler_manifesto("demo-fazenda"))   # e quando muda de verdade, avisa


def test_marcacao_inicial_das_camadas():
    """Camada com mudanças começa marcada. 0.1.13 (decisão 46): o antigo caso O-1
    ("outro projeto -> desmarcada") saiu: essa camada nem entra na lista
    (coberto em test_camada_de_outro_projeto_nao_entra_no_envio)."""
    com_mudanca = _res(copia(base_pontos()) + [F(9, ponto(-55, -11))])
    sem_mudanca = _res(copia(base_pontos()))
    protegida = _res(copia(base_pontos()) + [F(9, ponto(-55, -11))], protegida=True)
    da_pessoa = comparar(InfoCamada("u", "Talhões", "Point"), None, [F(1, ponto(-55, -11))], EstadoCamada(),
                         Contador())
    m = pe.marcacao_inicial
    assert m(True, com_mudanca) == (True, True)       # volta ao próprio projeto
    assert m(True, da_pessoa) == (True, True)         # camada da pessoa (ou de projeto apagado, E1)
    assert m(True, sem_mudanca) == (False, False)
    assert m(True, protegida) == (False, False)
    assert m(False, com_mudanca) == (False, False)    # envio desligado (E)
    assert m(True, None) == (False, False)


def test_camada_de_outro_projeto_nao_entra_no_envio():
    """0.1.13 D1/D2/E1: camada aberta de OUTRO projeto do ForestMap não aparece na
    aba Enviar (já está na conta: enviar duplicaria)."""
    entra = pe.camada_entra_no_envio
    conta = ["demo-fazenda", "facul766", "sem_projeto"]
    assert not entra("demo-fazenda", "facul766", conta, True)      # outro projeto -> fora
    assert entra("facul766", "facul766", conta, True)              # mesmo projeto -> dentro
    assert entra(None, "facul766", conta, True)                    # camada da pessoa -> dentro
    assert entra("", "facul766", conta, False)
    assert entra(None, None, conta, True)                          # da pessoa indo a projeto novo
    assert not entra("sem_projeto", "facul766", conta, True)       # "Sem projeto" indo para Facul -> fora
    assert entra("sem_projeto", "sem_projeto", conta, True)
    assert not entra("facul766", "sem_projeto", conta, True)
    assert not entra("facul766", None, conta, True)                # projeto novo: as do outro projeto ficam fora
    # E1: projeto apagado no app
    assert entra("apagado", "facul766", conta, True)               # lista carregada -> volta como da pessoa
    assert not entra("apagado", "facul766", [], False)             # lista NÃO carregada (rede) -> fora
    assert not entra("apagado", "facul766", conta, False)
    # "sem_projeto" conta como existente sempre, mesmo fora da lista
    assert not entra("sem_projeto", "facul766", ["facul766"], True)
    assert pe.camada_orfa("apagado", conta, True) and not pe.camada_orfa("facul766", conta, True)
    assert not pe.camada_orfa(None, conta, True) and not pe.camada_orfa("sem_projeto", [], True)


def test_p4_lote_antigo_com_conflito_aparece_como_aplicado(tmp_path):
    """P4 D1: vale a última mudança. Lote que o servidor ainda devolve como
    "aplicado_com_conflito" (registro antigo) aparece como aplicado: "Enviado",
    sem aviso de conflito, e não é mais consultado."""
    from forestmap.nucleo.lote import limpar_apos_atualizar, situacao_do_lote
    srv = ServidorFalso()
    cli = Cliente(srv, CofreMemoria(), "0.1.0", "3.40")
    cli.conectar_por_codigo(srv.gerar_codigo_reserva(), "PC")
    corpo = {"versao_formato": 1, "id_lote": "L-conf", "destino": {"projeto_id": "demo-fazenda"},
             "camadas": [{"fm_layer_id": "pontos", "mudancas": []}]}
    reg = RegistroEnvio(aceitos={
        "L-velho": {"hora": "2026-12-11T09:00:00", "camadas": ["k"], "situacao": "aplicado"},
        "L-conf": {"hora": "2026-12-11T10:00:00", "camadas": ["k"], "situacao": "recebido"}})
    assert pe.lotes_para_consultar(reg) == ["L-conf"]
    srv.lotes["L-conf"] = {"id_lote": "L-conf", "situacao": "aplicado_com_conflito", "ordem": 1, "conflitos": 2,
                           "corpo": corpo}
    reg.aceitos["L-conf"]["situacao"] = situacao_do_lote(cli.situacao_lote("L-conf"))
    assert reg.aceitos["L-conf"]["situacao"] == "aplicado"
    assert pe.lotes_para_consultar(reg) == []
    limpar_apos_atualizar(EstadoCamada(), ["L-velho", "L-conf"])        # depois de Atualizar
    texto, estilo = pe.situacao_camada(_res(copia(base_pontos())), reg, "k", HOJE)
    assert texto == "✓ Enviado · na sua conta · hoje 10:00" and estilo == pe.ESTILO_OK
    assert not hasattr(pe, "ESTILO_CONFLITO") and not hasattr(pe, "conflitos_pendentes")


def test_demonstracao_lembra_o_servidor_depois_de_sincronizar_e_religar(tmp_path):
    """P1c O-3 (achado no QGIS): depois de "Simular celular sincronizando" e Atualizar,
    religar o plugin refazia o servidor do zero (14 pontos) e o cartão dizia "mudou"
    contra a cópia-base de 15. O servidor da demonstração guarda o estado na pasta."""
    from forestmap.nucleo.copia_base import CopiaBase
    pasta = str(tmp_path / "servidor")
    srv1 = ServidorFalso()
    exemplo.preparar(srv1, pasta, HOJE)
    exemplo.simular_celular(srv1, pasta, agora_iso="2026-12-11T10:00:00")
    p1 = [x for x in srv1.projetos if x["id"] == "demo-fazenda"][0]
    cli = Cliente(srv1, CofreMemoria(), "0.1.0", "3.40")
    cli.conectar_por_codigo(srv1.gerar_codigo_reserva(), "PC")
    dados, etag = cli.baixar_gpkg("demo-fazenda")
    local = CopiaBase(str(tmp_path / "perfil"))
    local.gravar_base("demo-fazenda", dados, "Fazenda Exemplo", etag)
    srv2 = ServidorFalso()                                         # religou o plugin
    exemplo.preparar(srv2, pasta, HOJE + datetime.timedelta(days=1))
    p2 = [x for x in srv2.projetos if x["id"] == "demo-fazenda"][0]
    assert p2["hash"] == p1["hash"] and p2["contagens"]["pontos"] == 15
    assert p2["atualizado_em"] == "2026-12-11T10:00:00"
    assert not pe.mudou(p2, local.ler_manifesto("demo-fazenda"))
    assert [x["id"] for x in srv2.projetos] == [x["id"] for x in srv1.projetos]


def test_destino_padrao_pelas_mudancas():
    """0.1.13 D3: "Vai para" sozinho = o projeto aberto que tem camada alterada;
    nenhum ou mais de um com mudança -> o aberto mais recente (regra de antes)."""
    ps = pe.ordenar_projetos([
        {"id": "antigo", "atualizado_em": "2026-12-01T10:00"},
        {"id": "recente", "atualizado_em": "2026-12-16T10:00"},
        {"id": "fechado", "atualizado_em": "2026-12-17T10:00"},
        {"id": "sem_projeto", "sem_projeto": True}])
    d = pe.destino_padrao
    assert d(ps, set(), []) is None                                         # nenhum aberto
    assert d(ps, {"antigo"}, []) == "antigo"                                # 1 aberto
    assert d(ps, {"antigo", "recente"}, []) == "recente"                    # 2 sem mudança: mais recente
    assert d(ps, {"antigo", "recente"}, ["antigo"]) == "antigo"             # só o antigo mudou
    assert d(ps, {"antigo", "recente"}, ["antigo", "recente"]) == "recente"  # os 2 mudaram: mais recente
    assert d(ps, {"sem_projeto", "antigo"}, ["sem_projeto"]) == "sem_projeto"
    assert d(ps, {"fora-da-lista"}, ["fora-da-lista"]) is None              # aberto que a conta não tem


def test_0_1_14_iniciais_do_menu_da_conta():
    assert pe.iniciais("Dante Noronha") == "DN"
    assert pe.iniciais("Dante Noronha de Mello Franco") == "DF"        # primeira e última palavra
    assert pe.iniciais("Anderson") == "A"                               # um nome só
    assert pe.iniciais("", "anderson@exemplo.com") == "A"               # sem nome: e-mail
    assert pe.iniciais(None, None) == "?"
    assert pe.iniciais("  érica   ávila ") == "ÉÁ"                      # acentos ficam
    assert pe.iniciais("Ícaro") == "Í"


def test_0_1_14_data_do_cartao_com_e_sem_aparelho():
    ta = pe.texto_atualizado
    assert ta("2026-12-13", "Galaxy A11", HOJE) == "Atualizado 13/12/2026 · Galaxy A11"
    assert ta("2026-12-13", None, HOJE) == "Atualizado 13/12/2026"          # nada de "· —"
    assert ta("2026-12-13", "  ", HOJE) == "Atualizado 13/12/2026"
    assert ta("2026-12-11T17:31:00", "", HOJE) == "Atualizado hoje 17:31"
    assert ta("ontem", "Galaxy A11", HOJE) == "Data indisponível"
    assert ta(None, None, HOJE) == "Data indisponível"


def test_0_1_14_linha_de_contagens_com_icones():
    itens = pe.itens_de_contagem({"pontos": 44, "linhas": 3, "areas": 1, "trilhas": 2, "arvores": 0})
    assert itens == [("ponto", "44 pontos"), ("linha", "3 linhas"), (None, "2 caminhos"), ("area", "1 área")]
    assert pe.itens_de_contagem({"pontos": 0, "areas": 0}) == []            # nunca "0 pontos"
    assert pe.itens_de_contagem(None) == []
    assert pe.itens_de_contagem({"pontos": "x", "parcelas": 1}) == [(None, "1 parcela")]


def test_0_1_14_busca_sem_resultado_e_diferente_de_lista_vazia():
    assert pe.estado_da_lista(0, 0, "") == pe.LISTA_VAZIA
    assert pe.estado_da_lista(0, 0, "faz") == pe.LISTA_VAZIA                # sem projeto nenhum: o aviso de sempre
    assert pe.estado_da_lista(4, 0, "zzz") == pe.LISTA_SEM_RESULTADO
    assert pe.estado_da_lista(4, 4, "  ") == pe.LISTA_OK
    assert pe.estado_da_lista(4, 1, "faz") == pe.LISTA_OK


def test_0_1_14_camada_no_grupo_novo_entra_so_no_proprio_destino():
    """N2: camada da pessoa dentro do grupo do projeto novo X (origem "novo:<chave>")
    só aparece quando o "Vai para" é X; nunca vira "órfã" (E1 não vale para ela)."""
    entra = pe.camada_entra_no_envio
    conta = ["facul766", "sem_projeto"]
    x = pe.PREFIXO_GRUPO_NOVO + "novo_Fazenda Nova"
    assert entra(x, x, conta, True)
    assert not entra(x, "facul766", conta, True)
    assert not entra(x, "sem_projeto", conta, True)
    assert not entra(x, pe.PREFIXO_GRUPO_NOVO + "novo_Outra", conta, True)
    assert not pe.camada_orfa(x, conta, True)
    assert entra(None, x, conta, True)                              # camada solta da pessoa: D2
    assert not entra("facul766", x, conta, True)                    # do Facul indo ao projeto novo: fora


# ---- 0.1.15 I3/J1: filtros e ordem ------------------------------------------------------
def _lista_i3():
    return [
        {"id": "a", "nome": "Zé do Brejo", "atualizado_em": "2026-12-10", "mapas": 2, "hash": "h1"},
        {"id": "b", "nome": "Ábaco Norte", "atualizado_em": "2026-12-15", "mapas": 0, "hash": "h2"},
        {"id": "c", "nome": "fazenda camilotti", "atualizado_em": "2026-12-12", "hash": "h3"},
        {"id": "s", "nome": "Sem projeto", "sem_projeto": True, "atualizado_em": "2026-12-16", "mapas": 1},
        {"id": "d", "nome": "Estância", "atualizado_em": "2026-12-01", "mapas": "x", "hash": "h4"},
    ]


def test_0_1_15_com_mudancas_so_abertos_ou_pilula_mudou():
    projetos = _lista_i3()
    manifestos = {"a": {"hash": "h1"}, "b": {"hash": "velho"}, "c": None}
    # "a" aberto com camada mudada; "b" tem a pílula "mudou"; "d" mudado mas FECHADO não conta
    assert pe.com_mudancas(projetos, {"a", "c"}, {"a", "d"}, manifestos) == {"a", "b"}
    assert pe.com_mudancas(projetos, set(), set(), {}) == set()


def test_0_1_15_contagens_por_filtro_ignoram_a_busca():
    projetos = _lista_i3()
    n = pe.contagens_por_filtro(projetos, {"a", "c"}, {"a"})
    assert n == {"todos": 5, "abertos": 2, "mudancas": 1, "mapas": 2}     # "x" em mapas não conta
    assert pe.contagens_por_filtro([], set(), set()) == {"todos": 0, "abertos": 0, "mudancas": 0, "mapas": 0}


def _ids(lista):
    return [p["id"] for p in lista]


def test_0_1_15_cada_filtro():
    projetos = _lista_i3()
    abertos, mudancas = {"a", "c", "s"}, {"c"}
    assert _ids(pe.lista_mostrada(projetos, "", "todos", "recentes", abertos, mudancas)) == ["b", "c", "a", "d", "s"]
    assert _ids(pe.lista_mostrada(projetos, "", "abertos", "recentes", abertos, mudancas)) == ["c", "a", "s"]
    assert _ids(pe.lista_mostrada(projetos, "", "mudancas", "recentes", abertos, mudancas)) == ["c"]
    assert _ids(pe.lista_mostrada(projetos, "", "mapas", "recentes", abertos, mudancas)) == ["a", "s"]
    # filtro desconhecido (configuração estragada) = Todos
    assert _ids(pe.lista_mostrada(projetos, "", "??", "recentes", abertos, mudancas)) == ["b", "c", "a", "d", "s"]


def test_0_1_15_filtro_combinado_com_a_busca():
    projetos = _lista_i3()
    assert _ids(pe.lista_mostrada(projetos, "ze", "mapas", "recentes", set(), set())) == ["a"]
    assert _ids(pe.lista_mostrada(projetos, "ze", "abertos", "recentes", {"b"}, set())) == []
    assert _ids(pe.lista_mostrada(projetos, "NORTE", "todos", "nome", set(), set())) == ["b"]


def test_0_1_15_ordem_por_nome_sem_acento_nem_caixa_e_sem_projeto_no_fim():
    projetos = _lista_i3()
    assert _ids(pe.lista_mostrada(projetos, "", "todos", "nome", set(), set())) == ["b", "d", "c", "a", "s"]
    assert pe.chave_do_nome("Ábaco") < pe.chave_do_nome("abelha") < pe.chave_do_nome("Estância")


def test_0_1_15_sem_projeto_sempre_por_ultimo_mesmo_o_mais_recente():
    projetos = _lista_i3()
    for ordem in ("recentes", "nome"):
        assert pe.lista_mostrada(projetos, "", "todos", ordem, set(), set())[-1]["id"] == "s"


def test_0_1_15_filtro_vazio_tem_texto_proprio():
    assert pe.estado_da_lista(5, 0, "", "mudancas") == pe.LISTA_FILTRO_VAZIO
    assert pe.estado_da_lista(5, 0, "abc", "mudancas") == pe.LISTA_SEM_RESULTADO   # a busca manda
    assert pe.estado_da_lista(5, 0, "", "todos") == pe.LISTA_OK
    assert pe.estado_da_lista(0, 0, "", "mudancas") == pe.LISTA_VAZIA
    assert pe.estado_da_lista(5, 2, "", "mapas") == pe.LISTA_OK


# ---- 0.1.15 I1: o card que mostra as camadas --------------------------------------------
def _gpkg_do_exemplo(tmp_path):
    caminho = str(tmp_path / "fazenda.gpkg")
    gpkg.gravar_gpkg(caminho, exemplo.camadas_exemplo(7, 3, 1, 2, 1, 4))
    return caminho


def test_0_1_15_linhas_do_card_montadas_do_gpkg_listado(tmp_path):
    tabelas = gpkg.ordem_desenho(gpkg.listar_camadas(_gpkg_do_exemplo(tmp_path)))
    assert len(tabelas) >= 4
    abertas = {tabelas[0]["tabela"]: {"n": 3}, tabelas[-1]["tabela"]: {"n": 2}}
    linhas = pe.linhas_de_camadas(tabelas, abertas)
    assert [lin["tabela"] for lin in linhas] == [c["tabela"] for c in tabelas]     # ordem de desenho
    assert [lin["aberta"] for lin in linhas] == [True] + [False] * (len(tabelas) - 2) + [True]
    assert linhas[0]["info"] == {"n": 3} and linhas[1]["info"] is None
    assert all(lin["icone"] in ("ponto", "linha", "area") for lin in linhas)
    protegidas = [lin["tabela"] for lin in linhas if lin["protegida"]]
    assert protegidas and set(protegidas) == set(c["tabela"] for c in tabelas if c["protegida"])
    # a cópia sumiu: as camadas abertas continuam no card
    assert [lin["tabela"] for lin in pe.linhas_de_camadas([], {"pontos": {"nome": "Pontos"}})] == ["pontos"]


def test_0_1_15_tabelas_escolhidas():
    camadas = [{"tabela": "pontos"}, {"tabela": "linhas"}, {"tabela": "areas"}]
    assert pe.tabelas_escolhidas(camadas, {"pontos", "linhas", "areas"}) is None       # todas = abre como sempre
    assert pe.tabelas_escolhidas(camadas, {"areas", "pontos"}) == ["pontos", "areas"]   # ordem da lista
    assert pe.tabelas_escolhidas(camadas, set()) == []                                 # botão desligado
    assert pe.tabelas_escolhidas(camadas, {"outra"}) == []


def test_0_1_15_atualizar_reabre_as_mesmas_camadas():
    todas = [{"tabela": "pontos"}, {"tabela": "linhas"}, {"tabela": "areas"}]
    assert pe.tabelas_para_reabrir(todas, ["pontos", "linhas", "areas"]) is None
    assert pe.tabelas_para_reabrir(todas, ["areas", "pontos"]) == ["pontos", "areas"]
    assert pe.tabelas_para_reabrir(todas, []) is None                  # tirou todas do grupo = todas
    assert pe.tabelas_para_reabrir([], ["pontos"]) is None


def test_0_1_15_extensao_somada():
    caixas = [(0, 0, 10, 10), None, (5, -5, 20, 2), (float("nan"), 0, 1, 1), (3, 3, 1, 1), ("x", 0, 1, 1)]
    assert pe.somar_extensoes(caixas, margem=0) == (0.0, -5.0, 20.0, 10.0)
    x0, y0, x1, y1 = pe.somar_extensoes([(0, 0, 10, 20)])
    assert (x0, y0, x1, y1) == (-0.5, -1.0, 10.5, 21.0)                  # margem de 5%
    assert pe.somar_extensoes([(4, 4, 4, 4)]) == (4.0, 4.0, 4.0, 4.0)    # um ponto só
    assert pe.somar_extensoes([]) is None and pe.somar_extensoes([None]) is None


def test_0_1_15_camada_nao_aberta_nao_entra_na_comparacao():
    """Projeto aberto com uma camada que a pessoa não abriu: só as abertas são lidas e
    comparadas; a que ficou de fora NUNCA vira "apagada"."""
    tabelas = [{"tabela": "pontos", "tipo_geom": "Point"}, {"tabela": "areas", "tipo_geom": "Polygon"}]
    linhas = pe.linhas_de_camadas(tabelas, {"pontos": {"n": 2}})
    assert pe.tabelas_que_comparam(linhas) == ["pontos"]
    base = base_pontos()
    estado = EstadoCamada()
    r = comparar(info_pontos(), base, copia(base), estado)
    assert not r.tem_mudancas()                     # a aberta sem mudança: nada a enviar
    assert pe.marcacao_inicial(True, r) == (False, False)


# ---- 0.1.15 I2/J2/J4: menu ⋮ ------------------------------------------------------------
def test_0_1_15_itens_do_menu_por_estado():
    assert pe.itens_do_menu(True) == ["aproximar", "mostrar", "escolher", "atualizar", None, "web", "salvar", None,
                                      "fechar"]
    assert pe.itens_do_menu(False) == ["abrir", "escolher", None, "web", "salvar"]
    from forestmap.nucleo import textos
    for item in pe.itens_do_menu(True) + pe.itens_do_menu(False):
        assert item is None or textos.MENU_ITENS[item]
    assert textos.MENU_ITENS["salvar"] == "Salvar cópia (.gpkg)…" and textos.MENU_ITENS["fechar"] == "Fechar do QGIS"


def test_0_1_15_mostrar_ou_ocultar_todas_alterna():
    assert pe.mostrar_todas([True, True]) is False          # todas visíveis -> oculta
    assert pe.mostrar_todas([True, False]) is True          # alguma escondida -> mostra todas
    assert pe.mostrar_todas([False, False]) is True
    assert pe.mostrar_todas([]) is True


def test_0_1_15_endereco_do_forestmap_web_com_e_sem_id():
    assert pe.endereco_web({"id": "abc123"}) == "https://forestmapgeo.com.br/conta/#projetos/abc123"
    assert pe.endereco_web({"id": "a b/c#d"}) == "https://forestmapgeo.com.br/conta/#projetos/a%20b%2Fc%23d"
    assert pe.endereco_web({"id": "sem_projeto", "sem_projeto": True}) == (
        "https://forestmapgeo.com.br/conta/#projetos/sem-projeto")
    assert pe.endereco_web({"nome": "sem id"}) == "https://forestmapgeo.com.br/conta/"
    assert pe.endereco_web(None) == "https://forestmapgeo.com.br/conta/"
    assert all(pe.endereco_web(p).startswith("https://forestmapgeo.com.br/") for p in ({"id": "x"}, {}))


def test_0_1_15_aviso_de_mudancas_nao_enviadas_ao_salvar_copia():
    assert pe.titulo_salvar_copia("Fazenda", True) == "As mudanças ainda não enviadas não entram nesta cópia."
    assert pe.titulo_salvar_copia("Fazenda", False) == "Salvar cópia de Fazenda"


# ---- 0.1.15 I4/J8: atalhos no QGIS --------------------------------------------------------
def test_0_1_15_quem_mostra_enviar_ao_forestmap():
    assert pe.pode_enviar_ao_forestmap(True, True, None, False)                # camada da pessoa
    assert not pe.pode_enviar_ao_forestmap(True, True, "p1", False)            # de um projeto do ForestMap
    assert not pe.pode_enviar_ao_forestmap(True, True, "sem_projeto", False)
    assert not pe.pode_enviar_ao_forestmap(True, True, None, True)             # travada (trilha, inventário)
    assert not pe.pode_enviar_ao_forestmap(False, True, None, False)           # raster
    assert not pe.pode_enviar_ao_forestmap(True, False, None, False)           # camada quebrada
    assert not pe.pode_enviar_ao_forestmap(True, True, None, False, so_leitura=True)


def test_0_1_15_destinos_do_submenu():
    projetos = [{"id": "a", "nome": "Faz. Camilotti"}, {"id": "s", "nome": "Sem projeto", "sem_projeto": True},
                {"id": "b", "nome": "Lotes Alisson"}]
    itens = pe.destinos_do_atalho(projetos, [{"nome": "Rascunho"}])
    assert [r for r, _d in itens] == ["Faz. Camilotti", "Lotes Alisson", "Rascunho", "", "Sem projeto",
                                      "Projeto novo…"]
    assert [d for _r, d in itens] == [{"projeto_id": "a"}, {"projeto_id": "b"}, {"novo_projeto_nome": "Rascunho"},
                                      None, {"sem_projeto": True}, "novo"]
    # sem a lista carregada (painel ainda não aberto): só Sem projeto e Projeto novo…
    assert pe.destinos_do_atalho([], []) == [("Sem projeto", {"sem_projeto": True}), ("Projeto novo…", "novo")]


def test_0_1_15_preparar_a_aba_marca_so_a_camada_e_nunca_envia():
    class Alvo(object):
        def __init__(self, linhas):
            self.linhas = dict(linhas)           # chave -> [pode, marcada]
            self.chamadas = []

        def escolher_destino(self, destino):
            self.chamadas.append(("destino", destino))

        def mostrar_aba_enviar(self):
            self.chamadas.append(("aba", "enviar"))

        def chaves_marcaveis(self):
            return [(k, v[0]) for k, v in self.linhas.items()]

        def marcar(self, chave, marcada):
            self.chamadas.append(("marcar", chave, marcada))
            self.linhas[chave][1] = marcada

        def enviar(self):
            raise AssertionError("o atalho nunca envia")

    alvo = Alvo({"qgis:nova": [True, False], "qgis:outra": [True, True], "fm:p1:trilhas": [False, False]})
    assert pe.aplicar_preparo(alvo, {"projeto_id": "p1"}, "qgis:nova") is True
    assert alvo.chamadas[:2] == [("destino", {"projeto_id": "p1"}), ("aba", "enviar")]
    assert alvo.linhas == {"qgis:nova": [True, True], "qgis:outra": [True, False], "fm:p1:trilhas": [False, False]}
    assert not [c for c in alvo.chamadas if c[0] not in ("destino", "aba", "marcar")]
    # camada sem nada a enviar para esse destino (caixa desligada): não marca, avisa
    alvo = Alvo({"qgis:nova": [False, False]})
    assert pe.aplicar_preparo(alvo, {"sem_projeto": True}, "qgis:nova") is False
    assert pe.marcacoes_do_preparo([("a", True), ("b", False)], "b") == {"a": False}


def test_0_1_15_ids_do_arrasto_da_arvore_do_qgis():
    xml = ('<!DOCTYPE layer_tree_model_data><layer_tree_model_data>'
           '<layer-tree-layer name="Nova camada" id="Nova_camada_1a2b" checked="Qt::Checked" expanded="1" '
           'source="C:/x.gpkg|layername=x" providerKey="ogr"><customproperties/></layer-tree-layer>'
           '</layer_tree_model_data>')
    assert pe.ids_do_arrasto(xml) == ["Nova_camada_1a2b"]
    assert pe.ids_do_arrasto(xml.encode("utf-8")) == ["Nova_camada_1a2b"]
    grupo = xml.replace("<layer-tree-layer", '<layer-tree-group name="G"><layer-tree-layer', 1)
    assert pe.ids_do_arrasto(grupo) == []                # grupo inteiro não
    assert pe.ids_do_arrasto("") == [] and pe.ids_do_arrasto(None) == []
