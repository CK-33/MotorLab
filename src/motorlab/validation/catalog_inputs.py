"""Entradas de estimação prontas: MD-1 sintético e motores WEG de referência.

Usadas pelos testes do estimador e do refino. O MD-1 gera dados de catálogo a partir
de um modelo e de perdas CONHECIDOS, para testar o estimador em ida e volta.
"""

from __future__ import annotations

from motorlab.core.units import rpm_to_rad_s
from motorlab.machines.induction.circuit import solve_point
from motorlab.machines.induction.estimation.from_catalog import (
    CatalogInput,
    EstimationOptions,
)
from motorlab.machines.induction.losses import balance_at_output
from motorlab.machines.induction.thevenin import max_torque
from motorlab.validation.references import MD1, MD1_SUPPLY
from motorlab.validation.references_md1_losses import MD1_LOSSES, MD1_RATED_OUTPUT_W

MD1_TRUE = {"r1": 0.5, "x1": 1.0, "xm": 30.0, "r2": 0.4, "x2": 1.2}
MD1_X1_FRACTION = 1.0 / 2.2


def md1_catalog() -> CatalogInput:
    """Dados de catálogo que o MD-1 produziria (modelo e perdas conhecidos)."""
    p = MD1_RATED_OUTPUT_W
    nom = balance_at_output(MD1, MD1_SUPPLY, MD1_LOSSES, p)
    no_load = balance_at_output(MD1, MD1_SUPPLY, MD1_LOSSES, 0.0)
    start = solve_point(MD1, MD1_SUPPLY, 1.0)
    t_n = p / rpm_to_rad_s(nom.speed_rpm)
    b75 = balance_at_output(MD1, MD1_SUPPLY, MD1_LOSSES, 0.75 * p)
    b50 = balance_at_output(MD1, MD1_SUPPLY, MD1_LOSSES, 0.50 * p)
    return CatalogInput(
        poles=4,
        frequency=60.0,
        v_line=380.0,
        rated_power=p,
        rated_speed_rpm=nom.speed_rpm,
        rated_current=nom.line_current_abs,
        efficiency_100=nom.efficiency,
        no_load_current=no_load.line_current_abs,
        start_current=float(start.i1_abs),
        start_torque_ratio=float(start.torque) / t_n,
        start_power_factor=float(start.power_factor),
        max_torque_ratio=max_torque(MD1, MD1_SUPPLY)[1] / t_n,
        power_factor_100=nom.power_factor,
        efficiency_partial={75: b75.efficiency, 50: b50.efficiency},
        power_factor_partial={75: b75.power_factor, 50: b50.power_factor},
    )


def md1_options(**kw) -> EstimationOptions:
    return EstimationOptions(
        x1_fraction=MD1_X1_FRACTION, stray_method="fracao", stray_fraction=0.005, **kw
    )


def weg_catalog(ref, start_pf=None) -> CatalogInput:
    """Converte um CatalogMotor de validação na entrada do estimador (revisão principal)."""
    return CatalogInput(
        poles=ref.poles,
        frequency=ref.frequency_hz,
        v_line=ref.voltage_v,
        rated_power=ref.rated_power_w,
        rated_speed_rpm=ref.rated_speed_rpm,
        rated_current=ref.rated_current_a.high,
        efficiency_100=ref.efficiency[100].low,
        no_load_current=ref.no_load_current_a,
        start_current=ref.start_current_a,
        start_torque_ratio=ref.start_torque_ratio.high,
        start_power_factor=start_pf,
        max_torque_ratio=ref.max_torque_ratio.high,
        power_factor_100=ref.power_factor[100].low,
        efficiency_partial={75: ref.efficiency[75].low, 50: ref.efficiency[50].low},
        power_factor_partial={
            75: ref.power_factor[75].low,
            50: ref.power_factor[50].low,
        },
    )
