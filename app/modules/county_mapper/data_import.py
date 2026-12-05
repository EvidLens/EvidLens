"""CSV, XLSX and GeoJSON import pipeline."""
import csv, io, json
from pathlib import Path
from sqlalchemy.orm import Session
from sqlalchemy import select
from .models import Dataset, Indicator, County, GeoFeature
from .gis_service import validate_geojson
from .constants import DATA_CATEGORIES
from .utils import safe_float
from fastapi import HTTPException

def import_dataset(db: Session, raw: bytes, filename: str, metadata: dict, user=None):
    suffix=Path(filename).suffix.lower()
    category=metadata.get("category","custom")
    if category not in DATA_CATEGORIES:
        raise HTTPException(422, "Invalid dataset category.")
    ds=Dataset(name=metadata["name"], category=category, description=metadata.get("description"),
        source_name=metadata.get("source_name"), source_url=metadata.get("source_url"),
        reference_period=metadata.get("reference_period"), created_by=str(getattr(user,"id","")) or None,
        workspace_id=str(getattr(user,"workspace_id","")) or None)
    db.add(ds); db.flush()
    imported=skipped=0; errors=[]
    if suffix in {".csv",".xlsx",".xls"}:
        rows=_read_tabular(raw,suffix)
        ds.columns_json=list(rows[0].keys()) if rows else []
        county_cache={c.name.lower():c.id for c in db.scalars(select(County)).all()}
        for n,row in enumerate(rows, start=2):
            county=(row.get("county") or row.get("county_name") or "").strip()
            indicator=(row.get("indicator") or row.get("metric") or "").strip()
            value=safe_float(row.get("value"))
            if not county or not indicator or value is None:
                skipped+=1
                if len(errors)<20: errors.append(f"Row {n}: requires county, indicator and numeric value.")
                continue
            cid=county_cache.get(county.lower())
            if not cid:
                skipped+=1
                if len(errors)<20: errors.append(f"Row {n}: county '{county}' is not in the county register.")
                continue
            db.add(Indicator(dataset_id=ds.id,county_id=cid,geography_name=county,
                geography_level=(row.get("geography_level") or "county").lower(),
                indicator=indicator,value=value,unit=row.get("unit"),category=category,
                source=row.get("source") or metadata.get("source_name"),
                reference_period=row.get("reference_period") or metadata.get("reference_period"),
                extra_json={k:v for k,v in row.items() if k not in {"county","county_name","indicator","metric","value","unit","source","reference_period","geography_level"}}))
            imported+=1
    else:
        obj=json.loads(raw.decode("utf-8-sig"))
        validate_geojson(obj)
        features=obj.get("features",[obj]) if obj.get("type")=="FeatureCollection" else [obj]
        for feature in features:
            props=feature.get("properties") or {}
            db.add(GeoFeature(dataset_id=ds.id,county_name=props.get("county"),name=props.get("name"),
                feature_type=feature.get("geometry",{}).get("type","feature"),
                geometry=feature["geometry"],properties=props))
            imported+=1
    ds.row_count=imported
    db.commit(); db.refresh(ds)
    return {"dataset_id":ds.id,"imported_rows":imported,"skipped_rows":skipped,"errors":errors}

def _read_tabular(raw,suffix):
    if suffix==".csv":
        text=raw.decode("utf-8-sig")
        return list(csv.DictReader(io.StringIO(text)))
    try:
        import pandas as pd
    except ImportError as exc:
        raise HTTPException(500,"Install pandas and openpyxl to import Excel files.") from exc
    frame=pd.read_excel(io.BytesIO(raw))
    frame=frame.where(frame.notna(),None)
    return frame.to_dict(orient="records")
