# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""C1 — Representação neutra de feição (nada de QGIS aqui).

Uma feição é: id local do QGIS (fid), fm_id, fm_rev, tipo de geometria,
geometria em GeoJSON (EPSG:4674, já reprojetada pela ponte), atributos e o
veredito da validação geométrica (None = válida; texto = motivo da recusa),
que vem da ponte QGIS.
"""
import math

# Tolerância de comparação. Coordenada em grau: 1e-9 grau ≈ 0,1 mm.
TOL_COORD = 1e-9
TOL_NUMERO_ABS = 1e-9
TOL_NUMERO_REL = 1e-12

# Colunas que nunca são "atributo" (identidade e geometria).
CAMPOS_INTERNOS = frozenset(["fid", "ogc_fid", "fm_id", "fm_rev", "geom", "geometry",
                             "the_geom", "fm_protegida"])

FAMILIA = {
    "Point": "Point", "MultiPoint": "Point",
    "LineString": "LineString", "MultiLineString": "LineString",
    "Polygon": "Polygon", "MultiPolygon": "Polygon",
}


def familia(tipo):
    """Família da geometria (Multi* conta como a mesma); None se desconhecido."""
    return FAMILIA.get(tipo)


class Feicao(object):
    __slots__ = ("fid", "fm_id", "fm_rev", "tipo_geom", "geom", "atributos", "veredito")

    def __init__(self, fid, geom, atributos=None, fm_id=None, fm_rev=None, veredito=None):
        self.fid = fid
        if isinstance(fm_id, str):
            fm_id = fm_id.strip()
        self.fm_id = str(fm_id) if fm_id else None
        try:
            self.fm_rev = int(fm_rev) if fm_rev not in (None, "") else None
        except (TypeError, ValueError):
            self.fm_rev = None
        self.geom = geom
        self.tipo_geom = geom.get("type") if isinstance(geom, dict) else None
        self.atributos = dict(atributos or {})
        self.veredito = veredito

    def atributos_proprios(self):
        """Atributos sem as colunas internas."""
        return dict((k, v) for k, v in self.atributos.items() if k.lower() not in CAMPOS_INTERNOS)

    def __repr__(self):  # pragma: no cover
        return "Feicao(fid=%r, fm_id=%r, tipo=%r)" % (self.fid, self.fm_id, self.tipo_geom)


def geometria_vazia(geom):
    if not isinstance(geom, dict) or not geom.get("type"):
        return True
    coords = geom.get("coordinates")
    if coords is None:
        return True
    return _sem_numeros(coords)


def _sem_numeros(valor):
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return False
    if isinstance(valor, (list, tuple)):
        return all(_sem_numeros(v) for v in valor)
    return True


def _coords_iguais(a, b, tol):
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b):
            return False
        return all(_coords_iguais(x, y, tol) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) <= tol
    return a == b


def geometrias_iguais(a, b, tol=TOL_COORD):
    """Iguais se o tipo é o mesmo e cada coordenada difere no máximo `tol` grau."""
    if a is None or b is None:
        return a is None and b is None
    if a.get("type") != b.get("type"):
        return False
    return _coords_iguais(a.get("coordinates"), b.get("coordinates"), tol)


def valores_iguais(a, b):
    """Comparação de atributo com tolerância de arredondamento para números."""
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        fa, fb = float(a), float(b)
        if math.isnan(fa) or math.isnan(fb):
            return math.isnan(fa) and math.isnan(fb)
        return math.isclose(fa, fb, rel_tol=TOL_NUMERO_REL, abs_tol=TOL_NUMERO_ABS)
    return a == b
