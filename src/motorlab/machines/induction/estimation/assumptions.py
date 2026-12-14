"""Regras empíricas e valores ASSUMIDOS para estimar parâmetros (módulo 7).

Nada daqui é medida. Cada função devolve um valor que o software deve rotular
como 'assumida', junto com a fonte. As tabelas foram trazidas pelo usuário e
conferem com o que o autor conhece, mas devem ser conferidas na edição da norma
ou do livro que o usuário adota.
"""

from __future__ import annotations

import math

# Fração X1/(X1 + X'2) por classe de projeto, segundo o Chapman (conferir na sua
# edição; o número da tabela e das equações não foi verificado).
X1_FRACTION_BY_CLASS = {
    "rotor bobinado": 0.5,
    "A": 0.5,
    "B": 0.4,
    "C": 0.3,
    "D": 0.5,
}
X1_FRACTION_SOURCE = "regra empírica por classe de projeto (Chapman; conferir na edição adotada)"


def x1_fraction_for_class(design_class: str) -> float:
    """Fração X1/(X1+X'2) para a classe NEMA (A, B, C, D) ou 'rotor bobinado'.

    A categoria N da IEC equivale aproximadamente à classe B da NEMA; confirme.
    """
    key = design_class.strip()
    key = key.upper() if key.upper() in "ABCD" and len(key) == 1 else key.lower()
    if key not in X1_FRACTION_BY_CLASS:
        raise ValueError(
            f"classe desconhecida: {design_class!r}; use A, B, C, D ou 'rotor bobinado'"
        )
    return X1_FRACTION_BY_CLASS[key]


def stray_loss_ieee112_assumed(rated_power_w: float) -> float:
    """Perda suplementar ATRIBUÍDA pela IEEE Std 112 (valores assumidos), em W.

    Percentual da potência nominal de SAÍDA, por faixa: até 90 kW, 1,8 %; de 91 a
    375 kW, 1,5 %; de 376 a 1850 kW, 1,2 %; acima, 0,9 %. Confira na edição vigente.
    """
    kw = rated_power_w / 1e3
    if kw <= 90.0:
        pct = 0.018
    elif kw <= 375.0:
        pct = 0.015
    elif kw <= 1850.0:
        pct = 0.012
    else:
        pct = 0.009
    return pct * rated_power_w


def stray_loss_iec_assigned(rated_power_w: float, input_power_w: float) -> float:
    """Perda suplementar ATRIBUÍDA pela IEC 60034-2-1, em W.

    Percentual da potência de ENTRADA: 2,5 % até 1 kW; de 1 a 10 000 kW,
    0,025 − 0,005·log10(Pn/1 kW); 0,5 % a partir de 10 000 kW. Confira na edição vigente.
    """
    kw = rated_power_w / 1e3
    if kw <= 1.0:
        frac = 0.025
    elif kw < 10000.0:
        frac = 0.025 - 0.005 * math.log10(kw)
    else:
        frac = 0.005
    return frac * input_power_w
