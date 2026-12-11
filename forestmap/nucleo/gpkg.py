# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""GeoPackage em Python puro (sqlite3): listar camadas e gravar o exemplo.

- listar_camadas: lê gpkg_contents/gpkg_geometry_columns (e fm_camadas, se o
  app já gravar) para saber nome, tipo, se tem fm_id e se é protegida.
- gravar_exemplo: cria o .gpkg FICTÍCIO do modo demonstração, com fm_id,
  fm_rev e simbologia de linhas finas (layer_styles).
"""
import os
import re
import sqlite3
import struct
import uuid

from .comparar import protegida_por_nome

APPLICATION_ID_GPKG = 0x47504B47
WKT_4674 = ('GEOGCS["SIRGAS 2000",DATUM["Sistema_de_Referencia_Geocentrico_para_las_AmericaS_2000",'
            'SPHEROID["GRS 1980",6378137,298.257222101]],PRIMEM["Greenwich",0],'
            'UNIT["degree",0.0174532925199433],AUTHORITY["EPSG","4674"]]')
WKT_4326 = ('GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,298.257223563]],'
            'PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433],AUTHORITY["EPSG","4326"]]')


def _fechar(conexao):
    conexao.close()


_NOME_TABELA = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")
_TIPOS_GEOM = ("POINT", "LINESTRING", "POLYGON", "MULTIPOINT", "MULTILINESTRING", "MULTIPOLYGON")


def _conferir_nome(tabela, tipo_gpkg):
    """Nome de tabela e tipo só de uma lista fechada: nada de texto livre no SQL."""
    if not _NOME_TABELA.match(tabela or "") or tipo_gpkg not in _TIPOS_GEOM:
        raise ValueError("nome de tabela ou tipo de geometria não permitido")


def _abrir_leitura(caminho):
    if not os.path.isfile(caminho):
        raise IOError("arquivo não encontrado: %s" % caminho)
    caminho_uri = "file:%s?mode=ro" % (caminho.replace("%", "%25").replace("\\", "/")
                                       .replace("?", "%3F").replace("#", "%23"))
    return sqlite3.connect(caminho_uri, uri=True)


def _tabela_existe(cur, nome):
    cur.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (nome,))
    return cur.fetchone() is not None


def listar_camadas(caminho):
    """[{tabela, nome, tipo_geom, srs_id, colunas, coluna_geom, tem_fm_id, protegida, fm_layer_id}]"""
    conexao = _abrir_leitura(caminho)
    try:
        cur = conexao.cursor()
        cur.execute("SELECT c.table_name, COALESCE(c.identifier, c.table_name), g.column_name, "
                    "g.geometry_type_name, g.srs_id FROM gpkg_contents c "
                    "JOIN gpkg_geometry_columns g ON g.table_name = c.table_name "
                    "WHERE c.data_type = 'features' ORDER BY c.table_name")
        linhas = cur.fetchall()
        marcas = {}
        if _tabela_existe(cur, "fm_camadas"):
            cur.execute("SELECT table_name, fm_layer_id, protegida FROM fm_camadas")
            for tabela, fm_layer_id, protegida in cur.fetchall():
                marcas[tabela] = (fm_layer_id, bool(protegida))
        saida = []
        for tabela, nome, coluna_geom, tipo, srs_id in linhas:
            cur.execute('PRAGMA table_info("%s")' % tabela.replace('"', '""'))
            colunas = [(r[1], (r[2] or "").upper()) for r in cur.fetchall()]
            nomes = [c[0] for c in colunas]
            if tabela in marcas:
                fm_layer_id, protegida = marcas[tabela]
            else:
                fm_layer_id, protegida = tabela, protegida_por_nome(tabela, nomes)
            saida.append({
                "tabela": tabela, "nome": nome, "tipo_geom": _tipo_geojson(tipo), "srs_id": srs_id,
                "colunas": colunas, "coluna_geom": coluna_geom,
                "tem_fm_id": any(n.lower() == "fm_id" for n in nomes),
                "protegida": protegida, "fm_layer_id": fm_layer_id or tabela,
            })
        return saida
    finally:
        _fechar(conexao)


def limpar_estilos_inseguros(caminho):
    """S1: na CÓPIA DE TRABALHO (nunca na cópia-base), apaga de layer_styles toda
    linha cujo QML não passa em estilo_seguro. Devolve
    {"ignoradas": [(tabela, motivo)], "sem_estilo": set(tabelas de feições sem estilo)}.
    Quem chama aplica o estilo padrão às tabelas de "sem_estilo" e avisa das "ignoradas"."""
    from .estilo_seguro import estilo_seguro
    if not os.path.isfile(caminho):
        raise IOError("arquivo não encontrado: %s" % caminho)
    conexao = sqlite3.connect(caminho)
    try:
        cur = conexao.cursor()
        cur.execute("SELECT table_name FROM gpkg_contents WHERE data_type = 'features'")
        tabelas = set(r[0] for r in cur.fetchall())
        ignoradas = []
        com_estilo = set()
        if _tabela_existe(cur, "layer_styles"):
            cur.execute("SELECT rowid, f_table_name, styleQML FROM layer_styles ORDER BY rowid")
            apagar = []
            for rowid, tabela, qml in cur.fetchall():
                ok, motivo = estilo_seguro(qml if isinstance(qml, str) else None)
                if ok:
                    com_estilo.add(tabela)
                else:
                    apagar.append(rowid)
                    ignoradas.append((tabela, motivo))
            for rowid in apagar:
                cur.execute("DELETE FROM layer_styles WHERE rowid = ?", (rowid,))
            conexao.commit()
        return {"ignoradas": ignoradas, "sem_estilo": tabelas - com_estilo}
    finally:
        _fechar(conexao)


_ORDEM_FAMILIA = {"Point": 0, "LineString": 1, "Polygon": 2}


def ordem_desenho(camadas):
    """Ordem no grupo do QGIS (o primeiro fica por cima): pontos, linhas e por
    último polígonos, para a área não cobrir ponto nem trilha. Mesmo tipo: a
    evidência de campo (protegida: árvore, parcela) por cima, depois por nome —
    senão o preenchimento da área tinge o contorno fino da parcela."""
    import unicodedata
    from .feicao import familia

    def sem_acento(texto):
        return "".join(ch for ch in unicodedata.normalize("NFD", texto or "")
                       if not unicodedata.combining(ch)).lower()
    return sorted(camadas, key=lambda c: (_ORDEM_FAMILIA.get(familia(c.get("tipo_geom")), 3),
                                          not c.get("protegida"), sem_acento(c.get("nome"))))


def _tipo_geojson(tipo_gpkg):
    mapa = {"POINT": "Point", "MULTIPOINT": "MultiPoint", "LINESTRING": "LineString",
            "MULTILINESTRING": "MultiLineString", "POLYGON": "Polygon", "MULTIPOLYGON": "MultiPolygon"}
    return mapa.get((tipo_gpkg or "").upper(), tipo_gpkg)


# ---- gravação (só para o exemplo da demonstração) --------------------------
def _wkb(geom):
    tipo = geom["type"]
    c = geom["coordinates"]
    if tipo == "Point":
        return struct.pack("<BIdd", 1, 1, c[0], c[1])
    if tipo == "LineString":
        return struct.pack("<BII", 1, 2, len(c)) + b"".join(struct.pack("<dd", x, y) for x, y in c)
    if tipo == "Polygon":
        partes = [struct.pack("<BII", 1, 3, len(c))]
        for anel in c:
            partes.append(struct.pack("<I", len(anel)))
            partes.extend(struct.pack("<dd", x, y) for x, y in anel)
        return b"".join(partes)
    raise ValueError("tipo não suportado no exemplo: %s" % tipo)


def geometria_gpkg(geom, srs_id=4674):
    """Cabeçalho GP (versão 0, little endian, sem envelope) + WKB."""
    return b"GP" + struct.pack("<BBi", 0, 1, srs_id) + _wkb(geom)


QML_LINHA = """<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis version="3.0.0" styleCategories="Symbology">
 <renderer-v2 type="singleSymbol" symbollevels="0" enableorderby="0" forceraster="0">
  <symbols>
   <symbol type="line" name="0" alpha="1" clip_to_extent="1">
    <layer class="SimpleLine" pass="0" locked="0" enabled="1">
     <prop k="line_color" v="{cor}"/>
     <prop k="line_width" v="0.35"/>
     <prop k="line_width_unit" v="MM"/>
     <prop k="line_style" v="solid"/>
     <prop k="capstyle" v="round"/>
     <prop k="joinstyle" v="round"/>
    </layer>
   </symbol>
  </symbols>
 </renderer-v2>
