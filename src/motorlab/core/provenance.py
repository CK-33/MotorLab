"""Proveniência das grandezas (requisito A8 e Apostila, Seção 3.1).

Toda grandeza do modelo diz de onde vem:
    medida     lida direto de um instrumento (e levada à condição de referência
               só por uma regra exata);
    inferida   obtida de medidas por meio de um modelo e de hipóteses;
    assumida   escolhida por regra empírica ou valor padrão, sem medida;
    calculada  resultado de fórmulas aplicadas a outras grandezas.

Um ensaio só vale na condição em que foi feito (Apostila, regra 2 da Seção 3.1).
Por isso cada ensaio traz um ProcedureRecord (método, norma, edição, temperatura
de referência e frequência), e a tensão fica nos próprios dados do ensaio.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Origin(Enum):
    MEASURED = "medida"
    INFERRED = "inferida"
    ASSUMED = "assumida"
    CALCULATED = "calculada"


@dataclass(frozen=True)
class ProcedureRecord:
    """Condições do ensaio. Todos os campos são obrigatórios, de propósito.

    Se um dado for desconhecido, escreva isso explicitamente (por exemplo,
    edition="não informada"): omitir em silêncio não é permitido.
    """

    method: str  # método do ensaio (como descrito na norma adotada)
    standard: str  # norma (por exemplo, IEEE Std 112, IEC 60034-2-1)
    edition: str  # edição da norma
    reference_temperature_c: float  # temperatura de referência, °C
    frequency: float  # frequência de ensaio, Hz

    def __post_init__(self) -> None:
        for name in ("method", "standard", "edition"):
            if not str(getattr(self, name)).strip():
                raise ValueError(f"{name} é obrigatório (escreva 'não informada' se desconhecido)")
        if self.frequency <= 0:
            raise ValueError("a frequência de ensaio deve ser positiva")


@dataclass(frozen=True)
class Quantity:
    """Valor com unidade, origem, fonte (método ou regra) e condições."""

    value: float
    unit: str
    origin: Origin
    source: str
    conditions: dict = field(default_factory=dict)

    def row(self, name: str) -> tuple:
        """(nome, valor, unidade, origem, fonte): uma linha para exibir na interface."""
        return (name, self.value, self.unit, self.origin.value, self.source)
