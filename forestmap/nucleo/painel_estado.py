# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""F — Decisões da tela que não precisam de Qt (testáveis com pytest).

Qual tela mostrar, textos de data, contagens, busca, "mudou" e a situação
de cada camada em "Enviar ao celular".
"""
import datetime
import re
import unicodedata

from . import contas, textos
from .lote import resumo

TELA_A = "A"                  # primeira vez / desconectado
TELA_C = "C"                  # sem assinatura
TELA_PRINCIPAL = "principal"  # (com faixa E quando soBaixar)

ESTILO_OK, ESTILO_ESPERA, ESTILO_PENDENTE, ESTILO_AVISO, ESTILO_NAO = (
    "ok", "espera", "pendente", "aviso", "nao")

_DATA = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?")


class Tela(object):
    def __init__(self, nome, faixa=None, envio_ligado=False, assinante=False,
                 so_profissional=False):
        self.nome = nome
        self.faixa = faixa
        self.envio_ligado = envio_ligado
        self.assinante = assinante
        # 0.1.9: conta do Campo — a tela C com o texto do plano Profissional.
        self.so_profissional = so_profissional


def textos_da_tela_c(tela):
    """(título, texto 1, texto 2, botão, endereço) da tela C. PURA."""
    if tela is not None and tela.so_profissional:
        return (textos.SO_PRO_TITULO, textos.SO_PRO_TEXTO, "",
                textos.SO_PRO_BOTAO, textos.SO_PRO_URL)
    return (textos.C_TITULO, textos.C_TEXTO1, textos.C_TEXTO2,
            textos.C_BOTAO_ASSINAR, textos.C_URL_ASSINAR)


def decidir_tela(conta):
    """A decisão é do servidor (D1); aqui só se traduz o estado em tela."""
    if not conta:
        return Tela(TELA_A)
    estado = conta.get("estado")
    if estado == "liberado":
        return Tela(TELA_PRINCIPAL, envio_ligado=True, assinante=True)
    if estado == "soBaixar":
        faixa = textos.E_FAIXA.format(fim=formatar_data(conta.get("assinatura_fim")),
                                      limite=formatar_data(conta.get("baixar_ate")))
        return Tela(TELA_PRINCIPAL, faixa=faixa, envio_ligado=False)
    if estado == "so_profissional":
        return Tela(TELA_C, so_profissional=True)
    return Tela(TELA_C)       # fechado, teste vencido, ou estado desconhecido


# ---- 0.1.10 (F1): "sem acesso" (403) nunca vira pedido sem fim ------------------
ROTA_CONTA = "conta"
ACAO_TELA_C = "tela_c"
ACAO_RECARREGAR_CONTA = "recarregar_conta"


def tela_para_erro(rota, ja_recarregou):
    """O que fazer com um 403. PURA.
    403 em /conta -> tela C direto (pedir a conta de novo daria o mesmo 403).
    403 em outro pedido -> recarrega a conta UMA vez; se repetir, tela C sem novo pedido."""
    if rota == ROTA_CONTA or ja_recarregou:
        return ACAO_TELA_C
    return ACAO_RECARREGAR_CONTA


class ControleSemAcesso(object):
    """Guarda se o painel já recarregou a conta por causa de um 403.
    Só volta a permitir recarregar depois que um pedido (fora /conta) der certo."""

    def __init__(self):
        self.recarregou = False

    def decidir(self, rota):
        acao = tela_para_erro(rota, self.recarregou)
        self.recarregou = acao == ACAO_RECARREGAR_CONTA
        return acao

    def deu_certo(self):
        self.recarregou = False


def tela_do_sem_acesso(estado):
    """Tela C para um 403, pelo estado que o servidor mandou. PURA."""
    return Tela(TELA_C, so_profissional=(estado == "so_profissional"))


def _partes(iso):
    m = _DATA.match(iso or "")
    if not m:
        return None
    ano, mes, dia = int(m.group(1)), int(m.group(2)), int(m.group(3))
    hora = int(m.group(4)) if m.group(4) else None
    minuto = int(m.group(5)) if m.group(5) else None
    return ano, mes, dia, hora, minuto


def formatar_data(iso):
    """'2026-11-30' -> '30/11/2026'; vazio/estranho -> '—'."""
    p = _partes(iso)
    if not p:
        return "—"
    return "%02d/%02d/%04d" % (p[2], p[1], p[0])


def quando(iso, hoje):
    """'hoje 17:31', 'ontem 16:05' ou '02/12/2026'. `hoje` é um datetime.date."""
    p = _partes(iso)
    if not p:
        return "—"
    data = datetime.date(p[0], p[1], p[2])
    hora = "%02d:%02d" % (p[3], p[4]) if p[3] is not None else ""
    if data == hoje:
        return textos.HOJE.format(hora=hora).strip()
    if data == hoje - datetime.timedelta(days=1):
        return textos.ONTEM.format(hora=hora).strip()
    return formatar_data(iso)


def texto_atualizado(iso, aparelho, hoje):
    """0.1.14: "Atualizado 13/12/2026" e, SÓ se houver aparelho, " · Galaxy A11".
    Data inválida -> "Data indisponível". PURA."""
    if _partes(iso) is None:
        return textos.CARTAO_SEM_DATA
    texto = textos.CARTAO_ATUALIZADO.format(quando=quando(iso, hoje))
    aparelho = (aparelho or "").strip()
    return textos.CARTAO_COM_APARELHO.format(texto=texto, aparelho=aparelho) if aparelho else texto


ICONE_DA_CONTAGEM = {"pontos": "ponto", "linhas": "linha", "areas": "area"}


def itens_de_contagem(contagens):
    """0.1.14: [(ícone ou None, "44 pontos")] só das contagens positivas, na ordem de
    textos.CONTAGENS; pontos, linhas e áreas com ícone, o resto só texto. PURA."""
    itens = []
    for chave, um, varios in textos.CONTAGENS:
        try:
            n = int((contagens or {}).get(chave) or 0)
        except (TypeError, ValueError):
            n = 0
        if n > 0:
            itens.append((ICONE_DA_CONTAGEM.get(chave), "%d %s" % (n, um if n == 1 else varios)))
    return itens


LISTA_VAZIA = "vazia"
LISTA_SEM_RESULTADO = "sem_resultado"
LISTA_OK = "ok"


LISTA_FILTRO_VAZIO = "filtro_vazio"


def estado_da_lista(total, mostrados, busca, filtro=None):
    """0.1.14: lista vazia (aviso de sempre) x busca sem resultado ("Nenhum projeto com
    esse nome." + "Limpar busca"). 0.1.15: sem busca, o filtro escolhido não tem nenhum
    projeto ("Nenhum projeto neste filtro." + "Ver todos"). PURA."""
    if not total:
        return LISTA_VAZIA
    if not mostrados and (busca or "").strip():
        return LISTA_SEM_RESULTADO
    if not mostrados and filtro not in (None, FILTRO_TODOS):
        return LISTA_FILTRO_VAZIO
    return LISTA_OK


def iniciais(nome, email=""):
    """0.1.14: as iniciais do botão da conta. "Dante Noronha" -> "DN" (primeira e
    última palavra), um nome só -> uma letra, sem nome -> primeira letra do e-mail. PURA."""
    palavras = [p for p in (nome or "").split() if p[:1].isalpha()]
    if palavras:
        letras = palavras[0][0] + (palavras[-1][0] if len(palavras) > 1 else "")
        return letras.upper()
    email = (email or "").strip()
    return email[:1].upper() if email[:1].isalnum() else "?"


def texto_contagens(contagens):
    partes = []
    for chave, um, varios in textos.CONTAGENS:
        n = int((contagens or {}).get(chave) or 0)
        if n:
            partes.append("%d %s" % (n, um if n == 1 else varios))
    return " · ".join(partes)


def _sem_acento(texto):
    nfkd = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower()


def filtrar_projetos(projetos, busca):
    alvo = _sem_acento(busca).strip()
    if not alvo:
        return list(projetos)
    return [p for p in projetos if alvo in _sem_acento(p.get("nome"))]


def ordenar_projetos(projetos):
    """Mais recente primeiro; "Sem projeto" sempre por último."""
    comuns = sorted([p for p in projetos if not p.get("sem_projeto")],
                    key=lambda p: p.get("atualizado_em") or "", reverse=True)
    return comuns + [p for p in projetos if p.get("sem_projeto")]


# ---- 0.1.15 I3/J1: filtros e ordem de "Meus projetos" ---------------------------------
FILTRO_TODOS, FILTRO_ABERTOS, FILTRO_MUDANCAS, FILTRO_MAPAS = "todos", "abertos", "mudancas", "mapas"
FILTROS = (FILTRO_TODOS, FILTRO_ABERTOS, FILTRO_MUDANCAS, FILTRO_MAPAS)
ORDEM_RECENTES, ORDEM_NOME = "recentes", "nome"


def tem_mapas(projeto):
    """J1: "Com mapas" = o projeto tem mapas na conta (mapas > 0)."""
    try:
        return int(projeto.get("mapas") or 0) > 0
    except (TypeError, ValueError):
        return False


def com_mudancas(projetos, abertos, com_camada_mudada, manifestos):
    """J1: ids dos projetos "Com mudanças": aberto no QGIS com camada alterada ainda não
    enviada (`com_camada_mudada`, a comparação da 0.1.13, feita só para os abertos) OU
    com a pílula "mudou" (a conta tem uma versão mais nova que a cópia). PURA.
    `manifestos`: {id: manifesto da cópia-base ou None}."""
    abertos = set(abertos or ())
    mudadas = set(com_camada_mudada or ()) & abertos
    saida = set()
    for p in projetos:
        pid = p.get("id")
        if pid in mudadas or mudou(p, (manifestos or {}).get(pid)):
            saida.add(pid)
    return saida


def _passa_no_filtro(p, filtro, abertos, mudancas):
    if filtro == FILTRO_ABERTOS:
        return p.get("id") in abertos
    if filtro == FILTRO_MUDANCAS:
        return p.get("id") in mudancas
    if filtro == FILTRO_MAPAS:
        return tem_mapas(p)
    return True


def contagens_por_filtro(projetos, abertos, mudancas):
    """I3: {filtro: quantidade} de toda a lista (a busca não muda os números). PURA."""
    abertos, mudancas = set(abertos or ()), set(mudancas or ())
    return dict((f, len([p for p in projetos if _passa_no_filtro(p, f, abertos, mudancas)])) for f in FILTROS)


def chave_do_nome(nome):
    """"Nome (A-Z)": sem acento e sem caixa."""
    return _sem_acento(nome).strip()


def lista_mostrada(projetos, busca, filtro, ordem, abertos, mudancas):
    """I3: filtro + busca + ordem, juntos. "Sem projeto" sempre por último; "Mais
    recentes" como antes (ordenar_projetos); "Nome (A-Z)" sem acento e sem caixa. PURA."""
    abertos, mudancas = set(abertos or ()), set(mudancas or ())
    filtro = filtro if filtro in FILTROS else FILTRO_TODOS
    lista = [p for p in filtrar_projetos(projetos, busca) if _passa_no_filtro(p, filtro, abertos, mudancas)]
    if ordem == ORDEM_NOME:
        comuns = sorted([p for p in lista if not p.get("sem_projeto")],
                        key=lambda p: (chave_do_nome(p.get("nome")), p.get("id") or ""))
        return comuns + [p for p in lista if p.get("sem_projeto")]
    return ordenar_projetos(lista)


# ---- 0.1.15 I1: o card que mostra as camadas -----------------------------------------
_ICONE_DA_FAMILIA = {"Point": "ponto", "LineString": "linha", "Polygon": "area"}


def icone_do_tipo(tipo_geom):
    """"ponto" | "linha" | "area" pelo tipo GeoJSON (Multi* conta igual); None = outro."""
    from .feicao import familia
    return _ICONE_DA_FAMILIA.get(familia(tipo_geom))


def linhas_de_camadas(tabelas_do_gpkg, abertas):
    """I1: as linhas do card de um projeto ABERTO. PURA.
    `tabelas_do_gpkg`: gpkg.listar_camadas da cópia de trabalho, na ordem de desenho.
    `abertas`: {tabela: info} das camadas do projeto DENTRO do grupo dele (camada fora
    do grupo não conta). Tabela que não foi aberta (a pessoa escolheu não abrir) vem
    com aberta=False (pode ser aberta depois). Camada aberta cuja tabela não está na
    lista (cópia sumiu) vem no fim, para nunca sumir do card.
    -> [{tabela, nome, icone, protegida, aberta, info}]"""
    abertas = dict(abertas or {})
    saida = []
    for c in tabelas_do_gpkg or []:
        tabela = c.get("tabela")
        saida.append({"tabela": tabela, "nome": c.get("nome") or tabela, "icone": icone_do_tipo(c.get("tipo_geom")),
                      "protegida": bool(c.get("protegida")), "aberta": tabela in abertas,
                      "info": abertas.pop(tabela, None)})
    for tabela, info in abertas.items():
        info = info or {}
        saida.append({"tabela": tabela, "nome": info.get("nome") or tabela, "icone": info.get("icone"),
                      "protegida": bool(info.get("protegida")), "aberta": True, "info": info})
    return saida


def tabelas_que_comparam(linhas):
    """Só as camadas ABERTAS entram na comparação e no envio: a que a pessoa não abriu
    não vira "apagada" (ela nem foi lida). PURA."""
    return [lin["tabela"] for lin in linhas if lin.get("aberta")]


def tabelas_escolhidas(camadas, marcadas):
    """I1 (projeto fechado): as tabelas marcadas, na ordem da lista; None quando TODAS
    estão marcadas (abre como sempre); [] = nada marcado (o botão fica desligado). PURA."""
    marcadas = set(marcadas or ())
    escolha = [c.get("tabela") for c in camadas or [] if c.get("tabela") in marcadas]
    if camadas and len(escolha) == len(camadas):
        return None
    return escolha


def tabelas_para_reabrir(tabelas_do_gpkg, abertas):
    """Atualizar um projeto aberto: com TODAS as camadas abertas reabre todas (as novas
    da conta entram); com só algumas, reabre as mesmas; nenhuma no grupo (a pessoa tirou
    todas) = todas. PURA. -> None | [tabelas]"""
    todas = [c.get("tabela") for c in tabelas_do_gpkg or []]
    abertas = set(abertas or ()) & set(todas)
    if not todas or not abertas or set(todas) <= abertas:
        return None
    return [t for t in todas if t in abertas]


def somar_extensoes(caixas, margem=0.05):
    """I1: a extensão de várias camadas (já no SRC do mapa) somada, com uma pequena
    margem. Caixa vazia, invertida ou com número estranho fica de fora. PURA.
    [(xmin, ymin, xmax, ymax)] -> (xmin, ymin, xmax, ymax) | None"""
    validas = []
    for caixa in caixas or []:
        try:
            x0, y0, x1, y1 = [float(v) for v in caixa]
        except (TypeError, ValueError):
            continue
        if any(v != v or v in (float("inf"), float("-inf")) for v in (x0, y0, x1, y1)):
            continue
        if x1 < x0 or y1 < y0:
            continue
        validas.append((x0, y0, x1, y1))
    if not validas:
        return None
    x0 = min(c[0] for c in validas)
    y0 = min(c[1] for c in validas)
    x1 = max(c[2] for c in validas)
    y1 = max(c[3] for c in validas)
    dx, dy = (x1 - x0) * margem, (y1 - y0) * margem
    return (x0 - dx, y0 - dy, x1 + dx, y1 + dy)


# ---- 0.1.15 I2: o menu ⋮ de cada projeto ---------------------------------------------
MENU_ABRIR, MENU_APROXIMAR, MENU_MOSTRAR, MENU_ESCOLHER, MENU_ATUALIZAR = (
    "abrir", "aproximar", "mostrar", "escolher", "atualizar")
MENU_WEB, MENU_SALVAR, MENU_FECHAR = "web", "salvar", "fechar"
SEPARADOR = None


def itens_do_menu(aberto):
    """I2: os itens do ⋮ (None = linha separadora). PURA.
    Aberto: Aproximar, Mostrar ou ocultar todas, Escolher camadas, Atualizar | ForestMap
    Web, Salvar cópia | Fechar do QGIS. Fechado: Abrir no QGIS, Escolher camadas |
    ForestMap Web, Salvar cópia."""
    if aberto:
        return [MENU_APROXIMAR, MENU_MOSTRAR, MENU_ESCOLHER, MENU_ATUALIZAR, SEPARADOR, MENU_WEB, MENU_SALVAR,
                SEPARADOR, MENU_FECHAR]
    return [MENU_ABRIR, MENU_ESCOLHER, SEPARADOR, MENU_WEB, MENU_SALVAR]


def mostrar_todas(visiveis):
    """ "Mostrar ou ocultar todas": todas visíveis -> oculta todas; senão mostra todas.
    -> True = mostrar. PURA."""
    visiveis = list(visiveis or [])
    return not (visiveis and all(visiveis))


def titulo_salvar_copia(nome, mudancas_nao_enviadas):
    """J2: a janela de salvar avisa em UMA linha quando o projeto aberto tem mudanças
    ainda não enviadas (elas não entram: a cópia é a versão da conta). PURA."""
    if mudancas_nao_enviadas:
        return textos.SALVAR_COPIA_AVISO
    return textos.SALVAR_COPIA_TITULO.format(nome=nome)


URL_CONTA = "https://forestmapgeo.com.br/conta/"
ID_SEM_PROJETO_NO_SITE = "sem-projeto"


def endereco_web(projeto):
    """J4: a página do projeto na área da conta do site (#projetos/<id>; "Sem projeto" =
    #projetos/sem-projeto). Sem id = a /conta. PURA."""
    from urllib.parse import quote
    projeto = projeto or {}
    if contas.conta_de(projeto.get("id")) is not None:
        return URL_CONTA + "#equipe"      # 0.1.16: o acervo do membro abre pela Equipe do site
    if projeto.get("sem_projeto") or projeto.get("id") == ID_SEM_PROJETO:
        return URL_CONTA + "#projetos/" + ID_SEM_PROJETO_NO_SITE
    pid = str(projeto.get("id") or "").strip()
    if not pid:
        return URL_CONTA
    return URL_CONTA + "#projetos/" + quote(pid, safe="")


# ---- 0.1.15 I4/J8: atalhos no QGIS (clique direito e arrastar) --------------------------
def pode_enviar_ao_forestmap(vetorial, valida, projeto_da_camada, protegida, so_leitura=False):
    """I4: a camada mostra "Enviar ao ForestMap"? Só camada vetorial DA PESSOA (sem
    projeto do ForestMap de origem). Travada (trilha, inventário, evidência), de outro
    projeto do ForestMap, raster ou só leitura = não. PURA."""
    return bool(vetorial and valida and not projeto_da_camada and not protegida and not so_leitura)


def destinos_do_atalho(projetos, grupos_novos=()):
    """I4: o submenu: os projetos da conta (na ordem da lista) e os projetos novos ainda
    não enviados, uma linha, "Sem projeto" e "Projeto novo…". PURA.
    -> [(rótulo, destino)]; destino None = linha separadora; "novo" = Projeto novo…"""
    saida = [(p.get("nome") or p.get("id"), {"projeto_id": p.get("id")}) for p in projetos or []
             if not p.get("sem_projeto")]
    saida += [(g.get("nome"), {"novo_projeto_nome": g.get("nome")}) for g in grupos_novos or []]
    if saida:
        saida.append(("", None))
    saida.append((textos.DESTINO_SEM_PROJETO, {"sem_projeto": True}))
    saida.append((textos.DESTINO_NOVO, "novo"))
    return saida


def marcacoes_do_preparo(chaves, chave_escolhida):
    """I4: na aba Enviar preparada pelo atalho, SÓ a camada escolhida fica marcada; as
    caixas desligadas (protegida, sem mudança) não são tocadas. PURA.
    `chaves`: [(chave, pode_marcar)] -> {chave: marcada}"""
    return dict((chave, chave == chave_escolhida) for chave, pode in chaves or [] if pode)


def aplicar_preparo(alvo, destino, chave_escolhida):
    """I4: o atalho só PREPARA a aba Enviar: escolhe o destino, mostra a aba e marca a
    camada. Nunca envia (o envio é só no botão Enviar, com a confirmação de sempre).
    `alvo` tem escolher_destino, mostrar_aba_enviar, chaves_marcaveis e marcar.
    -> True se a camada ficou marcada (False = ela não tem o que enviar a este destino)."""
    alvo.escolher_destino(destino)
    alvo.mostrar_aba_enviar()
    marcacoes = marcacoes_do_preparo(alvo.chaves_marcaveis(), chave_escolhida)
    for chave, marcada in marcacoes.items():
        alvo.marcar(chave, marcada)
    return bool(marcacoes.get(chave_escolhida))


_ID_NO_ARRASTO = re.compile(r"<layer-tree-layer\b[^>]*?\sid=\"([^\"]+)\"")
TIPO_DO_ARRASTO = "application/qgis.layertreemodeldata"


def ids_do_arrasto(texto):
    """I4: os ids das camadas que vêm arrastadas do painel Camadas do QGIS (o XML do
    arrasto da árvore). Grupo arrastado não conta (só camadas soltas). PURA."""
    if isinstance(texto, bytes):
        texto = texto.decode("utf-8", "replace")
    if not texto or "<layer-tree-group" in texto:
        return []
    return _ID_NO_ARRASTO.findall(texto)


def assinatura_da_lista(projetos):
    """O que identifica a lista de projetos (para o aviso de lista vazia)."""
    return "|".join(sorted(str(p.get("id") or "") for p in projetos))


def aviso_de_vazio(projetos, fechado_em):
    """0.1.8: mostra o aviso da lista vazia? E a marca de fechado que vale.
    [fechado_em] = assinatura da lista quando a pessoa fechou (None = nunca).
    Fechou, não volta até a lista MUDAR. PURA. -> (mostrar, fechado_em)"""
    atual = assinatura_da_lista(projetos)
    if fechado_em is not None and fechado_em != atual:
        fechado_em = None            # a lista mudou: o aviso pode voltar
    return (not projetos and fechado_em is None), fechado_em


def mudou(projeto, manifesto):
    """Aberto antes e o .gpkg no servidor é outro."""
    if not manifesto:
        return False
    return (projeto.get("hash") or "").lower() != (manifesto.get("hash") or "").lower()


def marcacao_inicial(envio_ligado, resultado):
    """(pode_marcar, comeca_marcada) da caixa da camada em "Enviar ao celular".

    Camada com mudanças começa marcada. 0.1.13 (decisão 46, substitui a 23/O-1):
    camada de OUTRO projeto do ForestMap nem entra na lista (`camada_entra_no_envio`),
    então aqui não há mais o caso "outro projeto -> desmarcada".
    """
    pode = bool(envio_ligado and resultado is not None
                and resultado.modo not in ("protegida", "recusada") and resultado.tem_mudancas())
    return pode, pode


# ---- 0.1.13 (decisão 46): quem aparece em "Enviar ao celular" ---------------------
ID_SEM_PROJETO = "sem_projeto"
# 0.1.14 N2: camada dentro do grupo de um "Novo projeto" tem a origem "novo:<chave>".
PREFIXO_GRUPO_NOVO = "novo:"


def camada_orfa(projeto_da_camada, ids_projetos_da_conta, lista_carregada):
    """E1: camada aberta de um projeto que NÃO existe mais na conta (apagado no app).
    Só com a lista carregada do servidor (lista vazia por erro de rede não libera nada).
    "sem_projeto" existe sempre. PURA."""
    if (not projeto_da_camada or contas.projeto_de(projeto_da_camada) == ID_SEM_PROJETO or not lista_carregada
            or str(projeto_da_camada).startswith(PREFIXO_GRUPO_NOVO)):
        return False
    return projeto_da_camada not in set(ids_projetos_da_conta or ())


def camada_entra_no_envio(projeto_da_camada, projeto_destino, ids_projetos_da_conta, lista_carregada):
    """D1/D2/E1: a camada aparece na aba Enviar para este destino? PURA.
    Sem projeto de origem (camada da pessoa) -> sim; do próprio destino -> sim;
    de outro projeto do ForestMap (inclusive "Sem projeto") -> não (já está na conta:
    enviar duplicaria), exceto se o projeto de origem foi apagado da conta (E1)."""
    if not projeto_da_camada or projeto_da_camada == projeto_destino:
        return True
    # 0.1.16: camada do acervo de OUTRA conta nunca vai para esta (a lista na tela é de
    # uma conta só: não achar o projeto nela não quer dizer que ele foi apagado).
    if not contas.mesma_conta(projeto_da_camada, projeto_destino):
        return False
    return camada_orfa(projeto_da_camada, ids_projetos_da_conta, lista_carregada)


def destino_padrao(projetos_ordenados, abertos, abertos_com_mudanca):
    """D3: o "Vai para" escolhido sozinho (a pessoa ainda não escolheu). PURA.
    Exatamente UM projeto aberto com camada alterada -> esse; senão (nenhum ou mais
    de um) o primeiro aberto da lista ordenada (o mais recente). -> id ou None."""
    abertos = set(abertos or ())
    ids_abertos = [p.get("id") for p in projetos_ordenados if p.get("id") in abertos]
    com_mudanca = [i for i in ids_abertos if i in set(abertos_com_mudanca or ())]
    if len(com_mudanca) == 1:
        return com_mudanca[0]
    return ids_abertos[0] if ids_abertos else None


def lotes_para_consultar(registro, limite=10):
    """Lotes cuja situação ainda pode mudar no servidor: "recebido" (o celular ainda
    não aplicou). Mais novos primeiro."""
    abertos = sorted([(d.get("hora") or "", i) for i, d in registro.aceitos.items()
                      if d.get("situacao") == "recebido"], reverse=True)
    return [i for _hora, i in abertos[:limite]]


def situacao_camada(resultado, registro, chave, hoje, aguardando=False):
    """(texto, estilo) da camada em "Enviar ao celular".

    `aguardando` = a última tentativa de envio desta camada caiu (rede).
    """
    if resultado is None:
        return textos.SIT_SEM_MUDANCA, ESTILO_NAO
    if resultado.modo == "protegida":
        return textos.SIT_EVIDENCIA, ESTILO_NAO
    if resultado.modo == "recusada":
        return textos.SIT_RECUSADA.format(motivo=resultado.motivo), ESTILO_AVISO
    ultimo = None
    for id_lote, dados in (registro.aceitos if registro else {}).items():
        if chave in (dados.get("camadas") or []):
            if ultimo is None or (dados.get("hora") or "") >= (ultimo.get("hora") or ""):
                ultimo = dados
    n, a, d = resultado.contagem()
    if not (n or a or d):
        if ultimo is None:
            return textos.SIT_SEM_MUDANCA, ESTILO_NAO
        return textos.SIT_ENVIADO.format(hora=quando(ultimo.get("hora"), hoje)), ESTILO_OK
    texto_resumo = resumo(n, a, d)
    if aguardando:
        return textos.SIT_AGUARDANDO, ESTILO_AVISO
    if ultimo is not None:
        return textos.SIT_ALTERADA.format(resumo=texto_resumo), ESTILO_AVISO
    if resultado.modo == "nova" and resultado.info.fm_layer_id is not None:
        return textos.SIT_SEM_IDENTIDADE, ESTILO_AVISO
    return textos.SIT_NAO_ENVIADO.format(resumo=texto_resumo), ESTILO_PENDENTE


def texto_camada_com_contagem(nome, n, tipo_geometria):
    """0.1.11 F5: "Talhões 2027 · 4 áreas" (plural de verdade). PURA.
    [tipo_geometria] = "ponto" | "linha" | "area" | outro (itens); n None = só o nome."""
    if n is None or n < 0:
        return nome
    um, varios = textos.CONTAGEM_POR_GEOMETRIA.get(tipo_geometria, textos.CONTAGEM_SEM_GEOMETRIA)
    return textos.CAMADA_COM_CONTAGEM.format(nome=nome, contagem="%d %s" % (n, um if n == 1 else varios))


# ---- 0.1.11 L1: a lista "Meus projetos" se atualiza sozinha ----------------------
MOTIVO_VISIVEL = "visivel"            # o painel ficou visível
MOTIVO_ATIVO = "ativo"                # a janela do QGIS voltou a ficar ativa
MOTIVO_DEPOIS_ENVIO = "depois_envio"  # acabou um envio
MOTIVO_RECARREGAR = "recarregar"      # botão Recarregar
MOTIVOS_DA_LISTA = (MOTIVO_VISIVEL, MOTIVO_ATIVO, MOTIVO_DEPOIS_ENVIO, MOTIVO_RECARREGAR)


def deve_consultar(motivo, consultando, conectado, na_principal, painel_visivel, atualizar_sozinha=True):
    """Consultar /qgis/projetos (com a marca: 304 = nada mudou)? PURA.
    Só nos quatro eventos (nada de relógio), um pedido por vez, conectado e na tela
    principal. Fora o Recarregar, só com o painel visível.
    0.1.15 I5: "Atualizar sozinha" desligado = o painel visível e o QGIS ativo não
    consultam (o Recarregar e a consulta depois de um envio continuam)."""
    if consultando or not conectado or not na_principal:
        return False
    if motivo == MOTIVO_RECARREGAR:
        return True
    if motivo in (MOTIVO_VISIVEL, MOTIVO_ATIVO) and not atualizar_sozinha:
        return False
    if motivo in (MOTIVO_VISIVEL, MOTIVO_ATIVO, MOTIVO_DEPOIS_ENVIO):
        return bool(painel_visivel)
    return False