</qgis>
"""

QML_AREA = """<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis version="3.0.0" styleCategories="Symbology">
 <renderer-v2 type="singleSymbol" symbollevels="0" enableorderby="0" forceraster="0">
  <symbols>
   <symbol type="fill" name="0" alpha="1" clip_to_extent="1">
    <layer class="SimpleFill" pass="0" locked="0" enabled="1">
     <prop k="color" v="{cor}"/>
     <prop k="style" v="solid"/>
     <prop k="outline_color" v="{borda}"/>
     <prop k="outline_width" v="0.26"/>
     <prop k="outline_width_unit" v="MM"/>
     <prop k="outline_style" v="solid"/>
    </layer>
   </symbol>
  </symbols>
 </renderer-v2>
</qgis>
"""

QML_PONTO = """<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis version="3.0.0" styleCategories="Symbology">
 <renderer-v2 type="singleSymbol" symbollevels="0" enableorderby="0" forceraster="0">
  <symbols>
   <symbol type="marker" name="0" alpha="1" clip_to_extent="1">
    <layer class="SimpleMarker" pass="0" locked="0" enabled="1">
     <prop k="name" v="circle"/>
     <prop k="color" v="{cor}"/>
     <prop k="outline_color" v="255,255,255,255"/>
     <prop k="outline_width" v="0.2"/>
     <prop k="outline_width_unit" v="MM"/>
     <prop k="size" v="{tamanho}"/>
     <prop k="size_unit" v="MM"/>
    </layer>
   </symbol>
  </symbols>
 </renderer-v2>
