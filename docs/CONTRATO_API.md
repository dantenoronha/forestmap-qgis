# Contrato da API — plugin ForestMap para o QGIS

> **PROPOSTA — o plano do Worker confirma ou ajusta.**
> Escrito na fase P1 do plugin (11/12/2026). O servidor ainda não existe; o
> plugin fala com um servidor falso (`forestmap/nucleo/servidor_falso.py`)
> que implementa exatamente este texto. Mudou aqui → muda lá → os testes
> dizem o que quebrou.

## 1. Base

- Endereço base (configurável; QSettings `forestmap/base_url`):
  `https://forestmap-licenca.forestmapgeo.workers.dev`
- Todas as rotas ficam sob o prefixo `/qgis/`.
- Corpo de pedido e de resposta: JSON UTF-8 (`Content-Type: application/json`),
  menos o download do `.gpkg`.
- Cabeçalhos que o plugin manda em TODO pedido:
  - `X-ForestMap-Plugin: <versão do plugin>` (ex.: `0.1.0`) — o servidor usa
    para o 426;
  - `X-ForestMap-QGIS: <versão do QGIS>` (ex.: `3.40.2`) — só registro;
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
  "desafio": "<base64url(sha256(verificador)), sem '='>",
  "metodo_desafio": "S256",
  "state": "<aleatório, 32+ caracteres>",
  "porta": 51234,
  "computador": "ESCRITORIO-01",
  "versao_qgis": "3.40.2",
  "versao_plugin": "0.1.0"
}
```
Resposta 200:
```json
{ "url": "https://forestmapgeo.com.br/conta/qgis?pedido=<id>", "expira_em": 300 }
```
O plugin abre `url` no navegador padrão. O site mostra a tela de
consentimento (computador, programa, quando, o que pode fazer) e, em
"Liberar", manda o navegador para
`http://127.0.0.1:<porta>/retorno?code=<código>&state=<state>`
(ou `?error=negado&state=<state>` em "Não fui eu").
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
Erros: 400 `codigo_invalido` (vencido, usado, ou verificador não confere).

### 2.3 `POST /qgis/conectar/codigo` (reserva)
Para quando o navegador não abre ou o retorno local é bloqueado.
A pessoa gera no site (Conta › Conectar o QGIS) um código de **8 caracteres**
(alfabeto sem ambíguos: `ABCDEFGHJKMNPQRSTUVWXYZ23456789`), que vale
**10 minutos** e **uma vez só**.
```json
{ "codigo": "ABCD2345", "computador": "ESCRITORIO-01",
  "versao_qgis": "3.40.2", "versao_plugin": "0.1.0" }
```
Resposta: igual à 2.2. Erros: 400 `codigo_invalido`.

### 2.4 `POST /qgis/renovar`
```json
{ "renovacao": "<chave de renovação>" }
```
Resposta: igual à 2.2 (a renovação pode vir trocada; o plugin guarda a nova).
A cada renovação o servidor confere revogação E assinatura (D1).
Erros: 401 `renovacao_invalida` → o plugin apaga as chaves e volta ao estado A.

### 2.5 `POST /qgis/desconectar`
Com `Authorization`. Corpo `{ "renovacao": "<chave de renovação>" }`.
Resposta 200 `{}`. O plugin apaga as chaves do cofre MESMO se este pedido
falhar (desconectar nunca depende da rede).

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
`estado` ∈ `liberado | soBaixar | fechado` — a MESMA decisão do site (D1):
- `liberado`: lista, abre, atualiza e envia;
- `soBaixar`: lista e abre; envio desligado; faixa com `assinatura_fim` e
  `baixar_ate`;
- `fechado`: nada é listado nem baixado (teste de 30 dias também é `fechado`).
Quem decide é SÓ o servidor; o plugin só mostra.

