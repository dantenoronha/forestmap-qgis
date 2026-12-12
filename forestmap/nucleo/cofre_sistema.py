# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""0.1.8 — A chave de acesso no COFRE DO PRÓPRIO SISTEMA, nunca com senha mestra.

Pesquisa (12/12/2026, só o que já vem com o sistema e com o Python do QGIS;
nada a instalar):
  - Windows: Gerenciador de Credenciais (advapi32 CredWriteW/CredReadW/
    CredDeleteW, CRED_TYPE_GENERIC) por ctypes. Blob de até
    CRED_MAX_CREDENTIAL_BLOB_SIZE = 5*512 = 2.560 bytes (as chaves cabem; o
    tamanho é conferido antes).
  - Os programas do sistema (macOS e Linux) rodam pelo QProcess do QGIS
    (qgis_ponte/processo_qgis.py), injetado como [rodar]: o núcleo não usa
    subprocess (guarda do pacote e revisão do repositório de complementos).
  - macOS: /usr/bin/security (Chaves). O segredo vai pela ENTRADA PADRÃO no
    modo "security -i" (nunca na linha de comando, que aparece na lista de
    processos), em hexadecimal (-X). Leitura: find-generic-password -w.
  - Linux: Secret Service pelo secret-tool (libsecret-tools), que lê o segredo
    da entrada padrão. Sem ele (ou sem chaveiro rodando): NÃO há cofre.
  - O pacote "keyring" não vem garantido no Python do QGIS: não é usado.
