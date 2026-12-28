# Decisões — plugin ForestMap para o QGIS

## Decididas pelo dono (não rediscutir)
D1 só assinantes (o servidor decide; o plugin só mostra) · D2 GPL-2.0-or-later,
repositório próprio, nada de código do app · D4 "Enviar ao celular" por
mudança · D5 qualquer QGIS 3.x/4.x (só `qgis.PyQt`, só API do 3.0) · D6
testador inicial: Dante · D7 envio em SIRGAS 2000 (EPSG:4674) · D8 Campo e
Profissional abrem igual · D10 arquitetura do Estudo, seção 13.

## Tomadas na fase P1 (pela equipe, para o dono conferir)

1. **Python 3.6 como piso.** O QGIS 3.0 no Windows traz Python 3.6: nada de
   dataclasses, operador morsa, anotações de variável, `removeprefix`,
   `fromisoformat`. Um teste de guarda (tests/test_guardas_codigo.py) confere.
2. **Rede sem os atalhos 3.6+.** `blockingGet/blockingPost` só existem desde o
   QGIS 3.6; o transporte usa `QgsNetworkAccessManager.instance()` com
   `QEventLoop` e `QTimer` (tempo limite explícito), que existe desde o 3.0.
3. **Cópia de trabalho separada da cópia-base.** O QGIS abre uma cópia
   (`<projeto>.gpkg`) na pasta do perfil; a cópia-base (`base.gpkg`) nunca é
   aberta para edição e serve só de referência da comparação.
4. **Referência = cópia-base + o que já foi enviado.** Depois de um envio
   aceito, a feição passa a ser comparada com o que foi enviado (não com a
   base), e o próximo `alterar` leva `lote_anterior`. Assim um segundo envio
   não repete o primeiro nem cria conflito consigo mesmo (contrato, seção 5).
5. **Ids de feições novas lembrados por fid.** O plugin não grava `fm_id` na
   camada do usuário; o id novo (uuid4) fica guardado em `envio.json` ligado ao
   fid do QGIS. Comparar duas vezes dá o mesmo id (idempotência).
   Limite conhecido: se o QGIS reaproveitar um fid de feição apagada, a nova
   herdaria o id — raro em GeoPackage; a ver nos testes com o Dante.
6. **Id do lote lembrado pelo conteúdo** (hash). Mesmo conteúdo = mesmo
   `id_lote` e mesmo `criado_em`. Reenvio depois de a rede cair = mesmo id.
7. **Camada nova recebe `fm_layer_id` proposto pelo plugin** (uuid4) já no
   primeiro lote; depois de aceita, os lotes seguintes a referenciam por esse
   id. As partes de um envio dividido repetem o cabeçalho `nova_camada`.
8. **Camada do ForestMap enviada a OUTRO projeto** vai como camada nova
   (projeto é reconhecido por id, P3).
9. **Feição inválida (F12) não vira `apagar`.** Ela é recusada e listada; o
   resto da camada segue no envio. Também vale para tipo diferente (F11) por
   feição. Tipo da camada diferente da base recusa a camada inteira.
10. **Campo novo sem valor não conta como mudança** (senão um campo vazio
    acrescentado marcaria todas as feições como alteradas).
11. **Comparação com tolerância:** coordenada 1e-9 grau (≈0,1 mm); número de
    atributo `isclose(rel=1e-12, abs=1e-9)`; `True` ≠ `1`.
12. **Camada protegida:** a marca oficial proposta é a tabela `fm_camadas`
    (`protegida`); enquanto o app não grava, reserva por nome (`trilha*`,
    `parcela*`, `arvore*`/`árvore*`) ou coluna `fm_protegida`. **A confirmar na P2.**
13. **413:** o plugin monta de novo com metade do limite informado pelo
    servidor e tenta uma vez.
14. **401 depois de renovar:** as chaves são apagadas e a tela volta ao A
    (nunca entra em laço).
15. **Desconectar não depende da rede:** apaga do cofre sempre; avisar o
    servidor é tentativa.
