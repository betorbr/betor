---
name: betor-provider-scan
description: Audita os providers de scraping do BeTor (todos, ou os slugs informados) e escreve o relatório PROVIDERS.md na raiz, com status, evidências e pendências de cada provider — sem alterar código. Também diagnostica um cenário específico (uma URL e o que ela deveria listar) explicando onde está a falha e como corrigir. Use quando um provider parar de coletar, quando houver suspeita de troca de domínio ou de tema, ou quando pedirem "scan/auditoria dos providers", "status dos providers", "betor-provider-scan".
---

# provider-scan

**Esta skill não altera código.** Ela observa, prova e relata. Nenhuma mudança em
`betor/`, `betor_scrapy/` ou testes; o único arquivo que ela escreve é o
relatório `PROVIDERS.md` na raiz do repositório (que é commitado).

Saídas possíveis:

1. **Relatório de status** (`PROVIDERS.md`): uma seção por provider, com estado,
    evidências e pendências.
2. **Diagnóstico de cenário** (texto): uma URL específica, o que se espera dela e
    onde está quebrando.

## Pré-requisitos

- `FLARESOLVERR_BASE_URL` definido no `.env`. **Se não estiver, pare e peça a URL
    da instância ao usuário** — sem isso não há descoberta de domínio nem de
    `cf_clearance`.
- Instância no ar: `curl -s "$FLARESOLVERR_BASE_URL/"` responde
    `{"msg": "FlareSolverr is ready!"...}`.
- Rodar da raiz do repositório com `poetry run python` (`scrapy parse` depende de
    `.env`, `scrapy.cfg` e do venv).

## Fluxo A — relatório de status (default)

Sem provider informado, **todos** são analisados:

```bash
poetry run python .agents/skills/betor-provider-scan/scripts/scan.py
```

Só alguns (slug repetível):

```bash
poetry run python .agents/skills/betor-provider-scan/scripts/scan.py --provider <slug>
```

Só domínio e `cf_clearance`, sem rodar spider (rápido):

```bash
poetry run python .agents/skills/betor-provider-scan/scripts/scan.py --sem-parse
```

A busca de cada provider é montada com um termo fixo (`--qs`, default `luta`,
que rende mais resultados que termos específicos): a URL de busca tem que
devolver a mesma lista de links da listagem, e é isso que o relatório confere.

O script escreve `PROVIDERS.md` (frontmatter com `updated_at`), imprime um resumo
por provider e sai com código 1 quando há pendência. Para revisar antes de
commitar: `--stdout`. Para uso programático: `--json`.

### O relatório preserva o que não foi analisado

- `PROVIDERS.md` **sempre lista todos os providers** do repositório, mesmo que a
execução seja de um só.
- Cada provider tem a sua própria data (`Atualizado em`); uma execução com
`--provider <slug>` reescreve só a seção analisada com a data de hoje e
preserva as outras seções exatamente como estão — inclusive as datas delas.
O `updated_at` do frontmatter sempre avança.
- Provider que existe no código e ainda não está no relatório entra como
`não analisado`, com o comando para analisá-lo.
- O relatório guarda os dados de cada provider num bloco
`<!-- betor-provider-scan-data ... -->` no fim do arquivo: é o que permite a
atualização parcial. **Não editar esse bloco à mão** — rode o script.

### Formato do arquivo

Frontmatter (`title`, `updated_at`, `generated_by`) e, logo abaixo, **só** a
tabela de resumo:

| Provider | Estado | Atualizado em | Pendências |
|---|---|---|---|

Depois dela vêm as seções, uma por provider, com as evidências e as pendências.
Nada de texto introdutório antes da tabela.

### O que cada provider do relatório traz

- **Estado**: `ok`, `atenção` ou `quebrado` (redirect de domínio ou home sem
    nenhum link = quebrado).
- **Domínio**: `base_url`, URL final depois dos redirects (FlareSolverr).
- **cf_clearance**: o que o provider declara vs. o `domain` do cookie
    `cf_clearance` observado.
- **Listagem (home)**: quantos links o próprio spider extraiu; quando ele não
    extrai nenhum, o número de links de item que o HTML da home tem (se houver).
