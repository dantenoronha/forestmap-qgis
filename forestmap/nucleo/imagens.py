# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.19 — Decisões das IMAGENS que vão ao celular, sem Qt (testáveis com pytest).

O que aparece na lista e o que é mapa de fundo mundial; se o app mostra o arquivo
igual ao QGIS; área, detalhe e tamanho da imagem online; relevo ou imagem; os
endereços dos pedaços. A ponte (qgis_ponte/ler_imagem.py) monta o retrato da
camada; o que gera o arquivo está em qgis_ponte/gerar_imagem.py.
"""
import hashlib
import math
import os
import re
import unicodedata
from urllib.parse import parse_qsl, quote, unquote, urlencode, urlsplit

from . import mapas, textos

# ---- o endereço de dentro ------------------------------------------------------------------------
# Domínios de mapa de fundo mundial (e os subdomínios deles). O domínio inteiro é
# comparado, nunca um pedaço do texto. Ficam de fora os que também guardam imagem da
# própria pessoa (tiles.arcgis.com, storage.googleapis.com).
DOMINIOS_DE_FUNDO = (
    "google.com", "google.com.br", "maps.googleapis.com", "tile.googleapis.com",
    "khm.googleapis.com", "khms0.googleapis.com", "khms1.googleapis.com", "khms2.googleapis.com",
    "khms3.googleapis.com", "arcgisonline.com", "basemaps.arcgis.com", "basemapstyles-api.arcgis.com",
    "ibasemaps-api.arcgis.com", "maptiles.arcgis.com", "openstreetmap.org", "openstreetmap.fr",
    "openstreetmap.de", "osm.org", "opentopomap.org", "bing.com", "virtualearth.net", "mapbox.com",
    "carto.com", "cartocdn.com", "maptiler.com", "stadiamaps.com", "thunderforest.com")
DOMINIOS_EARTH_ENGINE = ("earthengine.googleapis.com", "earthengine-highvolume.googleapis.com")

# quem pediu a imagem não é de onde ela vem
_REFERENCIA = re.compile(r"(http-header:)?referer=[^&]*", re.IGNORECASE)
_ENDERECO = re.compile(r"https?://[^\s'\"<>|&]+", re.IGNORECASE)


def _abrir_texto(texto):
    """A fonte com os %XX desfeitos (até 2 vezes) e as chaves {switch:a,b} resolvidas."""
    for _ in range(2):
        novo = unquote(texto)
        if novo == texto:
            break
        texto = novo
    return re.sub(r"\{switch:([^,}]*)[^}]*\}", r"\1", texto)


def dominios_da_fonte(fonte, texto_xml=""):
    """Os domínios de todos os endereços dentro da fonte (parâmetros do QGIS, /vsicurl/,
    WMTS, ou o XML de serviço do GDAL em [texto_xml]). PURA."""
    achados = []
    for texto in (fonte or "", texto_xml or ""):
        for endereco in _ENDERECO.findall(_abrir_texto(_REFERENCIA.sub("", texto))):
            try:
                host = (urlsplit(endereco).hostname or "").rstrip(".").lower()
            except ValueError:
                continue
            if host and host not in achados:
                achados.append(host)
    return achados


def _e_do_dominio(host, dominios):
    return any(host == d or host.endswith("." + d) for d in dominios)


def e_earth_engine(info):
    return bool(info.get("ee")) or any(h in DOMINIOS_EARTH_ENGINE for h in info.get("dominios") or [])


def e_mapa_de_fundo(info):
    """QGI-A2, nesta ordem: Earth Engine nunca é; domínio de fundo conhecido é; o resto
    não é (serviço desconhecido do mundo todo vai, só com a tela atual). PURA."""
    if e_earth_engine(info):
        return False
    return any(_e_do_dominio(h, DOMINIOS_DE_FUNDO) for h in info.get("dominios") or [])


def cobre_o_mundo(extensao_em_graus):
    """[oeste, sul, leste, norte] do mundo todo (ou desconhecida = None). PURA."""
    if not extensao_em_graus:
        return True
    o, s, le, n = extensao_em_graus
    if not all(math.isfinite(v) for v in (o, s, le, n)) or le <= o or n <= s:
        return True
    return (le - o) >= 350 and (n - s) >= 150


# ---- o que a lista, o arrasto e o clique direito aceitam (QGI-E1) ----------------------------------
ARQUIVO, REMOTA, ONLINE, SEM_CONFERIR = "arquivo", "remota", "online", "sem_conferir"
# serviços em que o complemento baixa cada pedaço e confere a resposta (QGI-C3)
SERVICO_XYZ, SERVICO_WMS, SERVICO_ARCGIS = "xyz", "wms", "arcgis"

MOTIVO_FUNDO, MOTIVO_DO_APP, MOTIVO_OUTRO_PROJETO, MOTIVO_NAO_E_IMAGEM = (
    "fundo", "veio_do_app", "outro_projeto", "nao_e_imagem")


def parametros_da_fonte(fonte):
    """'type=xyz&url=...' -> {chave: valor}. PURA."""
    saida = {}
    for chave, valor in parse_qsl((fonte or "").replace("+", "%2B"), keep_blank_values=True):
        if chave in ("layers", "styles") and chave in saida:      # várias camadas do mesmo serviço
            valor = saida[chave] + "," + valor
        saida[chave] = valor
    return saida


def parametros_do_arcgis(fonte):
    """crs='EPSG:3857' format='PNG32' layer='0' url='https://...' -> {chave: valor}. PURA."""
    return dict(re.findall(r"(\w[\w:-]*)='([^']*)'", fonte or ""))


def servico_da_fonte(provedor, fonte):
    """Qual dos serviços que o complemento sabe conferir, ou None. PURA."""
    provedor = (provedor or "").lower()
    if provedor == "arcgismapserver":
        return SERVICO_ARCGIS if parametros_do_arcgis(fonte).get("url") else None
    if provedor != "wms":
        return None
    p = parametros_da_fonte(fonte)
    url = p.get("url") or ""
    if not url.lower().startswith(("http://", "https://")):
        return None                                   # mbtiles e afins
    if (p.get("type") or "").lower() == "xyz":
        modelo = _abrir_texto(url)
        return SERVICO_XYZ if "{z}" in modelo and "{x}" in modelo and ("{y}" in modelo or "{-y}" in modelo) \
            else (SERVICO_XYZ if "{q}" in modelo else None)
    if p.get("type") or p.get("tileMatrixSet"):
        return None                                   # WMTS, terreno...
    return SERVICO_WMS if p.get("layers") else None


def especie(info):
    """ARQUIVO (sobe ou vira GeoTIFF), REMOTA (banco, GPKG, arquivo na internet: gerar),
    ONLINE (baixar os pedaços) ou SEM_CONFERIR (não dá para saber se veio inteira)."""
    if servico_da_fonte(info.get("provedor"), info.get("fonte")):
        return ONLINE
    provedor, fonte = (info.get("provedor") or "").lower(), (info.get("fonte") or "").strip().lower()
    if provedor == "postgresraster":
        return REMOTA
    if provedor != mapas.PROVEDOR_DE_ARQUIVO:
        return SEM_CONFERIR
    if fonte.startswith("/vsi") or fonte.startswith(("http://", "https://")):
        return REMOTA
    if mapas.classificar_raster(provedor, info.get("fonte")) == mapas.RASTER_ONLINE:
        return SEM_CONFERIR                           # XML de serviço, wms:, eedai:...
    return ARQUIVO if info.get("existe") else REMOTA


def aceita(info):
    """(aceita, motivo) — A função da lista, do arrasto e do clique direito. PURA.
    [info]: provedor, fonte, dominios, ee, raster, valida, veio_do_app, outro_projeto."""
    if not info.get("raster") or not info.get("valida"):
        return False, MOTIVO_NAO_E_IMAGEM
    if info.get("veio_do_app"):
        return False, MOTIVO_DO_APP
    if info.get("outro_projeto"):
        return False, MOTIVO_OUTRO_PROJETO
    if e_mapa_de_fundo(info):
        return False, MOTIVO_FUNDO
    return True, None


# ---- o app mostra este GeoTIFF igual ao QGIS? (QGI-B1) ---------------------------------------------
_COMPRESSOES_DO_APP = ("", "NONE", "LZW", "JPEG", "YCBCR JPEG", "DEFLATE", "ADOBE_DEFLATE", "PACKBITS")
MAX_BANDAS_DO_APP = 8
CINZA, COLORIDA, OUTRO_ESTILO = "cinza", "colorida", "outro"


def app_mostra_igual(retrato):
    """O app pinta sempre as bandas 1, 2 e 3 (ou a 1 em cinza), em 8 bits. Só brilho e
    contraste diferentes não contam. PURA. [retrato]: bandas, tipos (nomes do GDAL), nbits,
    compressao, planos_separados, geotiff, estilo, bandas_do_estilo."""
    tipos = retrato.get("tipos") or []
    if not tipos or any(t != "Byte" for t in tipos) or int(retrato.get("nbits") or 8) not in (1, 8):
        return False
    bandas = int(retrato.get("bandas") or 0)
    if bandas < 1 or bandas > MAX_BANDAS_DO_APP:
        return False
    if retrato.get("geotiff") and (retrato.get("planos_separados")
                                   or (retrato.get("compressao") or "").upper() not in _COMPRESSOES_DO_APP):
        return False
    if retrato.get("outras_cores"):                   # ciano, magenta e amarelo, ou Lab
        return False
    usadas = tuple(retrato.get("bandas_do_estilo") or ())
    if retrato.get("estilo") == COLORIDA:
        return bandas >= 3 and usadas == (1, 2, 3)
    if retrato.get("estilo") == CINZA:
        return bandas <= 2 and usadas == (1,)
    return False


# ---- sistema de coordenadas (QGI-B2) ----------------------------------------------------------------
def sistema_aceito_pelo_app(authid):
    """SIRGAS 2000 e WGS 84 (graus ou UTM) e Web Mercator: a lista fechada do app. PURA."""
    m = re.match(r"^EPSG:(\d+)$", (authid or "").strip().upper())
    if not m:
        return False
    n = int(m.group(1))
    return (n in (4326, 4674, 3857, 3785, 900913, 102100) or 31978 <= n <= 31985
            or 32601 <= n <= 32660 or 32701 <= n <= 32760)


def utm_do_centro(lon, lat):
    """O EPSG do fuso UTM do ponto: SIRGAS 2000 no hemisfério sul (18 a 25); onde o app não
    tem SIRGAS, WGS 84. PURA."""
    zona = min(60, max(1, int(math.floor((lon + 180.0) / 6.0)) + 1))
    if lat < 0 and 18 <= zona <= 25:
        return "EPSG:%d" % (31960 + zona)
    return "EPSG:%d" % ((32700 if lat < 0 else 32600) + zona)


# ---- área e detalhe da imagem online (QGI-C1, QGI-C2) -------------------------------------------------
TELA, INTEIRA = "tela", "inteira"
MAX_PIXELS = 64 * 1000 * 1000
DETALHE_SUGERIDO = 10.0
BYTES_POR_PIXEL = 2.0           # estimativa: RGB com transparência, DEFLATE


def recortar(area, limite):
    """A parte de [area] dentro de [limite] (oeste, sul, leste, norte), ou None. PURA."""
    if not limite:
        return tuple(area)
    o, s = max(area[0], limite[0]), max(area[1], limite[1])
    le, n = min(area[2], limite[2]), min(area[3], limite[3])
    return (o, s, le, n) if le > o and n > s else None


def tamanho_em_pixels(largura_m, altura_m, detalhe):
    return (max(1, int(math.ceil(largura_m / detalhe - 1e-9))),
            max(1, int(math.ceil(altura_m / detalhe - 1e-9))))


def _para_cima(valor):
    """Dois algarismos de folga para cima: o número mostrado é o que vai."""
    if valor >= 10:
        return math.ceil(valor * 10 - 1e-9) / 10.0
    return math.ceil(valor * 100 - 1e-9) / 100.0


def detalhe_mais_fino(largura_m, altura_m, maximo=MAX_PIXELS):
    """O menor número de metros por pixel que cabe no teto. PURA."""
    d = _para_cima(max(0.01, math.sqrt(largura_m * altura_m / float(maximo))))
    while tamanho_em_pixels(largura_m, altura_m, d)[0] * tamanho_em_pixels(largura_m, altura_m, d)[1] > maximo:
        d = _para_cima(d * 1.001 + 0.001)
    return d


def sugerir_detalhe(da_tela, largura_m, altura_m):
    """(detalhe, coube): o mais fino entre o da tela e 10 m; se passa do teto, o mais fino
    que cabe. PURA."""
    # Para baixo: a imagem nunca vai pior do que a pessoa está vendo.
    tela = max(0.01, math.floor(da_tela * 100 + 1e-9) / 100.0)
    quero = min(tela, DETALHE_SUGERIDO)
    fino = detalhe_mais_fino(largura_m, altura_m)
    return (quero, True) if quero >= fino else (fino, False)


def numero(valor):
    """'0,5', '10', '2,38' (vírgula, até duas casas)."""
    return ("%.2f" % valor).rstrip("0").rstrip(".").replace(".", ",")


def texto_do_tamanho(largura_m, altura_m, detalhe):
    w, h = tamanho_em_pixels(largura_m, altura_m, detalhe)
    return textos.IMAGEM_CERCA_DE.format(tamanho=mapas.tamanho_legivel(int(w * h * BYTES_POR_PIXEL)))


# ---- os pedaços (QGI-C3) --------------------------------------------------------------------------------
RAIO = 20037508.342789244
LADO = 256
LADO_WMS = 1024


def zoom_para(detalhe_3857, zmin, zmax):
    """O nível em que o quadradinho é pelo menos tão fino quanto o detalhe pedido. PURA."""
    z = int(math.ceil(math.log(2 * RAIO / LADO / detalhe_3857, 2) - 0.01))
    return max(int(zmin), min(int(zmax), max(0, z)))


def quadradinhos(area, z):
    """[(x, y)] do nível [z] que tocam a [area] em Web Mercator, e a posição do canto. PURA."""
    n = 2 ** z
    t = 2 * RAIO / n
    x0 = max(0, int(math.floor((area[0] + RAIO) / t + 1e-9)))
    x1 = min(n - 1, int(math.ceil((area[2] + RAIO) / t - 1e-9)) - 1)
    y0 = max(0, int(math.floor((RAIO - area[3]) / t + 1e-9)))
    y1 = min(n - 1, int(math.ceil((RAIO - area[1]) / t - 1e-9)) - 1)
    return (x0, y0, max(x0, x1), max(y0, y1))


def _quadkey(x, y, z):
    return "".join(str(((x >> i) & 1) + 2 * ((y >> i) & 1)) for i in range(z - 1, -1, -1))


def endereco_xyz(modelo, x, y, z):
    modelo = _abrir_modelo(modelo)
    for chave, valor in (("{x}", x), ("{y}", y), ("{-y}", 2 ** z - 1 - y), ("{z}", z), ("{q}", _quadkey(x, y, z))):
        modelo = modelo.replace(chave, str(valor))
    return modelo


def _abrir_modelo(modelo):
    """Só as chaves do modelo voltam a ser chaves; o resto do endereço fica como está."""
    modelo = re.sub(r"%7B(-?[xyzq]|switch:[^%]*)%7D", r"{\1}", modelo, flags=re.IGNORECASE)
    return re.sub(r"\{switch:([^,}]*)[^}]*\}", r"\1", modelo)


def _com_parametros(url, novos):
    """[url] com os parâmetros trocados (sem diferenciar maiúsculas) e os da pessoa mantidos."""
    base, _, consulta = url.partition("?")
    nomes = set(k.lower() for k in novos)
    ficam = [(k, v) for k, v in parse_qsl(consulta, keep_blank_values=True) if k.lower() not in nomes]
    return base + "?" + urlencode(ficam + sorted(novos.items()), quote_via=quote, safe=":,/")


def endereco_wms(parametros, area, largura, altura, sistema, eixo_trocado, versao="1.3.0"):
    """O GetMap de um pedaço. Na 1.3.0 o sistema em graus vem com latitude primeiro. PURA."""
    o, s, le, n = area
    caixa = (s, o, n, le) if eixo_trocado and versao == "1.3.0" else (o, s, le, n)
    novos = {"SERVICE": "WMS", "REQUEST": "GetMap", "VERSION": versao,
             "LAYERS": parametros.get("layers") or "", "STYLES": parametros.get("styles") or "",
             "FORMAT": parametros.get("format") or "image/png", "TRANSPARENT": "TRUE",
             "CRS" if versao == "1.3.0" else "SRS": sistema,
             "BBOX": ",".join(repr(float(v)) for v in caixa), "WIDTH": str(largura), "HEIGHT": str(altura)}
    return _com_parametros(parametros.get("url") or "", novos)


def endereco_arcgis(parametros, area, largura, altura, epsg):
    base = (parametros.get("url") or "").split("?", 1)[0].rstrip("/")
    novos = {"bbox": ",".join(repr(float(v)) for v in area), "size": "%d,%d" % (largura, altura), "bboxSR": str(epsg),
             "imageSR": str(epsg), "format": "png32", "transparent": "true", "f": "image"}
    if parametros.get("layer"):
        novos["layers"] = "show:" + parametros["layer"]
    servico = "exportImage" if base.lower().endswith("imageserver") else "export"
    return base + "/" + servico + "?" + urlencode(sorted(novos.items()), quote_via=quote, safe=":,/")


PEDACO_BOM, PEDACO_VENCIDO, PEDACO_DE_NOVO, PEDACO_RUIM = "bom", "vencido", "de_novo", "ruim"
_ASSINATURAS = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"GIF8", b"II*\0", b"MM\0*", b"BM")


def julgar_pedaco(codigo, inicio, earth_engine):
    """O que fazer com a resposta de um pedaço. [codigo] None = a rede caiu. Só 200 com
    imagem dentro é bom (a transparente é imagem). PURA."""
    inicio = bytes(inicio or b"")
    if codigo == 200:
        if inicio.startswith(_ASSINATURAS) or (inicio[:4] == b"RIFF" and inicio[8:12] == b"WEBP"):
            return PEDACO_BOM
        # aviso de erro no lugar da imagem, ou o resto de um pedido que a rede repetiu
        return PEDACO_DE_NOVO
    if earth_engine and codigo in (400, 401, 403, 404, 410):
        return PEDACO_VENCIDO
    if codigo is None or codigo in (408, 429) or codigo >= 500:
        return PEDACO_DE_NOVO
    return PEDACO_RUIM


# ---- relevo ou imagem (QGI-R1, QGI-R2, QGI-R4) -----------------------------------------------------------
RELEVO, IMAGEM = "relevo", "imagem"
_TIPOS_COM_VALORES = ("Float32", "Float64", "Int16", "UInt16", "Int32", "UInt32")
_PALAVRAS_DE_RELEVO = ("mde", "mdt", "mds", "dem", "dtm", "dsm", "srtm", "altitude", "elevacao")
_PALAVRAS_DE_DECLIVIDADE = ("declividade", "slope")
MAX_PIXELS_DO_RELEVO = 9 * 1000 * 1000
SEM_DADO = -9999.0
ALTITUDE_MINIMA, ALTITUDE_MAXIMA = -1000.0, 20000.0


def _palavras(nome):
    sem_acento = unicodedata.normalize("NFKD", nome or "")
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c)).lower()
    return re.findall(r"[a-z]+", sem_acento)


def tem_valores(retrato):
    """Uma banda, sem paleta, com valores (e não cores). PURA."""
    tipos = retrato.get("tipos") or []
    return len(tipos) == 1 and tipos[0] in _TIPOS_COM_VALORES and not retrato.get("paleta")


def e_declividade(nome):
    return any(p in _PALAVRAS_DE_DECLIVIDADE for p in _palavras(nome))


def sugestao(nome, faixa):
    """RELEVO, IMAGEM ou None (a pessoa escolhe). [faixa] = (mínimo, máximo) ou None. PURA."""
    palavras = _palavras(nome)
    if e_declividade(nome):
        return IMAGEM
    if any(p in _PALAVRAS_DE_RELEVO for p in palavras):
        return RELEVO
    if faixa and faixa[0] >= -1.0 and faixa[1] <= 1.0:
        return IMAGEM
    return None


def parece_altitude(minimo, maximo):
    """False só quando TUDO está fora de -1.000 a 20.000 m. PURA."""
    return not (maximo < ALTITUDE_MINIMA or minimo > ALTITUDE_MAXIMA)


def reducao_do_relevo(largura, altura, maximo=MAX_PIXELS_DO_RELEVO):
    """Por quanto o lado do pixel aumenta para caber (1.0 = nada muda). PURA."""
    if largura * altura <= maximo:
        return 1.0
    return math.sqrt(largura * altura / float(maximo)) * 1.0005


# a conta recebe relevo? (QGI-R5)
RELEVO_SIM, RELEVO_ATUALIZE, RELEVO_ABRA = "sim", "atualize", "abra"


def relevo_na_conta(conta):
    """Do que a lista de projetos trouxe daquela conta. Sem os campos = servidor ou app
    antigo. PURA."""
    conta = conta or {}
    if conta.get("recebe_relevo") is True:
        return RELEVO_SIM
    return RELEVO_ABRA if conta.get("versao_do_app_conhecida") is False else RELEVO_ATUALIZE


# ---- lembrar o que já foi (QGI-C5) ------------------------------------------------------------------------
def chave_gerada(identidade, *partes):
    """A marca do "enviado" do que é gerado: camada, área, detalhe e estilo, embaralhados
    (o endereço pode ter chave de acesso e nunca vai para o registro). PURA."""
    texto = "\x1f".join([str(identidade)] + [str(p) for p in partes])
    return "gerada|" + hashlib.sha256(texto.encode("utf-8")).hexdigest()


def nome_do_erro(erro):
    """O que pode ir ao Painel de Mensagens: só o tipo do erro. PURA."""
    return type(erro).__name__


def extensao_local(caminho):
    return os.path.splitext(caminho or "")[1].lower()


# ---- a linha da aba Enviar: o que fazer com cada imagem -----------------------------------------------------
SUBIR, CONVERTER, PINTAR, BAIXAR, GRAVAR_RELEVO = "subir", "converter", "pintar", "baixar", "gravar_relevo"


def _bloqueada(plano, texto):
    plano["bloqueio"] = texto
    return plano


def planejar(r, escolha):
    """O que a linha mostra e o que o envio faz. PURA.

    [r]: nome, especie, tem_sistema, sistema_aceito, tamanho, largura, altura, metros_do_pixel;
         arquivo: pdf, converter, igual; valores: tem_valores, faixa, relevo_na_conta;
         online: area (de ler_imagem.area_online, ou None), mundo.
    [escolha]: {como, area, detalhe} do que a pessoa mexeu (vazio = nada).
    -> {acao, bloqueio, notas, como, mostra_como, relevo_aceso, area, detalhe, texto}"""
    plano = {"acao": None, "bloqueio": None, "notas": [], "como": IMAGEM, "mostra_como": False,
             "relevo_aceso": False, "area": None, "detalhe": None, "texto": textos.MAPA_IMAGEM_SO}
    if r["especie"] == SEM_CONFERIR:
        return _bloqueada(plano, textos.IMAGEM_EXPORTE)
    if not r.get("tem_sistema"):
        return _bloqueada(plano, textos.MAPA_ENVIO_SEM_SISTEMA)
    if r["especie"] == ONLINE:
        return _planejar_online(plano, r, escolha)
    if r.get("tem_valores"):
        _escolher_como(plano, r, escolha)
        if plano["como"] is None:
            return _bloqueada(plano, textos.RELEVO_ESCOLHA)
    pixels = int(r.get("largura") or 0) * int(r.get("altura") or 0)
    cerca = textos.IMAGEM_CERCA_DE.format(tamanho=mapas.tamanho_legivel(int(pixels * BYTES_POR_PIXEL)))
    if plano["como"] == RELEVO:
        plano["acao"] = GRAVAR_RELEVO
        plano["texto"] = textos.RELEVO_LINHA.format(tamanho=cerca)
        fator = reducao_do_relevo(int(r.get("largura") or 0), int(r.get("altura") or 0))
        if fator > 1:
            plano["texto"] = textos.RELEVO_LINHA.format(tamanho=textos.IMAGEM_CERCA_DE.format(
                tamanho=mapas.tamanho_legivel(int(MAX_PIXELS_DO_RELEVO * BYTES_POR_PIXEL))))
            plano["notas"].append(textos.IMAGEM_VAI_COM.format(x=numero(r["metros_do_pixel"] * fator)))
        return plano
    if r["especie"] == ARQUIVO and (r.get("pdf") or (r.get("igual") and r.get("sistema_aceito"))):
        plano["acao"] = CONVERTER if r.get("converter") else SUBIR
        plano["texto"] = mapas.texto_imagem(r["tamanho"])
        if r.get("vira_geotiff"):
            plano["texto"] += " · " + textos.MAPA_SERA_GEOTIFF
        if int(r["tamanho"]) > mapas.MAX_BYTES_ENVIO:
            return _bloqueada(plano, textos.MAPA_GRANDE_DEMAIS)
        return plano
    plano["acao"] = PINTAR
    plano["texto"] = textos.IMAGEM_LINHA.format(tamanho=cerca)
    plano["notas"].append(textos.IMAGEM_CORES_DA_TELA)
    return plano


def _escolher_como(plano, r, escolha):
    if e_declividade(r["nome"]):
        plano["notas"].append(textos.RELEVO_DECLIVIDADE)
        return
    plano["mostra_como"] = True
    conta = r.get("relevo_na_conta")
    plano["relevo_aceso"] = conta == RELEVO_SIM
    if not plano["relevo_aceso"]:
        plano["notas"].append(textos.RELEVO_ABRA_O_APP if conta == RELEVO_ABRA else textos.RELEVO_ATUALIZE_O_APP)
    como = escolha.get("como") or sugestao(r["nome"], r.get("faixa"))
    plano["como"] = None if como == RELEVO and not plano["relevo_aceso"] else como


def _planejar_online(plano, r, escolha):
    plano["area"] = TELA if r.get("mundo") else (escolha.get("area") or TELA)
    if sugestao(r["nome"], None) == RELEVO:
        plano["notas"].append(textos.RELEVO_ONLINE)
    area = r.get("area")
    if not area:
        return _bloqueada(plano, textos.IMAGEM_FORA_DA_TELA)
    w, h = area["largura_m"], area["altura_m"]
    digitado = escolha.get("detalhe")
    if digitado is None:
        plano["detalhe"], coube = sugerir_detalhe(area["da_tela"], w, h)
        if not coube:
            plano["notas"].append(textos.IMAGEM_VAI_COM.format(x=numero(plano["detalhe"])))
    else:
        plano["detalhe"] = digitado
        fino = detalhe_mais_fino(w, h)
        if digitado < fino:
            return _bloqueada(plano, textos.IMAGEM_MAIS_FINO.format(x=numero(fino)))
    plano["acao"] = BAIXAR
    plano["texto"] = textos.IMAGEM_ONLINE_LINHA.format(tamanho=texto_do_tamanho(w, h, plano["detalhe"]))
    return plano


def ler_detalhe(texto):
    """'2,5' -> 2.5; o que não é número maior que zero -> None. PURA."""
    try:
        valor = float((texto or "").strip().replace(",", "."))
    except ValueError:
        return None
    return valor if math.isfinite(valor) and valor > 0 else None


def so_imagem_em_projeto_novo(novo, ja_enviado, camadas_com_mudanca, imagens_marcadas):
    """QGI-A4: o projeto só nasce na conta com uma camada junto. PURA."""
    return bool(novo and not ja_enviado and imagens_marcadas and not camadas_com_mudanca)


def cabecalhos_da_fonte(parametros):
    """Os cabeçalhos que a pessoa pôs na conexão do QGIS (http-header:... e referer). PURA."""
    saida = {}
    for chave, valor in parametros.items():
        nome = chave[len("http-header:"):] if chave.lower().startswith("http-header:") else (
            chave if chave.lower() == "referer" else "")
        if nome and valor and "\n" not in valor and "\r" not in valor:
            saida[nome] = valor
    return saida
