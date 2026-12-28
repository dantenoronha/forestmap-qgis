# ForestMap para o QGIS

Plugin do QGIS que liga o computador à conta ForestMap:

- **Meus projetos** — abre no QGIS os projetos que o app ForestMap sincronizou
  (pontos, linhas, áreas, caminhos, parcelas e árvores do inventário), com as
  cores do app. Os mapas do projeto (GeoPDF, GeoTIFF, imagens de satélite e
  relevo) abrem no QGIS só para leitura.
- **Enviar ao celular** — manda de volta só as mudanças (criar, alterar,
  apagar) das camadas editáveis. Caminhos gravados e inventário chegam só para
  leitura e nunca são enviados. As imagens abertas no QGIS (arquivo,
  imagem online e relevo) também vão para a conta e chegam ao celular. Só o mapa
  de fundo do mundo todo não vai.

O plugin faz parte do plano **Profissional** do ForestMap (também durante o
teste grátis do Profissional).

Nenhuma senha é digitada no QGIS: a conexão é liberada pelo site, no navegador,
e a chave de acesso fica no **cofre do próprio sistema** (Gerenciador de
Credenciais do Windows, Chaves do macOS ou chaveiro do Linux), não no banco de
autenticação do QGIS. O plugin só fala com o serviço do ForestMap
(`forestmapgeo.com.br` e o armazenamento de arquivos dele), e só depois que a
pessoa conecta. A imagem online enviada é baixada do próprio endereço dela.

Funciona no QGIS 3.0 ou mais novo, inclusive no QGIS 4.

## Modo demonstração

O modo demonstração (variável de ambiente `FORESTMAP_DEMO=1`, ou 5 cliques no
ícone do "Sobre") usa um servidor falso e um projeto de exemplo com dados
fictícios; nada sai do computador. O contrato com o servidor está em
`docs/CONTRATO_API.md`.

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