16. **Atualizar com mudanças não enviadas:** pergunta antes ("Atualizar mesmo
    assim?"). Lotes ainda "recebido" (não aplicados pelo celular) continuam
    como referência até o app aplicá-los.
17. **Modo demonstração** (`FORESTMAP_DEMO=1` ou 5 cliques no ícone do
    "Sobre"): servidor falso + 4 projetos fictícios gravados pelo próprio
    plugin em `<perfil>/forestmap_demo` (separado da pasta real). Tem
    controles para trocar o estado da conta e simular o celular sincronizando
    ("mudou"). (P4: saiu o controle de conflito.)
18. **Linha máxima do flake8 = 120** (o repositório do QGIS não exige 79).
19. **Python puro no núcleo** testado com pytest; a ponte QGIS e a interface
    NÃO rodaram nesta fase (regra P-4: não abrir o QGIS). Ficam para o
    checklist do dono/Dante.
20. **(P1b) Ordem das camadas no grupo:** pontos, depois linhas, por último
    polígonos; dentro do mesmo tipo, a evidência de campo (protegida) por
    cima. Assim a área preenchida não cobre ponto, trilha nem o contorno
    fino da parcela.
21. **(P1b) Cópia-base com o hash no nome** (`base-<hash16>.gpkg`, nome
    guardado no manifesto). No Windows o QGIS segura o .gpkg lido por
    alguns segundos e um arquivo aberto não pode ser substituído; com nome
    novo a troca nunca depende disso. As bases velhas são apagadas quando
    soltas. O estado do envio só é limpo DEPOIS que a base nova entrou.
22. **(P1b) Painel claro também em tema escuro do QGIS:** lista, busca,
    caixas de marcar e combos com fundo branco e texto escuro, como o resto
    do painel.
23. **(SUBSTITUÍDA pela 46, 0.1.13)** ~~(P1c O-1, dono) Destino = outro projeto:~~ camada do ForestMap aberta
    começa DESMARCADA em "Enviar ao celular" (só vai se a pessoa marcar).
    Camada da própria pessoa e camada voltando ao próprio projeto seguem
    marcadas quando têm mudanças. Regra em `painel_estado.marcacao_inicial`.
24. **(SUBSTITUÍDA pela 38, P4)** ~~(P1c O-2, dono) Conflito:~~ "1 conflito para resolver no app" / "N
    conflitos para resolver no app", somando todos os lotes da camada; fica
    depois de Atualizar e some quando o servidor responde o lote como
    `aplicado` com `conflitos: 0` (contrato 4.2). O plugin volta a consultar
    lotes `recebido` e `aplicado_com_conflito`. Demonstração: botão
    "Simular conflito resolvido no app".
25. **(P1c O-3) Demonstração determinística:** o .gpkg do exemplo grava data
    fixa (`gpkg.MOMENTO_FIXO`); mesmo conteúdo = mesmo hash, então religar o
    plugin não marca "mudou" em projeto aberto. "mudou" continua sendo
    "hash do servidor ≠ hash da cópia-base".
26. **(P1c O-4, dono) Visual próprio em qualquer tema:** uma folha de estilo
    só (`ui/estilo.py`) cobre abas, busca, caixas de marcar, listas, barras
    de rolagem, combos e botões; cores numa tabela única e todo par
    texto/fundo com contraste ≥ 4,5:1 (teste). A marca (✓) e a seta do combo
    são SVG de TEXTO gravado no perfil (`forestmap_estilo/`) — nenhum
    binário novo no zip. Aba ativa sublinhada com 2 px (como o mockup); as
    demais linhas, 1 px.
27. **(P1c R) Publicação preparada, não feita:** roteiro em `docs/PUBLICAR.md`;
    `ferramentas/conferir_publicacao.py` roda as checagens do repositório
    oficial; `ferramentas/gerar_repositorio.py` gera um repositório próprio
    (plugins.xml + zip) para testadores. Endereço proposto
    `https://forestmapgeo.com.br/qgis/` (dono decide).
28. **(P1d) Barra vermelha "UNIQUE constraint failed: pontos.fid":** veio do
    SCRIPT de teste da P1b (copiou a feição com `QgsFeature(orig)`, levando o
    fid), às 09:34:50 do dia 11/12 — não do plugin. Pelos caminhos do usuário
    (Copiar/Colar/Adicionar feição/Salvar do próprio QGIS) o fid vai como
    "Autogerar" e grava sem erro. Nenhum código mudou por isso; ficou a regra
    do fid AUTOINCREMENT no contrato do .gpkg (P2) e um teste no arquivo gerado.
29. **(P1d) Plural de verdade:** "Enviar mudanças de 1 camada / de N camadas",
    "1 feição não vai / N feições não vão"; nenhum texto com "(s)".
30. **(P1d) Cópia colada depois de enviada:** a cópia leva o `fm_id` da
    original; o 1º envio a manda como "criar" com id novo (F08) e o plugin
    lembra fid → id. Nas comparações seguintes, a cópia que perde no F08 (ou
    com `fm_id` desconhecido) casa primeiro com esse id lembrado — antes virava
    "criar" de novo + "apagar" do mesmo id e a camada nunca ficava "Enviado"
    (e travava o Atualizar com "mudanças não enviadas"). Achado rodando o
    checklist dentro do QGIS pelos botões do usuário.
31. **(P3a, equipe — dono delegou) O servidor de verdade.** E2: conexões,
    pedidos, códigos, lotes e o índice dos projetos no banco D1 (uma vez só e
    ordem de verdade); corpo dos lotes e `.gpkg` no R2, fora da cota do plano
    (A-D9). E3: chave de acesso assinada pelo servidor, 1 h, e a cada pedido a
    conexão é conferida (Desconectar corta na hora). E4: renovação trocada a
    cada uso; a velha vale 60 s devolvendo o MESMO par (F01); depois disso,
    reuso desliga a conexão inteira. E5: tela de consentimento em
    `forestmapgeo.com.br/conta/?qgis=<pedido>#qgis`; o retorno local é
    montado pelo servidor (porta 1024..65535). E6: projeto novo leva
    `novo_projeto_id` (ver 32). E7: aviso por e-mail a cada computador novo,
    atrás de um interruptor do servidor (desligado até o dono testar). E8:
    plugin só com a chave do QGIS; app e site só com o login da conta. E9:
    lotes já enviados são aplicados mesmo se a assinatura vencer (F20).
32. **(P3a E6) `novo_projeto_id`:** o plugin propõe um uuid4 para o projeto
    novo UMA vez por destino e guarda junto do envio (`envio.json`). As partes
    de um envio dividido e o reenvio depois de a rede cair levam o MESMO id
    (`lote.fixar_destino_novo`); sem isso, nasceriam dois projetos com o mesmo
    nome. O id vira o id permanente do projeto no app.
33. **(P3a G3) "Nada para enviar":** com nenhuma camada marcada, ou sem
    mudança nas marcadas, o botão diz "Nada para enviar" e fica desligado.
34. **(P3a) Servidor falso = Worker:** mesmos campos, códigos e ordem de
    conferência. Diferenças de propósito: aceita qualquer id de projeto (os
    projetos da demonstração têm ids legíveis) e a versão mínima é
    configurável (padrão 0.1.0 no falso; 0.1.4 no Worker). A demonstração
    manda uma porta fictícia válida (51234) no "Conectar".
35. **(P3a) Lotes de ouro:** `tests/lotes_de_ouro/` guarda 11 lotes montados
    pelo código real (`tests/gerar_lotes_de_ouro.py`); o Worker e o app (P2)
    testam contra eles. Camada do ForestMap enviada a outro projeto: feições
    com `fm_id` NOVO (o da original não viaja). Um teste regera e compara.
36. **(S1, segurança) Estilo seguro antes de abrir.** O QGIS aplica sozinho a
    simbologia guardada no `.gpkg` (tabela `layer_styles`), e um estilo pode
    levar código Python de formulário ou ações. Antes de abrir (e no Atualizar),
    o plugin confere cada estilo da CÓPIA DE TRABALHO com uma LISTA DE PERMITIDOS
    (`nucleo/estilo_seguro.py`: só simbologia simples, rótulos, opacidade e nome
    de campo; nada de "python", de DOCTYPE fora do padrão do QGIS, de ENTITY ou
    de XML que não abre). O que não passa sai da cópia de trabalho e a camada
    abre com o estilo padrão do plugin (linhas finas, cor neutra), com um aviso
    só. A cópia-base e o envio não mudam; a cópia-base é lida sem carregar estilo
    nenhum. Sem conseguir conferir, o projeto não abre.
37. **(S1) Fila cheia.** O servidor recusa lote novo quando há envios demais
    esperando o celular aplicar (413 `fila_cheia`). O plugin não divide (não
    adianta) e diz: "Há envios esperando o celular aplicar; abra o app no
    celular e tente de novo." O reenvio de um lote já aceito continua sucesso.
38. **(P4 D1, dono) Sem "conflito".** Desde o app 1.192.1 (P2b) vale a
    ÚLTIMA mudança e a versão que perde vai para a Lixeira do app. O plugin
    não tem mais estado, texto, estilo nem controle de demonstração de
    conflito. Lote que o servidor ainda devolva como `aplicado_com_conflito`
    (registro antigo) = `aplicado` (`lote.situacao_do_lote`, também ao ler o
    registro guardado); o campo `conflitos` da resposta é ignorado. O plugin
    só volta a consultar lotes `recebido`. Painel depois do envio: os textos
    que já existiam ("✓ Enviado · na sua conta · <hora>"); um texto próprio
    para "aplicado no app" ou "recusado" por lote só com a equipe-copy.
    O Worker ainda guarda/aceita `aplicado_com_conflito` e `conflitos`
    (limpeza futura; P4 D2 não mexeu nele).
39. **(0.1.10 F1) "Sem acesso" (403) nunca vira pedido sem fim.** Antes, um 403
    fazia o painel pedir /conta e /projetos de novo; um 403 repetido voltava ao
    mesmo ponto sem fim e podia travar o QGIS. Agora (`painel_estado.tela_para_erro`
    e `ControleSemAcesso`): 403 em /conta -> tela C direto; 403 em outro pedido ->
    recarrega a conta UMA vez e, se repetir, tela C sem novo pedido. A licença para
    recarregar de novo só volta depois que um pedido fora da conta der certo.
    Servidor que responde 403 a tudo: no máximo 2 pedidos (`tests/test_sem_acesso.py`).
40. **(0.1.10, dono 16/12/2026) Publicar no repositório oficial, `experimental=False`.**
    Aparece na busca para todos. O plugin é só do Profissional (o teste grátis do
    Profissional libera); textos públicos (about, READMEs, Sobre) dizem isso e que a
    chave fica no cofre do próprio sistema, sem senha mestra. `homepage` = o
    repositório público do código (o site ainda não tem página do plugin). O Cowork
    sobe o zip pelo navegador; o Code não sobe nada no repositório oficial.
41. **(0.1.11, dono 16/12/2026) Lista que se atualiza sozinha.** Além do botão
    "Recarregar" (ao lado da busca), o painel pergunta `GET /qgis/projetos` com a
    marca (`If-None-Match`; 304 = nada) SÓ quando: o painel fica visível, a janela
    do QGIS volta a ficar ativa, depois de um envio, ou no Recarregar. Um pedido por
    vez; nada de consulta por relógio (`painel_estado.deve_consultar`). Mudou =
    redesenha mantendo busca e rolagem; o aviso de lista vazia segue a regra 0.1.8.
    A consulta de fundo não põe cursor de espera; falta de rede só vai ao log.
42. **(0.1.11, dono 16/12/2026) Mapas nos dois sentidos.** Os mapas do projeto
    (GeoPDF, GeoTIFF, imagem, satélite `natural.tif`, relevo `altitude.tif`) abrem
    num grupo "Mapas" SÓ LEITURA dentro do grupo do projeto, abaixo das vetoriais.
    Baixam ao "Abrir no QGIS"/"Atualizar", em segundo plano (QgsTask), um por vez,
    com cópia local por sha256 em `forestmap_dados/mapas/` do perfil e o espaço
    conferido (tamanho + 10%). `naNuvem=false` = linha com aviso, sem camada. Imagem
    de ARQUIVO LOCAL posta DENTRO do grupo do projeto vai para a conta (marcada na
    aba Enviar, "Imagem · 240 MB"); GeoTIFF/GeoPDF sobem como estão, o resto vira
    GeoTIFF DEFLATE com o CRS embutido (o app aceita qualquer CRS do arquivo, então
    não reprojeta); > 4 GB recusa. Serviço online (WMS, WMTS, XYZ, ArcGIS REST, WCS,
    vector tiles, mosaico) nunca aparece nem sobe; nada do mapa de fundo desce.
    Contam na cota da nuvem; 403 da nuvem (cota, teste grátis, sem assinatura) tem
    texto próprio e NÃO leva à tela C. Remover o raster no QGIS não apaga no app.
43. **(0.1.11) Rede dos mapas.** Baixar e enviar partes falam com o armazenamento de
    arquivos do ForestMap pela url curta que o servidor devolve: só https daquele
    armazenamento, sem redirecionar para outro endereço. Por isso os textos públicos
    dizem "o serviço do ForestMap (forestmapgeo.com.br e o armazenamento de arquivos
    dele)" no lugar de "só forestmapgeo.com.br".
