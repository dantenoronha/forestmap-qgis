# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""Põe a raiz do repositório no caminho para importar forestmap.nucleo sem QGIS.

O forestmap/__init__.py não importa nada do QGIS no topo (só dentro de
classFactory), então importar forestmap.nucleo aqui é seguro.
"""
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)
