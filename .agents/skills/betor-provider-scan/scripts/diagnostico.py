#!/usr/bin/env python
"""Diagnóstico de um cenário: uma URL e o que ela deveria produzir.

Cruza duas leituras da mesma página — FlareSolverr (status, título, cookies,
HTML bruto) e `scrapy parse` (o que o spider de fato extraiu) — e diz onde está a
falha: no seletor do spider, na paginação/URL, no provider (Cloudflare/domínio)
ou no dado esperado.

Não altera código: só observa e relata.

Uso:
    # o que esta página deveria listar?
    poetry run python .agents/skills/betor-provider-scan/scripts/diagnostico.py \\
        --url https://provider.tld/ \\
        --esperado https://provider.tld/item-a/ \\
        --esperado https://provider.tld/item-b/

    # o que esta página de item deveria capturar em cada campo?
    poetry run python .agents/skills/betor-provider-scan/scripts/diagnostico.py \\
        --url https://provider.tld/item-a/ \\
        --campo title="Título Original" \\
        --campo audio="portugues e ingles" \\
        --campo qualidade="WEB-DL" \\
        --campo imdb_id=tt00000000

    # um provider inteiro (home x página 2)
    poetry run python .agents/skills/betor-provider-scan/scripts/diagnostico.py --provider bludv
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

from common import (
    dominios_cf_clearance,
    flaresolverr_get,
    linhas_do_spider,
    normalizar_campo,
    normalizar_texto,
    parece_404,
    resolver_campo,
    rodar_scrapy_parse,
    spider_usa_extract_fields,
    selecionar_providers,
    solution,
    titulo_da_pagina,
    url_pagina,
)

_NOMES_IDIOMA = {
    "pt": ("portugues", "portuguese", "dublado", "ptbr", "pt-br"),
    "en": ("ingles", "english", "dual audio", "dual"),
    "es": ("espanhol", "spanish"),
}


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
class ComparacaoCampo:
    campo: str
    esperado: str
    extraido: List[str]
    normalizado: List[str]
    ok: bool
    no_html: bool

    @property
    def veredito(self) -> str:
        if self.ok:
            return "ok"
        if not self.extraido:
            return "campo não extraído"
        if self.no_html:
            return "valor está no HTML, mas saiu diferente"
        return "valor não aparece no HTML"


@dataclass
class Diagnostico:
    url: str
    provider: str = ""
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
    comparacoes_campo: List[ComparacaoCampo] = field(default_factory=list)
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


def evidencia_no_html(campo: str, esperado: str, html: str) -> bool:
    """O valor esperado (ou um sinônimo dele) aparece no HTML bruto?"""
    html_texto = normalizar_texto(html)
    html_sem_pontuacao = re.sub(r"[^a-z0-9]", "", html_texto)
    if campo == "languages":
        for idioma in normalizar_campo("languages", esperado):
            nomes = _NOMES_IDIOMA.get(idioma, (idioma,))
            if any(normalizar_texto(nome) in html_texto for nome in nomes):
                return True
        return False
    esperado_normalizado = normalizar_texto(esperado)
    if esperado_normalizado and esperado_normalizado in html_texto:
        return True
    esperado_sem_pontuacao = re.sub(r"[^a-z0-9]", "", esperado_normalizado)
    return bool(esperado_sem_pontuacao) and esperado_sem_pontuacao in html_sem_pontuacao


def diagnosticar(
    url: str,
    esperados: List[str],
    campos: List[str],
    timeout: float,
    provider: str = "",
) -> Diagnostico:
    diagnostico = Diagnostico(url=url, provider=provider)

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
    if not diagnostico.provider and parse.itens_dados:
        # o próprio loader grava provider_slug em todo item
        diagnostico.provider = str(parse.itens_dados[0].get("provider_slug") or "")

    links_normalizados = {link.rstrip("/") for link in parse.links}
    for esperado in esperados:
        diagnostico.comparacoes.append(
            Comparacao(
                esperado=esperado,
                nos_links=esperado.rstrip("/") in links_normalizados,
                no_html=esperado.rstrip("/") in html.replace("&amp;", "&"),
            )
        )

    for definicao in campos:
        if "=" not in definicao:
            raise SystemExit(
                f"--campo inválido: {definicao!r}. Use --campo campo=valor"
            )
        nome, valor_esperado = definicao.split("=", 1)
        campo = resolver_campo(nome)
        esperado = normalizar_campo(campo, valor_esperado.strip())
        extraido: List[str] = []
        normalizado: Set[str] = set()
        for item in parse.itens_dados:
            if campo not in item:
                continue
            valor = item[campo]
            normalizado |= normalizar_campo(campo, valor)
            brutos = valor if isinstance(valor, (set, list, tuple)) else [valor]
            for bruto in brutos:
                texto = str(bruto)
                if texto not in extraido:
                    extraido.append(texto)
        comparacao = ComparacaoCampo(
            campo=campo,
            esperado=valor_esperado.strip(),
            extraido=extraido,
            normalizado=sorted(normalizado),
            ok=bool(esperado) and esperado == normalizado,
            no_html=evidencia_no_html(campo, valor_esperado.strip(), html),
        )
        diagnostico.comparacoes_campo.append(comparacao)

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
    for comparacao in diagnostico.comparacoes_campo:
        if comparacao.ok:
            continue
        if not comparacao.extraido:
            diagnostico.sugestoes.append(
                f"`{comparacao.campo}` não foi extraído"
                + (
                    ": o valor esperado aparece no HTML, então o seletor é o "
                    "problema (o dado está lá, o spider não pegou)"
                    if comparacao.no_html
                    else ": e o valor esperado não aparece no HTML — conferir se a "
                    "página é a certa e se o dado não vem por JavaScript"
                )
            )
        elif comparacao.no_html:
            diagnostico.sugestoes.append(
                f"`{comparacao.campo}` saiu como {comparacao.extraido} em vez de "
                f"{comparacao.esperado!r}: ou o seletor pegou outro trecho do "
                "HTML, ou o esperado é mais específico do que o campo modela "
                "(ex.: qualidade sem resolução, idioma com variante)"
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
    print(f"Resposta: {diagnostico.status}{final} ({diagnostico.mensagem or '-'})")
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
        print("\nesperado vs. extraído (links):")
        for comparacao in diagnostico.comparacoes:
            print(f"  [{comparacao.veredito}] {comparacao.esperado}")

    if diagnostico.comparacoes_campo:
        print("\nesperado vs. extraído (campos):")
        for comparacao in diagnostico.comparacoes_campo:
            extraido = ", ".join(comparacao.extraido) or "-"
            print(
                f"  [{comparacao.veredito}] {comparacao.campo}: "
                f"esperado {comparacao.esperado!r} | extraído: {extraido}"
            )
            if comparacao.ok:
                continue
            seletores = linhas_do_spider(diagnostico.provider, comparacao.campo)
            for linha in seletores:
                print(f"      seletor no spider: {linha}")
            if not seletores and spider_usa_extract_fields(diagnostico.provider):
                print(
                    "      seletor no spider: campo vem do bloco "
                    "`extract_fields` (texto das informações), não de um "
                    "add_xpath dedicado"
                )

    if diagnostico.sugestoes:
        print("\ndiagnóstico:")
        for sugestao in diagnostico.sugestoes:
            print(f"  - {sugestao}")
    else:
        print("\ndiagnóstico: cenário bateu — nada a apontar.")


def serializar(diagnostico: Diagnostico) -> Dict[str, object]:
    dados: Dict[str, object] = {
        campo: getattr(diagnostico, campo)
        for campo in (
            "url",
            "provider",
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
    }
    dados["comparacoes"] = [
        {
            "esperado": comparacao.esperado,
            "nos_links": comparacao.nos_links,
            "no_html": comparacao.no_html,
            "veredito": comparacao.veredito,
        }
        for comparacao in diagnostico.comparacoes
    ]
    dados["comparacoes_campo"] = [
        {
            "campo": comparacao.campo,
            "esperado": comparacao.esperado,
            "extraido": comparacao.extraido,
            "extraido_normalizado": comparacao.normalizado,
            "ok": comparacao.ok,
            "no_html": comparacao.no_html,
            "veredito": comparacao.veredito,
            "seletores": linhas_do_spider(diagnostico.provider, comparacao.campo),
        }
        for comparacao in diagnostico.comparacoes_campo
    ]
    return dados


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
        "--campo",
        action="append",
        default=[],
        help=(
            "campo=valor esperado no item, ex.: --campo title=\"I Swear\" "
            "--campo audio=\"portugues e ingles\" --campo qualidade=WEB-DL "
            "--campo imdb_id=tt00000000"
        ),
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

    alvos: List[tuple[str, str]] = []
    if argumentos.url:
        alvos.append((argumentos.url, ""))
    for provider in (
        selecionar_providers(argumentos.provider) if argumentos.provider else []
    ):
        alvos.append((provider.base_url, provider.slug))
        alvos.append((url_pagina(provider, argumentos.pagina), provider.slug))

    diagnosticos = [
        diagnosticar(
            url,
            argumentos.esperado,
            argumentos.campo,
            argumentos.timeout,
            provider=slug,
        )
        for url, slug in alvos
    ]

    if argumentos.json:
        print(
            json.dumps(
                [serializar(diagnostico) for diagnostico in diagnosticos],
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
                print(
                    "  ! as duas páginas listam exatamente os mesmos itens: a "
                    "paginação não está sendo aplicada"
                )

    return 0


if __name__ == "__main__":
    sys.exit(main())