### 3.2 `GET /qgis/projetos`
```json
{
  "projetos": [
    {
      "id": "p_8f2c…",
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
403 + `{ "estado": "fechado" }` quando a conta não pode listar.

### 3.3 `GET /qgis/projetos/{id}/gpkg`
Corpo: o `.gpkg` (`application/geopackage+sqlite3`). `ETag: "<hash>"`.
O plugin manda `If-None-Match: "<hash da cópia-base>"` → 304 se não mudou.
403 + estado quando a conta é `fechado`.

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
Corpo: um LOTE (seção 5). Respostas:
- **202** `{ "id_lote": "…", "situacao": "recebido", "ordem": 41 }` —
  aceito: já está na conta. Só então o plugin mostra "Enviado".
- **409** `{ "id_lote": "…", "situacao": "<atual>", "ordem": 41,
  "ja_recebido": true }` — o mesmo `id_lote` já tinha sido aceito
  (reenvio depois de a rede cair). **O plugin trata como sucesso.**
- 400 `formato_invalido` (+ `detalhe`), 401, 403, 413, 426, 429 (seção 6).

### 4.2 `GET /qgis/lotes/{id}`
```json
{ "id_lote": "…", "situacao": "aplicado_com_conflito", "ordem": 41,
  "conflitos": 1, "motivo": null, "aplicado_em": "2026-12-10T18:20:00-04:00" }
```
`situacao` ∈ `recebido | aplicado | aplicado_com_conflito | recusado`.
`motivo` só em `recusado` (texto para a pessoa). Lote recusado fica guardado
no servidor e aparece no painel (F25).
`conflitos` = conflitos AINDA ABERTOS no app (P1c, decisão O-2): quando a
pessoa resolve no app, o mesmo lote passa a `situacao: "aplicado"` com
`conflitos: 0`. O plugin volta a perguntar pelos lotes `recebido` e
`aplicado_com_conflito` e mostra "N conflito(s) para resolver no app"
somando todos os lotes da camada, até zerar.

## 5. Formato do LOTE (`versao_formato = 1`)

```json
{
  "versao_formato": 1,
  "id_lote": "<uuid4 gerado no plugin; reenviar = o MESMO id>",
  "criado_em": "2026-12-10T18:19:55Z",
  "computador": "ESCRITORIO-01",
  "parte": 1,
  "total_partes": 1,
  "destino": { "projeto_id": "p_8f2c…" },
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
  `{ "novo_projeto_nome": "…" }` ou `{ "sem_projeto": true }`. Projeto é
  reconhecido pelo id, nunca pelo nome (P3/F23).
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
- Camadas protegidas (trilhas gravadas, parcelas, árvores) NUNCA entram num
  lote; se entrarem (plugin com defeito), o app ignora e registra (F13).
- Conflito (a revisão no app passou de `fm_rev_base`): o app guarda AS DUAS
  versões (P1); o lote fica `aplicado_com_conflito`.
- Ordem: dada pelo servidor (`ordem`), nunca pelo relógio (princípio D).
- Tudo ou nada: o app aplica o lote inteiro ou nada (F18). As partes de um
  envio dividido são lotes independentes (cada uma tudo-ou-nada).

## 6. Erros (todas as rotas)

| Código | Corpo | O que o plugin faz |
|---|---|---|
| 401 | `{ "erro": "chave_vencida" }` | renova (2.4) e repete o pedido UMA vez; se falhar de novo, volta ao estado A |
| 403 | `{ "erro": "sem_acesso", "estado": "fechado" \| "soBaixar" }` | `fechado` → estado C; `soBaixar` (em envio) → estado E, envio desligado |
| 409 | ver 4.1 | só em lotes: reenvio já aceito = sucesso |
| 413 | `{ "erro": "grande_demais", "max_mudancas": 5000, "max_bytes": 20971520 }` | divide em partes menores e reenvia (ids novos para as partes novas) |
| 426 | `{ "erro": "atualize_o_plugin", "minima": "0.2.0" }` | aviso "atualize o plugin"; nada é enviado |
| 429 | `{ "erro": "limite", "tentar_em": 60 }` | aviso; não repete sozinho |

## 7. Limites propostos
- Lote: até **5.000 mudanças** ou **20 MB** de JSON (o plugin divide antes).
- `.gpkg`: até 200 MB (a confirmar com medida real; hoje os pacotes têm
  48–64 KB).
- 1.500 pedidos/hora por chave (mesmo número do backup).

## 8. Segurança (resumo)
- O uid vem SÓ da chave assinada, nunca de parâmetro (S3).
- O plugin não guarda segredo nenhum no código. As chaves ficam só no cofre
  do QGIS (QgsAuthManager), nunca em QSettings, arquivo ou log.
- Os logs do plugin mascaram chave, código e e-mail.
