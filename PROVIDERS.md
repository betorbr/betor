---
title: "Status dos providers"
updated_at: 2026-12-26
generated_by: provider-scan
escopo: comando-torrents, bludv, torrent-dos-filmes, starck-filmes, rede-torrent, sem-torrent, hdrtorrents
---

# Status dos providers

Relatório gerado pela skill `provider-scan` a partir de: URL final via FlareSolverr, cookie `cf_clearance`, listagem da home, página 2 e um item de amostra, todos passando pelo próprio spider.

| Provider | Estado | Domínio | cf_clearance | Home | Página 2 |
|---|---|---|---|---|---|
| `comando-torrents` | atenção | ok | não observado nesta execução | 28 links | 12 links |
| `bludv` | quebrado | ok | não observado nesta execução | 0 links | 0 links |
| `torrent-dos-filmes` | atenção | ok | site exige, provider não declara | 8 links | 8 links |
| `starck-filmes` | ok | ok | não usa | 32 links | 32 links |
| `rede-torrent` | ok | ok | não usa | 20 links | 20 links |
| `sem-torrent` | atenção | ok | não usa | 20 links | 0 links |
| `hdrtorrents` | ok | ok | não usa | 20 links | 20 links |

## comando-torrents

- **Estado**: atenção
- **base_url**: `https://comando1.com/`
- **URL final**: `https://comando1.com/`
- **Resposta**: 200 — Challenge not detected!
- **Título**: Comando Torrents Filmes via Torrent – ComandoTorrents
- **cf_clearance**: não observado nesta execução (cookie: -; provider: `.comando1.com`)
- **Listagem (home)**: 28 links, 0 itens
- **Paginação**: `https://comando1.com//page/2/` — 12 links, 0 itens
- **Item de amostra**: `https://comando1.com/a-odisseia-torrent-2026-dual-audio-dublado-1080p/`
- **Campos do item**: `imdb_id`, `languages`, `magnet_uris`, `provider_slug`, `provider_url`, `qualitys`, `raw_title`, `title`, `translated_title`, `year`

**Pendências**

