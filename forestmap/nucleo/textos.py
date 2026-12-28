# -*- coding: utf-8 -*-
# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""Todos os textos da tela num lugar só (prontos para tradução).

Textos do mockup aprovado em 10/12/2026.
"""

NOME = "ForestMap"
MENU_PAINEL = "Painel ForestMap"
MENU_SOBRE = "Sobre o ForestMap…"

# ---- Estado A: primeira vez -------------------------------------------------
A_TITULO = "Seus dados de campo no QGIS"
A_TEXTO = ("Conecte a sua conta do ForestMap para abrir pontos, caminhos, áreas "
           "e inventários aqui, com as cores do app.")
A_BOTAO = "Conectar pelo site do ForestMap"
A_LINK_CODIGO = "Não abriu o navegador? Usar código"
A_RODAPE = ("Nenhuma senha é digitada no QGIS. Você pode desconectar este "
            "computador quando quiser.")
# 0.1.8: a chave fica no cofre do próprio sistema; nenhuma senha para criar.
A_COFRE = "A chave de acesso fica guardada no cofre do próprio computador ({cofre}). Não há senha para criar."
COFRE_DO_SISTEMA = {
    "windows": "Gerenciador de Credenciais do Windows",
    "macos": "app Chaves do macOS",
    "linux": "chaveiro do sistema",
}
A_SEM_COFRE = ("Este computador não tem cofre de senhas disponível. A conexão vale até fechar o QGIS; "
               "na próxima vez, clique em Conectar de novo.")
A_CONECTAR_DE_NOVO = "O jeito de guardar a conexão mudou. Clique em Conectar uma vez para continuar."
LISTA_VAZIA = ("Nenhum projeto ainda. Abra o ForestMap no celular com internet; os projetos aparecem "
               "aqui em alguns minutos.")
FECHAR = "Fechar"


def nota_do_cofre(tipo):
    """A frase da tela A para o cofre deste computador (None = sem cofre)."""
    if tipo in COFRE_DO_SISTEMA:
        return A_COFRE.format(cofre=COFRE_DO_SISTEMA[tipo])
    return A_SEM_COFRE


AGUARDANDO_TITULO = "Continue no navegador"
AGUARDANDO_TEXTO = ("Entre na sua conta no site e toque em \"Liberar\". "
                    "Esta tela atualiza sozinha.")
AGUARDANDO_CANCELAR = "Cancelar"

CODIGO_TITULO = "Conectar com código"
CODIGO_TEXTO = ("No site do ForestMap, em Conta › Conectar o QGIS, gere um código e "
                "digite aqui. Só digite se foi VOCÊ quem abriu o QGIS agora.")
CODIGO_BOTAO = "Conectar"
CODIGO_INVALIDO = "O código tem 8 letras e números. Confira e tente de novo."

# ---- Estado C: sem assinatura ----------------------------------------------
C_TITULO = "Disponível para assinantes"
# 0.1.9 (app 1.195.0, decisão do dono 12/12): o plugin é SÓ do Profissional.
C_TEXTO1 = "Abrir os seus projetos no QGIS faz parte do plano Profissional do ForestMap."
C_TEXTO2 = ("Assine no app (Configurações › Conta e privacidade › Assinatura) e "
            "volte aqui: é só tocar em Atualizar.")
C_BOTAO_ASSINAR = "Como assinar"
C_BOTAO_ATUALIZAR = "Atualizar"
# 0.1.10: o mesmo endereço do "Ver planos".
C_URL_ASSINAR = "https://forestmapgeo.com.br/conta"

# ---- 0.1.9: conta do Campo (estado "so_profissional") ------------------------
SO_PRO_TITULO = "Plano Profissional"
SO_PRO_TEXTO = ("O plugin do ForestMap faz parte do plano Profissional. Assine o "
                "Profissional para conectar este computador.")
SO_PRO_BOTAO = "Ver planos"
SO_PRO_URL = "https://forestmapgeo.com.br/conta"

# ---- Estado E: assinatura terminou -----------------------------------------
E_FAIXA = ("Sua assinatura terminou em {fim}. Seus dados ficam disponíveis para "
           "baixar até {limite}.")
E_ENVIO_DESLIGADO = "\"Enviar ao celular\" fica desligado."

# ---- Tela principal ----------------------------------------------------------
PILULA_ASSINANTE = "Assinante"
ABA_PROJETOS = "Meus projetos"
# ---- 0.1.16: modo Equipe (E9) ----
ACERVO_DE = "Acervo de"
ACERVO_MINHA_CONTA = "Minha conta"
ACERVO_DA_EQUIPE = "Projetos da equipe"
ABA_PROJETOS_EQUIPE = "Projetos"
MEMBRO_SEM_NOME = "Membro"
PROJETO_DE = "{projeto} · {membro}"
PROJETO_DA_EQUIPE = "{projeto} · Equipe"
VAI_PARA_O_CELULAR_DE = "Vai para o celular de {membro}."
ENVIO_OK_MEMBRO = ("Enviado. As mudanças já estão na conta de {membro} e aparecem no celular quando ele "
                   "sincronizar.")
EQUIPE_UM_MEMBRO = "1 membro"
EQUIPE_N_MEMBROS = "{n} membros"
EQUIPE_SEM_MEMBROS = "Nenhum membro neste projeto"
EQUIPE_SEM_PROJETOS = "Nenhum projeto da equipe ainda. Crie em forestmapgeo.com.br/conta, na aba Equipe."
EQUIPE_ACERVO_VAZIO = ("Nenhum projeto neste acervo ainda. Eles aparecem aqui depois que o celular deste membro "
                       "sincronizar.")
EQUIPE_ABRIR_ANTES = "Abra um projeto da equipe para enviar mudanças a ele."
EQUIPE_NAO_CHEGOU = "{projeto}: ainda não chegou à conta de {membros}. Aparece depois que o celular sincronizar."
EQUIPE_SEM_PERMISSAO = "Este acervo não está mais disponível para você. O painel voltou para a sua conta."
EQUIPE_SO_BAIXAR = "O contrato da equipe terminou. Dá para abrir e baixar, mas não para enviar mudanças."
EQUIPE_SO_PROFISSIONAL = "Para enviar mudanças ao celular dos membros é preciso o plano Profissional."
ABA_ENVIAR = "Enviar ao celular"
BUSCAR = "Buscar projeto"
RODAPE_PROJETOS = "Os dados vêm da última sincronização do celular."
ESTE_COMPUTADOR = "Este computador: {nome}"
DESCONECTAR = "Desconectar"
CONECTADO_COMO = "Conectado como {email}"
# 0.1.14 (decisão 47): faixa do topo, menu da conta, lista de projetos e Novo projeto.
MARCA_QGIS = "QGIS"
MENU_CONTA = "Conta"
SECAO_PROJETOS = "PROJETOS"
BUSCA_SEM_RESULTADO = "Nenhum projeto com esse nome."
LIMPAR_BUSCA = "Limpar busca"
BOTAO_NOVO_PROJETO = "Novo projeto"
NOVO_TITULO = "Novo projeto"
NOVO_TEXTO = ("O projeto abre no QGIS como um grupo vazio. Ponha camadas nesse grupo e use "
              "\"Enviar ao celular\": ele chega à sua conta e ao celular no primeiro envio.")
NOVO_CAMPO = "Nome do projeto"
NOVO_CANCELAR = "Cancelar"
NOVO_CRIAR = "Criar e abrir no QGIS"
NOVO_NOME_VAZIO = "Digite o nome do projeto."
NOVO_NOME_LONGO = "Use até 80 letras no nome."
NOVO_NOME_REPETIDO = "Já existe um projeto com esse nome."
NOVO_CRIADO = "Projeto \"{nome}\" criado no QGIS. Ele chega à sua conta no primeiro envio."
NOVO_AINDA_NAO_ENVIADO = "Ainda não enviado"
NOVO_ENVIADO = "Enviado · aparece aqui quando a lista atualizar"
NOVO_SUB = "Grupo no QGIS. Ponha camadas nele e envie."

# ---- 0.1.15 I5: Configurações (botão de ajustes na faixa) ------------------------
CONFIG_DICA = "Configurações"
CONFIG_TITULO = "Configurações"
CONFIG_VOLTAR = "Voltar"
CONFIG_SECAO_ABRIR = "ABRIR UM PROJETO"
CONFIG_MAPAS = "Trazer os mapas do projeto"
CONFIG_MAPAS_TEXTO = "Imagens de satélite e PDFs que o projeto tem na nuvem. Desligado, abre só as camadas."
CONFIG_TODAS = "Abrir todas as camadas"
CONFIG_TODAS_TEXTO = "Desligado, o projeto abre mostrando a lista para você escolher."
CONFIG_SECAO_ESTILO = "ESTILO DAS CAMADAS"
CONFIG_ESTILO_APP = "Cores do app"
CONFIG_ESTILO_APP_TEXTO = "Igual ao celular."
CONFIG_ESTILO_QGIS = "Estilo padrão do QGIS"
CONFIG_ESTILO_MUDOU = "O estilo novo vale para os próximos projetos abertos."
CONFIG_SECAO_LISTA = "LISTA DE PROJETOS"
CONFIG_SOZINHA = "Atualizar sozinha"
CONFIG_SOZINHA_TEXTO = "Busca projetos novos e mudanças sem precisar clicar em Recarregar."
CONFIG_SECAO_PASTA = "PASTA DAS CÓPIAS NO COMPUTADOR"
CONFIG_ABRIR_PASTA = "Abrir pasta"
CONFIG_TROCAR_PASTA = "Trocar…"
CONFIG_RODAPE = "ForestMap para QGIS {versao}"
CONFIG_AJUDA = "Ajuda"
CONFIG_AJUDA_URL = "https://github.com/dantenoronha/forestmap-qgis"

# ---- 0.1.15 I1: o card que mostra as camadas --------------------------------------
VER_CAMADAS = "Ver camadas"
MOSTRAR_MENOS = "Mostrar menos"
APROXIMAR_PROJETO = "Aproximar no projeto"
APROXIMAR_CAMADA = "Aproximar"
ABRIR_MARCADAS = "Abrir as marcadas no QGIS"
CAMADA_SO_LEITURA = "só leitura"
CAMADA_NAO_ABERTA = "não aberta · marque para abrir"
CARTAO_ABERTO_ATUALIZADO = "✓ Aberto no QGIS · {atualizado}"
CAMADAS_DO_PROJETO = "Camadas de {projeto}"
CAMADA_NAO_ABRIU = "A camada {nome} não abriu no QGIS."

# ---- 0.1.15 I2: menu ⋮ do projeto ---------------------------------------------------
MENU_PROJETO_DICA = "Mais opções"
MENU_ITENS = {
    "abrir": "Abrir no QGIS",
    "aproximar": "Aproximar no projeto",
    "mostrar": "Mostrar ou ocultar todas",
    "escolher": "Escolher camadas",
    "atualizar": "Atualizar",
    "web": "Abrir no ForestMap Web",
    "salvar": "Salvar cópia (.gpkg)…",
    "fechar": "Fechar do QGIS",
}
SALVAR_COPIA_TITULO = "Salvar cópia de {nome}"
SALVAR_COPIA_AVISO = "As mudanças ainda não enviadas não entram nesta cópia."
SALVAR_COPIA_FILTRO = "GeoPackage (*.gpkg)"
SALVAR_COPIA_OK = "Cópia salva em {caminho}."
SALVAR_COPIA_PROIBIDA = "Escolha outro arquivo: esse é a cópia que o ForestMap usa."
SALVAR_COPIA_FALHOU = "Não deu para salvar a cópia. Confira a pasta escolhida e tente de novo."
FECHAR_COM_PENDENCIA = ("A camada \"{camada}\" tem mudanças ainda não enviadas. Envie antes de fechar, "
                        "ou elas se perdem quando o projeto abrir de novo.")
FECHAR_MESMO_ASSIM = "Fechar mesmo assim?"
FECHADO = "{nome} saiu do QGIS."
# J6: trocar a pasta das cópias
PASTA_TITULO = "Pasta nova para as cópias do ForestMap"
PASTA_FECHE_ANTES = "Feche os projetos do ForestMap antes de trocar a pasta."
PASTA_ESPERE = "Espere o mapa terminar de baixar ou enviar antes de trocar a pasta."
PASTA_MOVIDA = "Cópias movidas para {pasta}."
PASTA_ERRO = {
    "pasta_invalida": "Escolha uma pasta do computador.",
    "dentro": "Escolha uma pasta fora da pasta atual das cópias.",
    "ocupada": "A pasta escolhida já tem cópias do ForestMap. Escolha uma pasta vazia.",
    "espaco": "Falta espaço na pasta escolhida. As cópias continuam onde estavam.",
    "conferencia": "Um arquivo não foi copiado direito. Nada mudou: as cópias continuam onde estavam.",
}

# ---- 0.1.15 I4: atalhos no QGIS ----------------------------------------------------
ENVIAR_AO_FORESTMAP = "Enviar ao ForestMap"
PREPARADO = "\"{camada}\" está pronta na aba Enviar. Confira e toque em Enviar."
PREPARADO_SEM_MUDANCA = "\"{camada}\" não tem mudanças para enviar a este projeto."
SOLTE_AQUI = "Solte para preparar o envio a este projeto"

# ---- 0.1.15 I3: filtros e ordem ----------------------------------------------------
FILTRO_ROTULOS = (("todos", "Todos"), ("abertos", "Abertos"), ("mudancas", "Com mudanças"), ("mapas", "Com mapas"))
FILTRO_COM_NUMERO = "{rotulo} {n}"
ORDEM_ROTULOS = (("recentes", "Mais recentes"), ("nome", "Nome (A-Z)"))
ORDEM_DICA = "Ordem da lista"
FILTRO_SEM_RESULTADO = "Nenhum projeto neste filtro."
FILTRO_VER_TODOS = "Ver todos"

# 0.1.14: o aparelho só aparece quando o servidor o manda (nada de "· —").
CARTAO_ATUALIZADO = "Atualizado {quando}"
CARTAO_COM_APARELHO = "{texto} · {aparelho}"
CARTAO_SEM_DATA = "Data indisponível"
CARTAO_MUDOU = "mudou"
CARTAO_ABERTO = "✓ Aberto no QGIS"
BOTAO_ABRIR = "Abrir no QGIS"
BOTAO_ATUALIZAR = "Atualizar"
# 0.1.11 F3: recarrega a lista de projetos (ao lado da busca).
BOTAO_RECARREGAR = "Recarregar"
SEM_PROJETO_TITULO = "Sem projeto"
SEM_PROJETO_SUB = "Itens soltos, fora de projeto"
HOJE = "hoje {hora}"
ONTEM = "ontem {hora}"

CONTAGENS = (
    ("pontos", "ponto", "pontos"),
    ("linhas", "linha", "linhas"),
    ("trilhas", "caminho", "caminhos"),
    ("areas", "área", "áreas"),
    ("parcelas", "parcela", "parcelas"),
    ("arvores", "árvore", "árvores"),
)

GRUPO_CAMADAS = "ForestMap — {projeto}"
SO_LEITURA = "🔒 só leitura"

ATUALIZAR_COM_PENDENCIA = ("A camada \"{camada}\" tem mudanças ainda não enviadas. "
                           "Envie antes de atualizar, ou elas ficam só no QGIS.")
ATUALIZAR_MESMO_ASSIM = "Atualizar mesmo assim?"

# ---- Enviar ao celular -------------------------------------------------------
ENVIAR_CAMADAS_ABERTAS = "CAMADAS ABERTAS NO QGIS"
# 0.1.11 F5: o botão da aba Enviar (antes "Atualizar") e a contagem ao lado da camada.
BOTAO_CONFERIR_DE_NOVO = "Conferir de novo"
CAMADA_COM_CONTAGEM = "{nome} · {contagem}"
CONTAGEM_POR_GEOMETRIA = {"ponto": ("ponto", "pontos"), "linha": ("linha", "linhas"),
                          "area": ("área", "áreas")}
CONTAGEM_SEM_GEOMETRIA = ("item", "itens")
SIT_NAO_ENVIADO = "Ainda não enviado · {resumo}"
SIT_ENVIADO = "✓ Enviado · na sua conta · {hora}"
SIT_ALTERADA = "Alterada depois do envio · {resumo}"
SIT_EVIDENCIA = "Evidência de campo · não é enviada"
SIT_SEM_MUDANCA = "Sem mudanças"
SIT_SEM_IDENTIDADE = "Sem a coluna fm_id · só vai como camada nova"
SIT_RECUSADA = "Não pode ser enviada: {motivo}"
SIT_AGUARDANDO = "Não enviado · tentar de novo"
# 0.1.13 E2: todas as camadas abertas são de outro projeto (nada a mostrar).
NADA_PARA_ESTE_PROJETO = "Nenhuma camada para enviar a este projeto."
VAI_PARA = "VAI PARA"
DESTINO_SEM_PROJETO = "Sem projeto"
DESTINO_NOVO = "Projeto novo…"
DESTINO_NOVO_NOME = "Nome do projeto novo:"
RESUMO_TITULO = "Resumo do envio"
BOTAO_ENVIAR_UMA = "Enviar mudanças de 1 camada"
BOTAO_ENVIAR_VARIAS = "Enviar mudanças de {n} camadas"
BOTAO_NADA_PARA_ENVIAR = "Nada para enviar"
NOTA_LIXEIRA = ("Apagadas vão para a lixeira do app (30 dias). Nada é substituído "
                "sem guardar a versão anterior.")
CONFIRMAR_ENVIO = "Enviar agora?\n\n{resumo}"
ENVIO_OK = "Enviado. As mudanças já estão na sua conta e aparecem no celular quando ele sincronizar."
ENVIO_FALHOU_REDE = ("Sem conexão com o ForestMap. As mudanças ficam guardadas como "
                     "\"não enviado\" e vão com o mesmo código na próxima tentativa.")
FEICOES_RECUSADAS_UMA = "1 feição não vai no envio:"
FEICOES_RECUSADAS_VARIAS = "{n} feições não vão no envio:"

NOVAS = ("nova", "novas")
ALTERADAS = ("alterada", "alteradas")
APAGADAS = ("apagada", "apagadas")
NADA_A_ENVIAR = "nada a enviar"

# ---- 0.1.11 Mapas (textos do plano; equipe-copy revisa no relatório) ---------
GRUPO_MAPAS = "Mapas"
MAPAS_PLURAL = ("mapa", "mapas")
MAPAS_NO_CARTAO = "{n} {palavra} · {tamanho}"
MAPA_BAIXANDO = "Baixando mapa {i} de {n} ({tamanho})…"
MAPA_SEM_NUVEM = ("Este mapa ainda não está na nuvem. Abra o ForestMap no celular com internet "
                  "para enviá-lo.")
MAPA_SEM_NUVEM_LINHA = "{nome}: {aviso}"
MAPA_FALTA_ESPACO = "Falta espaço no computador para este mapa (precisa de {tamanho})."
MAPA_GRANDE_DEMAIS = "Arquivo com mais de 4 GB: não dá para enviar."
MAPA_SERA_GEOTIFF = "Será enviado como GeoTIFF."
MAPA_IMAGEM = "Imagem · {tamanho}"
MAPA_IMAGEM_SO = "Imagem"
# ---- 0.1.19 imagem online, cores da tela e relevo -------------------------------
IMAGEM_CERCA_DE = "cerca de {tamanho}"
IMAGEM_LINHA = "Imagem · {tamanho}"
IMAGEM_ONLINE_LINHA = "Imagem online · {tamanho}"
RELEVO_LINHA = "Relevo · {tamanho}"
IMAGEM_CORES_DA_TELA = "Vai com as cores da tela."
IMAGEM_AREA = "Área"
IMAGEM_TELA_ATUAL = "Tela atual"
IMAGEM_INTEIRA = "Imagem inteira"
IMAGEM_DETALHE = "Detalhe"
IMAGEM_METROS = "m por pixel"
IMAGEM_VAI_COM = "Vai com {x} m por pixel."
IMAGEM_MAIS_FINO = "O mais fino que cabe nesta área é {x} m por pixel."
IMAGEM_FORA_DA_TELA = "Esta imagem não aparece na tela. Mova o mapa até ela."
IMAGEM_EXPORTE = "Para enviar esta imagem, exporte como GeoTIFF."
IMAGEM_FUNDO = "Mapa de fundo do mundo todo não vai para o celular."
IMAGEM_DE_OUTRO_PROJETO = "Esta imagem está no grupo de outro projeto do ForestMap."
IMAGEM_VEIO_DO_APP = "Este mapa já está no celular."
IMAGEM_PROJETO_NOVO = "Este projeto ainda não existe na conta. Envie uma camada junto para criar."
IMAGEM_PREPARANDO = "Preparando {nome}…"
IMAGEM_CANCELADA = "Envio da imagem {nome} cancelado."
IMAGEM_LINK_VENCIDO = ("O link desta imagem venceu. Abra a imagem de novo no painel do Earth Engine "
                       "e envie.")
IMAGEM_FALTOU_PEDACO = ("A imagem {nome} não foi enviada: uma parte dela não carregou. Tente de novo em "
                        "alguns minutos.")
RELEVO_COMO = "Enviar como"
RELEVO_OPCAO = "Relevo (altitude)"
RELEVO_OPCAO_IMAGEM = "Imagem (cores)"
RELEVO_ESCOLHA = "Escolha: relevo ou imagem."
RELEVO_DECLIVIDADE = "Envie o MDE: o celular calcula a declividade."
RELEVO_NAO_PARECE = "Os valores não parecem altitude em metros."
RELEVO_ATUALIZE_O_APP = "Atualize o ForestMap do celular para receber o relevo."
RELEVO_ABRA_O_APP = "Abra o ForestMap no celular, com internet, e tente de novo."
RELEVO_ONLINE = "Para ter a altitude no celular, exporte o MDE como GeoTIFF."
MAPA_ENVIANDO = "Enviando {nome} ({tamanho})…"
MAPA_ENVIADO = "✓ Enviado · na sua conta · {hora}"
MAPA_ENVIO_OK = "Imagem enviada. Ela aparece no projeto do celular quando ele sincronizar."
MAPA_FALHOU = "Não deu para baixar o mapa {nome}. Toque em Atualizar para tentar de novo."
MAPA_ENVIO_FALHOU = "A imagem {nome} não foi enviada. Toque em Enviar para tentar de novo."
MAPA_TIPO_INESPERADO = "O mapa {nome} não foi aberto: o arquivo não é do tipo esperado."
MAPA_SEM_SISTEMA = ("O mapa {nome} abriu sem sistema de coordenadas. Defina o sistema nas propriedades "
                    "da camada.")
MAPA_ENVIO_SEM_SISTEMA = "Defina o sistema de coordenadas da camada antes de enviar."
MAPA_NAO_ABRIU = "O mapa {nome} foi baixado, mas o QGIS não conseguiu abri-lo."
IMAGENS_PLURAL = ("imagem", "imagens")
# respostas 403 da nuvem de arquivos ao enviar uma imagem (não é a tela C)
NUVEM_RECUSOU = {
    "cota": "O espaço da nuvem do seu plano acabou: a imagem não foi enviada.",
    "teste": "O teste grátis não inclui guardar imagens na nuvem.",
    "sem_assinatura": "Guardar imagens na nuvem precisa da assinatura ativa.",
    "fora_do_prazo": "Guardar imagens na nuvem precisa da assinatura ativa.",
}

# ---- Erros do servidor -------------------------------------------------------
ERRO_REDE = "Sem conexão com o ForestMap. Confira a internet e tente de novo."
ERRO_ATUALIZAR_PLUGIN = ("Esta versão do plugin ficou velha. Atualize em "
                         "Complementos › Gerenciar e instalar complementos.")
ERRO_LIMITE = "Muitos pedidos seguidos. Espere um minuto e tente de novo."
ERRO_SESSAO = "A conexão deste computador expirou. Conecte de novo."
ERRO_GRANDE = "O envio ficou grande demais; ele foi dividido em partes menores."
ERRO_ARQUIVO_EM_USO = ("O arquivo do projeto ainda está em uso no QGIS. Espere alguns segundos e "
                       "toque em Atualizar de novo.")
ERRO_SERVIDOR = "O ForestMap não respondeu como esperado ({codigo}). Tente mais tarde."
ERRO_FILA_CHEIA = ("Há envios esperando o celular aplicar; abra o app no celular e tente de novo.")
AVISO_ESTILO_UMA = ("A simbologia de {camadas} foi ignorada por segurança; a camada abriu com o "
                    "estilo padrão.")
AVISO_ESTILO_VARIAS = ("A simbologia de {camadas} foi ignorada por segurança; as camadas abriram com o "
                       "estilo padrão.")

# ---- Recusas do núcleo (F09, F11, F12, H) ----------------------------------
RECUSA_PROTEGIDA = "caminhos gravados e inventário chegam só para leitura"
RECUSA_TIPO_CAMADA = ("o tipo de geometria mudou ({antes} → {agora}); "
                      "envie como camada nova")
RECUSA_SRC = "as coordenadas não estão em SIRGAS 2000 (EPSG:4674)"
RECUSA_GEOM = "feição {fid}: {motivo}"
RECUSA_TIPO_FEICAO = "tipo {tipo} numa camada de {camada}"
GEOM_VAZIA = "geometria vazia"
GEOM_INVALIDA = "geometria inválida"
AVISO_ID_REPETIDO = "feição {fid} é cópia de outra (id repetido): vai como nova"
AVISO_ID_DESCONHECIDO = "feição {fid} tem um id de fora desta camada: vai como nova"

# ---- Sobre / demonstração --------------------------------------------------
SOBRE_TITULO = "Sobre o ForestMap"
SOBRE_TEXTO = ("ForestMap para o QGIS, versão {versao}.\n\n"
               "Abre no QGIS os projetos do app ForestMap (pontos, linhas, áreas, caminhos, "
               "parcelas e árvores do inventário) e manda de volta só as mudanças das camadas "
               "editáveis. Caminhos e inventário chegam só para leitura.\n\n"
               "Os mapas do projeto (GeoPDF, GeoTIFF, satélite e relevo) abrem no QGIS só para "
               "leitura. As imagens abertas no QGIS também vão ao celular, de arquivo ou online, "
               "e o relevo vai com a altitude. Só o mapa de fundo do mundo todo não vai.\n\n"
               "Faz parte do plano Profissional do ForestMap, também durante o teste grátis do "
               "Profissional.\n\n"
               "Nenhuma senha é digitada no QGIS: a chave de acesso fica no cofre do próprio "
               "sistema (Windows, macOS ou Linux). O plugin só fala com o serviço do ForestMap "
               "(forestmapgeo.com.br e o armazenamento de arquivos dele), e só depois que você "
               "conecta. A imagem online que você manda é baixada do próprio endereço dela.\n\n"
               "Copyright (C) 2026 Dante Noronha de Mello Franco.\n"
               "Licença GPL versão 2 ou posterior.")
DEMO_LIGADO = "Modo demonstração LIGADO (servidor falso, dados fictícios)."
DEMO_DESLIGADO = "Modo demonstração desligado."
DEMO_ALTERNAR = "O modo demonstração vai ligar/desligar quando esta janela fechar."
DEMO_FAIXA = "DEMONSTRAÇÃO · dados fictícios · nada sai deste computador"
DEMO_ESTADO = "Estado da conta (demonstração):"
DEMO_SIMULAR_CELULAR = "Simular celular sincronizando"
DEMO_NAVEGADOR = ("Demonstração: aqui o navegador abriria o site do ForestMap para a "
                  "pessoa tocar em \"Liberar\".")
DEMO_CELULAR_SINCRONIZOU = ("Demonstração: o celular sincronizou (lotes aplicados, 1 ponto novo "
                            "na Fazenda Exemplo).")


def aviso_estilo_ignorado(nomes):
    """S1: um aviso só, em linguagem simples, com o nome das camadas (sem repetir)."""
    unicos = []
    for n in nomes:
        if n not in unicos:
            unicos.append(n)
    if not unicos:
        return ""
    modelo = AVISO_ESTILO_UMA if len(unicos) == 1 else AVISO_ESTILO_VARIAS
    return modelo.format(camadas=", ".join(unicos))


def botao_enviar(n, tem_mudancas=True):
    """P1d: singular e plural de verdade (nada de "camada(s)").
    P3a G3: nenhuma camada marcada, ou nenhuma mudança nelas = "Nada para enviar"."""
    if n < 1 or not tem_mudancas:
        return BOTAO_NADA_PARA_ENVIAR
    return BOTAO_ENVIAR_UMA if n == 1 else BOTAO_ENVIAR_VARIAS.format(n=n)


def feicoes_recusadas(n):
    return FEICOES_RECUSADAS_UMA if n == 1 else FEICOES_RECUSADAS_VARIAS.format(n=n)
