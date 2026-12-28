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

O item não é JSON: é o `pprint` de um objeto Python, com `set`s para
`qualitys`/`languages` e enums no meio (`<QualityEnum.webdl: 'WEBDL'>`). Para
comparar valores, normalize antes (conjunto, sem pontuação, sem caixa).

Leituras:

- item completo → spider saudável. O conjunto esperado é: `raw_title`,
    `title`/`translated_title`, `magnet_uris` e, quando a página tem, `imdb_id`,
    `languages`, `qualitys`, `year` (além de `provider_slug`/`provider_url`, que o
    loader sempre põe);
- item **parcial** (só `provider_slug`/`provider_url`, por exemplo) → os XPath
    de conteúdo não casaram: tema novo ou markup alterado;
- `# Scraped Items: []` e `# Requests: [...]` → callback de listagem, ok;
- `# Scraped Items: []` e `# Requests: []` → nada casou: seletor quebrado, ou a
    URL é uma página de erro;
- profundidade 0 atingida, sem requests → `start`/callback não gerou nada.

## Listagem: quais URLs a página gera

```bash
poetry run python .agents/skills/betor-provider-scan/scripts/diagnostico.py --url <url-da-listagem>
# ou, para ver só os links:
poetry run python -m scrapy parse <url> --noitems
```

Zero links numa listagem = `parse_page` não casou, mesmo que o item isolado
ainda funcione (são seletores diferentes).

## Paginação: `page_url` casa com o site?

O spider pagina por `provider.get_page_url(page_n)`. Para auditar:

```bash
poetry run python .agents/skills/betor-provider-scan/scripts/scan.py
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

## Busca: `search_url` devolve a lista?

A busca é a mesma listagem, com outro template: `provider.get_search_url(qs)`
(e `get_search_url(qs, page)` para a página 2, quando existe `search_page_url`).
O relatório do `scan.py` monta as duas com um termo fixo (`--qs`, default
`matrix`) e roda `scrapy parse`:

- com links → a busca funciona;
- **zero links, mas a página foi parseada como item** → o `parse` não reconhece
    a página de resultados como listagem;
- **zero links e o HTML tem links que parecem item** → o XPath de listagem não
    casa com o markup dos resultados;
- **erro HTTP ou título de 404** → o caminho montado não é a página de resultados
    do site (soft 404 devolve 200 e engana o spider);
- **página 2 vazia com a página 1 funcionando** → normal: a busca acabou ali,
    não é pendência.

Template que crava o host (`https://provider.tld/?s=`) continua funcionando até
o próximo redirect, quando passa a apontar para o domínio morto: `scan.py`
acusa isso separadamente de uma busca quebrada.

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
- `HTTPCACHE_IGNORE_HTTP_CODES` só ignora o que está na lista (padrão: `500`):
    um `404`/`403` pode vir do cache e enganar o diagnóstico até expirar
    (`-s HTTPCACHE_ENABLED=0` resolve).
- `ScrapyDeprecationWarning: ... requires a spider argument` → aviso do Scrapy
    sobre assinatura de middlewares/extensions, pré-existente.

## Conferir valores esperados de campo

Quando se sabe o que a página deveria entregar (título original, idiomas,
qualidade, IMDb), a comparação é por campo e passa por normalização, porque o
valor no item não é o texto da página:

- `languages` é conjunto de siglas (`portugues e ingles` → `{pt, en}`);
- `qualitys` é conjunto de valores do enum de qualidade, sem pontuação
    (`WEB-DL` → `WEBDL`, e `WEB-DL 1080p` → `WEBDL-1080p`);
- texto (título, `imdb_id`) compara sem caixa e sem acento.

Três resultados possíveis, com causas diferentes:

| Resultado | Leitura |
|---|---|
| campo igual ao esperado | seletor do campo está certo |
| campo **não extraído**, mas o valor esperado aparece no HTML bruto | o dado está na página e o XPath não pegou: seletor |
| campo **não extraído** e o valor não aparece no HTML | página errada, dado em JavaScript, ou item que não tem esse dado |
| campo extraído, mas diferente | o seletor pegou outro trecho, ou o esperado é mais específico do que o campo modela (qualidade sem resolução, idioma com variante) |

O lugar da correção é o trecho do spider que alimenta o campo: um `add_xpath`
dedicado (que aparece no arquivo do spider com a linha e o XPath) ou o bloco de
`extract_fields`, quando o campo vem do texto corrido de "informações" — nesse
caso o que precisa ser revisto é o XPath que monta essa lista de textos.
