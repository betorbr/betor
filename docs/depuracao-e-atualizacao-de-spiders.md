# Depuração e atualização de spiders

Documento vivo: reúne contexto e comandos úteis para investigar e consertar
spiders quebrados (site mudou o layout, Cloudflare mudou o desafio, provider
mudou de domínio, etc.).

> Regra do documento: todo comando aqui deve ser **copiável e verificado**
> (rodado pelo menos uma vez). Quando um comando exigir contexto (stack no ar,
> `.env` preenchido, egg publicado), o requisito vem logo acima dele.

> Este guia é a base da skill **`provider-scan`** (`.agents/skills/provider-scan/`),
> que empacota esses comandos em scripts e escreve o relatório `PROVIDERS.md` na
> raiz, com status e pendências de cada provider:
> `poetry run python .agents/skills/provider-scan/scripts/scan.py`
>
> Para diagnosticar um cenário (uma URL e o que ela deveria listar):
> `poetry run python .agents/skills/provider-scan/scripts/diagnostico.py --url <url> --esperado <url>`

---

## 1. Contexto: como o scraping funciona no BeTor

```
API: POST /v1/scrape {deep, q}
-> ScrapeService
-> Scrapyd: POST /schedule.json
-> Spider (betor_scrapy) roda dentro do container scrapyd
-> pipelines: RawItemsPipeline -> MongoDB raw_items
-> pipelines: JobMonitorResultsPipeline -> contadores do JobMonitor
```

- **Nada roda no processo da API.** A API só agenda no Scrapyd; o spider roda no
    container `scrapyd`, a partir do *egg* publicado. Código novo só tem efeito
    depois de um novo deploy do egg.
- **Scrapyd**: `http://localhost:6800` (container `scrapyd:6800`), projeto
    `betor_scrapy`. Configuração em `scrapyd.conf`, deploy em `scrapy.cfg`.
- **Resultado do spider** vira `raw_item` (pipeline) e é consumido depois pelo
    `celery-worker-items` (`ProcessRawItemService`) — erro de spider aparece
    primeiro em `raw_items`, o enriquecimento vem depois.
- **Cache HTTP** fica no Redis (`HTTPCACHE_ENABLED=True`, 4h, policy
    `BetorHTTPCachePolicy`). Cache "sujo" é uma das causas mais comuns de
    "o spider está quebrado mas não vejo requisição nenhuma".
- **Cloudflare** é tratado por `FlareSolverrExtension` +
    `CloudflareDownloaderMiddleware`, que reaproveitam `cf_clearance` por domínio
    (`cf_clearance_domain` do provider) via Redis. Domínio novo/alterado exige
    revisar esse campo no provider.

### Onde está o quê

| Caminho | Papel |
|---|---|
| `betor/providers/<slug>.py` | Definição do provider: `base_url`, `page_url`, `search_url`, `cf_clearance_domain` |
| `betor/providers/__init__.py` | `PROVIDERS` + `ProviderSlug` — fonte de verdade dos slugs |
| `betor_scrapy/spiders/<slug>.py` | Spider (`name == provider.slug`), XPath/seletores |
| `betor_scrapy/spiders/provider_spider.py` | Base: injeta `deep` e `q` e monta a URL de cada página |
| `betor_scrapy/spiders/mixins.py` | Mixins de extração (ex.: `TitleJSONLDMixin` / JSON-LD) |
| `betor_scrapy/loaders.py` / `processors.py` / `utils.py` | `ProviderLoader`, processadores de campo, `extract_fields` |
| `betor_scrapy/pipelines/` | `RawItemsPipeline`, `JobMonitorResultsPipeline` |
| `betor_scrapy/middlewares/` | Cloudflare (request/response), rotação de User-Agent |
| `betor_scrapy/extensions/` | `FlareSolverrExtension`, `UnlockBludvGateExtension` |
| `betor_scrapy/httpcache/` | Storage Redis + cache policy |
| `betor_scrapy/settings.py` | Settings do Scrapy (pipelines, middlewares, cache, UA, stats) |
| `scrapy.cfg` / `scrapyd.conf` / `Makefile` | Deploy do egg e configuração do Scrapyd |

