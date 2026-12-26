#!/usr/bin/env python
"""Diagnóstico de um cenário: uma URL e o que ela deveria produzir.

Compara o que o spider extrai com o que se espera, e diz onde está a falha:
no seletor do spider, na paginação/URL, ou no provider (Cloudflare/domínio).

Não altera código: só observa e relata.

Uso:
    # o que esta página deveria listar?
    poetry run python .agents/skills/provider-scan/scripts/diagnostico.py \\
        --url https://provider.tld/ \\
        --esperado https://provider.tld/item-a/ \\
        --esperado https://provider.tld/item-b/

    # um provider inteiro (home x página 2)
    poetry run python .agents/skills/provider-scan/scripts/diagnostico.py --provider bludv

    # uma página de item, conferindo os campos
    poetry run python .agents/skills/provider-scan/scripts/diagnostico.py \\
        --url https://provider.tld/item-a/
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from typing import List, Optional

from common import (
    dominios_cf_clearance,
    flaresolverr_get,
    parece_404,
    rodar_scrapy_parse,
    selecionar_providers,
    solution,
    titulo_da_pagina,
    url_pagina,
)


@dataclass
class Comparacao:
    esperado: str
    nos_links: bool
    no_html: bool

    @property
    def veredito(self) -> str:
        if self.nos_links:
            return "ok"
        if self.no_html:
            return "no HTML, fora dos links do spider (seletor)"
        return "ausente da página (URL/paginação/conteúdo)"


@dataclass
class Diagnostico:
    url: str
    status: Optional[int] = None
    url_final: str = ""
    mensagem: str = ""
    titulo: str = ""
    pagina_de_erro: bool = False
    cf_cookie: List[str] = field(default_factory=list)
    tamanho_html: int = 0
    status_scrapy: str = "-"
    links: List[str] = field(default_factory=list)
    itens: int = 0
    campos: List[str] = field(default_factory=list)
    campos_faltando: List[str] = field(default_factory=list)
    comparacoes: List[Comparacao] = field(default_factory=list)
    sugestoes: List[str] = field(default_factory=list)

    @property
    def tipo_pagina(self) -> str:
        if self.itens and self.links:
            return "mista (itens e links)"
        if self.itens:
            return "página de item"
        if self.links:
            return "página de listagem"
        return "nada extraído"


def diagnosticar(url: str, esperados: List[str], timeout: float) -> Diagnostico:
    diagnostico = Diagnostico(url=url)

    payload = flaresolverr_get(url, timeout=timeout)
    solucao = solution(payload)
    html = solucao.get("response") or ""
    diagnostico.status = solucao.get("status")
    diagnostico.url_final = solucao.get("url", "")
    diagnostico.mensagem = str(payload.get("message", ""))
    diagnostico.titulo = titulo_da_pagina(html)
    diagnostico.pagina_de_erro = parece_404(diagnostico.titulo)
    diagnostico.cf_cookie = dominios_cf_clearance(payload)
    diagnostico.tamanho_html = len(html)

    parse = rodar_scrapy_parse(url, timeout=timeout)
    diagnostico.links = parse.links
    diagnostico.itens = parse.itens
    diagnostico.campos = sorted(parse.campos)
    diagnostico.campos_faltando = sorted(parse.campos_faltando)
    diagnostico.status_scrapy = parse.status_resumo

    links_normalizados = {link.rstrip("/") for link in parse.links}
    for esperado in esperados:
        diagnostico.comparacoes.append(
            Comparacao(
                esperado=esperado,
                nos_links=esperado.rstrip("/") in links_normalizados,
                no_html=esperado.rstrip("/") in html.replace("&amp;", "&"),
            )
        )

    if diagnostico.pagina_de_erro:
        diagnostico.sugestoes.append(
            f"a página é de erro ({diagnostico.titulo!r}) com status "
            f"{diagnostico.status}: a URL/paginação do provider está errada — e "
            "quando o erro vem com status 200 (soft 404) o spider parseia o erro "
            "como se fosse conteúdo"
        )
    if not diagnostico.links and not diagnostico.itens:
        diagnostico.sugestoes.append(
            "o spider não extraiu nada: ou o seletor não casou, ou a página é "
            "erro/bloqueio. Compare o HTML com os XPath do `parse` do spider"
        )
    if diagnostico.campos_faltando:
        diagnostico.sugestoes.append(
            "item parcial: falta "
            + ", ".join(diagnostico.campos_faltando)
            + " — revise os XPath de `parse_item` que alimentam esses campos"
        )
    for comparacao in diagnostico.comparacoes:
        if comparacao.nos_links:
            continue
        if comparacao.no_html:
            diagnostico.sugestoes.append(
                f"`{comparacao.esperado}` está no HTML mas não nos links: o XPath "
                "de `parse_page` não casou com o markup atual (tema novo?)"
            )
        else:
            diagnostico.sugestoes.append(
                f"`{comparacao.esperado}` não existe na página: conferir se a URL "
                "testada é a certa (paginação/domínio) e se o item saiu do ar"
            )
    if diagnostico.cf_cookie:
        diagnostico.sugestoes.append(
            "site emite `cf_clearance` ("
            + ", ".join(diagnostico.cf_cookie)
            + "); conferir se o `cf_clearance_domain` do provider declara exatamente "
            "esse domínio"
        )
    return diagnostico


def imprimir(diagnostico: Diagnostico) -> None:
    print(f"\nURL: {diagnostico.url}")
    final = ""
    if (
        diagnostico.url_final
        and diagnostico.url_final.rstrip("/") != diagnostico.url.rstrip("/")
    ):
        final = f" -> {diagnostico.url_final}"
    print(f"Resposta: {diagnostico.status} {final} ({diagnostico.mensagem or '-'})")
    print(f"Título: {diagnostico.titulo or '-'}")
    if diagnostico.pagina_de_erro:
        print("  ! título indica página de erro (soft 404)")
    print(f"HTML: {diagnostico.tamanho_html} bytes")
    print(
        "cf_clearance: "
        + (", ".join(diagnostico.cf_cookie) if diagnostico.cf_cookie else "não emitido")
    )
    print(f"\nscrapy parse: status {diagnostico.status_scrapy}")
    print(
        f"tipo de página: {diagnostico.tipo_pagina} | {len(diagnostico.links)} links, "
        f"{diagnostico.itens} itens"
    )
    if diagnostico.campos:
        print(f"campos do item: {', '.join(diagnostico.campos)}")
    for link in diagnostico.links[:5]:
        print(f"  link: {link}")
    if len(diagnostico.links) > 5:
        print(f"  ... (+{len(diagnostico.links) - 5} links)")

    if diagnostico.comparacoes:
        print("\nesperado vs. extraído:")
        for comparacao in diagnostico.comparacoes:
            print(f"  [{comparacao.veredito}] {comparacao.esperado}")

    if diagnostico.sugestoes:
        print("\ndiagnóstico:")
        for sugestao in diagnostico.sugestoes:
            print(f"  - {sugestao}")
    else:
        print("\ndiagnóstico: cenário bateu — nada a apontar.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", help="URL a diagnosticar.")
    parser.add_argument(
        "--esperado",
        action="append",
        default=[],
        help="URL que a página deveria produzir (pode repetir).",
    )
    parser.add_argument(
        "--provider",
        action="append",
        default=[],
        help="slug do provider: compara home com a página informada em --pagina.",
    )
    parser.add_argument(
        "--pagina", type=int, default=2, help="página usada com --provider."
    )
    parser.add_argument(
        "--timeout", type=float, default=900, help="timeout de cada scrapy parse."
    )
    parser.add_argument("--json", action="store_true", help="saída em JSON.")
    argumentos = parser.parse_args()

    if not argumentos.url and not argumentos.provider:
        parser.error("informe --url ou --provider")

    urls: List[str] = []
    if argumentos.url:
        urls.append(argumentos.url)
    for provider in selecionar_providers(argumentos.provider) if argumentos.provider else []:
        urls.append(provider.base_url)
        urls.append(url_pagina(provider, argumentos.pagina))

    diagnosticos = [
        diagnosticar(url, argumentos.esperado, argumentos.timeout) for url in urls
    ]

    if argumentos.json:
        print(
            json.dumps(
                [
                    {
                        **{
                            campo: getattr(diagnostico, campo)
                            for campo in (
                                "url",
                                "status",
                                "url_final",
                                "titulo",
                                "pagina_de_erro",
                                "cf_cookie",
                                "tamanho_html",
                                "status_scrapy",
                                "links",
                                "itens",
                                "campos",
                                "campos_faltando",
                                "tipo_pagina",
                                "sugestoes",
                            )
                        },
                        "comparacoes": [
                            {
                                "esperado": comparacao.esperado,
                                "nos_links": comparacao.nos_links,
                                "no_html": comparacao.no_html,
                                "veredito": comparacao.veredito,
                            }
                            for comparacao in diagnostico.comparacoes
                        ],
                    }
                    for diagnostico in diagnosticos
                ],
                indent=2,
                ensure_ascii=False,
            )
        )
    else:
        for diagnostico in diagnosticos:
            imprimir(diagnostico)
        if len(diagnosticos) > 1:
            primeira, segunda = diagnosticos[0], diagnosticos[1]
            repetidos = set(primeira.links) & set(segunda.links)
            print(
                f"\n{primeira.url} x {segunda.url}: "
                f"{len(primeira.links)} x {len(segunda.links)} links, "
                f"{len(repetidos)} em comum"
            )
            if primeira.links and set(primeira.links) == set(segunda.links):
                print("  ! as duas páginas listam exatamente os mesmos itens: a paginação não está sendo aplicada")

    return 0


if __name__ == "__main__":
    sys.exit(main())
