# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.11 M4 — Decisões dos MAPAS sem Qt (testáveis com pytest).

O que abre, o que baixa, o que cabe no disco, o que pode subir, o que precisa
virar GeoTIFF, os textos de tamanho com plural de verdade e o desempacotar
seguro do .zip da imagem (imagem + world file + .prj). Contrato: seção 10 do
docs/CONTRATO_API.md.
"""
import math
import os
import posixpath
import re
import shutil
import zipfile
import zlib

from . import textos

MAX_BYTES_ENVIO = 4 * 1024 * 1024 * 1024        # o servidor recusa acima disso (413)
MARGEM_DISCO = 1.10                              # baixar só se couber o tamanho + 10%
MAX_BYTES_ZIP = 4 * 1024 * 1024 * 1024           # teto do que sai de um .zip de imagem

EXT_DO_ORIGINAL = {"geopdf": ".pdf", "geotiff": ".tif", "imagem": ".zip", "satelite": ".tif", "relevo": ".tif"}
TIPOS_QUE_ABREM = tuple(EXT_DO_ORIGINAL)

# o que acontece com um mapa do manifesto ao abrir o projeto
SEM_NUVEM, SEM_ARQUIVO, JA_NO_COMPUTADOR, BAIXAR = "sem_nuvem", "sem_arquivo", "ja_no_computador", "baixar"

# classificação de um raster aberto no QGIS
RASTER_ARQUIVO, RASTER_ONLINE, RASTER_NAO_ARQUIVO = "arquivo", "online", "nao_arquivo"
# por que um raster não sobe
MOTIVO_ONLINE = "online"
MOTIVO_NAO_ARQUIVO = "nao_arquivo"
MOTIVO_FORA_DO_GRUPO = "fora_do_grupo"
MOTIVO_VEIO_DO_APP = "veio_do_app"
MOTIVO_GRANDE_DEMAIS = "grande_demais"

PROVEDOR_DE_ARQUIVO = "gdal"
# fontes que o GDAL abre mas que são serviço ou arquivo remoto (não um arquivo local)
_PREFIXOS_REMOTOS = ("http://", "https://", "ftp://", "/vsicurl", "/vsis3", "/vsigs", "/vsiaz", "/vsiadls",
                     "/vsioss", "/vsiswift", "/vsiwebhdfs", "/vsihdfs", "wms:", "wmts:", "wcs:", "eedai:",
                     "plscenes:", "daas:", "ngw:")
# descrição local de um serviço online (GDAL WMS/TMS em XML) também é serviço
_EXT_DE_SERVICO = (".xml",)
EXT_SOBE_COMO_ESTA = {".tif": "geotiff", ".tiff": "geotiff", ".pdf": "geopdf"}

_SHA = re.compile(r"^[0-9a-f]{64}$")
_EXT_IMAGEM = (".jpg", ".jpeg", ".png", ".tif", ".tiff")
# imagem simples: o sistema de coordenadas vem dos arquivos que a acompanham
_EXT_IMAGEM_SIMPLES = (".jpg", ".jpeg", ".png")
_EXT_APOIO = (".jgw", ".jpgw", ".pgw", ".pngw", ".tfw", ".tifw", ".wld", ".prj", ".aux.xml")


# ---- textos de tamanho e plural ---------------------------------------------------------
def tamanho_legivel(n):
    """'800 KB', '240 MB', '1,2 GB' (vírgula decimal; uma casa abaixo de 10)."""
    n = max(0, int(n or 0))
    unidades = (("GB", 1024 ** 3), ("MB", 1024 ** 2), ("KB", 1024))
    for nome, base in unidades:
        if n >= base:
            valor = n / float(base)
            if valor < 10:
                texto = ("%.1f" % valor).replace(".", ",")
                if texto.endswith(",0"):
                    texto = texto[:-2]
            else:
                texto = "%d" % int(round(valor))
            return "%s %s" % (texto, nome)
    return "%d B" % n


def texto_mapas(n, total_bytes):
    """'1 mapa · 240 MB' / '3 mapas · 1,2 GB'; sem mapas = ''."""
    n = int(n or 0)
    if n <= 0:
        return ""
    um, varios = textos.MAPAS_PLURAL
    return textos.MAPAS_NO_CARTAO.format(n=n, palavra=um if n == 1 else varios,
                                         tamanho=tamanho_legivel(total_bytes))


def texto_baixando(i, n, tamanho):
    return textos.MAPA_BAIXANDO.format(i=i, n=n, tamanho=tamanho_legivel(tamanho))


def texto_imagem(tamanho):
    return textos.MAPA_IMAGEM.format(tamanho=tamanho_legivel(tamanho))


def texto_falta_espaco(tamanho):
    return textos.MAPA_FALTA_ESPACO.format(tamanho=tamanho_legivel(espaco_necessario(tamanho)))


def texto_imagens(n):
    um, varios = textos.IMAGENS_PLURAL
    return "%d %s" % (n, um if n == 1 else varios)


# ---- baixar ------------------------------------------------------------------------------------
def arquivo_original(mapa):
    """O arquivo de papel "original" com sha válido, ou None."""
    for a in (mapa or {}).get("arquivos") or []:
        if isinstance(a, dict) and a.get("papel") == "original" and _SHA.match(str(a.get("sha256") or "")):
            return a
    return None


def nome_no_computador(sha, tipo):
    """O nome da cópia local: o sha + a extensão do tipo (nada vindo do servidor)."""
    if not _SHA.match(str(sha or "")):
        raise ValueError("sha256 inválido")
    return sha + EXT_DO_ORIGINAL.get(tipo, ".tif")


def decidir_mapa(mapa, ja_no_computador):
    """O que fazer com um mapa do manifesto ao abrir/atualizar o projeto. PURA.
    [ja_no_computador] = a cópia local com aquele sha existe e está inteira."""
    if not (mapa or {}).get("naNuvem"):
        return SEM_NUVEM
    if (mapa or {}).get("tipo") not in TIPOS_QUE_ABREM or arquivo_original(mapa) is None:
        return SEM_ARQUIVO
    if ja_no_computador:
        return JA_NO_COMPUTADOR
    return BAIXAR


def espaco_necessario(tamanho):
    return int(math.ceil(max(0, int(tamanho or 0)) * MARGEM_DISCO))


def cabe_no_disco(tamanho, livre):
    """Baixa só se o livre cobrir o tamanho + 10%."""
    return int(livre or 0) >= espaco_necessario(tamanho)


def url_de_arquivo_permitida(url):
    """A url de baixar/enviar tem de ser https do armazenamento de arquivos do
    ForestMap (sem usuário/senha na url). Qualquer outra = recusa."""
    if not isinstance(url, str) or not url.startswith("https://"):
        return False
    resto = url[len("https://"):]
    host = resto.split("/", 1)[0].split("?", 1)[0]
    if "@" in host or ":" in host:
        return False
    host = host.lower()
    return host.endswith(".r2.cloudflarestorage.com") and len(host) > len(".r2.cloudflarestorage.com")


# ---- enviar ------------------------------------------------------------------------------------
def classificar_raster(provedor, fonte):
    """'arquivo' (arquivo local que o GDAL abre), 'online' (serviço de mapa) ou
    'nao_arquivo' (banco de dados, memória...). PURA. Online nunca aparece."""
    provedor = (provedor or "").lower()
    fonte_baixa = (fonte or "").strip().lower()
    if provedor != PROVEDOR_DE_ARQUIVO:
        return RASTER_ONLINE if provedor in ("wms", "wcs", "arcgismapserver", "arcgisfeatureserver",
                                             "xyz", "vectortile", "mbtilesvectortiles") else RASTER_NAO_ARQUIVO
    if fonte_baixa.startswith(_PREFIXOS_REMOTOS):
        return RASTER_ONLINE
    caminho = caminho_da_fonte(fonte)
    if caminho.lower().endswith(_EXT_DE_SERVICO):
        return RASTER_ONLINE
    return RASTER_ARQUIVO


def caminho_da_fonte(fonte):
    """O caminho do arquivo numa fonte do GDAL ('arquivo.tif|opcoes' -> 'arquivo.tif')."""
    return (fonte or "").split("|", 1)[0].strip()


def enviavel(provedor, fonte, existe, tamanho, no_grupo_do_projeto, veio_do_app):
    """(pode, motivo) de um raster aberto no QGIS. PURA.
    Só arquivo local DENTRO do grupo do projeto; o que veio do app (mesmo sha, grupo
    "Mapas") não sobe de novo; mais de 4 GB recusa sem pedir ao servidor."""
    tipo = classificar_raster(provedor, fonte)
    if tipo == RASTER_ONLINE:
        return False, MOTIVO_ONLINE
    if tipo != RASTER_ARQUIVO or not existe:
        return False, MOTIVO_NAO_ARQUIVO
    if not no_grupo_do_projeto:
        return False, MOTIVO_FORA_DO_GRUPO
    if veio_do_app:
        return False, MOTIVO_VEIO_DO_APP
    if int(tamanho or 0) > MAX_BYTES_ENVIO:
        return False, MOTIVO_GRANDE_DEMAIS
    return True, None


def precisa_converter(caminho):
    """GeoTIFF e GeoPDF sobem como estão; o resto vira GeoTIFF (DEFLATE)."""
    return os.path.splitext(caminho or "")[1].lower() not in EXT_SOBE_COMO_ESTA


# o que fazer com o sistema de coordenadas de uma imagem que vai subir
SOBE_COMO_ESTA, GRAVAR_SISTEMA, SEM_SISTEMA = "como_esta", "gravar_sistema", "sem_sistema"


def decidir_sistema(caminho, tem_sistema_dentro, wkt_da_camada):
    """0.1.18: a imagem chega ao celular com o sistema de coordenadas? PURA.
    GeoPDF, e GeoTIFF com o sistema DENTRO do arquivo, sobem como estão. O resto passa
    pela conversão, que grava o sistema da camada; sem ele, não sobe."""
    ext = os.path.splitext(caminho or "")[1].lower()
    if ext in EXT_SOBE_COMO_ESTA and (EXT_SOBE_COMO_ESTA[ext] == "geopdf" or tem_sistema_dentro):
        return SOBE_COMO_ESTA
    return GRAVAR_SISTEMA if wkt_da_camada else SEM_SISTEMA


def tipo_do_envio(caminho_que_sobe):
    return EXT_SOBE_COMO_ESTA.get(os.path.splitext(caminho_que_sobe or "")[1].lower(), "geotiff")


def nome_do_envio(nome_da_camada, caminho_que_sobe):
    """O nome que vai no pedido (o servidor põe o sha no nome final): o da camada,
    sem caractere de controle, com a extensão do arquivo que sobe."""
    base = re.sub(r"[\x00-\x1f\x7f/\\:]", "_", (nome_da_camada or "").strip())[:120].strip(" .") or "imagem"
    ext = os.path.splitext(caminho_que_sobe or "")[1].lower() or ".tif"
    if ext == ".tiff":
        ext = ".tif"
    return base + ext


def partes_do_envio(tamanho, tamanho_da_parte):
    """[(numero, inicio, fim)] — a parte n = bytes [(n-1)*tp, n*tp)."""
    tamanho, tp = int(tamanho), int(tamanho_da_parte)
    if tp <= 0:
        raise ValueError("tamanho da parte")
    return [(i + 1, i * tp, min((i + 1) * tp, tamanho)) for i in range(int(math.ceil(tamanho / float(tp))))]


def chave_do_raster(caminho, tamanho, modificado):
    """Identidade de um arquivo local para lembrar 'já enviado' sem refazer o sha."""
    return "%s|%d|%d" % (os.path.normcase(os.path.abspath(caminho)), int(tamanho), int(modificado))


def situacao_raster(chave, enviados):
    """('enviado', hora) se aquele arquivo (mesmo caminho, tamanho e data) já subiu;
    senão ('nao_enviado', None)."""
    dados = (enviados or {}).get(chave)
    if dados:
        return "enviado", dados.get("hora")
    return "nao_enviado", None


# ---- o tipo REAL do arquivo ---------------------------------------------------------------------
# O GDAL reconhece o formato pelo CONTEÚDO, não pelo nome: um ".tif" pode ser um arquivo
# virtual (texto) que aponta para outros arquivos ou endereços. Só abre o que tem a
# assinatura do formato esperado.
TIPO_TIFF, TIPO_PDF, TIPO_PNG, TIPO_JPEG = "tiff", "pdf", "png", "jpeg"
_ASSINATURAS_TIFF = (b"II*\0", b"MM\0*", b"II+\0", b"MM\0+")
_ASSINATURA_PNG = b"\x89PNG\r\n\x1a\n"
_ASSINATURA_JPEG = b"\xff\xd8\xff"
_INICIO_DO_PDF = 1024
_INICIO_LIDO = 8192
# um PDF ou JPEG com assinatura certa e um destes textos no início abre como arquivo
# virtual (medido no GDAL 3.12.4)
_TEXTOS_DE_VIRTUAL = (b"<vrt", b"<gdal_")
# foto .png que é JPEG (e o contrário) é troca de nome comum e abre igual: as duas valem
_TIPOS_DA_EXTENSAO = {".tif": (TIPO_TIFF,), ".tiff": (TIPO_TIFF,), ".pdf": (TIPO_PDF,),
                      ".png": (TIPO_PNG, TIPO_JPEG), ".jpg": (TIPO_JPEG, TIPO_PNG),
                      ".jpeg": (TIPO_JPEG, TIPO_PNG)}
# os leitores do GDAL que podem abrir um mapa do projeto
LEITORES_PERMITIDOS = ("GTiff", "COG", "LIBERTIFF", "PDF", "PNG", "JPEG")


class TipoInesperado(ValueError):
    """O conteúdo não é do formato que o nome diz: o arquivo não é aberto."""


def tipo_pelo_conteudo(inicio):
    """O formato pelos primeiros bytes, ou None. PURA."""
    inicio = bytes(inicio or b"")
    texto = inicio.lower()
    if any(t in texto for t in _TEXTOS_DE_VIRTUAL):
        return None
    if len(inicio) >= 8 and inicio[:4] in _ASSINATURAS_TIFF:
        return TIPO_TIFF
    if inicio.startswith(_ASSINATURA_PNG):
        return TIPO_PNG
    if inicio.startswith(_ASSINATURA_JPEG):
        return TIPO_JPEG
    if b"%PDF-" in inicio[:_INICIO_DO_PDF]:
        return TIPO_PDF
    return None


def conteudo_confere(caminho):
    """True se o conteúdo é do formato que a extensão diz."""
    esperados = _TIPOS_DA_EXTENSAO.get(os.path.splitext(caminho or "")[1].lower(), ())
    with open(caminho, "rb") as f:
        return tipo_pelo_conteudo(f.read(_INICIO_LIDO)) in esperados


def preparar_para_abrir(tipo, caminho, pasta_da_imagem):
    """O caminho do arquivo que o QGIS vai abrir (a imagem de dentro do .zip, se for
    o caso), com o conteúdo conferido. Não confere = apaga a cópia do computador e
    levanta TipoInesperado. Vale para o que acabou de baixar e para o que já estava
    na pasta das cópias."""
    arquivo = desempacotar_imagem(caminho, pasta_da_imagem) if tipo == "imagem" else caminho
    if conteudo_confere(arquivo):
        return arquivo
    apagar_copia(tipo, caminho, pasta_da_imagem)
    raise TipoInesperado("o conteúdo não é do formato esperado")


def apagar_copia(tipo, caminho, pasta_da_imagem):
    """Tira a cópia do computador (e a pasta da imagem extraída). A da conta não muda."""
    if tipo == "imagem":
        shutil.rmtree(pasta_da_imagem, ignore_errors=True)
    if os.path.isfile(caminho):
        os.remove(caminho)


# ---- o sistema de coordenadas da imagem ---------------------------------------------------------
_MAX_BYTES_APOIO = 1024 * 1024
_SRS_DO_AUX = re.compile(r"<SRS[^>]*>(.*?)</SRS>", re.DOTALL)
_ENTIDADES = (("&quot;", '"'), ("&apos;", "'"), ("&lt;", "<"), ("&gt;", ">"), ("&amp;", "&"))


def wkt_do_aux_xml(texto):
    """O WKT do <SRS> de um .aux.xml, ou "". Só busca de texto (nada de leitor de XML)."""
    achado = _SRS_DO_AUX.search(texto or "")
    if achado is None:
        return ""
    wkt = achado.group(1)
    for entidade, letra in _ENTIDADES:
        wkt = wkt.replace(entidade, letra)
    return wkt.strip()


def _ler_apoio(caminho):
    with open(caminho, "rb") as f:
        return f.read(_MAX_BYTES_APOIO).decode("utf-8-sig", "replace").strip()


def sistemas_da_imagem(caminho):
    """Os WKT que acompanham a imagem, na ordem do app: o .prj, depois o <SRS> do
    .aux.xml. Quem chama usa o primeiro que for um sistema válido."""
    pasta, nome = os.path.split(caminho)
    nome = nome.lower()
    bases = (nome, os.path.splitext(nome)[0])       # foto.png.aux.xml antes de foto.aux.xml
    irmaos = dict((n.lower(), n) for n in os.listdir(pasta or "."))
    textos_wkt = []
    for final, ler in ((".prj", lambda t: t), (".aux.xml", wkt_do_aux_xml)):
        for base in bases:
            if base + final in irmaos:
                textos_wkt.append(ler(_ler_apoio(os.path.join(pasta, irmaos[base + final]))))
    return [t for t in textos_wkt if t]


def sistemas_para_aplicar(caminho, abriu_com_sistema):
    """Os WKT a tentar na camada que acabou de abrir. [] = não mudar nada: GeoTIFF e
    GeoPDF que já abriram com o sistema deles. Na PNG/JPG o .prj vale mais que o
    .aux.xml, que é o único que o GDAL lê sozinho."""
    simples = os.path.splitext(caminho or "")[1].lower() in _EXT_IMAGEM_SIMPLES
    return [] if abriu_com_sistema and not simples else sistemas_da_imagem(caminho)


# ---- o .zip da imagem (imagem + world file + .prj) --------------------------------------------
def _nome_seguro_no_zip(nome):
    if not nome or nome.endswith("/") or "\\" in nome or nome.startswith("/") or ":" in nome:
        return False
    partes = posixpath.normpath(nome).split("/")
    return ".." not in partes and not nome.startswith("..")


def membros_do_zip(nomes):
    """(imagem, [arquivos a extrair]) do .zip da imagem, ou (None, []). Só nomes
    seguros (sem pasta acima, sem caminho absoluto), só a imagem e os irmãos dela."""
    seguros = [n for n in nomes if _nome_seguro_no_zip(n)]
    imagens = [n for n in seguros if n.lower().endswith(_EXT_IMAGEM)]
    if not imagens:
        return None, []
    imagem = sorted(imagens, key=lambda n: (n.count("/"), n))[0]
    base = os.path.splitext(imagem)[0].lower()
    apoio = [n for n in seguros if n != imagem and n.lower().endswith(_EXT_APOIO)
             and (os.path.splitext(n)[0].lower() == base or n.lower().startswith(base + "."))]
    return imagem, [imagem] + sorted(apoio)


def _ja_extraido(info, destino):
    """O arquivo da pasta é o mesmo do .zip (tamanho e CRC)?"""
    if not os.path.isfile(destino) or os.path.getsize(destino) != info.file_size:
        return False
    crc = 0
    with open(destino, "rb") as f:
        for bloco in iter(lambda: f.read(1024 * 1024), b""):
            crc = zlib.crc32(bloco, crc)
    return crc & 0xffffffff == info.CRC


def desempacotar_imagem(caminho_zip, pasta):
    """Extrai a imagem e o world file/.prj para [pasta] (sem subpastas). Devolve o
    caminho da imagem. Recusa zip sem imagem ou que passaria de 4 GB.
    0.1.18: o que já está na pasta igual ao do .zip fica como está (a imagem pode estar
    aberta em outro projeto). O .aux.xml que já existe também fica: o QGIS escreve nele."""
    with zipfile.ZipFile(caminho_zip) as z:
        imagem, membros = membros_do_zip(z.namelist())
        if imagem is None:
            raise ValueError("o .zip não tem imagem")
        if sum(z.getinfo(m).file_size for m in membros) > MAX_BYTES_ZIP:
            raise ValueError("o .zip passaria de 4 GB")
        if not os.path.isdir(pasta):
            os.makedirs(pasta)
        saida = None
        for m in membros:
            destino = os.path.join(pasta, posixpath.basename(m))
            if m == imagem:
                saida = destino
            if m.lower().endswith(".aux.xml") and os.path.isfile(destino):
                continue
            if _ja_extraido(z.getinfo(m), destino):
                continue
            with z.open(m) as origem, open(destino + ".parcial", "wb") as alvo:
                for bloco in iter(lambda: origem.read(1024 * 1024), b""):
                    alvo.write(bloco)
            os.replace(destino + ".parcial", destino)
        return saida
