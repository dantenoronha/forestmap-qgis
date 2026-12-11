# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""E3 — Chaves SÓ no cofre do QGIS (QgsAuthManager, banco qgis-auth.db
criptografado pela senha mestra). Nunca em QSettings, arquivo ou log.

Em QSettings fica apenas o identificador da configuração (authcfg), que não
é segredo: sem a senha mestra ele não abre nada.
"""
import json

from qgis.core import QgsApplication, QgsAuthMethodConfig
from qgis.PyQt.QtCore import QSettings

CHAVE_AUTHCFG = "forestmap/authcfg"
NOME_CONFIG = "ForestMap (QGIS)"


class CofreIndisponivel(Exception):
    """A pessoa não criou/digitou a senha mestra, ou o cofre está desligado."""


class CofreQgis(object):
    def __init__(self):
        self._config_id = QSettings().value(CHAVE_AUTHCFG, "") or ""

    def _gerente(self):
        gerente = QgsApplication.authManager()
        if gerente is None or gerente.isDisabled():
            raise CofreIndisponivel("cofre de senhas do QGIS desligado")
        # pede a senha mestra (cria na primeira vez); False = a pessoa cancelou
        if not gerente.setMasterPassword(True):
            raise CofreIndisponivel("senha mestra não informada")
        return gerente

    def ler(self):
        if not self._config_id:
            return None
        gerente = self._gerente()
        config = QgsAuthMethodConfig()
        resultado = gerente.loadAuthenticationConfig(self._config_id, config, True)
        if isinstance(resultado, tuple):      # algumas versões devolvem (ok, config)
            ok = resultado[0]
            if len(resultado) > 1 and isinstance(resultado[1], QgsAuthMethodConfig):
                config = resultado[1]
        else:
            ok = resultado
        if not ok or not config.isValid(True):
            return None
        try:
            return json.loads(config.config("password") or "")
        except ValueError:
            return None

    def gravar(self, chaves):
        gerente = self._gerente()
        config = QgsAuthMethodConfig()
        config.setName(NOME_CONFIG)
        config.setMethod("Basic")
        config.setConfig("username", "forestmap")
        config.setConfig("password", json.dumps(chaves))
        if self._config_id:
            config.setId(self._config_id)
            ok = gerente.updateAuthenticationConfig(config)
        else:
            ok = gerente.storeAuthenticationConfig(config)
            if isinstance(ok, tuple):
                ok, config = ok[0], (ok[1] if len(ok) > 1 else config)
        if not ok or not config.id():
            raise CofreIndisponivel("não deu para gravar no cofre do QGIS")
        self._config_id = config.id()
        QSettings().setValue(CHAVE_AUTHCFG, self._config_id)

    def apagar(self):
        if self._config_id:
            try:
                gerente = QgsApplication.authManager()
                if gerente is not None and not gerente.isDisabled():
                    gerente.removeAuthenticationConfig(self._config_id)
            finally:
                QSettings().remove(CHAVE_AUTHCFG)
                self._config_id = ""
