"""Testes unitarios de diagnostico multimodal, unicidade e P_rot (M16)."""

from __future__ import annotations

import numpy as np
import pytest

from motorlab.machines.induction.estimation.diagnostics_v3 import (
    assess_uniqueness,
    detect_torque_peaks,
    estimate_rotational_loss_w,
    rotational_loss_eta_impact_pct,
)


def test_detect_torque_peaks_identifies_bimodal_curve() -> None:
    s = np.linspace(0.001, 1.0, 1000)
    # Dois picos claros: gaiola interna (s=0.06) e gaiola externa (s=0.68)
    t = 2.95 * np.exp(-(((s - 0.06) / 0.06) ** 2)) + 2.88 * np.exp(-(((s - 0.68) / 0.18) ** 2))
    rep = detect_torque_peaks(s, t)
    assert rep.is_bimodal is True
    assert len(rep.peaks) == 2
    assert rep.slip_spread > 0.50
    assert rep.valley_slip is not None
    assert 0.12 < rep.valley_slip < 0.55
    assert rep.valley_torque_pu is not None
    assert rep.valley_torque_pu < rep.global_peak.torque_pu


def test_detect_torque_peaks_single_mode_curve() -> None:
    s = np.linspace(0.001, 1.0, 500)
    t = 3.1 * (2.0 * s / 0.18) / (1.0 + (s / 0.18) ** 2)
    rep = detect_torque_peaks(s, t)
    assert rep.is_bimodal is False
    assert len(rep.peaks) == 1
    assert abs(rep.global_peak.slip - 0.18) < 0.01


def test_assess_uniqueness_thresholds() -> None:
    u_ok = assess_uniqueness(8, 8)
    assert u_ok.status == "UNICO"
    assert u_ok.acceptance_ratio == pytest.approx(1.0)

    u_part = assess_uniqueness(4, 8)
    assert u_part.status == "PARCIAL"

    u_bad = assess_uniqueness(1, 8)
    assert u_bad.status == "INSTAVEL"
    assert "bimodal" in u_bad.note.lower()


def test_estimate_rotational_loss_scaling_by_power_and_poles() -> None:
    p_075_2p = estimate_rotational_loss_w(750.0, 2, mode="auto")
    p_75_4p = estimate_rotational_loss_w(75000.0, 4, mode="auto")
    p_zero = estimate_rotational_loss_w(7500.0, 4, mode="zero")
    p_exp = estimate_rotational_loss_w(7500.0, 4, mode="explicit", explicit_w=95.0)

    assert p_075_2p.fraction_of_rated > p_75_4p.fraction_of_rated
    assert p_075_2p.fraction_of_rated > 0.03
    assert p_75_4p.fraction_of_rated < 0.01
    assert p_zero.watts == 0.0
    assert p_exp.watts == pytest.approx(95.0)

    impact_small = rotational_loss_eta_impact_pct(750.0, 0.805, p_075_2p.watts)
    impact_large = rotational_loss_eta_impact_pct(75000.0, 0.957, p_75_4p.watts)
    assert impact_small > impact_large
    assert impact_small > 2.5
    assert impact_large < 1.2
