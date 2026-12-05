# app/modules/demand_radar/router.py - FINAL SAFE VERSION
from fastapi import APIRouter

router = APIRouter(prefix="/demand-radar", tags=["Demand Radar"])

@router.get("/")
def demand_radar_health():
    return {"status": "ok", "module": "demand_radar"}

@router.get("/health")
def demand_radar_health2():
    return {"status": "ok"}