- o `page_url` gera barra duplicada (https://comando1.com//page/2/)
    - correção sugerida: remover a barra final de `base_url` (o template já tem `/`)

## bludv

- **Estado**: quebrado
- **base_url**: `https://bludv4.com`
- **URL final**: `https://bludv4.com/`
- **Resposta**: 200 — Challenge not detected!
- **Título**: BLUDV FILMES | Baixar Filmes e Séries Torrent Dublados, Animes Torrent
- **cf_clearance**: não observado nesta execução (cookie: -; provider: `.bludv4.com`)
- **Listagem (home)**: 0 links, 1 itens
- **Paginação**: `https://bludv4.com/page/2/` — 0 links, 1 itens

**Pendências**

- a home não gerou links de item (seletor de listagem não casou)
    - correção sugerida: revisar os XPath de `parse_page`; se o site trocou de tema, os seletores precisam ser refeitos
- a página 2 (https://bludv4.com/page/2/) foi parseada como item
    - correção sugerida: `page_url` provavelmente aponta para página de erro (status 200) ou para uma URL de item; ajustar para o formato real do site

## torrent-dos-filmes

- **Estado**: atenção
- **base_url**: `https://torrentdosfilmes-v2.xyz/?s`
- **URL final**: `https://torrentdosfilmes-v2.xyz/?s`
- **Resposta**: 200 — Challenge not detected!
- **Título**: Você pesquisou por - Torrent dos Filmes TorrentDosFilmes - Filmes e Series Via Torrent
- **cf_clearance**: site exige, provider não declara (cookie: `.torrentdosfilmes-v2.xyz`; provider: `-`)
- **Listagem (home)**: 8 links, 0 itens
- **Paginação**: `https://torrentdosfilmes-v2.xyz/page/2/?s` — 8 links, 0 itens
- **Item de amostra**: `https://torrentdosfilmes-v2.xyz/dexter-ressurreicao-2a-temporada-torrent-2026-dual-audio-5-1-web-dl-1080p/`
- **Campos do item**: `imdb_id`, `magnet_uris`, `provider_slug`, `provider_url`, `raw_title`

**Pendências**

- o site distribui cookie `cf_clearance` (.torrentdosfilmes-v2.xyz) mas o provider não declara `cf_clearance_domain`
    - correção sugerida: declarar `cf_clearance_domain` com o `domain` do cookie para usar a via 'clearance em cache' (decisão de produto: sem isso todo request passa pelo FlareSolverr)

## starck-filmes

- **Estado**: ok
- **base_url**: `https://starckfilmes-v37.com`
- **URL final**: `https://starckfilmes-v37.com/`
- **Resposta**: 200 — Challenge not detected!
- **Título**: Starck Filmes - Página 1 | Baixe Filmes e Séries Torrent Dublados e Legendados
- **cf_clearance**: não usa (cookie: -; provider: `-`)
- **Listagem (home)**: 32 links, 0 itens
- **Paginação**: `https://starckfilmes-v37.com/page/2/` — 32 links, 0 itens
- **Item de amostra**: `https://starckfilmes-v37.com/catalog/12-12-12-1-temporada-2026-13-11-2026/`
- **Campos do item**: `languages`, `magnet_uris`, `provider_slug`, `provider_url`, `raw_title`, `title`, `year`

**Pendências**

- nenhuma

## rede-torrent

- **Estado**: ok
- **base_url**: `https://redestorrents.com`
- **URL final**: `https://redestorrents.com/`
- **Resposta**: 200 — Challenge not detected!
- **Título**: Catálogo Torrent – Filmes e Séries em Alta Definição 2026
- **cf_clearance**: não usa (cookie: -; provider: `-`)
- **Listagem (home)**: 20 links, 0 itens
- **Paginação**: `https://redestorrents.com/pagina/2/` — 20 links, 0 itens
- **Item de amostra**: `https://redestorrents.com/12-encontros-antes-do-natal-torrent-dublado-dual-audio-legendado-download/`
- **Campos do item**: `imdb_id`, `languages`, `magnet_uris`, `provider_slug`, `provider_url`, `qualitys`, `raw_title`, `translated_title`, `year`

**Pendências**

- nenhuma

## sem-torrent

- **Estado**: atenção
- **base_url**: `https://semtorrent.com`
- **URL final**: `https://semtorrent.com/`
- **Resposta**: 200 — Challenge not detected!
- **Título**: Sem Torrent – Download de Filmes e Séries via Torrent em HD 2026
- **cf_clearance**: não usa (cookie: -; provider: `-`)
- **Listagem (home)**: 20 links, 0 itens
- **Paginação**: `https://semtorrent.com/2/` — 0 links, 0 itens
- **Item de amostra**: `https://semtorrent.com/desenho/garfield-1a-temporada/`
- **Campos do item**: `imdb_id`, `languages`, `magnet_uris`, `provider_slug`, `provider_url`, `qualitys`, `raw_title`, `translated_title`, `year`

**Pendências**

- a página 2 (https://semtorrent.com/2/) não gerou links nem item
    - correção sugerida: conferir o formato real da paginação no HTML e ajustar `page_url`

## hdrtorrents

- **Estado**: ok
- **base_url**: `https://hdrtorrents.net`
- **URL final**: `https://hdrtorrents.net/`
- **Resposta**: 200 — Challenge not detected!
- **Título**: HDR Torrents - Filmes e Séries Torrent em Alta Definição 2026
- **cf_clearance**: não usa (cookie: -; provider: `-`)
- **Listagem (home)**: 20 links, 0 itens
- **Paginação**: `https://hdrtorrents.net/pagina/2/` — 20 links, 0 itens
- **Item de amostra**: `https://hdrtorrents.net/12-encontros-antes-do-natal-torrent-download/`
- **Campos do item**: `languages`, `magnet_uris`, `provider_slug`, `provider_url`, `qualitys`, `raw_title`, `title`, `translated_title`, `year`

**Pendências**

- nenhuma

---

Para atualizar este relatório:

```bash
poetry run python .agents/skills/provider-scan/scripts/scan.py
```

