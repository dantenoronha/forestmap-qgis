# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""D2 — Servidor falso, em memória, que segue docs/CONTRATO_API.md.

Usado nos testes e no MODO DEMONSTRAÇÃO (nada sai do computador). Tem chaves
que vencem, estados liberado/soBaixar/fechado, 409 idempotente, 413, 426,
429 e falhas de rede injetáveis.

P3a: responde IGUAL ao servidor de verdade (mesmos campos, códigos, erros e a
mesma ordem de conferência). Diferenças de propósito, só para a
demonstração e os testes: aceita qualquer id de projeto (os projetos fictícios
têm ids legíveis) e a versão mínima do plugin é configurável (padrão 0.1.0).
"""
import base64
import hashlib
import json
import re
import secrets
import time
from urllib.parse import parse_qs, quote, urlparse

from .cliente import ErroRede, PREFIXO, Resposta
from .pkce import ALFABETO_CODIGO

URL_CONSENTIMENTO = "https://forestmapgeo.com.br/conta/?qgis=%s#qgis"
TOLERANCIA_RENOVACAO = 60          # E4: resposta da renovação perdida (F01)
_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_DESAFIO = re.compile(r"^[A-Za-z0-9_-]{43}$")
_STATE = re.compile(r"^[A-Za-z0-9._~-]{32,256}$")
OPERACOES = ("criar", "alterar", "apagar")
TIPOS_GEOMETRIA = ("Point", "LineString", "Polygon", "MultiPoint", "MultiLineString", "MultiPolygon")
TIPOS_CAMPO = ("texto", "inteiro", "decimal", "data", "data_hora", "logico")


def _versao(texto):
    try:
        return tuple(int(p) for p in str(texto).split("."))
    except ValueError:
        return (0,)


def _ok(dados, codigo=200, cabecalhos=None):
    cab = {"Content-Type": "application/json"}
    cab.update(cabecalhos or {})
    return Resposta(codigo, json.dumps(dados, ensure_ascii=False).encode("utf-8"), cab)


def _erro(codigo, **dados):
    return _ok(dados, codigo)


def _iso(t):
    if t is None:
        return None
    return time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(t))


def _inteiro(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _texto(x, maximo):
    return isinstance(x, str) and bool(x.strip()) and len(x) <= maximo


def destino_valido(d):
    """Exatamente UM destino (contrato 5, E6). Projeto: qualquer id (demonstração)."""
    if not isinstance(d, dict):
        return False
    chaves = set(d)
    if chaves == {"projeto_id"}:
        return _texto(d["projeto_id"], 128) and d["projeto_id"] != "sem_projeto"
    if chaves == {"sem_projeto"}:
        return d["sem_projeto"] is True
    if chaves == {"novo_projeto_nome", "novo_projeto_id"}:
        return _texto(d["novo_projeto_nome"], 80) and bool(_UUID.match(str(d["novo_projeto_id"])))
    return False


def _mudanca_valida(m):
    if not isinstance(m, dict) or m.get("op") not in OPERACOES:
        return "op"
    if not _texto(m.get("fm_id"), 128):
        return "fm_id"
    if m["op"] == "criar":
        g = m.get("geometria")
        if not isinstance(g, dict) or not isinstance(g.get("type"), str):
            return "geometria"
        if m.get("atributos") is not None and not isinstance(m["atributos"], dict):
            return "atributos"
        return None
    if not _inteiro(m.get("fm_rev_base")) or m["fm_rev_base"] < 0:
        return "fm_rev_base"
    if m.get("lote_anterior") is not None and not _UUID.match(str(m["lote_anterior"])):
        return "lote_anterior"
    if m["op"] == "alterar":
        g = m.get("geometria")
        if g is not None and (not isinstance(g, dict) or not isinstance(g.get("type"), str)):
            return "geometria"
        if m.get("atributos") is not None and not isinstance(m["atributos"], dict):
            return "atributos"
    return None


def _camada_valida(c):
    if not isinstance(c, dict):
        return "camadas"
    if ("fm_layer_id" in c) == ("nova_camada" in c):
        return "camada"
    if "fm_layer_id" in c and not _texto(c["fm_layer_id"], 128):
        return "fm_layer_id"
    if "nova_camada" in c:
        n = c["nova_camada"]
        if not isinstance(n, dict) or not _texto(n.get("fm_layer_id"), 128) or not _texto(n.get("nome"), 120):
            return "nova_camada"
        if n.get("tipo_geometria") not in TIPOS_GEOMETRIA:
            return "tipo_geometria"
        for campo in n.get("campos") or []:
            if not isinstance(campo, dict) or not _texto(campo.get("nome"), 64) or campo.get("tipo") not in TIPOS_CAMPO:
                return "campos"
    if not isinstance(c.get("mudancas"), list) or not c["mudancas"]:
        return "mudancas"
    for m in c["mudancas"]:
        e = _mudanca_valida(m)
        if e:
            return e
    return None


def validar_lote(corpo, max_mudancas):
    """(None, None) = lote; (400, detalhe) ou (413, None) = recusado. Só a ESTRUTURA."""
    if not isinstance(corpo, dict):
        return 400, "corpo"
    if not _inteiro(corpo.get("versao_formato")) or corpo["versao_formato"] < 1:
        return 400, "versao_formato"
    if not _UUID.match(str(corpo.get("id_lote"))):
        return 400, "id_lote"
    if not destino_valido(corpo.get("destino")):
        return 400, "destino"
    if corpo.get("computador") is not None and not isinstance(corpo["computador"], str):
        return 400, "computador"
    for k in ("parte", "total_partes"):
        if corpo.get(k) is not None and (not _inteiro(corpo[k]) or corpo[k] < 1):
            return 400, k
    if corpo.get("parte") and corpo.get("total_partes") and corpo["parte"] > corpo["total_partes"]:
        return 400, "parte"
    camadas = corpo.get("camadas")
    if not isinstance(camadas, list) or not camadas or len(camadas) > 500:
        return 400, "camadas"
    n = sum(len(c.get("mudancas") or []) for c in camadas if isinstance(c, dict))
    if n > max_mudancas:
        return 413, None
    for c in camadas:
        e = _camada_valida(c)
        if e:
            return 400, e
    return None, None


class ServidorFalso(object):
    URL_SITE = "https://forestmapgeo.com.br/conta/?qgis="

    def __init__(self, relogio=None):
        self.relogio = relogio or time.time
        self.conta = {"nome": "Conta de Demonstração", "email": "demo@example.com",
                      "estado": "liberado", "assinatura_fim": None, "baixar_ate": None}
        self.projetos = []            # dicts do contrato (3.2)
        self.arquivos = {}            # projeto_id -> bytes do .gpkg
        self.versao_minima = "0.1.0"
        self.max_mudancas = 5000
        self.max_bytes = 20 * 1024 * 1024
        self.max_fila_lotes = 2000              # S1: teto da fila (lotes ainda "recebido")
        self.max_fila_bytes = 200 * 1024 * 1024
        self.limite_pedidos = None    # 429 depois de N pedidos
        self.ttl_chave = 3600
        self.ttl_renovacao = 90 * 86400
        self._pedidos_conexao = {}
        self._codigos = {}
        self._codigos_reserva = {}
        self._chaves = {}             # chave -> {uid, conexao, expira}
        self._renovacoes = {}         # renovação -> {uid, conexao, expira, revogada, computador, trocada}
        self._conexoes = {}           # id -> {computador, desligada}
        self.lotes = {}
        self._ordem = 0
        self._falhar = 0
        self._cair_depois = 0
        self.historico = []           # (método, caminho, código) — para os testes
        self.computadores = []
        # 0.1.11 mapas (CONTRATO_API.md seção 10)
        self.manifestos = {}          # projeto_id -> [mapas do manifesto]
        self.blobs = {}               # sha256 -> bytes (a "nuvem de arquivos")
        self.lixeira = set()          # sha256 na lixeira da nuvem
        self.envios = {}              # uploadId -> {envio, partes: {numero: (etag, bytes)}}
        self.pedidos = []             # pedidos "baixar mapa" para o celular
        self.cota = 30 * 1024 ** 3
        # 0.1.19: o que o celular da conta sabe receber ({} = servidor antigo)
        self.o_que_o_app_recebe = {"recebe_relevo": True, "recebe_imagem": True, "versao_do_app_conhecida": True}
        self.tamanho_da_parte = 32 * 1024 * 1024
        self.falhar_partes = 0        # as próximas N partes (PUT) caem pela rede
        self.rota_de_mapas = True     # False = servidor antigo (404 nas rotas novas)
        # 0.1.16 (modo Equipe): {id do membro: ServidorFalso} e os projetos da empresa
        self.acervos = {}
        self.projetos_da_equipe = []  # [{id, nome, membros: [ids]}]
        self.equipe = None            # {"empresa", "estado"}; None = não administra equipe

    # ---- controles dos testes/demonstração -------------------------------------
    def falhar_proximos(self, n=1):
        """Os próximos n pedidos nem chegam (rede caiu antes)."""
        self._falhar = n

    def cair_depois_de_gravar(self, n=1):
        """Os próximos n pedidos são processados, mas a resposta se perde (F01)."""
        self._cair_depois = n

    def aprovar_no_site(self, pedido_id, negar=False):
        """O que o site faria em "Liberar": devolve o endereço de retorno local,
        montado SÓ com a porta e o state que o plugin gravou no pedido (E5)."""
        p = self._pedidos_conexao[pedido_id]
        state = quote(p["state"], safe="")
        if negar:
            return "http://127.0.0.1:%d/retorno?error=negado&state=%s" % (p["porta"], state)
        code = secrets.token_urlsafe(32)
        self._codigos[code] = {"desafio": p["desafio"], "expira": self.relogio() + 120, "usado": False,
                               "computador": p["computador"]}
        return "http://127.0.0.1:%d/retorno?code=%s&state=%s" % (p["porta"], code, state)

    def gerar_codigo_reserva(self):
        codigo = "".join(secrets.choice(ALFABETO_CODIGO) for _ in range(8))
        self._codigos_reserva[codigo] = {"expira": self.relogio() + 600, "usado": False}
        return codigo

    def vencer_chaves_de_acesso(self):
        for dados in self._chaves.values():
            dados["expira"] = self.relogio() - 1

    def revogar_tudo(self):
        for dados in self._renovacoes.values():
            dados["revogada"] = True
        for c in self._conexoes.values():
            c["desligada"] = True
        self._chaves.clear()

    def adicionar_projeto(self, projeto, dados_gpkg):
        projeto = dict(projeto)
        projeto["hash"] = hashlib.sha256(dados_gpkg).hexdigest()
        self.projetos = [p for p in self.projetos if p["id"] != projeto["id"]] + [projeto]
        self.arquivos[projeto["id"]] = dados_gpkg

    def lista_de_projetos(self):
        """Os projetos como o GET /qgis/projetos manda (0.1.11: com a contagem de mapas)."""
        saida = []
        for p in self.projetos:
            p = dict(p)
            mapas = self.manifestos.get(p["id"]) or []
            if self.rota_de_mapas:
                p["mapas"] = len(mapas)
                p["mapas_bytes"] = sum(int(a.get("tamanho") or 0) for m in mapas for a in m.get("arquivos") or [])
                p["mapas_hash"] = (hashlib.sha256(json.dumps(mapas, sort_keys=True).encode("utf-8")).hexdigest()
                                   if mapas else None)
            saida.append(p)
        return saida

    def adicionar_mapa(self, projeto_id, mapa_id, nome, tipo, arquivos, na_nuvem=True):
        """[arquivos] = [(papel, bytes)]. Os bytes vão para a nuvem só se na_nuvem."""
        lista = []
        for papel, dados in arquivos:
            sha = hashlib.sha256(dados).hexdigest()
            lista.append({"sha256": sha, "tamanho": len(dados), "papel": papel})
            if na_nuvem:
                self.blobs[sha] = dados
        mapa = {"mapaId": mapa_id, "nome": nome, "tipo": tipo, "naNuvem": bool(na_nuvem), "arquivos": lista}
        atuais = [m for m in self.manifestos.get(projeto_id, []) if m["mapaId"] != mapa_id]
        self.manifestos[projeto_id] = sorted(atuais + [mapa], key=lambda m: m["mapaId"])
        return mapa

    def adicionar_membro(self, membro, nome):
        """O acervo de um membro: outra conta, com os projetos dela. -> ServidorFalso"""
        self.equipe = self.equipe or {"empresa": "Equipe Exemplo", "estado": "liberado"}
        outra = ServidorFalso(self.relogio)
        outra.conta["nome"] = nome
        self.acervos[membro] = outra
        return outra

    def _equipe_para_o_plugin(self):
        return dict(self.equipe, membros=[{"id": m, "nome": a.conta["nome"]} for m, a in self.acervos.items()],
                    projetos=[dict(p) for p in self.projetos_da_equipe])

    def _no_acervo_do_membro(self, membro, rota, pedido, cab):
        """Como o servidor: só as rotas da tabela, a mesma recusa para tudo, o estado é o
        da EMPRESA e a resposta diz de quem é a conta."""
        permitida = re.match(r"^/(projetos(/[^/]+/(gpkg|mapas))?|lotes(/[^/]+)?|arquivos/[a-z-]+)$", rota)
        acervo = self.acervos.get(membro)
        if not self.equipe or not permitida or acervo is None:
            return _erro(403, erro="sem_permissao")
        resposta = acervo._rotas_da_conta(rota, pedido, cab, self.equipe["estado"], "")
        resposta.cabecalhos["x-forestmap-conta"] = membro
        return resposta

    def _uso(self):
        return sum(len(d) for d in self.blobs.values())

    def ler_url(self, url):
        """O que o armazenamento devolveria para a url curta de baixar."""
        m = re.match(r"^falso://arquivo/([0-9a-f]{64})$", url or "")
        for acervo in self.acervos.values():
            if m and m.group(1) not in self.blobs and m.group(1) in acervo.blobs:
                return acervo.blobs[m.group(1)]
        if not m or m.group(1) not in self.blobs:
            raise ErroRede("url de arquivo inválida (simulada)")
        return self.blobs[m.group(1)]

    def receber_parte(self, url, dados):
        """O PUT de uma parte do envio: devolve o ETag dela."""
        if self.falhar_partes > 0:
            self.falhar_partes -= 1
            raise ErroRede("parte perdida (simulada)")
        m = re.match(r"^falso://envio/([A-Za-z0-9_-]+)/(\d+)$", url or "")
        for acervo in self.acervos.values():
            if m and m.group(1) in acervo.envios:
                return acervo.receber_parte(url, dados)
        if not m or m.group(1) not in self.envios:
            raise ErroRede("url de envio inválida (simulada)")
        etag = hashlib.sha256(dados).hexdigest()[:32]
        self.envios[m.group(1)]["partes"][int(m.group(2))] = (etag, bytes(dados))
        return '"%s"' % etag

    # ---- transporte -----------------------------------------------------------------
    def enviar(self, pedido):
        if self._falhar > 0:
            self._falhar -= 1
            self.historico.append((pedido.metodo, pedido.caminho, "rede"))
            raise ErroRede("conexão interrompida (simulada)")
        resposta = self._atender(pedido)
        self.historico.append((pedido.metodo, pedido.caminho, resposta.codigo))
        if self._cair_depois > 0:
            self._cair_depois -= 1
            raise ErroRede("resposta perdida (simulada)")
        return resposta

    @staticmethod
    def _corpo(pedido):
        if not pedido.corpo:
            return {}
        try:
            dados = json.loads(pedido.corpo.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None
        return dados if isinstance(dados, dict) else None

    def _atender(self, pedido):
        cab = dict((k.lower(), v) for k, v in pedido.cabecalhos.items())
        if _versao(cab.get("x-forestmap-plugin", "0")) < _versao(self.versao_minima):
            return _erro(426, erro="atualize_o_plugin", minima=self.versao_minima)
        if self.limite_pedidos is not None:
            if self.limite_pedidos <= 0:
                return _erro(429, erro="limite", tentar_em=60)
            self.limite_pedidos -= 1
        caminho = urlparse(pedido.caminho).path
        if not caminho.startswith(PREFIXO + "/"):
            return _erro(404, erro="rota")
        rota = caminho[len(PREFIXO):]
        if rota in ("/conectar/iniciar", "/conectar/trocar", "/conectar/codigo", "/renovar", "/desconectar"):
            if pedido.metodo != "POST":
                return _erro(405, erro="metodo")
            corpo = self._corpo(pedido)
            if corpo is None:
                return _erro(400, erro="formato_invalido")
            if rota == "/renovar":
                return self._renovar(corpo)
            if rota == "/desconectar":
                return self._desconectar(corpo, cab)
            return self._conectar(rota, corpo)
        auth = self._autenticar(cab)
        if auth is None:
            return _erro(401, erro="chave_vencida")
        membro = cab.get("x-forestmap-membro")
        if membro is not None:
            return self._no_acervo_do_membro(membro, rota, pedido, cab)
        computador = self._conexoes.get(auth["conexao"], {}).get("computador") or ""
        return self._rotas_da_conta(rota, pedido, cab, self.conta["estado"], computador)

    def _rotas_da_conta(self, rota, pedido, cab, estado, computador):
        if rota == "/conta":
            if pedido.metodo != "GET":
                return _erro(405, erro="metodo")
            dados = dict(self.conta)
            dados["computador"] = computador
            if self.equipe and estado != "fechado":
                dados["equipe"] = self._equipe_para_o_plugin()
            return _ok(dados)
        if rota == "/projetos":
            if pedido.metodo != "GET":
                return _erro(405, erro="metodo")
            if estado == "fechado":
                return _erro(403, erro="sem_acesso", estado=estado)
            # 0.1.11 L1 (W3 do servidor): ETag forte da lista; If-None-Match igual = 304.
            lista = self.lista_de_projetos()
            dados = dict({"projetos": lista}, **self.o_que_o_app_recebe)
            marca = '"%s"' % hashlib.sha256(json.dumps(dados, sort_keys=True).encode("utf-8")).hexdigest()
            if cab.get("if-none-match", "").replace("W/", "").strip() == marca:
                return Resposta(304, b"", {"ETag": marca})
            return _ok(dados, cabecalhos={"ETag": marca})
        m = re.match(r"^/projetos/([^/]+)/gpkg$", rota)
        if m:
            if pedido.metodo != "GET":
                return _erro(405, erro="metodo")
            if estado == "fechado":
                return _erro(403, erro="sem_acesso", estado=estado)
            pid = m.group(1)
            if pid not in self.arquivos:
                return _erro(404, erro="projeto")
            dados = self.arquivos[pid]
            h = hashlib.sha256(dados).hexdigest()
            if cab.get("if-none-match", "").strip('"') == h:
                return Resposta(304, b"", {"ETag": '"%s"' % h})
            return Resposta(200, dados, {"ETag": '"%s"' % h,
                                         "Content-Type": "application/geopackage+sqlite3"})
        if rota == "/lotes":
            if pedido.metodo != "POST":
                return _erro(405, erro="metodo")
            if estado != "liberado":
                return _erro(403, erro="sem_acesso", estado=estado)
            return self._receber_lote(pedido.corpo or b"")
        m = re.match(r"^/projetos/([^/]+)/mapas$", rota)
        if m and self.rota_de_mapas:
            if pedido.metodo != "GET":
                return _erro(405, erro="metodo")
            if estado == "fechado":
                return _erro(403, erro="sem_acesso", estado=estado)
            mapas = self.manifestos.get(m.group(1)) or []
            h = hashlib.sha256(json.dumps(mapas, sort_keys=True).encode("utf-8")).hexdigest() if mapas else None
            return _ok({"projeto_id": m.group(1), "mapas": mapas, "hash": h})
        if rota in ("/arquivos/baixar", "/arquivos/pedir-envio", "/arquivos/confirmar-envio") \
                and self.rota_de_mapas:
            if pedido.metodo != "POST":
                return _erro(405, erro="metodo")
            corpo = self._corpo(pedido)
            if corpo is None:
                return _erro(400, erro="formato_invalido")
            if estado == "fechado":
                return _erro(403, erro="sem_acesso", estado=estado)
            if rota == "/arquivos/baixar":
                return self._baixar_mapa(corpo)
            if estado != "liberado":
                return _erro(403, erro="sem_assinatura")
            return self._pedir_envio(corpo) if rota == "/arquivos/pedir-envio" else self._confirmar_envio(corpo)
        m = re.match(r"^/lotes/([^/]+)$", rota)
        if m:
            if pedido.metodo != "GET":
                return _erro(405, erro="metodo")
            lote = self.lotes.get(m.group(1))
            if not lote:
                return _erro(404, erro="lote")
            return _ok(self._situacao(lote))
        return _erro(404, erro="rota")

    # ---- conectar -------------------------------------------------------------------
    def _emitir_chaves(self, computador, conexao=None):
        agora = self.relogio()
        conexao = conexao or secrets.token_urlsafe(16)
        self._conexoes.setdefault(conexao, {"computador": computador, "desligada": False})
        chave = secrets.token_urlsafe(32)
        renovacao = secrets.token_urlsafe(32)
        self._chaves[chave] = {"uid": "demo", "conexao": conexao, "expira": agora + self.ttl_chave}
        self._renovacoes[renovacao] = {"uid": "demo", "conexao": conexao, "expira": agora + self.ttl_renovacao,
                                       "revogada": False, "computador": computador, "trocada": None}
        if computador and computador not in self.computadores:
            self.computadores.append(computador)
        return {"chave": chave, "expira_em": self.ttl_chave, "renovacao": renovacao,
                "renovacao_expira_em": self.ttl_renovacao}

    def _desligar_conexao(self, conexao):
        if conexao in self._conexoes:
            self._conexoes[conexao]["desligada"] = True
        for r in self._renovacoes.values():
            if r["conexao"] == conexao:
                r["revogada"] = True
        for k in [k for k, v in self._chaves.items() if v["conexao"] == conexao]:
            del self._chaves[k]

    def _conectar(self, rota, corpo):
        agora = self.relogio()
        if rota == "/conectar/iniciar":
            if not _DESAFIO.match(str(corpo.get("desafio") or "")):
                return _erro(400, erro="formato_invalido", detalhe="desafio")
            if corpo.get("metodo_desafio") != "S256":
                return _erro(400, erro="formato_invalido", detalhe="metodo_desafio")
            if not _STATE.match(str(corpo.get("state") or "")):
                return _erro(400, erro="formato_invalido", detalhe="state")
            porta = corpo.get("porta")
            if not _inteiro(porta) or not 1024 <= porta <= 65535:
                return _erro(400, erro="formato_invalido", detalhe="porta")
            pedido_id = secrets.token_urlsafe(16)
            self._pedidos_conexao[pedido_id] = {
                "desafio": corpo["desafio"], "state": corpo["state"], "porta": porta,
                "computador": corpo.get("computador")}
            return _ok({"url": URL_CONSENTIMENTO % pedido_id, "expira_em": 300, "pedido": pedido_id})
        if rota == "/conectar/trocar":
            dados = self._codigos.get(corpo.get("code"))
            if not dados or dados["usado"] or dados["expira"] < agora:
                return _erro(400, erro="codigo_invalido")
            dados["usado"] = True
            calculado = base64.urlsafe_b64encode(
                hashlib.sha256((corpo.get("verificador") or "").encode("ascii")).digest()
            ).decode("ascii").rstrip("=")
            if not secrets.compare_digest(calculado, dados["desafio"]):
                return _erro(400, erro="codigo_invalido")
            if self.conta["estado"] == "fechado":
                return _erro(403, erro="sem_acesso", estado="fechado")
            return _ok(self._emitir_chaves(dados.get("computador")))
        if rota == "/conectar/codigo":
            codigo = re.sub(r"[\s\-]", "", corpo.get("codigo") or "").upper()
            dados = self._codigos_reserva.get(codigo)
            if not dados or dados["usado"] or dados["expira"] < agora:
                return _erro(400, erro="codigo_invalido")
            dados["usado"] = True
            if self.conta["estado"] == "fechado":
                return _erro(403, erro="sem_acesso", estado="fechado")
            return _ok(self._emitir_chaves(corpo.get("computador")))
        return _erro(404, erro="rota")

    def _renovar(self, corpo):
        """E4: a renovação é TROCADA a cada uso. A velha, até 60 s depois, devolve o
        MESMO par (a resposta se perdeu, F01); depois disso = cópia roubada: a
        conexão inteira é desligada."""
        agora = self.relogio()
        dados = self._renovacoes.get(corpo.get("renovacao"))
        if not dados or dados["revogada"] or dados["expira"] < agora:
            return _erro(401, erro="renovacao_invalida")
        if dados["trocada"] is not None:
            if agora <= dados["trocada"]["em"] + TOLERANCIA_RENOVACAO:
                return _ok(dict(dados["trocada"]["par"]))
            self._desligar_conexao(dados["conexao"])
            return _erro(401, erro="renovacao_invalida")
        if self.conta["estado"] == "fechado":
            return _erro(403, erro="sem_acesso", estado="fechado")
        par = self._emitir_chaves(dados.get("computador"), dados["conexao"])
        dados["trocada"] = {"em": agora, "par": par}
        return _ok(par)

    def _desconectar(self, corpo, cab):
        """2.5: desliga pela renovação (ou pela chave, mesmo vencida); 200 {} sempre."""
        ren = self._renovacoes.get(corpo.get("renovacao"))
        if ren:
            self._desligar_conexao(ren["conexao"])
            return _ok({})
        valor = cab.get("authorization", "")
        dados = self._chaves.get(valor[7:]) if valor.startswith("Bearer ") else None
        if dados:
            self._desligar_conexao(dados["conexao"])
        return _ok({})

    def _autenticar(self, cab):
        valor = cab.get("authorization", "")
        if not valor.startswith("Bearer "):
            return None
        dados = self._chaves.get(valor[7:])
        if not dados or dados["expira"] < self.relogio():
            return None
        if self._conexoes.get(dados["conexao"], {}).get("desligada"):
            return None
        return dados

    # ---- 0.1.11 mapas ---------------------------------------------------------------
    def _baixar_mapa(self, corpo):
        sha = corpo.get("sha256")
        if not isinstance(sha, str) or not re.match(r"^[0-9a-f]{64}$", sha):
            return _erro(400, erro="formato_invalido", detalhe="sha256")
        no_manifesto = any(a.get("sha256") == sha for ms in self.manifestos.values() for m in ms
                           for a in m.get("arquivos") or [])
        if sha not in self.blobs or sha in self.lixeira or not no_manifesto:
            return _erro(404, erro="nao_encontrado")
        return _ok({"url": "falso://arquivo/%s" % sha, "expira_em": 600, "tamanho": len(self.blobs[sha])})

    @staticmethod
    def _envio_valido(corpo):
        if not isinstance(corpo.get("sha256"), str) or not re.match(r"^[0-9a-f]{64}$", corpo["sha256"]):
            return "sha256"
        if not _inteiro(corpo.get("tamanho")) or corpo["tamanho"] <= 0:
            return "tamanho"
        if not _texto(corpo.get("nome"), 200) or re.search(r"[\x00-\x1f\x7f]", corpo["nome"]):
            return "nome"
        if corpo.get("tipo") not in ("geotiff", "geopdf", "imagem", "relevo"):
            return "tipo"
        if not _texto(corpo.get("projeto_id"), 128):
            return "projeto_id"
        return None

    def _pedir_envio(self, corpo):
        if _inteiro(corpo.get("tamanho")) and corpo["tamanho"] > 4 * 1024 ** 3:
            return _erro(413, erro="grande_demais")
        detalhe = self._envio_valido(corpo)
        if detalhe:
            return _erro(400, erro="formato_invalido", detalhe=detalhe)
        sha = corpo["sha256"]
        if sha in self.blobs:
            if sha in self.lixeira:
                return _ok({"naLixeira": True, "jaGuardado": True, "uso": self._uso(), "cota": self.cota})
            return _ok({"jaGuardado": True, "uso": self._uso(), "cota": self.cota})
        if self._uso() + corpo["tamanho"] > self.cota:
            return _erro(403, erro="cota", uso=self._uso(), cota=self.cota)
        upload_id = secrets.token_urlsafe(12)
        n = (corpo["tamanho"] + self.tamanho_da_parte - 1) // self.tamanho_da_parte
        self.envios[upload_id] = {"envio": dict(corpo), "partes": {}}
        return _ok({"uploadId": upload_id, "tamanhoDaParte": self.tamanho_da_parte,
                    "partes": [{"numero": i, "url": "falso://envio/%s/%d" % (upload_id, i)} for i in range(1, n + 1)],
                    "uso": self._uso(), "cota": self.cota})

    def _confirmar_envio(self, corpo):
        detalhe = self._envio_valido(corpo)
        if detalhe:
            return _erro(400, erro="formato_invalido", detalhe=detalhe)
        envio = self.envios.get(corpo.get("uploadId"))
        partes = corpo.get("partes")
        if not envio or not isinstance(partes, list) or not partes:
            return _erro(400, erro="formato_invalido", detalhe="partes")
        recebidas = envio["partes"]
        for p in partes:
            numero = p.get("numero") if isinstance(p, dict) else None
            if numero not in recebidas or recebidas[numero][0] != p.get("etag"):
                return _erro(500, erro="falha temporária")      # como o armazenamento de verdade
        dados = b"".join(recebidas[n][1] for n in sorted(recebidas))
        sha = corpo["sha256"]
        if hashlib.sha256(dados).hexdigest() != sha or len(dados) != corpo["tamanho"]:
            return _erro(400, erro="formato_invalido", detalhe="sha256")
        self.blobs[sha] = dados
        del self.envios[corpo["uploadId"]]
        base = re.sub(r"\.[^.]*$", "", corpo["nome"])
        ext = {"geotiff": ".tif", "geopdf": ".pdf", "relevo": ".tif"}.get(corpo["tipo"], ".zip")
        nome = "imported_pdfs/%s_%s%s" % (base, sha[:16], ext)
        pedido = next((p for p in self.pedidos if p["sha256"] == sha and p["situacao"] == "aguardando"), None)
        if pedido is None:
            pedido = {"id": secrets.token_urlsafe(8), "acao": "baixar", "tipo": "mapa", "itemId": sha, "sha256": sha,
                      "nome": nome, "projetoId": corpo["projeto_id"], "tipoDoMapa": corpo["tipo"],
                      "situacao": "aguardando"}
            self.pedidos.append(pedido)
        return _ok({"ok": True, "uso": self._uso(), "cota": self.cota, "nome": nome, "pedido": pedido["id"]})

    def celular_importa_pedidos(self):
        """Demonstração: o celular importou as imagens enviadas pelo QGIS (vira mapa do projeto)."""
        for p in self.pedidos:
            if p["situacao"] != "aguardando":
                continue
            self.adicionar_mapa(p["projetoId"], "qgis-" + p["sha256"][:12], p["nome"].split("/")[-1],
                                p["tipoDoMapa"], [("original", self.blobs[p["sha256"]])])
            p["situacao"] = "aplicado"

    # ---- lotes ----------------------------------------------------------------------
    def _situacao(self, lote):
        return {"id_lote": lote["id_lote"], "situacao": lote["situacao"], "ordem": lote["ordem"],
                "motivo": lote.get("motivo"),
                "aplicado_em": lote.get("aplicado_em")}

    def _grande_demais(self):
        return _erro(413, erro="grande_demais", max_mudancas=self.max_mudancas, max_bytes=self.max_bytes)

    def _receber_lote(self, bruto):
        """Ordem do servidor: (426, chave, liberado já passaram) -> tamanho (413) ->
        estrutura (400) -> já recebido (409) -> fila cheia (413, S1) -> aceito (202)."""
        if len(bruto) > self.max_bytes:
            return self._grande_demais()
        try:
            corpo = json.loads(bruto.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return _erro(400, erro="formato_invalido", detalhe="json")
        codigo, detalhe = validar_lote(corpo, self.max_mudancas)
        if codigo == 413:
            return self._grande_demais()
        if codigo:
            return _erro(400, erro="formato_invalido", detalhe=detalhe)
        id_lote = corpo["id_lote"]
        if id_lote in self.lotes:
            dados = self._situacao(self.lotes[id_lote])
            dados["ja_recebido"] = True
            return _ok(dados, 409)
        fila = [lt for lt in self.lotes.values() if lt["situacao"] == "recebido"]
        if (len(fila) + 1 > self.max_fila_lotes
                or sum(lt.get("bytes", 0) for lt in fila) + len(bruto) > self.max_fila_bytes):
            return _erro(413, erro="fila_cheia", max_bytes=self.max_fila_bytes, max_lotes=self.max_fila_lotes)
        self._ordem += 1
        lote = {"id_lote": id_lote, "situacao": "recebido", "ordem": self._ordem,
                "motivo": None, "aplicado_em": None, "corpo": corpo, "bytes": len(bruto)}
        self.lotes[id_lote] = lote
        return _ok(self._situacao(lote), 202)

    def aplicar_todos(self):
        """O que o celular faria ao sincronizar (só marca a situação)."""
        for lote in self.lotes.values():
            if lote["situacao"] == "recebido":
                lote["situacao"] = "aplicado"
                lote["aplicado_em"] = _iso(self.relogio())


def ler_retorno(url):
    """Ajuda dos testes: separa code/state/error de um endereço de retorno."""
    q = parse_qs(urlparse(url).query)
    return dict((k, v[0]) for k, v in q.items())
