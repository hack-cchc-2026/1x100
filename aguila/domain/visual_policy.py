"""Barreras independientes de proveedor para evidencia y conformidad en terreno."""

from __future__ import annotations

from typing import Any


def normative_blockers(results: list[dict[str, Any]]) -> list[str]:
    """No convertir una medida ausente, dudosa o contradictoria en conformidad.

    Una regla visual/documental revisada por el inspector puede permanecer como
    sugerencia en el informe; la atestación humana es independiente del examen.
    """
    blockers = []
    for rule in results:
        if rule.get("outcome") == "NO_APLICA":
            continue
        if rule.get("outcome") == "NO_CUMPLE":
            blockers.append(f"{rule['rule_id']}: medida fuera de requisito.")
        elif any(m.get("ok") is not True for m in rule.get("measures", [])):
            blockers.append(f"{rule['rule_id']}: falta completar o revisar mediciones.")
    return blockers