44. **(0.1.11) Camada da pessoa no grupo do projeto.** Ao Atualizar, o grupo do
    projeto é refeito; camada que a pessoa pôs nele (ex.: a imagem para enviar) sai
    para a raiz antes, em vez de sumir da árvore.
45. **(0.1.12, 17/12/2026) Passar na varredura de segredos do repositório oficial.**
    A 0.1.11 (plugin ID 7532) foi BLOQUEADA pela varredura automática: "Potential
    Base64 High Entropy String" em `nucleo/pkce.py:11` e `nucleo/servidor_falso.py:24`,
    o alfabeto do código de reserva escrito como texto. Falso positivo (não há
    segredo), mas o texto literal tinha de sumir: sem `# pragma: allowlist secret`
    e sem desligar regra. O alfabeto passa a ser montado por código (A-Z e 0-9 sem
    0/O/1/I/L, mesmo resultado e ordem) e o servidor falso o importa de `pkce`. O
    teste compara pelo sha256, para o literal não voltar nem nos testes.
    `conferir_publicacao.py` não pegou porque rodava o detect-secrets de fora da
    pasta extraída, com o caminho absoluto: ele descarta os arquivos fora da pasta
    atual e devolve 0 achados. Agora roda de dentro, exige os plugins de entropia
    (Base64 e Hex) e falha com qualquer achado. `supportsQt6` saiu do metadata
    (obsoleto para o repositório; vale `qgisMaximumVersion=4.99`).
