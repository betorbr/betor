---
name: provider-scan
description: Analisa os providers de scraping do BeTor (ou os que forem informados) e responde por que um provider parou de coletar - domínio mudou, cf_clearance_domain desatualizado, listagem ou paginação quebrada, item saindo parcial - dizendo o que corrigir em qual arquivo. Use quando um provider parar de trazer resultados, quando houver suspeita de troca de domínio ou de tema, ou quando pedirem "scan/auditoria dos providers", "atualizar provider", "provider-scan".
---

# provider-scan

Analisa os providers e devolve **achado → causa → correção**, com comando e
evidência. Nunca inventa domínio, cookie ou seletor: o que não foi observado é
declarado como não observado.

## Pré-requisitos

- `FLARESOLVERR_BASE_URL` definido no `.env`. **Se não estiver, pare e peça a URL
    da instância ao usuário** — sem isso nenhuma descoberta de domínio/clearance é
    possível.
- Instância no ar: `curl -s "$FLARESOLVERR_BASE_URL/"` responde
    `{"msg": "FlareSolverr is ready!"...}`.
- Rodar sempre da raiz do repositório, com `poetry run python` (o `scrapy parse`
    depende de `.env`, `scrapy.cfg` e do venv).

## 1. Varrer

Sem provider informado, **varra todos** (é o default):

```bash
poetry run python .agents/skills/provider-scan/scripts/scan.py
```

Com um ou mais providers (slug, repetível):

```bash
poetry run python .agents/skills/provider-scan/scripts/scan.py --provider <slug>
```

Só domínio e clearance, sem rodar spider (rápido):

```bash
poetry run python .agents/skills/provider-scan/scripts/scan.py --sem-parse
```

Saída em JSON (para relatório ou comparação):

```bash
poetry run python .agents/skills/provider-scan/scripts/scan.py --json
```

O script sai com código 1 quando encontra problema, 0 quando está tudo limpo.

## 2. Interpretar

| Achado | Causa | Correção |
|---|---|---|
| `url final` diferente do `base_url` (redirect) | o site mudou de domínio | `base_url` novo; host antigo em `append_domains`; revisar `cf_clearance_domain` |
| `cf_clearance: divergente` | o provider aponta para o domínio antigo do cookie — a chave do Redis não bate | `cf_clearance_domain` = `domain` do cookie `cf_clearance` |
| `cf_clearance: não configurado` (site emite cookie) | o provider nunca usa a via "clearance em cache" | decisão de produto: declarar o campo ou aceitar sempre passar pelo FlareSolverr |
| `cf_clearance: não observado` | a instância não passou por desafio nesta chamada | nada a fazer: não há valor para descobrir |
| `base_url devolve página de erro` | soft 404 (status 200 com título de erro) | URL/domínio errado para esse provider |
| `home: 0 links` | `parse_page` não casou | seletor da listagem (tema novo) |
| `página 2: 0 links, 0 itens` | template de paginação errado ou página de erro | corrigir `page_url` para o formato real do site |
| `página 2 parseada como item` | a URL de paginação devolveu algo que não é listagem | idem: `page_url` |
| `item sem campo(s) ...` | item parcial: XPath de conteúdo não casou | seletor do `parse_item` |
| `page_url gera barra duplicada` | `base_url` com barra final + template com `/` | `base_url` sem barra final |

Contexto de cada linha: `assets/contexto-scraping.md`,
`assets/dominio-e-clearance.md`, `assets/parse-e-diagnostico.md`. Leia o asset
correspondente antes de propor mudança de comportamento (não só a linha da
tabela).

## 3. Aprofundar um provider

Quando o achado é de seletor, confirme com o parser isolado (não passa pelas
pipelines, não grava nada):

```bash
poetry run python .agents/skills/provider-scan/scripts/check_parse.py <url>
poetry run python .agents/skills/provider-scan/scripts/check_parse.py --provider <slug>
poetry run python .agents/skills/provider-scan/scripts/check_parse.py <url> --titulo   # pega soft 404
```

Use também `scrapy parse` direto quando quiser ver a saída crua:

```bash
poetry run python -m scrapy parse <url> -L INFO
poetry run python -m scrapy parse <listagem> --noitems
```

## 4. Corrigir

- **Troca de domínio**: só o `Provider` (`betor/providers/<slug>.py`) —
    `base_url`, `append_domains` (netloc do host antigo, histórico preservado) e
    `cf_clearance_domain`. O slug não muda.
- **Host hardcoded fora do provider** (extensions, spiders, testes): procure o
    host antigo antes de fechar. O que estiver cravado continua apontando para o
    domínio morto.
- **Seletor / paginação**: `betor_scrapy/spiders/<slug>.py` ou o `page_url` do
    provider. Se o tema mudou, o spider precisa de seletores novos — diga isso
    explicitamente em vez de dizer que "a URL já foi corrigida".
- Nunca edite arquivo gerado (`poetry.lock`, `coverage.xml`, caches).

## 5. Validar e entregar

1. Rodar o `scan.py` de novo nos providers mexidos: sem redirect, sem
    divergência de clearance, home e página 2 com links.
2. `poetry run pytest tests` (e `flake8`, `isort --profile black`,
    `black --check`, `mypy` quando houve mudança de código).
3. Branch + PR (nunca commit direto em `main`), Conventional Commits
    (`fix:`/`feat:` para comportamento, `docs:` para documentação).
4. Lembrar no relatório que o spider só muda em produção depois do deploy do
    egg no Scrapyd.

## Formato do relatório

Para cada provider: **estado** (ok/atenção), **evidência** (URL final, status,
título, contagem de links/itens, domínio do cookie), **causa**, **correção
proposta** com arquivo e campo, e **o que não foi possível observar** (por
exemplo, clearance não emitido nesta execução). Sem caso inventado, sem
conclusão sem comando que a sustente.
