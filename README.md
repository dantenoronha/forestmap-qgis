# ForestMap para o QGIS

Plugin do QGIS que liga o computador à conta ForestMap:

- **Meus projetos** — abre no QGIS os projetos que o app ForestMap sincronizou
  (pontos, linhas, áreas, trilhas, parcelas e árvores), com as cores do app.
- **Enviar ao celular** — manda de volta só as mudanças (criar, alterar,
  apagar) das camadas editáveis. Trilhas gravadas e inventário chegam só para
  leitura e nunca são enviados.

Exige conta ForestMap com assinatura ativa. Conecta a `forestmapgeo.com.br`.
Nenhuma senha é digitada no QGIS: a conexão é feita pelo site, no navegador.

Funciona no QGIS 3.0 ou mais novo, inclusive no QGIS 4.

## Estado

Experimental. O contrato com o servidor está confirmado (`docs/CONTRATO_API.md`),
mas o servidor do ForestMap para o QGIS ainda não está no ar. O modo
demonstração (variável de ambiente `FORESTMAP_DEMO=1`, ou 5 cliques em
"Sobre") usa um servidor falso e um projeto de exemplo com dados fictícios.

## Código e problemas

- Código: https://github.com/dantenoronha/forestmap-qgis
- Relatar um problema: https://github.com/dantenoronha/forestmap-qgis/issues
  (diga a versão do plugin e do QGIS e o que aconteceu; nunca cole chave,
  código de conexão ou senha).

## Estrutura

    forestmap/          pasta que vai no zip
      nucleo/           Python puro (sem QGIS) — comparação, lotes, cliente, PKCE
      qgis_ponte/       o que toca o QGIS (rede, cofre, camadas)
      ui/               painel e telas
    tests/              pytest do núcleo e do servidor falso
    docs/               CONTRATO_API.md, DECISOES.md
    ferramentas/        empacotar.py (gera o zip)

## Testes

    python -m pytest tests

## Licença

GPL-2.0-or-later. Copyright (C) 2026 Dante Noronha de Mello Franco.
