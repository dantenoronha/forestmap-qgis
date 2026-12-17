# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""R2 — Roda no zip as mesmas checagens do repositório oficial de complementos.

Checagens do pacote (Python puro): pasta única, sem cache, sem binário além do
ícone, tamanho <= 20 MB, LICENSE sem extensão, campos do metadata, versão.
Ferramentas (se instaladas): bandit (segurança), detect-secrets (segredos),
flake8 (estilo). Nada é enviado a lugar nenhum.

uso: python ferramentas/conferir_publicacao.py <plugin.zip>
"""
import configparser
import json
import os
import re
import shutil
import subprocess  # nosec B404 - roda só bandit/flake8/detect-secrets locais, sem shell
import sys
import tempfile
import zipfile

# 0.1.12: o detect-secrets do repositório oficial roda com os plugins padrão; a
# 0.1.11 foi barrada por Base64HighEntropyString. Estes dois têm de estar ativos.
PLUGINS_DE_SEGREDO_OBRIGATORIOS = ("Base64HighEntropyString", "HexHighEntropyString")
LIMITE = 20 * 1024 * 1024   # regra do repositório oficial conferida em 16/12/2026
BINARIOS_PERMITIDOS = ("icon.png",)
OBRIGATORIOS = ("name", "qgisMinimumVersion", "description", "about", "version", "author", "email",
                "repository")
RECOMENDADOS = ("tracker", "homepage", "tags", "category", "icon", "changelog", "experimental")


def _ok(nome, ok, detalhe=""):
    return {"checagem": nome, "ok": bool(ok), "detalhe": detalhe}


def checar_zip(caminho):
    """Checagens do pacote. Devolve [{checagem, ok, detalhe}]."""
    saida = []
    tamanho = os.path.getsize(caminho)
    saida.append(_ok("tamanho <= 20 MB", tamanho <= LIMITE, "%d bytes" % tamanho))
    with zipfile.ZipFile(caminho) as z:
        nomes = [n for n in z.namelist() if not n.endswith("/")]
        topos = sorted(set(n.split("/", 1)[0] for n in z.namelist()))
        unica = len(topos) == 1 and all("/" in n for n in nomes)
        saida.append(_ok("uma pasta só no topo", unica, ", ".join(topos)))
        pasta = topos[0] if unica else ""
        sujos = [n for n in nomes if "__pycache__" in n or n.endswith(".pyc") or "/.git" in n
                 or n.startswith(".git") or "__MACOSX" in n]
        saida.append(_ok("sem __pycache__/.pyc/.git/__MACOSX", not sujos, ", ".join(sujos[:5])))
        binarios = []
        for n in nomes:
            if n.split("/", 1)[-1] in BINARIOS_PERMITIDOS:
                continue
            try:
                z.read(n).decode("utf-8")
            except UnicodeDecodeError:
                binarios.append(n)
        saida.append(_ok("sem binário além do ícone", not binarios, ", ".join(binarios[:5])))
        licenca = pasta + "/LICENSE"
        tem_licenca = licenca in nomes
        texto_licenca = z.read(licenca).decode("utf-8", "replace") if tem_licenca else ""
        saida.append(_ok("LICENSE sem extensão na pasta do plugin", tem_licenca, licenca))
        saida.append(_ok("licença GPL", "GNU GENERAL PUBLIC LICENSE" in texto_licenca.upper()))
        meta = configparser.ConfigParser(interpolation=None)
        tem_meta = (pasta + "/metadata.txt") in nomes
        if tem_meta:
            meta.read_string(z.read(pasta + "/metadata.txt").decode("utf-8"))
    saida.append(_ok("metadata.txt presente", tem_meta))
    g = meta["general"] if tem_meta and meta.has_section("general") else {}
    faltam = [c for c in OBRIGATORIOS if not (g.get(c) or "").strip() or (g.get(c) or "").strip() == "A_DEFINIR"]
    saida.append(_ok("metadata: campos obrigatórios", not faltam, "faltam/A_DEFINIR: " + ", ".join(faltam)
                     if faltam else ""))
    pouco = [c for c in RECOMENDADOS if not (g.get(c) or "").strip() or (g.get(c) or "").strip() == "A_DEFINIR"]
    saida.append(_ok("metadata: campos recomendados", not pouco, ", ".join(pouco)))
    versao = (g.get("version") or "").strip()
    saida.append(_ok("versão no formato x.y.z", re.match(r"^\d+\.\d+\.\d+$", versao), versao))
    saida.append(_ok("ícone do metadata existe", (pasta + "/" + (g.get("icon") or "")) in nomes,
                     g.get("icon") or ""))
    return saida


def _rodar(argumentos, cwd=None):
    try:
        r = subprocess.run(argumentos, stdout=subprocess.PIPE, stderr=subprocess.PIPE,  # nosec B603
                           universal_newlines=True, timeout=300, cwd=cwd)
    except (OSError, subprocess.TimeoutExpired) as erro:
        return None, str(erro)
    return r.returncode, r.stdout + r.stderr


def checar_ferramentas(caminho):
    """bandit, detect-secrets e flake8 no código de dentro do zip (extraído numa pasta temporária)."""
    saida = []
    pasta = tempfile.mkdtemp(prefix="fm_conferir_")
    try:
        with zipfile.ZipFile(caminho) as z:
            z.extractall(pasta)
        py = sys.executable
        cod, texto = _rodar([py, "-m", "bandit", "-r", pasta, "-f", "json", "-q"])
        if cod is None or "Error while" in texto and "results" not in texto:
            saida.append(_ok("bandit (segurança)", False, "não rodou: " + texto[:200]))
        else:
            try:
                dados = json.loads(texto[texto.index("{"):])
                achados = [r for r in dados.get("results", [])
                           if r.get("issue_severity") in ("MEDIUM", "HIGH")]
                baixos = len(dados.get("results", [])) - len(achados)
                saida.append(_ok("bandit (segurança)", not achados,
                                 "médio/alto: %d, baixo: %d" % (len(achados), baixos)))
            except ValueError:
                saida.append(_ok("bandit (segurança)", False, "saída inesperada: " + texto[:200]))
        saida.append(checar_segredos(pasta))
        cod, texto = _rodar([py, "-m", "flake8", "--max-line-length=120", pasta])
        if cod is None or "No module named" in texto:
            saida.append(_ok("flake8 (estilo)", False, "não instalado"))
        else:
            linhas = [x for x in texto.splitlines() if x.strip()]
            saida.append(_ok("flake8 (estilo)", cod == 0, "%d aviso(s)" % len(linhas)))
    finally:
        shutil.rmtree(pasta, ignore_errors=True)
    return saida


def checar_segredos(pasta):
    """0.1.12: detect-secrets com os plugins padrão, como o repositório oficial.

    Roda DE DENTRO da pasta extraída e varre ".": chamado de fora, com o caminho
    absoluto, o detect-secrets descarta os arquivos que ficam fora da pasta atual
    e devolve 0 achados (foi assim que a 0.1.11 passou aqui e foi barrada lá).
    Falha com qualquer achado, sem o detect-secrets ou sem os plugins de entropia."""
    nome = "detect-secrets (segredos)"
    py = sys.executable
    cod, versao = _rodar([py, "-m", "detect_secrets", "--version"])
    if cod is None or cod != 0:
        return _ok(nome, False, "não instalado (pip install detect-secrets)")
    versao = versao.strip().splitlines()[-1] if versao.strip() else "?"
    cod, texto = _rodar([py, "-m", "detect_secrets", "scan", "--all-files", "."], cwd=pasta)
    try:
        dados = json.loads(texto[texto.index("{"):])
    except ValueError:
        return _ok(nome, False, "saída inesperada: " + texto[:200])
    usados = set(p.get("name") for p in dados.get("plugins_used", []))
    faltam = [p for p in PLUGINS_DE_SEGREDO_OBRIGATORIOS if p not in usados]
    if faltam:
        return _ok(nome, False, "v%s sem os plugins: %s" % (versao, ", ".join(faltam)))
    achados = ["%s:%s %s" % (r.get("filename", k).replace("\\", "/"), r.get("line_number"), r.get("type"))
               for k, lista in sorted(dados.get("results", {}).items()) for r in lista]
    lista = (": " + "; ".join(achados)) if achados else ""
    return _ok(nome, not achados, "v%s, %d achado(s)%s" % (versao, len(achados), lista))


def main(caminho):
    resultado = checar_zip(caminho) + checar_ferramentas(caminho)
    for r in resultado:
        sys.stdout.write("%-42s %s  %s\n" % (r["checagem"], "ok   " if r["ok"] else "FALTA", r["detalhe"]))
    return 0 if all(r["ok"] for r in resultado) else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1]))
