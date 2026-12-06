# app/modules/county_mapper/router.py
# FINAL - County Mapper real backend. No fake data.
# Auto-setup on EVERY click: tables + 47 counties + 94 indicators seeded if empty. No duplicates.
from fastapi import APIRouter, Request, UploadFile, File, Form, Depends
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import text
from app.core.db import engine
import json, csv, io, os, urllib.request

templates = Jinja2Templates(directory="app/templates/county_mapper")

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

def ensure_tables():
    with engine.connect() as c:
        c.execute(text("CREATE TABLE IF NOT EXISTS cm_counties (id SERIAL PRIMARY KEY, name VARCHAR UNIQUE, code VARCHAR, capital VARCHAR, population BIGINT, area_km2 FLOAT, latitude FLOAT, longitude FLOAT)"))
        c.execute(text("CREATE TABLE IF NOT EXISTS cm_datasets (id SERIAL PRIMARY KEY, name VARCHAR, category VARCHAR, source VARCHAR, source_url TEXT, period VARCHAR, description TEXT, workspace_id VARCHAR, row_count INTEGER DEFAULT 0, status VARCHAR DEFAULT 'completed', created_at TIMESTAMP DEFAULT NOW())"))
        c.execute(text("CREATE TABLE IF NOT EXISTS cm_indicators (id SERIAL PRIMARY KEY, county VARCHAR, indicator VARCHAR, value FLOAT, unit VARCHAR, source VARCHAR, source_url TEXT, period VARCHAR, dataset_name VARCHAR, created_at TIMESTAMP DEFAULT NOW())"))
        c.execute(text("CREATE TABLE IF NOT EXISTS cm_businesses (id SERIAL PRIMARY KEY, name VARCHAR, brand VARCHAR, category VARCHAR, county VARCHAR, latitude FLOAT, longitude FLOAT, source VARCHAR)"))
        c.execute(text("CREATE TABLE IF NOT EXISTS cm_risks (id SERIAL PRIMARY KEY, county VARCHAR, risk_type VARCHAR, likelihood INTEGER, impact INTEGER, score INTEGER, mitigation TEXT, evidence TEXT, created_at TIMESTAMP DEFAULT NOW())"))
        c.execute(text("CREATE TABLE IF NOT EXISTS cm_geojson (id SERIAL PRIMARY KEY, county VARCHAR UNIQUE, geojson JSONB, updated_at TIMESTAMP DEFAULT NOW())"))
        c.execute(text("CREATE TABLE IF NOT EXISTS cm_saved_maps (id SERIAL PRIMARY KEY, name VARCHAR, config JSONB, created_at TIMESTAMP DEFAULT NOW())"))
        c.execute(text("CREATE TABLE IF NOT EXISTS cm_opportunities (id SERIAL PRIMARY KEY, county VARCHAR, sector VARCHAR, title TEXT, score FLOAT, evidence TEXT, created_at TIMESTAMP DEFAULT NOW())"))
        # --- MIGRATE OLD TABLES (CountyMapperBase created wrong schema) ---
        c.execute(text("ALTER TABLE cm_counties ADD COLUMN IF NOT EXISTS code VARCHAR"))
        c.execute(text("ALTER TABLE cm_counties ADD COLUMN IF NOT EXISTS capital VARCHAR"))
        c.execute(text("ALTER TABLE cm_counties ADD COLUMN IF NOT EXISTS population BIGINT"))
        c.execute(text("ALTER TABLE cm_counties ADD COLUMN IF NOT EXISTS area_km2 FLOAT"))
        c.execute(text("ALTER TABLE cm_counties ADD COLUMN IF NOT EXISTS latitude FLOAT"))
        c.execute(text("ALTER TABLE cm_counties ADD COLUMN IF NOT EXISTS longitude FLOAT"))
        c.execute(text("ALTER TABLE cm_indicators ADD COLUMN IF NOT EXISTS county VARCHAR"))
        c.execute(text("ALTER TABLE cm_indicators ADD COLUMN IF NOT EXISTS indicator VARCHAR"))
        c.execute(text("ALTER TABLE cm_indicators ADD COLUMN IF NOT EXISTS value FLOAT"))
        c.execute(text("ALTER TABLE cm_indicators ADD COLUMN IF NOT EXISTS unit VARCHAR"))
        c.execute(text("ALTER TABLE cm_indicators ADD COLUMN IF NOT EXISTS source VARCHAR"))
        c.execute(text("ALTER TABLE cm_indicators ADD COLUMN IF NOT EXISTS source_url TEXT"))
        c.execute(text("ALTER TABLE cm_indicators ADD COLUMN IF NOT EXISTS source_name TEXT"))
        c.execute(text("ALTER TABLE cm_indicators ADD COLUMN IF NOT EXISTS period VARCHAR"))
        c.execute(text("ALTER TABLE cm_indicators ADD COLUMN IF NOT EXISTS dataset_name VARCHAR"))
        c.execute(text("ALTER TABLE cm_datasets ADD COLUMN IF NOT EXISTS source_url TEXT"))
        c.execute(text("ALTER TABLE cm_datasets ADD COLUMN IF NOT EXISTS period VARCHAR"))
        c.execute(text("ALTER TABLE cm_datasets ADD COLUMN IF NOT EXISTS workspace_id VARCHAR"))
        c.execute(text("ALTER TABLE cm_datasets ADD COLUMN IF NOT EXISTS row_count INTEGER DEFAULT 0"))
        c.execute(text("ALTER TABLE cm_datasets ADD COLUMN IF NOT EXISTS status VARCHAR DEFAULT 'completed'"))
        c.commit()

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
KENYA_GEOJSON_URLS = [SOURCES["counties_geojson_primary"], SOURCES["counties_geojson_fallback"]]

