"""Referências do MD-1 para o Tópico 4 (perdas, rendimento, carga parcial).

As perdas de ferro, atrito/ventilação e suplementares são ASSUMIDAS pela
Apostila (150 W, 100 W e 0,5 % de Pconv). Potência nominal de saída: 8,5 kW.
Valores conferidos numericamente com o modelo deste projeto.
"""

from motorlab.machines.induction.losses import LossAssumptions

MD1_LOSSES = LossAssumptions(iron=150.0, friction_windage=100.0, stray_fraction=0.005)
MD1_RATED_OUTPUT_W = 8500.0

# Figura 4.1 e tabela da Seção 4.2 (ponto de saída de 8,5 kW)
MD1_FIG_4_1 = {
    "slip": 0.0288,
    "speed_rpm": 1748,
    "i_stator": 16.6,
    "p_in": 9464.0,
    "p_cu1": 415.0,
    "p_iron": 150.0,
    "p_rcl": 256.0,
    "p_fw": 100.0,
    "p_stray": 43.0,
    "p_out": 8500.0,
    "efficiency": 0.898,
    "torque_em": 47.2,
    "torque_shaft": 46.4,
}

# Tabela 4.1: (% da potência nominal, s, I1 [A], η [%], cos φ)
MD1_TABLE_4_1 = [
    (25, 0.0068, 7.94, 85.1, 0.472),
    (50, 0.0136, 10.13, 89.7, 0.699),
    (75, 0.0209, 13.13, 90.4, 0.805),
    (100, 0.0288, 16.63, 89.8, 0.855),
    (125, 0.0375, 20.56, 88.7, 0.877),
]
