#!/usr/bin/env python
"""Roda `scrapy parse` numa URL e resume o que o spider extraiu.

Serve para decidir onde está o problema: no seletor do spider, na paginação ou
no provider (domínio/Cloudflare). Não passa pelas pipelines: nada é gravado em
`raw_items` nem em `job_monitors`.

Uso:
    poetry run python .agents/skills/provider-scan/scripts/check_parse.py URL
    poetry run python .agents/skills/provider-scan/scripts/check_parse.py URL --profundidade 2
    poetry run python .agents/skills/provider-scan/scripts/check_parse.py --provider bludv
    poetry run python .agents/skills/provider-scan/scripts/check_parse.py --provider bludv --pagina 3
"""

from __future__ import annotations

import argparse
import json
import sys

from common import (
    CAMPOS_OBRIGATORIOS,
    parece_404,
    rodar_scrapy_parse,
    selecionar_providers,
    titulo_da_pagina,
    url_pagina,
)


def veredito(dados: dict) -> str:
    itens, links = dados["itens"], dados["links"]
    if itens and links:
        return f"{itens} item(s) e {links} link(s) extraídos"
    if itens:
        return f"página de item: {itens} item(s) extraído(s)"
    if links:
        return f"página de listagem: {links} link(s) para seguir"
    return "nada extraído: seletor não casou (ou a página é uma erro com status 200)"


def resumo(resultado, com_titulo: bool) -> dict:
    dados = {
        "url": resultado.url,
        "status": resultado.status_resumo,
        "itens": resultado.itens,
        "campos": sorted(resultado.campos),
        "campos_faltando": sorted(resultado.campos_faltando),
        "links": len(resultado.links),
    }
    if com_titulo:
        from common import flaresolverr_get, solution

        payload = flaresolverr_get(resultado.url)
        titulo = titulo_da_pagina(solution(payload).get("response", ""))
        dados["titulo"] = titulo
        dados["pagina_de_erro"] = parece_404(titulo)
    return dados


def imprimir(dados: dict) -> None:
    print(f"\nURL: {dados['url']}")
    print(f"status: {dados['status']}")
    if "titulo" in dados:
        aviso = " (página de erro!)" if dados.get("pagina_de_erro") else ""
        print(f"título: {dados['titulo'][:90]}{aviso}")
    if dados["itens"]:
        print(f"itens: {dados['itens']}")
        print(f"campos: {', '.join(dados['campos']) or '-'}")
        if dados["campos_faltando"]:
            print(
                "  ! item parcial: falta "
                + ", ".join(dados["campos_faltando"])
                + " (esperado ao menos: "
                + ", ".join(sorted(CAMPOS_OBRIGATORIOS))
                + ")"
            )
    else:
        print("itens: 0")
    print(veredito(dados))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", nargs="?", help="URL a ser parseada.")
    parser.add_argument(
        "--provider",
        action="append",
        default=[],
        help="slug do provider: testa a home e a página informada (pode repetir).",
    )
    parser.add_argument(
        "--pagina", type=int, default=2, help="página usada com --provider (default: 2)."
    )
    parser.add_argument(
        "--profundidade", type=int, default=1, help="valor de -d no scrapy parse."
    )
    parser.add_argument(
        "--titulo",
        action="store_true",
        help="busca o <title> via FlareSolverr (pega 404 com status 200).",
    )
    parser.add_argument("--json", action="store_true", help="saída em JSON.")
    argumentos = parser.parse_args()

    if not argumentos.url and not argumentos.provider:
        parser.error("informe uma URL ou --provider")

    urls = []
    if argumentos.url:
        urls.append(argumentos.url)
    for provider in (
        selecionar_providers(argumentos.provider) if argumentos.provider else []
    ):
        urls.append(provider.base_url)
        urls.append(url_pagina(provider, argumentos.pagina))

    resultados = [
        resumo(
            rodar_scrapy_parse(
                url, profundidade=argumentos.profundidade, sem_itens=False
            ),
            com_titulo=argumentos.titulo,
        )
        for url in urls
    ]

    if argumentos.json:
        print(json.dumps(resultados, indent=2, ensure_ascii=False))
    else:
        for dados in resultados:
            imprimir(dados)
    return 0


if __name__ == "__main__":
    sys.exit(main())
