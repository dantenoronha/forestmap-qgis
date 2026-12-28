# Publicar o plugin na lista de complementos do QGIS

Estado: **0.1.19** (28/12/2026), NÃO publicada: imagens abertas no QGIS, imagem online e relevo
vão ao celular (decisões 53 a 57). Zip: `Desktop\FORESTMAP\PLUGIN_forestmap_qgis_0.1.19.zip`. Pode subir
antes do app 1.211.0: sem ele, a opção Relevo fica apagada. O servidor novo vem antes.

Antes: **0.1.18** (27/12/2026), no GitHub e enviada ao repositório oficial, à espera da aprovação: imagem PNG/JPG abre e sobe com o sistema de
coordenadas, e a mesma imagem abre em mais de um projeto (decisão 52). Zip:
`Desktop\FORESTMAP\PLUGIN_forestmap_qgis_0.1.18.zip`. Sobe no lugar da 0.1.12, que é a que está no
repositório oficial (a 0.1.13 à 0.1.17 não sobem). Só sobe com o teste no QGIS aprovado
(`relatorio_robo_e_plugin_0.1.18.txt`) e o ok do dono.

Antes: **0.1.17** (27/12/2026), NÃO publicada: a árvore Substituta com a cor do app e
a página do ForestMap no lugar da do GitHub. Zip: `Desktop\FORESTMAP\PLUGIN_forestmap_qgis_0.1.17.zip`.
Inclui a conferência do tipo real do mapa antes de abrir (decisão 51).
Sobe no lugar da 0.1.16, **depois** do servidor, da loja e do site da 1.210.0.

Antes: **0.1.16 PRONTA** (24/12/2026), NÃO publicada: seletor "Acervo de" do modo Equipe
(só aparece para quem administra uma equipe). Zip:
`Desktop\FORESTMAP\PLUGIN_forestmap_qgis_0.1.16.zip`. Ordem: **depois** do servidor, da loja
e do site da 1.209.0 (sem o servidor novo o seletor não aparece e nada muda). O commit está
só no repositório local: o GitHub deste plugin é público e o envio fica para o ok do dono.

Antes dela: **0.1.15 PRONTA** (17/12/2026): painel mais interativo (cards que mostram as
camadas, menu ⋮ do projeto, filtros e ordem, Configurações, "Enviar ao ForestMap" no
clique direito e arrastar a camada até o projeto, consertos visuais). Zip:
`Desktop\FORESTMAP\PLUGIN_forestmap_qgis_0.1.15.zip`; o **Cowork** sobe a 0.1.15 no lugar
da 0.1.12 (a 0.1.12, a 0.1.13 e a 0.1.14 NÃO sobem). Antes, o dono roda o
`checklist_plugin_0.1.15.txt` (Q-1 a Q-20 da 0.1.14 + os novos; QGIS real + celular).

Histórico: 0.1.14 PRONTA (17/12/2026), não subiu (vai junto na 0.1.15): camadas de outro
projeto fora da aba Enviar (0.1.13), visual novo com a identidade do ForestMap e "Novo
projeto" (0.1.14).

Histórico: 0.1.12 PRONTA (17/12/2026). A 0.1.11 foi BLOQUEADA pela varredura de
segredos do repositório oficial (falso positivo no alfabeto do código de reserva);
a 0.1.12 tira o texto literal e o `supportsQt6`, sem mudança de função. Zip:
`Desktop\FORESTMAP\PLUGIN_forestmap_qgis_0.1.12.zip`; o **Cowork** sobe no lugar da 0.1.11.
A varredura de segredos (detect-secrets, plugins padrão, inclusive Base64/Hex High
Entropy) agora roda ANTES de subir, dentro do `conferir_publicacao.py`: qualquer
achado = FALTA, não sobe.

Histórico: 0.1.11 PRONTA (16/12/2026; a 0.1.10 continua a primeira a subir).
Zip: `Desktop\FORESTMAP\PLUGIN_forestmap_qgis_0.1.11.zip`. ORDEM: (1) o Worker
com as rotas de mapas (bloco "QGIS MAPAS / APP 1.199" do DEPLOY.txt) — PUBLICADO
em 16/12/2026 22:09, versão 4607e7fb; (2) o **Cowork** sobe o plugin 0.1.11 pelo
navegador (passo 6) — o Code não sobe nada no repositório oficial. Antes de
subir, o dono roda o checklist_plugin_0.1.11.txt (teste no QGIS real + celular 1.199).
A 0.1.10: passos 2 a 5 FEITOS; publicação autorizada pelo dono em 16/12/2026 com
`experimental=False`; zip `Desktop\FORESTMAP\PLUGIN_forestmap_qgis_0.1.10.zip`.

