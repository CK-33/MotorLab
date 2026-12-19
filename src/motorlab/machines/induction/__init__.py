"""Subpacote de modelagem de máquinas de indução trifásicas (MotorLab v2 — M10).

Exporta a abstração de rotor via admitância ``Y_r(s)``, o equivalente de Thévenin,
o solver de circuito equivalente em regime permanente e o analisador de extremos
da curva conjugado-velocidade.
"""

from .circuit import (
    InductionCircuitParams,
    OperatingPoint,
    solve_equivalent_circuit_v1,
    solve_operating_point,
    solve_sweep,
    verify_power_balance,
)
from .rotor import DoubleCage, RotorModel, SingleCage
from .thevenin import TheveninEquivalent, compute_thevenin
from .torque_speed import (
    TorqueExtremum,
    breakdown_torque,
    build_hybrid_slip_grid,
    find_stationary_extrema,
    quotient_rule_derivative_numerator,
    starting_torque,
    torque_speed_curve,
)

__all__ = [
    "DoubleCage",
    "InductionCircuitParams",
    "OperatingPoint",
    "RotorModel",
    "SingleCage",
    "TheveninEquivalent",
    "TorqueExtremum",
    "breakdown_torque",
    "build_hybrid_slip_grid",
    "compute_thevenin",
    "find_stationary_extrema",
    "quotient_rule_derivative_numerator",
    "solve_equivalent_circuit_v1",
    "solve_operating_point",
    "solve_sweep",
    "starting_torque",
    "torque_speed_curve",
    "verify_power_balance",
]
