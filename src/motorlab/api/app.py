"""Aplicacao FastAPI fina para o MotorLab v3.2 (serve tambem frontend/dist)."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from motorlab.api import service
from motorlab.api.schemas import (
    BenchTestsRequest,
    CatalogEstimateRequest,
    CustomPresetIn,
    DQTransientRequest,
    EngCalcContractRequest,
    OperatingPointRequest,
    ReportMarkdownRequest,
    SaturationRequest,
    SimulateMotorRequest,
    StartingCompareRequest,
    ThermalEnvelopeRequest,
    ThermalResistanceRequest,
    VFDriveRequest,
)

_FRONTEND_DIST = Path(__file__).resolve().parents[3] / "frontend" / "dist"


def create_app() -> FastAPI:
    api = FastAPI(
        title="MotorLab API",
        version="3.2.0",
        description=(
            "API REST do MotorLab v3.2 com paridade completa ao Streamlit, "
            "dinâmica eletromecânica, física operacional e contrato EngCalc v1."
        ),
    )
    api.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @api.get("/api/v1/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": "3.2.0"}

    @api.get("/api/v1/presets")
    def presets() -> dict:
        return service.list_presets()

    @api.post("/api/v1/presets/custom")
    def add_custom_preset(req: CustomPresetIn) -> dict:
        try:
            return service.save_custom_preset(req)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @api.delete("/api/v1/presets/custom/{name}")
    def remove_custom_preset(name: str) -> dict:
        try:
            return service.delete_custom_preset(name)
        except Exception as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @api.post("/api/v1/motors/simulate")
    def simulate(req: SimulateMotorRequest) -> dict:
        try:
            return service.simulate_motor(req)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @api.post("/api/v1/motors/operating-point")
    def operating_point(req: OperatingPointRequest) -> dict:
        try:
            return service.compute_operating_point(req)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @api.post("/api/v1/estimation/tests")
    def estimate_tests(req: BenchTestsRequest) -> dict:
        try:
            return service.estimate_from_bench_tests(req)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @api.post("/api/v1/estimation/catalog")
    def estimate_catalog(req: CatalogEstimateRequest) -> dict:
        try:
            return service.estimate_catalog(req)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @api.post("/api/v1/thermal/resistance")
    def thermal_resistance(req: ThermalResistanceRequest) -> dict:
        try:
            return service.compute_thermal_resistance(req)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @api.post("/api/v1/dynamics/starting-compare")
    def starting_compare(req: StartingCompareRequest) -> dict:
        try:
            return service.compare_starting(req)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @api.post("/api/v1/dynamics/thermal-envelope")
    def thermal_envelope(req: ThermalEnvelopeRequest) -> dict:
        try:
            return service.compute_thermal_envelope(req)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @api.post("/api/v1/lab/dq-transient")
    def dq_transient(req: DQTransientRequest) -> dict:
        try:
            return service.run_dq_transient(req)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @api.post("/api/v1/lab/vf-drive")
    def vf_drive(req: VFDriveRequest) -> dict:
        try:
            return service.run_vf_drive(req)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @api.post("/api/v1/lab/saturation")
    def saturation(req: SaturationRequest) -> dict:
        try:
            return service.run_saturation(req)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @api.post("/api/v1/integration/engcalc-contract")
    def engcalc_contract(req: EngCalcContractRequest) -> dict:
        try:
            return service.build_engcalc_contract(req)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @api.post("/api/v1/reports/markdown")
    def report_markdown(req: ReportMarkdownRequest) -> dict:
        try:
            return service.generate_markdown_report(req)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @api.get("/api/v1/docs/explanations")
    def explanations() -> dict:
        return service.get_explanations()

    if _FRONTEND_DIST.is_dir():
        assets_dir = _FRONTEND_DIST / "assets"
        if assets_dir.is_dir():
            api.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

        @api.get("/{full_path:path}")
        def spa_fallback(full_path: str):
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="Endpoint não encontrado")
            candidate = _FRONTEND_DIST / full_path
            if candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(_FRONTEND_DIST / "index.html")

    return api


app = create_app()
