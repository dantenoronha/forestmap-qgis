# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""D2 — Servidor falso, em memória, que segue docs/CONTRATO_API.md.

Usado nos testes e no MODO DEMONSTRAÇÃO (nada sai do computador). Tem chaves
que vencem, estados liberado/soBaixar/fechado, 409 idempotente, 413, 426,
429 e falhas de rede injetáveis.
"""
import base64
import hashlib
import json
import re
import secrets
import time
from urllib.parse import parse_qs, urlparse

from .cliente import ErroRede, PREFIXO, Resposta

ALFABETO_CODIGO = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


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


class ServidorFalso(object):
    URL_SITE = "https://forestmapgeo.com.br/conta/qgis?pedido="

    def __init__(self, relogio=None):
        self.relogio = relogio or time.time
        self.conta = {"nome": "Conta de Demonstração", "email": "demo@example.com",
                      "estado": "liberado", "assinatura_fim": None, "baixar_ate": None}
        self.projetos = []            # dicts do contrato (3.2)
        self.arquivos = {}            # projeto_id -> bytes do .gpkg
        self.versao_minima = "0.1.0"
        self.max_mudancas = 5000
        self.max_bytes = 20 * 1024 * 1024
        self.limite_pedidos = None    # 429 depois de N pedidos
        self.ttl_chave = 3600
        self.ttl_renovacao = 90 * 86400
        self._pedidos_conexao = {}
        self._codigos = {}
        self._codigos_reserva = {}
        self._chaves = {}
        self._renovacoes = {}
        self.lotes = {}
        self._ordem = 0
        self._falhar = 0
        self._cair_depois = 0
        self.conflitos_proximo_lote = 0
        self.historico = []           # (método, caminho, código) — para os testes
        self.computadores = []

    # ---- controles dos testes/demonstração -------------------------------------
    def falhar_proximos(self, n=1):
        """Os próximos n pedidos nem chegam (rede caiu antes)."""
        self._falhar = n

    def cair_depois_de_gravar(self, n=1):
        """Os próximos n pedidos são processados, mas a resposta se perde (F01)."""
        self._cair_depois = n

    def aprovar_no_site(self, pedido_id, negar=False):
        """O que o site faria em "Liberar": devolve o endereço de retorno local."""
        p = self._pedidos_conexao[pedido_id]
        if negar:
            return "http://127.0.0.1:%d/retorno?error=negado&state=%s" % (p["porta"], p["state"])
        code = secrets.token_urlsafe(24)
        self._codigos[code] = {"desafio": p["desafio"], "expira": self.relogio() + 120, "usado": False,
                               "computador": p["computador"]}
        return "http://127.0.0.1:%d/retorno?code=%s&state=%s" % (p["porta"], code, p["state"])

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
        self._chaves.clear()

    def adicionar_projeto(self, projeto, dados_gpkg):
        projeto = dict(projeto)
        projeto["hash"] = hashlib.sha256(dados_gpkg).hexdigest()
        self.projetos = [p for p in self.projetos if p["id"] != projeto["id"]] + [projeto]
        self.arquivos[projeto["id"]] = dados_gpkg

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
        try:
            corpo = json.loads(pedido.corpo.decode("utf-8")) if pedido.corpo else {}
        except (ValueError, UnicodeDecodeError):
            return _erro(400, erro="formato_invalido")
        if pedido.metodo == "POST" and rota.startswith("/conectar/"):
            return self._conectar(rota, corpo)
        if pedido.metodo == "POST" and rota == "/renovar":
            return self._renovar(corpo)
        uid = self._autenticar(cab)
        if uid is None:
            return _erro(401, erro="chave_vencida")
        if pedido.metodo == "POST" and rota == "/desconectar":
            ren = self._renovacoes.get(corpo.get("renovacao"))
            if ren:
                ren["revogada"] = True
            return _ok({})
        if pedido.metodo == "GET" and rota == "/conta":
            dados = dict(self.conta)
            return _ok(dados)
        estado = self.conta["estado"]
        if pedido.metodo == "GET" and rota == "/projetos":
            if estado == "fechado":
                return _erro(403, erro="sem_acesso", estado=estado)
            return _ok({"projetos": self.projetos})
        m = re.match(r"^/projetos/([^/]+)/gpkg$", rota)
        if pedido.metodo == "GET" and m:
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
        if pedido.metodo == "POST" and rota == "/lotes":
            if estado != "liberado":
                return _erro(403, erro="sem_acesso", estado=estado)
            return self._receber_lote(corpo, len(pedido.corpo or b""))
        m = re.match(r"^/lotes/([^/]+)$", rota)
        if pedido.metodo == "GET" and m:
            lote = self.lotes.get(m.group(1))
            if not lote:
                return _erro(404, erro="lote")
            return _ok(self._situacao(lote))
        return _erro(404, erro="rota")

    # ---- conectar -------------------------------------------------------------------
    def _emitir_chaves(self, computador):
        chave = secrets.token_urlsafe(32)
        renovacao = secrets.token_urlsafe(48)
        agora = self.relogio()
        self._chaves[chave] = {"uid": "demo", "expira": agora + self.ttl_chave}
        self._renovacoes[renovacao] = {"uid": "demo", "expira": agora + self.ttl_renovacao,
                                       "revogada": False, "computador": computador}
        if computador and computador not in self.computadores:
            self.computadores.append(computador)
        return _ok({"chave": chave, "expira_em": self.ttl_chave, "renovacao": renovacao,
                    "renovacao_expira_em": self.ttl_renovacao})

    def _conectar(self, rota, corpo):
        agora = self.relogio()
        if rota == "/conectar/iniciar":
            if corpo.get("metodo_desafio") != "S256" or not corpo.get("desafio") or not corpo.get("state"):
                return _erro(400, erro="formato_invalido")
            pedido_id = secrets.token_urlsafe(12)
            self._pedidos_conexao[pedido_id] = {
                "desafio": corpo["desafio"], "state": corpo["state"], "porta": int(corpo.get("porta") or 0),
                "computador": corpo.get("computador")}
            return _ok({"url": self.URL_SITE + pedido_id, "expira_em": 300, "pedido": pedido_id})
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
            return self._emitir_chaves(dados.get("computador"))
        if rota == "/conectar/codigo":
            codigo = (corpo.get("codigo") or "").upper()
            dados = self._codigos_reserva.get(codigo)
            if not dados or dados["usado"] or dados["expira"] < agora:
                return _erro(400, erro="codigo_invalido")
            dados["usado"] = True
            return self._emitir_chaves(corpo.get("computador"))
        return _erro(404, erro="rota")

    def _renovar(self, corpo):
        dados = self._renovacoes.get(corpo.get("renovacao"))
        if not dados or dados["revogada"] or dados["expira"] < self.relogio():
            return _erro(401, erro="renovacao_invalida")
        dados["revogada"] = True       # a renovação é trocada a cada uso
        return self._emitir_chaves(dados.get("computador"))

    def _autenticar(self, cab):
        valor = cab.get("authorization", "")
        if not valor.startswith("Bearer "):
            return None
        dados = self._chaves.get(valor[7:])
        if not dados or dados["expira"] < self.relogio():
            return None
        return dados["uid"]

    # ---- lotes ----------------------------------------------------------------------
    def _situacao(self, lote):
        return {"id_lote": lote["id_lote"], "situacao": lote["situacao"], "ordem": lote["ordem"],
                "conflitos": lote["conflitos"], "motivo": lote.get("motivo")}

    def _receber_lote(self, corpo, tamanho):
        id_lote = corpo.get("id_lote")
        if corpo.get("versao_formato") != 1 or not id_lote or not isinstance(corpo.get("camadas"), list):
            return _erro(400, erro="formato_invalido")
        destino = corpo.get("destino") or {}
        if sum(1 for k in ("projeto_id", "novo_projeto_nome", "sem_projeto") if destino.get(k)) != 1:
            return _erro(400, erro="formato_invalido", detalhe="destino")
        if id_lote in self.lotes:
            dados = self._situacao(self.lotes[id_lote])
            dados["ja_recebido"] = True
            return _ok(dados, 409)
        n = sum(len(c.get("mudancas") or []) for c in corpo["camadas"])
        if n > self.max_mudancas or tamanho > self.max_bytes:
            return _erro(413, erro="grande_demais", max_mudancas=self.max_mudancas,
                         max_bytes=self.max_bytes)
        self._ordem += 1
        lote = {"id_lote": id_lote, "situacao": "recebido", "ordem": self._ordem, "conflitos": 0,
                "corpo": corpo}
        if self.conflitos_proximo_lote:
            lote["situacao"] = "aplicado_com_conflito"
            lote["conflitos"] = self.conflitos_proximo_lote
            self.conflitos_proximo_lote = 0
        self.lotes[id_lote] = lote
        return _ok(self._situacao(lote), 202)

    def resolver_conflitos(self, id_lote=None):
        """A pessoa resolveu no app os conflitos (de um lote ou de todos): o lote fica
        "aplicado" com 0 conflitos e o aviso some no plugin (P1c O-2)."""
        for lote in self.lotes.values():
            if lote["situacao"] == "aplicado_com_conflito" and id_lote in (None, lote["id_lote"]):
                lote["situacao"] = "aplicado"
                lote["conflitos"] = 0

    def aplicar_todos(self):
        """O que o celular faria ao sincronizar (só marca a situação)."""
        for lote in self.lotes.values():
            if lote["situacao"] == "recebido":
                lote["situacao"] = "aplicado"


def ler_retorno(url):
    """Ajuda dos testes: separa code/state/error de um endereço de retorno."""
    q = parse_qs(urlparse(url).query)
    return dict((k, v[0]) for k, v in q.items())
