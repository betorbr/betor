# Diagnóstico com `scrapy parse`

Conhecimento de referência. Exemplos abstratos (`provider.tld`), sem casos reais.

## O que o comando faz

`scrapy parse <url>` cria uma request avulsa, escolhe o spider pelos
`allowed_domains` (`--spider` força) e roda o **callback de verdade** com os
mesmos middlewares, `ProviderLoader` e processors da produção.

O que **não** acontece: as pipelines ficam de fora. Nada é gravado em
`raw_items` nem em `job_monitors` — só com `--pipelines` (e aí escreve).

É por isso que ele separa as causas: item correto aqui = o problema está depois
(pipeline, enriquecimento); item vazio/parcial aqui = seletor.

## Como ler a saída

| Bloco | Conteúdo |
|---|---|
| dict inicial | stats do Scrapy: `response_status_count/*`, `httpcache/*`, `item_scraped_count`, `log_count/*` |
| `>>> STATUS DEPTH LEVEL N` | nível de profundidade atingido |
| `# Scraped Items` | item depois do loader/processors (é o que a pipeline receberia) |
| `# Requests` | links que o callback mandou seguir (vazio = nenhum `yield`) |

Leituras:

- item com todos os campos esperados → spider saudável;
- item **parcial** (só `provider_slug`/`provider_url`, por exemplo) → os XPath
    de conteúdo não casaram: tema novo ou markup alterado;
- `# Scraped Items: []` e `# Requests: [...]` → callback de listagem, ok;
- `# Scraped Items: []` e `# Requests: []` → nada casou: seletor quebrado, ou a
    URL é uma página de erro;
- profundidade 0 atingida, sem requests → `start`/callback não gerou nada.

## Listagem: quais URLs a página gera

```bash
poetry run python .agents/skills/provider-scan/scripts/diagnostico.py --url <url-da-listagem>
# ou, para ver só os links:
poetry run python -m scrapy parse <url> --noitems
```

Zero links numa listagem = `parse_page` não casou, mesmo que o item isolado
ainda funcione (são seletores diferentes).

## Paginação: `page_url` casa com o site?

O spider pagina por `provider.get_page_url(page_n)`. Para auditar:

```bash
poetry run python .agents/skills/provider-scan/scripts/scan.py
```

Ele monta a página 2 de cada provider pelo template e diz quantos links ela
produz. Interpretação:

- muitos links → paginação ok;
- **zero links e zero itens** → template errado (ou página de erro);
- **zero links mas "um item"** → a página foi parseada como item, quase sempre
    porque é uma página de erro com status 200 ou uma URL fora do padrão de
    listagem.

Para conferir o formato real da paginação no HTML, procure no fim da listagem
os links de "próxima página" e compare com o template do provider.

## Flags úteis

| Flag | Uso |
|---|---|
| `--noitems` | esconde itens, mostra só requests |
| `--nolinks` | esconde requests, mostra só itens |
| `-d N` | profundidade (default 1); `-d 2` numa listagem parseia os itens |
| `-c CALLBACK` | força outro callback |
| `-a deep=1`, `-a q=...` | argumentos do `ProviderSpider` |
| `--pipelines` | passa pelas pipelines (escreve no MongoDB) |
| `-s HTTPCACHE_ENABLED=0` | ignora o cache do Redis |
| `-L INFO` | log menos verboso, mas ainda imprime as stats e os resultados |

`-d 2` numa listagem dispara uma request por item: espere bloqueio (403/503)
no meio e resultados parciais. Para validar seletor, use uma URL de item só.

**`-O arquivo:json` não funciona no `scrapy parse`**: o arquivo sai `[]` mesmo
quando os itens são impressos na tela. Para consumir programaticamente, leia a
saída padrão (é o que os scripts desta skill fazem).

## Ruído que não é bug de spider

- `ERROR: Error caught on signal handler: <bound method FlareSolverrExtension.spider_opened ...>`
    com `ConnectionRefusedError` → Redis local não está no ar. O spider roda, mas
    sem cache HTTP e sem reaproveitar `cf_clearance`. Vem junto de
    `[RedisCacheStorage] Redis not available!`.
- `503`/`403` intermitente: repita antes de acusar seletor. `403` com título
    `Just a moment...` é desafio Cloudflare (caminho do FlareSolverr).
- `ScrapyDeprecationWarning: ... requires a spider argument` → aviso do Scrapy
    sobre assinatura de middlewares/extensions, pré-existente.
