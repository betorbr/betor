---
title: "Status dos providers"
updated_at: 2026-12-26
generated_by: betor-provider-scan
---

| Provider | Estado | Atualizado em | Pendências |
|---|---|---|---|
| `comando-torrents` | atenção | 2026-12-26 | 1 |
| `bludv` | quebrado | 2026-12-26 | 3 |
| `torrent-dos-filmes` | atenção | 2026-12-26 | 2 |
| `starck-filmes` | ok | 2026-12-26 | 0 |
| `rede-torrent` | ok | 2026-12-26 | 0 |
| `sem-torrent` | atenção | 2026-12-26 | 1 |
| `hdrtorrents` | ok | 2026-12-26 | 0 |

## comando-torrents

- **Estado**: atenção
- **base_url**: `https://comando1.com/`
- **Atualizado em**: 2026-12-26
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
- **Atualizado em**: 2026-12-26
- **URL final**: `https://bludv4.com/`
- **Resposta**: 200 — Challenge not detected!
- **Título**: BLUDV FILMES | Baixar Filmes e Séries Torrent Dublados, Animes Torrent
- **cf_clearance**: não observado nesta execução (cookie: -; provider: `.bludv4.com`)
- **Listagem (home)**: 0 links, 1 itens (o HTML tem 27 link(s) de item)
- **Paginação**: `https://bludv4.com/page/2/` — 0 links, 1 itens
- **Item de amostra**: `https://bludv4.com/ben-hur-a-serie-1a-temporada-torrent-2026-web-dl-1080p-nacional/` (URL tirada do HTML da home; a listagem não devolveu links)
- **Campos do item**: `magnet_uris`, `provider_slug`, `provider_url`

**Pendências**

- a home não gerou links de item (seletor de listagem não casou); o HTML da home tem 27 link(s) de item, então o dado está lá e o XPath é que não casa; como o `parse` não reconheceu a listagem, a home caiu em `parse_item` e virou um item
    - correção sugerida: revisar a condição de `parse` (que separa listagem de item) e os XPath de `parse_page`; se o site trocou de tema, os seletores precisam ser refeitos
