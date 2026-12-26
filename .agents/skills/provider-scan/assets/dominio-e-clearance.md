# Domínio do provider e `cf_clearance`

Conhecimento de referência. Exemplos abstratos (`provider.tld`), sem casos reais.

## 1. Quando um provider "só muda de URL"

Muitos sites do mesmo gênero reabrem em outro domínio com o **mesmo** tema: o
HTML não muda, só o endereço. Nesse caso a correção é só no `Provider`:

1. `base_url` → domínio novo;
2. host **antigo** (netloc, sem scheme e sem barra final) somado a
    `append_domains` — o histórico não se remove;
3. `cf_clearance_domain` → domínio do cookie `cf_clearance` (item 2 abaixo).

O slug e o spider ficam como estão.

**Isso é hipótese até ser verificada.** Domínio novo não garante tema novo, e a
verificação é `scrapy parse` na home e numa página de item (ver
`parse-e-diagnostico.md`). Se o item sai parcial ou a listagem devolve zero
links, o problema é de seletor, não de URL.

## 2. Descobrir a URL final e o `cf_clearance_domain`

`request.get` no FlareSolverr devolve:

| Campo | Serve para |
|---|---|
| `solution.url` | URL final depois dos redirects → `base_url` |
| `solution.cookies[]` com `name == "cf_clearance"` → `domain` | → `cf_clearance_domain` |
| `solution.status` | status HTTP real da página final |

Detalhes que enganam:

- **Não** vem em `solution.headers`. O bloco de headers pode vir vazio e não
    expõe `set-cookie`; os cookies são a fonte de verdade. É justamente
    `cookie["domain"]` que `CloudflareDownloaderResponseMiddleware` grava no Redis.
- **`cf_clearance_domain` é uma chave, não um rótulo.** O middleware grava
    `flaresolverr:cf_clearance:{domain}` e
    `FlareSolverrExtension.get_cf_clearance_session()` busca com o valor do
    provider; se não bater **exatamente** (inclusive o ponto inicial,
    `.provider.tld` vs `provider.tld`), o clearance existe e nunca é usado.
    Sintoma: stats `cf_downloader/solved_with_cf_clearance` em zero e tudo sempre
    passando pelo FlareSolverr.
- **Sem desafio, sem cookie.** A instância pode responder
    `Challenge not detected!` e não emitir `cf_clearance`; nesse caso não há valor
    para descobrir. Se o domínio mudou e não veio cookie, use a convenção
    `.<host novo>` como valor provisório — o que não pode é o campo continuar
    apontando para o domínio antigo.
- **Site com cookie mas provider sem campo** é um achado legítimo: o provider
    nunca usa a via "clearance em cache". Declarar ou não é decisão de produto —
    o script apenas acusa.

## 3. Armadilhas ao aplicar a troca

- `append_domains` guarda **netloc**: `provider.tld`, nunca
    `https://provider.tld/`.
- `cf_clearance_domain` leva ponto inicial quando o cookie vem com escopo de
    domínio (`.provider.tld`).
- Trocar `base_url` muda a chave do cache HTTP — desejável, você quer o HTML
    novo.
- **Soft 404 existe**: a página de erro pode vir com status 200 e um `<title>` do
    tipo "Página não encontrada". Um `parse` que só olha status trata erro como
    listagem ou como item. Compare sempre o título.
- **Host hardcoded fora do provider.** Antes de fechar a correção, procure o
    host antigo no código (providers, extensions, spiders, testes). O caso clássico
    é uma extensão que monta uma URL de callback/redirect com o domínio cravado:
    o provider passa a apontar para o domínio novo e essa URL continua apontando
    para o morto. Prefira derivar de `spider.provider.base_url`.
- **Barra duplicada**: `base_url` terminando em `/` somado a um template
    `{base_url}/page/{page}/` produz `//page/2/`. O servidor costuma tolerar, mas é
    sinal de template inconsistente; o padrão saudável é `base_url` sem barra
    final.
- **Paginação hardcoded**: template que cravou o host (`https://provider.tld/page/{page}/`)
    continua funcionando depois da troca de domínio, o que esconde a
    inconsistência até o próximo redirect.

## 4. O que validar depois de mexer

1. `solution.url` do domínio novo devolve ele mesmo (sem redirect).
2. A varredura de `cf_clearance` não acusa divergência.
3. Home e página 2 produzem links; um item isolado sai com os campos esperados.
4. Testes do repositório passam.
5. Egg republicado no Scrapyd (sem isso o código velho continua rodando).
