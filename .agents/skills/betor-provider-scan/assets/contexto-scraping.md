# Contexto: como o scraping do BeTor funciona

Conhecimento de referência para interpretar qualquer achado do `scan.py`.
Sem casos concretos: os exemplos usam `provider.tld`.

## Fluxo

```
API: POST /v1/scrape {deep, q}
-> ScrapeService
-> Scrapyd: POST /schedule.json
-> spider (betor_scrapy) roda dentro do container scrapyd, a partir do egg publicado
-> RawItemsPipeline -> MongoDB raw_items
-> JobMonitorResultsPipeline -> contadores do job monitor
```

Consequências que mudam o diagnóstico:

- **Nada roda no processo da API.** A API só agenda. Código novo só tem efeito
    depois de republicar o egg no Scrapyd.
- **`raw_items` é o primeiro lugar onde a falha aparece.** O enriquecimento
    (`ProcessRawItemService` no `celery-worker-items`, além de IMDb/TMDB, idiomas
    e torrents em outros workers) é etapa posterior: item estranho em `raw_items`
    é spider; item ausente lá é spider que não coletou.
- **Job monitor** conta o que o spider fez; `0 items` com job concluído (e não
    falho) é o sintoma clássico de "seletor/URL errados, sem erro de rede".
- **HTTP cache no Redis** (`HTTPCACHE_ENABLED=True`, `HTTPCACHE_EXPIRATION_SECS`
    padrão de 4h, storage `RedisCacheStorage`, policy `BetorHTTPCachePolicy`):
    "não vejo request nenhuma" costuma ser cache, não spider. O cache também só
    ignora resposta de erro em `HTTPCACHE_IGNORE_HTTP_CODES` (padrão: `500`), então
    um `404`/`403` pode ficar guardado.
- **FlareSolverr** resolve desafio Cloudflare e é quem alimenta o cache de
    `cf_clearance` por domínio. Sem ele (ou sem Redis), o spider cai em
    requisição direta e leva bloqueio.

## Mapa dos arquivos

| Caminho | Papel |
|---|---|
| `betor/providers/<slug>.py` | `Provider`: `base_url`, `page_url`, `search_url`, `search_page_url`, `append_domains`, `cf_clearance_domain` |
| `betor/providers/__init__.py` | `PROVIDERS`, `ProviderSlug`, `__all__` — fonte de verdade dos slugs |
| `betor_scrapy/spiders/` | um módulo por provider (`<slug_com_underscore>.py`); a lista vigente está em `PROVIDERS.md` |
| `betor/providers/provider.py` | `Provider.domains` = netloc de `base_url` + `append_domains`; `get_page_url`, `get_search_url` |
| `betor_scrapy/spiders/<slug>.py` | Spider (`name == provider.slug`): `parse`, `parse_page`, `parse_item` |
| `betor_scrapy/spiders/provider_spider.py` | Base: injeta `deep`/`q` e monta as páginas via `page_url` |
| `betor_scrapy/spiders/mixins.py` | Mixins de extração (`TitleJSONLDMixin` / JSON-LD) |
| `betor_scrapy/loaders.py` | `ProviderLoader`: adiciona `provider_slug`/`provider_url`, processa campos |
| `betor_scrapy/processors.py` | Processadores de campo (título, idioma, qualidade, ano, IMDb) |
| `betor_scrapy/pipelines/` | `RawItemsPipeline`, `JobMonitorResultsPipeline` |
| `betor_scrapy/middlewares/` | Cloudflare (`CloudflareDownloaderMiddleware`, `CloudflareDownloaderResponseMiddleware`), `UARotatorMiddleware` |
| `betor_scrapy/extensions/` | `FlareSolverrExtension` (sessões + cache de clearance), extensões de provider |
| `betor_scrapy/httpcache/` | Storage Redis e policy do cache |
| `betor_scrapy/settings.py` | Pipelines, middlewares, cache, UAs, stats |
| `scrapy.cfg` / `scrapyd.conf` / `Makefile` | Deploy do egg e configuração do Scrapyd |

## Contratos que não podem quebrar

- O **slug** é contrato público: aparece em `ProviderSlug`, no `provider_slug`
    dos itens e nos job monitors. Trocar domínio **não** muda slug.
- `Provider.domains` alimenta `allowed_domains` do spider: um host que sai de
    `append_domains` deixa de ser seguível.
- `ProviderSpider.start()` usa `provider.get_page_url(page_n)`; o template
    `page_url` é o que define a paginação real do provider.
- `page_url`/`search_url` que **hardcodam** o host (em vez de `{base_url}`)
    mentem sobre o domínio vigente.

## Portas e variáveis úteis

| Item | Padrão |
|---|---|
| Scrapyd | `localhost:6800` (`SCRAPYD_BASE_URL`), projeto `betor_scrapy` |
| API | `localhost:8000/docs`, rotas sob `/v1` |
| Nginx (torrents, items-data) | `localhost:8001` |
| FlareSolverr | `FLARESOLVERR_BASE_URL` (obrigatório para os scripts) |
| Redis | `DATABASE_REDIS_URL`; broker/celery em `BETOR_CELERY_BROKER_URL` |
| MongoDB | `DATABASE_MONGO_DB_CONNECTION_URI` |
| Sessões do FlareSolverr | `FLARESOLVERR_MAX_SESSIONS` (default 1 — spiders serializam) |

## Ordem de investigação (do mais barato ao mais caro)

1. O domínio mudou? (redirect descoberto pelo FlareSolverr)
2. O `cf_clearance_domain` ainda é o domínio do cookie?
3. A listagem e a paginação produzem links? (`scrapy parse`)
4. O item isolado sai completo? (campos esperados presentes)
5. O egg publicado é o atual? (`make scrapyd-egg` + deploy; sem isso o Scrapyd
    roda o código antigo)
6. O problema é de enriquecimento (depois do `raw_items`)?

Só depois disso faz sentido mexer em seletor: cada passo acima é mais barato do
que reescrever XPath.
