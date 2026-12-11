# Publicar o plugin na lista de complementos do QGIS

Estado: **PREPARADO, NÃO PUBLICADO no repositório oficial** (atualizado na P1e,
11/12/2026). O código já está público (passos 2 e 3 FEITOS). Falta o servidor de
verdade (Worker) no ar e o teste real (passo 4) antes de subir o zip (passo 6).

> Conferir as regras na própria página do repositório oficial na hora de subir:
> elas mudam de tempos em tempos (o roteiro abaixo é o que vale em dez/2026).

## Aviso importante — "experimental"

Enquanto o `metadata.txt` tiver `experimental=True`, o ForestMap **só aparece na
busca** de Complementos > Gerenciar e instalar complementos para quem ligar, em
Complementos > **Configurações**, a opção **"Mostrar também complementos
experimentais"**. Para aparecer para todo mundo: publicar uma versão com
`experimental=False` (decisão do dono, depois do servidor real testado).

## Quem faz o quê

| # | Passo | Quem |
|---|-------|------|
| 1 | Entrar no **plugins.qgis.org** com o GitHub (conta **dcflorestal**) — conta OSGeo não é necessária (o site aceita GitHub/GitLab/Google). | DONO (Dante) |
| 2 | **FEITO (11/12/2026)** — repositório **público** do código: https://github.com/dantenoronha/forestmap-qgis (GPL-2.0-or-later), com o histórico deste `plugin_qgis`. | DONO criou; Code publicou |
| 3 | **FEITO (11/12/2026)** — `metadata.txt` com `repository=https://github.com/dantenoronha/forestmap-qgis` e `tracker=https://github.com/dantenoronha/forestmap-qgis/issues` (versão 0.1.5). | Code |
| 4 | Servidor de verdade no ar (fase P3/P4) e o plugin testado contra ele (modo real, não a demonstração). | Code + dono |
| 5 | Gerar o zip com `python ferramentas/empacotar.py` e rodar `python ferramentas/conferir_publicacao.py <zip>` (mesmas checagens do repositório: segurança, segredos, estilo de código, tamanho, sem binário, pasta única, LICENSE, campos do metadata). Tudo verde antes de subir. | Code |
| 6 | Entrar no repositório oficial (GitHub, conta dcflorestal) > **Upload a plugin** > escolher o zip. | DONO |
| 7 | O repositório roda a **varredura de segurança** automática no zip; se apontar algo, o Code corrige e gera outro zip. | automático; Code corrige |
| 8 | **Aprovação** por um revisor da equipe do QGIS (só a primeira versão; as seguintes entram direto se o plugin já estiver aprovado). Pode levar alguns dias. | revisores do QGIS |
| 9 | Depois de aprovado: aparece na busca (ver aviso "experimental"). Versões novas: subir o zip novo com `version=` maior e `changelog=` atualizado. | DONO sobe; Code prepara |

## O que o repositório oficial exige (e onde já está atendido)

- Zip com **uma pasta só** no topo (`forestmap/`), sem `__pycache__`/`.pyc`,
  sem binário além do ícone — `ferramentas/empacotar.py` (teste `test_empacotar`).
- Tamanho do zip **abaixo de 25 MB** — hoje ~73 KB.
- `LICENSE` (sem extensão) dentro da pasta do plugin, licença compatível com a
  GPL — `forestmap/LICENSE` (GPL-2.0).
- `metadata.txt` com: `name`, `qgisMinimumVersion`, `description`, `about`,
  `version`, `author`, `email`, `repository` (obrigatórios); `tracker`,
  `homepage`, `tags`, `category`, `icon`, `changelog`, `experimental`
  (recomendados). Todos preenchidos desde a 0.1.5.
- Código sem segredo (chave, senha, token) — a demonstração usa servidor falso
  em memória; o modo real guarda as chaves no cofre do QGIS.
- Sem chamadas de rede escondidas: o plugin só fala com o endereço do
  ForestMap, e só depois que a pessoa conecta (descrito no `about`).

## Antes do oficial: repositório próprio para testadores

`python ferramentas/gerar_repositorio.py --base <endereço>` gera um
`plugins.xml` (formato que o QGIS lê) + o zip, na pasta
`Desktop\FORESTMAP\PLUGIN_repositorio\`. Subir essa pasta num endereço do site
(decisão do dono) e o testador cola o endereço do `plugins.xml` em
Complementos > Configurações > **Adicionar…** repositório. Ver o README da
pasta. Também aqui vale o aviso "experimental".
