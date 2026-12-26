#!/usr/bin/env python
"""Analisa os providers e escreve o relatório `PROVIDERS.md` na raiz.

A skill não altera código: o resultado é um relatório legível para humanos, com
uma seção por provider e as pendências de cada um.

O relatório sempre lista **todos** os providers do repositório. Quando a análise
é de apenas alguns (`--provider`), as seções dos demais são preservadas como
estão — inclusive a data de atualização de cada uma — e só os analisados são
reescritos com a data de hoje.

Uso:
    poetry run python .agents/skills/betor-provider-scan/scripts/scan.py
    poetry run python .agents/skills/betor-provider-scan/scripts/scan.py --provider bludv
    poetry run python .agents/skills/betor-provider-scan/scripts/scan.py --stdout
    poetry run python .agents/skills/betor-provider-scan/scripts/scan.py --sem-parse --json
    poetry run python .agents/skills/betor-provider-scan/scripts/scan.py --qs <termo>

Código de saída: 0 tudo certo, 1 algum provider analisado com pendência.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urljoin, urlsplit

from common import (
    aceites_do_provider,
    CAMINHO_RELATORIO,
    dominios_cf_clearance,
    FlareSolverrError,
    flaresolverr_get,
    hoje,
    host,
    parece_404,
    rodar_scrapy_parse,
    selecionar_providers,
    solution,
    titulo_da_pagina,
    url_pagina,
)

MARCADOR_DADOS = "<!-- betor-provider-scan-data"
FIM_DADOS = "-->"

# Caminhos que todo site usa para taxonomia/paginação: nunca são página de item.
_TAXONOMIA = re.compile(
    r"/(page|pagina|generos?|categorias?|tags?|lancamento|autor|author|feed|"
    r"search|busca|wp-|login|contato|sobre|dmca)/",
    re.I,
)


@dataclass
class Pendencia:
    descricao: str
    correcao: str
    chave: str = ""
    observacao: str = ""

    @property
    def aceita(self) -> bool:
        return bool(self.observacao)


@dataclass
class AvaliacaoBusca:
    url: str
    links: int = 0
    itens: int = 0
    erro: str = ""
    bloqueio: bool = False
    problema: str = ""


@dataclass
class Achado:
    provider: str
    base_url: str
    atualizado_em: str = ""
    url_final: str = ""
    status_http: Optional[int] = None
    mensagem: str = ""
    titulo: str = ""
    redirect: bool = False
    cf_cookie: List[str] = field(default_factory=list)
    cf_configurado: Optional[str] = None
    cf_situacao: str = ""
    home_links: Optional[int] = None
    home_itens: Optional[int] = None
    pagina2_url: str = ""
    pagina2_links: Optional[int] = None
    pagina2_itens: Optional[int] = None
    amostra_url: str = ""
    amostra_origem: str = ""
    amostra_campos: List[str] = field(default_factory=list)
    amostra_faltando: List[str] = field(default_factory=list)
    home_html_candidatos: Optional[int] = None
    busca_qs: str = ""
    busca_url: str = ""
    busca_links: Optional[int] = None
    busca_itens: Optional[int] = None
    busca2_url: str = ""
    busca2_links: Optional[int] = None
    busca2_itens: Optional[int] = None
    pendencias: List[Pendencia] = field(default_factory=list)

    @property
    def analisado(self) -> bool:
        return bool(self.atualizado_em)

    @property
    def pendencias_aceitas(self) -> List[Pendencia]:
        return [pendencia for pendencia in self.pendencias if pendencia.aceita]

    @property
    def pendencias_abertas(self) -> List[Pendencia]:
        return [pendencia for pendencia in self.pendencias if not pendencia.aceita]

    @property
    def estado(self) -> str:
        if not self.analisado:
            return "não analisado"
        if self.redirect or self.home_links == 0:
            return "quebrado"
        if self.pendencias_abertas:
            return "atenção"
        return "ok"


def candidatos_de_item(html: str, base_url: str) -> List[str]:
    """URLs do HTML que parecem página de item, das mais linkadas às menos.

    Usado quando a listagem do spider não devolve nada: se o HTML tem links
    repetidos (imagem, título e rodapé do mesmo post), dá para tirar uma amostra
    mesmo assim. Taxonomia e paginação ficam de fora; o que sobra é o que o
    spider deveria ter extraído.
    """
    host = urlsplit(base_url).netloc
    contagem: Counter = Counter()
    for href in re.findall(r'<a[^>]+href="([^"#]+)"', html or "", re.I):
        if href.startswith(("mailto:", "javascript:", "magnet:")):
            continue
        partes = urlsplit(urljoin(base_url, href))
        if partes.netloc != host or partes.query:
            continue
        if partes.path in ("", "/") or _TAXONOMIA.search(partes.path):
            continue
        ultimo = partes.path.rstrip("/").rsplit("/", 1)[-1]
        if ultimo.count("-") < 2 and len(ultimo) < 20:
            continue
        contagem[partes.geturl().rstrip("/") + "/"] += 1
    return [url for url, _ in contagem.most_common()]


def host_cravado(template: Optional[str], base_url: str) -> Optional[str]:
    """Host que o template cravou no lugar de usar `{base_url}`."""
    if not template or "http" not in template:
        return None
    cravado = urlsplit(template).netloc
    if cravado and cravado != urlsplit(base_url).netloc:
        return cravado
    return None


def barra_duplicada(url: str) -> bool:
    return "//" in url.split("://", 1)[-1]


def aplicar_aceites(achado: Achado) -> Achado:
    """Marca como aceitas as pendências que o provider declara no seu arquivo.

    A fonte é o bloco `# provider-scan: aceita <chave>` do arquivo de definição do
    provider em `betor/providers/`. Pendência aceita continua no relatório, com a
    justificativa, mas não conta no estado nem no número de pendências.
    """
    aceites = aceites_do_provider(achado.provider)
    for pendencia in achado.pendencias:
        if pendencia.chave and pendencia.chave in aceites:
            pendencia.observacao = aceites[pendencia.chave]
    return achado


def analisar(provider, com_parse: bool, timeout: float, qs: str) -> Achado:
    achado = Achado(
        provider=provider.slug,
        base_url=provider.base_url,
        atualizado_em=hoje(),
    )
    achado.cf_configurado = provider.cf_clearance_domain

    try:
        payload = flaresolverr_get(provider.base_url, timeout=timeout)
    except FlareSolverrError as erro:
        achado.mensagem = str(erro)
        achado.pendencias.append(
            Pendencia(
                f"o FlareSolverr não conseguiu abrir `{provider.base_url}` "
                f"({erro.status}, {erro.mensagem or 'sem mensagem'})",
                "repetir a análise; se persistir, é o site que não entrega essa URL "
                "(desafio Cloudflare) e o spider não vai coletar nada",
            )
        )
        return achado

    solucao = solution(payload)
    achado.url_final = solucao.get("url", "")
    achado.status_http = solucao.get("status")
    achado.mensagem = str(payload.get("message", ""))
    achado.titulo = titulo_da_pagina(solucao.get("response", ""))
    achado.cf_cookie = dominios_cf_clearance(payload)

    if achado.url_final and host(achado.url_final) != host(provider.base_url):
        achado.redirect = True
        achado.pendencias.append(
            Pendencia(
                f"o domínio responde com redirect para {achado.url_final}",
                "atualizar `base_url` no provider e mover o host antigo para "
                "`append_domains` (netloc, sem scheme)",
            )
        )

    if parece_404(achado.titulo):
        achado.pendencias.append(
            Pendencia(
                f"a `base_url` devolve página de erro ({achado.titulo!r})",
                "revisar `base_url`: soft 404 devolve status 200, então o spider "
                "parseia a página de erro como se fosse conteúdo",
            )
        )

    if urlsplit(provider.base_url).query:
        descricao = (
            "a `base_url` carrega query string "
            f"(`{provider.base_url}`), então o spider começa numa página de busca "
            "e não na home do site"
        )
        if com_parse:
            partes = urlsplit(provider.base_url)
            raiz = f"{partes.scheme}://{partes.netloc}/"
            home_raiz = rodar_scrapy_parse(raiz, timeout=timeout)
            descricao += (
                f"; a home de verdade ({raiz}) gera {len(home_raiz.links)} link(s) "
                f"e {home_raiz.itens} item(ns) com o spider atual"
            )
            try:
                html_raiz = solution(flaresolverr_get(raiz, timeout=timeout)).get(
                    "response", ""
                )
            except FlareSolverrError:
                html_raiz = ""
            candidatos_raiz = candidatos_de_item(html_raiz, raiz)
            if candidatos_raiz:
                descricao += (
                    f", embora o HTML dela tenha {len(candidatos_raiz)} link(s) de item"
                )
        achado.pendencias.append(
            Pendencia(
                descricao,
                "apontar `base_url` para a home do site (sem query) e corrigir "
                "`parse`/`parse_page`, que não reconhecem a listagem; busca continua "
                "em `search_url`/`search_page_url`",
                chave="base_url-query",
            )
        )

    if achado.cf_cookie:
        if not achado.cf_configurado:
            achado.cf_situacao = "site exige, provider não declara"
            achado.pendencias.append(
                Pendencia(
                    "o site distribui cookie `cf_clearance` "
                    f"({', '.join(achado.cf_cookie)}) mas o provider não declara "
                    "`cf_clearance_domain`",
                    "declarar `cf_clearance_domain` com o `domain` do cookie para "
                    "usar a via 'clearance em cache' (decisão de produto: sem isso "
                    "todo request passa pelo FlareSolverr)",
                )
            )
        elif achado.cf_configurado not in achado.cf_cookie:
            achado.cf_situacao = "divergente"
            achado.pendencias.append(
                Pendencia(
                    f"`cf_clearance_domain={achado.cf_configurado!r}` não é o domínio "
                    f"do cookie ({', '.join(achado.cf_cookie)})",
                    "atualizar `cf_clearance_domain` para o `domain` do cookie — é a "
                    "chave do Redis, então divergência = clearance nunca usado",
                )
            )
        else:
            achado.cf_situacao = "ok"
    elif achado.cf_configurado:
        achado.cf_situacao = "não observado nesta execução"
    else:
        achado.cf_situacao = "não usa"

    if not com_parse:
        return achado

    home = rodar_scrapy_parse(provider.base_url, timeout=timeout)
    achado.home_links = len(home.links)
    achado.home_itens = home.itens
    html = solucao.get("response", "")
    candidatos = candidatos_de_item(html, provider.base_url) if not home.links else []
    if candidatos:
        achado.home_html_candidatos = len(candidatos)
    if not home.links and not home.itens:
        achado.pendencias.append(
            Pendencia(
                "a home não gerou links nem item",
                "revisar `parse`/`parse_page` do spider e a `base_url`; rode "
                "`diagnostico.py --url <url>` para ver a resposta crua",
            )
        )
    elif not home.links:
        descricao = "a home não gerou links de item (seletor de listagem não casou)"
        if candidatos:
            descricao += (
                f"; o HTML da home tem {len(candidatos)} link(s) que parecem item, "
                "então o dado está lá e o XPath é que não casa"
            )
        if home.itens:
            descricao += (
                "; como o `parse` não reconheceu a listagem, a home caiu em "
                "`parse_item` e virou um item"
            )
        achado.pendencias.append(
            Pendencia(
                descricao,
                "revisar a condição de `parse` (que separa listagem de item) e os "
                "XPath de `parse_page`; se o site trocou de tema, os seletores "
                "precisam ser refeitos",
            )
        )

    achado.pagina2_url = url_pagina(provider, 2)
    achado.busca_qs = qs
    achado.busca_url = provider.get_search_url(qs)
    if provider.search_page_url:
        achado.busca2_url = provider.get_search_url(qs, 2)

    templates = {
        "`page_url`": (provider.page_url, achado.pagina2_url),
        "`search_url`": (provider.search_url, achado.busca_url),
        "`search_page_url`": (provider.search_page_url, achado.busca2_url),
    }
    cravados = [
        f"{nome} (`{template}`)"
        for nome, (template, _) in templates.items()
        if host_cravado(template, provider.base_url)
    ]
    if cravados:
        achado.pendencias.append(
            Pendencia(
                ", ".join(cravados)
                + " cravam o host em vez de usar `{base_url}`, então mentem sobre "
                "o domínio vigente depois de uma troca de domínio",
                "trocar o host cravado por `{base_url}` no template (o host antigo "
                "continua seguível via `append_domains`)",
            )
        )

    duplas = [
        f"{nome} ({url})"
        for nome, (_, url) in templates.items()
        if url and barra_duplicada(url)
    ]
    if duplas:
        achado.pendencias.append(
            Pendencia(
                "o template gera barra duplicada em " + ", ".join(duplas),
                "remover a barra final de `base_url` (os templates já têm `/`)",
            )
        )

    pagina2 = rodar_scrapy_parse(achado.pagina2_url, timeout=timeout)
    achado.pagina2_links = len(pagina2.links)
    achado.pagina2_itens = pagina2.itens
    if achado.pagina2_links == 0 and achado.pagina2_itens == 0:
        achado.pendencias.append(
            Pendencia(
                f"a página 2 ({achado.pagina2_url}) não gerou links nem item",
                "conferir o formato real da paginação no HTML e ajustar `page_url`",
            )
        )
    elif achado.pagina2_links == 0 and achado.pagina2_itens:
        if not home.links:
            descricao = (
                f"a página 2 ({achado.pagina2_url}) também foi parseada como item: "
                "o `parse` não reconhece listagem em nenhuma das duas páginas"
            )
            correcao = (
                "corrigir primeiro a listagem (condição de `parse` e XPath de "
                "`parse_page`); o problema não está no template de `page_url`"
            )
        else:
            descricao = f"a página 2 ({achado.pagina2_url}) foi parseada como item"
            correcao = (
                "`page_url` provavelmente aponta para página de erro (status 200) "
                "ou para uma URL de item; ajustar para o formato real do site"
            )
        achado.pendencias.append(Pendencia(descricao, correcao))

    def avaliar_busca(url: str, campo_links, campo_itens) -> AvaliacaoBusca:
        resultado = rodar_scrapy_parse(url, timeout=timeout)
        setattr(achado, campo_links, len(resultado.links))
        setattr(achado, campo_itens, resultado.itens)
        avaliacao = AvaliacaoBusca(
            url=url, links=len(resultado.links), itens=resultado.itens
        )
        erros = sorted(codigo for codigo in resultado.status if codigo >= 400)
        if erros:
            avaliacao.erro = (
                f"({url}) respondeu HTTP " + "/".join(str(c) for c in erros)
            )
            # 5xx é o site (ou o FlareSolverr) recusando; não diz que a URL é errada.
            avaliacao.bloqueio = any(codigo >= 500 for codigo in erros)
            return avaliacao
        if avaliacao.links:
            return avaliacao

        try:
            payload_busca = flaresolverr_get(url, timeout=timeout)
        except FlareSolverrError:
            # Instância fora: sem o HTML não dá para separar template de bloqueio.
            return avaliacao
        solucao_busca = solution(payload_busca)
        status_busca = solucao_busca.get("status") or 0
        titulo_busca = titulo_da_pagina(solucao_busca.get("response", ""))
        if status_busca >= 400 or parece_404(titulo_busca):
            avaliacao.erro = (
                f"({url}) devolve página de erro ({titulo_busca!r}, "
                f"status {status_busca})"
            )
            avaliacao.bloqueio = status_busca >= 500
            return avaliacao

        if avaliacao.itens:
            avaliacao.problema = (
                f"({url}) foi parseada como item: o `parse` não reconheceu a listagem"
            )
        elif candidatos_de_item(solucao_busca.get("response", ""), url):
            avaliacao.problema = (
                f"({url}) não devolveu links de item, mas o HTML tem links que "
                "parecem item — o XPath de listagem é que não casa"
            )
        return avaliacao

    busca = avaliar_busca(achado.busca_url, "busca_links", "busca_itens")
    if busca.erro:
        if busca.bloqueio:
            achado.pendencias.append(
                Pendencia(
                    f"a `search_url` {busca.erro}: a página de resultados não chega "
                    "a ser obtida (bloqueio do site ou falha do FlareSolverr), então "
                    "a busca não é parseada",
                    "repetir a análise (e conferir a instância do FlareSolverr); se o "
                    "bloqueio persistir, nenhum ajuste de template resolve",
                )
            )
        else:
            achado.pendencias.append(
                Pendencia(
                    f"a `search_url` {busca.erro}: esse caminho não é a página de "
                    "resultados do site",
                    "corrigir o template de busca; soft 404 devolve 200 e o spider "
                    "parseia a página de erro como listagem",
                )
            )
    elif busca.problema:
        achado.pendencias.append(
            Pendencia(
                f"a `search_url` {busca.problema}",
                "revisar o template de busca do provider e o XPath de listagem do "
                "spider; a busca precisa devolver a mesma lista de links da home",
            )
        )

    if achado.busca2_url and not busca.erro:
        busca2 = avaliar_busca(achado.busca2_url, "busca2_links", "busca2_itens")
        if busca2.erro:
            if busca2.bloqueio:
                achado.pendencias.append(
                    Pendencia(
                        f"a `search_page_url` {busca2.erro}: a página 2 da busca não "
                        "chega a ser obtida",
                        "repetir a análise; se o bloqueio persistir, nenhum ajuste de "
                        "template resolve",
                    )
                )
            else:
                achado.pendencias.append(
                    Pendencia(
                        f"a `search_page_url` {busca2.erro}: a busca do site não tem "
                        "essa página (o template monta um caminho inexistente)",
                        "corrigir o template de busca para o formato real da paginação "
                        "de resultados do site",
                    )
                )
        elif busca2.problema and not busca.links:
            # A busca já está quebrada na página 1: a página 2 tem a mesma causa.
            achado.pendencias.append(
                Pendencia(
                    f"a `search_page_url` {busca2.problema}",
                    "revisar o template de busca do provider e o XPath de listagem "
                    "do spider; a busca precisa devolver a mesma lista de links da home",
                )
            )

    if home.links:
        achado.amostra_url = home.links[0]
        achado.amostra_origem = "home"
    elif candidatos:
        achado.amostra_url = candidatos[0]
        achado.amostra_origem = "html"
    if achado.amostra_url:
        amostra = rodar_scrapy_parse(achado.amostra_url, timeout=timeout)
        achado.amostra_campos = sorted(amostra.campos)
        achado.amostra_faltando = sorted(amostra.campos_faltando)
        if achado.amostra_faltando:
            origem = (
                " (URL tirada do HTML da home, já que a listagem não devolveu links)"
                if achado.amostra_origem == "html"
                else ""
            )
            achado.pendencias.append(
                Pendencia(
                    "item de amostra saiu parcial (sem "
                    + ", ".join(achado.amostra_faltando)
                    + ")"
                    + origem,
                    "revisar os XPath de `parse_item` — quando falta conteúdo mas "
                    "os magnetes vêm, o tema mudou só na parte de informações",
                )
            )
    return achado


# --------------------------------------------------------------------------
# persistência: o próprio relatório guarda os dados de cada provider
# --------------------------------------------------------------------------


def carregar_dados(caminho: Path) -> Dict[str, Achado]:
    if not caminho.exists():
        return {}
    texto = caminho.read_text(encoding="utf-8")
    if MARCADOR_DADOS not in texto:
        return {}
    bloco = texto.split(MARCADOR_DADOS, 1)[1].split(FIM_DADOS, 1)[0].strip()
    try:
        dados = json.loads(bloco)
    except json.JSONDecodeError:
        return {}
    anteriores: Dict[str, Achado] = {}
    for dados_provider in dados:
        pendencias = [
            Pendencia(**pendencia) for pendencia in dados_provider.pop("pendencias", [])
        ]
        achado = Achado(**dados_provider, pendencias=pendencias)
        anteriores[achado.provider] = achado
    return anteriores


def mesclar(
    anteriores: Dict[str, Achado], novos: Dict[str, Achado], providers: List
) -> List[Achado]:
    """Todos os providers, na ordem do código; o que não foi analisado mantém."""
    resultado = []
    for provider in providers:
        if provider.slug in novos:
            resultado.append(novos[provider.slug])
        elif provider.slug in anteriores:
            resultado.append(anteriores[provider.slug])
        else:
            resultado.append(Achado(provider=provider.slug, base_url=provider.base_url))
    return resultado


# --------------------------------------------------------------------------
# render
# --------------------------------------------------------------------------


def linhas_provider(achado: Achado) -> List[str]:
    linhas = ["", f"## {achado.provider}", ""]
    linhas.append(f"- **Estado**: {achado.estado}")
    linhas.append(f"- **base_url**: `{achado.base_url}`")
    if not achado.analisado:
        linhas += [
            "",
            "**Pendências**",
            "",
            "- provider ainda não analisado por esta skill; rode "
            f"`scan.py --provider {achado.provider}`",
        ]
        return linhas
    linhas.append(f"- **Atualizado em**: {achado.atualizado_em}")
    if achado.url_final:
        sufixo = " (redirect)" if achado.redirect else ""
        linhas.append(f"- **URL final**: `{achado.url_final}`{sufixo}")
    if achado.status_http is not None:
        linhas.append(
            f"- **Resposta**: {achado.status_http} — {achado.mensagem or '-'}"
        )
    if achado.titulo:
        linhas.append(f"- **Título**: {achado.titulo}")
    cookies = ", ".join(f"`{cookie}`" for cookie in achado.cf_cookie) or "-"
    linhas.append(
        f"- **cf_clearance**: {achado.cf_situacao} "
        f"(cookie: {cookies}; provider: `{achado.cf_configurado or '-'}`)"
    )
    if achado.home_links is not None:
        extra = (
            f" (o HTML tem {achado.home_html_candidatos} link(s) que parecem item)"
            if achado.home_html_candidatos
            else ""
        )
        linhas.append(
            f"- **Listagem (home)**: {achado.home_links} links, "
            f"{achado.home_itens} itens{extra}"
        )
    if achado.pagina2_links is not None:
        linhas.append(
            f"- **Paginação**: `{achado.pagina2_url}` — "
            f"{achado.pagina2_links} links, {achado.pagina2_itens} itens"
        )
    if achado.busca_links is not None:
        linhas.append(
            f"- **Busca**: `{achado.busca_url}` — "
            f"{achado.busca_links} links, {achado.busca_itens} itens"
        )
    if achado.busca2_links is not None:
        linhas.append(
            f"- **Busca (página 2)**: `{achado.busca2_url}` — "
            f"{achado.busca2_links} links, {achado.busca2_itens} itens"
        )
    if achado.amostra_url:
        campos = ", ".join(f"`{campo}`" for campo in achado.amostra_campos) or "-"
        nota = (
            " (URL tirada do HTML da home; a listagem não devolveu links)"
            if achado.amostra_origem == "html"
            else ""
        )
        linhas.append(f"- **Item de amostra**: `{achado.amostra_url}`{nota}")
        linhas.append(f"- **Campos do item**: {campos}")

    linhas += ["", "**Pendências**", ""]
    if not achado.analisado:
        linhas.append(
            "- provider ainda não analisado por esta skill; rode "
            f"`scan.py --provider {achado.provider}`"
        )
    elif not achado.pendencias_abertas:
        linhas.append("- nenhuma")
    for pendencia in achado.pendencias_abertas:
        linhas.append(f"- {pendencia.descricao}")
        linhas.append(f"    - correção sugerida: {pendencia.correcao}")

    if achado.pendencias_aceitas:
        linhas += ["", "**Pendências aceitas**", ""]
        for pendencia in achado.pendencias_aceitas:
            linhas.append(f"- {pendencia.descricao}")
            linhas.append(f"    - observação: {pendencia.observacao}")
    return linhas


def montar_relatorio(achados: List[Achado]) -> str:
    linhas = [
        "---",
        'title: "Status dos providers"',
        f"updated_at: {hoje()}",
        "generated_by: betor-provider-scan",
        "---",
        "",
        "| Provider | Estado | Atualizado em | Pendências |",
        "|---|---|---|---|",
    ]
    for achado in achados:
        linhas.append(
            f"| `{achado.provider}` | {achado.estado} | "
            f"{achado.atualizado_em or '-'} | {len(achado.pendencias_abertas)} |"
        )

    for achado in achados:
        linhas += linhas_provider(achado)

    dados = json.dumps(
        [asdict(achado) for achado in achados], ensure_ascii=False, indent=4
    )
    linhas += [
        "",
        "---",
        "",
        "Para atualizar este relatório:",
        "",
        "```bash",
        "poetry run python .agents/skills/betor-provider-scan/scripts/scan.py",
        "```",
        "",
        MARCADOR_DADOS,
        dados,
        FIM_DADOS,
        "",
    ]
    return "\n".join(linhas)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--provider",
        action="append",
        default=[],
        help="slug do provider (pode repetir). Sem isso, analisa todos.",
    )
    parser.add_argument(
        "--sem-parse",
        action="store_true",
        help="só domínio e cf_clearance (não roda scrapy parse).",
    )
    parser.add_argument(
        "--stdout",
        action="store_true",
        help=f"imprime o relatório em vez de escrever {CAMINHO_RELATORIO.name}.",
    )
    parser.add_argument(
        "--out",
        default=str(CAMINHO_RELATORIO),
        help=f"caminho do relatório (default: {CAMINHO_RELATORIO}).",
    )
    parser.add_argument("--json", action="store_true", help="saída em JSON.")
    parser.add_argument(
        "--qs",
        default="matrix",
        help="termo usado para montar e testar a busca dos providers "
        "(default: matrix).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=900,
        help="timeout de cada scrapy parse, em segundos (default: 900).",
    )
    argumentos = parser.parse_args()

    caminho = Path(argumentos.out)
    anteriores = carregar_dados(caminho)
    todos_providers = selecionar_providers()
    selecionados = selecionar_providers(argumentos.provider)
    novos = {
        provider.slug: analisar(
            provider,
            com_parse=not argumentos.sem_parse,
            timeout=argumentos.timeout,
            qs=argumentos.qs,
        )
        for provider in selecionados
    }
    for achado in novos.values():
        aplicar_aceites(achado)
    achados = mesclar(anteriores, novos, todos_providers)

    if argumentos.json:
        print(
            json.dumps(
                [asdict(achado) for achado in achados], indent=2, ensure_ascii=False
            )
        )
    else:
        relatorio = montar_relatorio(achados)
        if argumentos.stdout:
            print(relatorio)
        else:
            caminho.write_text(relatorio + "\n", encoding="utf-8")
            print(f"relatório escrito em {caminho}")
            for achado in novos.values():
                print(
                    f"  {achado.provider:<20} {achado.estado:<14} "
                    f"{len(achado.pendencias_abertas)} pendência(s)"
                )

    return 1 if any(achado.pendencias_abertas for achado in novos.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
