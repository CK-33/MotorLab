"""Pré-configurações (presets) e gerenciamento de estado da interface."""

from __future__ import annotations

from typing import Any

import streamlit as st

from motorlab.ui.model import LOAD_KINDS, MD1_DEFAULTS, START_KINDS
from motorlab.validation.catalog_inputs import weg_catalog
from motorlab.validation.references import MD1, MD1_SUPPLY
from motorlab.validation.references_md1_losses import MD1_LOSSES, MD1_RATED_OUTPUT_W
from motorlab.validation.references_weg import WEG_11407291, WEG_11407736, CatalogMotor

_BASE_STATE: dict[str, Any] = {
    "poles": MD1.poles,
    "v_line": float(MD1_SUPPLY.v_line),
    "frequency": float(MD1_SUPPLY.frequency),
    "param_source": "Digitar valores",
    "val_r1": MD1_DEFAULTS["r1"],
    "val_x1": MD1_DEFAULTS["x1"],
    "val_xm": MD1_DEFAULTS["xm"],
    "val_r2": MD1_DEFAULTS["r2"],
    "val_x2": MD1_DEFAULTS["x2"],
    "org_r1": "assumida",
    "org_x1": "assumida",
    "org_xm": "assumida",
    "org_r2": "assumida",
    "org_x2": "assumida",
    "test_method": "IEEE Std 112, método B",
    "test_standard": "IEEE Std 112",
    "test_edition": "não informada",
    "test_t_ref": 75.0,
    "test_f_ref": 60.0,
    "test_r_term": 1.0,
    "test_conn": "Y",
    "test_t_meas": 75.0,
    "test_nl_v": 380.0,
    "test_nl_i": 7.14,
    "test_nl_p": 76.0,
    "test_lr_v": 69.3,
    "test_lr_i": 17.19,
    "test_lr_p": 771.0,
    "test_lr_f": 60.0,
    "test_x1_frac": 0.50,
    "loss_iron": float(MD1_LOSSES.iron),
    "loss_fw": float(MD1_LOSSES.friction_windage),
    "loss_stray": float(MD1_LOSSES.stray_fraction * 100.0),
    "rated_kw": float(MD1_RATED_OUTPUT_W / 1e3),
    "load_kind": LOAD_KINDS[2],  # Quadrática (ventilador, bomba)
    "load_power": 5000.0,
    "load_speed_min_rpm": 700.0,
    "load_torque": 44.0,
    "load_speed_rpm": 1750.0,
    "load_torque_static": 10.0,
    "inertia": 0.5,
    "start_kind": START_KINDS[0],  # Direta
    "start_switch_rpm": 1404.0,
    "start_soft_k": 0.70,
    "start_ramp_time": 0.0,
    "use_limits": False,
    "limit_start_time": 3.0,
    "limit_start_current": 100.0,
    "speed_rpm": round(0.97 * MD1.sync_speed_rpm(MD1_SUPPLY)),
    "cat_rated_kw": 5.5,
    "cat_rated_rpm": 1750.0,
    "cat_in": 11.9,
    "cat_i0": 6.72,
    "cat_ip_in": 7.3,
    "cat_cp_cn": 2.8,
    "cat_cmax_cn": 3.3,
    "cat_eff_100": 91.0,
    "cat_eff_75": 89.5,
    "cat_eff_50": 89.0,
    "cat_pf_100": 0.77,
    "cat_pf_75": 0.70,
    "cat_pf_50": 0.58,
    "cat_design_class": "B",
    "cat_stray_method": "iec",
    "cat_stray_fraction": 0.5,
    "cat_iron_share": 0.60,
    "cat_r1_measured": 0.0,
    "cat_use_refine": True,
}


def _weg_preset(ref: CatalogMotor) -> dict[str, Any]:
    cat = weg_catalog(ref)
    rated_kw = float(cat.rated_power) / 1e3
    return {
        **_BASE_STATE,
        "poles": cat.poles,
        "v_line": float(cat.v_line),
        "frequency": float(cat.frequency),
        "param_source": "Estimar a partir de placa / catálogo",
        "rated_kw": rated_kw,
        "inertia": float(ref.inertia_kgm2) if ref.inertia_kgm2 > 0 else 0.05,
        "load_torque": float(ref.rated_torque_nm),
        "load_speed_rpm": float(cat.rated_speed_rpm),
        "speed_rpm": round(cat.rated_speed_rpm),
        "cat_rated_kw": rated_kw,
        "cat_rated_rpm": float(cat.rated_speed_rpm),
        "cat_in": float(cat.rated_current),
        "cat_i0": float(cat.no_load_current),
        "cat_ip_in": round(float(cat.start_current) / float(cat.rated_current), 2),
        "cat_cp_cn": float(cat.start_torque_ratio),
        "cat_cmax_cn": float(cat.max_torque_ratio or 0.0),
        "cat_eff_100": round(float(cat.efficiency_100) * 100.0, 2),
        "cat_eff_75": round(float(cat.efficiency_partial.get(75, 0.0)) * 100.0, 2),
        "cat_eff_50": round(float(cat.efficiency_partial.get(50, 0.0)) * 100.0, 2),
        "cat_pf_100": float(cat.power_factor_100 or 0.0),
        "cat_pf_75": float(cat.power_factor_partial.get(75, 0.0)),
        "cat_pf_50": float(cat.power_factor_partial.get(50, 0.0)),
        "cat_design_class": "B",
        "cat_stray_method": "iec",
        "cat_iron_share": 0.60,
        "cat_r1_measured": 0.0,
        "cat_use_refine": True,
    }


PRESETS: dict[str, dict[str, Any]] = {
    "MD-1 (Apostila)": dict(_BASE_STATE),
    "MD-1 — Sobrecarga (60 N·m)": {
        **_BASE_STATE,
        "load_torque": 60.0,
        "use_limits": True,
        "speed_rpm": 1726,
    },
    "MD-1 — Partida Y–Δ": {
        **_BASE_STATE,
        "start_kind": START_KINDS[1],
        "start_switch_rpm": 1404.0,
        "use_limits": True,
    },
    "MD-1 — Ensaios (IEEE Std 112)": {
        **_BASE_STATE,
        "param_source": "Calcular a partir de ensaios",
        "test_x1_frac": 0.45,
        "use_limits": True,
    },
    "WEG W22 5.5 kW — Cód. 11407736 (Catálogo)": _weg_preset(WEG_11407736),
    "WEG W22 7.5 kW — Cód. 11407291 (Catálogo)": _weg_preset(WEG_11407291),
}

PRESET_NAMES: tuple[str, ...] = tuple(PRESETS.keys())


def init_session_state() -> None:
    """Inicializa todas as chaves de estado com o preset padrão na primeira execução."""
    if "preset_name" not in st.session_state:
        st.session_state["preset_name"] = PRESET_NAMES[0]
    for key, val in _BASE_STATE.items():
        if key not in st.session_state:
            st.session_state[key] = val


def apply_selected_preset() -> None:
    """Aplica o preset selecionado ao st.session_state."""
    name = st.session_state.get("preset_name", PRESET_NAMES[0])
    preset = PRESETS.get(name, _BASE_STATE)
    for key, val in preset.items():
        st.session_state[key] = val
