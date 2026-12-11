# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""Ajudantes dos testes: feições e geradores de id previsíveis."""
import copy

from forestmap.nucleo.comparar import EstadoCamada, InfoCamada
from forestmap.nucleo.feicao import Feicao


def ponto(x, y):
    return {"type": "Point", "coordinates": [x, y]}


def linha(*pts):
    return {"type": "LineString", "coordinates": [list(p) for p in pts]}


def area(x, y, lado=0.001):
    anel = [[x, y], [x + lado, y], [x + lado, y + lado], [x, y + lado], [x, y]]
    return {"type": "Polygon", "coordinates": [anel]}


def F(fid, geom, fm_id=None, rev=None, veredito=None, **atributos):
    return Feicao(fid, geom, atributos, fm_id=fm_id, fm_rev=rev, veredito=veredito)


class Contador(object):
    """novo_id previsível: id-1, id-2, ..."""

    def __init__(self, prefixo="id"):
        self.n = 0
        self.prefixo = prefixo

    def __call__(self):
        self.n += 1
        return "%s-%d" % (self.prefixo, self.n)


def info_pontos(**kw):
    dados = dict(chave="camada-pontos", nome="Pontos", tipo_geom="Point", fm_layer_id="pontos",
                 tipo_geom_base="Point", tem_coluna_fm_id=True)
    dados.update(kw)
    return InfoCamada(**dados)


def base_pontos():
    return [
        F(1, ponto(-55.47, -11.86), fm_id="a", rev=3, nome="Nascente", descricao="olho d'água"),
        F(2, ponto(-55.46, -11.85), fm_id="b", rev=1, nome="Porteira", descricao=None),
        F(3, ponto(-55.45, -11.84), fm_id="c", rev=7, nome="Sede", descricao="casa"),
    ]


def copia(feicoes):
    return [Feicao(f.fid, copy.deepcopy(f.geom), dict(f.atributos), fm_id=f.fm_id, fm_rev=f.fm_rev,
                   veredito=f.veredito) for f in feicoes]


def estado():
    return EstadoCamada()