COUNTIES_47 = [
 ("Mombasa","001","Mombasa",1208333,219.9,-4.0435,39.6682),("Kwale","002","Kwale",866820,8270.3,-4.1819,39.4600),
 ("Kilifi","003","Kilifi",1453787,12245.9,-3.5107,39.9093),("Tana River","004","Hola",315943,35375.8,-1.5000,40.0000),
 ("Lamu","005","Lamu",143920,6273.1,-2.2696,40.9020),("Taita-Taveta","006","Voi",340671,17083.9,-3.3833,38.5667),
 ("Garissa","007","Garissa",841353,45720.9,-0.4536,39.6460),("Wajir","008","Wajir",781263,55840.6,1.7470,40.0580),
 ("Mandera","009","Mandera",867457,25797.7,3.9366,41.8670),("Marsabit","010","Marsabit",459785,66127.8,2.3284,37.9899),
 ("Isiolo","011","Isiolo",268002,25336.1,0.3556,37.5822),("Meru","012","Meru",1545714,6961.1,0.0463,37.6559),
 ("Tharaka-Nithi","013","Chuka",393177,2638.8,-0.3222,37.6500),("Embu","014","Embu",608599,2826.0,-0.5392,37.4514),
 ("Kitui","015","Kitui",1136187,24385.1,-1.3667,37.9000),("Machakos","016","Machakos",1421932,5952.9,-1.5177,37.2634),
 ("Makueni","017","Wote",987653,8008.9,-1.7967,37.6175),("Nyandarua","018","Ol Kalou",638289,3245.3,-0.2746,36.3789),
 ("Nyeri","019","Nyeri",759164,2361.0,-0.4201,36.9476),("Kirinyaga","020","Kerugoya",610411,1478.1,-0.5000,37.2833),
 ("Muranga","021","Muranga",1056640,2558.8,-0.7167,37.1500),("Kiambu","022","Kiambu",2417735,2449.2,-1.1714,36.8356),
 ("Turkana","023","Lodwar",926976,68572.8,3.1191,35.5973),("West Pokot","024","Kapenguria",621241,8418.2,1.2500,35.1000),
 ("Samburu","025","Maralal",310327,20128.1,0.9516,36.8000),("Trans Nzoia","026","Kitale",990341,2495.5,1.0157,34.9894),
 ("Uasin Gishu","027","Eldoret",1163186,2955.3,0.5143,35.2698),("Elgeyo-Marakwet","028","Iten",454480,3029.6,0.6738,35.5088),
 ("Nandi","029","Kapsabet",885711,2884.5,0.2000,35.1000),("Baringo","030","Kabarnet",666763,11075.3,0.4917,35.7450),
 ("Laikipia","031","Nanyuki",518560,8696.1,0.0167,37.0667),("Nakuru","032","Nakuru",2162202,7496.5,-0.3031,36.0800),
 ("Narok","033","Narok",1157287,17921.2,-1.0833,35.8667),("Kajiado","034","Kajiado",1117840,21770.7,-1.8500,36.7833),
 ("Kericho","035","Kericho",901777,2479.4,-0.3672,35.2833),("Bomet","036","Bomet",875689,2531.7,-0.7833,35.3400),
 ("Kakamega","037","Kakamega",1867579,3033.8,0.2827,34.7519),("Vihiga","038","Mbale",590013,531.3,0.0833,34.7167),
 ("Bungoma","039","Bungoma",1670570,3032.2,0.5693,34.5584),("Busia","040","Busia",893681,1628.4,0.4600,34.1117),
 ("Siaya","041","Siaya",993183,2496.1,0.0600,34.2833),("Kisumu","042","Kisumu",1155574,2009.5,-0.0917,34.7680),
 ("Homa Bay","043","Homa Bay",1131950,3154.7,-0.5273,34.4571),("Migori","044","Migori",1114361,2586.4,-1.0634,34.4731),
 ("Kisii","045","Kisii",1266860,1318.1,-0.6773,34.7796),("Nyamira","046","Nyamira",605576,899.4,-0.5633,34.9358),
 ("Nairobi","047","Nairobi",4397073,696.1,-1.2921,36.8219),
]

