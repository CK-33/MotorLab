"""Camada de integracao desacoplada para consumidores externos (EngCalc v1)."""

from motorlab.integration.engcalc_contract import (
    CONTRACT_SCHEMA_VERSION,
    EngCalcHandoffDTO,
    ProvenancedQuantity,
    StartingScenarioDTO,
    build_engcalc_handoff_dto,
)

__all__ = [
    "CONTRACT_SCHEMA_VERSION",
    "EngCalcHandoffDTO",
    "ProvenancedQuantity",
    "StartingScenarioDTO",
    "build_engcalc_handoff_dto",
]
