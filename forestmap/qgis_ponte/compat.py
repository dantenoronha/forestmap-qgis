# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""Pequenas pontes entre Qt5/Qt6 e QGIS 3/4.

Regra (D5): importar Qt só de qgis.PyQt e usar só API que existe desde o
QGIS 3.0. Quando algo mudou de nome, tentar o jeito novo e cair no antigo.
"""


def enum(dono, escopo, nome):
    """Lê um enum tanto no estilo Qt6 (Dono.Escopo.Nome) quanto Qt5 (Dono.Nome)."""
    grupo = getattr(dono, escopo, None)
    if grupo is not None and hasattr(grupo, nome):
        return getattr(grupo, nome)
    return getattr(dono, nome)


def executar(dialogo):
    """QDialog.exec() no Qt6; exec_() no PyQt5 antigo."""
    if hasattr(dialogo, "exec"):
        return dialogo.exec()
    return dialogo.exec_()  # pragma: no cover


def versao_qgis():
    """Versão do QGIS como inteiro (ex.: 34000), ou 0 se não der para saber."""
    try:
        from qgis.core import Qgis
        numero = getattr(Qgis, "QGIS_VERSION_INT", None)
        if numero is None:
            numero = Qgis.versionInt()
        return int(numero)
    except Exception:  # pragma: no cover
        return 0


def texto_versao_qgis():
    try:
        from qgis.core import Qgis
        texto = getattr(Qgis, "QGIS_VERSION", None)
        if texto is None:
            texto = Qgis.version()
        return str(texto).split("-")[0]
    except Exception:  # pragma: no cover
        return "?"
