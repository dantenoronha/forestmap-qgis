# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.8 — A chave da 0.1.7, que ficava no cofre de senhas do QGIS.

A 0.1.8 guarda a chave no cofre do próprio sistema (nucleo/cofre_sistema.py)
e NUNCA pede a senha mestra. Esta ponte só lê a chave antiga se o cofre do
QGIS JÁ estiver aberto nesta sessão (masterPasswordIsSet: consulta, não pede
nada); senão a pessoa conecta de novo, uma vez. Nunca chama setMasterPassword.
"""
import json

from qgis.core import QgsApplication, QgsAuthMethodConfig
from qgis.PyQt.QtCore import QSettings

CHAVE_AUTHCFG = "forestmap/authcfg"


def _gerente_aberto():
    gerente = QgsApplication.authManager()
    if gerente is None or gerente.isDisabled() or not gerente.masterPasswordIsSet():
        return None
    return gerente


def ler_chave_antiga():
    """As chaves da 0.1.7, ou None se o cofre do QGIS não está aberto.
    LookupError = não há chave antiga."""
    config_id = QSettings().value(CHAVE_AUTHCFG, "") or ""
    if not config_id:
        raise LookupError("sem chave antiga")
    gerente = _gerente_aberto()
    if gerente is None:
        return None
    config = QgsAuthMethodConfig()
    resultado = gerente.loadAuthenticationConfig(config_id, config, True)
    if isinstance(resultado, tuple):      # algumas versões devolvem (ok, config)
        ok = resultado[0]
        if len(resultado) > 1 and isinstance(resultado[1], QgsAuthMethodConfig):
            config = resultado[1]
    else:
        ok = resultado
    if not ok or not config.isValid(True):
        return None
    try:
        chaves = json.loads(config.config("password") or "")
    except ValueError:
        return None
    return chaves if isinstance(chaves, dict) else None


def esquecer_chave_antiga():
    """Tira a chave antiga do cofre do QGIS (só se ele estiver aberto) e a
    referência das configurações. Nunca pede senha."""
    config_id = QSettings().value(CHAVE_AUTHCFG, "") or ""
    try:
        gerente = _gerente_aberto()
        if config_id and gerente is not None:
            gerente.removeAuthenticationConfig(config_id)
    finally:
        QSettings().remove(CHAVE_AUTHCFG)
