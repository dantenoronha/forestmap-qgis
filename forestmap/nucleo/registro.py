# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""E4 — Log sem segredo: nunca chave, código ou e-mail completo."""
import re

_EMAIL = re.compile(r"([A-Za-z0-9._%+-])[A-Za-z0-9._%+-]*@([A-Za-z0-9.-]+\.[A-Za-z]{2,})")
_BEARER = re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/=]+", re.IGNORECASE)
_PARAMS = re.compile(r"((?:code|state|chave|renovacao|verificador|codigo|token)[\"']?\s*[=:]\s*[\"']?)"
                     r"[A-Za-z0-9\-._~+/=]{4,}", re.IGNORECASE)


def mascarar_email(email):
    """'joao.campo@example.com' -> 'j***@example.com'."""
    return _EMAIL.sub(lambda m: m.group(1) + "***@" + m.group(2), email or "")


def limpar(texto):
    """Tira do texto qualquer coisa com cara de segredo antes de ir para o log."""
    texto = _BEARER.sub(lambda m: m.group(1) + "***", str(texto))
    texto = _PARAMS.sub(lambda m: m.group(1) + "***", texto)
    return mascarar_email(texto)
