#!/usr/bin/env python
"""Confere o escopo das mudanças da branch contra a branch de origem.

A skill betor-provider-fix só deve mexer em provider e spider. Este script lista o que
mudou desde a origem e separa:

- permitido: `betor/providers/`, `betor_scrapy/spiders/`, `tests/` (testes
  unitários do projeto) e o próprio `PROVIDERS.md`;
- desencorajado: qualquer outro caminho (extensions, services, settings, docs,
  skills, dependências...). Nesses casos a skill deve parar e perguntar ao
  usuário qual é o plano, em vez de implementar por conta própria.

Uso:
    poetry run python .agents/skills/betor-provider-fix/scripts/escopo.py
    poetry run python .agents/skills/betor-provider-fix/scripts/escopo.py --origem v2
    poetry run python .agents/skills/betor-provider-fix/scripts/escopo.py --json

Código de saída: 0 só mudou o que é permitido, 1 há mudança fora do escopo.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import List

_RAIZ = Path(__file__).resolve().parents[4]
os.chdir(_RAIZ)

PERMITIDOS = (
    "betor/providers/",
    "betor_scrapy/spiders/",
    "tests/",
    "PROVIDERS.md",
)


def referencia(origem: str) -> str:
    for candidata in (f"origin/{origem}", origem):
        resultado = subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", candidata],
            capture_output=True,
            text=True,
        )
        if resultado.returncode == 0:
            return candidata
    raise SystemExit(f"branch de origem não encontrada: {origem}")


def arquivos_alterados(origem: str) -> List[str]:
    base = referencia(origem)
    resultado = subprocess.run(
        ["git", "diff", "--name-only", f"{base}...HEAD"],
        capture_output=True,
        text=True,
        check=True,
    )
    return [linha for linha in resultado.stdout.splitlines() if linha.strip()]


def classificar(arquivos: List[str]) -> tuple[List[str], List[str]]:
    permitidos = [arq for arq in arquivos if arq.startswith(PERMITIDOS)]
    desencorajados = [arq for arq in arquivos if not arq.startswith(PERMITIDOS)]
    return permitidos, desencorajados


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--origem",
        default="main",
        help="branch de origem da comparação (default: main).",
    )
    parser.add_argument("--json", action="store_true", help="saída em JSON.")
    argumentos = parser.parse_args()

    base = referencia(argumentos.origem)
    permitidos, desencorajados = classificar(arquivos_alterados(argumentos.origem))

    if argumentos.json:
        print(
            json.dumps(
                {
                    "origem": base,
                    "permitidos": permitidos,
                    "desencorajados": desencorajados,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
    else:
        print(f"origem: {base}")
        print(f"\npermitido ({len(permitidos)}):")
        for arquivo in permitidos or ["-"]:
            print(f"  {arquivo}")
        print(f"\nfora do escopo ({len(desencorajados)}):")
        for arquivo in desencorajados or ["-"]:
            print(f"  {arquivo}")
        if desencorajados:
            print(
                "\nMudança fora de provider/spider: pare e pergunte ao usuário"
                " qual é o plano antes de implementar."
            )

    return 1 if desencorajados else 0


if __name__ == "__main__":
    sys.exit(main())
