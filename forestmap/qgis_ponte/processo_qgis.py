# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.8 — Roda um programa do sistema (security no macOS, secret-tool no
Linux) pelo QProcess do QGIS. O segredo vai pela ENTRADA PADRÃO, nunca na
linha de comando. Devolve (código de saída, saída padrão)."""
from qgis.PyQt.QtCore import QProcess

ESPERA_MS = 30000


def rodar(argumentos, entrada=None):
    processo = QProcess()
    processo.start(argumentos[0], list(argumentos[1:]))
    if not processo.waitForStarted(ESPERA_MS):
        raise OSError("programa do sistema não abriu: %s" % argumentos[0])
    if entrada is not None:
        processo.write(entrada.encode("utf-8"))
    processo.closeWriteChannel()
    if not processo.waitForFinished(ESPERA_MS):
        processo.kill()
        raise OSError("programa do sistema não respondeu: %s" % argumentos[0])
    saida = bytes(processo.readAllStandardOutput()).decode("utf-8", "replace")
    return processo.exitCode(), saida
