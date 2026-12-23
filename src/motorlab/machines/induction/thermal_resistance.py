"""Acoplamento termico de resistencias R(T) para ensaios e partidas (M23).

Implementa a correcao normativa IEEE Std 112 / IEC 60034-1 para cobre e
aluminio, permitindo separar resistencias a frio (20/25 C) e a quente
(classes B/F/H) e gerar especificacoes dinamicas M19 em temperatura real.
"""

from __future__ import annotations

from dataclasses import dataclass

from motorlab.dynamics.electromechanical import (
    DynamicStartResult,
    FeederImpedance,
    LoadTorqueFn,
    MotorDynamicSpec,
    simulate_electromechanical_start,
)
from motorlab.machines.induction.rotor import SingleCage

T_K_COPPER_C: float = 234.5
T_K_ALUMINUM_C: float = 225.0

INSULATION_REF_TEMP_C: dict[str, float] = {
    "A": 75.0,
    "B": 95.0,
    "F": 115.0,
    "H": 130.0,
}


def material_constant_c(material: str) -> float:
    """Retorna constante termica T_k (C) do material condutor."""
    key = material.strip().lower()
    if key == "copper":
        return T_K_COPPER_C
    if key == "aluminum":
        return T_K_ALUMINUM_C
    raise ValueError("material deve ser 'copper' ou 'aluminum'.")


def scale_resistance(
    r_ref_ohm: float,
    t_ref_c: float,
    t_target_c: float,
    *,
    material: str = "copper",
) -> float:
    """Corrige resistencia ohmica de ``t_ref_c`` para ``t_target_c`` (C)."""
    if r_ref_ohm <= 0.0:
        raise ValueError("r_ref_ohm deve ser > 0.")
    t_k = material_constant_c(material)
    if t_ref_c <= -t_k or t_target_c <= -t_k:
        raise ValueError("Temperatura fora do dominio fisico do material.")
    return r_ref_ohm * (t_k + t_target_c) / (t_k + t_ref_c)


def reference_temp_for_class(insulation_class: str) -> float:
    """Retorna temperatura de referencia (C) para a classe de isolacao."""
    key = insulation_class.strip().upper()
    if key not in INSULATION_REF_TEMP_C:
        raise ValueError(f"Classe desconhecida: {insulation_class!r}.")
    return INSULATION_REF_TEMP_C[key]


@dataclass(frozen=True)
class ThermalResistancePair:
    """Resistencias do estator e rotor corrigidas para temperatura alvo."""

    t_ref_c: float
    t_stator_c: float
    t_rotor_c: float
    stator_material: str
    rotor_material: str
    r1_ohm: float
    r2_ohm: float
    r1_factor: float
    r2_factor: float


def adjust_stator_rotor_resistances(
    r1_ref_ohm: float,
    r2_ref_ohm: float,
    *,
    t_ref_c: float = 25.0,
    t_stator_c: float = 115.0,
    t_rotor_c: float = 115.0,
    stator_material: str = "copper",
    rotor_material: str = "aluminum",
) -> ThermalResistancePair:
    """Aplica correcao R(T) independente para estator e rotor."""
    r1_new = scale_resistance(r1_ref_ohm, t_ref_c, t_stator_c, material=stator_material)
    r2_new = scale_resistance(r2_ref_ohm, t_ref_c, t_rotor_c, material=rotor_material)
    return ThermalResistancePair(
        t_ref_c=t_ref_c,
        t_stator_c=t_stator_c,
        t_rotor_c=t_rotor_c,
        stator_material=stator_material,
        rotor_material=rotor_material,
        r1_ohm=r1_new,
        r2_ohm=r2_new,
        r1_factor=r1_new / r1_ref_ohm,
        r2_factor=r2_new / r2_ref_ohm,
    )


