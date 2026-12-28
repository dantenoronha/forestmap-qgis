# Contrato da API — plugin ForestMap para o QGIS

> **CONFIRMADO NA P3a (11/12/2026, Worker `forestmap-licenca`, ramo
> `qgis-p3-worker`, commit `28e13bb2`).** Escrito na fase P1 do plugin como
> proposta; a P3a construiu o servidor de verdade e ajustou o que está na
> seção 0. O servidor falso (`forestmap/nucleo/servidor_falso.py`) responde
> igual ao Worker. Mudou aqui → muda lá e no Worker → os testes dizem o que
> quebrou.

## 0. O que a P3a mudou em relação à proposta da P1

1. **2.1** — a tela de consentimento é `https://forestmapgeo.com.br/conta/?qgis=<pedido>#qgis`
   (a conta usa fragmento para as abas; nada de rota nova no site). A resposta
   traz também `pedido` (o id). Pedido fora do formato = 400 com `detalhe`;
   porta só 1024..65535; `state` 32..256 caracteres; desafio com 43.
2. **2.2/2.3/2.4** — conta `fechado` não recebe chave: 403
   `{ "erro": "sem_acesso", "estado": "fechado" }` (também na renovação, sem
   gastar a renovação).
3. **2.3** — o código digitado é normalizado (maiúsculas, sem espaço nem hífen).
4. **2.4** — a renovação é TROCADA a cada uso. A velha, até **60 s** depois da
   troca, devolve o **MESMO par** (a resposta se perdeu, F01); usada de novo
   depois disso = cópia roubada: a conexão inteira é desligada (401 e o plugin
   volta ao estado A).
5. **2.5** — `desconectar` nunca responde 401: desliga pela renovação (ou pela
   chave, mesmo vencida) e responde `200 {}` também se já estava desligada.
6. **3.1** — `computador` é o nome gravado na conexão. `assinatura_fim`: no
   `soBaixar`, o fim real; no `liberado`, a validade da assinatura (ou `null`).
7. **3.3** — projeto inexistente OU de outra conta = 404 `{ "erro": "projeto" }`
   (não revela que existe).
8. **4.1** — ordem de conferência do servidor: versão do plugin (426) → chave
   (401) → assinatura `liberado` (403) → tamanho (413) → estrutura (400) → já
   recebido (409) → aceito (202). 202/409/4.2 trazem os mesmos campos
   (`id_lote, situacao, ordem, conflitos, motivo, aplicado_em`).
9. **5 (E6)** — destino projeto NOVO = `{ "novo_projeto_nome", "novo_projeto_id" }`
   (uuid4 proposto pelo plugin, gerado UMA vez e reaproveitado nas partes e no
   reenvio). `novo_projeto_nome` sem o id = 400 `formato_invalido` (`destino`).
10. **5 (F16)** — `versao_formato` inteiro **≥ 1** é aceito (um lote mais novo
    que o app fica esperando o app atualizar; o servidor não aplica nada).
11. **5** — `id_lote` e `lote_anterior` são uuid (minúsculo). O servidor confere
    SÓ a estrutura (seção 5.1); geometria e camada protegida são do plugin e do
    app (princípio I).
12. **6** — 401 de rota com chave = `{ "erro": "chave_vencida" }` (vencida,
    adulterada, de conexão desligada ou ausente). 503 `{ "erro": "desligado" }`
    enquanto o servidor não estiver ligado. 405 para método errado.
13. **7** — limites confirmados; mais 60 pedidos/min por IP nas rotas sem chave.
14. **3.2** — `id` de projeto: o formato do app (`<micros>` ou
    `<micros>_<hex8>`), o uuid de um projeto criado pelo QGIS ou `sem_projeto`.
