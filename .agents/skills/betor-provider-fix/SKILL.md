---
name: betor-provider-fix
description: Corrige as pendências de um provider registradas no PROVIDERS.md, numa branch provider-fix/YYYY-MM-DD-<slug> criada a partir de uma branch de origem (padrão main), com commits, push e PR. Só mexe em betor/providers, betor_scrapy/spiders e nos testes unitários do projeto (tests/); mudança fora disso é parada obrigatória para perguntar ao usuário. Use quando pedirem para corrigir/consertar um provider ou resolver as pendências do relatório ("corrige o provider X", "resolver as pendências", "betor-provider-fix").
---

# provider-fix

Corrige pendências — mas só as de provider e spider. Fora desse escopo, para e
pergunta. O insumo é o relatório `PROVIDERS.md` (skill `betor-provider-scan`), não o
que o modelo acha que está errado.

## Entradas

| Entrada | Regra |
|---|---|
| **provider** | obrigatório. Se o pedido não disser qual, **não escolha**: liste todos com a contagem e pare |
| **branch de origem** | opcional, padrão `main` |
| **pendência específica** | opcional (número), quando for corrigir só uma |

Sem provider informado:

```bash
poetry run python .agents/skills/betor-provider-fix/scripts/pendencias.py
```

Isso mostra `provider | estado | pendências | atualizado em` de todos, e o total.
Pergunte qual corrigir — corrigir todos de uma vez é outro pedido.

## 1. Ler as pendências do provider

```bash
poetry run python .agents/skills/betor-provider-fix/scripts/pendencias.py --provider <slug>
```

Se o provider estiver `ok`, diga isso e **não crie branch** (PR vazio não é
entrega). Se estiver `não analisado`, rode antes
`.agents/skills/betor-provider-scan/scripts/scan.py --provider <slug>` para ter
pendências reais em vez de suposição.

Traduza cada pendência para arquivo e campo antes de editar:

| Pendência | Onde se corrige |
|---|---|
| domínio com redirect | `betor/providers/<slug>.py`: `base_url`, host antigo em `append_domains`, `cf_clearance_domain` |
| `cf_clearance_domain` divergente | `betor/providers/<slug>.py` (o valor vem do `domain` do cookie, descoberto pelo FlareSolverr) |
| `cf_clearance` que o site emite e o provider não declara | **decisão de produto**: pergunte antes |
| home sem links / item parcial / listagem quebrada | `betor_scrapy/spiders/<slug>.py` (XPath de `parse_page` / `parse_item`) |
| página 2 sem links ou parseada como item | `page_url` em `betor/providers/<slug>.py` (quase sempre) e, se o site mudou o tema, o spider |
| `//` no `page_url` | `betor/providers/<slug>.py` (remover barra final de `base_url`) |

Se o plano de correção exigir algo além disso, você está fora do escopo — ver a
seção **Fora de escopo**.

### Quando a pendência certa é "aceitar"

Se o usuário decidir que o estado atual está correto (ex.: a `base_url` com query
string é intencional para deixar a spider com um único caminho de listagem), a
entrega é declarar o aceite no arquivo do provider, com a justificativa — é isso que
suprime a pendência nas próximas análises:

```python
# provider-scan: aceita base_url-query
# <por que as URLs ficam assim>
```

O bloco precisa vir antes da instância do `Provider` no
`betor/providers/<slug>.py`; marcador sem justificativa é ignorado e a pendência
continua aberta. A pendência aceita continua aparecendo no `PROVIDERS.md`, agora com
a observação, e não conta no estado do provider.

## 2. Criar a branch

A partir da origem (padrão `main`), com a data de hoje:

```bash
git fetch origin <origem>
git switch -c "provider-fix/$(date -u +%F)-<slug>" "origin/<origem>"
```

Formato do nome: `provider-fix/YYYY-MM-DD-<provider-slug>`, com a data em UTC
(`date -u +%F`) — a mesma referência que o `PROVIDERS.md` usa. Nunca commitar
direto na branch de origem.

## 3. Corrigir e commitar

- Um commit por pendência, Conventional Commits: `fix:` para comportamento
    quebrado, `feat:` se a correção adiciona cobertura/campo novo.
- Mensagem diz o que mudou no provider/spider, não "ajustes".
- Não afrouxar a régua para "passar": não altere os scripts/assets do
    `betor-provider-scan` nem o conjunto de campos obrigatórios. Pendência aceita é
    declarada no arquivo do provider, com justificativa — nunca desligando a