- **Paginação**: `get_page_url(2)` e quantos links/itens ela gerou.
- **Busca**: `get_search_url(<qs>)` e quantos links/itens ela gerou — a busca
    precisa devolver a mesma lista de links da home.
- **Busca (página 2)**: `get_search_url(<qs>, 2)` quando o provider declara
    `search_page_url`. Página além da última ficar vazia é normal e não vira
    pendência; o que vira é erro/soft 404 ou busca quebrada desde a página 1.
- **Item de amostra**: primeiro link da home, com os campos extraídos. Se a home
    não devolveu links, a amostra é tirada do HTML da home (link mais repetido,
    fora de taxonomia/paginação) e a linha diz isso — é o que expõe o item
    parcial quando a listagem já está quebrada.
- **Pendências**: cada problema com a **correção sugerida** (arquivo e campo).
- **Pendências aceitas**: pendência que o provider declara aceita (ver abaixo),
    mostrada com a justificativa e fora da contagem.

### Pendências aceitas (declaradas no arquivo do provider)

Uma pendência pode ser **aceita** — decisão de produto de que o estado atual é o
correto — desde que o provider diga isso no próprio arquivo de definição, em
`betor/providers/<slug>.py`:

```python
# provider-scan: aceita <chave>
# <justificativa, uma linha de comentário por linha>
```

- `<chave>` é o identificador do achado (a mensagem da pendência no relatório não
    muda: o script continua detectando o problema; o que muda é que ele passa a ser
    impresso em **Pendências aceitas**, com a justificativa, e não conta no
    **Estado** nem no número de pendências da tabela).
- A justificativa são as linhas de comentário logo abaixo do marcador; a primeira
    linha que não for comentário encerra o bloco. Marcador sem justificativa é
    **ignorado**: aceite sem motivo registrado não suprime nada.
- Chaves conhecidas: `base_url-query` (`base_url` com query string de propósito).

O aceite vive no código do provider, versionado e revisável no PR — nunca no
`PROVIDERS.md` (que o script reescreve) nem no script de análise.

### Depois de gerar

1. Revisar o diff de `PROVIDERS.md` (numa execução parcial, só a seção analisada
    muda, além da data do frontmatter).
2. Commitar o relatório (nunca em `main`): branch própria, mensagem
    `docs: update provider status report` (ou `chore:`), e PR.
3. Resumir no chat os providers `quebrado`/`atenção` e o que fazer em cada um.

## Fluxo B — diagnóstico de cenário

Quando o pedido traz **uma URL e o que ela deveria produzir**:

```bash
poetry run python .agents/skills/betor-provider-scan/scripts/diagnostico.py \
    --url https://provider.tld/ \
    --esperado https://provider.tld/item-a/ \
    --esperado https://provider.tld/item-b/
```

O script faz as duas leituras da mesma página — FlareSolverr (status, título,
cookies, HTML bruto) e `scrapy parse` (o que o spider de fato extraiu) — e cruza:

| Situação do esperado | Leitura |
|---|---|
| está nos links extraídos | ok |
| está no HTML, mas fora dos links | o XPath de `parse_page` não casou: tema/markup novo |
| não está no HTML | a página não tem esse item: URL/paginação/domínio errados, ou item saiu do ar |
| página com título de erro (404) | soft 404: erro servido com status 200 é parseado como conteúdo |

Também aponta item parcial (falta de `raw_title`, `magnet_uris`, ...), `cf_clearance`
emitido e páginas que não extraíram nada.

### Campos esperados (página de item)

Quando o pedido diz **o que cada campo deveria ter**, passe um `--campo` por
campo (`campo=valor`, repetível):

```bash
poetry run python .agents/skills/betor-provider-scan/scripts/diagnostico.py \
    --url https://provider.tld/item-a/ \
    --campo 'title=Título Original' \
    --campo 'audio=portugues e ingles' \
    --campo 'qualidade=WEB-DL' \
    --campo 'imdb_id=tt00000000'
```

Apelidos aceitos: `titulo`/`title`/`titulo_original`, `titulo_traduzido`,
`audio`/`idiomas`/`languages`, `qualidade`/`quality`/`qualitys`,
`imdb`/`imdb_id`, `magnet`/`magnet_uris`. A comparação normaliza: idiomas viram
siglas (`portugues` → `pt`, `ingles` → `en`), qualidade perde pontuação
(`WEB-DL` = `WEBDL`) e texto ignora caixa/acento.

