"""Pré-configurações (presets) e gerenciamento de estado da interface."""

from __future__ import annotations

from typing import Any

import streamlit as st

from motorlab.ui.model import LOAD_KINDS, MD1_DEFAULTS, START_KINDS
from motorlab.validation.references import MD1, MD1_SUPPLY
from motorlab.validation.references_md1_losses import MD1_LOSSES, MD1_RATED_OUTPUT_W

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
