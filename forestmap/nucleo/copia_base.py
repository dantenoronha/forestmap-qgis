# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""C4 — Cópia-base: o .gpkg baixado, guardado na pasta do PERFIL do QGIS.

    <raiz>/projetos/<projeto>/base-<hash>.gpkg cópia-base (referência; ninguém edita)
    <raiz>/projetos/<projeto>/<nome>.gpkg      cópia de trabalho (aberta no QGIS)
    <raiz>/projetos/<projeto>/manifesto.json   hash, nome, quando baixou
    <raiz>/projetos/<projeto>/envio.json       estado das camadas e registro de lotes
    <raiz>/contas/<membro>/projetos/<projeto>/…  o mesmo, do acervo de um membro (0.1.16)

A raiz quem dá é a ponte (pasta do perfil); aqui só caminhos e arquivos.
"""
import contextlib
import hashlib
import io
import json
import os
import re
import shutil

from . import contas

VERSAO_MANIFESTO = 1
PASTA_DAS_CONTAS = "contas"
_NOME_BASE = re.compile(r"^base-[0-9a-f]{16}\.gpkg$")


class ErroIntegridade(Exception):
    """O arquivo baixado não bate com o hash que o servidor anunciou."""


def sha256_de_bytes(dados):
    return hashlib.sha256(dados).hexdigest()


def sha256_de_arquivo(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloco)
    return h.hexdigest()


def nome_seguro(texto, reserva="projeto"):
    """Nome de arquivo/pasta sem barra, sem '..' e sem caractere estranho."""
    limpo = re.sub(r"[^0-9A-Za-zÀ-ÿ _.-]", "_", texto or "").strip(" .")
    limpo = re.sub(r"\.{2,}", "_", limpo)
    return limpo[:80] or reserva


def _gravar_atomico(caminho, dados):
    temporario = caminho + ".parcial"
    with open(temporario, "wb") as f:
        f.write(dados)
    os.replace(temporario, caminho)


def destino_da_copia(destino):
    """0.1.15 J2: o arquivo escolhido pela pessoa, sempre terminando em .gpkg."""
    destino = (destino or "").strip()
    if destino and not destino.lower().endswith(".gpkg"):
        destino += ".gpkg"
    return destino


def _mesmo_arquivo(a, b):
    def normal(c):
        return os.path.normcase(os.path.realpath(os.path.abspath(c)))
    return normal(a) == normal(b)


def salvar_copia(caminho_base, destino, proibidos, hash_esperado=None):
    """0.1.15 J2: grava em `destino` uma cópia da VERSÃO DA CONTA (a cópia-base). Nunca
    escreve por cima da cópia-base nem da cópia de trabalho (`proibidos`: ValueError);
    grava num temporário, confere o hash e só então põe no lugar. -> caminho final."""
    destino = destino_da_copia(destino)
    if not destino:
        raise ValueError("sem destino")
    for proibido in list(proibidos or []) + [caminho_base]:
        if proibido and _mesmo_arquivo(destino, proibido):
            raise ValueError("destino é uma cópia do próprio plugin")
    esperado = (hash_esperado or sha256_de_arquivo(caminho_base)).lower()
    temporario = destino + ".parcial"
    shutil.copyfile(caminho_base, temporario)
    if sha256_de_arquivo(temporario) != esperado:
        with contextlib.suppress(OSError):
            os.remove(temporario)
        raise ErroIntegridade("a cópia não confere com a versão da conta")
    os.replace(temporario, destino)
    return destino


class CopiaBase(object):
    def __init__(self, raiz):
        self.raiz = raiz

    def pasta(self, projeto_id):
        """A pasta da própria conta é a de sempre; a do membro fica à parte (0.1.16): o
        projeto da equipe tem o mesmo id em várias contas."""
        membro, projeto = contas.separar(projeto_id)
        raiz = self.raiz if membro is None else os.path.join(self.raiz, PASTA_DAS_CONTAS, membro)
        return os.path.join(raiz, "projetos", nome_seguro(projeto))

    def caminho_base(self, projeto_id):
        """O arquivo da base tem o hash no nome (base-<hash>.gpkg): uma base nova
        nunca é gravada por cima da velha, que o QGIS pode ainda estar segurando
        (no Windows o arquivo aberto não pode ser substituído)."""
        arquivo = (self.ler_manifesto(projeto_id) or {}).get("arquivo") or ""
        if not _NOME_BASE.match(arquivo):
            arquivo = "base.gpkg"
        return os.path.join(self.pasta(projeto_id), arquivo)

    def _apagar_bases_velhas(self, projeto_id, manter):
        pasta = self.pasta(projeto_id)
        for nome in os.listdir(pasta):
            if nome != manter and (_NOME_BASE.match(nome) or nome.startswith("base.gpkg")):
                with contextlib.suppress(OSError):  # ainda aberta no QGIS: sai na próxima vez
                    os.remove(os.path.join(pasta, nome))

    def caminho_trabalho(self, projeto_id, nome):
        return os.path.join(self.pasta(projeto_id), nome_seguro(nome) + ".gpkg")

    def _manifesto(self, projeto_id):
        return os.path.join(self.pasta(projeto_id), "manifesto.json")

    def _envio(self, projeto_id):
        return os.path.join(self.pasta(projeto_id), "envio.json")

    # ---- cópia-base ---------------------------------------------------------
    def gravar_base(self, projeto_id, dados, nome, hash_servidor=None, agora_iso=None):
        """Grava o .gpkg baixado. Recusa se o hash não bate com o anunciado."""
        h = sha256_de_bytes(dados)
        if hash_servidor and hash_servidor.lower() != h:
            raise ErroIntegridade("hash do arquivo baixado não confere")
        os.makedirs(self.pasta(projeto_id), exist_ok=True)
        arquivo = "base-%s.gpkg" % h[:16]
        caminho = os.path.join(self.pasta(projeto_id), arquivo)
        if not (os.path.isfile(caminho) and sha256_de_arquivo(caminho) == h):
            _gravar_atomico(caminho, dados)
        manifesto = {"versao": VERSAO_MANIFESTO, "projeto_id": projeto_id, "nome": nome,
                     "hash": h, "baixado_em": agora_iso, "arquivo": arquivo}
        _gravar_atomico(self._manifesto(projeto_id),
                        json.dumps(manifesto, ensure_ascii=False, indent=1).encode("utf-8"))
        self._apagar_bases_velhas(projeto_id, arquivo)
        return manifesto

    def ler_manifesto(self, projeto_id):
        try:
            with io.open(self._manifesto(projeto_id), "r", encoding="utf-8") as f:
                return json.load(f)
        except (IOError, OSError, ValueError):
            return None

    def base_valida(self, projeto_id):
        manifesto = self.ler_manifesto(projeto_id)
        caminho = self.caminho_base(projeto_id)
        if not manifesto or not os.path.isfile(caminho):
            return False
        return sha256_de_arquivo(caminho) == manifesto.get("hash")

    def precisa_baixar(self, projeto_id, hash_servidor):
        if not self.base_valida(projeto_id):
            return True
        return (self.ler_manifesto(projeto_id) or {}).get("hash") != (hash_servidor or "").lower()

    def criar_copia_trabalho(self, projeto_id, nome):
        destino = self.caminho_trabalho(projeto_id, nome)
        shutil.copyfile(self.caminho_base(projeto_id), destino + ".parcial")
        os.replace(destino + ".parcial", destino)
        return destino

    # ---- estado do envio ----------------------------------------------------
    def ler_envio(self, projeto_id):
        try:
            with io.open(self._envio(projeto_id), "r", encoding="utf-8") as f:
                return json.load(f)
        except (IOError, OSError, ValueError):
            return {}

    def gravar_envio(self, projeto_id, dados):
        os.makedirs(self.pasta(projeto_id), exist_ok=True)
        _gravar_atomico(self._envio(projeto_id),
                        json.dumps(dados, ensure_ascii=False, sort_keys=True).encode("utf-8"))

    # ---- 0.1.11: imagens já enviadas (por destino) -------------------------------
    def _mapas_enviados(self, chave_destino):
        return os.path.join(self.pasta(chave_destino), "mapas_enviados.json")

    def ler_mapas_enviados(self, chave_destino):
        """{chave do arquivo local: {sha, hora}} — ver mapas.chave_do_raster."""
        try:
            with io.open(self._mapas_enviados(chave_destino), "r", encoding="utf-8") as f:
                dados = json.load(f)
        except (IOError, OSError, ValueError):
            return {}
        return dados if isinstance(dados, dict) else {}

    def gravar_mapas_enviados(self, chave_destino, dados):
        os.makedirs(self.pasta(chave_destino), exist_ok=True)
        _gravar_atomico(self._mapas_enviados(chave_destino),
                        json.dumps(dados, ensure_ascii=False, sort_keys=True).encode("utf-8"))
