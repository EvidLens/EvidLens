"""County Mapper constants and controlled vocabularies."""
KENYA_COUNTIES = [
" Mombasa","Kwale","Kilifi","Tana River","Lamu","Taita-Taveta","Garissa","Wajir","Mandera",
"Marsabit","Isiolo","Meru","Tharaka-Nithi","Embu","Kitui","Machakos","Makueni","Nyandarua",
"Nyeri","Kirinyaga","Murang'a","Kiambu","Turkana","West Pokot","Samburu","Trans Nzoia",
"Uasin Gishu","Elgeyo-Marakwet","Nandi","Baringo","Laikipia","Nakuru","Narok","Kajiado",
"Kericho","Bomet","Kakamega","Vihiga","Bungoma","Busia","Siaya","Kisumu","Homa Bay",
"Migori","Kisii","Nyamira","Nairobi"
]
KENYA_COUNTIES = [x.strip() for x in KENYA_COUNTIES]
GEOGRAPHY_LEVELS = ("county", "constituency", "ward", "location")
DATA_CATEGORIES = (
    "demographics","market","business","socioeconomic","political",
    "infrastructure","health","education","environment","custom"
)
ALLOWED_IMPORT_EXTENSIONS = {".csv", ".xlsx", ".xls", ".geojson", ".json"}
MAX_UPLOAD_BYTES = 25 * 1024 * 1024