15. **S1 (segurança, 11/12/2026, Worker `3bc1ae43`)** — teto de armazenamento por
    conta, separado da cota do plano: lotes ainda `recebido` somam no máximo
    200 MB ou 2.000 (413 `fila_cheia`, ver 4.1) e o `.gpkg` do QGIS, 300
    projetos ou 2 GB (413 `espaco_do_qgis`, rota do app, ver 9).

## 1. Base

- Endereço base (configurável; QSettings `forestmap/base_url`):
  `https://forestmap-licenca.forestmapgeo.workers.dev`
- Todas as rotas ficam sob o prefixo `/qgis/`.
- Corpo de pedido e de resposta: JSON UTF-8 (`Content-Type: application/json`),
  menos o download do `.gpkg`.
- Cabeçalhos que o plugin manda em TODO pedido:
  - `X-ForestMap-Plugin: <versão do plugin>` (ex.: `0.1.4`) — o servidor usa
    para o 426 (sem o cabeçalho também é 426);
  - `X-ForestMap-QGIS: <versão do QGIS>` (ex.: `3.40.2`) — só registro (gravado
    na conexão a cada renovação);
  - `Authorization: Bearer <chave de acesso>` — em toda rota, menos as de
    `conectar/*` e `renovar`.
- Tempo limite do plugin: 30 s por pedido (download do `.gpkg`: 120 s).
- TLS sempre verificado. A rede é a do QGIS (respeita o proxy configurado nele).

## 2. Conectar (sem senha no plugin)

### 2.1 `POST /qgis/conectar/iniciar`
Caminho principal: PKCE (S256) com retorno local em `127.0.0.1`.

Pedido:
```json
{
  "desafio": "<base64url(sha256(verificador)), sem '=' (43 caracteres)>",
  "metodo_desafio": "S256",
  "state": "<aleatório, 32 a 256 caracteres [A-Za-z0-9._~-]>",
  "porta": 51234,
  "computador": "ESCRITORIO-01",
  "versao_qgis": "3.40.2",
  "versao_plugin": "0.1.4"
}
```
Resposta 200:
```json
{ "url": "https://forestmapgeo.com.br/conta/?qgis=<pedido>#qgis", "expira_em": 300, "pedido": "<pedido>" }
```
Erros: 400 `{ "erro": "formato_invalido", "detalhe": "desafio|metodo_desafio|state|porta" }`.
O nome do computador é limpo pelo servidor (sem controle, sem HTML, até 64).

O plugin abre `url` no navegador padrão. O site mostra a tela de
consentimento (computador, programa, quando, o que pode fazer) e, em
"Liberar", manda o navegador para
`http://127.0.0.1:<porta>/retorno?code=<código>&state=<state>`
(ou `?error=negado&state=<state>` em "Não fui eu"). O endereço de retorno é
montado PELO SERVIDOR, só com a porta e o state que o plugin gravou aqui.
O código vale 2 minutos e uma vez só.

### 2.2 `POST /qgis/conectar/trocar`
```json
{ "code": "<código do retorno>", "verificador": "<verificador PKCE>" }
```
Resposta 200 (o mesmo formato vale para 2.3 e 2.4):
```json
{
  "chave": "<chave de acesso, vale 1 h>",
  "expira_em": 3600,
  "renovacao": "<chave de renovação, vale 90 dias, revogável>",
  "renovacao_expira_em": 7776000
}
```
Erros: 400 `codigo_invalido` (vencido, usado, ou verificador não confere — o
código é gasto mesmo na tentativa errada); 403 `sem_acesso` + `estado: "fechado"`.

### 2.3 `POST /qgis/conectar/codigo` (reserva)
Para quando o navegador não abre ou o retorno local é bloqueado.
A pessoa gera no site (Conta › QGIS) um código de **8 caracteres**
(alfabeto sem ambíguos: `ABCDEFGHJKMNPQRSTUVWXYZ23456789`), que vale
**10 minutos** e **uma vez só**. O servidor aceita minúsculas, espaço e hífen.
```json
{ "codigo": "ABCD2345", "computador": "ESCRITORIO-01",
  "versao_qgis": "3.40.2", "versao_plugin": "0.1.4" }
```
Resposta: igual à 2.2. Erros: 400 `codigo_invalido`; 403 `sem_acesso` (`fechado`).