- a página 2 (https://bludv4.com/page/2/) também foi parseada como item: o `parse` não reconhece listagem em nenhuma das duas páginas
    - correção sugerida: corrigir primeiro a listagem (condição de `parse` e XPath de `parse_page`); o problema não está no template de `page_url`
- item de amostra saiu parcial (sem raw_title) (URL tirada do HTML da home, já que a listagem não devolveu links)
    - correção sugerida: revisar os XPath de `parse_item` — quando falta conteúdo mas os magnetes vêm, o tema mudou só na parte de informações

## torrent-dos-filmes

- **Estado**: atenção
- **base_url**: `https://torrentdosfilmes-v2.xyz/?s`
- **Atualizado em**: 2026-12-26
- **URL final**: `https://torrentdosfilmes-v2.xyz/?s`
- **Resposta**: 200 — Challenge not detected!
- **Título**: Você pesquisou por - Torrent dos Filmes TorrentDosFilmes - Filmes e Series Via Torrent
- **cf_clearance**: site exige, provider não declara (cookie: `.torrentdosfilmes-v2.xyz`; provider: `-`)
- **Listagem (home)**: 8 links, 0 itens
- **Paginação**: `https://torrentdosfilmes-v2.xyz/page/2/?s` — 8 links, 0 itens
- **Item de amostra**: `https://torrentdosfilmes-v2.xyz/dexter-ressurreicao-2a-temporada-torrent-2026-dual-audio-5-1-web-dl-1080p/`
- **Campos do item**: `imdb_id`, `magnet_uris`, `provider_slug`, `provider_url`, `raw_title`

**Pendências**

- a `base_url` carrega query string (`https://torrentdosfilmes-v2.xyz/?s`), então o spider começa numa página de busca e não na home do site; a home de verdade (https://torrentdosfilmes-v2.xyz/) gera 0 link(s) e 1 item(ns) com o spider atual, embora o HTML dela tenha 70 link(s) de item
    - correção sugerida: apontar `base_url` para a home do site (sem query) e corrigir `parse`/`parse_page`, que não reconhecem a listagem; busca continua em `search_url`/`search_page_url`
- o site distribui cookie `cf_clearance` (.torrentdosfilmes-v2.xyz) mas o provider não declara `cf_clearance_domain`
    - correção sugerida: declarar `cf_clearance_domain` com o `domain` do cookie para usar a via 'clearance em cache' (decisão de produto: sem isso todo request passa pelo FlareSolverr)

## starck-filmes

- **Estado**: ok
- **base_url**: `https://starckfilmes-v37.com`
- **Atualizado em**: 2026-12-26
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
- **Atualizado em**: 2026-12-26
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
- **Atualizado em**: 2026-12-26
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
- **Atualizado em**: 2026-12-26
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
poetry run python .agents/skills/betor-provider-scan/scripts/scan.py
```

<!-- betor-provider-scan-data
[
    {
        "provider": "comando-torrents",
        "base_url": "https://comando1.com/",
        "atualizado_em": "2026-12-26",
        "url_final": "https://comando1.com/",
        "status_http": 200,
        "mensagem": "Challenge not detected!",
        "titulo": "Comando Torrents Filmes via Torrent – ComandoTorrents",
        "redirect": false,
        "cf_cookie": [],
        "cf_configurado": ".comando1.com",
        "cf_situacao": "não observado nesta execução",
        "home_links": 28,
        "home_itens": 0,
        "pagina2_url": "https://comando1.com//page/2/",
        "pagina2_links": 12,
        "pagina2_itens": 0,
        "amostra_url": "https://comando1.com/a-odisseia-torrent-2026-dual-audio-dublado-1080p/",
        "amostra_origem": "home",
        "amostra_campos": [
            "imdb_id",
            "languages",
            "magnet_uris",
            "provider_slug",
            "provider_url",
            "qualitys",
            "raw_title",
            "title",
            "translated_title",
            "year"
        ],
        "amostra_faltando": [],
        "home_html_candidatos": null,
        "pendencias": [
            {
                "descricao": "o `page_url` gera barra duplicada (https://comando1.com//page/2/)",
                "correcao": "remover a barra final de `base_url` (o template já tem `/`)"
            }
        ]
    },
    {
        "provider": "bludv",
        "base_url": "https://bludv4.com",
        "atualizado_em": "2026-12-26",
        "url_final": "https://bludv4.com/",
        "status_http": 200,
        "mensagem": "Challenge not detected!",
        "titulo": "BLUDV FILMES | Baixar Filmes e Séries Torrent Dublados, Animes Torrent",
        "redirect": false,
        "cf_cookie": [],
        "cf_configurado": ".bludv4.com",
        "cf_situacao": "não observado nesta execução",
        "home_links": 0,
        "home_itens": 1,
        "pagina2_url": "https://bludv4.com/page/2/",
        "pagina2_links": 0,
        "pagina2_itens": 1,
        "amostra_url": "https://bludv4.com/ben-hur-a-serie-1a-temporada-torrent-2026-web-dl-1080p-nacional/",
        "amostra_origem": "html",
        "amostra_campos": [
            "magnet_uris",
            "provider_slug",
            "provider_url"
        ],
        "amostra_faltando": [
            "raw_title"
        ],
        "home_html_candidatos": 27,
        "pendencias": [
            {
                "descricao": "a home não gerou links de item (seletor de listagem não casou); o HTML da home tem 27 link(s) de item, então o dado está lá e o XPath é que não casa; como o `parse` não reconheceu a listagem, a home caiu em `parse_item` e virou um item",
                "correcao": "revisar a condição de `parse` (que separa listagem de item) e os XPath de `parse_page`; se o site trocou de tema, os seletores precisam ser refeitos"
            },
            {
                "descricao": "a página 2 (https://bludv4.com/page/2/) também foi parseada como item: o `parse` não reconhece listagem em nenhuma das duas páginas",
                "correcao": "corrigir primeiro a listagem (condição de `parse` e XPath de `parse_page`); o problema não está no template de `page_url`"
            },
            {
                "descricao": "item de amostra saiu parcial (sem raw_title) (URL tirada do HTML da home, já que a listagem não devolveu links)",
                "correcao": "revisar os XPath de `parse_item` — quando falta conteúdo mas os magnetes vêm, o tema mudou só na parte de informações"
            }
        ]
    },
    {
        "provider": "torrent-dos-filmes",
        "base_url": "https://torrentdosfilmes-v2.xyz/?s",
        "atualizado_em": "2026-12-26",
        "url_final": "https://torrentdosfilmes-v2.xyz/?s",
        "status_http": 200,
        "mensagem": "Challenge not detected!",
        "titulo": "Você pesquisou por - Torrent dos Filmes TorrentDosFilmes - Filmes e Series Via Torrent",
        "redirect": false,
        "cf_cookie": [
            ".torrentdosfilmes-v2.xyz"
        ],
        "cf_configurado": null,
        "cf_situacao": "site exige, provider não declara",
        "home_links": 8,
        "home_itens": 0,
        "pagina2_url": "https://torrentdosfilmes-v2.xyz/page/2/?s",
        "pagina2_links": 8,
        "pagina2_itens": 0,
        "amostra_url": "https://torrentdosfilmes-v2.xyz/dexter-ressurreicao-2a-temporada-torrent-2026-dual-audio-5-1-web-dl-1080p/",
        "amostra_origem": "home",
        "amostra_campos": [
            "imdb_id",
            "magnet_uris",
            "provider_slug",
            "provider_url",
            "raw_title"
        ],
        "amostra_faltando": [],
        "home_html_candidatos": null,
        "pendencias": [
            {
                "descricao": "a `base_url` carrega query string (`https://torrentdosfilmes-v2.xyz/?s`), então o spider começa numa página de busca e não na home do site; a home de verdade (https://torrentdosfilmes-v2.xyz/) gera 0 link(s) e 1 item(ns) com o spider atual, embora o HTML dela tenha 70 link(s) de item",
                "correcao": "apontar `base_url` para a home do site (sem query) e corrigir `parse`/`parse_page`, que não reconhecem a listagem; busca continua em `search_url`/`search_page_url`"
            },
            {
                "descricao": "o site distribui cookie `cf_clearance` (.torrentdosfilmes-v2.xyz) mas o provider não declara `cf_clearance_domain`",
                "correcao": "declarar `cf_clearance_domain` com o `domain` do cookie para usar a via 'clearance em cache' (decisão de produto: sem isso todo request passa pelo FlareSolverr)"
            }
        ]
    },
    {
        "provider": "starck-filmes",
        "base_url": "https://starckfilmes-v37.com",
        "atualizado_em": "2026-12-26",
        "url_final": "https://starckfilmes-v37.com/",
        "status_http": 200,
        "mensagem": "Challenge not detected!",
        "titulo": "Starck Filmes - Página 1 | Baixe Filmes e Séries Torrent Dublados e Legendados",
        "redirect": false,
        "cf_cookie": [],
        "cf_configurado": null,
        "cf_situacao": "não usa",
        "home_links": 32,
        "home_itens": 0,
        "pagina2_url": "https://starckfilmes-v37.com/page/2/",
        "pagina2_links": 32,
        "pagina2_itens": 0,
        "amostra_url": "https://starckfilmes-v37.com/catalog/12-12-12-1-temporada-2026-13-11-2026/",
        "amostra_origem": "home",
        "amostra_campos": [
            "languages",
            "magnet_uris",
            "provider_slug",
            "provider_url",
            "raw_title",
            "title",
            "year"
        ],
        "amostra_faltando": [],
        "home_html_candidatos": null,
        "pendencias": []
    },
    {
        "provider": "rede-torrent",
        "base_url": "https://redestorrents.com",
        "atualizado_em": "2026-12-26",
        "url_final": "https://redestorrents.com/",
        "status_http": 200,
        "mensagem": "Challenge not detected!",
        "titulo": "Catálogo Torrent – Filmes e Séries em Alta Definição 2026",
        "redirect": false,
        "cf_cookie": [],
        "cf_configurado": null,
        "cf_situacao": "não usa",
        "home_links": 20,
        "home_itens": 0,
        "pagina2_url": "https://redestorrents.com/pagina/2/",
        "pagina2_links": 20,
        "pagina2_itens": 0,
        "amostra_url": "https://redestorrents.com/12-encontros-antes-do-natal-torrent-dublado-dual-audio-legendado-download/",
        "amostra_origem": "home",
        "amostra_campos": [
            "imdb_id",
            "languages",
            "magnet_uris",
            "provider_slug",
            "provider_url",
            "qualitys",
            "raw_title",
            "translated_title",
            "year"
        ],
        "amostra_faltando": [],
        "home_html_candidatos": null,
        "pendencias": []
    },
    {
        "provider": "sem-torrent",
        "base_url": "https://semtorrent.com",
        "atualizado_em": "2026-12-26",
        "url_final": "https://semtorrent.com/",
        "status_http": 200,
        "mensagem": "Challenge not detected!",
        "titulo": "Sem Torrent – Download de Filmes e Séries via Torrent em HD 2026",
        "redirect": false,
        "cf_cookie": [],
        "cf_configurado": null,
        "cf_situacao": "não usa",
        "home_links": 20,
        "home_itens": 0,
        "pagina2_url": "https://semtorrent.com/2/",
        "pagina2_links": 0,
        "pagina2_itens": 0,
        "amostra_url": "https://semtorrent.com/desenho/garfield-1a-temporada/",
        "amostra_origem": "home",
        "amostra_campos": [
            "imdb_id",
            "languages",
            "magnet_uris",
            "provider_slug",
            "provider_url",
            "qualitys",
            "raw_title",
            "translated_title",
            "year"
        ],
        "amostra_faltando": [],
        "home_html_candidatos": null,
        "pendencias": [
            {
                "descricao": "a página 2 (https://semtorrent.com/2/) não gerou links nem item",
                "correcao": "conferir o formato real da paginação no HTML e ajustar `page_url`"
            }
        ]
    },
    {
        "provider": "hdrtorrents",
        "base_url": "https://hdrtorrents.net",
        "atualizado_em": "2026-12-26",
        "url_final": "https://hdrtorrents.net/",
        "status_http": 200,
        "mensagem": "Challenge not detected!",
        "titulo": "HDR Torrents - Filmes e Séries Torrent em Alta Definição 2026",
        "redirect": false,
        "cf_cookie": [],
        "cf_configurado": null,
        "cf_situacao": "não usa",
        "home_links": 20,
        "home_itens": 0,
        "pagina2_url": "https://hdrtorrents.net/pagina/2/",
        "pagina2_links": 20,
        "pagina2_itens": 0,
        "amostra_url": "https://hdrtorrents.net/12-encontros-antes-do-natal-torrent-download/",
        "amostra_origem": "home",
        "amostra_campos": [
            "languages",
            "magnet_uris",
            "provider_slug",
            "provider_url",
            "qualitys",
            "raw_title",
            "title",
            "translated_title",
            "year"
        ],
        "amostra_faltando": [],
        "home_html_candidatos": null,
        "pendencias": []
    }
]
-->

