"""Aplicacao FastAPI fina para o MotorLab v3.2."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from motorlab.api import service
from motorlab.api.schemas import (
    CatalogEstimateRequest,
    DQTransientRequest,
    EngCalcContractRequest,
    SaturationRequest,
    SimulateMotorRequest,
    StartingCompareRequest,
    ThermalEnvelopeRequest,
    ThermalResistanceRequest,
    VFDriveRequest,
)


def create_app() -> FastAPI:
    api = FastAPI(
        title="MotorLab API",
        version="3.2.0",
        description=(
            "API REST fina do MotorLab expondo estimacao, curvas, dinamica "
            "M19-M22, fisica operacional M23-M25 e contrato EngCalc v1 (M26)."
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

    @api.post("/api/v1/motors/simulate")
    def simulate(req: SimulateMotorRequest) -> dict:
        try:
            return service.simulate_motor(req)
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

    @api.get("/api/v1/docs/explanations")
    def explanations() -> dict:
        return service.get_explanations()

    return api


app = create_app()