### 2.4 `POST /qgis/renovar`
```json
{ "renovacao": "<chave de renovação>" }
```
Resposta: igual à 2.2. A renovação vem SEMPRE trocada; o plugin guarda a nova.
A cada renovação o servidor confere a conexão (desligada? vencida?) E a
assinatura (D1).
- Tolerância (F01): a renovação velha, até 60 s depois da troca, devolve o
  MESMO par (mesma chave, mesma renovação).
- Depois disso, a velha usada de novo = cópia roubada: a conexão inteira é
  desligada.
Erros: 401 `renovacao_invalida` → o plugin apaga as chaves e volta ao estado A;
403 `sem_acesso` + `estado: "fechado"` (a renovação NÃO é gasta).

### 2.5 `POST /qgis/desconectar`
Com `Authorization` (pode estar vencida). Corpo `{ "renovacao": "<chave de renovação>" }`.
Resposta `200 {}` — também se a conexão já estava desligada; nunca 401.
"Desconectar" corta NA HORA: o próximo pedido com aquela chave recebe 401.
O plugin apaga as chaves do cofre MESMO se este pedido falhar (desconectar
nunca depende da rede).

## 3. Conta e projetos

### 3.1 `GET /qgis/conta`
```json
{
  "nome": "João Silva",
  "email": "joao.campo@example.com",
  "estado": "liberado",
  "assinatura_fim": "2026-11-30",
  "baixar_ate": "2027-02-28",
  "computador": "ESCRITORIO-01"
}
```
`estado` ∈ `liberado | soBaixar | fechado` — a MESMA decisão do site (D1),
conferida no servidor (guardada até 15 min):
- `liberado`: lista, abre, atualiza e envia; `assinatura_fim` = validade da
  assinatura (ou `null`), `baixar_ate` = `null`;
- `soBaixar`: lista e abre; envio desligado; faixa com `assinatura_fim` (fim
  real) e `baixar_ate`;
- `fechado`: nada é listado nem baixado (teste de 30 dias também é `fechado`).
`nome` e `email` são os da conta que liberou o computador.
Quem decide é SÓ o servidor; o plugin só mostra.

### 3.2 `GET /qgis/projetos`
```json
{
  "projetos": [
    {
      "id": "1733900000000000_0a1b2c3d",
      "nome": "Fazenda Exemplo",
      "atualizado_em": "2026-12-09T17:31:00-04:00",
      "aparelho": "Galaxy A11",
      "contagens": { "pontos": 14, "linhas": 0, "areas": 3,
                     "trilhas": 2, "parcelas": 3, "arvores": 126 },
      "hash": "<sha256 do .gpkg>",
      "sem_projeto": false
    }
  ]
}
```
Itens soltos vêm num projeto com `sem_projeto: true` e `id: "sem_projeto"`.
403 + `{ "erro": "sem_acesso", "estado": "fechado" }` quando a conta não pode listar.
A lista é a dos `.gpkg` que o APP montou e subiu (o app só sobe quando a conta
tem um QGIS conectado).

(1.199 / plugin 0.1.11) Cada projeto ganha `mapas` (int), `mapas_bytes` (int) e
`mapas_hash` (texto ou null), e a resposta traz o cabeçalho `ETag: "<64 hex>"`.
Com `If-None-Match: <a ETag>` e nada mudou → **304** sem corpo (consulta barata:
é o que a lista que se atualiza sozinha usa). Campos novos são opcionais para
quem não os conhece. Ver a seção 10.

### 3.3 `GET /qgis/projetos/{id}/gpkg`
Corpo: o `.gpkg` (`application/geopackage+sqlite3`). `ETag: "<hash>"`.
O plugin manda `If-None-Match: "<hash da cópia-base>"` → 304 se não mudou.
403 + estado quando a conta é `fechado`. 404 `{ "erro": "projeto" }` se não
existe nesta conta (de outra conta também é 404).