</qgis>
"""

CAMPOS_PADRAO = [("fm_id", "TEXT"), ("fm_rev", "INTEGER"), ("nome", "TEXT"), ("descricao", "TEXT"),
                 ("origem", "TEXT"), ("criado_em", "TEXT")]


def _criar_estrutura(cur):
    cur.execute("PRAGMA application_id = %d" % APPLICATION_ID_GPKG)
    cur.execute("PRAGMA user_version = 10200")
    cur.execute("CREATE TABLE gpkg_spatial_ref_sys (srs_name TEXT NOT NULL, srs_id INTEGER PRIMARY KEY, "
                "organization TEXT NOT NULL, organization_coordsys_id INTEGER NOT NULL, "
                "definition TEXT NOT NULL, description TEXT)")
    cur.executemany("INSERT INTO gpkg_spatial_ref_sys VALUES (?,?,?,?,?,?)", [
        ("Undefined cartesian SRS", -1, "NONE", -1, "undefined", None),
        ("Undefined geographic SRS", 0, "NONE", 0, "undefined", None),
        ("WGS 84", 4326, "EPSG", 4326, WKT_4326, None),
        ("SIRGAS 2000", 4674, "EPSG", 4674, WKT_4674, None),
    ])
    cur.execute("CREATE TABLE gpkg_contents (table_name TEXT NOT NULL PRIMARY KEY, data_type TEXT NOT NULL, "
                "identifier TEXT UNIQUE, description TEXT DEFAULT '', last_change DATETIME NOT NULL "
                "DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')), min_x DOUBLE, min_y DOUBLE, "
                "max_x DOUBLE, max_y DOUBLE, srs_id INTEGER)")
    cur.execute("CREATE TABLE gpkg_geometry_columns (table_name TEXT NOT NULL, column_name TEXT NOT NULL, "
                "geometry_type_name TEXT NOT NULL, srs_id INTEGER NOT NULL, z TINYINT NOT NULL, "
                "m TINYINT NOT NULL, CONSTRAINT pk_geom_cols PRIMARY KEY (table_name, column_name))")
    cur.execute("CREATE TABLE fm_camadas (table_name TEXT PRIMARY KEY, fm_layer_id TEXT, "
                "protegida INTEGER, tipo TEXT)")
    cur.execute("CREATE TABLE layer_styles (id INTEGER PRIMARY KEY AUTOINCREMENT, f_table_catalog TEXT, "
                "f_table_schema TEXT, f_table_name TEXT, f_geometry_column TEXT, styleName TEXT, "
                "styleQML TEXT, styleSLD TEXT, useAsDefault BOOLEAN, description TEXT, owner TEXT, "
                "ui TEXT, update_time DATETIME DEFAULT CURRENT_TIMESTAMP)")


def _caixa(feicoes):
    xs, ys = [], []

    def juntar(c):
        if isinstance(c[0], (int, float)):
            xs.append(c[0])
            ys.append(c[1])
        else:
            for item in c:
                juntar(item)
    for f in feicoes:
        juntar(f["geom"]["coordinates"])
    return min(xs), min(ys), max(xs), max(ys)


# Data fixa gravada no arquivo do exemplo: mesmo conteúdo = mesmos bytes = mesmo hash
# (P1c O-3: com a hora do relógio, religar o plugin fazia todo projeto aberto parecer "mudou").
MOMENTO_FIXO = "2026-01-01T00:00:00.000Z"


def gravar_camada(cur, tabela, nome, tipo_gpkg, feicoes, qml, protegida, fm_layer_id=None):
    _conferir_nome(tabela, tipo_gpkg)
    colunas = ", ".join('"%s" %s' % (c, t) for c, t in CAMPOS_PADRAO)
    cur.execute('CREATE TABLE "%s" (fid INTEGER PRIMARY KEY AUTOINCREMENT, geom %s, %s)'
                % (tabela, tipo_gpkg, colunas))
    minx, miny, maxx, maxy = _caixa(feicoes) if feicoes else (None, None, None, None)
    cur.execute("INSERT INTO gpkg_contents (table_name, data_type, identifier, last_change, min_x, min_y, "
                "max_x, max_y, srs_id) VALUES (?,?,?,?,?,?,?,?,4674)",
                (tabela, "features", nome, MOMENTO_FIXO, minx, miny, maxx, maxy))
    cur.execute("INSERT INTO gpkg_geometry_columns VALUES (?, 'geom', ?, 4674, 0, 0)", (tabela, tipo_gpkg))
    cur.execute("INSERT INTO fm_camadas VALUES (?,?,?,?)",
                (tabela, fm_layer_id or tabela, 1 if protegida else 0, tipo_gpkg))
    cur.execute("INSERT INTO layer_styles (f_table_catalog, f_table_schema, f_table_name, "
                "f_geometry_column, styleName, styleQML, styleSLD, useAsDefault, description, owner, ui, "
                "update_time) VALUES ('', '', ?, 'geom', ?, ?, '', 1, 'ForestMap', '', '', ?)",
                (tabela, tabela, qml, MOMENTO_FIXO))
    # tabela já conferida por _conferir_nome (lista fechada); valores vão por parâmetro
    insercao = ('INSERT INTO "%s" (geom, fm_id, fm_rev, nome, descricao, origem, criado_em) '
                'VALUES (?,?,?,?,?,?,?)' % tabela)  # nosec B608
    for f in feicoes:
        a = f.get("atributos", {})
        cur.execute(insercao,
                    (sqlite3.Binary(geometria_gpkg(f["geom"])), f.get("fm_id") or str(uuid.uuid4()),
                     f.get("fm_rev", 1), a.get("nome"), a.get("descricao"), a.get("origem"),
                     a.get("criado_em")))


def gravar_gpkg(caminho, camadas):
    """camadas: [{tabela, nome, tipo, feicoes, qml, protegida}] -> grava o arquivo."""
    if os.path.exists(caminho):
        os.remove(caminho)
    conexao = sqlite3.connect(caminho)
    try:
        cur = conexao.cursor()
        _criar_estrutura(cur)
        for c in camadas:
            gravar_camada(cur, c["tabela"], c["nome"], c["tipo"], c["feicoes"], c["qml"],
                          c.get("protegida", False))
        conexao.commit()
    finally:
        _fechar(conexao)
