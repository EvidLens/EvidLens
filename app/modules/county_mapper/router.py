# app/modules/county_mapper/router.py
# FINAL - County Mapper real backend. No fake data.
# Every indicator must have source + source_url + period, or it shows "Not supplied".
from fastapi import APIRouter, Request, UploadFile, File, Form
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import text
from app.core.db import engine
import json, csv, io
import urllib.request

router = APIRouter(prefix="/county-mapper", tags=["county-mapper"])
api = APIRouter(prefix="/api/county-mapper", tags=["county-mapper-api"])

templates = Jinja2Templates(directory="app/templates/county_mapper")

# --- Auth helper (same pattern as Settings - no top-level main import) ---
def _user(request: Request):
    try:
        import main as m
        from app.core.db import get_db
        db = next(get_db())
        try:
            return m.get_current_user_optional(request, db)
        except TypeError:
            return m.get_current_user_optional(request)
    except Exception:
        return None

def _ws_id(request: Request, user):
    try:
        import main as m
        from app.core.db import get_db
        db = next(get_db())
        ws = m._get_active_workspace(db, user, request=request)
        return str(ws.id) if ws else "default"
    except Exception:
        return "default"

# --- REAL SOURCES - single place to edit. No fake data. ---
SOURCES = {
    "counties_geojson_primary": "https://raw.githubusercontent.com/mikelor/kenya-counties-geojson/master/kenya-counties.geojson",
    "counties_geojson_fallback": "https://raw.githubusercontent.com/CodeForAfrica/HURUmap/master/data/kenya.geojson",
    "counties_hdx_landing": "https://data.humdata.org/dataset/cod-ab-ken",
    "knbs_census_2019": "https://www.knbs.or.ke/reports/2019-kenya-population-and-housing-census-volume-i-population-by-county-and-sub-county/",
    "world_bank_base": "https://api.worldbank.org/v2/country/KEN/indicator",
    "overpass": "https://overpass-api.de/api/interpreter",
    "nominatim": "https://nominatim.openstreetmap.org/search",
    "open_meteo": "https://api.open-meteo.com/v1/forecast",
    "cra": "https://cra.go.ke",
    "cog": "https://cog.go.ke",
}

KENYA_GEOJSON_URLS = [
    SOURCES["counties_geojson_primary"],
    SOURCES["counties_geojson_fallback"],
]
# NOTE: HDX link is a landing page, not a direct .geojson file.
# Do NOT put it in KENYA_GEOJSON_URLS - urlopen would get HTML and crash seed.

# --- PAGE ROUTES ---
@router.get("/", response_class=HTMLResponse)
def page_dashboard(request: Request):
    with engine.connect() as c:
        cc = c.execute(text("SELECT COUNT(*) FROM cm_counties")).scalar() or 0
        dc = c.execute(text("SELECT COUNT(*) FROM cm_datasets")).scalar() or 0
        ic = c.execute(text("SELECT COUNT(*) FROM cm_indicators")).scalar() or 0
        bc = c.execute(text("SELECT COUNT(*) FROM cm_businesses")).scalar() or 0
        recent = c.execute(text("SELECT name, category, row_count FROM cm_datasets ORDER BY created_at DESC LIMIT 5")).fetchall()
    return templates.TemplateResponse("dashboard.html", {"request": request, "title": "Overview", "dashboard": {
        "county_count": cc, "dataset_count": dc, "indicator_count": ic, "business_count": bc,
        "recent_datasets": [{"name": r[0], "category": r[1], "row_count": r[2]} for r in recent]
    }})

@router.get("/health")
def health():
    with engine.connect() as c:
        tables = {t: c.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar() for t in ["cm_counties", "cm_datasets", "cm_indicators", "cm_businesses", "cm_risks"]}
    return {"ok": True, "tables": tables, "real_sources": ["KNBS Census 2019", "World Bank API", "OSM Overpass", "Open-Meteo", "Nominatim", "CRA", "CoG"]}