#### O que o `.gpkg` precisa ter (para a fase do app, P2)
- Coluna `fm_id` (texto, id permanente da feição — o `DrawingFeature.id`) e
  `fm_rev` (inteiro, sobe 1 a cada alteração no app; feições antigas = 1).
- Tabela `gpkg_contents` com uma linha por camada; `identifier` = nome
  legível da camada.
- **Camada protegida** (trilha gravada, parcelas, árvores): marcada de forma
  explícita. Proposta: tabela `fm_camadas(table_name TEXT PRIMARY KEY,
  fm_layer_id TEXT, protegida INTEGER, tipo TEXT)`. Enquanto o app não
  grava essa tabela, o plugin usa a reserva por nome (tabela começando com
  `trilha`, `parcela`, `arvore`/`árvore`, ou coluna `fm_protegida`).
  **A confirmar na P2.**
- `fm_layer_id` por camada (id permanente da camada no app), na mesma
  tabela `fm_camadas`. Reserva enquanto não existir: o nome da tabela.
- **Chave `fid INTEGER PRIMARY KEY AUTOINCREMENT`** em toda tabela de feições,
  sem fid repetido (P1d). O QGIS, ao colar ou criar feição, deixa o fid para
  o arquivo gerar ("Autogerar"); com outra chave o colar falha com
  "UNIQUE constraint failed". O `fid` é só local: a identidade é o `fm_id`
  (cópia colada com `fm_id` repetido vira "criar" com `fm_id` novo, F08).

## 4. Lotes de mudanças (QGIS → conta)

### 4.1 `POST /qgis/lotes`
Corpo: um LOTE (seção 5). Ordem de conferência: 426 → 401 → 403 (conta não
`liberado`) → 413 → 400 → 409 → 202. Respostas:
- **202** `{ "id_lote": "…", "situacao": "recebido", "ordem": 41,
  "conflitos": 0, "motivo": null, "aplicado_em": null }` —
  aceito: já está na conta. Só então o plugin mostra "Enviado".
- **409** `{ "id_lote": "…", "situacao": "<atual>", "ordem": 41, "conflitos": 0,
  "motivo": null, "aplicado_em": null, "ja_recebido": true }` — o mesmo
  `id_lote` já tinha sido aceito nesta conta (reenvio depois de a rede cair);
  o lote guardado NÃO muda. **O plugin trata como sucesso.**
- **413 `{ "erro": "fila_cheia", "max_bytes": 209715200, "max_lotes": 2000 }`** (S1) —
  há envios demais esperando o celular aplicar. Conferido DEPOIS do 409 (um reenvio
  já aceito continua sucesso). O plugin NÃO divide: avisa "Há envios esperando o
  celular aplicar; abra o app no celular e tente de novo."
- 400 `{ "erro": "formato_invalido", "detalhe": "<campo>" }`, 401, 403, 413,
  426, 429 (seção 6).

### 4.2 `GET /qgis/lotes/{id}`
```json
{ "id_lote": "…", "situacao": "aplicado_com_conflito", "ordem": 41,
  "conflitos": 1, "motivo": null, "aplicado_em": "2026-12-10T22:20:00.000Z" }
```
`situacao` ∈ `recebido | aplicado | aplicado_com_conflito | recusado`.
`motivo` só em `recusado` (texto para a pessoa). Lote recusado fica guardado
no servidor e aparece no painel (F25). Lote de outra conta = 404 `{ "erro": "lote" }`.
**P4 (plugin 0.1.7, decisão D1):** desde o app 1.192.1 vale a última mudança
(a versão que perde vai para a Lixeira do app) e o app só marca `aplicado`.
`aplicado_com_conflito` e `conflitos` continuam no Worker só por registros
antigos: o plugin lê `aplicado_com_conflito` como `aplicado`, ignora
`conflitos` e só volta a perguntar pelos lotes `recebido`.

