"""Testes de smoke e contrato para a API FastAPI do MotorLab (M27/M29)."""

from __future__ import annotations

import pytest

fastapi = pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from motorlab.api.app import create_app  # noqa: E402

client = TestClient(create_app())


def test_health_and_explanations() -> None:
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["version"] == "3.2.0"

    exp = client.get("/api/v1/docs/explanations")
    assert exp.status_code == 200
    data = exp.json()
    assert data["count"] >= 10
    assert "equations" in data["sections"][0]


def test_presets_simulate_and_operating_point() -> None:
    pr = client.get("/api/v1/presets")
    assert pr.status_code == 200
    data = pr.json()
    assert data["count"] == len(data["presets"])
    assert any("WEG W22 7.5 kW" in p["name"] for p in data["presets"])
    assert not any("MD-1" in p["name"] for p in data["presets"])

    sim = client.post(
        "/api/v1/motors/simulate",
        json={"poles": 4, "v_line": 380.0, "frequency": 60.0, "n_points": 60},
    )
    assert sim.status_code == 200
    sim_body = sim.json()
    assert sim_body["sync_speed_rpm"] == pytest.approx(1800.0)
    assert len(sim_body["curve"]) == 60
    assert len(sim_body["starting_table"]) >= 4

    op = client.post(
        "/api/v1/motors/operating-point",
        json={"poles": 4, "v_line": 380.0, "frequency": 60.0, "speed_rpm": 1746.0},
    )
    assert op.status_code == 200
    op_body = op.json()
    assert op_body["region"] == "motor"
    assert op_body["slip_pct"] == pytest.approx(3.0, abs=0.05)
    assert len(op_body["losses"]) == 5
    assert [loss["label"] for loss in op_body["losses"]] == [
        "Cobre do estator",
        "Ferro",
        "Cobre do rotor",
        "Atrito e ventilação",
        "Suplementares",
    ]


def test_verified_benchmark_catalog_presets_and_estimation() -> None:
    response = client.get("/api/v1/presets")
    assert response.status_code == 200
    presets = response.json()["presets"]
    verified = [preset for preset in presets if preset.get("selectable_for_estimation")]
    expected_ids = {
        "M01_WEG_W22_5k5_4P",
        "M03_WEG_W22_0k75_4P",
        "M04_WEG_W22_1k5_2P",
        "M05_WEG_W22_2k2_6P",
        "M06_WEG_W22_7k5_4P_12460579",
        "M07_WEG_W22_15kW_4P",
        "M11_WEG_W22_75kW_4P",
        "M12_WEG_W22_110kW_4P",
        "M25_EDGE_WEG_0k37_4P",
    }
    assert {preset["catalog_id"] for preset in verified} == expected_ids
    assert sum(preset["catalog_code"] == "11407736" for preset in presets) == 1
    assert not any(preset.get("catalog_id") == "M21_ABB_M3BP_15kW_4P" for preset in presets)
    assert {preset["design_class"] for preset in verified} == {"B"}

    missing_partial_load_data = next(
        preset for preset in verified if preset["catalog_id"] == "M06_WEG_W22_7k5_4P_12460579"
    )
    assert missing_partial_load_data["eff_75_pct"] is None
    assert missing_partial_load_data["pf_50"] is None

    estimate = client.post(
        "/api/v1/estimation/catalog",
        json={
            "poles": missing_partial_load_data["poles"],
            "frequency": missing_partial_load_data["frequency"],
            "v_line": missing_partial_load_data["v_line"],
            "rated_kw": missing_partial_load_data["rated_kw"],
            "rated_rpm": missing_partial_load_data["rated_rpm"],
            "rated_current": missing_partial_load_data["rated_current"],
            "no_load_current": missing_partial_load_data["no_load_current"],
            "ip_in": missing_partial_load_data["ip_in"],
            "cp_cn": missing_partial_load_data["cp_cn"],
            "cmax_cn": missing_partial_load_data["cmax_cn"],
            "eff_100_pct": missing_partial_load_data["eff_100_pct"],
            "pf_100": missing_partial_load_data["pf_100"],
            "eff_75_pct": missing_partial_load_data["eff_75_pct"],
            "eff_50_pct": missing_partial_load_data["eff_50_pct"],
            "pf_75": missing_partial_load_data["pf_75"],
            "pf_50": missing_partial_load_data["pf_50"],
            "design_class": missing_partial_load_data["design_class"],
            "use_refine": False,
        },
    )
    assert estimate.status_code == 200
    assert "parameters" in estimate.json()


def test_bench_tests_and_markdown_report() -> None:
    bt = client.post("/api/v1/estimation/tests", json={})
    assert bt.status_code == 200
    assert "r1" in bt.json()["circuit_quantities"]

    rep = client.post("/api/v1/reports/markdown", json={})
    assert rep.status_code == 200
    assert "markdown" in rep.json()
    assert len(rep.json()["markdown"]) > 100


def test_dynamics_thermal_and_contract() -> None:
    st_resp = client.post(
        "/api/v1/dynamics/starting-compare",
        json={"n_points": 40, "t_max_s": 10.0},
    )
    assert st_resp.status_code == 200
    scenarios = st_resp.json()["scenarios"]
    assert len(scenarios) == 4
    assert scenarios[0]["method_label"] == "Partida direta"

    env_resp = client.post(
        "/api/v1/dynamics/thermal-envelope",
        json={"starting": {"n_points": 40, "t_max_s": 10.0}, "export_points": 15},
    )
    assert env_resp.status_code == 200
    assert len(env_resp.json()["assessments"]) == 4

    dto_resp = client.post(
        "/api/v1/integration/engcalc-contract",
        json={"starting": {"n_points": 40, "t_max_s": 10.0}, "export_points": 15},
    )
    assert dto_resp.status_code == 200
    assert dto_resp.json()["schema"] == "motorlab.engcalc_contract.v1"


def test_lab_endpoints() -> None:
    tr = client.post(
        "/api/v1/thermal/resistance",
        json={"t_cold_c": 25.0, "t_hot_c": 115.0},
    )
    assert tr.status_code == 200
    assert tr.json()["pair"]["r1_factor"] > 1.3

    vf = client.post("/api/v1/lab/vf-drive", json={"n_freqs": 8})
    assert vf.status_code == 200
    assert len(vf.json()["envelope"]) == 8

    sat = client.post("/api/v1/lab/saturation", json={"n_voltages": 6})
    assert sat.status_code == 200
    sat_body = sat.json()
    assert sat_body["operating_point"]["converged"] is True
    assert len(sat_body["no_load_sweep"]) == 6
    assert "i0_linear_a" in sat_body["no_load_sweep"][0]
    assert "i0_sat_a" in sat_body["no_load_sweep"][0]

    dq = client.post(
        "/api/v1/lab/dq-transient",
        json={"mode": "dol", "t_end_s": 0.12, "max_step_s": 1e-3},
    )
    assert dq.status_code == 200
    assert dq.json()["peak_phase_current_a"] > 0.0
