"""Utilidades compartilhadas pelos scripts da skill betor-provider-scan.

Os scripts assumem que rodam com o repositório como diretório de trabalho, mas
não confiam nisso: mudam para a raiz do repositório (onde ficam `.env`,
`scrapy.cfg` e `poetry`) antes de importar `betor`.
"""

from __future__ import annotations

import ast
import os
import re
import subprocess
import sys
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set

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
_NOTA_MARCADOR = re.compile(r"^\s*#\s*provider-scan:\s*aceita\s+([A-Za-z0-9_-]+)\s*$")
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


class FlareSolverrError(RuntimeError):
    """A instância respondeu, mas não entregou a página pedida."""

    def __init__(self, url: str, status: int, mensagem: str = "") -> None:
        self.url = url
        self.status = status
        self.mensagem = mensagem
        detalhe = f"HTTP {status}" + (f": {mensagem}" if mensagem else "")
        super().__init__(f"{detalhe} ao pedir {url}")


def flaresolverr_get(url: str, timeout: float = 180, max_timeout: int = 60000) -> dict:
    """Pede `request.get` ao FlareSolverr e devolve o JSON completo.

    Levanta `FlareSolverrError` quando a instância responde com erro (o caso
    típico é `Error solving the challenge. Timeout`, um 500): quem chama decide
    se aquilo é pendência do provider ou só um dado que não deu para observar.
    """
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
    if resposta.is_error:
        try:
            mensagem = str(resposta.json().get("message", ""))
        except ValueError:
            mensagem = resposta.text[:200]
        raise FlareSolverrError(url, resposta.status_code, mensagem)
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
    itens_dados: List[Dict[str, object]] = field(default_factory=list)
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
    resultado.itens_dados = extrair_itens(saida)
    if resultado.itens_dados:
        resultado.campos = {
            campo for item in resultado.itens_dados for campo in item.keys()
        }
    elif "# Scraped Items" in saida:
        bloco_itens = saida.split("# Scraped Items", 1)[1].split("# Requests", 1)[0]
        resultado.campos = set(_CAMPO.findall(bloco_itens))
    return resultado


def extrair_itens(saida: str) -> List[Dict[str, object]]:
    """Recupera os itens impressos pelo `scrapy parse`.

    A saída é `pprint` de objetos Python (com enums no meio, tipo
    `<QualityEnum.webdl: 'WEBDL'>`): normaliza os enums para string e avalia.
    """
    if "# Scraped Items" not in saida:
        return []
    bloco = saida.split("# Scraped Items", 1)[1].split("# Requests", 1)[0]
    linhas = bloco.splitlines()
    inicio = next((i for i, linha in enumerate(linhas) if linha.startswith("[")), None)
    if inicio is None:
        return []
    recorte = re.sub(r"<[A-Za-z_.]+: '([^']*)'>", r"'\1'", "\n".join(linhas[inicio:]))
    try:
        itens = ast.literal_eval(recorte.strip())
    except (SyntaxError, ValueError):
        return []
    return [item for item in itens if isinstance(item, dict)]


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


# --------------------------------------------------------------------------
# comparação de campos esperados x extraídos
# --------------------------------------------------------------------------

ALIASES_CAMPO = {
    "titulo": "title",
    "título": "title",
    "title": "title",
    "titulo_original": "title",
    "titulo_traduzido": "translated_title",
    "translated_title": "translated_title",
    "raw_title": "raw_title",
    "audio": "languages",
    "áudio": "languages",
    "idiomas": "languages",
    "languages": "languages",
    "qualidade": "qualitys",
    "quality": "qualitys",
    "qualitys": "qualitys",
    "imdb": "imdb_id",
    "imdb_id": "imdb_id",
    "magnet": "magnet_uris",
    "magnet_uris": "magnet_uris",
}

ALIASES_IDIOMA = {
    "pt": "pt",
    "ptbr": "pt",
    "portugues": "pt",
    "br": "pt",
    "en": "en",
    "ingles": "en",
    "english": "en",
    "es": "es",
    "espanhol": "es",
    "spanish": "es",
}


def normalizar_texto(valor: object) -> str:
    texto = unicodedata.normalize("NFKD", str(valor))
    texto = "".join(caractere for caractere in texto if not unicodedata.combining(caractere))
    return re.sub(r"\s+", " ", texto).strip().lower()