## 5. Formato do LOTE (`versao_formato = 1`)

```json
{
  "versao_formato": 1,
  "id_lote": "<uuid4 gerado no plugin; reenviar = o MESMO id>",
  "criado_em": "2026-12-10T18:19:55Z",
  "computador": "ESCRITORIO-01",
  "parte": 1,
  "total_partes": 1,
  "destino": { "projeto_id": "1733900000000000_0a1b2c3d" },
  "camadas": [
    {
      "fm_layer_id": "pontos",
      "mudancas": [
        { "op": "criar",  "fm_id": "<uuid4 novo>", "geometria": {GeoJSON},
          "atributos": { "nome": "Nascente" } },
        { "op": "alterar", "fm_id": "…", "fm_rev_base": 7,
          "lote_anterior": null,
          "geometria": {GeoJSON} ou null, "atributos": { "nome": "Novo" } },
        { "op": "apagar", "fm_id": "…", "fm_rev_base": 3, "lote_anterior": null }
      ]
    },
    {
      "nova_camada": { "fm_layer_id": "<uuid4 proposto pelo plugin>",
                       "nome": "Talhões 2027", "tipo_geometria": "Polygon",
                       "campos": [ { "nome": "talhao", "tipo": "texto" } ] },
      "mudancas": [ { "op": "criar", … } ]
    }
  ]
}
```
- `destino`: exatamente UM de `{ "projeto_id": "…" }`,
  `{ "novo_projeto_nome": "…", "novo_projeto_id": "<uuid4>" }` (E6) ou
  `{ "sem_projeto": true }`. Projeto é reconhecido pelo id, nunca pelo nome
  (P3/F23). O `novo_projeto_id` é gerado pelo plugin UMA vez por destino e
  guardado; as partes de um envio dividido e o reenvio levam o MESMO id; ele
  vira o id permanente do projeto no app.
- `versao_formato`: inteiro ≥ 1. Um lote com formato mais novo que o app
  entende fica esperando o app atualizar (F16); o servidor aceita e guarda.
- Geometria: GeoJSON em **SIRGAS 2000 geográfico (EPSG:4674)**, ordem
  longitude, latitude (D7). O plugin reprojeta antes de mandar.
- `tipo_geometria` ∈ `Point | LineString | Polygon` (as versões Multi contam
  como a mesma família).
- Tipos de campo: `texto | inteiro | decimal | data | data_hora | logico`.
- `alterar`:
  - `geometria: null` = geometria não mudou;
  - `atributos` traz SÓ os campos que mudaram ou são novos. Campo ausente =
    não mexer (F10: campo apagado no QGIS NÃO apaga o dado do app);
  - `fm_rev_base` = a revisão que o QGIS tinha (da cópia-base). `0` para uma
    feição criada por um lote anterior deste computador que o app ainda não
    devolveu no `.gpkg`;
  - `lote_anterior` = id do lote DESTE computador que já mexeu nesta feição
    depois da cópia-base (ou `null`). O app trata a revisão resultante desse
    lote como a base (não é conflito consigo mesmo).
- `apagar` vai para a lixeira do app (30 dias), nunca some de vez (P2).
- `criar` com um `fm_id` que JÁ existe na conta (vindo do mesmo computador):
  acontece quando a resposta de um lote se perdeu (F01), a pessoa mexeu de
  novo e o lote seguinte, com outro `id_lote`, repete a criação. O app trata
  como `alterar` daquela feição (nunca duplica).
- `nova_camada` com um `fm_layer_id` que já existe = usar a camada existente
  (as partes de um envio dividido repetem o cabeçalho; o id da camada nova é
  proposto pelo plugin, uuid4, e passa a ser o id permanente dela).
