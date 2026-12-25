#!/usr/bin/env python
"""Análise dos providers de scraping do BeTor.

Para cada provider (ou só os informados):

1. resolve a URL real via FlareSolverr (`solution.url`) e acusa redirect;
2. lê o domínio do cookie `cf_clearance` e compara com o `cf_clearance_domain`
   declarado no provider;
3. roda `scrapy parse` na home e na página 2 para ver se a listagem e a
   paginação ainda produzem links (e se o item isolado continua completo).

Uso:
    poetry run python .agents/skills/provider-scan/scripts/scan.py
    poetry run python .agents/skills/provider-scan/scripts/scan.py --provider bludv
    poetry run python .agents/skills/provider-scan/scripts/scan.py --sem-parse --json

Código de saída: 0 tudo certo, 1 achou pelo menos um problema.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass, field
from typing import List, Optional

from common import (
    CAMPOS_OBRIGATORIOS,
    dominios_cf_clearance,
    flaresolverr_get,
    host,
    parece_404,
    rodar_scrapy_parse,
    selecionar_providers,
    solution,
    titulo_da_pagina,
    url_pagina,
)


@dataclass
class Achado:
    provider: str
    base_url: str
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
    campos_item: List[str] = field(default_factory=list)
    problemas: List[str] = field(default_factory=list)


def analisar(provider, com_parse: bool, timeout: float) -> Achado:
    achado = Achado(provider=provider.slug, base_url=provider.base_url)
    achado.cf_configurado = provider.cf_clearance_domain

    payload = flaresolverr_get(provider.base_url, timeout=timeout)
    solucao = solution(payload)
    achado.url_final = solucao.get("url", "")
    achado.status_http = solucao.get("status")
    achado.mensagem = str(payload.get("message", ""))
    achado.titulo = titulo_da_pagina(solucao.get("response", ""))
    achado.cf_cookie = dominios_cf_clearance(payload)

    if achado.url_final and host(achado.url_final) != host(provider.base_url):
        achado.redirect = True
        achado.problemas.append(
            f"domínio mudou: {host(provider.base_url)} -> {host(achado.url_final)}"
        )

    if parece_404(achado.titulo):
        achado.problemas.append(f"base_url devolve página de erro: {achado.titulo!r}")

    if achado.cf_cookie:
        if not achado.cf_configurado:
            achado.cf_situacao = "não configurado"
            achado.problemas.append(
                "site distribui cookie cf_clearance mas o provider não declara "
                "cf_clearance_domain (nunca usa a via 'clearance em cache')"
            )
        elif achado.cf_configurado not in achado.cf_cookie:
            achado.cf_situacao = "divergente"
            achado.problemas.append(
                f"cf_clearance_domain={achado.cf_configurado!r} não é o domínio do "
                f"cookie ({', '.join(achado.cf_cookie)})"
            )
        else:
            achado.cf_situacao = "ok"
    else:
        achado.cf_situacao = "não observado"

    if not com_parse:
        return achado

    home = rodar_scrapy_parse(provider.base_url, timeout=timeout, sem_itens=False)
    achado.home_links = len(home.links)
    achado.home_itens = home.itens
    if home.links == 0 and home.itens == 0:
        achado.problemas.append("home não gerou links nem item (listagem e item)")
    elif home.links == 0:
        achado.problemas.append(
            "home não gerou links de item (seletor de listagem não casou)"
        )

    achado.pagina2_url = url_pagina(provider, 2)
    if "//" in achado.pagina2_url.split("://", 1)[-1]:
        achado.problemas.append(
            f"page_url gera barra duplicada: {achado.pagina2_url}"
        )
    pagina2 = rodar_scrapy_parse(
        achado.pagina2_url, timeout=timeout, sem_itens=False
    )
    achado.pagina2_links = len(pagina2.links)
    achado.pagina2_itens = pagina2.itens
    achado.campos_item = sorted(pagina2.campos or home.campos)
    if achado.pagina2_links == 0 and achado.pagina2_itens == 0:
        achado.problemas.append(
            f"página 2 ({achado.pagina2_url}) não gerou links nem item"
        )
    elif achado.pagina2_links == 0 and achado.pagina2_itens:
        achado.problemas.append(
            "página 2 foi parseada como item: paginação provavelmente errada "
            "(ou devolve página de erro com status 200)"
        )

    faltando = CAMPOS_OBRIGATORIOS - set(achado.campos_item)
    if achado.campos_item and faltando:
        achado.problemas.append(
            "item sem campo(s) " + ", ".join(sorted(faltando)) + " (seletor parcial)"
        )
    return achado


def imprimir(achados: List[Achado]) -> None:
    for achado in achados:
        estado = "OK" if not achado.problemas else "ATENÇÃO"
        print(f"\n[{'=' * 3}] {achado.provider} — {estado}")
        print(f"base_url:       {achado.base_url}")
        if achado.url_final:
            sufixo = " (redirect)" if achado.redirect else ""
            print(f"url final:      {achado.url_final}{sufixo}")
        if achado.status_http is not None:
            print(f"status:         {achado.status_http} | {achado.mensagem}")
        if achado.titulo:
            print(f"título:         {achado.titulo[:90]}")
        cf = ", ".join(achado.cf_cookie) or "-"
        print(
            f"cf_clearance:   {achado.cf_situacao} "
            f"(cookie: {cf} | provider: {achado.cf_configurado or '-'})"
        )
        if achado.home_links is not None:
            print(
                f"home:           {achado.home_links} links, {achado.home_itens} itens"
            )
        if achado.pagina2_links is not None:
            print(
                f"página 2:       {achado.pagina2_links} links, "
                f"{achado.pagina2_itens} itens ({achado.pagina2_url})"
            )
        if achado.campos_item:
            print(f"campos do item: {', '.join(achado.campos_item)}")
        for problema in achado.problemas:
            print(f"  ! {problema}")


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
    parser.add_argument("--json", action="store_true", help="saída em JSON.")
    parser.add_argument(
        "--timeout",
        type=float,
        default=900,
        help="timeout de cada scrapy parse, em segundos (default: 900).",
    )
    argumentos = parser.parse_args()

    providers = selecionar_providers(argumentos.provider)
    achados = [
        analisar(provider, com_parse=not argumentos.sem_parse, timeout=argumentos.timeout)
        for provider in providers
    ]

    if argumentos.json:
        print(json.dumps([asdict(achado) for achado in achados], indent=2, ensure_ascii=False))
    else:
        imprimir(achados)

    total = sum(len(achado.problemas) for achado in achados)
    if not argumentos.json:
        print(f"\n{len(achados)} provider(s) analisado(s), {total} problema(s).")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