def normalizar_conjunto(valor: object, aliases: Dict[str, str]) -> Set[str]:
    if isinstance(valor, (set, list, tuple)):
        tokens = [str(item) for item in valor]
    else:
        tokens = re.split(r"[,;/&]|\s+e\s+", str(valor))
    normalizados = set()
    for token in tokens:
        chave = re.sub(r"[^a-z0-9]", "", normalizar_texto(token))
        if not chave:
            continue
        normalizados.add(aliases.get(chave, chave))
    return normalizados


def normalizar_qualidades(valor: object) -> Set[str]:
    if isinstance(valor, (set, list, tuple)):
        tokens = [str(item) for item in valor]
    else:
        tokens = [str(valor)]
    return {
        re.sub(r"[^a-z0-9]", "", normalizar_texto(token))
        for token in tokens
        if re.sub(r"[^a-z0-9]", "", normalizar_texto(token))
    }


def normalizar_campo(campo: str, valor: object) -> Set[str]:
    if campo == "languages":
        return normalizar_conjunto(valor, ALIASES_IDIOMA)
    if campo == "qualitys":
        return normalizar_qualidades(valor)
    if campo == "imdb_id":
        return {normalizar_texto(valor)}
    return normalizar_conjunto(valor, {})


def resolver_campo(nome: str) -> str:
    chave = normalizar_texto(nome).replace(" ", "_")
    if chave in ALIASES_CAMPO:
        return ALIASES_CAMPO[chave]
    return chave


def caminho_do_provider(slug: str) -> Path:
    return _REPO_ROOT / "betor" / "providers" / f"{slug.replace('-', '_')}.py"


def aceites_do_provider(slug: str) -> Dict[str, str]:
    """Pendências aceitas pelo provider, com a justificativa de cada uma.

    O provider declara o aceite num comentário do próprio arquivo de definição,
    no formato:

        # provider-scan: aceita <chave>
        # <justificativa, linha a linha>

    A justificativa são as linhas de comentário que vêm logo abaixo do marcador;
    qualquer linha que não seja comentário encerra o bloco. Aceite sem
    justificativa é ignorado (a pendência continua aberta): suprimir sem
    explicar por quê não é aceite, é esconder.
    """
    arquivo = caminho_do_provider(slug)
    if not arquivo.exists():
        return {}
    aceites: Dict[str, str] = {}
    chave: Optional[str] = None
    for linha in arquivo.read_text(encoding="utf-8").splitlines():
        marcador = _NOTA_MARCADOR.match(linha)
        if marcador:
            chave = marcador.group(1)
            aceites.setdefault(chave, "")
            continue
        if chave is None:
            continue
        if not linha.strip().startswith("#"):
            chave = None
            continue
        texto = linha.strip().lstrip("#").strip()
        if texto and not _NOTA_MARCADOR.match(texto):
            aceites[chave] = f"{aceites[chave]} {texto}".strip()
    return {aceite: nota for aceite, nota in aceites.items() if nota}


def caminho_do_spider(slug: str) -> Path:
    return _REPO_ROOT / "betor_scrapy" / "spiders" / f"{slug.replace('-', '_')}.py"


def linhas_do_spider(slug: str, campo: str) -> List[str]:
    """Trechos do spider que alimentam o campo (para apontar o seletor)."""
    arquivo = caminho_do_spider(slug)
    if not arquivo.exists():
        return []
    linhas = arquivo.read_text().splitlines()
    achados = []
    for numero, linha in enumerate(linhas, 1):
        if f'"{campo}"' not in linha:
            continue
        trecho = [linha]
        while ")" not in trecho[-1] and len(trecho) < 4:
            proxima = numero - 1 + len(trecho)
            if proxima >= len(linhas):
                break
            trecho.append(linhas[proxima])
        achados.append(
            f"{arquivo.name}:{numero}: "
            + " ".join(parte.strip() for parte in trecho)
        )
    return achados


def spider_usa_extract_fields(slug: str) -> bool:
    arquivo = caminho_do_spider(slug)
    return arquivo.exists() and "extract_fields" in arquivo.read_text()