- Camada do ForestMap enviada a OUTRO projeto vai como `nova_camada`, e as
  feições levam `fm_id` NOVO (o da original não viaja, nem como atributo).
- Camadas protegidas (trilhas gravadas, parcelas, árvores) NUNCA entram num
  lote; se entrarem (plugin com defeito), o app ignora e registra (F13).
- Revisão no app passou de `fm_rev_base`: vale a última mudança (app 1.192.1+);
  a versão que perde vai para a Lixeira do app e o lote fica `aplicado`.
- Ordem: dada pelo servidor (`ordem`), nunca pelo relógio (princípio D).
- Tudo ou nada: o app aplica o lote inteiro ou nada (F18). As partes de um
  envio dividido são lotes independentes (cada uma tudo-ou-nada).

### 5.1 O que o servidor confere (só a estrutura)
`versao_formato` inteiro ≥ 1 · `id_lote` uuid · `destino` (acima) ·
`parte ≤ total_partes` · `camadas` com 1 a 500 itens, cada um com exatamente
um de `fm_layer_id`/`nova_camada` e ao menos 1 mudança · `op` conhecida ·
`fm_id` texto · `criar` com geometria (objeto com `type`) · `alterar`/`apagar`
com `fm_rev_base` inteiro ≥ 0 e `lote_anterior` uuid ou `null` ·
`tipo_geometria` e tipos de campo das listas acima. O `detalhe` do 400 diz qual.
Exemplos reais: `tests/lotes_de_ouro/` (gerados pelo montador do plugin).

## 6. Erros (todas as rotas)

| Código | Corpo | O que o plugin faz |
|---|---|---|
| 401 | `{ "erro": "chave_vencida" }` | renova (2.4) e repete o pedido UMA vez; se falhar de novo, volta ao estado A |
| 403 | `{ "erro": "sem_acesso", "estado": "fechado" \| "soBaixar" }` | `fechado` → estado C; `soBaixar` (em envio) → estado E, envio desligado |
| 404 | `{ "erro": "projeto" \| "lote" \| "rota" }` | mensagem de erro |
| 405 | `{ "erro": "metodo" }` | mensagem de erro |
| 409 | ver 4.1 | só em lotes: reenvio já aceito = sucesso |
| 413 | `{ "erro": "grande_demais", "max_mudancas": 5000, "max_bytes": 20971520 }` | divide em partes menores e reenvia (ids novos para as partes novas) |
| 413 | `{ "erro": "fila_cheia", "max_bytes": 209715200, "max_lotes": 2000 }` (S1) | NÃO divide; aviso "abra o app no celular e tente de novo" |
| 426 | `{ "erro": "atualize_o_plugin", "minima": "0.1.4" }` | aviso "atualize o plugin"; nada é enviado |
| 429 | `{ "erro": "limite", "tentar_em": 60 }` | aviso; não repete sozinho |
| 503 | `{ "erro": "desligado" }` | mensagem de erro (servidor ainda não ligado) |

## 7. Limites
- Lote: até **5.000 mudanças** ou **20 MB** de JSON (o plugin divide antes).
- `.gpkg`: até 200 MB (a confirmar com medida real; hoje os pacotes têm
  48–64 KB).
- 1.500 pedidos/hora por conexão (mesmo número do backup); 60 pedidos/min por
  IP nas rotas sem chave (`conectar/*`, `renovar`, `desconectar`).
- Versão mínima do plugin: 0.1.4 (variável do servidor).

## 8. Segurança (resumo)
- O uid vem SÓ da chave assinada, nunca de parâmetro (S3).
- A chave de acesso é assinada pelo servidor (vale 1 h); a renovação fica no
  servidor só como hash; "Desconectar" (no plugin ou no site) corta na hora.
- O plugin não guarda segredo nenhum no código. Desde a 0.1.8 as chaves ficam no cofre
  do próprio sistema (Gerenciador de Credenciais, Chaves do macOS, Secret Service),
  sem senha mestra; sem cofre, só na memória do QGIS aberto; nunca em QSettings,
  arquivo ou log.