Para cada campo o relatório dá: `ok`, **campo não extraído** ou **valor
diferente**; se o valor esperado aparece no HTML bruto, a causa é o seletor (o
dado está lá, o spider não pegou); se não aparece, é página errada/JS. Junto vai
o trecho do spider que alimenta o campo (arquivo:linha e o XPath), que é o que
deve ser corrigido — a skill só aponta.

Para uma página de item, conferindo só a forma do item:

```bash
poetry run python .agents/skills/betor-provider-scan/scripts/diagnostico.py --url <url-do-item>
```

Para varrer o provider inteiro (home x página N, com a sobreposição de links):

```bash
poetry run python .agents/skills/betor-provider-scan/scripts/diagnostico.py --provider <slug>
```

## Como transformar achado em pendência

| Achado | Causa provável | Correção a sugerir |
|---|---|---|
| URL final diferente de `base_url` | o site mudou de domínio | novo `base_url`; host antigo em `append_domains` (netloc); revisar `cf_clearance_domain` |
| `cf_clearance` divergente | o provider aponta para o domínio antigo do cookie (a chave do Redis não bate) | `cf_clearance_domain` = `domain` do cookie |
| site emite `cf_clearance`, provider não declara | nunca usa a via "clearance em cache" | declarar o campo (decisão de produto) |
| home sem links | `parse_page` não casou | XPath da listagem (tema novo) |
| home sem links, mas o HTML tem links de item | o dado está na página; o XPath é que não casa | XPath de `parse_page`; se a home virou um item, a condição de `parse` também |
| `base_url` com query string, ou home parseada como item | spider começa numa página de busca e/ou o `parse` não reconhece listagem | `base_url` = home (sem query) e corrigir a condição de `parse` |
| `search_url` sem links | template de busca errado, ou `parse_page` não casa a página de resultados | corrigir `search_url`/`search_page_url` e o XPath de listagem |
| `search_url`/`search_page_url` com erro (404, soft 404, 500) | caminho da busca inexistente, ou site/FlareSolverr recusando | corrigir o template (404) ou repetir a análise (5xx) |
| template cravando o host (`https://provider.tld/...`) | a URL mente sobre o domínio vigente | trocar por `{base_url}` |
| página 2 sem links, ou parseada como item | template de paginação errado, ou página de erro com status 200 | corrigir `page_url` para o formato real |
| item de amostra parcial | XPath de `parse_item` | revisar os seletores dos campos faltando |
| campo esperado não extraído, mas o valor está no HTML | seletor do campo | apontar arquivo:linha do `add_xpath` ou o bloco `extract_fields` |
| campo saiu diferente do esperado | seletor pegou outro trecho, ou o esperado é mais específico que o campo modela | revisar o XPath do campo (e a expectativa) |
| `//` no `page_url` | `base_url` com barra final | `base_url` sem barra final |
| host antigo cravado fora do provider | URL montada à mão em extension/spider | derivar de `spider.provider.base_url` |

Referência para fundamentar cada linha (e citar no relatório):
`assets/contexto-scraping.md`, `assets/dominio-e-clearance.md`,
`assets/parse-e-diagnostico.md` — são a fonte de conhecimento da skill, que é
autossuficiente.

## Regras

- Não editar código, não corrigir provider, não abrir PR de correção: o produto
    desta skill é o diagnóstico e o `PROVIDERS.md`. Para corrigir as pendências de
    um provider, a skill é **`betor-provider-fix`**.
- Não afrouxar a régua para "passar": as detecções não mudam de critério. A única
    forma de uma pendência sair da contagem é o provider declará-la aceita, com
    justificativa, no próprio arquivo de definição.
- Não inventar dado: o que a instância não devolveu entra como "não observado
    nesta execução".
- Não concluir sem comando que sustente: cada pendência precisa de evidência
    (status, título, contagem, domínio de cookie) que o relatório mostra.
- `scrapy parse` não passa pelas pipelines: o diagnóstico nunca grava em
    `raw_items`/`job_monitors` (só com `--pipelines`, que esta skill não usa).