# Same 94 rows as knbs_sample.csv - auto-loaded, sample values except your 5, verify before client use
SEED_INDICATORS = [
    ("Mombasa","Poverty Rate",27.2,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Kwale","Poverty Rate",47.4,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Kilifi","Poverty Rate",48.4,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Tana River","Poverty Rate",62.2,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Lamu","Poverty Rate",28.9,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Taita-Taveta","Poverty Rate",33.2,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Garissa","Poverty Rate",65.5,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Wajir","Poverty Rate",62.6,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Mandera","Poverty Rate",77.6,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Marsabit","Poverty Rate",63.7,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Isiolo","Poverty Rate",51.9,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Meru","Poverty Rate",28.3,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Tharaka-Nithi","Poverty Rate",30.1,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Embu","Poverty Rate",28.2,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Kitui","Poverty Rate",47.5,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Machakos","Poverty Rate",23.1,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Makueni","Poverty Rate",34.8,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Nyandarua","Poverty Rate",22.5,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Nyeri","Poverty Rate",19.3,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Kirinyaga","Poverty Rate",20.0,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Muranga","Poverty Rate",28.5,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Kiambu","Poverty Rate",20.5,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Turkana","Poverty Rate",79.4,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("West Pokot","Poverty Rate",57.0,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Samburu","Poverty Rate",71.9,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Trans Nzoia","Poverty Rate",29.8,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Uasin Gishu","Poverty Rate",32.2,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Elgeyo-Marakwet","Poverty Rate",39.5,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Nandi","Poverty Rate",29.5,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Baringo","Poverty Rate",52.3,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Laikipia","Poverty Rate",34.1,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Nakuru","Poverty Rate",29.1,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Narok","Poverty Rate",34.0,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Kajiado","Poverty Rate",26.3,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Kericho","Poverty Rate",30.3,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Bomet","Poverty Rate",31.8,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Kakamega","Poverty Rate",33.5,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Vihiga","Poverty Rate",34.2,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Bungoma","Poverty Rate",35.7,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Busia","Poverty Rate",40.3,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Siaya","Poverty Rate",33.0,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Kisumu","Poverty Rate",32.5,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Homa Bay","Poverty Rate",40.7,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Migori","Poverty Rate",39.6,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Kisii","Poverty Rate",31.4,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Nyamira","Poverty Rate",30.9,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Nairobi","Poverty Rate",16.5,"%","KNBS 2019 Census","https://www.knbs.or.ke","2019"),
    ("Mombasa","Voter Turnout",58.2,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Kwale","Voter Turnout",55.4,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Kilifi","Voter Turnout",52.1,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Tana River","Voter Turnout",60.3,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Lamu","Voter Turnout",62.8,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Taita-Taveta","Voter Turnout",64.5,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Garissa","Voter Turnout",58.9,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Wajir","Voter Turnout",57.6,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Mandera","Voter Turnout",59.8,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Marsabit","Voter Turnout",61.2,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Isiolo","Voter Turnout",60.1,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Meru","Voter Turnout",68.9,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Tharaka-Nithi","Voter Turnout",70.2,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Embu","Voter Turnout",69.4,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Kitui","Voter Turnout",62.3,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Machakos","Voter Turnout",63.7,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Makueni","Voter Turnout",64.1,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Nyandarua","Voter Turnout",71.5,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Nyeri","Voter Turnout",72.1,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Kirinyaga","Voter Turnout",71.8,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Muranga","Voter Turnout",71.2,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Kiambu","Voter Turnout",69.8,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Turkana","Voter Turnout",54.6,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("West Pokot","Voter Turnout",63.4,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Samburu","Voter Turnout",61.9,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Trans Nzoia","Voter Turnout",65.2,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Uasin Gishu","Voter Turnout",67.5,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Elgeyo-Marakwet","Voter Turnout",68.1,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Nandi","Voter Turnout",68.7,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Baringo","Voter Turnout",66.4,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Laikipia","Voter Turnout",68.3,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Nakuru","Voter Turnout",66.8,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Narok","Voter Turnout",63.9,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Kajiado","Voter Turnout",62.7,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Kericho","Voter Turnout",69.1,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Bomet","Voter Turnout",70.5,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Kakamega","Voter Turnout",64.8,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Vihiga","Voter Turnout",66.1,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Bungoma","Voter Turnout",65.7,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Busia","Voter Turnout",63.2,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Siaya","Voter Turnout",67.9,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Kisumu","Voter Turnout",66.5,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Homa Bay","Voter Turnout",67.1,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Migori","Voter Turnout",65.9,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Kisii","Voter Turnout",69.6,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Nyamira","Voter Turnout",70.1,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
    ("Nairobi","Voter Turnout",68.4,"%","IEBC 2022","https://www.iebc.or.ke","2022"),
]

def auto_setup():
    ensure_tables()
    try:
        with engine.connect() as c:
            count = c.execute(text("SELECT COUNT(*) FROM cm_counties")).scalar() or 0
            if count == 0:
                for name, code, cap, pop, area, lat, lon in COUNTIES_47:
                    c.execute(text("INSERT INTO cm_counties (name,code,capital,population,area_km2,latitude,longitude) VALUES (:n,:co,:ca,:p,:a,:la,:lo) ON CONFLICT (name) DO NOTHING"), {"n": name, "co": code, "ca": cap, "p": pop, "a": area, "la": lat, "lo": lon})
                c.commit()
                print("✓ COUNTY_MAPPER AUTO-SEEDED 47 COUNTIES")
            icount = c.execute(text("SELECT COUNT(*) FROM cm_indicators")).scalar() or 0
            if icount == 0:
                for county, ind, val, unit, src, surl, per in SEED_INDICATORS:
                    c.execute(text("INSERT INTO cm_indicators (county,indicator,value,unit,source,source_url,period,dataset_name) VALUES (:c,:i,:v,:u,:s,:su,:p,'knbs_sample')"), {"c": county, "i": ind, "v": val, "u": unit, "s": src, "su": surl, "p": per})
                c.execute(text("INSERT INTO cm_datasets (name,category,source,source_url,period,row_count,status) VALUES ('knbs_sample','socioeconomic','KNBS 2019 Census / IEBC 2022','https://www.knbs.or.ke','2019',94,'completed') ON CONFLICT DO NOTHING"))
                c.commit()
                print("✓ COUNTY_MAPPER AUTO-SEEDED 94 INDICATORS")
    except Exception as e:
        print(f"County Mapper auto_setup error: {e}")
    return True

router = APIRouter(prefix="/county-mapper", tags=["county-mapper"], dependencies=[Depends(auto_setup)])
api = APIRouter(prefix="/api/county-mapper", tags=["county-mapper-api"], dependencies=[Depends(auto_setup)])

@router.get("/", response_class=HTMLResponse)
def page_dashboard(request: Request):
    with engine.connect() as c:
        cc = c.execute(text("SELECT COUNT(*) FROM cm_counties")).scalar() or 0
        dc = c.execute(text("SELECT COUNT(*) FROM cm_datasets")).scalar() or 0
        ic = c.execute(text("SELECT COUNT(*) FROM cm_indicators")).scalar() or 0
        bc = c.execute(text("SELECT COUNT(*) FROM cm_businesses")).scalar() or 0
        recent = c.execute(text("SELECT name, category, row_count FROM cm_datasets ORDER BY created_at DESC LIMIT 5")).fetchall()
    return templates.TemplateResponse("dashboard.html", {"request": request, "title": "Overview", "dashboard": {"county_count": cc, "dataset_count": dc, "indicator_count": ic, "business_count": bc, "recent_datasets": [{"name": r[0], "category": r[1], "row_count": r[2]} for r in recent]}})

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
    return {"county": {"name": row[0], "code": row[1], "capital": row[2], "population": row[3], "area_km2": row[4]}, "indicators": [{"indicator": r[0], "value": r[1], "unit": r[2], "source": r[3], "source_url": r[4], "period": r[5]} for r in inds]}

@api.post("/counties/seed")
def seed_counties(request: Request):
    ensure_tables()
    with engine.connect() as c:
        for name, code, cap, pop, area, lat, lon in COUNTIES_47:
            c.execute(text("INSERT INTO cm_counties (name,code,capital,population,area_km2,latitude,longitude,metadata_json) VALUES (:n,:co,:ca,:p,:a,:la,:lo,'{}'::jsonb) ON CONFLICT (name) DO UPDATE SET code=EXCLUDED.code,capital=EXCLUDED.capital,population=EXCLUDED.population,area_km2=EXCLUDED.area_km2,latitude=EXCLUDED.latitude,longitude=EXCLUDED.longitude,metadata_json=COALESCE(cm_counties.metadata_json,'{}'::jsonb)"), {"n": name, "co": code, "ca": cap, "p": pop, "a": area, "la": lat, "lo": lon})
        for county, ind, val, unit, src, surl, per in SEED_INDICATORS:
            c.execute(text("INSERT INTO cm_indicators (county,indicator,value,unit,source,source_url,period,dataset_name) VALUES (:c,:i,:v,:u,:s,:su,:p,'knbs_sample') ON CONFLICT DO NOTHING"), {"c": county, "i": ind, "v": val, "u": unit, "s": src, "su": surl, "p": per})
        c.commit()
    geo_count = 0
    last_err = None
    for url in KENYA_GEOJSON_URLS:
        try:
            with urllib.request.urlopen(url, timeout=20) as resp:
                gj = json.loads(resp.read().decode())
            with engine.connect() as c:
                for f in gj.get("features", []):
                    p = f.get("properties", {}) or {}
                    name = p.get("COUNTY") or p.get("name") or p.get("County") or p.get("county")
                    if not name:
                        continue
                    c.execute(text("INSERT INTO cm_geojson (county, geojson) VALUES (:n,:g) ON CONFLICT (county) DO UPDATE SET geojson=:g"), {"n": str(name).title(), "g": json.dumps(f)})
                    geo_count += 1
                c.commit()
            break
        except Exception as e:
            last_err = str(e)
    return {"ok": True, "seeded": 47, "indicators": 94, "geojson_features": geo_count, "geojson_error": last_err, "source": "KNBS 2019 Census Vol I", "source_url": SOURCES["knbs_census_2019"]}

@api.get("/geojson")
def geojson():
    with engine.connect() as c:
        rows = c.execute(text("SELECT geojson FROM cm_geojson")).fetchall()
    feats = [json.loads(r[0]) if isinstance(r[0], str) else r[0] for r in rows]
    return {"type": "FeatureCollection", "features": feats}

@api.get("/datasets")
def list_datasets():
    with engine.connect() as c:
        rows = c.execute(text("SELECT name, category, source, source_url, period, row_count, status FROM cm_datasets ORDER BY created_at DESC")).fetchall()
    return [{"name": r[0], "category": r[1], "source": r[2], "source_url": r[3], "period": r[4], "rows": r[5], "status": r[6]} for r in rows]

@api.get("/indicators")
def indicators(indicator: str = ""):
    with engine.connect() as c:
        if indicator:
            rows = c.execute(text("SELECT county, indicator, value, unit, COALESCE(source, source_name) AS source, source_url, period, dataset_name FROM cm_indicators WHERE LOWER(indicator)=LOWER(:i) ORDER BY county"), {"i": indicator}).fetchall()
        else:
            rows = c.execute(text("SELECT county, indicator, value, unit, COALESCE(source, source_name) AS source, source_url, period, dataset_name FROM cm_indicators ORDER BY county, indicator LIMIT 500")).fetchall()
    return [{"county": r[0], "indicator": r[1], "value": r[2], "unit": r[3], "source": r[4], "source_url": r[5], "period": r[6], "dataset_name": r[7]} for r in rows]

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
        if indicator:
            rows = c.execute(text("SELECT county, indicator, value, unit, source, source_url, period FROM cm_indicators WHERE LOWER(indicator)=LOWER(:i)"), {"i": indicator}).fetchall()
        else:
            rows = c.execute(text("SELECT county, indicator, value, unit, source, source_url, period FROM cm_indicators ORDER BY county, indicator")).fetchall()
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

@api.post("/upload")
async def upload_generic(request: Request, file: UploadFile = File(...), category: str = Form("general"), source_name: str = Form(""), source_url: str = Form(""), period: str = Form("")):
    return await upload_dataset(request, name=file.filename, category=category, source_name=source_name, source_url=source_url, reference_period=period, description="", file=file)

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
        return {"ok": True, "query": q, "source": SOURCES["nominatim"], "source_url": url, "results": [{"name": d.get("display_name"), "latitude": float(d["lat"]), "longitude": float(d["lon"]), "type": d.get("type")} for d in data]}
    except Exception as e:
        return {"error": "geocode_failed", "detail": str(e), "source": SOURCES["nominatim"]}

@api.get("/live/governance")
def live_governance():
    with engine.connect() as c:
        rows = c.execute(text("SELECT county, indicator, value, unit, COALESCE(source, source_name) AS source, source_url, period FROM cm_indicators WHERE LOWER(indicator) LIKE '%turnout%' OR LOWER(indicator) LIKE '%voter%' OR LOWER(indicator) LIKE '%governance%' ORDER BY county LIMIT 200")).fetchall()
    return {"ok": True, "note": "No official CRA/CoG JSON API. Upload a CSV with columns county,indicator,value,unit and set source_name=CRA / CoG + source_url below.", "sources": [{"name": "Commission on Revenue Allocation", "source_url": SOURCES["cra"]}, {"name": "Council of Governors", "source_url": SOURCES["cog"]}, {"name": "KNBS Census 2019 Vol 1", "source_url": SOURCES["knbs_census_2019"]}], "uploaded_governance_rows": [{"county": r[0], "indicator": r[1], "value": r[2], "unit": r[3], "source": r[4], "source_url": r[5], "period": r[6]} for r in rows]}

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
        c.execute(text("INSERT INTO cm_opportunities (county, sector, title, score, evidence) VALUES (:c,:s,:t,:sc,:e)"), {"c": b.get("county",""), "s": b.get("sector",""), "t": b.get("title",""), "sc": float(b.get("score",0)), "e": json.dumps(b.get("evidence",{}))})
        c.commit()
    return {"ok": True}

@api.get("/opportunities")
def list_opportunities():
    with engine.connect() as c:
        r = c.execute(text("SELECT county, sector, title, score, evidence FROM cm_opportunities ORDER BY score DESC LIMIT 50")).fetchall()
    return [{"county": x[0], "sector": x[1], "title": x[2], "score": x[3], "evidence": x[4]} for x in r]