- Os logs do plugin mascaram chave, código e e-mail.

## 9. Rotas do mesmo servidor que o plugin NÃO usa (para a P2 e a P3b)
Com o token do Firebase da conta (e-mail verificado), nunca com a chave do QGIS:
- Site (`/qgis/site/*`, só a página da conta): `pedido`, `liberar`, `negar`,
  `codigo`, `computadores`, `desconectar`.
- App (`/qgis/app/*`): `estado`, `gpkg/pedir-envio`, `gpkg/confirmar`,
  `gpkg/remover`, `lotes/pendentes`, `lotes/baixar`, `lotes/marcar`,
  `lotes/abertos`.
  S1: `gpkg/pedir-envio` (e `gpkg/confirmar`) respondem 413
  `{ "erro": "espaco_do_qgis", "max_projetos": 300, "max_bytes": 2147483648 }` quando o
  `.gpkg` do QGIS da conta passaria de 300 projetos ou 2 GB (o app desiste em silêncio
  e tenta na próxima volta; nota para a P2). Não é a cota do plano.
O detalhe fica com o servidor (repositório do app); aqui só para saber que
existem.

## 10. Mapas do projeto (servidor 1.199, plugin 0.1.11)
Copiado da seção W7 do relatório da 1.199.0 (`relatorio_1.199.0_nuvem_acoes_e_mapas.txt`).

### 10.1 `GET /qgis/projetos/{projeto_id}/mapas`
```json
{ "projeto_id": "...", "hash": "<texto ou null>",
  "mapas": [ { "mapaId": "...", "nome": "...",
               "tipo": "geopdf | geotiff | imagem | satelite | relevo",
               "naNuvem": true,
               "arquivos": [ { "sha256": "<64 hex>", "tamanho": 123, "papel": "original | apoio" } ] } ] }
```
O QGIS abre o arquivo de papel `original`: o `.pdf`, o `.tif`, o `.zip` da imagem
(imagem + world file + `.prj`; o plugin desempacota), `natural.tif` do satélite
(GeoTIFF RGB, UTM) e `altitude.tif` do relevo (float32, EPSG:4326).
`naNuvem: false` = "ainda não está na nuvem" (o celular ainda não enviou): linha
com aviso, sem camada.

### 10.2 `POST /qgis/arquivos/baixar` `{ "sha256": "..." }`
→ 200 `{ "url", "expira_em": 600, "tamanho" }` | 404 `nao_encontrado` | 403 `sem_acesso`.
A `url` é https, do armazenamento de arquivos do ForestMap, vale 10 minutos; o
plugin baixa em pedaços para `<sha>.parcial`, confere o sha256 e só então renomeia.

### 10.3 Enviar uma imagem do QGIS
`POST /qgis/arquivos/pedir-envio`
`{ "sha256", "tamanho", "nome", "tipo": "geotiff | geopdf | imagem | relevo", "projeto_id" }`
→ 200 `{ "uploadId", "tamanhoDaParte", "partes": [ { "numero", "url" } ], "uso", "cota" }`
| 200 `{ "jaGuardado": true, "uso", "cota" }` | 200 `{ "naLixeira": true, "jaGuardado": true }`
| 403 `{ "erro": "cota | teste | sem_assinatura | fora_do_prazo" }` | 403 `sem_acesso`
(Campo: `so_profissional`) | 413 `grande_demais` (> 4 GB) | 400 `formato_invalido`.

`PUT` em cada `url` (a parte `n` = bytes `[(n-1)*tamanhoDaParte, n*tamanhoDaParte)`),
guardando o `ETag` de cada uma (as URLs valem 6 horas). Parte que falha é repetida
sozinha (as outras não voltam).

