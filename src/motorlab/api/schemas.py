"""Esquemas Pydantic v2 para a API REST do MotorLab v3.2."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class CircuitParamsIn(BaseModel):
    r1: float = Field(gt=0, default=0.50, description="R1 do estator (ohm)")
    x1: float = Field(ge=0, default=1.00, description="X1 de dispersao (ohm)")
    xm: float = Field(gt=0, default=30.0, description="Xm de magnetizacao (ohm)")
    r2: float = Field(gt=0, default=0.40, description="R'2 do rotor (ohm)")
    x2: float = Field(ge=0, default=1.20, description="X'2 do rotor (ohm)")


class FeederIn(BaseModel):
    r_grid_ohm: float = Field(ge=0, default=0.05)
    x_grid_ohm: float = Field(ge=0, default=0.25)
    r_xfmr_ohm: float = Field(ge=0, default=0.08)
    x_xfmr_ohm: float = Field(ge=0, default=0.35)
    r_cable_ohm: float = Field(ge=0, default=0.04)
    x_cable_ohm: float = Field(ge=0, default=0.06)


class LoadIn(BaseModel):
    kind: Literal["constant", "quadratic"] = "quadratic"
    torque_nm: float = Field(ge=0, default=40.0)
    speed_rpm: float = Field(gt=0, default=1750.0)
    base_fraction: float = Field(ge=0, le=1.0, default=0.0)


class SimulateMotorRequest(BaseModel):
    poles: int = Field(ge=2, default=4)
    v_line: float = Field(gt=0, default=380.0)
    frequency: float = Field(gt=0, default=60.0)
    params: CircuitParamsIn = Field(default_factory=CircuitParamsIn)
    soft_k: float = Field(gt=0, le=1.0, default=0.70)
    n_points: int = Field(ge=20, le=400, default=120)
    rated_torque_nm: float | None = Field(default=40.0, ge=0)


class CatalogEstimateRequest(BaseModel):
    poles: int = Field(ge=2, default=4)
    frequency: float = Field(gt=0, default=60.0)
    v_line: float = Field(gt=0, default=380.0)
    rated_kw: float = Field(gt=0, default=7.5)
    rated_rpm: float = Field(gt=0, default=1750.0)
    rated_current: float = Field(gt=0, default=15.0)
    no_load_current: float = Field(gt=0, default=6.72)
    ip_in: float = Field(gt=0, default=7.3)
    cp_cn: float = Field(gt=0, default=2.8)
    eff_100_pct: float = Field(gt=0, le=100.0, default=91.0)
    pf_100: float | None = Field(default=0.77, ge=0, le=1.0)
    cmax_cn: float | None = Field(default=3.3, ge=0)
    eff_75_pct: float | None = Field(default=89.5, ge=0, le=100.0)
    eff_50_pct: float | None = Field(default=89.0, ge=0, le=100.0)
    pf_75: float | None = Field(default=0.70, ge=0, le=1.0)
    pf_50: float | None = Field(default=0.58, ge=0, le=1.0)
    design_class: str = "B"
    stray_method: str = "iec"
    stray_fraction_pct: float = Field(default=0.5, ge=0, le=10.0)
    iron_share: float = Field(default=0.60, ge=0, le=1.0)
    r1_measured: float | None = Field(default=None, ge=0)
    use_refine: bool = True


class ThermalResistanceRequest(BaseModel):
    v_line: float = Field(gt=0, default=380.0)
    frequency: float = Field(gt=0, default=60.0)
    poles: int = Field(ge=2, default=4)
    params: CircuitParamsIn = Field(default_factory=CircuitParamsIn)
    j_total_kgm2: float = Field(gt=0, default=0.18)
    p_rot_w: float = Field(ge=0, default=150.0)
    feeder: FeederIn = Field(default_factory=FeederIn)
    load: LoadIn = Field(default_factory=LoadIn)
    t_ref_c: float = 25.0
    t_cold_c: float = 25.0
    t_hot_c: float = 115.0
    stator_material: Literal["copper", "aluminum"] = "copper"
    rotor_material: Literal["copper", "aluminum"] = "aluminum"


class StartingCompareRequest(BaseModel):
    v_line: float = Field(gt=0, default=380.0)
    frequency: float = Field(gt=0, default=60.0)
    poles: int = Field(ge=2, default=4)
    params: CircuitParamsIn = Field(default_factory=CircuitParamsIn)
    j_total_kgm2: float = Field(gt=0, default=0.25)
    p_rot_w: float = Field(ge=0, default=150.0)
    feeder: FeederIn = Field(default_factory=FeederIn)
    load: LoadIn = Field(default_factory=LoadIn)
    star_delta_switch_ratio: float = Field(gt=0.1, le=0.98, default=0.80)
    autotrafo_tap: float = Field(gt=0.2, le=0.95, default=0.65)
    soft_current_limit_a: float = Field(gt=0, default=45.0)
    target_speed_ratio: float = Field(gt=0.5, le=0.99, default=0.95)
    t_max_s: float = Field(gt=0.5, le=60.0, default=12.0)
    n_points: int = Field(ge=40, le=300, default=120)


class ThermalLimitsIn(BaseModel):
    rated_current_a: float = Field(gt=0, default=15.0)
    locked_rotor_current_a: float = Field(gt=0, default=75.0)
    t_locked_cold_s: float = Field(gt=0, default=1.0)
    t_locked_hot_s: float = Field(gt=0, default=0.7)
    rotor_thermal_capacity_j: float = Field(gt=0, default=8000.0)


class ThermalEnvelopeRequest(BaseModel):
    starting: StartingCompareRequest = Field(default_factory=StartingCompareRequest)
    limits: ThermalLimitsIn = Field(default_factory=ThermalLimitsIn)
    export_points: int = Field(ge=10, le=120, default=40)


class DQTransientRequest(BaseModel):
    mode: Literal["dol", "star_delta"] = "dol"
    v_line_rms_v: float = Field(gt=0, default=380.0)
    freq_hz: float = Field(gt=0, default=60.0)
    poles: int = Field(ge=2, default=4)
    params: CircuitParamsIn = Field(default_factory=CircuitParamsIn)
    j_total_kgm2: float = Field(gt=0, default=0.18)
    p_rot_w: float = Field(ge=0, default=150.0)
    load: LoadIn = Field(default_factory=LoadIn)
    t_end_s: float = Field(gt=0.05, le=5.0, default=0.45)
    switch_time_s: float = Field(gt=0.02, le=4.0, default=0.20)
    dead_time_s: float = Field(ge=0.0, le=0.5, default=0.05)
    max_step_s: float = Field(gt=1e-5, le=2e-3, default=5e-4)


class VFDriveRequest(BaseModel):
    v_rated_line_v: float = Field(gt=0, default=380.0)
    f_rated_hz: float = Field(gt=0, default=60.0)
    poles: int = Field(ge=2, default=4)
    params: CircuitParamsIn = Field(default_factory=CircuitParamsIn)
    v_boost_pct: float = Field(ge=0, le=20.0, default=5.0)
    f_min_hz: float = Field(gt=0, default=5.0)
    f_max_hz: float = Field(gt=0, default=120.0)
    slip_freq_hz: float = Field(gt=0, default=2.0)
    n_freqs: int = Field(ge=6, le=60, default=24)


class SaturationRequest(BaseModel):
    freq_hz: float = Field(gt=0, default=60.0)
    poles: int = Field(ge=2, default=4)
    params: CircuitParamsIn = Field(default_factory=CircuitParamsIn)
    i_sat_a: float = Field(gt=0, default=7.0)
    exponent: float = Field(gt=0.1, le=6.0, default=2.0)
    v_min_v: float = Field(gt=0, default=200.0)
    v_max_v: float = Field(gt=0, default=460.0)
    n_voltages: int = Field(ge=5, le=30, default=14)
    operating_v_line_v: float = Field(gt=0, default=380.0)
    operating_slip: float = Field(gt=1e-4, le=1.0, default=0.03)


class EngCalcContractRequest(BaseModel):
    motor_id: str = "WEG-W22-11407291"
    motor_source: str = "catalog+estimated"
    starting: StartingCompareRequest = Field(default_factory=StartingCompareRequest)
    limits: ThermalLimitsIn = Field(default_factory=ThermalLimitsIn)
    export_points: int = Field(ge=10, le=120, default=40)
