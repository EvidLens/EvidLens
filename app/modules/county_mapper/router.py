"""County Mapper page and API routes."""
from pathlib import Path
from fastapi import APIRouter, Depends, Request, UploadFile, File, Form, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from sqlalchemy import select
import io, csv
from .dependencies import get_db, get_current_user, require_editor
from . import service
from .models import Indicator, Dataset, County, BusinessLocation, RiskAssessment, SavedMap, MapLayer, GeoFeature
from .schemas import DatasetCreate, IndicatorCreate, BusinessCreate, RiskCreate, CompareRequest, SavedMapCreate
from .data_import import import_dataset
from .utils import validate_upload
from .gis_service import haversine_km
from .permissions import user_id, workspace_id, ensure_workspace_access
from .map_layers import layer_payload
from .constants import DATA_CATEGORIES

router = APIRouter(prefix="/county-mapper", tags=["County Mapper"])
API = APIRouter(prefix="/api/county-mapper", tags=["County Mapper API"])

# FIXED: app/templates/county_mapper — not app/modules/county_mapper/templates/county_mapper
TEMPLATE_DIR = Path(__file__).resolve().parents[2] / "templates" / "county_mapper"
templates = Jinja2Templates(directory=str(TEMPLATE_DIR))

PAGES = {
    "": ("dashboard.html", "County Mapper"),
    "/map": ("interactive_map.html", "Interactive Map"),
    "/counties": ("county_profiles.html", "County Profiles"),
    "/market": ("market_distribution.html", "Market Distribution"),
    "/competitors": ("competitor_mapping.html", "Business & Competitor Mapping"),
    "/socioeconomic": ("socioeconomic_mapping.html", "Socio-Economic Mapping"),
    "/political": ("political_mapping.html", "Political & Governance Mapping"),
    "/infrastructure": ("infrastructure_mapping.html", "Infrastructure Mapping"),
    "/compare": ("county_comparison.html", "County Comparison"),
    "/rankings": ("county_rankings.html", "County Rankings"),
    "/spatial": ("spatial_analysis.html", "Spatial Analysis"),
    "/heatmaps": ("heatmap_generator.html", "Heatmap Generator"),
    "/opportunities": ("opportunity_finder.html", "Opportunity Finder"),
    "/risks": ("geographic_risk.html", "Geographic Risk"),
    "/locations": ("location_intelligence.html", "Location Intelligence"),
    "/datasets": ("data_management.html", "Data Management"),
    "/upload": ("data_upload.html", "Data Upload"),
    "/builder": ("map_builder.html", "Map Builder"),
    "/ai": ("ai_intelligence.html", "AI Geographic Intelligence"),
    "/reports": ("reports.html", "Geographic Reports"),
    "/settings": ("settings.html", "Settings"),
}

@router.get("/health")
def module_health():
    return {"module": "county_mapper", "status": "ok", "version": "1.0.0"}

@router.get("/", response_class=HTMLResponse)
@router.get("/{page:path}", response_class=HTMLResponse)
def render_page(request: Request, page: str = "", db: Session = Depends(get_db)):
    path = "/" + page if page else ""
    if path.startswith("/counties/") and path != "/counties":
        county_name = path.split("/", 2)[2]
        return templates.TemplateResponse("county_profile.html", {"request": request, "title": "County Profile", "dashboard": service.get_dashboard(db), "county_name": county_name})
    if path not in PAGES:
        raise HTTPException(404, "County Mapper page not found.")
    filename, title = PAGES[path]
    data = service.get_dashboard(db)
    return templates.TemplateResponse(filename, {"request": request, "title": title, "dashboard": data})

@API.get("/counties")
def counties(db: Session = Depends(get_db)):
    return [{"id": c.id, "code": c.code, "name": c.name, "capital": c.capital, "population": c.population, "area_km2": c.area_km2} for c in service.list_counties(db)]

@API.post("/counties/seed")
def seed_counties(db: Session = Depends(get_db), user=Depends(require_editor)):
    service.seed_counties(db)
    return {"message": "County register synchronised.", "count": len(service.list_counties(db))}

@API.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    return service.get_dashboard(db)

@API.get("/counties/{county_name}")
def county_detail(county_name: str, db: Session = Depends(get_db)):
    result = service.county_summary(db, county_name)
    c = result["county"]
    return {"county": {"id": c.id, "code": c.code, "name": c.name, "capital": c.capital, "population": c.population, "area_km2": c.area_km2}, "indicators": result["indicators"]}

@API.get("/indicators")
def indicators(indicator: str, county: list[str] | None = None, category: str | None = None, db: Session = Depends(get_db)):
    return service.indicator_rows(db, indicator, county, category)

@API.post("/datasets")
def create_dataset(payload: DatasetCreate, db: Session = Depends(get_db), user=Depends(require_editor)):
    obj = service.create_dataset(db, payload.model_dump(), user)
    return {"id": obj.id, "name": obj.name, "category": obj.category}

