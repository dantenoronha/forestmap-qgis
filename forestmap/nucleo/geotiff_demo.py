# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.11 M5 — GeoTIFF pequeno, escrito só com a biblioteca padrão.

Para os mapas FICTÍCIOS do modo demonstração e dos testes (nada binário vai no
zip do plugin: as imagens nascem daqui). TIFF básico, sem compressão, 8 bits,
1 banda (cinza) ou 3 bandas (RGB), uma faixa só, com as chaves de georreferência
(ModelPixelScale, ModelTiepoint, GeoKeyDirectory) em EPSG:4326.
"""
import struct

_SHORT, _LONG, _DOUBLE = 3, 4, 12
_TAMANHO_TIPO = {_SHORT: 2, _LONG: 4, _DOUBLE: 8}
_FORMATO_TIPO = {_SHORT: "H", _LONG: "I", _DOUBLE: "d"}


def pixels_de_exemplo(largura, altura, bandas, semente=1):
    """Um desenho fictício (gradiente com faixas), bytes intercalados por banda."""
    saida = bytearray()
    for y in range(altura):
        for x in range(largura):
            base = (x * 7 + y * 3 + semente * 40) % 256
            if bandas == 1:
                saida.append(base)
            else:
                verde = 90 + ((x // 8 + y // 8 + semente) % 2) * 60
                saida.extend((base // 3, verde, (255 - base) // 4))
    return bytes(saida)


def geotiff(largura, altura, bandas, x0, y0, passo, pixels=None, epsg=4326):
    """Bytes de um GeoTIFF: canto superior esquerdo (x0, y0), pixel quadrado [passo]."""
    if bandas not in (1, 3):
        raise ValueError("bandas: 1 ou 3")
    pixels = pixels if pixels is not None else pixels_de_exemplo(largura, altura, bandas)
    if len(pixels) != largura * altura * bandas:
        raise ValueError("tamanho dos pixels")
    geokeys = [1, 1, 0, 3,
               1024, 0, 1, 2,        # GTModelType = geográfico
               1025, 0, 1, 1,        # GTRasterType = PixelIsArea
               2048, 0, 1, int(epsg)]
    entradas = [
        (256, _LONG, [largura]), (257, _LONG, [altura]), (258, _SHORT, [8] * bandas), (259, _SHORT, [1]),
        (262, _SHORT, [1 if bandas == 1 else 2]), (273, _LONG, [0]), (277, _SHORT, [bandas]),
        (278, _LONG, [altura]), (279, _LONG, [len(pixels)]), (284, _SHORT, [1]),
        (33550, _DOUBLE, [float(passo), float(passo), 0.0]),
        (33922, _DOUBLE, [0.0, 0.0, 0.0, float(x0), float(y0), 0.0]),
        (34735, _SHORT, geokeys),
    ]
    inicio_ifd = 8
    tamanho_ifd = 2 + 12 * len(entradas) + 4
    fora = inicio_ifd + tamanho_ifd          # onde começam os valores que não cabem em 4 bytes
    extras = bytearray()
    registros = []
    for etiqueta, tipo, valores in entradas:
        dados = struct.pack("<%d%s" % (len(valores), _FORMATO_TIPO[tipo]), *valores)
        if len(dados) <= 4:
            registros.append([etiqueta, tipo, len(valores), dados.ljust(4, b"\0"), None])
        else:
            if len(extras) % 2:
                extras.append(0)
            registros.append([etiqueta, tipo, len(valores), None, fora + len(extras)])
            extras.extend(dados)
    if len(extras) % 2:
        extras.append(0)
    inicio_pixels = fora + len(extras)
    ifd = bytearray(struct.pack("<H", len(registros)))
    for etiqueta, tipo, n, dados, deslocamento in registros:
        if etiqueta == 273:
            dados = struct.pack("<I", inicio_pixels)
        valor = dados if dados is not None else struct.pack("<I", deslocamento)
        ifd.extend(struct.pack("<HHI", etiqueta, tipo, n) + valor)
    ifd.extend(struct.pack("<I", 0))
    return b"II*\0" + struct.pack("<I", inicio_ifd) + bytes(ifd) + bytes(extras) + pixels


def ler_etiquetas(dados):
    """Leitura simples das etiquetas (para os testes conferirem o arquivo)."""
    if dados[:4] != b"II*\0":
        raise ValueError("não é TIFF little-endian")
    (inicio,) = struct.unpack_from("<I", dados, 4)
    (n,) = struct.unpack_from("<H", dados, inicio)
    saida = {}
    for i in range(n):
        etiqueta, tipo, conta = struct.unpack_from("<HHI", dados, inicio + 2 + 12 * i)
        tam = _TAMANHO_TIPO[tipo] * conta
        pos = inicio + 2 + 12 * i + 8
        if tam > 4:
            (pos,) = struct.unpack_from("<I", dados, pos)
        saida[etiqueta] = list(struct.unpack_from("<%d%s" % (conta, _FORMATO_TIPO[tipo]), dados, pos))
    return saida
