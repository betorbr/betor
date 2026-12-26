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

Código de saída: 0 tudo certo, 1 algum provider analisado com pendência.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from common import (
    CAMINHO_RELATORIO,
    dominios_cf_clearance,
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


@dataclass
class Pendencia:
    descricao: str
    correcao: str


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
    amostra_campos: List[str] = field(default_factory=list)
    amostra_faltando: List[str] = field(default_factory=list)
    pendencias: List[Pendencia] = field(default_factory=list)

    @property
    def analisado(self) -> bool:
        return bool(self.atualizado_em)

    @property
    def estado(self) -> str:
        if not self.analisado:
            return "não analisado"
        if self.redirect or self.home_links == 0:
            return "quebrado"
        if self.pendencias:
            return "atenção"
        return "ok"


def analisar(provider, com_parse: bool, timeout: float) -> Achado:
    achado = Achado(
        provider=provider.slug,
        base_url=provider.base_url,
        atualizado_em=hoje(),
    )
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
    if not home.links and not home.itens:
        achado.pendencias.append(
            Pendencia(
                "a home não gerou links nem item",
                "revisar `parse`/`parse_page` do spider e a `base_url`; rode "
                "`diagnostico.py --url <url>` para ver a resposta crua",
            )
        )
    elif not home.links:
        achado.pendencias.append(
            Pendencia(
                "a home não gerou links de item (seletor de listagem não casou)",
                "revisar os XPath de `parse_page`; se o site trocou de tema, os "
                "seletores precisam ser refeitos",
            )
        )

    achado.pagina2_url = url_pagina(provider, 2)
    if "//" in achado.pagina2_url.split("://", 1)[-1]:
        achado.pendencias.append(
            Pendencia(
                f"o `page_url` gera barra duplicada ({achado.pagina2_url})",
                "remover a barra final de `base_url` (o template já tem `/`)",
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
        achado.pendencias.append(
            Pendencia(
                f"a página 2 ({achado.pagina2_url}) foi parseada como item",
                "`page_url` provavelmente aponta para página de erro (status 200) "
                "ou para uma URL de item; ajustar para o formato real do site",
            )
        )

    if home.links:
        achado.amostra_url = home.links[0]
        amostra = rodar_scrapy_parse(achado.amostra_url, timeout=timeout)
        achado.amostra_campos = sorted(amostra.campos)
        achado.amostra_faltando = sorted(amostra.campos_faltando)
        if achado.amostra_faltando:
            achado.pendencias.append(
                Pendencia(
                    "item de amostra saiu parcial (sem "
                    + ", ".join(achado.amostra_faltando)
                    + ")",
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
            resultado.append(
                Achado(provider=provider.slug, base_url=provider.base_url)
            )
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
        linhas.append(f"- **Resposta**: {achado.status_http} — {achado.mensagem or '-'}")
    if achado.titulo:
        linhas.append(f"- **Título**: {achado.titulo}")
    cookies = ", ".join(f"`{cookie}`" for cookie in achado.cf_cookie) or "-"
    linhas.append(
        f"- **cf_clearance**: {achado.cf_situacao} "
        f"(cookie: {cookies}; provider: `{achado.cf_configurado or '-'}`)"
    )
    if achado.home_links is not None:
        linhas.append(
            f"- **Listagem (home)**: {achado.home_links} links, "
            f"{achado.home_itens} itens"
        )
    if achado.pagina2_links is not None:
        linhas.append(
            f"- **Paginação**: `{achado.pagina2_url}` — "
            f"{achado.pagina2_links} links, {achado.pagina2_itens} itens"
        )
    if achado.amostra_url:
        campos = ", ".join(f"`{campo}`" for campo in achado.amostra_campos) or "-"
        linhas.append(f"- **Item de amostra**: `{achado.amostra_url}`")
        linhas.append(f"- **Campos do item**: {campos}")

    linhas += ["", "**Pendências**", ""]
    if not achado.analisado:
        linhas.append(
            "- provider ainda não analisado por esta skill; rode "
            f"`scan.py --provider {achado.provider}`"
        )
    elif not achado.pendencias:
        linhas.append("- nenhuma")
    for pendencia in achado.pendencias:
        linhas.append(f"- {pendencia.descricao}")
        linhas.append(f"    - correção sugerida: {pendencia.correcao}")
    return linhas


def montar_relatorio(achados: List[Achado]) -> str:
    linhas = [
        "---",
        'title: "Status dos providers"',
        f"updated_at: {hoje()}",
        "generated_by: betor-provider-scan",
        "---",
        "",
        "# Status dos providers",
        "",
        "Relatório gerado pela skill `betor-provider-scan` a partir de: URL final via"
        " FlareSolverr, cookie `cf_clearance`, listagem da home, página 2 e um item"
        " de amostra, todos passando pelo próprio spider.",
        "",
        "Cada provider tem a data da sua última análise: uma execução com"
        " `--provider <slug>` atualiza só aquele provider e preserva os demais.",
        "",
        "| Provider | Estado | Atualizado em | Domínio | cf_clearance | Home | Página 2 |",
        "|---|---|---|---|---|---|---|",
    ]
    for achado in achados:
        dominio = "-" if not achado.analisado else ("redirect" if achado.redirect else "ok")
        home = (
            f"{achado.home_links} links" if achado.home_links is not None else "-"
        )
        pagina2 = (
            f"{achado.pagina2_links} links"
            if achado.pagina2_links is not None
            else "-"
        )
        linhas.append(
            f"| `{achado.provider}` | {achado.estado} | "
            f"{achado.atualizado_em or '-'} | {dominio} | {achado.cf_situacao or '-'} | "
            f"{home} | {pagina2} |"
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
            provider, com_parse=not argumentos.sem_parse, timeout=argumentos.timeout
        )
        for provider in selecionados
    }
    achados = mesclar(anteriores, novos, todos_providers)

    if argumentos.json:
        print(json.dumps([asdict(achado) for achado in achados], indent=2, ensure_ascii=False))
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
                    f"{len(achado.pendencias)} pendência(s)"
                )

    return 1 if any(achado.pendencias for achado in novos.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