### Providers e slugs

| Slug (`spider name`) | Módulo |
|---|---|
| `comando-torrents` | `betor_scrapy/spiders/comando_torrents.py` |
| `bludv` | `betor_scrapy/spiders/bludv.py` |
| `torrent-dos-filmes` | `betor_scrapy/spiders/torrent_dos_filmes.py` |
| `starck-filmes` | `betor_scrapy/spiders/starck_filmes.py` |
| `rede-torrent` | `betor_scrapy/spiders/rede_torrent.py` |
| `sem-torrent` | `betor_scrapy/spiders/sem_torrent.py` |
| `hdrtorrents` | `betor_scrapy/spiders/hdrtorrents.py` |

### Portas e variáveis que importam

| Item | Valor padrão |
|---|---|
| Scrapyd | `localhost:6800` (`SCRAPYD_BASE_URL`) |
| API | `localhost:8000/docs` (prefixo das rotas: `/v1`) |
| Nginx (torrents, items-data) | `localhost:8001` |
| FlareSolverr | `FLARESOLVERR_BASE_URL` (no `.env` atual: `https://flaresolverr.betor.top`) |
| Redis | `DATABASE_REDIS_URL` (broker/celery: `BETOR_CELERY_BROKER_URL`) |
| MongoDB | `DATABASE_MONGO_DB_CONNECTION_URI` |
| Sessions do FlareSolverr | `FLARESOLVERR_MAX_SESSIONS` (default 1 — spiders são serializados) |

### Fluxo típico ao atualizar um spider