def build_dynamic_spec_at_temperature(
    base_spec: MotorDynamicSpec,
    *,
    r2_ref_ohm: float,
    x2_ohm: float,
    t_ref_c: float = 25.0,
    t_stator_c: float = 115.0,
    t_rotor_c: float = 115.0,
    stator_material: str = "copper",
    rotor_material: str = "aluminum",
) -> MotorDynamicSpec:
    """Gera MotorDynamicSpec (M19) com R1(Ts) e R2(Tr) ajustadas."""
    adj = adjust_stator_rotor_resistances(
        base_spec.r1_ohm,
        r2_ref_ohm,
        t_ref_c=t_ref_c,
        t_stator_c=t_stator_c,
        t_rotor_c=t_rotor_c,
        stator_material=stator_material,
        rotor_material=rotor_material,
    )
    return MotorDynamicSpec(
        v_line_source_v=base_spec.v_line_source_v,
        freq_hz=base_spec.freq_hz,
        poles=base_spec.poles,
        r1_ohm=adj.r1_ohm,
        x1_ohm=base_spec.x1_ohm,
        xm_ohm=base_spec.xm_ohm,
        rotor=SingleCage(r2_ohm=adj.r2_ohm, x2_ohm=x2_ohm),
        j_total_kgm2=base_spec.j_total_kgm2,
        p_rot_w=base_spec.p_rot_w,
    )


@dataclass(frozen=True)
class ColdHotComparison:
    """Comparativo entre partida a frio e partida a quente (M19 + R(T))."""

    t_cold_c: float
    t_hot_c: float
    cold_result: DynamicStartResult
    hot_result: DynamicStartResult
    r1_hot_factor: float
    r2_hot_factor: float
    delta_start_time_pct: float | None
    delta_peak_current_pct: float
    delta_i2t_pct: float
    delta_rotor_energy_pct: float


def compare_cold_vs_hot_start(
    base_spec: MotorDynamicSpec,
    load_torque_fn: LoadTorqueFn,
    *,
    r2_ref_ohm: float,
    x2_ohm: float,
    feeder: FeederImpedance | None = None,
    t_ref_c: float = 25.0,
    t_cold_c: float = 25.0,
    t_hot_c: float = 115.0,
    stator_material: str = "copper",
    rotor_material: str = "aluminum",
) -> ColdHotComparison:
    """Simula e compara partida a frio e a quente sobre o mesmo alimentador."""
    spec_cold = build_dynamic_spec_at_temperature(
        base_spec,
        r2_ref_ohm=r2_ref_ohm,
        x2_ohm=x2_ohm,
        t_ref_c=t_ref_c,
        t_stator_c=t_cold_c,
        t_rotor_c=t_cold_c,
        stator_material=stator_material,
        rotor_material=rotor_material,
    )
    spec_hot = build_dynamic_spec_at_temperature(
        base_spec,
        r2_ref_ohm=r2_ref_ohm,
        x2_ohm=x2_ohm,
        t_ref_c=t_ref_c,
        t_stator_c=t_hot_c,
        t_rotor_c=t_hot_c,
        stator_material=stator_material,
        rotor_material=rotor_material,
    )
    res_cold = simulate_electromechanical_start(spec_cold, load_torque_fn, feeder=feeder)
    res_hot = simulate_electromechanical_start(spec_hot, load_torque_fn, feeder=feeder)

    adj_hot = adjust_stator_rotor_resistances(
        base_spec.r1_ohm,
        r2_ref_ohm,
        t_ref_c=t_cold_c,
        t_stator_c=t_hot_c,
        t_rotor_c=t_hot_c,
        stator_material=stator_material,
        rotor_material=rotor_material,
    )
    dt_pct: float | None = None
    if res_cold.start_time_s is not None and res_hot.start_time_s is not None:
        dt_pct = 100.0 * (res_hot.start_time_s / res_cold.start_time_s - 1.0)

    return ColdHotComparison(
        t_cold_c=t_cold_c,
        t_hot_c=t_hot_c,
        cold_result=res_cold,
        hot_result=res_hot,
        r1_hot_factor=adj_hot.r1_factor,
        r2_hot_factor=adj_hot.r2_factor,
        delta_start_time_pct=dt_pct,
        delta_peak_current_pct=100.0 * (res_hot.peak_current_a / res_cold.peak_current_a - 1.0),
        delta_i2t_pct=100.0 * (res_hot.i2t_integral_a2s / res_cold.i2t_integral_a2s - 1.0),
        delta_rotor_energy_pct=100.0
        * (res_hot.rotor_energy_dissipated_j / res_cold.rotor_energy_dissipated_j - 1.0),
    )
