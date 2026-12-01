#!/usr/bin/env python3
"""Rastreabilidade das regras de negócio (RN-xxx).

Lê os IDs de docs/regras-de-negocio.md e confere onde cada um aparece.

    python3 scripts/rastreabilidade_rn.py            # plano: toda RN está em alguma etapa?
    python3 scripts/rastreabilidade_rn.py --codigo   # código: quais RN já têm teste e implementação?

No modo plano, sai com código 1 se alguma RN não estiver em nenhum arquivo de
docs/plano/etapa-*.md. No modo código, só informa (o código cresce etapa a etapa).
"""

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ESPEC = RAIZ / "docs" / "regras-de-negocio.md"
PLANO = RAIZ / "docs" / "plano"
FONTES = RAIZ / "backend" / "src"
TESTES = RAIZ / "backend" / "tests"

DEFINICAO = re.compile(r"^\*\*(RN-\d{3})\b", re.MULTILINE)
MENCAO = re.compile(r"\bRN-(\d{3})\b")
TESTE = re.compile(r"\btest_rn(\d{3})_")


def regras_da_especificacao() -> list[str]:
    return DEFINICAO.findall(ESPEC.read_text(encoding="utf-8"))


def mencoes(arquivos: list[Path], padrao: re.Pattern[str]) -> dict[str, set[str]]:
    onde: dict[str, set[str]] = defaultdict(set)
    for arquivo in arquivos:
        for numero in padrao.findall(arquivo.read_text(encoding="utf-8")):
            onde[f"RN-{numero}"].add(arquivo.relative_to(RAIZ).as_posix())
    return onde


def modo_plano(regras: list[str]) -> int:
    etapas = sorted(PLANO.glob("etapa-*.md"))
    if not etapas:
        print("Nenhum arquivo docs/plano/etapa-*.md encontrado. Rode /planejar.")
        return 1
    onde = mencoes(etapas, MENCAO)
    faltando = [rn for rn in regras if rn not in onde]
    desconhecidas = sorted(set(onde) - set(regras))
    print(f"{len(regras) - len(faltando)} de {len(regras)} regras aparecem no plano.")
    if faltando:
        print("Regras sem etapa:", ", ".join(faltando))
    if desconhecidas:
        print("IDs citados no plano que não existem na especificação:", ", ".join(desconhecidas))
    return 1 if faltando or desconhecidas else 0


def modo_codigo(regras: list[str]) -> int:
    implementadas = mencoes(sorted(FONTES.rglob("*.py")), MENCAO) if FONTES.exists() else {}
    testadas = mencoes(sorted(TESTES.rglob("test_*.py")), TESTE) if TESTES.exists() else {}
    print("| RN | Teste | Implementação |")
    print("| --- | --- | --- |")
    for rn in regras:
        teste = "sim" if rn in testadas else "-"
        impl = "sim" if rn in implementadas else "-"
        print(f"| {rn} | {teste} | {impl} |")
    total = sum(1 for rn in regras if rn in testadas and rn in implementadas)
    print(f"\n{total} de {len(regras)} regras com teste e implementação.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--codigo", action="store_true", help="relatório de cobertura no código")
    args = parser.parse_args()
    regras = regras_da_especificacao()
    if not regras:
        print(f"Nenhuma regra encontrada em {ESPEC}", file=sys.stderr)
        return 1
    return modo_codigo(regras) if args.codigo else modo_plano(regras)


if __name__ == "__main__":
    sys.exit(main())