0. **O domínio mudou?** Rode a varredura de [2.1](#21-descobrir-o-domínio-novo).
    Se sim, é só troca de URL → [2.2](#22-aplicar-a-troca-em-betorprovidersslugpy).
1. Reproduzir a falha isolada: `poetry run scrapy parse <url>` numa página de
    listagem e numa de item (3.2).
2. Inspecionar o HTML atual do provider (`curl` / FlareSolverr / cache).
3. Corrigir seletores no spider (ou o provider, se o problema for domínio/URL).
4. Publicar o egg de novo no Scrapyd.
5. Rodar de novo e conferir `raw_items` + `job_monitors`.

---

## 2. Providers que mudam apenas de URL (troca de domínio)

Vários providers são o **mesmo site em um domínio novo** (`bludv4.com`,
`starckfilmes-v37.com`, `comando1.com`, ...). Quando muda **só** o domínio, o
HTML e os seletores continuam iguais — o spider "quebra" só porque a URL não
resolve mais.

Sintoma típico: spider termina com `0 items` / `item_scraped_count: 0` enquanto
o site está no ar no domínio novo.

> Atenção: domínio novo **não** garante tema novo. Antes de celebrar a troca de
> URL, rode `scrapy parse` numa página de listagem e numa de item
> ([3.2](#32-scrapy-parse-testar-o-parse-de-uma-página)). O `bludv4.com` é o
> contraexemplo real: a URL mudou *e* o tema mudou (ver 3.2).

### 2.1 Descobrir o domínio novo

O FlareSolverr resolve o desafio Cloudflare e devolve duas informações úteis no
`solution`:

| Campo | Serve para |
|---|---|
| `solution.url` | URL **final, depois dos redirects** → `base_url` |
| `solution.cookies[]` onde `name == "cf_clearance"` | campo `domain` desse cookie → `cf_clearance_domain` |

Não vem em `solution.headers`: nos testes feitos com a instância do `.env`,
`headers` voltou vazio (`set-cookie` não é exposto). Os cookies são a fonte de
verdade — e é exatamente deles que
`CloudflareDownloaderResponseMiddleware` lê (`cookie["domain"]` vira a chave do
Redis).

Requisitos:

- `FLARESOLVERR_BASE_URL` definido no `.env` (se não estiver, **peça ao usuário**
    a URL da instância antes de continuar).
- Instância no ar: `curl -s "$FLARESOLVERR_BASE_URL/"` deve responder
    `{"msg": "FlareSolverr is ready!", ...}`.

Um provider (URL final e domínio do `cf_clearance`):

```bash
FS=$(grep '^FLARESOLVERR_BASE_URL' .env | cut -d= -f2-)
curl -s -X POST "$FS/v1" -H 'Content-Type: application/json' \
    -d '{"cmd":"request.get","url":"https://bludvfilmes2.xyz","maxTimeout":60000}' \
    | jq -r '.solution | "url: \(.url)\ncf_clearance_domain: \([.cookies[] | select(.name == "cf_clearance") | .domain] | join(", ") | if . == "" then "(ausente)" else . end)"'
# => url: https://bludv4.com/
# => cf_clearance_domain: (ausente)
```

Todos os providers de uma vez (lê `PROVIDERS`, então nunca fica desatualizado):

```bash
poetry run python - <<'PY'
import httpx

from betor.providers import PROVIDERS
from betor.settings import flaresolverr_settings

base_url = flaresolverr_settings.base_url
print("FlareSolverr:", base_url)
for provider in PROVIDERS:
    try:
        response = httpx.post(
            f"{base_url}/v1",
            json={"cmd": "request.get", "url": provider.base_url, "maxTimeout": 60000},
            timeout=180,
        )
        data = response.json()
        solution = data.get("solution") or {}
        final_url = solution.get("url") or data.get("message")
        cf_domains = [
            cookie["domain"]
            for cookie in solution.get("cookies") or []
            if cookie.get("name") == "cf_clearance"
        ]
        cf = ", ".join(cf_domains) or "-"
        current = provider.cf_clearance_domain or "-"
        note = "ok" if cf == "-" or current == cf else f"DIVERGE (provider={current})"
        print(f"{provider.slug:<20} {provider.base_url:<35} {final_url:<35} cf={cf:<20} {note}")
    except Exception as e:
        print(f"{provider.slug:<20} {provider.base_url:<35} ERRO {e}")
PY
```

Saída real (varredura completa):

```
FlareSolverr: https://flaresolverr.betor.top
comando-torrents     https://comando1.com/               https://comando1.com/               cf=-                    ok
bludv                https://bludv4.com                  https://bludv4.com/                 cf=-                    ok
torrent-dos-filmes   https://torrentdosfilmes-v2.xyz/?s  https://torrentdosfilmes-v2.xyz/?s  cf=.torrentdosfilmes-v2.xyz DIVERGE (provider=-)
starck-filmes        https://starckfilmes-v37.com        https://starckfilmes-v37.com/       cf=-                    ok
rede-torrent         https://redestorrents.com           https://redestorrents.com/          cf=-                    ok
sem-torrent          https://semtorrent.com              https://semtorrent.com/             cf=-                    ok
hdrtorrents          https://hdrtorrents.net             https://hdrtorrents.net/            cf=-                    ok
```

Leitura do resultado:

| Saída | Significado |
|---|---|
| URL igual à de entrada e `cf` igual ao provider | em dia |
| URL diferente | domínio novo → aplicar 2.2 |
| `cf` diferente do provider | `cf_clearance_domain` errado/ausente → aplicar 2.2 |
| `cf=-` (sem cookie) | o FlareSolverr não passou por desafio nesta chamada, então **não há valor para descobrir**; nada a mudar |
| `message`/`ERRO` de timeout, ou `Challenge not detected` ausente | problema de Cloudflare/FlareSolverr, não de domínio (ver 3.4) |

O caso `torrent-dos-filmes` da tabela acima é real e mostra as duas leituras: o
domínio está em dia, mas o site devolve cookie `cf_clearance` de domínio
`.torrentdosfilmes-v2.xyz` enquanto o provider não declara
`cf_clearance_domain` — ou seja, ele nunca tenta a via "clearance em cache" e
sempre passa pelo FlareSolverr. Declarar o campo (ou não) é decisão de produto;
o script só acusa a divergência.

### 2.2 Aplicar a troca em `betor/providers/<slug>.py`

Três campos, e só eles — o resto do provider não muda:

1. **`base_url`** → domínio novo.
2. **`append_domains`** → adicionar o host **antigo**, sem scheme e sem barra
    final (é `netloc`, não URL). Nunca remover os anteriores: o histórico de
    domínios é o que mantém `allowed_domains` e os links antigos funcionando.
3. **`cf_clearance_domain`** → o `domain` do cookie `cf_clearance` descoberto
    em 2.1 (ex.: `.bludv4.com`, **com** o ponto inicial quando o cookie vem
    assim). Não inventar `.<host>`: se a varredura não devolveu cookie, não há
    valor para descobrir — mantenha o que já está no provider.

Se `page_url`, `search_url` ou `search_page_url` **hardcodam** o domínio em vez
de usar `{base_url}` (ex.: `torrent_dos_filmes`), eles também precisam ser
atualizados — é o caso mais fácil de esquecer.

Antes/depois, exemplo real do `bludv`:

```python
# antes
bludv = Provider(
    "bludv",
    "https://bludvfilmes2.xyz",
    "{base_url}/page/{page}/",
    "{base_url}/?s={qs}",
    "{base_url}/page/{page}/?s={qs}",
    append_domains=[
        "bludv.net",
        # ...
        "bludvfilmes1.xyz",
    ],
    cf_clearance_domain=".bludvfilmes1.xyz",
)

# depois
bludv = Provider(
    "bludv",
    "https://bludv4.com",  # 1. domínio novo
    "{base_url}/page/{page}/",
    "{base_url}/?s={qs}",
    "{base_url}/page/{page}/?s={qs}",
    append_domains=[
        "bludv.net",
        # ...
        "bludvfilmes1.xyz",
        "bludvfilmes2.xyz",  # 2. antigo, sem scheme
    ],
    cf_clearance_domain=".bludv4.com",  # 3. descoberto em 2.1
)
```

O exemplo acima é o valor **descoberto**, não o esperado: em alguns momentos a
instância responde `Challenge not detected!` e não há cookie `cf_clearance` para
ler (foi o que aconteceu com o `bludv4.com` na primeira varredura). Nesse caso, o
valor continua sendo o padrão `.<host novo>` até uma varredura que devolva o
cookie; o que **não** pode é ficar apontando para o domínio antigo.

### 2.3 Verificar depois da troca

1. Rodar o comando de 2.1 de novo para o provider: a URL de entrada agora deve
    voltar igual (sem redirect).
2. `poetry run pytest tests` (existem testes de provider e de spider).
3. Publicar o egg (3.7) — **sem isso o Scrapyd continua rodando o código velho**.
4. Agendar o spider e conferir `raw_items` / `job_monitors` (3.5).

### 2.4 Armadilhas

- `append_domains` é `netloc`: `bludvfilmes2.xyz`, nunca
    `https://bludvfilmes2.xyz/`. `Provider.domains` faz
    `urlparse(base_url).netloc` + `append_domains` e isso alimenta
    `allowed_domains` do spider.
- `cf_clearance_domain` **é a chave do Redis** (`flaresolverr:cf_clearance:{domain}`),
    não um rótulo: `CloudflareDownloaderResponseMiddleware` grava com
    `cookie["domain"]` e `get_cf_clearance_session()` busca com o valor do
    provider. Se não bater **exatamente** (ponto inicial incluso, `.bludv4.com`
    vs `bludv4.com`), o `cf_clearance` existe mas nunca é usado e o spider cai
    sempre no FlareSolverr — mais lento, e `cf_downloader/solved_with_cf_clearance`
    fica em zero nos stats.
- Trocar o `base_url` **invalida o cache HTTP** do domínio (chave por URL), o que
    é desejado: você quer o HTML novo.
- O slug (`bludv`) **não muda** com a troca de domínio — ele é contrato público
    da API (`ProviderSlug`, `job_monitors`, `raw_items`). Só muda em caso de
    provider novo de verdade.
- **Domínio hardcoded fora do provider**: o `Provider` não é o único lugar com a
    URL. Procure antes de fechar o commit:

    ```bash
    grep -rn "<host antigo>" --include=*.py betor betor_scrapy tests
    ```

    Caso real: `UnlockBludvGateExtension` montava o
    `.../gate/callback?token=...` com `bludvfilmes2.xyz` fixo; agora usa
    `spider.provider.base_url`. Qualquer lugar que escreva a URL à mão fica
    apontando para o domínio morto mesmo depois da troca do provider.

---

## 3. Comandos

> Seções em construção. Cada bloco abaixo será preenchido com comandos
> verificados; nada aqui é aspiracional.

### 3.1 Execução local e Scrapyd

_(pendente)_

### 3.2 `scrapy parse`: testar o parse de uma página

Roda o spider **de verdade** contra uma URL: mesmos middlewares, `ProviderLoader`
e processors. **Não** passa pelas pipelines, então nada é escrito em
`raw_items`/`job_monitors` (só com `--pipelines`). É a forma mais barata de
dizer "o seletor está certo?": se o item sai aqui certo, o problema está depois
(pipeline, enriquecimento); se sai vazio/parcial, o problema está no seletor.

O spider é escolhido pelos `allowed_domains` a partir da URL — não precisa dizer
qual é (use `--spider` só para forçar).

#### Página de item

```bash
poetry run scrapy parse "https://comando1.com/harry-potter-1a-temporada-torrent-2026-dual-audio-5-1-web-dl-1080p/"
```

Saída real, recortada (o `pprint` do Scrapy indenta com 1–2 espaços; aqui cada
bloco vai em uma linha só, para o hook do `.editorconfig` não reclamar):

```
{'downloader/response_status_count/200': 1, 'httpcache/firsthand': 1, 'httpcache/miss': 1, 'httpcache/store': 1, 'item_scraped_count': 1, ...}
>>> STATUS DEPTH LEVEL 1 <<<
# Scraped Items  ------------------------------------------------------------
[{'imdb_id': 'tt13918446', 'languages': {'pt', 'en'}, 'magnet_uris': ['magnet:?xt=urn:btih:2D58BB0A86959BDB110CF3D1296A087CCAC86BDC&dn=Harry.Potter...'], 'provider_slug': 'comando-torrents', 'provider_url': 'https://comando1.com/harry-potter-1a-temporada-torrent-2026-dual-audio-5-1-web-dl-1080p/', 'qualitys': {<QualityEnum.webdl: 'WEBDL'>}, 'raw_title': 'Harry Potter 1ª Temporada Torrent (2026) Dual Áudio 5.1 WEB-DL 1080p', 'title': 'Harry Potter', 'translated_title': 'Harry Potter'}]
# Requests  -----------------------------------------------------------------
[]
```

Como ler:

| Bloco | O que mostra |
|---|---|
| dict inicial | stats do Scrapy: `downloader/response_status_count/*`, `httpcache/*`, `item_scraped_count`, `log_count/*` |
| `>>> STATUS DEPTH LEVEL N` | cabeçalho do nível de profundidade |
| `# Scraped Items` | o item **depois** do loader/processors — é o que a pipeline receberia |
| `# Requests` | links que o callback mandou seguir (vazio = nenhum `yield`) |

Item completo = spider saudável (`imdb_id`, `languages`, `qualitys`, `title`,
`translated_title`, `magnet_uris` todos preenchidos). Item **parcial** = só
parte dos XPath casou — normalmente é o sintoma de tema novo.

#### Página de listagem (o que ela gera para seguir)

```bash
poetry run scrapy parse "https://comando1.com/" --noitems
```

```
>>> STATUS DEPTH LEVEL 1 <<<
# Requests  -----------------------------------------------------------------
[<GET https://comando1.com/harry-potter-1a-temporada-torrent-2026-dual-audio-5-1-web-dl-1080p/>, <GET https://comando1.com/o-bosque-selvagem-torrent-2026-dual-audio-5-1-web-dl-1080p/>, <GET https://comando1.com/duna-parte-tres-torrent-2026-legendado-camrip-1080p/>, ...]
```

`# Requests: []` numa página de listagem = o `parse_page` não achou link
nenhum (seletor de listagem quebrado), mesmo que o item isolado ainda funcione.

Para seguir os links e ver os itens (`-d` = profundidade, default `1`):

```bash
poetry run scrapy parse "https://comando1.com/" -d 2
```

O `-d 2` numa listagem dispara **uma request por item** — no teste real com a
home do comando, as stats voltaram `downloader/response_status_count/200: 5` e
`downloader/response_status_count/503: 75`: o provider bloqueia a maioria em
rajada (segurar o ritmo com `-s CONCURRENT_REQUESTS=1 -s DOWNLOAD_DELAY=2` deu o
mesmo resultado). Para validar **seletor**, prefira uma única URL de item; use
`-d 2` quando quiser ver o fluxo listagem → item funcionando ponta a ponta.

Outro exemplo real (home do starck): `scrapy parse "https://starckfilmes-v37.com"
--noitems` devolve os links no formato `/catalog/<slug>-<data>`, que é o que o
`parse_page` do starck tem de aceitar.

#### Paginação: o `page_url` do provider casa com o site?

O `ProviderSpider.start()` monta cada página como
`provider.get_page_url(page_n)`, ou seja, o template `page_url` do provider. Se
o site muda o formato da paginação, o spider "funciona" mas sempre busca a mesma
coisa (ou uma página de erro). A auditoria inteira:

```bash
poetry run python - <<'PY' > /tmp/pages.txt
from betor.providers import PROVIDERS

for provider in PROVIDERS:
    print(provider.slug, provider.get_page_url(2))
PY
cat /tmp/pages.txt
```

Saída real:

```
comando-torrents https://comando1.com//page/2/
bludv https://bludv4.com/page/2/
torrent-dos-filmes https://torrentdosfilmes-v2.xyz/page/2/?s
starck-filmes https://starckfilmes-v37.com/page/2/
rede-torrent https://redestorrents.com/pagina/2/
sem-torrent https://semtorrent.com/2/
hdrtorrents https://hdrtorrents.net/pagina/2/
```

E cada página 2 aberta de verdade, contando os links que ela gera:

```bash
while read -r slug url; do
    out=$(poetry run scrapy parse "$url" --noitems -L ERROR 2>&1)
    n=$(printf '%s' "$out" | grep -c "<GET ")
    printf '%-20s %-42s %2s links\n' "$slug" "$url" "$n"
done < /tmp/pages.txt
```

Saída real:

```
comando-torrents     https://comando1.com//page/2/              12 links
bludv                https://bludv4.com/page/2/                  0 links
torrent-dos-filmes   https://torrentdosfilmes-v2.xyz/page/2/?s  16 links
starck-filmes        https://starckfilmes-v37.com/page/2/       32 links
rede-torrent         https://redestorrents.com/pagina/2/        20 links
sem-torrent          https://semtorrent.com/2/                   0 links
hdrtorrents          https://hdrtorrents.net/pagina/2/          20 links
```

Achados que só aparecem com essa checagem:

- `0 links` é suspeito, mas tem duas causas diferentes. No `bludv` é tema novo
    (3.2). No `sem-torrent`, a URL está **errada**: `{base_url}/{page}/` devolve
    uma página 404 (título `Página Não Encontrada - Erro 404`, ~12 KB) com
    **status 200** — então o `parse` cai no `parse_item` e "parseia" o erro. A
    paginação real do site é `https://semtorrent.com/pagina/2/`, que devolve 20
    links. Ou seja: o template `page_url` do provider precisa ser
    `"{base_url}/pagina/{page}/"`.
- `//` duplicado: `comando-torrents` tem `base_url` terminando em `/`
    (`https://comando1.com/`) e template `{base_url}/page/{page}/`, gerando
    `https://comando1.com//page/2/`. O servidor tolera (12 links), mas é sinal de
    template inconsistente — prefira `base_url` sem barra final.
- **Soft 404 existe**: status `200` não significa página válida. Confira o
    `<title>` antes de concluir que o seletor está certo (e lembre que
    `HTTPCACHE_IGNORE_HTTP_CODES` só ignora `500`).
- Validação cruzada útil: rode a mesma checagem logo depois de trocar o
    domínio (2.2). Foi assim que deu para confirmar `starckfilmes-v37.com` (32
    links) e desmentir que `bludv4.com` era só troca de URL.

#### Opções que importam

| Flag | Uso |
|---|---|
| `--noitems` | esconde os itens, mostra só requests (bom para listagem) |
| `--nolinks` | esconde as requests, mostra só itens |
| `-d N` | profundidade máxima; `-d 2` numa listagem já parseia os itens |
| `-c CALLBACK` | força outro callback (ex.: `-c parse_item`) |
| `-a deep=1` / `-a q=...` | argumentos do spider (`ProviderSpider`) |
| `--pipelines` | passa o item pelas pipelines (escreve no MongoDB — cuidado) |
| `-O arquivo:json` | **não funciona aqui**: o arquivo sai `[]` mesmo com itens impressos na tela |
| `-s HTTPCACHE_ENABLED=0` | ignora o cache do Redis e baixa de novo |
| `-L INFO` | reduz o barulho do log (default `DEBUG`) |

#### Ruído local que **não** é bug de spider

- `ERROR: Error caught on signal handler: <bound method FlareSolverrExtension.spider_opened ...>`
    com `ConnectionRefusedError: [Errno 61] Connection refused` — seu Redis local
    não está no ar (`DATABASE_REDIS_URL`, default `localhost:6379`). O spider
    continua rodando, mas sem cache HTTP e sem reaproveitar `cf_clearance`.
    Junto vem `[RedisCacheStorage] Redis not available!`.
- `503`/`403` intermitente do provider: o mesmo comando pode voltar 200 na
    execução seguinte. Repita antes de acusar o seletor; se persistir com 403 +
    título `Just a moment...`, é desafio Cloudflare (3.4).
- `ScrapyDeprecationWarning: ... requires a spider argument` — aviso do
    Scrapy 2.13 sobre assinatura de middlewares/extensions, pré-existente.

#### Caso real: tema novo, não só domínio

`https://bludv4.com/` (domínio novo do bludv) reprovou nos dois testes:

- listagem: `# Requests: []` — o HTML novo não tem mais
    `div.posts > div.post > div.title > a` (agora é `post-titulo`,
    `post-cab`, `mais-info`);
- item: sai **só** `magnet_uris` + `provider_slug` + `provider_url` — sem
    `raw_title`/`title`/`imdb_id`/`languages`, porque o `<h1>` virou
    `<h1 class="post-titulo">` e o link de IMDb agora é
    `imdb.com/pt/title/...` (sem `www`), que não casa com
    `starts-with(@href, 'https://www.imdb.com')`.

Ou seja: trocar `base_url` era necessário, mas o spider do bludv precisa de uma
passada de seletores para o tema novo.

### 3.3 Cache HTTP (Redis)

_(pendente)_

### 3.4 Cloudflare / FlareSolverr

- Verificação de saúde da instância, descoberta de domínio via `solution.url` e
    de `cf_clearance_domain` via `solution.cookies[]`: seção **2.1**.

_(pendente: sessions.list / sessions.create / limpeza de `cf_clearance` no Redis)_

### 3.5 MongoDB: raw_items, items e job_monitors

_(pendente)_

### 3.6 Logs dos containers

_(pendente)_

### 3.7 Deploy do egg e validação

_(pendente)_

### 3.8 Testes e lint

_(pendente)_

---

## 4. Checklist: "o spider parou de trazer resultados"

1. **O domínio mudou?** Rode a varredura de 2.1. Se sim, é troca de URL (2.2).
2. **O HTML mudou?** Rode `scrapy parse` na página de item e na de listagem
    (3.2): item parcial ou `# Requests: []` = seletor, não domínio.
3. **A paginação casa?** `provider.get_page_url(2)` devolve links? Rode a
    auditoria de 3.2. Página 404 com status 200 cai no `parse_item` em silêncio.
4. **O egg é o atual?** Confira que o deploy de 3.7 foi feito depois do último
    commit que mexeu em `betor_scrapy/`.
