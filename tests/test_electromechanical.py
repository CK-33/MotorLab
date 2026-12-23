"""Testes unitarios da dinamica eletromecanica acoplada a rede (M19)."""

from __future__ import annotations

import numpy as np

from motorlab.dynamics.electromechanical import (
    FeederImpedance,
    MotorDynamicSpec,
    constant_load,
    quadratic_load,
    simulate_electromechanical_start,
)
from motorlab.machines.induction.rotor import SingleCage


def _sample_spec() -> MotorDynamicSpec:
    # Motor ~7,5 kW, 4P, 380 V, 60 Hz (valores tipicos estaveis)
    return MotorDynamicSpec(
        v_line_source_v=380.0,
        freq_hz=60.0,
        poles=4,
        r1_ohm=0.65,
        x1_ohm=1.10,
        xm_ohm=32.0,
        rotor=SingleCage(r2_ohm=0.45, x2_ohm=1.15),
        j_total_kgm2=0.18,
        p_rot_w=95.0,
    )


def test_stiff_grid_start_converges_with_zero_voltage_drop() -> None:
    spec = _sample_spec()
    load = quadratic_load(40.0, spec.omega_s * 0.985)
    res = simulate_electromechanical_start(spec, load, FeederImpedance())
    assert res.converged is True
    assert res.stalled is False
    assert res.start_time_s is not None and res.start_time_s > 0.0
    assert res.max_voltage_drop_pct == 0.0
    assert np.allclose(res.v_terminal_pu, 1.0)
    assert res.i2t_integral_a2s > 0.0
    assert res.rotor_energy_dissipated_j > 0.0


def test_weak_feeder_drops_voltage_and_lengthens_start_time() -> None:
    spec = _sample_spec()
    load = quadratic_load(40.0, spec.omega_s * 0.985)
    stiff = simulate_electromechanical_start(spec, load, FeederImpedance())
    weak = simulate_electromechanical_start(
        spec,
        load,
        FeederImpedance(
            r_grid_ohm=0.05,
            x_grid_ohm=0.12,
            r_xfmr_ohm=0.04,
            x_xfmr_ohm=0.18,
            r_cable_ohm=0.18,
            x_cable_ohm=0.06,
        ),
    )
    assert weak.converged is True
    assert weak.max_voltage_drop_pct > 5.0
    assert weak.start_time_s is not None and stiff.start_time_s is not None
    assert weak.start_time_s > stiff.start_time_s
    assert weak.peak_current_a < stiff.peak_current_a
    assert float(np.max(weak.dv_cable_pct)) > 0.0


def test_excessive_load_triggers_stall_flag() -> None:
    spec = _sample_spec()
    res = simulate_electromechanical_start(spec, constant_load(500.0), FeederImpedance())
    assert res.converged is False
    assert res.stalled is True
    assert res.start_time_s is None
