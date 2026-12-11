# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
#
# This program is free software; you can redistribute it and/or modify it
# under the terms of the GNU General Public License as published by the Free
# Software Foundation; either version 2 of the License, or (at your option)
# any later version. See the LICENSE file.
"""Plugin ForestMap para o QGIS."""


def classFactory(iface):  # noqa: N802 (nome exigido pelo QGIS)
    from .plugin import ForestMapPlugin
    return ForestMapPlugin(iface)