_PAGES = [
    ("/map", "interactive_map.html", "Interactive Map"),
    ("/counties", "county_profiles.html", "County Profiles"),
    ("/market", "market_distribution.html", "Market Distribution"),
    ("/competitors", "competitor_mapping.html", "Business & Competitors"),
    ("/socioeconomic", "socioeconomic_mapping.html", "Socio-Economic"),
    ("/political", "political_mapping.html", "Political & Governance"),
    ("/infrastructure", "infrastructure_mapping.html", "Infrastructure"),
    ("/spatial", "spatial_analysis.html", "Spatial Analysis"),
    ("/heatmaps", "heatmap_generator.html", "Heatmaps"),
    ("/opportunities", "opportunity_finder.html", "Opportunity Finder"),
    ("/risks", "geographic_risk.html", "Geographic Risk"),
    ("/locations", "location_intelligence.html", "Location Intelligence"),
    ("/ai", "ai_intelligence.html", "AI Intelligence"),
    ("/compare", "county_comparison.html", "County Comparison"),
    ("/rankings", "county_rankings.html", "County Rankings"),
    ("/reports", "reports.html", "Reports"),
    ("/datasets", "data_management.html", "Datasets"),
    ("/upload", "data_upload.html", "Upload Data"),
    ("/builder", "map_builder.html", "Map Builder"),
    ("/settings", "settings.html", "Settings"),
]

def _make_page_handler(tpl, title):
    def _h(request: Request):
        return templates.TemplateResponse(tpl, {"request": request, "title": title})
    return _h

for _path, _tpl, _title in _PAGES:
    router.add_api_route(_path, _make_page_handler(_tpl, _title), methods=["GET"], response_class=HTMLResponse)

@router.get("/counties/{name}", response_class=HTMLResponse)
def page_county_profile(request: Request, name: str):
    return templates.TemplateResponse("county_profile.html", {"request": request, "title": name, "county_name": name})

# --- API: COUNTIES ---
@api.get("/counties")
def list_counties():
    with engine.connect() as c:
        rows = c.execute(text("SELECT name, code, capital, population, area_km2, latitude, longitude FROM cm_counties ORDER BY name")).fetchall()
    return [{"name": r[0], "code": r[1], "capital": r[2], "population": r[3], "area_km2": r[4], "latitude": r[5], "longitude": r[6]} for r in rows]

@api.get("/counties/{name}")
def county_detail(name: str):
    with engine.connect() as c:
        row = c.execute(text("SELECT name, code, capital, population, area_km2 FROM cm_counties WHERE LOWER(name)=LOWER(:n)"), {"n": name}).fetchone()
        if not row:
            return {"error": "county_not_found"}
        inds = c.execute(text("SELECT indicator, value, unit, source, source_url, period FROM cm_indicators WHERE LOWER(county)=LOWER(:n)"), {"n": name}).fetchall()
    return {"county": {"name": row[0], "code": row[1], "capital": row[2], "population": row[3], "area_km2": row[4]},
            "indicators": [{"indicator": r[0], "value": r[1], "unit": r[2], "source": r[3], "source_url": r[4], "period": r[5]} for r in inds]}

@api.post("/counties/seed")
def seed_counties(request: Request):
    """Fetch real 47-county GeoJSON from GitHub/HDX, seed cm_counties + cm_geojson. No invented data."""
    last_err = None
    gj = None
    for url in KENYA_GEOJSON_URLS:
        try:
            with urllib.request.urlopen(url, timeout=20) as resp:
                gj = json.loads(resp.read().decode())
            break
        except Exception as e:
            last_err = str(e)
    if not gj:
        return {"error": "geojson_fetch_failed", "detail": last_err}
    count = 0
    with engine.connect() as c:
        for f in gj.get("features", []):
            p = f.get("properties", {}) or {}
            name = p.get("COUNTY") or p.get("name") or p.get("County") or p.get("county")
            if not name:
                continue
            code = p.get("CODE") or p.get("code") or ""
            capital = p.get("CAPITAL") or p.get("capital") or ""
            c.execute(text("INSERT INTO cm_counties (name, code, capital) VALUES (:n,:c,:cap) ON CONFLICT (name) DO UPDATE SET code=:c, capital=:cap"), {"n": str(name).title(), "c": str(code), "cap": str(capital)})
            c.execute(text("INSERT INTO cm_geojson (county, geojson) VALUES (:n,:g) ON CONFLICT (county) DO UPDATE SET geojson=:g"), {"n": str(name).title(), "g": json.dumps(f)})
            count += 1
        c.commit()
    return {"ok": True, "seeded": count, "source": KENYA_GEOJSON_URLS[0]}

@api.get("/geojson")
def geojson():
    with engine.connect() as c:
        rows = c.execute(text("SELECT geojson FROM cm_geojson")).fetchall()
    feats = [json.loads(r[0]) if isinstance(r[0], str) else r[0] for r in rows]
    return {"type": "FeatureCollection", "features": feats}

# --- API: DATASETS / INDICATORS ---
@api.get("/datasets")
def list_datasets():
    with engine.connect() as c:
        rows = c.execute(text("SELECT name, category, source, source_url, period, row_count, status FROM cm_datasets ORDER BY created_at DESC")).fetchall()
    return [{"name": r[0], "category": r[1], "source": r[2], "source_url": r[3], "period": r[4], "rows": r[5], "status": r[6]} for r in rows]

