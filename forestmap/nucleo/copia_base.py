# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""C4 — Cópia-base: o .gpkg baixado, guardado na pasta do PERFIL do QGIS.

    <raiz>/projetos/<projeto>/base.gpkg        cópia-base (referência; ninguém edita)
    <raiz>/projetos/<projeto>/<nome>.gpkg      cópia de trabalho (aberta no QGIS)
    <raiz>/projetos/<projeto>/manifesto.json   hash, nome, quando baixou
    <raiz>/projetos/<projeto>/envio.json       estado das camadas e registro de lotes

A raiz quem dá é a ponte (pasta do perfil); aqui só caminhos e arquivos.
"""
import hashlib
import io
import json
import os
import re
import shutil

VERSAO_MANIFESTO = 1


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


class CopiaBase(object):
    def __init__(self, raiz):
        self.raiz = raiz

    def pasta(self, projeto_id):
        return os.path.join(self.raiz, "projetos", nome_seguro(projeto_id))

    def caminho_base(self, projeto_id):
        return os.path.join(self.pasta(projeto_id), "base.gpkg")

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
        _gravar_atomico(self.caminho_base(projeto_id), dados)
        manifesto = {"versao": VERSAO_MANIFESTO, "projeto_id": projeto_id, "nome": nome,
                     "hash": h, "baixado_em": agora_iso}
        _gravar_atomico(self._manifesto(projeto_id),
                        json.dumps(manifesto, ensure_ascii=False, indent=1).encode("utf-8"))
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