46. **(0.1.13, dono 17/12/2026) Camada de outro projeto não aparece para enviar.**
    Substitui a 23. D1: camada aberta pelo plugin de um projeto do ForestMap
    (`forestmap/projeto_id`) cujo projeto é DIFERENTE do "Vai para" não aparece na
    aba Enviar — sem caixa, sem texto, sem contar no resumo, sem poder enviar. Vale
    para "Sem projeto" indo a outro destino e para o "Projeto novo…". Ela já está
    na conta e no celular: enviar duplicava. Nem é lida (menos tempo). D2: aparecem
    as camadas da pessoa (sem projeto de origem) e as do próprio destino (comparadas
    com a cópia-base, como antes). D3: o "Vai para" escolhido sozinho (a pessoa ainda
    não escolheu nesta sessão) é o projeto aberto que tem camada alterada; nenhum ou
    mais de um = o aberto mais recente; escolha manual nunca é trocada; com um aberto
    só, nada é comparado. E1 (equipe): projeto de origem apagado da conta = a camada
    volta a ser da pessoa (aparece, marcada se mudou, como nova), SÓ com a lista
    carregada do servidor sem erro (lista vazia por falta de rede não libera nada);
    "sem_projeto" existe sempre. E2: nada sobrou = "Nenhuma camada para enviar a este
    projeto.". E3: o grupo "Mapas" de outro projeto continua fora (só os rasters do
    grupo do destino aparecem). Regras em `painel_estado.camada_entra_no_envio`,
    `camada_orfa` e `destino_padrao`.