@API.post("/datasets/upload")
async def upload_dataset(file: UploadFile = File(...), name: str = Form(...), category: str = Form("custom"),
    source_name: str | None = Form(None), source_url: str | None = Form(None), reference_period: str | None = Form(None),
    description: str | None = Form(None), db: Session = Depends(get_db), user=Depends(require_editor)):
    raw = await validate_upload(file)
    return import_dataset(db, raw, file.filename or "upload.csv", {"name": name, "category": category,
        "source_name": source_name, "source_url": source_url, "reference_period": reference_period, "description": description}, user)

@API.get("/datasets")
def datasets(db: Session = Depends(get_db)):
    rows = db.scalars(select(Dataset).order_by(Dataset.created_at.desc())).all()
    return [{"id": d.id, "name": d.name, "category": d.category, "source": d.source_name,
             "period": d.reference_period, "status": d.status, "rows": d.row_count, "created_at": d.created_at} for d in rows]

@API.post("/businesses")
def create_business(payload: BusinessCreate, db: Session = Depends(get_db), user=Depends(require_editor)):
    obj = BusinessLocation(**payload.model_dump(), workspace_id=str(workspace_id(user)) if workspace_id(user) else None)
    db.add(obj); db.commit(); db.refresh(obj)
    return {"id": obj.id, "name": obj.name}

@API.get("/businesses")
def businesses(county: str | None = None, db: Session = Depends(get_db)):
    return [{"id": b.id, "name": b.name, "county": b.county_name, "category": b.category, "brand": b.brand,
             "latitude": b.latitude, "longitude": b.longitude, "source": b.source} for b in service.business_rows(db, county)]

@API.post("/risks")
def create_risk(payload: RiskCreate, db: Session = Depends(get_db), user=Depends(require_editor)):
    obj = service.add_risk(db, payload.model_dump(), user)
    return {"id": obj.id, "county": obj.county_name, "risk_type": obj.risk_type, "score": obj.score}

@API.get("/risks")
def risks(county: str | None = None, db: Session = Depends(get_db)):
    stmt = select(RiskAssessment)
    if county:
        stmt = stmt.where(RiskAssessment.county_name == county)
    return [{"id": r.id, "county": r.county_name, "risk_type": r.risk_type, "likelihood": r.likelihood,
             "impact": r.impact, "score": r.score, "mitigation": r.mitigation, "evidence": r.evidence} for r in db.scalars(stmt).all()]

@API.post("/compare")
def compare(payload: CompareRequest, db: Session = Depends(get_db)):
    rows = service.indicator_rows(db, payload.indicator, payload.counties)
    return {"indicator": payload.indicator, "results": rows, "counties_requested": payload.counties}

@API.get("/geojson")
def geojson(dataset_id: int | None = None, db: Session = Depends(get_db)):
    stmt = select(GeoFeature)
    if dataset_id:
        stmt = stmt.where(GeoFeature.dataset_id == dataset_id)
    rows = db.scalars(stmt).all()
    return {"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": f.geometry,
        "properties": {**(f.properties or {}), "name": f.name, "county": f.county_name, "dataset_id": f.dataset_id}} for f in rows]}

@API.get("/layers")
def layers(db: Session = Depends(get_db)):
    return [layer_payload(x) for x in db.scalars(select(MapLayer)).all()]

@API.post("/layers")
def create_layer(name: str = Form(...), layer_type: str = Form("geojson"), dataset_id: int | None = Form(None),
    db: Session = Depends(get_db), user=Depends(require_editor)):
    obj = MapLayer(name=name, layer_type=layer_type, dataset_id=dataset_id,
        workspace_id=str(workspace_id(user)) if workspace_id(user) else None)
    db.add(obj); db.commit(); db.refresh(obj)
    return layer_payload(obj)

@API.post("/saved-maps")
def save_map(payload: SavedMapCreate, db: Session = Depends(get_db), user=Depends(require_editor)):
    obj = SavedMap(name=payload.name, config_json=payload.config, created_by=str(user_id(user)),
        workspace_id=str(workspace_id(user)) if workspace_id(user) else None)
    db.add(obj); db.commit(); db.refresh(obj)
    return {"id": obj.id, "name": obj.name}

@API.get("/saved-maps")
def saved_maps(db: Session = Depends(get_db)):
    return [{"id": m.id, "name": m.name, "config": m.config_json} for m in db.scalars(select(SavedMap)).all()]

@API.get("/export/indicators.csv")
def export_indicators(indicator: str, db: Session = Depends(get_db)):
    rows = service.indicator_rows(db, indicator)
    stream = io.StringIO(); writer = csv.DictWriter(stream, fieldnames=["county", "value", "unit", "source", "dataset", "period"])
    writer.writeheader(); writer.writerows(rows)
    return StreamingResponse(iter([stream.getvalue()]), media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="county-{indicator.replace(" ", "-")}.csv"'})

router.include_router(API)
