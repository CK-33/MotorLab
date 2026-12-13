"""Lógica da interface, separada do Streamlit para poder ser testada.

Nada aqui desenha tela: só converte o que o usuário digitou em objetos do
MotorLab (carga, método de partida, parâmetros com origem) e prepara tabelas.
"""

from __future__ import annotations

import math

from motorlab.core.loads import (
    ConstantPower,
    ConstantTorque,
    QuadraticTorque,
    StaticHeadPump,
)
from motorlab.core.provenance import Origin, Quantity
from motorlab.core.units import rpm_to_rad_s
from motorlab.machines.induction.circuit import solve_point
from motorlab.machines.induction.params import CircuitParameters, InductionMotor, Supply
from motorlab.machines.induction.starting import (
    StartingMethod,
    direct_on_line,
    soft_starter,
    star_delta,
    starting_summary,
)
from motorlab.machines.induction.thevenin import max_torque, thevenin_equivalent

# Valores do motor didático MD-1 (Apostila, Seção 2.5): hipotéticos, não são de fabricante.
MD1_DEFAULTS = {"r1": 0.50, "x1": 1.00, "xm": 30.0, "r2": 0.40, "x2": 1.20}
PARAMETER_LABELS = {
    "r1": "R1 (resistência do estator)",
    "x1": "X1 (dispersão do estator)",
    "xm": "Xm (magnetização)",
    "r2": "R'2 (resistência do rotor, referida)",
    "x2": "X'2 (dispersão do rotor, referida)",
}
ORIGIN_CHOICES = {
    "assumida": Origin.ASSUMED,
    "inferida": Origin.INFERRED,
    "medida": Origin.MEASURED,
}

LOAD_KINDS = (
    "Sem carga definida",
    "Torque constante",
    "Quadrática (ventilador, bomba)",
    "Bomba com altura estática",
    "Potência constante",
)
START_KINDS = ("Direta", "Estrela–triângulo", "Soft-starter")


def manual_quantities(values: dict, origins: dict) -> dict:
    """Parâmetros digitados, cada um com a origem DECLARADA pelo usuário (A8)."""
    quantities = {}
    for name in PARAMETER_LABELS:
        if origins[name] not in ORIGIN_CHOICES:
            raise ValueError(f"origem inválida para {name}: {origins[name]!r}")
        quantities[name] = Quantity(
            float(values[name]),
            "Ω",
            ORIGIN_CHOICES[origins[name]],
            "informada pelo usuário",
            {},
        )
    return quantities


def circuit_parameters(quantities: dict) -> CircuitParameters:
    return CircuitParameters(**{name: q.value for name, q in quantities.items()})


def parameter_table(quantities: dict) -> list[dict]:
    """Linhas para exibir os parâmetros com origem e fonte."""
    rows = []
    for name, q in quantities.items():
        rows.append(
            {
                "Parâmetro": PARAMETER_LABELS.get(name, name),
                "Valor": round(q.value, 4),
                "Unidade": q.unit,
                "Origem": q.origin.value,
                "Fonte": q.source,
            }
        )
    return rows


def build_load(kind: str, **kw):
    """Constrói a carga escolhida. Devolve None se não houver carga definida."""
    if kind == LOAD_KINDS[0]:
        return None
    if kind == LOAD_KINDS[1]:
        return ConstantTorque(kw["torque"])
    if kind == LOAD_KINDS[2]:
        return QuadraticTorque(kw["torque"], rpm_to_rad_s(kw["speed_rpm"]))
    if kind == LOAD_KINDS[3]:
        return StaticHeadPump(kw["torque_static"], kw["torque"], rpm_to_rad_s(kw["speed_rpm"]))
    if kind == LOAD_KINDS[4]:
        return ConstantPower(kw["power"], rpm_to_rad_s(kw["speed_min_rpm"]))
    raise ValueError(f"tipo de carga desconhecido: {kind!r}")


def build_start_method(kind: str, **kw) -> StartingMethod:
    if kind == START_KINDS[0]:
        return direct_on_line()
    if kind == START_KINDS[1]:
        return star_delta(switch_speed_rpm=kw.get("switch_rpm"))
    if kind == START_KINDS[2]:
        return soft_starter(kw["k"], kw.get("ramp_time", 0.0))
    raise ValueError(f"método de partida desconhecido: {kind!r}")


def thevenin_summary(motor: InductionMotor, supply: Supply) -> dict:
    """Números do equivalente de Thévenin e da partida (Seção 2.4)."""
    v_th, z_th = thevenin_equivalent(motor, supply)
    s_max, t_max = max_torque(motor, supply)
    start = solve_point(motor, supply, 1.0)
    return {
        "|VTh| (V)": abs(v_th),
        "RTh (Ω)": z_th.real,
        "XTh (Ω)": z_th.imag,
        "s_max": s_max,
        "n em s_max (rpm)": (1.0 - s_max) * motor.sync_speed_rpm(supply),
        "T_max (N·m)": t_max,
        "Torque de partida (N·m)": float(start.torque),
        "Corrente de partida (A)": float(start.i1_abs),
    }


def comparison_table(motor: InductionMotor, supply: Supply, soft_k: float) -> list[dict]:
    """Corrente e torque na partida para cada método (modelo da Tabela 6.1)."""
    methods = [direct_on_line(), star_delta(), soft_starter(0.8), soft_starter(0.7)]
    if all(abs(soft_k - m.voltage_factor) > 1e-9 for m in methods[2:]):
        methods.append(soft_starter(soft_k))
    rows = []
    for m in methods:
        s = starting_summary(motor, supply, m)
        rows.append(
            {
                "Método": m.name,
                "Corrente de linha (A)": round(s.line_current, 1),
                "Torque (N·m)": round(s.torque, 1),
                "Corrente (rel. à direta)": round(s.current_ratio, 3),
                "Torque (rel. à direta)": round(s.torque_ratio, 3),
            }
        )
    return rows


def fmt(x: float, digits: int = 1, suffix: str = "") -> str:
    """Formata com vírgula decimal; NaN vira traço (grandeza indefinida)."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "—"
    return f"{x:.{digits}f}".replace(".", ",") + suffix