> Conferir as regras na própria página do repositório oficial na hora de subir:
> elas mudam de tempos em tempos (o roteiro abaixo é o que vale em dez/2026).

## "experimental"

Desde a 0.1.10 o `metadata.txt` tem `experimental=False` (decisão do dono,
16/12/2026): o ForestMap aparece na busca de Complementos > Gerenciar e instalar
complementos para todo mundo, sem ligar "Mostrar também complementos
experimentais".

## Quem faz o quê

| # | Passo | Quem |
|---|-------|------|
| 1 | Entrar no **plugins.qgis.org** com o GitHub (conta **dcflorestal**) — conta OSGeo não é necessária (o site aceita GitHub/GitLab/Google). | DONO (Dante) |
| 2 | **FEITO (11/12/2026)** — repositório **público** do código: https://github.com/dantenoronha/forestmap-qgis (GPL-2.0-or-later), com o histórico deste `plugin_qgis`. | DONO criou; Code publicou |
| 3 | **FEITO (11/12/2026)** — `metadata.txt` com `repository=https://github.com/dantenoronha/forestmap-qgis` e `tracker=https://github.com/dantenoronha/forestmap-qgis/issues` (versão 0.1.5). | Code |
| 4 | **FEITO** — servidor de verdade (Worker `/qgis/*`) no ar e o plugin testado contra ele. | Code + dono |
| 5 | **FEITO na 0.1.10 (16/12/2026)** — gerar o zip com `python ferramentas/empacotar.py` e rodar `python ferramentas/conferir_publicacao.py <zip>` (mesmas checagens do repositório: segurança, segredos — desde a 0.1.12 o detect-secrets roda de dentro da pasta extraída, com os plugins de entropia, e falha com qualquer achado —, estilo de código, tamanho, sem binário, pasta única, LICENSE, campos do metadata). Tudo verde antes de subir. | Code |
| 6 | Entrar no repositório oficial (GitHub, conta dcflorestal) > **Upload a plugin** > escolher o zip. | COWORK (pelo navegador) |
| 7 | O repositório roda a **varredura de segurança** automática no zip; se apontar algo, o Code corrige e gera outro zip. | automático; Code corrige |
| 8 | **Aprovação** por um voluntário da equipe do QGIS. TODA versão nova espera essa aprovação, não só a primeira. Pode levar alguns dias. | revisores do QGIS |
| 9 | Depois de aprovado: aparece na busca (ver aviso "experimental"). Versões novas: subir o zip novo com `version=` maior e `changelog=` atualizado. | DONO sobe; Code prepara |

## O que o repositório oficial exige (e onde já está atendido)

- Zip com **uma pasta só** no topo (`forestmap/`), sem `__pycache__`/`.pyc`,
  sem binário além do ícone — `ferramentas/empacotar.py` (teste `test_empacotar`).
- Tamanho do zip **até 20 MB** (regra conferida em 16/12/2026) — hoje ~80 KB.
- O zip **igual ao código do repositório público**: por isso o push vem ANTES
  do zip, e o zip sai de uma árvore limpa com HEAD = origin/main.
- `homepage` que descreva o plugin: o repositório público (o README descreve);
  `repository` e `tracker` válidos; changelog e versão nova a cada envio.
- Sem `.git`, `__pycache__` nem `__MACOSX` no zip.
- `LICENSE` (sem extensão) dentro da pasta do plugin, licença compatível com a
  GPL — `forestmap/LICENSE` (GPL-2.0).
- `metadata.txt` com: `name`, `qgisMinimumVersion`, `description`, `about`,
  `version`, `author`, `email`, `repository` (obrigatórios); `tracker`,
  `homepage`, `tags`, `category`, `icon`, `changelog`, `experimental`
  (recomendados). Todos preenchidos desde a 0.1.5.
- Código sem segredo (chave, senha, token) — a demonstração usa servidor falso
  em memória; o modo real guarda a chave no cofre do próprio sistema.
- Sem chamadas de rede escondidas: o plugin só fala com o endereço do
  ForestMap, e só depois que a pessoa conecta (descrito no `about`).

## Antes do oficial: repositório próprio para testadores

`python ferramentas/gerar_repositorio.py --base <endereço>` gera um
`plugins.xml` (formato que o QGIS lê) + o zip, na pasta
`Desktop\FORESTMAP\PLUGIN_repositorio\`. Subir essa pasta num endereço do site
(decisão do dono) e o testador cola o endereço do `plugins.xml` em
Complementos > Configurações > **Adicionar…** repositório. Ver o README da
pasta. Também aqui vale o aviso "experimental".
