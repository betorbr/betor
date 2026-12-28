#!/usr/bin/env python
"""Lê o PROVIDERS.md e mostra as pendências por provider.

Sem `--provider`, lista todos os providers com a contagem de pendências (é como
a skill descobre o que há para corrigir quando o usuário não diz qual).
Com `--provider`, mostra as pendências daquele provider (descrição + correção
sugerida) e a data da última análise.

Uso:
    poetry run python .agents/skills/betor-provider-fix/scripts/pendencias.py
    poetry run python .agents/skills/betor-provider-fix/scripts/pendencias.py --provider bludv
    poetry run python .agents/skills/betor-provider-fix/scripts/pendencias.py --json

Código de saída: 0 sem pendência, 1 com pendência (ou provider desconhecido).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional

_RAIZ = Path(__file__).resolve().parents[4]
os.chdir(_RAIZ)

RELATORIO = _RAIZ / "PROVIDERS.md"
MARCADOR_DADOS = "<!-- betor-provider-scan-data"
FIM_DADOS = "-->"


def carregar_providers() -> List[dict]:
    if not RELATORIO.exists():
        raise SystemExit(
            f"{RELATORIO.name} não existe. Rode antes o relatório da skill "
            "provider-scan:\n  poetry run python "
            ".agents/skills/betor-provider-scan/scripts/scan.py"
        )
    texto = RELATORIO.read_text(encoding="utf-8")
    if MARCADOR_DADOS not in texto:
        raise SystemExit(
            f"{RELATORIO.name} não tem os dados da análise "
            "(bloco `betor-provider-scan-data`). Regenere com a skill betor-provider-scan."
        )
    bloco = texto.split(MARCADOR_DADOS, 1)[1].split(FIM_DADOS, 1)[0].strip()
    try:
        return json.loads(bloco)
    except json.JSONDecodeError as erro:
        raise SystemExit(f"Dados do relatório ilegíveis: {erro}") from erro


def estado(provider: dict) -> str:
    if not provider.get("atualizado_em"):
        return "não analisado"
    if provider.get("redirect") or provider.get("home_links") == 0:
        return "quebrado"
    if provider.get("pendencias"):
        return "atenção"
    return "ok"


def resumo(providers: List[dict]) -> None:
    largura_slug = max(len(provider["provider"]) for provider in providers)
    print(f"{'provider':<{largura_slug}}  {'estado':<14} {'pendências':>10}  atualizado em")
    print(f"{'-' * largura_slug}  {'-' * 14} {'-' * 10}  {'-' * 13}")
    total = 0
    for provider in providers:
        quantidade = len(provider.get("pendencias") or [])
        total += quantidade
        print(
            f"{provider['provider']:<{largura_slug}}  {estado(provider):<14} "
            f"{quantidade:>10}  {provider.get('atualizado_em') or '-'}"
        )
    print(f"\n{len(providers)} providers, {total} pendência(s) no total.")


def detalhar(provider: dict, pendencia_filtro: Optional[int]) -> int:
    pendencias = provider.get("pendencias") or []
    print(f"\n## {provider['provider']} — {estado(provider)}")
    print(f"base_url: {provider.get('base_url')}")
    if provider.get("atualizado_em"):
        print(f"atualizado em: {provider['atualizado_em']}")
    if not pendencias:
        print("\nNenhuma pendência registrada. Nada a corrigir.")
        return 0
    print(f"\n{len(pendencias)} pendência(s):\n")
    for indice, pendencia in enumerate(pendencias, 1):
        if pendencia_filtro is not None and indice != pendencia_filtro:
            continue
        print(f"{indice}. {pendencia['descricao']}")
        print(f"    correção sugerida: {pendencia['correcao']}")
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--provider", help="slug do provider a detalhar (sem isso, lista todos)."
    )
    parser.add_argument(
        "--pendencia",
        type=int,
        help="número da pendência a detalhar (1..N), quando quiser corrigir uma só.",
    )
    parser.add_argument("--json", action="store_true", help="saída em JSON.")
    argumentos = parser.parse_args()

    providers = carregar_providers()

    if argumentos.json:
        print(json.dumps(providers, indent=2, ensure_ascii=False))
        return 1 if any(provider.get("pendencias") for provider in providers) else 0

    if not argumentos.provider:
        resumo(providers)
        return 1 if any(provider.get("pendencias") for provider in providers) else 0

    por_slug: Dict[str, dict] = {provider["provider"]: provider for provider in providers}
    if argumentos.provider not in por_slug:
        raise SystemExit(
            f"provider desconhecido: {argumentos.provider}\n"
            "Disponíveis: " + ", ".join(por_slug)
        )
    return detalhar(por_slug[argumentos.provider], argumentos.pendencia)


if __name__ == "__main__":
    sys.exit(main())
