# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""F4 — Dados FICTÍCIOS do modo demonstração (nenhum nome de cliente).

Monta os .gpkg de exemplo com o próprio plugin (nucleo/gpkg.py) e entrega ao
servidor falso, para ver todos os estados sem servidor de verdade.
"""
import datetime
import io
import json
import math
import os
import random  # só para desenhar o exemplo fictício (não é segurança)
import uuid

from . import geotiff_demo, gpkg

# Cores do app: verde #0F4C3A / #2BC48A; trilha #FF7030. Linhas finas.
COR_PONTO = "29,95,184,255"
COR_TRILHA = "255,112,48,255"
COR_LINHA = "29,95,184,255"
COR_AREA = "43,196,138,80"
BORDA_AREA = "15,76,58,255"
COR_PARCELA = "255,255,255,0"
BORDA_PARCELA = "230,170,30,255"
COR_ARVORE = "15,76,58,255"

X0, Y0 = -55.4721, -11.8613    # um ponto qualquer no meio do mato (fictício)


def _ponto(x, y):
    return {"type": "Point", "coordinates": [x, y]}


def _quadrado(x, y, lado):
    anel = [[x, y], [x + lado, y], [x + lado, y + lado], [x, y + lado], [x, y]]
    return {"type": "Polygon", "coordinates": [anel]}


def _trilha(rnd, x, y, passos):
    pts = [[x, y]]
    ang = rnd.uniform(0, 2 * math.pi)
    for _ in range(passos):
        ang += rnd.uniform(-0.5, 0.5)
        x += math.cos(ang) * 0.0006
        y += math.sin(ang) * 0.0006
        pts.append([round(x, 7), round(y, 7)])
    return {"type": "LineString", "coordinates": pts}


def _attrs(nome, quando, origem="desenhado no app"):
    return {"nome": nome, "descricao": None, "origem": origem, "criado_em": quando}


def camadas_exemplo(semente, n_pontos, n_trilhas, n_areas, n_parcelas, n_arvores, dx=0.0):
    """Mesma semente = mesmas feições e mesmos fm_id (um sorteio por camada,
    para que acrescentar um ponto não mexa nas outras camadas)."""
    x0, y0 = X0 + dx, Y0
    quando = "2026-12-09T08:14:00"
    rnd = random.Random(semente * 10 + 1)  # nosec B311
    pontos = [{"geom": _ponto(round(x0 + rnd.uniform(0, 0.02), 7), round(y0 + rnd.uniform(0, 0.015), 7)),
               "atributos": _attrs("Ponto %d" % (i + 1), quando, "média do GPS")} for i in range(n_pontos)]
    rnd = random.Random(semente * 10 + 2)  # nosec B311
    trilhas = [{"geom": _trilha(rnd, x0 + 0.002 * i, y0 + 0.001, 25),
                "atributos": _attrs("Caminho %d" % (i + 1), quando, "gravado pelo GPS")} for i in range(n_trilhas)]
    areas = [{"geom": _quadrado(x0 + 0.004 * i, y0 + 0.004, 0.003),
              "atributos": _attrs("Área %d" % (i + 1), quando)} for i in range(n_areas)]
    parcelas = [{"geom": _quadrado(x0 + 0.0045 * i + 0.001, y0 + 0.0045, 0.0004),
                 "atributos": _attrs("Parcela %d" % (i + 1), quando, "inventário")} for i in range(n_parcelas)]
    arvores = []
    rnd = random.Random(semente * 10 + 3)  # nosec B311
    for i in range(n_arvores):
        p = parcelas[i % max(1, n_parcelas)]["geom"]["coordinates"][0][0] if parcelas else [x0, y0]
        arvores.append({"geom": _ponto(round(p[0] + rnd.uniform(0, 0.0004), 7),
                                       round(p[1] + rnd.uniform(0, 0.0004), 7)),
                        "atributos": _attrs("Árvore %d" % (i + 1), quando, "inventário")})
    saida = [
        {"tabela": "pontos", "nome": "Pontos", "tipo": "POINT", "feicoes": pontos,
         "qml": gpkg.QML_PONTO.format(cor=COR_PONTO, tamanho="2.2")},
        {"tabela": "trilhas", "nome": "Caminhos", "tipo": "LINESTRING", "feicoes": trilhas, "protegida": True,
         "qml": gpkg.QML_LINHA.format(cor=COR_TRILHA)},
        {"tabela": "areas", "nome": "Áreas", "tipo": "POLYGON", "feicoes": areas,
         "qml": gpkg.QML_AREA.format(cor=COR_AREA, borda=BORDA_AREA)},
        {"tabela": "parcelas", "nome": "Parcelas", "tipo": "POLYGON", "feicoes": parcelas, "protegida": True,
         "qml": gpkg.QML_AREA.format(cor=COR_PARCELA, borda=BORDA_PARCELA)},
        {"tabela": "arvores", "nome": "Árvores", "tipo": "POINT", "feicoes": arvores, "protegida": True,
         "qml": gpkg.QML_PONTO.format(cor=COR_ARVORE, tamanho="1.4")},
    ]
    for camada in saida:
        for i, f in enumerate(camada["feicoes"]):
            f["fm_id"] = str(uuid.uuid5(uuid.NAMESPACE_URL, "forestmap-demo/%d/%s/%d"
                                        % (semente, camada["tabela"], i)))
            f["fm_rev"] = 1
    return [c for c in saida if c["feicoes"]]


PROJETOS = [
    # id, nome, semente, contagens (pontos, trilhas, areas, parcelas, arvores), dias atrás, hora, deslocamento
    ("demo-fazenda", "Fazenda Exemplo", 1, (14, 2, 3, 3, 126), 0, "17:31", 0.0),
    ("demo-talhao", "Talhão 12 — Inventário", 2, (0, 1, 0, 4, 211), 1, "16:05", 0.05),
    ("demo-vistoria", "Vistoria Sítio Exemplo", 3, (22, 1, 1, 0, 0), 9, "10:12", 0.1),
    ("sem_projeto", "Sem projeto", 4, (9, 3, 0, 0, 0), 2, "09:40", 0.15),
]


def _ler_bytes(caminho):
    with io.open(caminho, "rb") as f:
        return f.read()


ESTADO = "projetos.json"


def _salvar_estado(servidor, pasta):
    """O servidor da demonstração lembra os projetos entre um religar e outro."""
    projetos = [dict((k, v) for k, v in p.items() if k != "hash") for p in servidor.projetos]
    temporario = os.path.join(pasta, ESTADO + ".parcial")
    with io.open(temporario, "w", encoding="utf-8") as f:
        f.write(json.dumps(projetos, ensure_ascii=False, indent=1))
    os.replace(temporario, os.path.join(pasta, ESTADO))


def _carregar_estado(servidor, pasta):
    """True se retomou o servidor guardado (projetos + .gpkg); False = montar do zero."""
    try:
        with io.open(os.path.join(pasta, ESTADO), "r", encoding="utf-8") as f:
            projetos = json.load(f)
        arquivos = [(p, _ler_bytes(os.path.join(pasta, p["id"] + ".gpkg"))) for p in projetos]
    except (IOError, OSError, ValueError, KeyError, TypeError):
        return False
    if sorted(p["id"] for p, _ in arquivos) != sorted(x[0] for x in PROJETOS):
        return False
    for projeto, dados in arquivos:
        servidor.adicionar_projeto(projeto, dados)
    return True


def mapas_de_exemplo(servidor, projeto_id="demo-fazenda"):
    """0.1.11 M5: dois mapas pequenos na nuvem (GeoTIFF cinza e satélite de 3 bandas,
    gerados aqui) e um que o celular ainda não enviou (naNuvem=false)."""
    topo = Y0 + 0.016
    orto = geotiff_demo.geotiff(64, 64, 1, X0, topo, 0.0003,
                                geotiff_demo.pixels_de_exemplo(64, 64, 1, semente=2))
    natural = geotiff_demo.geotiff(48, 48, 3, X0 + 0.002, topo, 0.0004,
                                   geotiff_demo.pixels_de_exemplo(48, 48, 3, semente=3))
    meta = json.dumps({"id": "demo-sat", "data": "2026-12-10", "projetos": [projeto_id]}).encode("utf-8")
    servidor.adicionar_mapa(projeto_id, "demo-orto", "Ortofoto da sede", "geotiff", [("original", orto)])
    servidor.adicionar_mapa(projeto_id, "demo-sat", "Satélite 10/12/2026", "satelite",
                            [("original", natural), ("apoio", meta)])
    servidor.adicionar_mapa(projeto_id, "demo-planta", "Planta do imóvel", "geopdf",
                            [("original", b"%PDF-1.4 demonstracao")], na_nuvem=False)


MEMBROS = [("demo-membro-joao-0001A", "João Silva", 21, (17, 1, 4, 0, 0), 0.0),
           ("demo-membro-maria-002A", "Maria Souza", 22, (17, 2, 0, 0, 0), 0.03)]


def equipe_de_exemplo(servidor, pasta, hoje):
    """0.1.16 (modo Equipe): dois membros com o MESMO projeto da equipe, um deles com um
    projeto próprio também, como na conta de verdade."""
    projeto = "demo-da-equipe"
    for i, (membro, nome, semente, (np_, nt, na, npa, nar), dx) in enumerate(MEMBROS):
        acervo = servidor.adicionar_membro(membro, nome)
        ids = [(projeto, "Fazenda Exemplo")] + ([("demo-talhao-novo", "Talhão 12 — Inventário")] if i == 0 else [])
        for pid, titulo in ids:
            caminho = os.path.join(pasta, "%s-%s.gpkg" % (membro, pid))
            gpkg.gravar_gpkg(caminho, camadas_exemplo(semente, np_, nt, na, npa, nar, dx))
            acervo.adicionar_projeto({
                "id": pid, "nome": titulo, "atualizado_em": "%sT17:31:00" % hoje.isoformat(),
                "aparelho": "Galaxy A11", "sem_projeto": False,
                "contagens": {"pontos": np_, "trilhas": nt, "areas": na, "parcelas": npa, "arvores": nar},
            }, _ler_bytes(caminho))
    servidor.projetos_da_equipe = [{"id": projeto, "nome": "Fazenda Exemplo", "membros": [m[0] for m in MEMBROS]}]


def preparar(servidor, pasta, hoje=None):
    """Grava os .gpkg de exemplo em `pasta` e cadastra no servidor falso.
    P1c O-3: se a pasta já tem o servidor guardado (religou o plugin), retoma ele."""
    hoje = hoje or datetime.date.today()
    if not os.path.isdir(pasta):
        os.makedirs(pasta)
    equipe_de_exemplo(servidor, pasta, hoje)
    if _carregar_estado(servidor, pasta):
        servidor.conta.update({"nome": "Conta de Demonstração", "email": "demo@example.com"})
        mapas_de_exemplo(servidor)
        return
    for pid, nome, semente, (np_, nt, na, npa, nar), dias, hora, dx in PROJETOS:
        caminho = os.path.join(pasta, pid + ".gpkg")
        gpkg.gravar_gpkg(caminho, camadas_exemplo(semente, np_, nt, na, npa, nar, dx))
        data = hoje - datetime.timedelta(days=dias)
        servidor.adicionar_projeto({
            "id": pid, "nome": nome, "atualizado_em": "%sT%s:00" % (data.isoformat(), hora),
            "aparelho": "Galaxy A11", "sem_projeto": pid == "sem_projeto",
            "contagens": {"pontos": np_, "trilhas": nt, "areas": na, "parcelas": npa, "arvores": nar},
        }, _ler_bytes(caminho))
    servidor.conta.update({"nome": "Conta de Demonstração", "email": "demo@example.com"})
    mapas_de_exemplo(servidor)
    _salvar_estado(servidor, pasta)


def simular_celular(servidor, pasta, projeto_id="demo-fazenda", agora_iso=None):
    """Como se o celular tivesse sincronizado: aplica os lotes e muda o .gpkg."""
    servidor.aplicar_todos()
    for acervo in servidor.acervos.values():
        acervo.aplicar_todos()
    servidor.celular_importa_pedidos()      # 0.1.11: imagens enviadas pelo QGIS entram no projeto
    criar_projetos_novos(servidor, pasta, agora_iso)    # 0.1.14: o "Novo projeto" chega à conta
    for pid, nome, semente, (np_, nt, na, npa, nar), dias, hora, dx in PROJETOS:
        if pid != projeto_id:
            continue
        np_ += 1
        caminho = os.path.join(pasta, pid + ".gpkg")
        gpkg.gravar_gpkg(caminho, camadas_exemplo(semente, np_, nt, na, npa, nar, dx))
        projeto = dict([p for p in servidor.projetos if p["id"] == pid][0])
        projeto["contagens"] = dict(projeto["contagens"], pontos=np_)
        if agora_iso:
            projeto["atualizado_em"] = agora_iso
        servidor.adicionar_projeto(projeto, _ler_bytes(caminho))
    _salvar_estado(servidor, pasta)


_TABELA_DO_TIPO = {"Point": ("pontos", "Pontos", "POINT"), "LineString": ("trilhas", "Caminhos", "LINESTRING"),
                   "Polygon": ("areas", "Áreas", "POLYGON")}


def criar_projetos_novos(servidor, pasta, agora_iso=None):
    """0.1.14 (decisão 47, N4): como o celular, o lote aplicado com destino "projeto
    novo" cria o projeto na conta (só na demonstração). Cada feição criada vai para a
    camada do tipo dela; o .gpkg nasce desse conteúdo. -> ids criados."""
    existentes = set(p["id"] for p in servidor.projetos)
    novos = {}
    for lote in sorted(servidor.lotes.values(), key=lambda lt: lt["ordem"]):
        destino = (lote.get("corpo") or {}).get("destino") or {}
        pid = destino.get("novo_projeto_id")
        if lote["situacao"] != "aplicado" or not pid or pid in existentes:
            continue
        projeto = novos.setdefault(pid, {"nome": destino.get("novo_projeto_nome") or pid, "feicoes": {}})
        for camada in lote["corpo"].get("camadas") or []:
            for m in camada.get("mudancas") or []:
                geom = m.get("geometria") or {}
                if m.get("op") == "criar" and geom.get("type") in _TABELA_DO_TIPO:
                    atributos = m.get("atributos") or {}
                    nome = atributos.get("nome") or atributos.get("talhao") or ""
                    projeto["feicoes"].setdefault(geom["type"], []).append(
                        {"geom": geom, "fm_id": m.get("fm_id"), "fm_rev": 1,
                         "atributos": _attrs(str(nome), agora_iso or "", "enviado do QGIS")})
    qml = {"Point": gpkg.QML_PONTO.format(cor=COR_PONTO, tamanho="2.2"), "LineString": gpkg.QML_LINHA.format(
        cor=COR_TRILHA), "Polygon": gpkg.QML_AREA.format(cor=COR_AREA, borda=BORDA_AREA)}
    for pid, projeto in novos.items():
        camadas = []
        for tipo, feicoes in projeto["feicoes"].items():
            tabela, nome, tipo_gpkg = _TABELA_DO_TIPO[tipo]
            camadas.append({"tabela": tabela, "nome": nome, "tipo": tipo_gpkg, "feicoes": feicoes, "qml": qml[tipo]})
        caminho = os.path.join(pasta, nome_seguro_demo(pid) + ".gpkg")
        gpkg.gravar_gpkg(caminho, camadas)
        contagens = {"pontos": len(projeto["feicoes"].get("Point", [])),
                     "linhas": len(projeto["feicoes"].get("LineString", [])),
                     "areas": len(projeto["feicoes"].get("Polygon", []))}
        servidor.adicionar_projeto({"id": pid, "nome": projeto["nome"], "atualizado_em": agora_iso,
                                    "aparelho": "Galaxy A11", "sem_projeto": False, "contagens": contagens},
                                   _ler_bytes(caminho))
    return list(novos)


def nome_seguro_demo(pid):
    return "".join(c for c in str(pid) if c.isalnum() or c in "-_")[:64] or "novo"
