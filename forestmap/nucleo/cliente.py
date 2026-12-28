# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""D1 — Cliente do contrato (docs/CONTRATO_API.md), independente da rede.

O cliente fala com um "transporte" de interface mínima: enviar(Pedido) ->
Resposta, ou ErroRede. Há dois: o do QGIS (qgis_ponte/rede_qgis.py, usa a
rede do QGIS) e o servidor falso (servidor_falso.py, memória: testes e modo
demonstração). As chaves ficam num "cofre" (ler/gravar/apagar): no QGIS é o
cofre do próprio sistema (nucleo/cofre_sistema.py, 0.1.8); nos testes, memória.
"""
import json
import time
from urllib.parse import quote

from .lote import montar_lotes, registrar_aceite

PREFIXO = "/qgis"
CABECALHO_DO_MEMBRO = "X-ForestMap-Membro"
CABECALHO_DA_CONTA = "x-forestmap-conta"
TEMPO_PADRAO = 30
TEMPO_DOWNLOAD = 120
MARGEM_RENOVAR = 60   # renova a chave de acesso 1 min antes de vencer


# ---- tipos do transporte -------------------------------------------------------
class Pedido(object):
    def __init__(self, metodo, caminho, corpo=None, cabecalhos=None, tempo_limite=TEMPO_PADRAO):
        self.metodo = metodo
        self.caminho = caminho
        self.corpo = corpo
        self.cabecalhos = dict(cabecalhos or {})
        self.tempo_limite = tempo_limite


class Resposta(object):
    def __init__(self, codigo, corpo=b"", cabecalhos=None):
        self.codigo = int(codigo)
        self.corpo = corpo or b""
        self.cabecalhos = dict((k.lower(), v) for k, v in (cabecalhos or {}).items())

    def json(self):
        if not self.corpo:
            return {}
        try:
            dados = json.loads(self.corpo.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return {}
        return dados if isinstance(dados, dict) else {}


# ---- erros ------------------------------------------------------------------------
class ErroRede(Exception):
    """Sem conexão, tempo esgotado, TLS recusado: nada foi confirmado."""


class ErroServidor(Exception):
    def __init__(self, codigo, dados=None):
        Exception.__init__(self, "HTTP %s" % codigo)
        self.codigo = codigo
        self.dados = dados or {}


class SemConexao(ErroServidor):
    """Sem chaves, ou a renovação foi recusada: voltar ao estado A."""


class SemAcesso(ErroServidor):
    """403: a conta não pode (estado = fechado | soBaixar)."""

    @property
    def estado(self):
        return self.dados.get("estado", "fechado")


class SemPermissaoDaEquipe(ErroServidor):
    """0.1.16: o acervo do membro não abre mais (saiu da equipe, contrato acabado, sem o
    Profissional). Não é a própria conta: volta para "Minha conta", nunca à tela C."""


class ContaErrada(ErroServidor):
    """0.1.16: a resposta não veio da conta pedida (servidor antigo ignora o cabeçalho e
    devolveria a PRÓPRIA conta). Nada dela é usado."""


class GrandeDemais(ErroServidor):
    pass


class FilaCheia(ErroServidor):
    """S1: 413 "fila_cheia" — há envios demais esperando o celular aplicar.
    Dividir não adianta: é esperar o app aplicar e tentar de novo."""


class NuvemRecusou(ErroServidor):
    """0.1.11: 403 da NUVEM de arquivos ao enviar uma imagem (cota cheia, teste
    grátis, sem assinatura). Não é "sem acesso" ao plugin: não leva à tela C."""

    @property
    def motivo(self):
        return self.dados.get("erro") or ""


MOTIVOS_DA_NUVEM = ("cota", "teste", "sem_assinatura", "fora_do_prazo")


class AtualizePlugin(ErroServidor):
    pass


class LimiteExcedido(ErroServidor):
    pass


ERROS_POR_CODIGO = {403: SemAcesso, 413: GrandeDemais, 426: AtualizePlugin, 429: LimiteExcedido}


# ---- cofre em memória (testes/demonstração) --------------------------------------
class CofreMemoria(object):
    def __init__(self):
        self._chaves = None

    def ler(self):
        return dict(self._chaves) if self._chaves else None

    def gravar(self, chaves):
        self._chaves = dict(chaves)

    def apagar(self):
        self._chaves = None


# ---- cliente ------------------------------------------------------------------------
class Cliente(object):
    def __init__(self, transporte, cofre, versao_plugin, versao_qgis, relogio=time.time, membro=None):
        self.membro = membro          # 0.1.16: None = a própria conta
        self.transporte = transporte
        self.cofre = cofre
        self.versao_plugin = versao_plugin
        self.versao_qgis = versao_qgis
        self.relogio = relogio
        self.o_que_recebe = {}        # 0.1.19: o que o celular da conta sabe receber
        self.marca_projetos = None    # 0.1.11 L1: a ETag da última lista recebida

    def para_membro(self, membro):
        """0.1.16: o mesmo acesso (mesmas chaves), aberto no acervo de `membro`."""
        return Cliente(self.transporte, self.cofre, self.versao_plugin, self.versao_qgis, self.relogio, membro)

    def _conferir_conta(self, resposta):
        if self.membro is not None and resposta.cabecalhos.get(CABECALHO_DA_CONTA) != self.membro:
            raise ContaErrada(resposta.codigo, {"erro": "conta"})

    # ---- baixo nível --------------------------------------------------------
    def _cabecalhos(self, chave=None, extra=None):
        cab = {"X-ForestMap-Plugin": self.versao_plugin, "X-ForestMap-QGIS": self.versao_qgis,
               "Accept": "application/json"}
        if chave:
            cab["Authorization"] = "Bearer " + chave
        cab.update(extra or {})
        return cab

    def _chave_valida(self):
        chaves = self.cofre.ler()
        if not chaves or not chaves.get("renovacao"):
            raise SemConexao(401, {"erro": "sem_chave"})
        if float(chaves.get("expira_ts") or 0) - MARGEM_RENOVAR <= self.relogio():
            chaves = self.renovar()
        return chaves["chave"]

    def _pedir(self, metodo, rota, dados=None, autenticado=True, tempo=TEMPO_PADRAO, extra=None,
               aceitar=(200, 202)):
        corpo = None
        cab_extra = dict(extra or {})
        if self.membro is not None:
            cab_extra[CABECALHO_DO_MEMBRO] = self.membro
        if dados is not None:
            corpo = json.dumps(dados, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            cab_extra["Content-Type"] = "application/json"
        for tentativa in (1, 2):
            chave = self._chave_valida() if autenticado else None
            pedido = Pedido(metodo, PREFIXO + rota, corpo, self._cabecalhos(chave, cab_extra), tempo)
            resposta = self.transporte.enviar(pedido)
            if resposta.codigo == 401 and autenticado and tentativa == 1:
                self.renovar()          # 401: renova e repete UMA vez
                continue
            break
        if resposta.codigo in aceitar:
            self._conferir_conta(resposta)
            return resposta
        if resposta.codigo == 401:
            if autenticado:
                self.cofre.apagar()     # recusada mesmo depois de renovar: volta ao estado A
            raise SemConexao(401, resposta.json())
        dados = resposta.json()
        if resposta.codigo == 413 and dados.get("erro") == "fila_cheia":
            raise FilaCheia(413, dados)
        if self.membro is not None and resposta.codigo == 403 and dados.get("erro") not in MOTIVOS_DA_NUVEM:
            raise SemPermissaoDaEquipe(403, dados)
        classe = ERROS_POR_CODIGO.get(resposta.codigo, ErroServidor)
        raise classe(resposta.codigo, dados)

    def _guardar_chaves(self, dados):
        agora = self.relogio()
        chaves = {
            "chave": dados["chave"],
            "expira_ts": agora + float(dados.get("expira_em") or 3600),
            "renovacao": dados["renovacao"],
            "renovacao_expira_ts": agora + float(dados.get("renovacao_expira_em") or 0),
        }
        self.cofre.gravar(chaves)
        return chaves

    # ---- conectar -------------------------------------------------------------
    def iniciar_conexao(self, desafio, state, porta, computador):
        return self._pedir("POST", "/conectar/iniciar", {
            "desafio": desafio, "metodo_desafio": "S256", "state": state, "porta": porta,
            "computador": computador, "versao_qgis": self.versao_qgis,
            "versao_plugin": self.versao_plugin}, autenticado=False).json()

    def trocar_codigo(self, code, verificador):
        r = self._pedir("POST", "/conectar/trocar", {"code": code, "verificador": verificador},
                        autenticado=False)
        return self._guardar_chaves(r.json())

    def conectar_por_codigo(self, codigo, computador):
        r = self._pedir("POST", "/conectar/codigo", {
            "codigo": codigo, "computador": computador, "versao_qgis": self.versao_qgis,
            "versao_plugin": self.versao_plugin}, autenticado=False)
        return self._guardar_chaves(r.json())

    def renovar(self):
        chaves = self.cofre.ler() or {}
        if not chaves.get("renovacao"):
            raise SemConexao(401, {"erro": "sem_chave"})
        pedido = Pedido("POST", PREFIXO + "/renovar",
                        json.dumps({"renovacao": chaves["renovacao"]}).encode("utf-8"),
                        self._cabecalhos(None, {"Content-Type": "application/json"}))
        resposta = self.transporte.enviar(pedido)
        if resposta.codigo == 200:
            return self._guardar_chaves(resposta.json())
        if resposta.codigo == 401:
            self.cofre.apagar()     # renovação recusada/revogada: volta ao estado A
            raise SemConexao(401, resposta.json())
        classe = ERROS_POR_CODIGO.get(resposta.codigo, ErroServidor)
        raise classe(resposta.codigo, resposta.json())

    def conectado(self):
        return bool((self.cofre.ler() or {}).get("renovacao"))

    def desconectar(self):
        """Apaga as chaves SEMPRE; avisar o servidor é tentativa (pode falhar)."""
        chaves = self.cofre.ler() or {}
        try:
            if chaves.get("renovacao"):
                self.transporte.enviar(Pedido(
                    "POST", PREFIXO + "/desconectar",
                    json.dumps({"renovacao": chaves["renovacao"]}).encode("utf-8"),
                    self._cabecalhos(chaves.get("chave"), {"Content-Type": "application/json"})))
        except ErroRede:
            pass
        finally:
            self.cofre.apagar()

    # ---- conta e projetos -----------------------------------------------------
    def conta(self):
        return self._pedir("GET", "/conta").json()

    def projetos(self):
        r = self._pedir("GET", "/projetos")
        return self._guardar_lista(r)

    def _guardar_lista(self, r):
        dados = r.json()
        self.marca_projetos = r.cabecalhos.get("etag") or None
        # Servidor antigo não manda os campos: fica vazio (imagens.relevo_na_conta).
        self.o_que_recebe = dict((k, dados[k]) for k in ("recebe_relevo", "versao_do_app_conhecida")
                                 if isinstance(dados.get(k), bool))
        return dados.get("projetos", [])

    def projetos_se_mudou(self, tempo=10):
        """0.1.11 L1: a lista só se mudou desde a última (If-None-Match com a marca).
        -> a lista nova, ou None quando o servidor disse 304 (nada mudou)."""
        extra = {"If-None-Match": self.marca_projetos} if self.marca_projetos else None
        r = self._pedir("GET", "/projetos", tempo=tempo, extra=extra, aceitar=(200, 304))
        if r.codigo == 304:
            return None
        return self._guardar_lista(r)

    # ---- 0.1.11 mapas (CONTRATO_API.md seção 10) -------------------------------
    def mapas_do_projeto(self, projeto_id):
        """A lista de mapas do projeto. Servidor antigo (404) = nenhum mapa."""
        try:
            dados = self._pedir("GET", "/projetos/%s/mapas" % quote(projeto_id, safe="")).json()
        except ErroServidor as erro:
            if erro.codigo == 404:
                return []
            raise
        mapas = dados.get("mapas")
        return [m for m in mapas if isinstance(m, dict)] if isinstance(mapas, list) else []

    def url_para_baixar(self, sha256):
        """{url, expira_em, tamanho} de um arquivo de mapa da conta."""
        return self._pedir("POST", "/arquivos/baixar", {"sha256": sha256}).json()

    def _pedir_na_nuvem(self, rota, corpo):
        try:
            return self._pedir("POST", rota, corpo).json()
        except SemAcesso as erro:
            if erro.dados.get("erro") in MOTIVOS_DA_NUVEM:
                raise NuvemRecusou(403, erro.dados)
            raise

    def pedir_envio(self, envio):
        """[envio] = {sha256, tamanho, nome, tipo, projeto_id}."""
        return self._pedir_na_nuvem("/arquivos/pedir-envio", envio)

    def confirmar_envio(self, envio, upload_id, partes):
        corpo = dict(envio, uploadId=upload_id, partes=partes)
        return self._pedir_na_nuvem("/arquivos/confirmar-envio", corpo)

    def baixar_gpkg(self, projeto_id, hash_atual=None):
        """(bytes, etag) ou (None, etag) quando não mudou (304)."""
        extra = {"If-None-Match": '"%s"' % hash_atual} if hash_atual else None
        r = self._pedir("GET", "/projetos/%s/gpkg" % projeto_id, tempo=TEMPO_DOWNLOAD, extra=extra,
                        aceitar=(200, 304))
        etag = (r.cabecalhos.get("etag") or "").strip('"')
        if r.codigo == 304:
            return None, etag or hash_atual
        return r.corpo, etag

    # ---- lotes ------------------------------------------------------------------
    def enviar_lote(self, lote):
        """202 = aceito; 409 = o mesmo id já tinha sido aceito -> também sucesso."""
        r = self._pedir("POST", "/lotes", lote.conteudo, aceitar=(200, 202, 409))
        dados = r.json()
        if r.codigo == 409:
            dados["ja_recebido"] = True
        return dados

    def situacao_lote(self, id_lote):
        return self._pedir("GET", "/lotes/%s" % id_lote).json()


# ---- orquestração do envio (F01, F02, F14, 413) ------------------------------------
class ResultadoEnvio(object):
    def __init__(self):
        self.aceitos = []        # ids aceitos (202 ou 409)
        self.repetidos = []      # ids que voltaram 409 (já estavam na conta)
        self.erro = None         # exceção que parou o envio (None = tudo foi)
        self.dividiu = False

    @property
    def completo(self):
        return self.erro is None


def enviar_mudancas(cliente, comparar_tudo, destino, computador, estados, registro, agora,
                    limites=None):
    """Compara, monta e envia. `comparar_tudo()` devolve os ResultadoCamada atuais.

    - Rede caiu (F01): para; o lote fica "não enviado" no registro, com o MESMO id.
    - 409 (F02): sucesso idempotente.
    - 413: monta de novo com os limites que o servidor informou e continua (uma vez).
    """
    saida = ResultadoEnvio()
    limites = dict(limites or {})
    for rodada in (1, 2):
        lotes = montar_lotes(comparar_tudo(), destino, computador, registro, agora(), **limites)
        try:
            for lote in lotes:
                resposta = cliente.enviar_lote(lote)
                registrar_aceite(lote, estados, registro, resposta, agora())
                saida.aceitos.append(lote.id_lote)
                if resposta.get("ja_recebido"):
                    saida.repetidos.append(lote.id_lote)
            return saida
        except GrandeDemais as erro:
            if rodada == 2:
                saida.erro = erro
                return saida
            saida.dividiu = True
            novo_max = int(erro.dados.get("max_mudancas") or 5000)
            novo_bytes = int(erro.dados.get("max_bytes") or 20 * 1024 * 1024)
            limites = {"max_mudancas": max(1, min(novo_max, limites.get("max_mudancas", novo_max)) // 2),
                       "max_bytes": max(4096, min(novo_bytes, limites.get("max_bytes", novo_bytes)) // 2)}
        except (ErroRede, ErroServidor) as erro:
            saida.erro = erro
            return saida
    return saida  # pragma: no cover