@api.get("/indicators")
def indicators(indicator: str = ""):
    with engine.connect() as c:
        rows = c.execute(text("SELECT county, indicator, value, unit, source, source_url, period FROM cm_indicators WHERE LOWER(indicator)=LOWER(:i) ORDER BY county"), {"i": indicator}).fetchall()
    return [{"county": r[0], "indicator": r[1], "value": r[2], "unit": r[3], "source": r[4], "source_url": r[5], "period": r[6]} for r in rows]

@api.post("/compare")
async def compare(request: Request):
    body = await request.json()
    counties = body.get("counties", [])
    ind = body.get("indicator", "")
    if not counties:
        return {"indicator": ind, "results": [], "note": "No counties requested."}
    placeholders = ", ".join([f":c{i}" for i in range(len(counties))])
    params = {"i": ind}
    for i, cn in enumerate(counties):
        params[f"c{i}"] = cn
    with engine.connect() as c:
        rows = c.execute(text(f"SELECT county, value, unit, source, source_url, period FROM cm_indicators WHERE LOWER(indicator)=LOWER(:i) AND county IN ({placeholders})"), params).fetchall()
    return {"indicator": ind, "results": [{"county": r[0], "value": r[1], "unit": r[2], "source": r[3], "source_url": r[4], "period": r[5]} for r in rows], "note": "Only counties with a real observation for this indicator are shown."}

@api.get("/export/indicators.csv")
def export_csv(indicator: str = ""):
    with engine.connect() as c:
        rows = c.execute(text("SELECT county, indicator, value, unit, source, source_url, period FROM cm_indicators WHERE LOWER(indicator)=LOWER(:i)"), {"i": indicator}).fetchall()
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["county", "indicator", "value", "unit", "source", "source_url", "period", "export_note"])
    for r in rows:
        w.writerow([*r, "Source as recorded in cm_indicators - verify before client use"])
    return StreamingResponse(io.BytesIO(out.getvalue().encode()), media_type="text/csv", headers={"Content-Disposition": f"attachment; filename=indicators_{indicator}.csv"})

@api.post("/datasets/upload")
async def upload_dataset(request: Request, name: str = Form(...), category: str = Form("custom"), source_name: str = Form(""), source_url: str = Form(""), reference_period: str = Form(""), description: str = Form(""), file: UploadFile = File(...)):
    user = _user(request)
    ws = _ws_id(request, user)
    data = await file.read()
    fname = (file.filename or "").lower()
    rows_ingested = 0
    with engine.connect() as c:
        c.execute(text("INSERT INTO cm_datasets (name, category, source, source_url, period, description, workspace_id, row_count, status) VALUES (:n,:cat,:s,:u,:p,:d,:w,0,'processing')"), {"n": name, "cat": category, "s": source_name, "u": source_url, "p": reference_period, "d": description, "w": ws})
        c.commit()
        if fname.endswith(".csv"):
            reader = csv.DictReader(io.StringIO(data.decode("utf-8", errors="ignore")))
            for row in reader:
                low = {k.lower().strip(): v for k, v in row.items() if k}
                county = low.get("county") or low.get("county_name")
                ind = low.get("indicator") or low.get("indicator_name")
                val = low.get("value") or low.get("numeric_value")
                if not county or not ind:
                    continue
                try:
                    val_f = float(str(val).replace(",", ""))
                except Exception:
                    continue
                c.execute(text("INSERT INTO cm_indicators (county, indicator, value, unit, source, source_url, period, dataset_name) VALUES (:c,:i,:v,:u,:s,:su,:p,:d)"), {"c": county, "i": ind, "v": val_f, "u": low.get("unit", ""), "s": source_name, "su": source_url, "p": reference_period, "d": name})
                rows_ingested += 1
        elif fname.endswith(".geojson") or fname.endswith(".json"):
            gj = json.loads(data.decode())
            for f in gj.get("features", []):
                c.execute(text("INSERT INTO cm_geojson (county, geojson) VALUES (:n,:g) ON CONFLICT (county) DO UPDATE SET geojson=:g"), {"n": (f.get("properties", {}).get("name") or "Imported"), "g": json.dumps(f)})
                rows_ingested += 1
        c.execute(text("UPDATE cm_datasets SET row_count=:r, status='completed' WHERE name=:n"), {"r": rows_ingested, "n": name})
        c.commit()
    return {"ok": True, "rows": rows_ingested, "dataset": name, "source": source_name, "source_url": source_url}