`POST /qgis/arquivos/confirmar-envio` = o mesmo corpo + `uploadId` e
`partes: [ { "numero", "etag" } ]` (a `ETag` do `PUT`, **sem as aspas**) → 200 `{ "ok", "uso", "cota", "nome", "pedido" }` | 403 `cota`.
O servidor grava o arquivo com o nome que o app daria e cria o pedido "baixar
mapa" para o celular, que recebe o aviso e importa no projeto.

`GET /qgis/projetos` traz, ao lado de `projetos`, o que o celular daquela conta sabe receber
(servidor 1.211; vale também com `X-ForestMap-Membro`, para a conta do membro):
`"recebe_relevo": true|false, "recebe_imagem": true|false, "versao_do_app_conhecida": true|false`.
Servidor antigo não manda os campos: o plugin trata como `recebe_relevo: false`. Os três entram
na marca (`ETag`) da lista.

### 10.4 Regras do plugin
- Vai qualquer imagem aberta no QGIS, dentro ou fora do grupo do projeto (0.1.19). Não vão:
  a que veio do app (grupo "Mapas"), a do grupo de outro projeto e o mapa de fundo mundial.
- GeoTIFF que o app mostra igual ao QGIS e GeoPDF sobem sem mudar um byte; imagem de outro
  formato vira GeoTIFF (DEFLATE) com o sistema da camada.
- O resto (16 bits, valores, outra composição de bandas, GeoPackage, banco, arquivo remoto,
  sistema que o app não abre) vai como GeoTIFF RGB + transparência de 8 bits, com as cores da
  tela, no sistema da camada ou em UTM.
- Imagem online (XYZ, WMS, ArcGIS MapServer, Earth Engine): GeoTIFF da área e do detalhe
  escolhidos, até 64 milhões de pixels. Um pedaço que falha = nada é enviado. WMTS, WCS e
  serviço descrito em XML: a pessoa exporta como GeoTIFF.
- Relevo: `tipo: "relevo"`, um `.tif` de uma banda Float32, DEFLATE, sem dado = -9999, valores
  em metros, até 9 milhões de pixels. Só quando a lista de projetos trouxer
  `recebe_relevo: true`.
- Mais de 4 GB: recusa sem pedir ao servidor.
- Remover o raster no QGIS não apaga nada no app (não há rota de remover mapa).
- Os mapas baixados ficam em `forestmap_dados/mapas/<sha256><ext>` no perfil do QGIS
  (o `.zip` da imagem desempacotado em `forestmap_dados/mapas/<sha256>/`).

## 11. Modo Equipe (servidor 1.209, plugin 0.1.16)

`GET /qgis/conta` traz `equipe` só para quem administra uma equipe (nos outros casos o campo
não vem, e o painel fica igual a antes):

```json
"equipe": {
  "empresa": "Equipe Exemplo",
  "estado": "liberado",
  "membros": [{ "id": "<22 caracteres>", "nome": "João Silva" }],
  "projetos": [{ "id": "<id do projeto>", "nome": "Fazenda Exemplo", "membros": ["<id>"] }]
}
```

- `estado`: `liberado` (abre e envia), `soBaixar` (contrato terminado: só abre e baixa) ou
  `so_profissional`. É o da EMPRESA; o plano do membro não entra na conta.
- Acervo de um membro: as MESMAS rotas de projetos, mapas, arquivos e lotes, com o cabeçalho
  `X-ForestMap-Membro: <id>`. A resposta traz `X-ForestMap-Conta: <id>`; se não trouxer, ou
  trouxer outro, o plugin não usa nada dela (`ContaErrada`). `conta`, `renovar` e
  `desconectar` nunca levam o cabeçalho.
- Recusa: `403 { "erro": "sem_permissao" }`, igual para membro que não existe, saiu ou é de
  outra equipe. O painel volta para "Minha conta" com aviso; a própria conta segue normal.
- O projeto da equipe tem o MESMO `projeto_id` na conta de cada membro. Dentro do plugin a
  chave é `eq:<membro>:<projeto>`; no servidor só entra o id de verdade.
