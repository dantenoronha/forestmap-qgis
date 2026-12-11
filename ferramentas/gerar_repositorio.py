# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""R3 — Repositório PRÓPRIO de complementos (para testadores, antes do oficial).

Gera, numa pasta local, o `plugins.xml` no formato que o QGIS lê + o zip do
plugin + um README. NÃO publica nada: subir a pasta para o site é decisão do dono.

uso: python ferramentas/gerar_repositorio.py [--zip plugin.zip] [--base https://.../] [--saida pasta]
"""
import argparse
import configparser
import datetime
import os
import shutil
import sys
import zipfile
from xml.sax.saxutils import escape  # nosec B406 - só escapa texto que vamos escrever; não lê XML

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAE = os.path.dirname(RAIZ)
# endereço PROPOSTO (o dono decide onde a pasta vai morar no site)
BASE_PROPOSTA = "https://forestmapgeo.com.br/qgis/"
SAIDA_PADRAO = os.path.join(MAE, "PLUGIN_repositorio")


def ler_metadata(caminho_zip):
    with zipfile.ZipFile(caminho_zip) as z:
        pasta = z.namelist()[0].split("/", 1)[0]
        texto = z.read(pasta + "/metadata.txt").decode("utf-8")
    meta = configparser.ConfigParser(interpolation=None)
    meta.read_string(texto)
    return pasta, dict(meta["general"])


def nome_do_zip(pasta, versao):
    return "%s.%s.zip" % (pasta, versao)


def montar_xml(pasta, meta, base, hoje):
    """Texto do plugins.xml (um plugin). `base` termina com "/"."""
    versao = meta.get("version", "")
    arquivo = nome_do_zip(pasta, versao)

    def campo(tag, valor):
        return "    <%s>%s</%s>\n" % (tag, escape(valor or ""), tag)

    sim_nao = lambda v: "True" if str(v).strip().lower() in ("true", "1", "yes") else "False"  # noqa: E731
    partes = ['<?xml version="1.0" encoding="UTF-8"?>\n<plugins>\n',
              '  <pyqgis_plugin name="%s" version="%s" plugin_id="%s">\n'
              % (escape(meta.get("name", pasta), {'"': "&quot;"}), escape(versao), escape(pasta)),
              campo("description", meta.get("description")), campo("about", meta.get("about")),
              campo("version", versao),
              campo("qgis_minimum_version", meta.get("qgisminimumversion")),
              campo("qgis_maximum_version", meta.get("qgismaximumversion")),
              campo("homepage", meta.get("homepage")), campo("file_name", arquivo),
              campo("icon", pasta + "/" + (meta.get("icon") or "")),
              campo("author_name", meta.get("author")),
              campo("download_url", base + arquivo), campo("uploaded_by", meta.get("author")),
              campo("create_date", hoje), campo("update_date", hoje),
              campo("experimental", sim_nao(meta.get("experimental"))),
              campo("deprecated", sim_nao(meta.get("deprecated"))),
              campo("tracker", meta.get("tracker")), campo("repository", meta.get("repository")),
              campo("tags", meta.get("tags")), campo("downloads", "0"), campo("average_vote", "0"),
              campo("rating_votes", "0"), campo("external_dependencies", ""), campo("server", "False"),
              "  </pyqgis_plugin>\n</plugins>\n"]
    return "".join(partes)


README = """REPOSITORIO PROPRIO DO PLUGIN ForestMap (para testadores) — NAO PUBLICADO
Gerado em {hoje} por ferramentas/gerar_repositorio.py, versao {versao}.

O que tem aqui:
  plugins.xml        lista de complementos no formato que o QGIS le
  {arquivo}   o plugin

Para os testadores usarem, o DONO sobe esta pasta inteira para o site, no endereco:
  {base}            (PROPOSTA — o dono decide; se mudar, gerar de novo com --base)

Depois o testador, no QGIS:
  Complementos > Gerenciar e instalar complementos > Configuracoes >
  marcar "Mostrar tambem complementos experimentais" (o ForestMap ainda e experimental) >
  Repositorios de complementos > Adicionar... >
     Nome: ForestMap
     URL:  {base}plugins.xml
  > OK > Recarregar repositorio. Depois, aba "Todos": buscar "ForestMap" > Instalar.

Enquanto o plugin nao estiver no servidor de verdade, so o modo demonstracao funciona
(5 cliques no icone de "Sobre o ForestMap").
"""


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--zip", default=None)
    a.add_argument("--base", default=BASE_PROPOSTA)
    a.add_argument("--saida", default=SAIDA_PADRAO)
    args = a.parse_args(argv)
    sys.path.insert(0, RAIZ)
    from forestmap.nucleo.versao import VERSAO
    caminho_zip = args.zip or os.path.join(MAE, "PLUGIN_forestmap_qgis_%s.zip" % VERSAO)
    base = args.base if args.base.endswith("/") else args.base + "/"
    pasta, meta = ler_metadata(caminho_zip)
    hoje = datetime.date.today().isoformat()
    os.makedirs(args.saida, exist_ok=True)
    arquivo = nome_do_zip(pasta, meta.get("version"))
    for velho in os.listdir(args.saida):            # só o que este gerador cria
        if velho.startswith(pasta + ".") and velho.endswith(".zip") and velho != arquivo:
            os.remove(os.path.join(args.saida, velho))
    shutil.copyfile(caminho_zip, os.path.join(args.saida, arquivo))
    with open(os.path.join(args.saida, "plugins.xml"), "w", encoding="utf-8") as f:
        f.write(montar_xml(pasta, meta, base, hoje))
    with open(os.path.join(args.saida, "README.txt"), "w", encoding="utf-8") as f:
        f.write(README.format(hoje=hoje, versao=meta.get("version"), arquivo=arquivo.ljust(16), base=base))
    sys.stdout.write("repositorio em %s: plugins.xml, %s, README.txt (base %s)\n" % (args.saida, arquivo, base))
    return 0


if __name__ == "__main__":
    sys.exit(main())