# --- API: BUSINESSES / RISKS / SAVED MAPS ---
@api.get("/businesses")
def businesses(county: str = ""):
    q = "SELECT name, brand, category, county, latitude, longitude, source FROM cm_businesses"
    params = {}
    if county:
        q += " WHERE LOWER(county)=LOWER(:c)"
        params["c"] = county
    q += " ORDER BY name LIMIT 500"
    with engine.connect() as c:
        rows = c.execute(text(q), params).fetchall()
    return [{"name": r[0], "brand": r[1], "category": r[2], "county": r[3], "latitude": r[4], "longitude": r[5], "source": r[6]} for r in rows]

@api.get("/risks")
def list_risks():
    with engine.connect() as c:
        rows = c.execute(text("SELECT county, risk_type, likelihood, impact, likelihood*impact as score, mitigation, evidence FROM cm_risks ORDER BY score DESC")).fetchall()
    return [{"county": r[0], "risk_type": r[1], "likelihood": r[2], "impact": r[3], "score": r[4], "mitigation": r[5], "evidence": r[6]} for r in rows]

@api.post("/risks")
async def create_risk(request: Request):
    body = await request.json()
    score = int(body["likelihood"]) * int(body["impact"])
    with engine.connect() as c:
        c.execute(text("INSERT INTO cm_risks (county, risk_type, likelihood, impact, score, mitigation, evidence) VALUES (:c,:t,:l,:i,:s,:m,:e)"), {"c": body["county_name"], "t": body["risk_type"], "l": int(body["likelihood"]), "i": int(body["impact"]), "s": score, "m": body.get("mitigation", ""), "e": body.get("evidence", "")})
        c.commit()
    return {"ok": True, "score": score}

@api.post("/saved-maps")
async def save_map(request: Request):
    body = await request.json()
    with engine.connect() as c:
        c.execute(text("INSERT INTO cm_saved_maps (name, config) VALUES (:n,:c)"), {"n": body["name"], "c": json.dumps(body["config"])})
        c.commit()
    return {"ok": True}

# --- REAL LIVE DATA: OSM Overpass + World Bank + Open-Meteo + Nominatim ---
@api.get("/live/sources")
def live_sources():
    return {"ok": True, "sources": SOURCES, "note": "KNBS / CRA / CoG have no free JSON API. They are upload-only - see /live/governance."}

