"""Utilidades compartilhadas pelos scripts da skill provider-scan.

Os scripts assumem que rodam com o repositório como diretório de trabalho, mas
não confiam nisso: mudam para a raiz do repositório (onde ficam `.env`,
`scrapy.cfg` e `poetry`) antes de importar `betor`.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Set

_REPO_ROOT = Path(__file__).resolve().parents[4]
os.chdir(_REPO_ROOT)
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import httpx  # noqa: E402

from betor.providers import PROVIDERS, Provider  # noqa: E402
from betor.settings import flaresolverr_settings  # noqa: E402

CAMINHO_RELATORIO = _REPO_ROOT / "PROVIDERS.md"

# Campos que todo item deveria ter quando o seletor do spider está saudável.
CAMPOS_OBRIGATORIOS: Set[str] = {"magnet_uris", "raw_title"}

_TITULO_404 = re.compile(r"(404|não encontrad|nao encontrad|not found)", re.I)
_LINK = re.compile(r"<GET (\S+)>")
_STATUS = re.compile(r"'downloader/response_status_count/(\d+)': (\d+)")
_ITEM = re.compile(r"'provider_slug': ")
_CAMPO = re.compile(r"'([a-z_]+)':")


# --------------------------------------------------------------------------
# providers
# --------------------------------------------------------------------------


def selecionar_providers(slugs: Sequence[str] = ()) -> List[Provider]:
    """Devolve os providers pedidos (ou todos, quando nenhum é informado)."""
    por_slug = {provider.slug: provider for provider in PROVIDERS}
    if not slugs:
        return list(PROVIDERS)
    desconhecidos = [slug for slug in slugs if slug not in por_slug]
    if desconhecidos:
        raise SystemExit(
            "slug(s) desconhecido(s): "
            + ", ".join(desconhecidos)
            + "\nDisponíveis: "
            + ", ".join(por_slug)
        )
    return [por_slug[slug] for slug in slugs]


def host(url: str) -> str:
    try:
        return httpx.URL(url).host or url
    except Exception:  # noqa: BLE001 - URL malformada é dado de entrada
        return url


def url_pagina(provider: Provider, pagina: int) -> str:
    return provider.get_page_url(pagina)


def hoje() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


# --------------------------------------------------------------------------
# FlareSolverr
# --------------------------------------------------------------------------


def flaresolverr_base_url() -> str:
    base_url = flaresolverr_settings.base_url
    if not base_url:
        raise SystemExit(
            "FLARESOLVERR_BASE_URL não está definido no .env.\n"
            "Peça a URL da instância ao usuário (ex.: FLARESOLVERR_BASE_URL=https://...)\n"
            "e rode de novo."
        )
    return base_url.rstrip("/")


def flaresolverr_get(url: str, timeout: float = 180, max_timeout: int = 60000) -> dict:
    """Pede `request.get` ao FlareSolverr e devolve o JSON completo."""
    try:
        resposta = httpx.post(
            f"{flaresolverr_base_url()}/v1",
            json={"cmd": "request.get", "url": url, "maxTimeout": max_timeout},
            timeout=timeout,
        )
    except httpx.HTTPError as erro:
        raise SystemExit(
            f"Falha ao falar com o FlareSolverr ({flaresolverr_base_url()}): {erro}"
        ) from erro
    resposta.raise_for_status()
    return resposta.json()


def solution(payload: dict) -> dict:
    return payload.get("solution") or {}


def dominios_cf_clearance(payload: dict) -> List[str]:
    """Domínios dos cookies `cf_clearance` presentes na resposta."""
    return [
        cookie.get("domain", "")
        for cookie in (solution(payload).get("cookies") or [])
        if cookie.get("name") == "cf_clearance"
    ]


# --------------------------------------------------------------------------
# scrapy parse
# --------------------------------------------------------------------------


@dataclass
class ResultadoParse:
    url: str
    links: List[str] = field(default_factory=list)
    itens: int = 0
    campos: Set[str] = field(default_factory=set)
    status: Dict[int, int] = field(default_factory=dict)
    saida: str = ""

    @property
    def campos_faltando(self) -> Set[str]:
        if not self.itens:
            return set()
        return CAMPOS_OBRIGATORIOS - self.campos

    @property
    def status_resumo(self) -> str:
        if not self.status:
            return "-"
        return ", ".join(
            f"{codigo}x{quantidade}"
            for codigo, quantidade in sorted(self.status.items())
        )


def rodar_scrapy_parse(
    url: str,
    *,
    profundidade: int = 1,
    sem_itens: bool = False,
    timeout: float = 900,
) -> ResultadoParse:
    """Roda `scrapy parse` de verdade (mesmos middlewares/spider) e resume."""
    comando = [
        sys.executable,
        "-m",
        "scrapy",
        "parse",
        url,
        "-L",
        "INFO",
        "-d",
        str(profundidade),
    ]
    if sem_itens:
        comando.append("--noitems")
    try:
        processo = subprocess.run(
            comando,
            cwd=_REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return ResultadoParse(url=url, saida=f"timeout após {timeout}s")

    saida = processo.stdout + processo.stderr
    resultado = ResultadoParse(url=url, saida=saida)
    resultado.links = sorted(set(_LINK.findall(saida)))
    resultado.status = {
        int(codigo): int(quantidade) for codigo, quantidade in _STATUS.findall(saida)
    }
    resultado.itens = len(_ITEM.findall(saida))
    if "# Scraped Items" in saida:
        bloco_itens = saida.split("# Scraped Items", 1)[1].split("# Requests", 1)[0]
        resultado.campos = set(_CAMPO.findall(bloco_itens))
    return resultado


# --------------------------------------------------------------------------
# formatação
# --------------------------------------------------------------------------


def titulo_da_pagina(html: str) -> str:
    encontrado = re.search(r"<title[^>]*>(.*?)</title>", html or "", re.S | re.I)
    return re.sub(r"\s+", " ", encontrado.group(1)).strip() if encontrado else ""


def parece_404(titulo: str) -> bool:
    return bool(_TITULO_404.search(titulo or ""))


def links_presentes_no_html(html: str) -> Set[str]:
    """Links `<a href>` (absolutos ou não) presentes no HTML bruto."""
    encontrados = set(re.findall(r'href=["\']([^"\'#]+)["\']', html or ""))
    return encontrados


def normalizar_urls(urls: Iterable[str], base: str) -> Set[str]:
    normalizadas: Set[str] = set()
    for url in urls:
        if url.startswith("http"):
            normalizadas.add(url.rstrip("/"))
        else:
            try:
                normalizadas.add(str(httpx.URL(base).join(url)).rstrip("/"))
            except Exception:  # noqa: BLE001
                continue
    return normalizadas
