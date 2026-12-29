---
title: "Status dos providers"
updated_at: 2026-12-29
generated_by: betor-provider-scan
---

| Provider | Estado | Atualizado em | Pendências |
|---|---|---|---|
| `comando-torrents` | ok | 2026-12-29 | 0 |
| `bludv` | ok | 2026-12-29 | 0 |
| `torrent-dos-filmes` | ok | 2026-12-29 | 0 |
| `starck-filmes` | ok | 2026-12-29 | 0 |
| `rede-torrent` | ok | 2026-12-29 | 0 |
| `sem-torrent` | ok | 2026-12-29 | 0 |
| `hdrtorrents` | ok | 2026-12-29 | 0 |

## comando-torrents

- **Estado**: ok
- **base_url**: `https://comando1.com`
- **Atualizado em**: 2026-12-29
- **URL final**: `https://comando1.com/`
- **Resposta**: 200 — Challenge not detected!
- **Título**: Comando Torrents Filmes via Torrent – ComandoTorrents
- **cf_clearance**: não observado nesta execução (cookie: -; provider: `.comando1.com`)
- **Listagem (home)**: 29 links, 0 itens
- **Paginação**: `https://comando1.com/page/2/` — 12 links, 0 itens
- **Busca**: `https://comando1.com/search/luta/` — 12 links, 0 itens
- **Busca (página 2)**: `https://comando1.com/search/luta/page/2/` — 12 links, 0 itens
- **Item de amostra**: `https://comando1.com/a-odisseia-torrent-2026-dual-audio-dublado-1080p/`
- **Campos do item**: `imdb_id`, `languages`, `magnet_uris`, `provider_slug`, `provider_url`, `qualitys`, `raw_title`, `title`, `translated_title`, `year`

**Pendências**

- nenhuma

## bludv

- **Estado**: ok
- **base_url**: `https://bludv4.com`
- **Atualizado em**: 2026-12-29
- **URL final**: `https://bludv4.com/`
- **Resposta**: 200 — Challenge not detected!
- **Título**: BLUDV FILMES | Baixar Filmes e Séries Torrent Dublados, Animes Torrent
- **cf_clearance**: não observado nesta execução (cookie: -; provider: `.bludv4.com`)
- **Listagem (home)**: 7 links, 0 itens
- **Paginação**: `https://bludv4.com/page/2/` — 7 links, 0 itens
- **Busca**: `https://bludv4.com/?s=luta` — 7 links, 0 itens
- **Busca (página 2)**: `https://bludv4.com/page/2/?s=luta` — 7 links, 0 itens
- **Item de amostra**: `https://bludv4.com/batman-a-queda-do-morcego-parte-2-a-missao-torrent-2026-web-dl-1080p-dual-audio/`
- **Campos do item**: `imdb_id`, `languages`, `magnet_uris`, `provider_slug`, `provider_url`, `qualitys`, `raw_title`, `title`, `translated_title`, `year`

**Pendências**

- nenhuma

## torrent-dos-filmes

- **Estado**: ok
- **base_url**: `https://torrentdosfilmes-v2.xyz/?s`
- **Atualizado em**: 2026-12-29
- **URL final**: `https://torrentdosfilmes-v2.xyz/?s`
- **Resposta**: 200 — Challenge not detected!
- **Título**: Você pesquisou por - Torrent dos Filmes TorrentDosFilmes - Filmes e Series Via Torrent
- **cf_clearance**: ok (cookie: `.torrentdosfilmes-v2.xyz`; provider: `.torrentdosfilmes-v2.xyz`)
- **Listagem (home)**: 8 links, 0 itens
- **Paginação**: `https://torrentdosfilmes-v2.xyz/page/2/?s` — 8 links, 0 itens
- **Busca**: `https://torrentdosfilmes-v2.xyz/?s=luta` — 8 links, 0 itens
- **Busca (página 2)**: `https://torrentdosfilmes-v2.xyz/page/2/?s=luta` — 8 links, 0 itens
- **Item de amostra**: `https://torrentdosfilmes-v2.xyz/batman-a-queda-do-morcego-parte-2-torrent-2026-dual-audio-5-1-web-dl-1080p/`
- **Campos do item**: `imdb_id`, `languages`, `magnet_uris`, `provider_slug`, `provider_url`, `qualitys`, `raw_title`, `title`, `translated_title`, `year`

