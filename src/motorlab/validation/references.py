"""Dados de referência para validação.

MD-1: motor didático HIPOTÉTICO da Apostila (Seção 2.5). Não é produto de
nenhum fabricante. Os valores esperados vêm da Apostila e foram conferidos
numericamente com o modelo. Tolerância sugerida: 0,5 % relativo, por causa do
arredondamento dos números impressos.
"""

from __future__ import annotations

from motorlab.machines.induction.params import (
    CircuitParameters,
    InductionMotor,
    Supply,
)

MD1_PARAMS = CircuitParameters(r1=0.50, x1=1.00, xm=30.0, r2=0.40, x2=1.20)
MD1 = InductionMotor(MD1_PARAMS, poles=4)
MD1_SUPPLY = Supply(v_line=380.0, frequency=60.0)

# Seção 2.5 e Tabela 3.1 do texto.
MD1_THEVENIN = {
    "v_phase": 219.39,  # V
    "v_th_abs": 212.29,  # V
    "r_th": 0.468,  # ohm
    "x_th": 0.975,  # ohm
    "s_max": 0.180,
    "t_max": 133.2,  # N·m
    "t_start": 52.3,  # N·m
    "i_start": 94.3,  # A
}

# Tabela 2.1: (s, n_rpm, I1 [A], cos φ, Pent [kW], Pag [kW], Pconv [kW], τ [N·m])
MD1_TABLE_2_1 = [
    (0.010, 1782, 8.86, 0.585, 3.41, 3.29, 3.26, 17.5),
    (0.020, 1764, 12.74, 0.790, 6.63, 6.38, 6.25, 33.9),
    (0.030, 1746, 17.18, 0.856, 9.68, 9.23, 8.96, 49.0),
    (0.050, 1710, 26.07, 0.884, 15.17, 14.15, 13.44, 75.1),
    (0.100, 1620, 44.79, 0.845, 24.91, 21.90, 19.71, 116.2),
    (0.200, 1440, 67.25, 0.718, 31.77, 24.98, 19.99, 132.5),
]