detecção.
- **Testes unitários do projeto entram no escopo**: quando a correção muda o que
    o spider deve produzir (seletor novo, campo novo, URL de página), ajustar os
    testes de `tests/` faz parte do trabalho. O que não vale é apagar assertiva,
    marcar `skip` ou inverter a expectativa para o teste passar: teste alterado
    tem que continuar provando o comportamento correto.
- Não editar arquivo gerado (`poetry.lock`, `coverage.xml`, caches).
- Seletor novo precisa ser tão específico quanto o antigo era na intenção: não
    substitua por um XPath genérico que captura qualquer link/cabeçalho.

## 4. Validar (com as ferramentas do provider-scan)

Cada pendência precisa de prova antes/depois — número, campo, URL:

```bash
# o cenário que estava quebrado
poetry run python .agents/skills/betor-provider-scan/scripts/diagnostico.py \
    --url <url> [--esperado <url>] [--campo <campo>=<valor>]

# o provider inteiro, sem escrever o relatório
poetry run python .agents/skills/betor-provider-scan/scripts/scan.py --provider <slug> --stdout

# o padrão do repositório
poetry run pytest tests
poetry run flake8
poetry run isort --profile black --check-only betor betor_scrapy tests acceptance_tests
poetry run black --check betor betor_scrapy tests acceptance_tests
poetry run mypy .

# o escopo das mudanças
poetry run python .agents/skills/betor-provider-fix/scripts/escopo.py --origem <origem>
```

O `escopo.py` é obrigatório antes do push: se ele apontar arquivo fora de
`betor/providers/`, `betor_scrapy/spiders/`, `tests/` e `PROVIDERS.md`, volte
para a seção **Fora de escopo**.

## 5. Atualizar o PROVIDERS.md (commit separado, ao final)

Só depois das pendências resolvidas e validadas:

```bash
poetry run python .agents/skills/betor-provider-scan/scripts/scan.py --provider <slug>
git add PROVIDERS.md
git commit -m "docs: update <slug> provider status"
```

O `scan.py` reescreve **apenas** o provider analisado (a data dele e a do
frontmatter avançam; os demais ficam intactos). Esse commit é o último da
branch e vai no mesmo PR.

Se o provider continuar com pendência (não deu para resolver dentro do escopo),
o relatório vai refletir isso — e o PR deve dizer o porquê, não esconder.

## 6. Push e PR

```bash
git push -u origin "provider-fix/$(date -u +%F)-<slug>"
gh pr create --base <origem> --head "provider-fix/$(date -u +%F)-<slug>" \
    --title "..." --body "..."
```

O PR aponta para a **branch de origem** (a mesma de onde a branch nasceu). Corpo
do PR: pendência → correção → evidência (antes/depois), o que ficou pendente e
por quê, e o que exigiu decisão de produto.

## Fora de escopo: parar e perguntar

Permitido mexer: `betor/providers/`, `betor_scrapy/spiders/`, **`tests/`
(testes unitários do projeto)** e `PROVIDERS.md`.

Qualquer outro caminho é **desencorajado** e exige perguntar antes:

- `betor_scrapy/extensions/` (ex.: URL de callback cravada, sessão de
    FlareSolverr) — pergunte se entra neste PR e se a extension deve derivar de
    `spider.provider.base_url`;
- `betor_scrapy/middlewares/`, `httpcache/`, `settings.py` — mudança de
    comportamento do scraping, não de provider;
- `betor/services/`, `betor/repositories/`, `betor/entities/` — enriquecimento e
    modelo de dados: é outro problema, não é spider;
- `acceptance_tests/` — exige stack no ar e é outro nível de teste; mudança ali
    é conversa, não correção de provider;
- dependências, Docker, CI, docs e as próprias skills.

Formato da pergunta: **o que muda**, **por quê**, **arquivos**, **risco**, e a
alternativa (deixar como pendência registrada). Sem resposta, não implemente —
registre a pendência e siga com o que está no escopo.

## Criticidade

- Não inventar domínio, cookie ou seletor: toda decisão vem de HTML real
    (`diagnostico.py`) ou do `PROVIDERS.md`.
- Seletor que só "não dá erro" não serve: confira o item inteiro, com os campos
    esperados, e a listagem com contagem de links.
- Correção parcial é correção declarada como parcial: se o provider volta a
    listar mas os itens saem sem `raw_title`/`imdb_id`, isso continua pendência.
- Uma pendência pode ter causa em outro lugar (ex.: 404 com status 200 no
    `page_url`); conserte a causa, não o sintoma do relatório.