Sem cofre do sistema: a chave fica só na memória do QGIS aberto (nunca em
arquivo comum) e a pessoa conecta de novo na próxima vez.
"""
import json
import sys

SERVICO = "ForestMap (QGIS)"
CONTA = "forestmap"
TETO_DO_WINDOWS = 5 * 512


class CofreFalhou(Exception):
    """O cofre do sistema recusou gravar ou ler."""


def escolher_cofre(plataforma, tem_secret_tool):
    """Qual cofre usar neste computador. PURA. None = sem cofre do sistema."""
    if plataforma.startswith("win"):
        return "windows"
    if plataforma == "darwin":
        return "macos"
    if plataforma.startswith("linux") and tem_secret_tool:
        return "linux"
    return None


def _texto(chaves):
    return json.dumps(chaves, separators=(",", ":"), sort_keys=True)


def _ler_texto(texto):
    try:
        valor = json.loads(texto or "")
    except ValueError:
        return None
    return valor if isinstance(valor, dict) else None


# ---- sem cofre: só a memória do QGIS aberto ------------------------------------------
class CofreDaSessao(object):
    """Vale até fechar o QGIS (guardado na classe: reabrir o painel não perde)."""
    _chaves = None
    persistente = False

    def ler(self):
        return dict(CofreDaSessao._chaves) if CofreDaSessao._chaves else None

    def gravar(self, chaves):
        CofreDaSessao._chaves = dict(chaves)

    def apagar(self):
        CofreDaSessao._chaves = None


# ---- macOS e Linux: programa do sistema, segredo pela entrada padrão -------------------
# [rodar](argumentos, entrada=None) -> (codigo_de_saida, saida_padrao)
class CofreMac(object):
    persistente = True

    def __init__(self, rodar):
        self._rodar = rodar

    def ler(self):
        codigo, saida = self._rodar(["/usr/bin/security", "find-generic-password",
                                     "-a", CONTA, "-s", SERVICO, "-w"])
        return _ler_texto(saida.strip()) if codigo == 0 else None

    def gravar(self, chaves):
        hexa = _texto(chaves).encode("utf-8").hex()
        comando = 'add-generic-password -U -a %s -s "%s" -X %s\n' % (CONTA, SERVICO, hexa)
        codigo, _ = self._rodar(["/usr/bin/security", "-i"], entrada=comando)
        if codigo != 0:
            raise CofreFalhou("Chaves recusou gravar")

    def apagar(self):
        self._rodar(["/usr/bin/security", "delete-generic-password", "-a", CONTA, "-s", SERVICO])


class CofreLinux(object):
    persistente = True
    _ATRIBUTOS = ["servico", "forestmap-qgis", "conta", CONTA]

    def __init__(self, rodar):
        self._rodar = rodar

    def ler(self):
        codigo, saida = self._rodar(["secret-tool", "lookup"] + self._ATRIBUTOS)
        return _ler_texto(saida.strip()) if codigo == 0 else None

    def gravar(self, chaves):
        codigo, _ = self._rodar(["secret-tool", "store", "--label=" + SERVICO] + self._ATRIBUTOS,
                                entrada=_texto(chaves))
        if codigo != 0:
            raise CofreFalhou("chaveiro do sistema recusou gravar")

    def apagar(self):
        self._rodar(["secret-tool", "clear"] + self._ATRIBUTOS)


# ---- Windows: Gerenciador de Credenciais por ctypes ------------------------------------
class CofreWindows(object):
    persistente = True
    ALVO = SERVICO

    def __init__(self, alvo=None):
        import ctypes
        from ctypes import wintypes
        self._c = ctypes
        self._alvo = alvo or self.ALVO

        class FILETIME(ctypes.Structure):
            _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]

        class CREDENTIALW(ctypes.Structure):
            _fields_ = [
                ("Flags", wintypes.DWORD), ("Type", wintypes.DWORD),
                ("TargetName", wintypes.LPWSTR), ("Comment", wintypes.LPWSTR),
                ("LastWritten", FILETIME), ("CredentialBlobSize", wintypes.DWORD),
                ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)), ("Persist", wintypes.DWORD),
                ("AttributeCount", wintypes.DWORD), ("Attributes", ctypes.c_void_p),
                ("TargetAlias", wintypes.LPWSTR), ("UserName", wintypes.LPWSTR),
            ]

        self._CRED = CREDENTIALW
        api = ctypes.WinDLL("advapi32", use_last_error=True)
        self._escrever = api.CredWriteW
        self._escrever.argtypes = [ctypes.POINTER(CREDENTIALW), wintypes.DWORD]
        self._escrever.restype = wintypes.BOOL
        self._ler = api.CredReadW
        self._ler.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                              ctypes.POINTER(ctypes.POINTER(CREDENTIALW))]
        self._ler.restype = wintypes.BOOL
        self._apagar = api.CredDeleteW
        self._apagar.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        self._apagar.restype = wintypes.BOOL
        self._soltar = api.CredFree
        self._soltar.argtypes = [ctypes.c_void_p]

    def ler(self):
        c = self._c
        ponteiro = c.POINTER(self._CRED)()
        if not self._ler(self._alvo, 1, 0, c.byref(ponteiro)):
            return None
        try:
            cred = ponteiro.contents
            dados = c.string_at(cred.CredentialBlob, cred.CredentialBlobSize)
        finally:
            self._soltar(ponteiro)
        return _ler_texto(dados.decode("utf-8", "replace"))

    def gravar(self, chaves):
        c = self._c
        dados = _texto(chaves).encode("utf-8")
        if len(dados) > TETO_DO_WINDOWS:
            raise CofreFalhou("chave maior que o Gerenciador de Credenciais aceita")
        buffer = (c.c_ubyte * len(dados)).from_buffer_copy(dados)
        cred = self._CRED()
        cred.Type = 1                    # CRED_TYPE_GENERIC
        cred.TargetName = self._alvo
        cred.CredentialBlobSize = len(dados)
        cred.CredentialBlob = c.cast(buffer, c.POINTER(c.c_ubyte))
        cred.Persist = 2                 # CRED_PERSIST_LOCAL_MACHINE (só este usuário)
        cred.UserName = CONTA
        if not self._escrever(c.byref(cred), 0):
            raise CofreFalhou("o Gerenciador de Credenciais recusou gravar")

    def apagar(self):
        self._apagar(self._alvo, 1, 0)


def _tem_secret_tool(rodar):
    try:
        codigo, _ = rodar(["secret-tool", "--version"])
    except OSError:
        return False
    return codigo in (0, 1)


def cofre_do_sistema(rodar, plataforma=None, tem_secret_tool=None):
    """O cofre deste computador (ou o da sessão, sem cofre do sistema)."""
    plataforma = plataforma or sys.platform
    if tem_secret_tool is None:
        tem_secret_tool = plataforma.startswith("linux") and _tem_secret_tool(rodar)
    tipo = escolher_cofre(plataforma, tem_secret_tool)
    try:
        if tipo == "windows":
            return CofreWindows()
        if tipo == "macos":
            return CofreMac(rodar)
        if tipo == "linux":
            return CofreLinux(rodar)
    except (OSError, AttributeError, ImportError):
        pass
    return CofreDaSessao()


def migrar_chave_antiga(cofre_novo, ler_antiga, esquecer_antiga):
    """0.1.7 -> 0.1.8. [ler_antiga] devolve as chaves do cofre do QGIS SÓ se
    ele já estiver aberto (sem pedir senha) ou None; levanta LookupError se
    não houver chave antiga. Resultado: 'nada' | 'migrada' | 'conectar_de_novo'."""
    try:
        chaves = ler_antiga()
    except LookupError:
        return "nada"
    esquecer_antiga()
    if not chaves:
        return "conectar_de_novo"
    try:
        cofre_novo.gravar(chaves)
    except CofreFalhou:
        return "conectar_de_novo"
    return "migrada"