**Pendências**

- nenhuma

**Pendências aceitas**

- a `base_url` carrega query string (`https://torrentdosfilmes-v2.xyz/?s`), então o spider começa numa página de busca e não na home do site; a home de verdade (https://torrentdosfilmes-v2.xyz/) gera 0 link(s) e 1 item(ns) com o spider atual, embora o HTML dela tenha 70 link(s) de item
    - observação: A `base_url` carrega `?s` de propósito: a home do site não entrega a listagem no markup que o `parse` do spider reconhece (ele cai em `parse_item`), enquanto a busca sem termo (`/?s`) devolve a listagem paginada com `wp-pagenavi` e os posts `post green`/`post blue`. Como `page_url` e as duas URLs de busca já derivam desse mesmo formato, manter as URLs como estão deixa a spider com um único caminho de listagem; apontar a `base_url` para a home exigiria um segundo seletor, usado só por ela.

## starck-filmes

- **Estado**: ok
- **base_url**: `https://starckfilmes-v39.com`
- **Atualizado em**: 2026-12-29
- **URL final**: `https://starckfilmes-v39.com/`
- **Resposta**: 200 — Challenge not detected!
- **Título**: Starck Filmes - Página 1 | Baixe Filmes e Séries Torrent Dublados e Legendados
- **cf_clearance**: não usa (cookie: -; provider: `-`)
- **Listagem (home)**: 32 links, 0 itens
- **Paginação**: `https://starckfilmes-v39.com/page/2/` — 32 links, 0 itens
- **Busca**: `https://starckfilmes-v39.com/?s=luta` — 32 links, 0 itens
- **Busca (página 2)**: `https://starckfilmes-v39.com/page/2/?s=luta` — 3 links, 0 itens
- **Item de amostra**: `https://starckfilmes-v39.com/catalog/12-12-12-1-temporada-2026-13-11-2026/`
- **Campos do item**: `languages`, `magnet_uris`, `provider_slug`, `provider_url`, `raw_title`, `title`, `year`

**Pendências**

- nenhuma

## rede-torrent

- **Estado**: ok
- **base_url**: `https://redestorrents.com`
- **Atualizado em**: 2026-12-29
- **URL final**: `https://redestorrents.com/`
- **Resposta**: 200 — Challenge not detected!
- **Título**: Catálogo Torrent – Filmes e Séries em Alta Definição 2026
- **cf_clearance**: não usa (cookie: -; provider: `-`)
- **Listagem (home)**: 20 links, 0 itens
- **Paginação**: `https://redestorrents.com/pagina/2/` — 20 links, 0 itens
- **Busca**: `https://redestorrents.com/index.php?s=luta` — 20 links, 0 itens
- **Busca (página 2)**: `https://redestorrents.com/pagina/2/?s=luta` — 20 links, 0 itens
- **Item de amostra**: `https://redestorrents.com/aleluia-enquanto-durar-torrent-dublado-dual-audio-legendado-download/`
- **Campos do item**: `imdb_id`, `languages`, `magnet_uris`, `provider_slug`, `provider_url`, `qualitys`, `raw_title`, `translated_title`, `year`

**Pendências**

- nenhuma

## sem-torrent

- **Estado**: ok
- **base_url**: `https://semtorrent.com`
- **Atualizado em**: 2026-12-29
- **URL final**: `https://semtorrent.com/`
- **Resposta**: 200 — Challenge not detected!
- **Título**: Sem Torrent – Download de Filmes e Séries via Torrent em HD 2026
- **cf_clearance**: não usa (cookie: -; provider: `-`)
- **Listagem (home)**: 20 links, 0 itens
- **Paginação**: `https://semtorrent.com/pagina/2/` — 20 links, 0 itens
- **Busca**: `https://semtorrent.com/index.php?busca=luta` — 20 links, 0 itens
- **Busca (página 2)**: `https://semtorrent.com/pesquisa/luta/pagina/2/` — 20 links, 0 itens
- **Item de amostra**: `https://semtorrent.com/desenho/dragon-ball-super-beerus-1a-temporada/`
- **Campos do item**: `languages`, `magnet_uris`, `provider_slug`, `provider_url`, `qualitys`, `raw_title`, `translated_title`, `year`

**Pendências**

- nenhuma

## hdrtorrents

- **Estado**: ok
- **base_url**: `https://hdrtorrents.net`
- **Atualizado em**: 2026-12-29
- **URL final**: `https://hdrtorrents.net/`
- **Resposta**: 200 — Challenge not detected!
- **Título**: HDR Torrents - Filmes e Séries Torrent em Alta Definição 2026
- **cf_clearance**: não usa (cookie: -; provider: `-`)
- **Listagem (home)**: 20 links, 0 itens
- **Paginação**: `https://hdrtorrents.net/pagina/2/` — 20 links, 0 itens
- **Busca**: `https://hdrtorrents.net/index.php?busca=luta` — 20 links, 0 itens
- **Busca (página 2)**: `https://hdrtorrents.net/pesquisa/luta/pagina/2/` — 20 links, 0 itens
- **Item de amostra**: `https://hdrtorrents.net/aleluia-enquanto-durar-torrent-download/`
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
        "base_url": "https://comando1.com",
        "atualizado_em": "2026-12-29",
        "url_final": "https://comando1.com/",
        "status_http": 200,
        "mensagem": "Challenge not detected!",
        "titulo": "Comando Torrents Filmes via Torrent – ComandoTorrents",
        "redirect": false,
        "cf_cookie": [],
        "cf_configurado": ".comando1.com",
        "cf_situacao": "não observado nesta execução",
        "home_links": 29,
        "home_itens": 0,
        "pagina2_url": "https://comando1.com/page/2/",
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
        "busca_qs": "luta",
        "busca_url": "https://comando1.com/search/luta/",
        "busca_links": 12,
        "busca_itens": 0,
        "busca2_url": "https://comando1.com/search/luta/page/2/",
        "busca2_links": 12,
        "busca2_itens": 0,
        "pendencias": []
    },
    {
        "provider": "bludv",
        "base_url": "https://bludv4.com",
        "atualizado_em": "2026-12-29",
        "url_final": "https://bludv4.com/",
        "status_http": 200,
        "mensagem": "Challenge not detected!",
        "titulo": "BLUDV FILMES | Baixar Filmes e Séries Torrent Dublados, Animes Torrent",
        "redirect": false,
        "cf_cookie": [],
        "cf_configurado": ".bludv4.com",
        "cf_situacao": "não observado nesta execução",
        "home_links": 7,
        "home_itens": 0,
        "pagina2_url": "https://bludv4.com/page/2/",
        "pagina2_links": 7,
        "pagina2_itens": 0,
        "amostra_url": "https://bludv4.com/batman-a-queda-do-morcego-parte-2-a-missao-torrent-2026-web-dl-1080p-dual-audio/",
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
        "busca_qs": "luta",
        "busca_url": "https://bludv4.com/?s=luta",
        "busca_links": 7,
        "busca_itens": 0,
        "busca2_url": "https://bludv4.com/page/2/?s=luta",
        "busca2_links": 7,
        "busca2_itens": 0,
        "pendencias": []
    },
    {
        "provider": "torrent-dos-filmes",
        "base_url": "https://torrentdosfilmes-v2.xyz/?s",
        "atualizado_em": "2026-12-29",
        "url_final": "https://torrentdosfilmes-v2.xyz/?s",
        "status_http": 200,
        "mensagem": "Challenge not detected!",
        "titulo": "Você pesquisou por - Torrent dos Filmes TorrentDosFilmes - Filmes e Series Via Torrent",
        "redirect": false,
        "cf_cookie": [
            ".torrentdosfilmes-v2.xyz"
        ],
        "cf_configurado": ".torrentdosfilmes-v2.xyz",
        "cf_situacao": "ok",
        "home_links": 8,
        "home_itens": 0,
        "pagina2_url": "https://torrentdosfilmes-v2.xyz/page/2/?s",
        "pagina2_links": 8,
        "pagina2_itens": 0,
        "amostra_url": "https://torrentdosfilmes-v2.xyz/batman-a-queda-do-morcego-parte-2-torrent-2026-dual-audio-5-1-web-dl-1080p/",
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
        "busca_qs": "luta",
        "busca_url": "https://torrentdosfilmes-v2.xyz/?s=luta",
        "busca_links": 8,
        "busca_itens": 0,
        "busca2_url": "https://torrentdosfilmes-v2.xyz/page/2/?s=luta",
        "busca2_links": 8,
        "busca2_itens": 0,
        "pendencias": [
            {
                "descricao": "a `base_url` carrega query string (`https://torrentdosfilmes-v2.xyz/?s`), então o spider começa numa página de busca e não na home do site; a home de verdade (https://torrentdosfilmes-v2.xyz/) gera 0 link(s) e 1 item(ns) com o spider atual, embora o HTML dela tenha 70 link(s) de item",
                "correcao": "apontar `base_url` para a home do site (sem query) e corrigir `parse`/`parse_page`, que não reconhecem a listagem; busca continua em `search_url`/`search_page_url`",
                "chave": "base_url-query",
                "observacao": "A `base_url` carrega `?s` de propósito: a home do site não entrega a listagem no markup que o `parse` do spider reconhece (ele cai em `parse_item`), enquanto a busca sem termo (`/?s`) devolve a listagem paginada com `wp-pagenavi` e os posts `post green`/`post blue`. Como `page_url` e as duas URLs de busca já derivam desse mesmo formato, manter as URLs como estão deixa a spider com um único caminho de listagem; apontar a `base_url` para a home exigiria um segundo seletor, usado só por ela."
            }
        ]
    },
    {
        "provider": "starck-filmes",
        "base_url": "https://starckfilmes-v39.com",
        "atualizado_em": "2026-12-29",
        "url_final": "https://starckfilmes-v39.com/",
        "status_http": 200,
        "mensagem": "Challenge not detected!",
        "titulo": "Starck Filmes - Página 1 | Baixe Filmes e Séries Torrent Dublados e Legendados",
        "redirect": false,
        "cf_cookie": [],
        "cf_configurado": null,
        "cf_situacao": "não usa",
        "home_links": 32,
        "home_itens": 0,
        "pagina2_url": "https://starckfilmes-v39.com/page/2/",
        "pagina2_links": 32,
        "pagina2_itens": 0,
        "amostra_url": "https://starckfilmes-v39.com/catalog/12-12-12-1-temporada-2026-13-11-2026/",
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
        "busca_qs": "luta",
        "busca_url": "https://starckfilmes-v39.com/?s=luta",
        "busca_links": 32,
        "busca_itens": 0,
        "busca2_url": "https://starckfilmes-v39.com/page/2/?s=luta",
        "busca2_links": 3,
        "busca2_itens": 0,
        "pendencias": []
    },
    {
        "provider": "rede-torrent",
        "base_url": "https://redestorrents.com",
        "atualizado_em": "2026-12-29",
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
        "amostra_url": "https://redestorrents.com/aleluia-enquanto-durar-torrent-dublado-dual-audio-legendado-download/",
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
        "busca_qs": "luta",
        "busca_url": "https://redestorrents.com/index.php?s=luta",
        "busca_links": 20,
        "busca_itens": 0,
        "busca2_url": "https://redestorrents.com/pagina/2/?s=luta",
        "busca2_links": 20,
        "busca2_itens": 0,
        "pendencias": []
    },
    {
        "provider": "sem-torrent",
        "base_url": "https://semtorrent.com",
        "atualizado_em": "2026-12-29",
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
        "pagina2_url": "https://semtorrent.com/pagina/2/",
        "pagina2_links": 20,
        "pagina2_itens": 0,
        "amostra_url": "https://semtorrent.com/desenho/dragon-ball-super-beerus-1a-temporada/",
        "amostra_origem": "home",
        "amostra_campos": [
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
        "busca_qs": "luta",
        "busca_url": "https://semtorrent.com/index.php?busca=luta",
        "busca_links": 20,
        "busca_itens": 0,
        "busca2_url": "https://semtorrent.com/pesquisa/luta/pagina/2/",
        "busca2_links": 20,
        "busca2_itens": 0,
        "pendencias": []
    },
    {
        "provider": "hdrtorrents",
        "base_url": "https://hdrtorrents.net",
        "atualizado_em": "2026-12-29",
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
        "amostra_url": "https://hdrtorrents.net/aleluia-enquanto-durar-torrent-download/",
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
        "busca_qs": "luta",
        "busca_url": "https://hdrtorrents.net/index.php?busca=luta",
        "busca_links": 20,
        "busca_itens": 0,
        "busca2_url": "https://hdrtorrents.net/pesquisa/luta/pagina/2/",
        "busca2_links": 20,
        "busca2_itens": 0,
        "pendencias": []
    }
]
-->

