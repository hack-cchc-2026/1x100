"""Barreras independientes de proveedor para evidencia y conformidad en terreno."""

from __future__ import annotations

from typing import Any


def normative_blockers(results: list[dict[str, Any]]) -> list[str]:
    """No convertir una medida dudosa o fuera de requisito en conformidad.

    Una medida en blanco no bloquea la atestación del inspector: la regla queda
    REQUIERE_REVISION ("Falta medir") en el informe para que el encargado decida.

    Una regla visual/documental revisada por el inspector puede permanecer como
    sugerencia en el informe; la atestación humana es independiente del examen.
    """
    blockers = []
    for rule in results:
        if rule.get("outcome") == "NO_APLICA":
            continue
        if rule.get("outcome") == "NO_CUMPLE":
            blockers.append(f"{rule['rule_id']}: medida fuera de requisito.")
        elif any(m.get("value") is not None and m.get("ok") is not True for m in rule.get("measures", [])):
            # Una medida escrita pero dudosa (p. ej. valor exacto sin tolerancia) sigue bloqueando.
            # Una medida en blanco no bloquea: la regla queda REQUIERE_REVISION para el encargado.
            blockers.append(f"{rule['rule_id']}: revisar la medición ingresada.")
    return blockers