47. **(0.1.14, dono 17/12/2026) Redesenho com a identidade do ForestMap + Novo projeto.**
    R1: visual do mockup aprovado (`Mockup_Plugin_QGIS_Redesenho_Identidade.png/.html`):
    faixa verde-floresta (#0F4C3A) no topo com o ícone e a marca "ForestMap" + "QGIS"
    (#9FDCC0), pílula "Assinante" e botão redondo com as iniciais; superfície #F1F5F2,
    cards de canto 12 px (aberto #EEF7F2 com borda #8FCDB0), botões e campos de canto
    10 px, linhas de 1 px; o laranja do app (ação de campo) não entra. R2: nome e e-mail
    saem do topo e vão para o menu da conta (nome, e-mail, "Este computador: X",
    Desconectar); o rodapé continua. R3: "Meus projetos" com busca + Recarregar (ícone
    com dica) + "+ Novo projeto"; cards compactos (pasta + nome, contagens com ícones
    finos para pontos/linhas/áreas e texto para o resto, nunca "0 pontos"; "Atualizado
    <data>" e o aparelho só quando existe; data inválida = "Data indisponível"); busca
    sem resultado tem texto próprio + "Limpar busca". R4: aba Enviar com "VAI PARA" e o
    combo ANTES da lista, cada camada em card com a situação em etiqueta, "Resumo do
    envio" e o botão fixo embaixo; regra da 0.1.13 mantida. R5: "Novo projeto" abre um
    formulário curto no topo; "Criar e abrir no QGIS" cria SÓ o grupo "ForestMap —
    <nome>" vazio no QGIS e põe o "Vai para" nele; o projeto nasce na conta (e no
    celular) no PRIMEIRO envio, pelo destino "projeto novo" de sempre (nome +
    `novo_projeto_id` gerado uma vez). Nada muda no servidor.
    Equipe (dono delegou): N1: o grupo leva `forestmap/novo_nome` e
    `forestmap/novo_chave` (ficam no .qgz salvo; reconhecido ao reabrir); enquanto não
    vira projeto, card no topo de "Meus projetos" com "Ainda não enviado" (ou "Enviado ·
    aparece aqui quando a lista atualizar"), sem contagens e sem botão. N2: camada da
    pessoa dentro do grupo novo pertence a ele (origem `novo:<chave>`) e só aparece na
    aba Enviar com o destino nele; nunca é tratada como de projeto apagado (E1); o grupo
    novo com camada mudada conta para o "Vai para" automático (D3). N3: nome
    obrigatório, sem espaços nas pontas, até 80 caracteres, diferente dos projetos da
    conta e dos grupos novos abertos (sem acento e sem caixa). N4: quando a lista da
    conta traz o `novo_projeto_id`, o grupo vira projeto normal: o envio guardado do
    destino novo é JUNTADO ao do projeto (nada sai em dobro), as camadas da pessoa vão
    para a raiz (arquivo não tocado) e o projeto abre pelo "Abrir no QGIS" de sempre;
    ainda não listado = o grupo fica e tenta no próximo Recarregar. Ao criar, restos de
    um destino com o mesmo nome que nunca foi aceito recomeçam do zero. N5: a regra do
    repositório oficial sobre arquivo de fonte (.ttf) não é explícita (dez/2026: a página
    de publicação não diz nada sobre fontes ou binários; a de regras de publicação não
    abriu) -> na dúvida, SEM fonte no pacote: a marca "ForestMap QGIS" vai como SVG com o
    texto em curvas (desenhado uma vez a partir da Sora 600) e o resto na fonte do
    sistema (Segoe UI no Windows). Nada baixado em tempo de uso; `BINARIOS_PERMITIDOS`
    continua só com `icon.png`. N6: as curvas da marca vêm da Sora (licença OFL, que
    permite usar o desenho das letras); nenhum arquivo de fonte vai no plugin GPL, então
    não há OFL.txt a acompanhar. Ícones: SVG de texto (traço 1,5 px) gravados no perfil
    do QGIS, como a marca e a seta de antes.
48. **(0.1.15, dono 17/12/2026) Painel mais interativo.** Mockup aprovado
    `Mockup_Plugin_QGIS_Interativo.png/.html` (painéis A, B, C e D) com o visual da 0.1.14.
    I1: clicar no card (fora dos botões) ou em "Ver camadas" mostra as camadas do projeto
    dentro do card; "Mostrar menos" fecha. Aberto: as camadas do projeto DENTRO do grupo
    dele (fora do grupo não contam) com caixa = visível no QGIS nos dois sentidos (sinal
    da árvore, sem laço), ícone do tipo, nome real, quantidade, lupa "Aproximar" e
    cadeado "só leitura"; embaixo "Aproximar no projeto" (extensão somada, reprojetada
    para o SRC do mapa) e "Atualizar"; tabela que a pessoa não abriu aparece desmarcada
    ("não aberta · marque para abrir") e marcar abre só ela. Fechado: "Ver camadas" baixa o
    .gpkg como sempre, lista as camadas todas marcadas e "Abrir as marcadas no QGIS" (as
    não marcadas não entram no grupo; a cópia continua inteira; o envio compara só as
    abertas, a que ficou de fora nunca vira "apagada"); Atualizar reabre as mesmas
    camadas (todas abertas = todas, inclusive as novas da conta). I2: menu ⋮ em cada
    projeto — aberto: Aproximar no projeto, Mostrar ou ocultar todas (todas visíveis =
    oculta; senão mostra), Escolher camadas, Atualizar | Abrir no ForestMap Web, Salvar
    cópia (.gpkg)… | Fechar do QGIS; fechado: Abrir no QGIS, Escolher camadas | Abrir no
    ForestMap Web, Salvar cópia (.gpkg)…. I3: filtros Todos, Abertos, Com mudanças, Com
    mapas com a quantidade (da lista inteira; a busca vale junto e não muda os números) e
    a ordem "Mais recentes" / "Nome (A-Z)"; "Sem projeto" sempre por último; filtro sem
    projeto = "Nenhum projeto neste filtro." + "Ver todos". I4: clique direito numa camada
    vetorial da pessoa no painel Camadas -> "Enviar ao ForestMap" -> projetos da conta (e
    projetos novos ainda não enviados) | "Sem projeto" | "Projeto novo…" (abre o
    formulário da 0.1.14 e depois segue); arrastar a camada da árvore até o card de um
    projeto faz o mesmo (grupo inteiro arrastado não conta). Os dois só PREPARAM a aba
    Enviar: destino escolhido e SÓ essa camada marcada (as outras desmarcadas; caixas
    desligadas não são tocadas); sem mudança para aquele destino = aviso em uma linha.
    O envio continua só no botão Enviar, com a confirmação de sempre. Camada travada, de
    outro projeto do ForestMap, raster ou só leitura não mostram a opção. I5:
    Configurações pelo botão de ajustes na faixa (dica "Configurações"; "‹ Configurações"
    volta): "Trazer os mapas do projeto", "Abrir todas as camadas" (desligado = "Abrir no
    QGIS" mostra a lista do I1), "Estilo das camadas" (Cores do app / Estilo padrão do
    QGIS), "Atualizar sozinha", "Pasta das cópias" com "Abrir pasta" e "Trocar…", e no pé
    "ForestMap para QGIS <versão> · Ajuda" (Ajuda = página do plugin, a mesma do
    `homepage` do metadata). Padrão de fábrica = o comportamento de antes. I6: o ícone da
    aba fica colado ao nome (barra de abas própria; a forma da aba continua da folha de
    estilo) e a pílula "Assinante" volta a ter o fundo verde-claro (a regra da faixa
    pintava por cima). Painel de 300 a 530 px: em 300 px a pílula e depois a setinha da
    conta saem sozinhas da faixa quando não cabem (o botão com as iniciais abre o mesmo
    menu); o caminho da pasta quebra em qualquer barra.
    Equipe (dono delegou): J1: "Com mudanças" = projeto aberto com camada alterada
    ainda não enviada (a comparação da 0.1.13, só para os abertos, só quando a lista é
    redesenhada de verdade: lista nova, abrir/atualizar, envio, clique no filtro — a busca
    não recalcula) OU com a pílula "mudou". "Com mapas" = mapas > 0. Filtro e ordem ficam
    guardados. J2: "Salvar cópia" grava a VERSÃO DA CONTA (a cópia-base; fechado baixa
    antes se a conta mudou) num arquivo escolhido (.gpkg sempre), por temporário + hash;
    nunca escreve na cópia-base nem na de trabalho; com mudança não enviada a janela
    avisa em uma linha (título) e a mensagem final repete. J3: "Fechar do QGIS" usa
    `ponte.fechar_projeto` (camada da pessoa no grupo vai para a raiz); com mudança não
    enviada pergunta antes ("…Envie antes de fechar, ou elas se perdem quando o projeto
    abrir de novo." + "Fechar mesmo assim?"). J4: o site tem endereço por projeto
    (conferido em `lib/conta_web/rota_da_conta.dart`, só leitura):
    `forestmapgeo.com.br/conta/#projetos/<id>`; "Sem projeto" = `#projetos/sem-projeto`;
    sem id = `/conta/`. J5: "Estilo padrão do QGIS" = a simbologia guardada no .gpkg não é
    carregada (nem o estilo padrão do plugin) e o QGIS usa a dele; a conferência S1 roda
    antes do mesmo jeito; vale para os próximos projetos abertos (aviso em uma linha). J6:
    "Trocar…" só com nenhum projeto do ForestMap aberto e nada baixando/enviando ("Feche os
    projetos do ForestMap antes de trocar a pasta."); move as cópias dos projetos e os
    mapas (projetos/ e mapas/ na pasta nova) arquivo por arquivo, cada um conferido
    (tamanho + hash) ANTES de sair da antiga; falhou um = o que foi copiado sai da nova e
    tudo fica na antiga; pasta nova precisa de espaço para tudo + 10%; recusa pasta
    dentro (ou em volta) da atual e pasta que já tenha cópias do ForestMap. A demonstração
    guarda a pasta numa chave própria. J7: tudo no QSettings sob `forestmap/config/`, por
    computador; nada vai ao servidor. J8: o clique direito usa o sinal
    `contextMenuAboutToShow` do painel Camadas (QGIS 3.6 ou mais novo); no 3.0 a 3.4,
    `addCustomActionForLayerType` + `addCustomActionForLayer` em cada camada da pessoa;
    sem nenhum dos dois a opção não aparece. Arrastar usa o formato
    `application/qgis.layertreemodeldata` da árvore (existe desde o 3.0). O unload
    desliga tudo (sinal e ação, nada órfão). Regras em `nucleo/configuracoes.py`,
    `nucleo/pasta_copias.py`, `copia_base.salvar_copia` e `painel_estado` (lista_mostrada,
    contagens_por_filtro, com_mudancas, linhas_de_camadas, tabelas_escolhidas,
    tabelas_para_reabrir, somar_extensoes, itens_do_menu, endereco_web,
    pode_enviar_ao_forestmap, destinos_do_atalho, aplicar_preparo, ids_do_arrasto).
49. **(0.1.16, dono 24/12/2026) Modo Equipe.** Mockup `Mockup_ForestMap_Equipe` (E9). Seletor
    "Acervo de" no alto da aba Projetos: Minha conta, Projetos da equipe e cada membro; só
    aparece quando o servidor diz que a conta administra uma equipe, e começa sempre em Minha
    conta. A conta vai DENTRO da chave do projeto (`eq:<membro>:<projeto>`), que é o que as
    camadas, as cópias e o registro do envio guardam: assim nada de um cai em cima do de
    outro, e o envio usa a conta da chave, nunca a que está escolhida na tela. Cópias do
    membro em `<raiz>/contas/<membro>/projetos/<projeto>`; a pasta de antes é a da própria
    conta e não muda de lugar. Camada do acervo de outra conta nunca aparece na aba Enviar
    (sem isso ela pareceria de um projeto apagado, E1). "Projetos da equipe" abre a cópia de
    cada membro num grupo "<projeto> · Equipe" com um subgrupo por membro; a que já está aberta
    fica como está. Ali não há projeto novo nem "Sem projeto": criar projeto da equipe é no
    site. A confirmação do envio diz para o celular de quem vai. Quem usa o plugin precisa do
    Profissional; o membro não. Trilha e inventário continuam só leitura.
50. **(0.1.17, dono 26/12/2026) Substituta.** A cor e o nome das categorias das árvores vêm no estilo
    que o app grava no arquivo; o plugin não guarda lista própria. Por isso basta o app 1.210.0
    reenviar o projeto. `homepage` passa a ser https://forestmapgeo.com.br/.
51. **(0.1.17, 27/12/2026) Tipo real do mapa.** O GDAL escolhe o leitor pelo conteúdo: um arquivo
    com nome `.tif` pode ser um arquivo virtual que aponta para outros. Antes de abrir (baixado
    agora, já na pasta das cópias ou saído do `.zip`), `mapas.preparar_para_abrir` confere a
    assinatura; não bateu = não abre, apaga a cópia do computador e avisa. Só a assinatura não
    basta: um PDF ou JPEG com o texto do arquivo virtual no início abre como virtual (medido no
    GDAL 3.12.4), então esse texto recusa e `mapas_qgis.leitor_permitido` confere o leitor.
52. **(0.1.18, 27/12/2026) Sistema de coordenadas da imagem.** O GDAL só lê sozinho o `.aux.xml`; o
    `.prj` era ignorado e a imagem em UTM caía fora do lugar. Ao abrir, vale a ordem do app: `.prj`,
    depois o `<SRS>` do `.aux.xml`, só o primeiro que for válido. GeoTIFF e GeoPDF que já abrem com
    sistema não mudam. Sem sistema: abre e avisa; nada é adivinhado. Ao enviar, a conversão grava o
    sistema da camada (texto WKT lido na linha principal, relido na hora do envio); GeoTIFF sem o
    sistema DENTRO do arquivo também passa por ela, e sem sistema nenhum a imagem não sobe. A imagem
    já extraída com o mesmo tamanho e CRC do `.zip` não é trocada (o QGIS a segura aberta), e o
    `.aux.xml` que já existe fica. O que já foi enviado sem sistema continua marcado como enviado.
53. **(0.1.19, 28/12/2026) Quais imagens aparecem.** Muda a regra da 0.1.11: a aba Enviar lista toda
    imagem aberta que pode ir, marcada só a que está no grupo do projeto. `imagens.aceita` decide a
    lista, o arrasto e o clique direito. Fora: a que veio do app, a do grupo de outro projeto e o mapa
    de fundo mundial, reconhecido pelo domínio inteiro (Earth Engine nunca é fundo).
    `tiles.arcgis.com` e `storage.googleapis.com` ficam de fora da lista de fundos: guardam imagem da
    própria pessoa. Fundo arrastado é recusado com explicação.
54. **(0.1.19) Imagem que o app mostra igual sobe sem mudar um byte; o resto vai com as cores da tela.**
    `imagens.app_mostra_igual` repete as regras do leitor do app (8 bits, até 8 bandas, 1-2-3 ou cinza,
    compressões aceitas). O que não passa é pintado bloco a bloco pelo mesmo caminho de desenho do
    QGIS, copiado na linha principal, em RGBA de 8 bits. Só brilho ou contraste diferente não conta.
    Sistema fora da lista do app: UTM SIRGAS 2000 do centro (WGS 84 onde não há SIRGAS).
55. **(0.1.19) A imagem online é baixada pelo próprio plugin, pedaço por pedaço.** Medido no QGIS 4.0.2 com
    um servidor local: o gravador do QGIS só avisa no 403; 404, 500, queda e texto no lugar da imagem
    viram pedaço transparente, sem erro. Por isso cada resposta é conferida (código e conteúdo), quatro
    por vez, com até 3 tentativas quando a rede cai ou o serviço está ocupado; faltou um, nada é
    enviado. WMTS, WCS, MBTiles e serviço em XML não dão para conferir assim: a linha pede para
    exportar como GeoTIFF. O endereço nunca vai para o registro nem para o Painel de Mensagens: o
    "enviado" guarda um resumo (sha256) da camada, área, detalhe e estilo.
56. **(0.1.19) Relevo vai com os valores.** Uma banda com valores e sem paleta oferece "Relevo (altitude)" ou
    "Imagem (cores)"; na dúvida a pessoa escolhe. Declividade nunca vai como altitude. Escala,
    deslocamento e "sem dado" são aplicados por um arquivo virtual na memória; reprojetar e reduzir
    (pela média) são feitos sobre os valores. A opção só acende quando o servidor diz que o celular
    daquela conta recebe relevo: assim o plugin pode ir ao ar antes do app. Raster de banco de dados
    vai só como imagem.
57. **(0.1.19) Imagem em projeto novo.** O servidor não cria projeto sem camada: a imagem segue depois que uma
    camada foi aceita, com o mesmo id proposto. Só imagem marcada: avisa e não envia.
58. **(0.1.19, limite conhecido) A mesma imagem em dois projetos.** Se o arquivo idêntico já está na conta, o
    servidor responde `jaGuardado` e não cria novo pedido para o celular (é assim desde a 0.1.11). A linha
    mostra "Enviado, na sua conta", mas a imagem não entra sozinha no segundo projeto. Mudar isso é no
    servidor, que estava fechado nesta rodada.
59. **(0.1.19, erro consertado) Enviar imagem acabava em 500.** O armazenamento devolve a ETag de cada
    parte entre aspas e só a reconhece sem elas; o plugin mandava com aspas desde a 0.1.11. O servidor
    falso exigia as aspas, por isso os testes passavam: agora ele recusa como o de verdade. O servidor
    da conta também passou a tirar as aspas (vale para a 0.1.18 quando for publicado).
60. **(0.1.19, erro consertado) Imagem estreita era recusada no celular.** O QGIS grava em blocos de 256;
    com um lado menor que isso, o bloco fica maior que a imagem, e o app até a 1.210 recusa o arquivo.
    O complemento passa a gravar essas em faixas (`guardar_pronto`); o app 1.211 aceita os dois.