@api.get("/live/geocode")
def live_geocode(q: str = "Nairobi"):
    try:
        import urllib.parse
        url = f"{SOURCES['nominatim']}?{urllib.parse.urlencode({'q': q, 'countrycodes': 'ke', 'format': 'json', 'limit': 5})}"
        req = urllib.request.Request(url, headers={"User-Agent": "EvidLens-CountyMapper/1.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())
        return {"ok": True, "query": q, "source": SOURCES["nominatim"], "source_url": url, "results": [
            {"name": d.get("display_name"), "latitude": float(d["lat"]), "longitude": float(d["lon"]), "type": d.get("type")}
            for d in data
        ]}
    except Exception as e:
        return {"error": "geocode_failed", "detail": str(e), "source": SOURCES["nominatim"]}

@api.get("/live/governance")
def live_governance():
    return {
        "ok": True,
        "note": "No official CRA/CoG JSON API. Upload a CSV with columns county,indicator,value,unit and set source_name=CRA / CoG + source_url below.",
        "sources": [
            {"name": "Commission on Revenue Allocation", "source_url": SOURCES["cra"]},
            {"name": "Council of Governors", "source_url": SOURCES["cog"]},
            {"name": "KNBS Census 2019 Vol 1", "source_url": SOURCES["knbs_census_2019"]},
        ],
    }

@api.get("/live/infrastructure")
def live_infrastructure(county: str = "Nairobi", amenity: str = "school"):
    q = f'[out:json][timeout:25];area["name"="{county}"]["admin_level"="4"]->.a;(node["amenity"="{amenity}"](area.a);way["amenity"="{amenity}"](area.a););out center 50;'
    try:
        req = urllib.request.Request(SOURCES["overpass"], data=q.encode(), headers={"Content-Type": "text/plain"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode())
        pts = []
        for el in data.get("elements", [])[:100]:
            lat = el.get("lat") or (el.get("center") or {}).get("lat")
            lon = el.get("lon") or (el.get("center") or {}).get("lon")
            if lat and lon:
                pts.append({"name": el.get("tags", {}).get("name", amenity), "latitude": lat, "longitude": lon, "source": "OpenStreetMap Overpass"})
        return {"county": county, "amenity": amenity, "count": len(pts), "source": SOURCES["overpass"], "results": pts}
    except Exception as e:
        return {"error": "overpass_failed", "detail": str(e)}

@api.get("/live/world-bank")
def live_world_bank(indicator: str = "SP.POP.TOTL"):
    try:
        with urllib.request.urlopen(f"{SOURCES['world_bank_base']}/{indicator}?format=json&per_page=10&date=2015:2024", timeout=15) as resp:
            data = json.loads(resp.read().decode())
        vals = [{"year": d.get("date"), "value": d.get("value")} for d in data[1] if d.get("value") is not None]
        return {"indicator": indicator, "country": "Kenya", "source": "World Bank API", "source_url": f"{SOURCES['world_bank_base']}/{indicator}", "values": vals}
    except Exception as e:
        return {"error": "world_bank_failed", "detail": str(e)}

@api.get("/live/weather")
def live_weather(lat: float = -1.2921, lon: float = 36.8219):
    try:
        with urllib.request.urlopen(f"{SOURCES['open_meteo']}?latitude={lat}&longitude={lon}&current=temperature_2m,precipitation,relative_humidity_2m", timeout=10) as resp:
            data = json.loads(resp.read().decode())
        return {"source": "Open-Meteo", "source_url": SOURCES["open_meteo"], "current": data.get("current", {}), "coordinates": {"lat": lat, "lon": lon}}
    except Exception as e:
        return {"error": "weather_failed", "detail": str(e)}

@api.post("/ai/summary")
async def ai_summary(request: Request):
    body = await request.json() or {}
    county = body.get("county", "")
    with engine.connect() as c:
        inds = c.execute(text("SELECT indicator, value, unit, source, source_url, period FROM cm_indicators WHERE LOWER(county)=LOWER(:n) LIMIT 20"), {"n": county}).fetchall() if county else []
        ds = c.execute(text("SELECT name, category, source, source_url, period, row_count FROM cm_datasets ORDER BY created_at DESC LIMIT 10")).fetchall()
    evidence = {"county": county, "indicators": [{"indicator": r[0], "value": r[1], "unit": r[2], "source": r[3], "source_url": r[4], "period": r[5]} for r in inds], "datasets": [{"name": r[0], "category": r[1], "source": r[2], "source_url": r[3], "period": r[4], "rows": r[5]} for r in ds]}
    try:
        import os
        if os.getenv("OPENAI_API_KEY"):
            from openai import OpenAI
            client = OpenAI()
            prompt = f"Summarise ONLY using this evidence. Do not invent numbers. Cite source+period for every claim. Evidence: {json.dumps(evidence)[:6000]}"
            resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role": "user", "content": prompt}], max_tokens=800)
            return {"summary": resp.choices[0].message.content, "evidence": evidence, "model": "gpt-4o-mini", "grounded": True}
    except Exception as e:
        print(f"AI fallback: {e}")
    lines = [f"Evidence summary for {county or 'Kenya'} - {len(evidence['indicators'])} indicator observations, {len(evidence['datasets'])} datasets."]
    for it in evidence["indicators"][:10]:
        lines.append(f"- {it['indicator']}: {it['value']} {it['unit']} (Source: {it['source']}, Period: {it['period']})")
    lines.append("No conclusion is drawn where data is missing. Add a dataset to expand coverage.")
    return {"summary": "\n".join(lines), "evidence": evidence, "grounded": True, "model": "evidence-template (no LLM key configured)"}

@api.post("/opportunities")
async def create_opportunity(request: Request):
    b = await request.json()
    with engine.connect() as c:
        c.execute(text("CREATE TABLE IF NOT EXISTS cm_opportunities (id SERIAL PRIMARY KEY, county VARCHAR, sector VARCHAR, title TEXT, score FLOAT, evidence TEXT, created_at TIMESTAMP DEFAULT NOW())"))
        c.execute(text("INSERT INTO cm_opportunities (county, sector, title, score, evidence) VALUES (:c,:s,:t,:sc,:e)"), {"c": b.get("county",""), "s": b.get("sector",""), "t": b.get("title",""), "sc": float(b.get("score",0)), "e": json.dumps(b.get("evidence",{}))})
        c.commit()
    return {"ok": True}
@api.get("/opportunities")
def list_opportunities():
    with engine.connect() as c:
        r = c.execute(text("SELECT county, sector, title, score, evidence FROM cm_opportunities ORDER BY score DESC LIMIT 50")).fetchall()
    return [{"county": x[0], "sector": x[1], "title": x[2], "score": x[3], "evidence": x[4]} for x in r]
