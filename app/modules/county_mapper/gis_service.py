"""GeoJSON validation and spatial helpers."""
import math
from .exceptions import ValidationFailure

def validate_geojson(data):
    if not isinstance(data, dict):
        raise ValidationFailure("GeoJSON must be a JSON object.")
    kind = data.get("type")
    if kind == "FeatureCollection":
        features = data.get("features", [])
        if not isinstance(features, list):
            raise ValidationFailure("FeatureCollection.features must be a list.")
        for feature in features:
            validate_geojson(feature)
    elif kind == "Feature":
        if not isinstance(data.get("geometry"), dict):
            raise ValidationFailure("Feature geometry is missing or invalid.")
        validate_geometry(data["geometry"])
    elif kind in {"Point","MultiPoint","LineString","MultiLineString","Polygon","MultiPolygon","GeometryCollection"}:
        validate_geometry(data)
    else:
        raise ValidationFailure("Unsupported GeoJSON type.")
    return data

def validate_geometry(geometry):
    kind = geometry.get("type")
    coords = geometry.get("coordinates")
    if kind == "GeometryCollection":
        for g in geometry.get("geometries", []):
            validate_geometry(g)
        return
    if kind not in {"Point","MultiPoint","LineString","MultiLineString","Polygon","MultiPolygon"} or coords is None:
        raise ValidationFailure("Invalid GeoJSON geometry.")
    def walk(value):
        if isinstance(value, (list, tuple)):
            if len(value) >= 2 and all(isinstance(x, (int,float)) for x in value[:2]):
                lon, lat = value[0], value[1]
                if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                    raise ValidationFailure("Coordinates must be valid longitude/latitude.")
            else:
                for item in value: walk(item)
    walk(coords)

def haversine_km(lat1, lon1, lat2, lon2):
    radius=6371.0088
    p1,p2=math.radians(lat1),math.radians(lat2)
    dp=math.radians(lat2-lat1); dl=math.radians(lon2-lon1)
    a=math.sin(dp/2)**2+math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*radius*math.asin(math.sqrt(a))
