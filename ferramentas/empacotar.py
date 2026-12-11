# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""G2 — Gera o zip limpo do plugin.

- A pasta forestmap/ vai DENTRO do zip (nunca arquivos soltos na raiz).
- Fora: __pycache__, .pyc, .git, testes, qualquer binário além do icon.png.
- Confere: tamanho < 25 MB e o metadata.txt de dentro do zip.

uso: python ferramentas/empacotar.py [saida.zip]
"""
import configparser
import io
import os
import sys
import zipfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACOTE = os.path.join(RAIZ, "forestmap")
sys.path.insert(0, RAIZ)
from forestmap.nucleo.versao import VERSAO  # noqa: E402

SAIDA_PADRAO = os.path.join(os.path.dirname(RAIZ), "PLUGIN_forestmap_qgis_%s.zip" % VERSAO)
LIMITE = 25 * 1024 * 1024
PERMITIDOS = (".py", ".txt", ".md")
BINARIOS_PERMITIDOS = ("icon.png",)
SEM_EXTENSAO = ("LICENSE",)


def arquivos_do_pacote():
    lista = []
    for pasta, subpastas, nomes in os.walk(PACOTE):
        subpastas[:] = sorted(s for s in subpastas if s not in ("__pycache__", ".git", "tests"))
        for nome in sorted(nomes):
            caminho = os.path.join(pasta, nome)
            relativo = os.path.relpath(caminho, PACOTE).replace(os.sep, "/")
            ext = os.path.splitext(nome)[1].lower()
            if ext == ".pyc":
                continue
            if relativo in BINARIOS_PERMITIDOS or nome in SEM_EXTENSAO or ext in PERMITIDOS:
                lista.append((caminho, "forestmap/" + relativo))
            else:
                raise SystemExit("arquivo não permitido no pacote: %s" % relativo)
    return lista


def conferir(caminho_zip):
    with zipfile.ZipFile(caminho_zip) as z:
        nomes = z.namelist()
        assert all(n.startswith("forestmap/") for n in nomes), "arquivo solto na raiz do zip"
        assert not any("__pycache__" in n or n.endswith(".pyc") for n in nomes)
        texto = z.read("forestmap/metadata.txt").decode("utf-8")
    meta = configparser.ConfigParser(interpolation=None)
    meta.read_string(texto)
    g = meta["general"]
    for campo in ("name", "qgisMinimumVersion", "qgisMaximumVersion", "description", "about", "version",
                  "author", "email", "homepage", "repository", "tracker", "category", "icon", "experimental"):
        assert g.get(campo), "metadata sem %s" % campo
    return nomes, g


def main(saida):
    lista = arquivos_do_pacote()
    if os.path.exists(saida):
        os.remove(saida)
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as z:
        for caminho, nome in lista:
            z.write(caminho, nome)
    tamanho = os.path.getsize(saida)
    if tamanho >= LIMITE:
        raise SystemExit("zip grande demais: %d bytes" % tamanho)
    nomes, g = conferir(saida)
    out = io.StringIO()
    out.write("zip: %s (%d bytes, %d arquivos)\n" % (saida, tamanho, len(nomes)))
    for n in nomes:
        out.write("  %s\n" % n)
    out.write("metadata de dentro do zip:\n")
    for campo in ("name", "version", "qgisMinimumVersion", "qgisMaximumVersion", "category", "experimental",
                  "author", "email", "homepage", "repository", "tracker", "icon", "supportsQt6"):
        out.write("  %s=%s\n" % (campo, g.get(campo)))
    sys.stdout.write(out.getvalue())


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else SAIDA_PADRAO)
