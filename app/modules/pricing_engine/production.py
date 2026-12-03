"""
EvidLens Price Oracle - Production Guides
Full Production Guide - structure for EVERY commodity.
Livestock (8 groups) + Crops (7 groups, all cash crops).
Buyer asks "when do I sell?" - this answers "when do you start, what do you feed, when do you sell".
No DB, no HTTP - pure knowledge.
"""
from typing import Optional

# ------------------------------------------------------------------
# 1. LIVESTOCK CATALOG - EXACT USER LIST
# ------------------------------------------------------------------
LIVESTOCK = {
    "cattle": {
        "label": "Cattle",
        "types": {
            "dairy_cattle": ["Friesian", "Ayrshire", "Jersey", "Guernsey", "Sahiwal", "Boran crosses"],
            "beef_cattle": ["Boran", "Sahiwal", "Zebu", "Charolais", "Hereford", "Angus", "Brahman"],
            "dual_purpose_cattle": ["Sahiwal", "Red Poll"],
            "indigenous_zebu": ["East African Zebu"],
        },
    },
    "goats": {
        "label": "Goats",
        "types": {
            "dairy_goats": ["Toggenburg", "Saanen", "Alpine", "German Alpine"],
            "meat_goats": ["Boer", "Galla", "Small East African Goat"],
            "dual_indigenous_goats": ["Small East African", "Galla"],
        },
    },
    "sheep": {
        "label": "Sheep",
        "types": {
            "wool_sheep": ["Merino", "Corriedale"],
            "meat_hair_sheep": ["Dorper", "Red Maasai", "Blackhead Persian", "Dorper crosses"],
            "indigenous_sheep": ["Red Maasai Sheep"],
        },
    },
    "pigs": {
        "label": "Pigs",
        "types": {
            "pigs": ["Large White", "Landrace", "Duroc", "Hampshire", "Large Black", "Indigenous / Local pigs"],
        },
    },
    "poultry": {
        "label": "Poultry",
        "types": {
            "layers": ["ISA Brown", "Hyline", "Lohmann"],
            "broilers": ["Cobb 500", "Ross 308", "Hubbard"],
            "kienyeji_chicken": ["Kienyeji / Indigenous Chicken"],
            "improved_kienyeji": ["Kenbro", "Kuroiler", "Rainbow Rooster"],
            "ducks": ["Pekin", "Muscovy", "Khaki Campbell"],
            "turkeys": ["Turkeys"],
            "geese": ["Geese"],
            "guinea_fowl": ["Guinea Fowl"],
            "quails": ["Quails"],
            "pigeons": ["Pigeons / Doves"],
        },
    },
    "bees": {
        "label": "Bees",
        "types": {
            "honey_bees": ["Apis mellifera scutellata"],
            "stingless_bees": ["Stingless Bees"],
        },
    },
    "fish": {
        "label": "Fish",
        "types": {
            "tilapia": ["Nile Tilapia"],
            "catfish": ["African Catfish / Clarias"],
            "rainbow_trout": ["Rainbow Trout"],
            "common_carp": ["Common Carp"],
            "mudfish": ["Mudfish / Lungfish"],
            "nile_perch": ["Nile Perch"],
            "dagaa": ["Dagaa / Omena"],
            "ornamental_fish": ["Ornamental Fish"],
        },
    },
    "rabbits": {
        "label": "Rabbits",
        "types": {
            "rabbits": ["New Zealand White", "California White", "Chinchilla", "Flemish Giant", "Angora"],
        },
    },
}

# ------------------------------------------------------------------
# 2. CROP CATALOG - EVERY cash crop in Kenya
# ------------------------------------------------------------------
CROPS = {
    "traditional_cash_crops": {
        "label": "The Big Traditional Cash Crops",
        "items": ["Tea", "Coffee", "Sugarcane", "Cotton", "Tobacco", "Sisal", "Pyrethrum", "Cashew Nuts", "Coconut", "Bixa / Annatto", "Wattle", "Kenaf"],
        "notes": {"Tea": "#1 export in Kenya", "Coffee": "Arabica, Robusta", "Coconut": "nuts, copra, oil", "Pyrethrum": "for insecticide", "Bixa / Annatto": "red dye", "Wattle": "tannin / bark"},
    },
    "fruits": {
        "label": "Fruits - Export & Local Sale",
        "items": ["Avocado", "Mango", "Banana", "Pineapple", "Passion Fruit", "Papaya / Pawpaw", "Citrus", "Dragon Fruit", "Guava", "Strawberries", "Grapes", "Apples", "Pears", "Plums", "Peaches", "Watermelon", "Cantaloupe / Melon", "Tamarind", "Jackfruit", "Custard Apple / Soursop", "Pomegranate"],
        "notes": {"Avocado": "Hass, Fuerte", "Banana": "dessert + cooking for market", "Passion Fruit": "yellow, purple", "Citrus": "Oranges, Lemons, Limes, Tangerines", "Apples": "Wambugu apples, growing in highlands", "Pears": "Pears, Plums, Peaches"},
    },
    "vegetables": {
        "label": "Vegetables - Horticulture Export",
        "items": ["French Beans", "Snow Peas / Sugar Snaps", "Runner Beans", "Garden Peas", "Broccoli", "Cauliflower", "Capsicum", "Tomatoes", "Bulb Onions", "Garlic", "Cabbages", "Kales / Sukuma", "Spinach", "Carrots", "Potatoes", "Sweet Potatoes", "Chillies", "Okra", "Eggplant / Aubergine", "Cucumber", "Courgette / Zucchini", "Lettuce", "Mushrooms", "Asparagus", "Baby Corn", "Butternut Squash"],
        "notes": {"Capsicum": "Bell Peppers / Hoho", "Tomatoes": "greenhouse + open field", "Cabbages": "Cabbages, Kales / Sukuma, Spinach - for market", "Potatoes": "Irish potatoes", "Chillies": "bird eye, cayenne"},
    },
    "flowers": {
        "label": "Flowers - Floriculture",
        "items": ["Roses", "Carnations", "Lilies", "Chrysanthemums", "Gypsophila", "Alstroemeria", "Orchids", "Sunflowers"],
        "notes": {"Roses": "#1 flower export", "Gypsophila": "Baby's Breath", "Sunflowers": "for cut flower"},
    },
    "nuts_oil_crops": {
        "label": "Nuts & Oil Crops",
        "items": ["Macadamia Nuts", "Groundnuts / Peanuts", "Sunflower", "Soybeans / Soya", "Sesame / Simsim", "Castor Oil", "Oil Palm", "Canola / Rapeseed", "Mustard Seed", "Moringa", "Jatropha"],
        "notes": {"Sunflower": "oil", "Moringa": "oil + leaves", "Jatropha": "biofuel"},
    },
    "spices_herbs_medicinal": {
        "label": "Spices, Herbs & Medicinal",
        "items": ["Chillies", "Ginger", "Turmeric", "Cardamom", "Black Pepper", "Cinnamon", "Cloves", "Vanilla", "Coriander / Dhania", "Basil", "Mint", "Rosemary", "Thyme", "Lemongrass", "Stevia", "Aloe Vera", "Neem", "Artemisia"],
        "notes": {"Chillies": "also spice", "Stevia": "sweetener", "Artemisia": "Wormwood - for malaria medicine"},
    },
    "grains_pulses": {
        "label": "Grains & Pulses Sold for Cash",
        "items": ["Maize", "Wheat", "Rice", "Barley", "Sorghum", "Millet", "Green Grams / Ndengu", "Cowpeas", "Pigeon Peas", "Beans", "Chickpeas", "Lentils"],
        "notes": {"Maize": "when grown for sale", "Rice": "Mwea, Ahero, Bura", "Barley": "for beer", "Sorghum": "for beer / flour", "Millet": "finger millet", "Beans": "kidney, haricot, dolichos"},
    },
}

# ------------------------------------------------------------------
# 2B. COUNTY ZONES - NO HARDCODED COUNTY IN GUIDES
# ------------------------------------------------------------------
COUNTY_ZONES = {
    "Highland Cool": ["Nyandarua","Nyeri","Kirinyaga","Murang'a","Kiambu","Nairobi","Nakuru","Kericho","Bomet","Uasin Gishu","Trans Nzoia","Elgeyo-Marakwet","Nandi","Kisii","Nyamira","Laikipia","Meru","Embu","Tharaka-Nithi","Baringo"],
    "Hot Arid": ["Turkana","Marsabit","Mandera","Wajir","Garissa","Isiolo","Samburu","West Pokot","Narok","Kajiado"],
    "Coastal Humid": ["Mombasa","Kwale","Kilifi","Lamu","Tana River","Taita-Taveta"],
    "Western Wet": ["Kakamega","Vihiga","Bungoma","Busia","Siaya","Kisumu","Homa Bay","Migori"],
    "Semi-Arid": ["Kitui","Machakos","Makueni"],
}
def county_advice(county: str) -> dict:
    for zone, counties in COUNTY_ZONES.items():
        if county in counties:
            return {"county": county, "zone": zone}
    return {"county": county, "zone": "General"}
def breed_for_county(breed: str, county: str) -> str:
    z = county_advice(county)["zone"]
    if z == "Hot Arid" and breed in ["Friesian","Large White","Cobb 500","Ross 308","Rainbow Trout","Merino"]:
        return f"WARNING: {breed} is NOT ideal for {county} ({z}). Needs cooling + lots of water. Consider Sahiwal / Boran / Galla / Dorper / Indigenous instead."
    if z == "Coastal Humid" and breed == "Merino":
        return f"Merino wool suffers in coastal humidity - consider Dorper / Red Maasai for {county}."
    if z == "Highland Cool" and breed == "Rainbow Trout":
        return f"Rainbow Trout is PERFECT for {county} - cold, clean water."
    if z == "Highland Cool" and breed in ["Friesian","Ayrshire","Jersey"]:
        return f"{breed} does very well in {county} (Highland Cool) - good milk, low heat stress."
    return ""
def get_guide_with_county(product: str, county: str = ""):
    g = get_guide(product)
    g["county"] = county
    g["county_zone"] = county_advice(county)["zone"] if county else ""
    return g

# ------------------------------------------------------------------
# 3. DETAILED GUIDES - DEEP FOR EVERY ITEM IN YOUR LIST
# Each guide: overview, housing, feeding, health, stages, output, kpis, risks, market_timing, consortium, input_calculator, breeds, breed_notes, checklist
# ------------------------------------------------------------------
GUIDES = {
    # ===== 1. CATTLE =====
    "dairy_cattle": {
        "overview": "Dairy: Calf to first calving 24 months, lactation 305 days. Daily cash. Profit = (Litres x price) - (Feed + AI + Vet + Labour). Friesian gives most milk but needs most feed. Ayrshire/Jersey cheaper to feed, handle heat better. Sahiwal/Boran crosses best where heat + ticks high.",
        "cycle_days": 730, "group": "cattle",
        "housing": "Zero-grazing: 3m x 3m per cow, concrete, roof, clean daily. Cubicle + dry bedding. Feed + water trough - cow drinks 60-80L/day. Calf pen separate, dry, no draught.",
        "feeding": "Forage ad lib + dairy meal: 1kg meal per 2.5L milk above 5L. Example 20L cow = 6kg dairy meal/day + minerals 100g/day + salt lick. Dry cow last 60 days: no meal, only forage + minerals. Calf: colostrum 4L in 6h, milk 4L/day, calf pellets from Week 2.",
        "health": "Vaccinate: FMD 2x/year, LSD 1x/year, Black Quarter 1x/year, ECF if in tick area. Deworm every 3 months. Dip/spray ticks weekly. Mastitis test monthly (CMT). Dry cow therapy at drying off. AI at 300kg / 15-18 months, heat check morning + evening.",
        "stages": [
            {"day": "0-90", "name": "Calf", "inputs": ["Colostrum 4L in 6h", "Milk 4L/day", "Calf pellets", "Deworm"], "practice": "Clean housing, record birth weight, deworm at 6 weeks", "why": "Calf growth = future milk"},
            {"day": "91-450", "name": "Heifer", "inputs": ["Hay, dairy meal 2kg/day", "Minerals"], "practice": "Target 250kg by 15 months, 350kg by breeding", "why": "Late breeding = lost milk"},
            {"day": "451-540", "name": "First AI / Pregnancy", "inputs": ["AI 1500-3000", "Pregnancy check Day 60"], "practice": "AI at 300kg, dry last 60 days before calving", "why": "Dry period builds next lactation"},
            {"day": "541-845", "name": "Lactation", "inputs": ["Dairy meal 6kg/day", "Minerals, water 60L/day"], "practice": "Milk 2x/day same time, record litres daily, peak Week 6-8", "why": "Feed drives 70% of milk"},
        ],
        "expected_output": "15-25L/day peak, 305-day lactation, calving interval 12-13 months",
        "kpis": ["Litres/day", "Calving interval <13 months", "Services per conception <2", "Mastitis <5%", "Cost per litre < KES 35", "Somatic cell count"],
        "risks": ["Mastitis -> hygiene", "Tick-borne ECF -> dip weekly", "Feed price spike", "Milk price drop", "Infertility if minerals missing"],
        "market_timing": "Lock milk buyer / processor contract BEFORE calving. Sell morning milk to cooperative, evening local. Do NOT sell to broker who pays 2 weeks late if cooperative pays on time.",
        "consortium": "Milk collection centre, bulk feed, shared cooler",
        "input_calculator": {"dairy_meal_kg_per_day": 4, "hay_kg_per_day": 8, "minerals_g_per_day": 100},
        "breeds": ["Friesian", "Ayrshire", "Jersey", "Guernsey", "Sahiwal", "Boran crosses"],
        "breed_notes": {"Friesian": "20-28L/day peak, needs 12-15kg dairy meal + forage. Big, needs good housing.", "Ayrshire": "15-20L/day, hardy, good smallholder.", "Jersey": "12-18L/day but 4.8% butterfat - best for ghee / premium milk. Small, eats less.", "Guernsey": "14-18L/day, 4.5% fat, golden milk.", "Sahiwal": "8-12L/day, heat + tick resistant, best for crossbreeding.", "Boran crosses": "8-12L/day, hardy, dual purpose."},
        "checklist": "Milk recorded today? Cow fed before milking? Teats cleaned + dried? Minerals given? Heat observed? Tick spray this week?",
    },
    "beef_cattle": {
        "overview": "Beef pays once, at sale. You make money by keeping cost per kg gain low. Boran/Sahiwal best where grass tough + ticks high. Exotic beef (Charolais, Angus) grow faster but need concentrates + tick control.",
        "cycle_days": 540, "group": "cattle",
        "housing": "Open boma with shade + water. 10m2 per animal. Crush for weighing / spraying. Dry, no mud.",
        "feeding": "Pasture + mineral lick ad lib. Finishing last 90 days: +3kg concentrates/day = +1kg/day gain. Without finishing, gain 0.5kg/day on grass alone.",
        "health": "Vaccinate FMD, LSD, Black Quarter. Deworm quarterly. Spray ticks weekly. Weigh monthly.",
        "stages": [
            {"day": "0-180", "name": "Weaner / Grower", "inputs": ["Pasture + minerals", "Deworm 3-monthly"], "practice": "Wean 6 months / 150kg, weigh monthly, target 0.7kg/day", "why": "Slow growth = lost margin"},
            {"day": "181-450", "name": "Growing", "inputs": ["Pasture + supplement", "Vaccines"], "practice": "Rotate pasture, check body condition, castrate males for beef at 6 months", "why": "Condition determines price"},
            {"day": "451-540", "name": "Finishing / Marketing", "inputs": ["High energy finish 60-90 days, 3kg concentrates/day"], "practice": "START LOOKING FOR BUYERS 60 DAYS BEFORE SALE, weigh before sale", "why": "Finished weight fetches premium"},
        ],
        "expected_output": "350-450kg live weight at sale, dressing 55-60%",
        "kpis": ["Daily gain grass 0.5kg/day", "Daily gain finishing 1.0kg/day", "Cost per kg gain", "Dressing %", "Market weight 350-450kg"],
        "risks": ["Drought -> destock early", "Disease -> vaccinate", "Theft", "Price drop if many sell at once"],
        "market_timing": "Sell live weight, not by eye. Weigh before sale. Best: Dec, Easter. Get 2 buyers.",
        "consortium": "Shared dip, bulk vaccines, group sale to abattoir",
        "input_calculator": {"supplement_kg_per_day": 2, "mineral_kg_per_month": 1, "finishing_feed_kg_total": 270},
        "breeds": ["Boran", "Sahiwal", "Zebu", "Charolais", "Hereford", "Angus", "Brahman"],
        "breed_notes": {"Boran": "350-400kg at 24 months, hardy, best on grass.", "Sahiwal": "320-380kg, heat resistant.", "Zebu": "250-320kg, very hardy, slow.", "Charolais": "450-550kg, fast, needs feed + vet.", "Hereford": "400-450kg, docile.", "Angus": "380-450kg, premium marbled beef.", "Brahman": "400kg, heat + tick resistant."},
        "checklist": "Weighed this month? Ticks sprayed? Minerals available? Buyer booked?",
    },
    "dual_purpose_cattle": {
        "overview": "Dual purpose = milk + beef from same animal. Sahiwal and Red Poll are best. You get 8-14L milk + a calf that grows to 300kg for beef. Good where land is small and you cannot keep separate dairy + beef herds.",
        "cycle_days": 730, "group": "cattle",
        "housing": "Zero-grazing or semi-zero: 3m x 3m, shade, water 60L/day.",
        "feeding": "Forage + 2-4kg dairy meal if milking. Minerals daily. Dry last 60 days.",
        "health": "Vaccinate FMD, LSD, Black Quarter. Deworm quarterly. Tick spray weekly. Mastitis check.",
        "stages": [
            {"day": "0-180", "name": "Calf", "inputs": ["Colostrum, milk, calf pellets"], "practice": "Wean 6 months, deworm", "why": "Calf growth sets future"},
            {"day": "181-450", "name": "Heifer / Steer", "inputs": ["Pasture + concentrates"], "practice": "Target 250kg by 15 months", "why": "Growth = milk + beef"},
            {"day": "451-540", "name": "First AI / Mating", "inputs": ["AI at 280kg"], "practice": "AI, pregnancy check Day 60", "why": "Early breeding = early income"},
            {"day": "541-730", "name": "Pregnancy + Lactation", "inputs": ["Forage + dairy meal"], "practice": "Dry last 60 days, calve, milk 8-14L/day + calf grows", "why": "Two incomes"},
        ],
        "expected_output": "Milk 8-14L/day + calf 250-300kg at 18 months, calving interval 13 months",
        "kpis": ["Milk 8-14L/day", "Calf 250-300kg at 18 months", "Calving interval 13 months"],
        "risks": ["Mastitis", "Ticks", "Low milk if minerals missing"],
        "market_timing": "Sell milk daily + sell male calves at 18 months for beef. Two incomes.",
        "consortium": "Milk collection + group beef sale",
        "input_calculator": {"dairy_meal_kg_per_day": 3, "hay_kg_per_day": 6},
        "breeds": ["Sahiwal", "Red Poll"],
        "breed_notes": {"Sahiwal": "8-12L/day + calf to 300kg. Heat + tick resistant.", "Red Poll": "10-14L/day + beefy calf. Docile, good mother."},
        "checklist": "Milk recorded? Minerals? Ticks sprayed?",
    },
    "indigenous_zebu": {
        "overview": "East African Zebu is the original Kenyan cow. Very hardy, tick + drought resistant, but slow growth and low milk (2-4L/day). Best where vet + feed are scarce. Cross with Sahiwal / Boran to get +50% milk + growth while keeping hardiness.",
        "cycle_days": 900, "group": "cattle",
        "housing": "Open boma, shade, water.",
        "feeding": "Pasture + mineral lick. Little concentrates needed.",
        "health": "Vaccinate FMD, Black Quarter. Deworm. Tick spray if heavy infestation.",
        "stages": [
            {"day": "0-180", "name": "Calf", "inputs": ["Milk + pasture"], "practice": "Wean 6 months", "why": "Survival first"},
            {"day": "181-540", "name": "Growing", "inputs": ["Pasture"], "practice": "Target 180kg by 18 months", "why": "Slow but steady"},
            {"day": "541-900", "name": "Finishing / First Calving", "inputs": ["Pasture + minerals"], "practice": "Target 250-300kg, first calving 30 months", "why": "Hardy = low cost"},
        ],
        "expected_output": "Milk 2-4L/day, weight 250-300kg at 30 months, survival >95%",
        "kpis": ["Milk 2-4L/day", "Weight 250-300kg at 30 months", "Survival >95%"],
        "risks": ["Low output", "Slow growth"],
        "market_timing": "Sell for beef or crossbreed. Milk for home + local.",
        "consortium": "Group sale, shared dip",
        "input_calculator": {"mineral_kg_per_month": 1},
        "breeds": ["East African Zebu"],
        "breed_notes": {"East African Zebu": "2-4L/day, 250-300kg at 30 months, very hardy, hump, dewlap."},
        "checklist": "Water? Minerals?",
    },
    # ===== 2. GOATS =====
    "dairy_goats": {
        "overview": "Dairy goat = small cow. Toggenburg / Saanen give 2-4L/day. Much cheaper to feed than cow. Perfect for small plot. Goat milk sells 3x cow milk.",
        "cycle_days": 420, "group": "goats",
        "housing": "Raised slatted floor, dry, no draught. 1.5m2/goat. Kid pen warm, dry.",
        "feeding": "Forage (Napier / Calliandra / Lucerne) + 0.5kg dairy meal per litre above 1L. Minerals daily. Kid: colostrum 6h, milk 0.5L/day, creep.",
        "health": "Deworm monthly (goats get worms fast). Vaccinate PPR, CCPP. Trim hooves monthly. Kidding: dry last 60 days.",
        "stages": [
            {"day": "0-60", "name": "Kid", "inputs": ["Colostrum", "Milk 0.5L/day", "Kid pellets"], "practice": "Warm housing, deworm at 4w, wean 8 weeks / 10kg", "why": "Kid survival = future milk"},
            {"day": "61-210", "name": "Doeling", "inputs": ["Hay, dairy meal, minerals"], "practice": "Target 25kg at 7-8 months for breeding", "why": "Underweight = poor milk"},
            {"day": "211-365", "name": "Pregnancy", "inputs": ["Forage + minerals"], "practice": "Dry last 60 days", "why": "Dry period builds milk"},
            {"day": "366-420", "name": "Lactation", "inputs": ["Dairy meal 0.5kg/day", "Water 5L/day"], "practice": "Milk 2x/day, record yield, 2-4L/day", "why": "Feed drives milk"},
        ],
        "expected_output": "1.5-3L/day, 240-300 day lactation, 1.8 kids/doe/year",
        "kpis": ["Litres/day", "Kidding interval 12 months", "Kid survival %", "Mortality <5%"],
        "risks": ["Pneumonia -> ventilation", "Worms (No.1 killer) -> deworm monthly", "PPR -> vaccinate"],
        "market_timing": "Lock milk buyer BEFORE kidding. Goat milk KES 150-250/L. Sell to health shops / neighbours.",
        "consortium": "Bulk feed, shared buck, group milk collection",
        "input_calculator": {"dairy_meal_kg_per_day": 0.5, "hay_kg_per_day": 1.5},
        "breeds": ["Toggenburg", "Saanen", "Alpine", "German Alpine"],
        "breed_notes": {"Toggenburg": "2-3.5L/day, hardy, brown with white stripes.", "Saanen": "3-4L/day, white, needs more feed.", "Alpine": "2.5-3.5L/day, hardy.", "German Alpine": "3L/day, good mother."},
        "checklist": "Dewormed this month? Hooves trimmed? Milk recorded?",
    },
    "meat_goats": {
        "overview": "Boer is the beef of goats. Fast, muscular. Galla is hardy local. Cross Boer x Galla = best: fast + hardy.",
        "cycle_days": 300, "group": "goats",
        "housing": "Raised floor, dry, night shelter from predators.",
        "feeding": "Browse + pasture + 0.3kg concentrates in finishing 60 days. Minerals.",
        "health": "Deworm monthly. Vaccinate PPR. Kid: colostrum, deworm, vaccinate PPR - PPR kills 80% if unvaccinated.",
        "stages": [
            {"day": "0-60", "name": "Kid", "inputs": ["Colostrum, milk, creep"], "practice": "Wean 2 months, deworm, vaccinate PPR", "why": "PPR kills"},
            {"day": "61-180", "name": "Growing", "inputs": ["Pasture + supplement"], "practice": "Pasture, target 15kg by 6 months", "why": "Growth sets sale weight"},
            {"day": "181-300", "name": "Finishing / Marketing", "inputs": ["Concentrates 60 days"], "practice": "START LOOKING FOR BUYERS 30 DAYS BEFORE SALE, weigh, target 25-35kg", "why": "Festive = best price"},
        ],
        "expected_output": "25-35kg live weight at 10 months, ADG 150-200g/day",
        "kpis": ["Daily gain 150-200g", "Mortality <10%", "Sale weight 25-35kg"],
        "risks": ["PPR -> vaccinate", "Worms", "Drought -> sell early", "Theft"],
        "market_timing": "Sell at Eid / Christmas / weddings - price +20-30%. Sell live, weigh.",
        "consortium": "Bulk vaccines, group sale",
        "input_calculator": {"supplement_kg_per_day": 0.3},
        "breeds": ["Boer", "Galla", "Small East African Goat"],
        "breed_notes": {"Boer": "30-35kg at 8 months, white body brown head.", "Galla": "25-30kg, white, very hardy.", "Small East African Goat": "18-22kg, very hardy, slow."},
        "checklist": "Dewormed? Weighed? Buyer booked?",
    },
    "dual_indigenous_goats": {
        "overview": "Small East African + Galla are backbone of Kenyan goat keeping. Very hardy, survive drought, twins common, low feed. Cross with Boer to get +30% weight while keeping hardiness.",
        "cycle_days": 365, "group": "goats",
        "housing": "Raised floor, dry, night shelter from predators.",
        "feeding": "Browse + pasture. Little concentrates needed. Minerals.",
        "health": "Deworm monthly. Vaccinate PPR.",
        "stages": [
            {"day": "0-60", "name": "Kid", "inputs": ["Colostrum, milk"], "practice": "Wean 2 months", "why": "Twins common"},
            {"day": "61-240", "name": "Growing", "inputs": ["Pasture"], "practice": "Pasture, target 15kg", "why": "Hardy growth"},
            {"day": "241-365", "name": "Finishing / Breeding", "inputs": ["Browse + minerals"], "practice": "Sell males 20-28kg, keep females for breeding", "why": "Females = future herd"},
        ],
        "expected_output": "Twins 40%, market 20-28kg, mortality <5%",
        "kpis": ["Twins 40%", "Market 20-28kg", "Mortality <5%"],
        "risks": ["Worms", "Predators", "Theft"],
        "market_timing": "Sell males, keep females. Best: festive seasons.",
        "consortium": "Bulk vaccines, group sale",
        "input_calculator": {"supplement_kg_per_day": 0.1},
        "breeds": ["Small East African", "Galla"],
        "breed_notes": {"Small East African": "18-22kg, twins, very hardy, drought tolerant. Same as Small East African Goat.", "Galla": "25-30kg, white, hardy, good mother."},
        "checklist": "Dewormed? Night shelter?",
    },
    # ===== 3. SHEEP =====
    "wool_sheep": {
        "overview": "Merino for wool, Corriedale for wool + meat. Needs cool highlands, shearing 2x/year. Wool price is low - only do if you have wool buyer. Otherwise choose meat sheep.",
        "cycle_days": 365, "group": "sheep",
        "housing": "Dry pen, shearing shed, no wet floor.",
        "feeding": "Pasture + minerals. Lamb: colostrum, creep.",
        "health": "Deworm, dip for sheep scab, shear + foot trim. Foot rot if wet - keep dry.",
        "stages": [
            {"day": "0-90", "name": "Lamb", "inputs": ["Colostrum, creep"], "practice": "Wean 3 months, dock + deworm", "why": "Early growth sets frame"},
            {"day": "91-365", "name": "Growing / Wool", "inputs": ["Pasture + supplement"], "practice": "Shear at 12 months, then every 6 months, dip after shearing", "why": "Wool + meat = double income"},
        ],
        "expected_output": "Wool 4-5kg/year, lambing 120%, body 35-45kg",
        "kpis": ["Wool kg/year 4-5kg", "Lambing 120%", "Mortality"],
        "risks": ["Wool price low", "Foot rot if wet", "Worms"],
        "market_timing": "Sell wool to buyer in bulk. Meat as fallback. Shear before rains.",
        "consortium": "Bulk vaccines, group shear / sale",
        "input_calculator": {"supplement_kg_per_day": 0.2, "shearing_cost_per_sheep": 200},
        "breeds": ["Merino", "Corriedale"],
        "breed_notes": {"Merino": "Fine wool 4-5kg/year, 35kg body. Needs cool, dry.", "Corriedale": "Dual wool + meat, 5kg wool, 45kg body. Hardy."},
        "checklist": "Shorn? Dipped? Foot trimmed?",
    },
    "meat_hair_sheep": {
        "overview": "Dorper is king for meat in Kenya. No shearing, fast, Dorper x Red Maasai = hardy + fast.",
        "cycle_days": 300, "group": "sheep",
        "housing": "Dry pen, night shelter.",
        "feeding": "Pasture + 0.3kg concentrates finishing. Lamb: colostrum, creep.",
        "health": "Deworm monthly, vaccinate PPR. Foot check monthly.",
        "stages": [
            {"day": "0-90", "name": "Lamb", "inputs": ["Colostrum, creep"], "practice": "Wean 3 months / 15kg, dock + deworm", "why": "Early growth"},
            {"day": "91-300", "name": "Finishing", "inputs": ["Pasture + supplement"], "practice": "Target 30-40kg, START LOOKING FOR BUYERS 30 DAYS BEFORE SALE", "why": "Festive = premium"},
        ],
        "expected_output": "30-40kg live weight at 8-10 months, ADG 200g/day",
        "kpis": ["Daily gain 200g/day", "Market 30-40kg", "Mortality"],
        "risks": ["Worms", "Foot rot"],
        "market_timing": "Christmas / Easter peak. Sell live, weigh.",
        "consortium": "Bulk vaccines, group sale",
        "input_calculator": {"supplement_kg_per_day": 0.3},
        "breeds": ["Dorper", "Red Maasai", "Blackhead Persian", "Dorper crosses"],
        "breed_notes": {"Dorper": "35-40kg at 8 months, black head, no wool.", "Red Maasai": "25-30kg, worm resistant, brown.", "Blackhead Persian": "30kg, fat tail.", "Dorper crosses": "Best combo - fast + worm resistant."},
        "checklist": "Dewormed? Weighed?",
    },
    "indigenous_sheep": {
        "overview": "Red Maasai Sheep is indigenous, worm resistant, survives drought, twins common. Slow but almost no vet cost. Best for arid + semi-arid. Cross with Dorper for +30% weight.",
        "cycle_days": 365, "group": "sheep",
        "housing": "Dry pen, night shelter.",
        "feeding": "Pasture + minerals.",
        "health": "Deworm only if needed - resistant. Vaccinate PPR.",
        "stages": [
            {"day": "0-90", "name": "Lamb", "inputs": ["Colostrum"], "practice": "Wean 3 months", "why": "Hardy"},
            {"day": "91-365", "name": "Growing", "inputs": ["Pasture"], "practice": "Target 25-30kg, keep females", "why": "Low cost"},
        ],
        "expected_output": "Worm resistance high, market 25-30kg",
        "kpis": ["Worm resistance high", "Market 25-30kg", "Twins"],
        "risks": ["Low output", "Slow growth"],
        "market_timing": "Local + festive.",
        "consortium": "Group sale",
        "input_calculator": {"supplement_kg_per_day": 0.05},
        "breeds": ["Red Maasai Sheep"],
        "breed_notes": {"Red Maasai Sheep": "25-30kg, brown/white, worm resistant, hardy."},
        "checklist": "Dewormed if needed?",
    },
    # ===== 4. PIGS - DEEPEST =====
    "pigs": {
        "overview": "Pigs: Piglet to market 6-7 months, 90-110kg. Feed 70% of cost. African Swine Fever (ASF) has no cure and no vaccine - one outbreak wipes 100% of herd. Never mix new pigs without 30-day quarantine. Profit = (Live weight x price) - (Feed + Piglet + Vet).",
        "cycle_days": 200, "group": "pigs",
        "housing": "Pen: 1 pig per 1.2m2 (finisher), 1 sow + litter = 6m2. Concrete floor with 3% slope, NOT slippery. Dry bedding - sawdust / dry grass, change every 3 days. No draught at pig level - block wind with iron sheets / timber up to 60cm, ventilate ABOVE. Water: nipple or trough, clean daily - pig drinks 8-15L/day. Farrowing pen: heat lamp / warm box first 7 days (30-32C).",
        "feeding": "Total per pig birth to slaughter: 250-280kg feed. Days 0-21: Sow milk + creep from Day 7 - 0.1kg/day, 21% protein. Weeks 3-8 (Weaner): Starter 20% protein, 0.5kg -> 1.0kg/day, feed 3x/day. Weeks 8-16 (Grower): Grower 16-18% protein, 1.5kg -> 2.5kg/day. Do NOT overfeed - fat = wasted money. Weeks 16-24 (Finisher): Finisher 14-16% protein, 2.5kg -> 3.0kg/day. Sweet potato vines / cabbage waste max 20% - more slows growth. Water: ALWAYS available. Cost example: Feed KES 70/kg x 270kg = KES 18,900 feed/pig. Sell KES 350/kg live x 100kg = KES 35,000. Gross before vet/labour = ~KES 16,000.",
        "health": "Day 1-3: Iron injection 200mg + teeth clipping + tail docking if needed. Day 7: Castrate males not for breeding. Week 3: Deworm sow + piglets. Week 6: Deworm again. Treat mange if scratching. Week 8: Erysipelas vaccine if vet recommends. Monthly: Deworm + lice/mange check. Weigh every 2 weeks. ASF RED ALERT: Sudden death, high fever, red skin, no appetite. If 1 pig dies suddenly -> ISOLATE all, call vet, do NOT sell sick pigs, do NOT move pigs, disinfect boots/tools.",
        "stages": [
            {"day": "0-3", "name": "Farrowing - Critical", "inputs": ["Colostrum", "Iron injection Day 2", "Heat lamp"], "practice": "Piglets 1.2-1.5kg. Colostrum in first 6 hrs. Iron Day 2. Keep warm 30-32C. Sow 5kg feed + water. Check: all piglets suckling?", "why": "Colostrum = immunity"},
            {"day": "3-7", "name": "Creep Training", "inputs": ["Creep feed", "Guard rail"], "practice": "Start creep Day 7 in shallow tray. Watch crushing - use guard rail. Diarrhoea? Check hygiene, keep dry.", "why": "Creep = early growth"},
            {"day": "7-21", "name": "Pre-Weaning", "inputs": ["Creep 0.1-0.3kg/day", "Clean water"], "practice": "Target 5-6kg by Day 21. Castrate Day 7-10.", "why": "Weaning weight sets finish time"},
            {"day": "22-28", "name": "Weaning - Stress Week", "inputs": ["Starter feed", "Warm pen"], "practice": "Wean at 28 days, NOT earlier. Target 7-8kg. Small feeds 4x/day, same starter, warm pen. 1-2 days off feed normal. Diarrhoea >2 days -> vet.", "why": "Weaning stress kills"},
            {"day": "29-56", "name": "Weaner Growth", "inputs": ["Starter 0.5 -> 1.0kg/day"], "practice": "Target Week 8: 18-20kg. Deworm Week 6. Group by size - small pigs bullied off feed.", "why": "Uniform growth"},
            {"day": "57-84", "name": "Grower - Fast Growth", "inputs": ["Grower 1.5 -> 2.0kg/day"], "practice": "Target Week 12: 35-40kg. Weigh fortnightly. Gain <500g/day -> check worms, feed, water.", "why": "Peak growth"},
            {"day": "85-126", "name": "Grower to Finisher", "inputs": ["Grower 2.0 -> 2.8kg/day"], "practice": "Target Week 18: 65-75kg. Start looking for buyers NOW.", "why": "Buyer first"},
            {"day": "127-168", "name": "Finishing + Selling", "inputs": ["Finisher 2.8-3.0kg/day"], "practice": "Target Week 24: 90-110kg. Backfat 18-22mm. SELL at 90-100kg - after 110kg feed cost > gain. Book slaughter 10 days before. Fast 12hrs before transport, water only.", "why": "Overweight = loss"},
            {"day": "180-210", "name": "Slaughter / Market", "inputs": ["Transport, slaughter"], "practice": "Live 90-110kg = carcass 65-78kg (70% dressing). Get 2 quotes before selling. Check live price in Prices tab.", "why": "Price = profit"},
        ],
        "expected_output": "90-110kg at 6-7 months, FCR 2.8-3.2, ADG 650-750g/day, weaning 7-8kg at 28 days",
        "kpis": ["ADG 650-750g/day", "FCR 2.8-3.0", "Mortality <5% after weaning", "Weaning 7-8kg at 28 days", "Market 90-110kg at 180 days. If ADG <500g/day - losing money on feed."],
        "risks": ["ASF (100% kill) - biosecurity, no swill", "Pneumonia in cold/damp nights", "Worms / mange if bedding wet", "Feed price spike = margin gone", "Selling too late (>120kg) = feed wasted", "Buying sick piglets = whole herd infected"],
        "market_timing": "Sell when you hit 90-100kg, NOT when you need cash. Best: Dec (Christmas), Easter, school holidays. Worst: Jan-Feb. Butcheries pay more for lean Hampshire/Duroc. Consortium: sell 10+ together -> negotiate KES 20-30/kg more. Check live price before agreeing.",
        "consortium": "Bulk feed, group sale to processor",
        "input_calculator": {"feed_kg_per_pig_total": 270, "piglet_cost": 4000, "iron_dewormer_cost": 300, "housing_cost_per_pig": 800},
        "breeds": ["Large White", "Landrace", "Duroc", "Hampshire", "Large Black", "Indigenous / Local pigs"],
        "breed_notes": {"Large White": "Best mother, 10-12 piglets/litter. Fast growth, white - needs shade, sunburns easily.", "Landrace": "Long body, best bacon pig, 11-13 piglets/litter. Check feet weekly.", "Duroc": "Red/brown, fastest growth, best feed conversion (2.8:1). Marbled meat - premium to butcheries.", "Hampshire": "Black with white belt. Lean, muscular, 90-110kg at 6 months. Needs 280kg feed total. Can be aggressive.", "Large Black": "Hardy, good for free-range / semi-intensive, slower (7-8 months), excellent foraging.", "Indigenous / Local pigs": "Very hardy, disease resistant, slow - 60-70kg at 10-12 months. Low feed cost, low output."},
        "checklist": "Pen dry, no draught at pig level? Water clean today? Feed weighed, not guessed? Piglets ironed Day 2? Dewormed this month? Weighed in last 14 days? Buyer booked 10 days before sale? Boots disinfected?",
    },
    # ===== 5. POULTRY =====
    "broilers": {
        "overview": "Broiler: Day-old to market in 35-42 days. Economics driven by feed (70% of cost), mortality, and market timing. If you miss vaccination or brooding temp, you lose whole batch in 2 days.",
        "cycle_days": 42, "group": "poultry",
        "housing": "Brooder 32C Day 1, drop 3C/week to 21C. 10 birds/m2. Litter dry, no draught. Feeder + drinker space: 1 per 30 birds.",
        "feeding": "Starter 0-21 days (21% protein), Finisher 21-42 days (19%). Feed ad lib. Water always. Total 3.5-3.8kg/bird.",
        "health": "Newcastle Day 7 + 21, Gumboro Day 14 + 21. No antibiotics unless vet says. Coccidiosis: clean litter, dry.",
        "stages": [
            {"day": "0-1", "name": "Chicks", "inputs": ["Brooder 32C", "Sugar water first 6hrs", "Chick starter"], "practice": "Check chicks every 2h, ensure all drinking", "why": "First 24h sets survival"},
            {"day": "2-7", "name": "Brooding", "inputs": ["Starter", "Newcastle vaccine Day 7"], "practice": "Keep warm, clean water 24h", "why": "First week determines 80% of survival"},
            {"day": "8-21", "name": "Growing", "inputs": ["Grower feed", "Gumboro Day 14 + 21"], "practice": "Space 10 birds/m2, ventilation", "why": "Fast growth, bone development"},
            {"day": "22-35", "name": "Finishing", "inputs": ["Finisher feed"], "practice": "Reduce heat, increase feeders, START LOOKING FOR BUYERS DAY 28", "why": "Weight gain peak"},
            {"day": "36-42", "name": "Marketing", "inputs": ["Withdraw feed 8h before slaughter"], "practice": "Sell all at once - holding extra week eats profit in feed. Slaughter 1.8-2.2kg.", "why": "Every extra day eats margin"},
        ],
        "expected_output": "2.0-2.2kg live weight at Day 42, FCR 1.6-1.8",
        "kpis": ["Mortality <4%", "FCR 1.6-1.7", "Avg weight 2.0kg", "Cost per bird", "Weight 1.8-2.2kg at 35-42 days"],
        "risks": ["Heat stress -> ventilation", "Coccidiosis -> clean litter", "Newcastle -> vaccinate", "Price drop -> sell Day 35-38 not 45", "Feed price"],
        "market_timing": "Book buyers Day 28. Start buyer search Day 30. Sell Day 35-42. Do NOT hold beyond 45 days.",
        "consortium": "Bulk buy feed (save 10-15%), bulk sell to processors, shared transport",
        "input_calculator": {"chick_starter_kg_per_bird": 0.5, "grower_kg_per_bird": 1.5, "finisher_kg_per_bird": 1.8, "total_feed_kg_per_bird": 3.8},
        "breeds": ["Cobb 500", "Ross 308", "Hubbard"],
        "breed_notes": {"Cobb 500": "Fastest, 2.0kg at 35 days, FCR 1.6.", "Ross 308": "2.1kg at 38 days, hardy.", "Hubbard": "2.0kg at 40 days, good for free-range."},
        "checklist": "Temp checked? Water clean? Mortality today? Buyer booked Day 28?",
    },
    "layers": {
        "overview": "Layers: Chick to first egg 18-20 weeks, peak lay 26-32 weeks, end of lay 72 weeks. Layers pay daily. Profit = (Eggs x price) - feed. Feed is 70% of cost.",
        "cycle_days": 504, "group": "poultry",
        "housing": "Cage / deep litter 4 birds/m2. Light 16hrs/day from Week 18. Nest boxes 1 per 5 hens. Ventilation, no draught.",
        "feeding": "Chick mash 0-8wks (20g->50g/day), Grower 8-18wks (50->90g/day), Layers mash 18-72wks (110-120g/day). Calcium: oyster shell / limestone. Total 45kg/bird.",
        "health": "Vaccinate: Newcastle Day 7 + 28 + 6 months, Gumboro Day 14 + 21, Fowl Pox Week 8, Deworm monthly after 18wks. Debeaking Week 7-8.",
        "stages": [
            {"day": "0-56", "name": "Chick", "inputs": ["Chick mash", "Vaccines: Newcastle, Gumboro, Fowl Pox"], "practice": "Brooding 32C -> 21C, debeaking Week 7-8, weigh weekly", "why": "Uniform pullets = uniform lay"},
            {"day": "57-126", "name": "Pullet", "inputs": ["Grower mash", "Lighting 12h"], "practice": "Weigh weekly, target 1.4kg at 18w, light 12h", "why": "Underweight pullets lay small eggs"},
            {"day": "127-140", "name": "Point of Lay", "inputs": ["Layers mash", "Calcium"], "practice": "Switch to Layers mash, light to 16h", "why": "Light triggers lay"},
            {"day": "141-350", "name": "Peak Lay", "inputs": ["Layers mash 110g/bird/day", "Calcium + oyster shell"], "practice": "Lighting 16h, collect eggs 2x/day, 85-92% lay", "why": "Peak = profit"},
            {"day": "351-504", "name": "End Lay", "inputs": ["Layers mash"], "practice": "Lay drops to 60%. Cull / sell as ex-layers.", "why": "Feed cost > egg value"},
        ],
        "expected_output": "280-300 eggs/hen/year, peak 90-95% lay, 300 eggs/bird total",
        "kpis": ["Hen Housed Egg Production", "Feed per egg <140g / 130g", "Mortality <5%", "85% peak", "300 eggs/bird"],
        "risks": ["Egg drop -> check feed, water, disease", "Soft shells -> calcium", "Newcastle (wipes flock)", "Feed price", "Egg price drop"],
        "market_timing": "Secure egg buyer BEFORE point-of-lay (Week 16). Sell spent hens at Week 72. Sell tray (30 eggs) daily. Best: schools, shops. Don't hold eggs >7 days.",
        "consortium": "Bulk feed, bulk egg collection, shared crates",
        "input_calculator": {"feed_kg_per_bird_per_day": 0.11, "total_feed_kg_per_bird_year": 40, "total_feed_kg_per_bird": 45},
        "breeds": ["ISA Brown", "Hyline", "Lohmann"],
        "breed_notes": {"ISA Brown": "300 eggs, brown, hardy.", "Hyline": "310 eggs, efficient.", "Lohmann": "305 eggs, calm."},
        "checklist": "Feed weighed? Eggs collected 2x/day? Light 16hrs? Mortality recorded?",
    },
    "kienyeji_chicken": {
        "overview": "Kienyeji: Chick to market 5-6 months, hen to lay 6 months. Low input, hardy. Kienyeji = low cost, low output, high price per kg. Customers pay premium for taste.",
        "cycle_days": 180, "group": "poultry",
        "housing": "Free-range + night shelter. Predator-proof, dry, ventilated.",
        "feeding": "Scavenge + 50g supplement/day (maize + greens). Chick mash first 4 weeks.",
        "health": "Vaccinate Newcastle 3x/year. Deworm quarterly. Brood 4 weeks, protect from predators.",
        "stages": [
            {"day": "0-42", "name": "Chick", "inputs": ["Chick mash", "Newcastle vaccine"], "practice": "Brood 4 weeks, protect from predators, keep warm", "why": "Chick loss is #1 loss"},
            {"day": "43-180", "name": "Grower / Lay", "inputs": ["Grower mash + scavenging", "Greens"], "practice": "Free-range, vaccinate Newcastle every 3 months, hens lay from 6 months", "why": "Newcastle wipes flock in days"},
        ],
        "expected_output": "1.2-1.5kg cock at 5-6 months, 120-150 eggs/hen/year, 1.5kg at 6 months",
        "kpis": ["Mortality", "Eggs/hen 120/year", "Sale weight 1.5kg"],
        "risks": ["Newcastle -> vaccinate", "Predators -> secure housing"],
        "market_timing": "Kienyeji fetches premium at festive season +30%. Sell live KES 800-1,200/bird. Christmas peak.",
        "consortium": "Bulk vaccines, group sale",
        "input_calculator": {"feed_kg_per_bird_per_day": 0.06},
        "breeds": ["Kienyeji / Indigenous Chicken"],
        "breed_notes": {"Kienyeji / Indigenous Chicken": "1.5kg at 6 months, hardy, broody."},
        "checklist": "Vaccinated? Night shelter secure?",
    },
    "improved_kienyeji": {
        "overview": "Improved Kienyeji: Kenbro / Kuroiler / Rainbow Rooster - faster than kienyeji, hardier than broiler. Kienyeji taste + broiler speed. Best for smallholder.",
        "cycle_days": 150, "group": "poultry",
        "housing": "Semi-free range, night shelter.",
        "feeding": "80g/day supplement + scavenging. Chick mash first 8 weeks.",
        "health": "Newcastle vaccine 3x/year. Deworm quarterly.",
        "stages": [
            {"day": "0-56", "name": "Chick", "inputs": ["Chick mash", "Vaccines"], "practice": "Brood 4-8 weeks", "why": "Uniform growth"},
            {"day": "57-150", "name": "Grower / Lay", "inputs": ["Grower + layers mash"], "practice": "Free-range + feed, vaccinate Newcastle, sell cocks at 4-5 months, keep hens for eggs", "why": "Cocks sell first, hens lay"},
        ],
        "expected_output": "Cock 2.0-2.5kg at 4-5 months, hen 180-220 eggs/year",
        "kpis": ["Weight 2-2.5kg at 5 months", "Eggs/hen 180-220", "Mortality <10%"],
        "risks": ["Newcastle", "Feed cost"],
        "market_timing": "Sell cocks festive, keep hens for eggs. Premium price like Kienyeji.",
        "consortium": "Bulk feed, group sale",
        "input_calculator": {"feed_kg_per_bird_per_day": 0.08},
        "breeds": ["Kenbro", "Kuroiler", "Rainbow Rooster"],
        "breed_notes": {"Kenbro": "2.5kg at 5 months, 200 eggs/year.", "Kuroiler": "2.2kg, 180 eggs.", "Rainbow Rooster": "2.0kg, hardy."},
        "checklist": "Vaccinated?",
    },
    "ducks": {
        "overview": "Ducks: Day-old to market 7-8 weeks (meat), lay from 5-6 months. Ducks need water to dip head + clean. Pekin for meat, Khaki Campbell for eggs (300 eggs/year).",
        "cycle_days": 56, "group": "poultry",
        "housing": "Dry night shelter + water trough deep enough to dip head. No swimming until 3 weeks.",
        "feeding": "Duck starter + greens. 150g/day. Grower from Week 3.",
        "health": "Vaccinate Duck Plague if in area. Deworm. Keep litter dry - wet = disease.",
        "stages": [
            {"day": "0-21", "name": "Duckling", "inputs": ["Starter", "Water for head-dipping"], "practice": "No swimming until 3 weeks, warm brooder 30C", "why": "Chilling kills ducklings"},
            {"day": "22-56", "name": "Grower / Marketing", "inputs": ["Grower feed", "Greens"], "practice": "Feed + water, START LOOKING FOR BUYERS DAY 35, sell meat 7-8 weeks", "why": "Duck market is niche - find buyer early"},
            {"day": "140-490", "name": "Laying (Khaki)", "inputs": ["Layers + greens"], "practice": "Khaki: 300 eggs, collect daily", "why": "Eggs = premium"},
        ],
        "expected_output": "2.5-3.5kg Pekin at 7-8 weeks, 200+ eggs/year (Khaki Campbell), meat 3kg",
        "kpis": ["Weight 3kg", "Eggs/year 250-300", "Mortality"],
        "risks": ["Niche market -> secure buyer first", "Wet litter -> disease"],
        "market_timing": "Find restaurant / hotel buyer BEFORE hatching. Duck eggs premium.",
        "consortium": "Group sale to restaurants",
        "input_calculator": {"feed_kg_per_bird_total": 7, "feed_kg_per_bird_per_day": 0.15},
        "breeds": ["Pekin", "Muscovy", "Khaki Campbell"],
        "breed_notes": {"Pekin": "3kg at 7 weeks, white, fast.", "Muscovy": "3.5kg male, lean, quiet.", "Khaki Campbell": "300 eggs/year, brown."},
        "checklist": "Water clean? Night shelter dry?",
    },
    "turkeys": {
        "overview": "Turkeys: Poult to market 16-20 weeks, 7-12kg. Premium festive bird. Turkey = Christmas money. One turkey = KES 8,000-12,000. Needs space + high protein.",
        "cycle_days": 140, "group": "poultry",
        "housing": "Large pen, perch, dry, no draught. Keep away from chickens - Blackhead.",
        "feeding": "28% protein starter, 20% grower. Greens. Total 25kg/bird.",
        "health": "Blackhead disease - keep away from chickens. Vaccinate Newcastle. Teach poults to eat/drink - they starve if not taught.",
        "stages": [
            {"day": "0-56", "name": "Poult", "inputs": ["Turkey starter 28% protein", "Heat 35C"], "practice": "Teach to eat / drink, keep dry, check daily", "why": "Poults starve if not taught"},
            {"day": "57-140", "name": "Grower / Finishing", "inputs": ["Grower feed", "Greens"], "practice": "START LOOKING FOR BUYERS DAY 90 - Christmas market, target 8-12kg", "why": "90% of turkey sales = Dec"},
        ],
        "expected_output": "7-12kg at 16-20 weeks, 10kg at 24 weeks",
        "kpis": ["Weight 10kg at 24 weeks", "Mortality <15%", "Feed cost"],
        "risks": ["Blackhead disease", "Small market - buyer first"],
        "market_timing": "Hatch Aug-Sep for Christmas sale. No buyer = no sale. Christmas only - book buyers Nov.",
        "consortium": "Group Christmas sale",
        "input_calculator": {"feed_kg_per_bird_total": 25},
        "breeds": ["Turkeys"],
        "breed_notes": {"Turkeys": "8-12kg male, 6kg female at 20 weeks."},
        "checklist": "Separate from chickens? Buyer booked Nov?",
    },
    "geese": {
        "overview": "Geese: Gosling to market 16-20 weeks. Grass-fed, low feed cost. Geese = guards + meat. Eat grass, low feed cost.",
        "cycle_days": 140, "group": "poultry",
        "housing": "Grass + shelter, water for swimming, night shelter from predators.",
        "feeding": "Grass + 100g grain/day. Starter first 4 weeks.",
        "health": "Hardy. Keep dry goslings.",
        "stages": [
            {"day": "0-28", "name": "Gosling", "inputs": ["Starter", "Grass"], "practice": "Warm, dry, grass access", "why": "Grass = cheap feed"},
            {"day": "29-140", "name": "Grower", "inputs": ["Grass + grain supplement"], "practice": "Pasture + water for swimming, target 5-6kg", "why": "Grass-fed = low cost"},
        ],
        "expected_output": "4-6kg at 16-20 weeks, 5kg at 24 weeks",
        "kpis": ["Weight 5kg at 24 weeks", "Mortality"],
        "risks": ["Predators", "Niche market"],
        "market_timing": "Festive / hotel market. Buyer first. Christmas / special.",
        "consortium": "Group sale",
        "input_calculator": {"grain_kg_per_bird_total": 8},
        "breeds": ["Geese"],
        "breed_notes": {"Geese": "5-6kg, loud, good guard."},
        "checklist": "Grass? Water?",
    },
    "guinea_fowl": {
        "overview": "Guinea Fowl: Keet to market 16-20 weeks. Hardy, noisy, pest control. Guinea fowl = tick eaters + premium meat. Noisy, free-range.",
        "cycle_days": 140, "group": "poultry",
        "housing": "Free-range + night shelter. Predator-proof.",
        "feeding": "Scavenge + grain. Starter first 6 weeks.",
        "health": "Hardy. Keep keets dry - keets chill easily.",
        "stages": [
            {"day": "0-42", "name": "Keet", "inputs": ["Starter", "Heat"], "practice": "Keep dry, protect from cold", "why": "Keets chill easily"},
            {"day": "43-140", "name": "Grower", "inputs": ["Scavenging + supplement"], "practice": "Free range, START LOOKING FOR BUYERS DAY 100, target 1.5kg", "why": "Niche market"},
        ],
        "expected_output": "1.2-1.5kg at 16-20 weeks",
        "kpis": ["Weight 1.5kg", "Mortality"],
        "risks": ["Predators", "Niche market"],
        "market_timing": "Hotel / festive market. Premium hotels.",
        "consortium": "Group sale",
        "input_calculator": {"feed_kg_per_bird_per_day": 0.05},
        "breeds": ["Guinea Fowl"],
        "breed_notes": {"Guinea Fowl": "1.5kg, speckled."},
        "checklist": "Night shelter?",
    },
    "quails": {
        "overview": "Quails: Chick to lay 6 weeks, to market 5-6 weeks. Fastest turnaround. Quail = fastest return. Lay at 6 weeks, 250 eggs/year. Tiny, need small cages.",
        "cycle_days": 42, "group": "poultry",
        "housing": "Cage 20 birds/m2, 16hrs light. Small drinkers - quail chicks drown easily.",
        "feeding": "Quail starter 24% protein. 20g/day. Layers mash from Week 3. Total 5kg/bird to 50 weeks.",
        "health": "Hardy, vaccinate Newcastle. Keep dry, warm.",
        "stages": [
            {"day": "0-21", "name": "Chick", "inputs": ["Quail starter 28%", "Heat 35C"], "practice": "Small drinkers, no drowning, brooder", "why": "Quail chicks drown easily"},
            {"day": "22-42", "name": "Grower / Lay", "inputs": ["Layers mash", "Calcium"], "practice": "Lighting 16h, collect eggs 2x/day, START LOOKING FOR BUYERS DAY 25, lay starts Week 6", "why": "Egg market is volatile - buyer first"},
            {"day": "43-350", "name": "Laying", "inputs": ["Layers mash"], "practice": "16h light, 250 eggs", "why": "Eggs = income"},
        ],
        "expected_output": "250-300 eggs/hen/year, meat bird 150-200g at 5-6 weeks, 200g, 250 eggs/year",
        "kpis": ["Lay %", "Eggs/year 250", "Mortality", "200g"],
        "risks": ["Egg price crash", "Heat stress", "Market small"],
        "market_timing": "Contract egg buyer BEFORE stocking. Quail eggs KES 15-20/egg premium.",
        "consortium": "Bulk feed, group egg sale",
        "input_calculator": {"feed_kg_per_bird_per_day": 0.025, "feed_kg_per_bird_total": 5},
        "breeds": ["Quails"],
        "breed_notes": {"Quails": "200g, lay 6 weeks."},
        "checklist": "Light 16hrs? Water shallow?",
    },
    "pigeons": {
        "overview": "Pigeons / Doves: Squab at 4 weeks. Low input, niche market. Pigeons = low cost, squab meat premium.",
        "cycle_days": 28, "group": "poultry",
        "housing": "Dovecote, clean, dry, nest boxes.",
        "feeding": "Grains. Parents feed squab. Grain for parents 3kg/pair/month.",
        "health": "Hardy. Clean loft - disease if dirty.",
        "stages": [
            {"day": "0-28", "name": "Squab", "inputs": ["Parent-fed", "Grain for parents"], "practice": "Clean loft, pair breeding, check squab daily", "why": "Parents feed squab"},
        ],
        "expected_output": "Squab 300-400g at 4 weeks, 12-16 squabs/pair/year, squab 400g",
        "kpis": ["Squabs/pair/year", "Mortality", "Squab 400g"],
        "risks": ["Disease - clean loft", "Niche market"],
        "market_timing": "Restaurant / pet market. Buyer first. Premium / hobby.",
        "consortium": "Group sale",
        "input_calculator": {"grain_kg_per_pair_per_month": 3},
        "breeds": ["Pigeons / Doves"],
        "breed_notes": {"Pigeons / Doves": "Squab 400g at 4 weeks."},
        "checklist": "Nest? Loft clean?",
    },
    # ===== 6. BEES =====
    "honey_bees": {
        "overview": "Honey Bees: Hive to first harvest 3-6 months. Low labour, high margin. Honey: 15-25kg/hive/year. Langstroth best. Place near trees, water, no pesticides. African bee is aggressive - use smoke + veil always.",
        "cycle_days": 180, "group": "bees",
        "housing": "Langstroth hive, shade, stand 50cm off ground, water nearby. Place near flowers + water.",
        "feeding": "Bees forage. Feed sugar syrup in dearth (Jan-Feb, Jul). Leave 10kg for bees at harvest.",
        "health": "Check for Varroa, wax moth. Inspect every 2 weeks. Absconding if disturbed - shade + water.",
        "stages": [
            {"day": "0-30", "name": "Colonisation", "inputs": ["Hive, wax foundation", "Bait"], "practice": "Place hive near flowers + water, shade, feed syrup 2 weeks", "why": "Colonisation = 50% fail if site wrong"},
            {"day": "31-90", "name": "Build-up", "inputs": ["Hive inspection monthly"], "practice": "Add super when 7 frames full", "why": "Space = honey"},
            {"day": "91-180", "name": "Harvest 1", "inputs": ["Smoker, veil, extractor"], "practice": "Harvest when capped, leave 10kg for bees", "why": "Harvest too early = unripe honey"},
            {"day": "181-365", "name": "Harvest 2", "inputs": ["Extractor"], "practice": "Second harvest, inspect monthly", "why": "2 harvests/year"},
        ],
        "expected_output": "10-20kg honey/hive/harvest, 2 harvests/year, 15-25kg/hive/year, KES 800-1,200/kg honey",
        "kpis": ["Honey kg/hive 15-25kg/year", "Colonisation %", "Absconding %"],
        "risks": ["Absconding -> shade + water", "Pests - wax moth", "Pesticide spray nearby", "Theft"],
        "market_timing": "Sell raw + processed. Branded honey = 2x price. Sell raw honey in jars, not bulk.",
        "consortium": "Bulk hives, shared extractor, joint branding",
        "input_calculator": {"hives_per_acre": 5, "hive_cost": 7500},
        "breeds": ["Apis mellifera scutellata"],
        "breed_notes": {"Apis mellifera scutellata": "African bee, aggressive, high yield, needs smoke + veil."},
        "checklist": "Inspected? Water? Shade?",
    },
    "stingless_bees": {
        "overview": "Stingless Bees: Small hive, medicinal honey, premium price. Stingless bees = medicinal honey, KES 3,000-5,000/L. No sting, good for home.",
        "cycle_days": 365, "group": "bees",
        "housing": "Log / box hive, shade, near flowers.",
        "feeding": "Forage. Leave 30% for colony.",
        "health": "Keep dry. Ants - control. No disturbance - disturbance = absconding.",
        "stages": [
            {"day": "0-90", "name": "Colonisation", "inputs": ["Log / box hive"], "practice": "Shade, near flowers, no disturbance", "why": "Disturbance = absconding"},
            {"day": "91-365", "name": "Harvest", "inputs": ["Syringe harvest"], "practice": "Harvest 1-2x/year, leave 30% for colony, harvest after 12 months", "why": "Over-harvest kills colony"},
        ],
        "expected_output": "0.5-1kg honey/hive/year, 1-2L/year, premium price 3-5x honey bee",
        "kpis": ["Honey kg/hive 1-2L/year", "Survival %"],
        "risks": ["Over-harvest", "Ants"],
        "market_timing": "Medicinal / niche market. Buyer first. High value medicinal.",
        "consortium": "Group branding",
        "input_calculator": {"hives_per_acre": 10, "hive_cost": 4000},
        "breeds": ["Stingless Bees"],
        "breed_notes": {"Stingless Bees": "Small, no sting, 1-2L/year."},
        "checklist": "Ants controlled?",
    },
    # ===== 7. FISH =====
    "tilapia": {
        "overview": "Tilapia: Fingerling to market 6-8 months, 300-500g. Pond or cage. Tilapia = most popular fish in Kenya. Pond 300m2 = 1,000 fish. Feed is 70% cost.",
        "cycle_days": 210, "group": "fish",
        "housing": "Pond 1m deep, inlet + outlet, fence. Stock 3 fish/m2. Cage: 1m3 = 50 fish.",
        "feeding": "Feed 3% body weight/day, 2-3x/day. 28% protein floating feed. Total 1.0-1.5kg/fish.",
        "health": "Check water: pH 6.5-8.5, oxygen >4mg/L. No antibiotics in pond. Grade if uneven.",
        "stages": [
            {"day": "0-30", "name": "Fingerling", "inputs": ["Fingerlings 5g", "Pond fertilisation"], "practice": "Stock 3/m2, feed 5% body weight", "why": "Stocking density sets growth"},
            {"day": "31-180", "name": "Grow-out", "inputs": ["Floating feed 28%", "Water exchange"], "practice": "Feed 3x/day, check oxygen, sample weigh monthly, grade if uneven, START LOOKING FOR BUYERS DAY 150", "why": "Feed = 70% cost"},
            {"day": "181-210", "name": "Harvest", "inputs": ["Nets, ice"], "practice": "Harvest early morning, ice immediately, partial harvest from Month 5, harvest 300-500g", "why": "Fresh = price"},
        ],
        "expected_output": "300-500g at 6-8 months, FCR 1.5-1.8, survival >85%, 500g at 7 months",
        "kpis": ["Weight 500g at 7 months", "FCR 1.5", "Survival >85%", "Oxygen mg/L"],
        "risks": ["Low oxygen -> aeration", "Oxygen crash at night", "Feed cost -> use local + floating mix", "Theft", "Feed price"],
        "market_timing": "Contract buyer / mama karanga BEFORE harvest. Fish spoils in hours. Sell live / fresh. KES 400-500/kg.",
        "consortium": "Bulk fingerlings, bulk feed, shared transport + ice",
        "input_calculator": {"feed_kg_per_fish": 1.0, "fingerling_cost": 25},
        "breeds": ["Nile Tilapia"],
        "breed_notes": {"Nile Tilapia": "300-500g at 7 months, fast, needs warm water 26-30C."},
        "checklist": "Water checked? Feed weighed? Oxygen?",
    },
    "catfish": {
        "overview": "Catfish: Fingerling to market 6-8 months, 800g-1.2kg. Hardy, air-breathing. Catfish grows faster, tolerates low oxygen, eats anything. Best where water is poor.",
        "cycle_days": 210, "group": "fish",
        "housing": "Pond, stock 5 fish/m2. Tank / pond, cover - catfish jumps.",
        "feeding": "Feed 3% BW, 32% protein. Total 1.5kg/fish. Feed 2x/day.",
        "health": "Hardy, check water. Grade monthly - cannibalism if size mixed.",
        "stages": [
            {"day": "0-30", "name": "Fingerling", "inputs": ["Fingerlings", "Tank / pond"], "practice": "Stock 5/m2, feed 5% body weight, grade", "why": "Cannibalism if size mixed - grade"},
            {"day": "31-210", "name": "Grow-out", "inputs": ["Feed 32%", "Water change"], "practice": "Grade monthly, feed 2x/day, target 1kg", "why": "Grading stops cannibalism"},
        ],
        "expected_output": "800g-1.2kg at 6-8 months, 1kg at 8 months",
        "kpis": ["Weight 1kg at 8 months", "Survival", "FCR"],
        "risks": ["Cannibalism -> grade", "Water quality"],
        "market_timing": "Catfish market is smaller - buyer first. Smoked catfish = higher margin. KES 350-450/kg.",
        "consortium": "Bulk feed, shared smoking kiln",
        "input_calculator": {"feed_kg_per_fish": 1.5, "fingerling_cost": 30},
        "breeds": ["African Catfish / Clarias"],
        "breed_notes": {"African Catfish / Clarias": "1kg at 8 months, hardy."},
        "checklist": "Graded? Water checked?",
    },
    "rainbow_trout": {
        "overview": "Rainbow Trout: Cold water only. Fingerling to market 9-12 months. Trout needs cold, clean, flowing water - only highlands with 12-16C water. Premium price. Do NOT try in hot / stagnant water - it will die.",
        "cycle_days": 330, "group": "fish",
        "housing": "Raceway / tank with flowing water. Oxygen >6mg/L, temp 10-16C.",
        "feeding": "Trout pellets 40% protein. Feed 3-5% BW. Total 1.2kg/fish. Feed expensive - imported.",
        "health": "Need oxygen >7mg/L. Warm water kills. Check temp daily.",
        "stages": [
            {"day": "0-60", "name": "Fry", "inputs": ["Fry", "Raceway / cold water 10-16C"], "practice": "Oxygen >6mg/L, feed 5% body weight, check temp daily", "why": "Warm water kills trout"},
            {"day": "61-330", "name": "Grow-out", "inputs": ["Trout feed 40% protein"], "practice": "Flow-through water, grade, START LOOKING FOR BUYERS DAY 270, target 300-500g", "why": "Hotel market = premium"},
        ],
        "expected_output": "300-500g at 9-12 months, 300g at 12 months",
        "kpis": ["Weight 300g at 12 months", "Oxygen >7mg/L", "Survival"],
        "risks": ["Warm water kills", "Feed cost - imported"],
        "market_timing": "Hotel / restaurant contract BEFORE stocking. KES 1,200-1,500/kg premium hotels.",
        "consortium": "Group fingerling order, shared feed import",
        "input_calculator": {"feed_kg_per_fish": 1.2, "fry_cost": 50},
        "breeds": ["Rainbow Trout"],
        "breed_notes": {"Rainbow Trout": "300g at 12 months, needs 12-16C, oxygen >7mg/L."},
        "checklist": "Water temp? Oxygen?",
    },
    "common_carp": {
        "overview": "Common Carp: Hardy pond fish, 6-9 months to market. Carp = hardy, eats plants.",
        "cycle_days": 240, "group": "fish",
        "housing": "Pond, stock 2/m2.",
        "feeding": "Grains + greens. Supplement feed. Total 0.8kg/fish.",
        "health": "Hardy. Purge 3 days in clean water before sale - mud taste = rejection.",
        "stages": [
            {"day": "0-30", "name": "Fingerling", "inputs": ["Fingerlings"], "practice": "Stock 2/m2", "why": "Carp grows on natural food + supplement"},
            {"day": "31-240", "name": "Grow-out", "inputs": ["Supplement feed", "Pond fertilisation"], "practice": "Feed 2x/day, purge 3 days before sale", "why": "Slow but cheap"},
        ],
        "expected_output": "500g-1kg at 6-9 months, 500g at 12 months",
        "kpis": ["Weight 500g", "Survival"],
        "risks": ["Mud taste -> purge 3 days in clean water"],
        "market_timing": "Purge before sale - muddy taste = rejection. Local market.",
        "consortium": "Bulk fingerlings",
        "input_calculator": {"feed_kg_per_fish": 0.8},
        "breeds": ["Common Carp"],
        "breed_notes": {"Common Carp": "500g at 12 months."},
        "checklist": "Fed? Purged?",
    },
    "mudfish": {
        "overview": "Mudfish / Lungfish: Hardy, air-breathing, swamp ponds. 8-12 months. Mudfish = traditional, air-breathing, survives drought.",
        "cycle_days": 300, "group": "fish",
        "housing": "Muddy pond, fence - mudfish burrows / escapes.",
        "feeding": "Fish + insects / protein pellets. Feed evening. Carnivorous - needs protein.",
        "health": "Very hardy.",
        "stages": [
            {"day": "0-60", "name": "Juvenile", "inputs": ["Juveniles", "Muddy pond"], "practice": "Low stocking, feed trash fish / pellets", "why": "Carnivorous - needs protein"},
            {"day": "61-300", "name": "Grow-out", "inputs": ["Protein feed"], "practice": "Feed evening, START LOOKING FOR BUYERS DAY 240, target 500g-1kg", "why": "Niche market"},
        ],
        "expected_output": "500g-1kg at 8-12 months, 1kg",
        "kpis": ["Weight 1kg", "Survival"],
        "risks": ["Escape - mudfish burrows", "Niche market"],
        "market_timing": "Local market / smoked. Buyer first. Local premium.",
        "consortium": "Group sale",
        "input_calculator": {"feed_kg_per_fish": 1.0},
        "breeds": ["Mudfish / Lungfish"],
        "breed_notes": {"Mudfish / Lungfish": "500g-1kg."},
        "checklist": "Pond wet? Fence secure?",
    },
    "nile_perch": {
        "overview": "Nile Perch: Lake Victoria fishery - NOT pond culture. Capture + cage. Nile Perch is Lake Victoria fish, not pond. Do NOT stock in small pond - it eats everything. This guide is for information only.",
        "cycle_days": 365, "group": "fish",
        "housing": "Lake / cage. Licence required.",
        "feeding": "Fish. Carnivorous.",
        "health": "Legal mesh size, cold chain.",
        "stages": [
            {"day": "0-365", "name": "Capture / Cage", "inputs": ["Boat, nets / cage", "Licence"], "practice": "Legal mesh size, cold chain, ice immediately", "why": "Illegal mesh = fine + stock collapse"},
        ],
        "expected_output": "Depends on lake / cage - 1-3kg per fish",
        "kpis": ["Catch kg/day", "Cold chain hours"],
        "risks": ["Overfishing", "No cold chain = spoilage"],
        "market_timing": "Factory / export contract. Ice immediately. Lake market.",
        "consortium": "Beach Management Unit, shared ice",
        "input_calculator": {"ice_kg_per_kg_fish": 1},
        "breeds": ["Nile Perch"],
        "breed_notes": {"Nile Perch": "Lake fish."},
        "checklist": "Do not pond? Licence? Ice?",
    },
    "dagaa": {
        "overview": "Dagaa / Omena: Lake capture, sun-dried. Small fish, big volume. Dagaa is Lake Victoria silver cyprinid. Not pond fish.",
        "cycle_days": 1, "group": "fish",
        "housing": "Lake. Drying racks, not ground.",
        "feeding": "Plankton. Lake.",
        "health": "Dry same day - rain = mould / aflatoxin.",
        "stages": [
            {"day": "0-1", "name": "Catch + Dry", "inputs": ["Boat, nets, drying racks"], "practice": "Dry same day on raised racks, not ground, 10kg fresh = 3kg dried", "why": "Ground drying = sand + contamination"},
        ],
        "expected_output": "Sun-dried dagaa, 10kg fresh = 3kg dried",
        "kpis": ["Drying loss %", "Contamination"],
        "risks": ["Rain at drying", "Aflatoxin if damp"],
        "market_timing": "Sell dried to feed millers + human market. Dried stores 3 months. Dried KES 200/kg.",
        "consortium": "Shared drying racks, bulk sale",
        "input_calculator": {"drying_rack_m2_per_100kg": 20},
        "breeds": ["Dagaa / Omena"],
        "breed_notes": {"Dagaa / Omena": "Lake fish."},
        "checklist": "Dried same day?",
    },
    "ornamental_fish": {
        "overview": "Ornamental Fish: Guppies, goldfish, cichlids. Aquarium market, export. Ornamental = aquarium fish, high value per fish, needs tanks + aeration.",
        "cycle_days": 90, "group": "fish",
        "housing": "Tanks + filter + heater + oxygen. Quarantine new fish.",
        "feeding": "Flakes / live food. Colour + health = price.",
        "health": "Water quality critical. Quarantine new fish - disease.",
        "stages": [
            {"day": "0-30", "name": "Breeding", "inputs": ["Broodstock, tanks"], "practice": "Separate breeders, feed live food", "why": "Colour + health = price"},
            {"day": "31-90", "name": "Grow-out / Sale", "inputs": ["Tanks, oxygen"], "practice": "Grade by colour, START LOOKING FOR BUYERS DAY 60", "why": "Pet shop / export buyer first"},
        ],
        "expected_output": "Depends on species - 100s of fry per pair, high value",
        "kpis": ["Fry survival", "Colour grade", "High value"],
        "risks": ["Disease - quarantine new fish", "Small market", "Water quality"],
        "market_timing": "Pet shop contract. Export needs licence. Pet shops in major towns.",
        "consortium": "Group export",
        "input_calculator": {"tanks_per_100_fish": 2},
        "breeds": ["Ornamental Fish"],
        "breed_notes": {"Ornamental Fish": "Guppy, Goldfish, etc."},
        "checklist": "Water changed? Quarantine?",
    },
    # ===== 8. RABBITS =====
    "rabbits": {
        "overview": "Rabbits: Doe to kindling 31 days, kit to market 12-16 weeks, 2-2.5kg. Rabbit = fastest meat. 1 doe = 40 kits/year. Needs clean cages, no wet.",
        "cycle_days": 112, "group": "rabbits",
        "housing": "Cage 60x60cm per doe, wire floor + resting board, shade, no draught. Quiet, clean.",
        "feeding": "Hay ad lib + pellets 100g/day + greens (wilted, not wet). Water bottle daily. Doe feed 0.15kg/day.",
        "health": "Vaccinate RHD if available. Check ears for mites. Keep dry - wet = coccidiosis. Coccidiosis -> clean cages.",
        "stages": [
            {"day": "0-31", "name": "Gestation", "inputs": ["Doe feed", "Nest box"], "practice": "Quiet, clean cage, nest box Day 28, stress = abortion", "why": "Stress = abortion"},
            {"day": "32-56", "name": "Kindling / Nursing", "inputs": ["Doe + kit feed", "Hay"], "practice": "Doe kindles 6-8 kits. Check nest, remove dead. Doe nurses 1x/day. Kits open eyes Day 10.", "why": "Kit survival"},
            {"day": "57-84", "name": "Weaning / Growing", "inputs": ["Pellets + hay"], "practice": "Wean 4-5 weeks / 500g, pellets + hay, target 2.5kg at 12 weeks", "why": "Growth"},
            {"day": "85-112", "name": "Selling", "inputs": ["Transport"], "practice": "START LOOKING FOR BUYERS DAY 80, sell breeders / meat at 12-16 weeks", "why": "Rabbit market is niche - buyer first"},
        ],
        "expected_output": "2-2.5kg at 12-16 weeks, 6-8 kits/litter, 5 litters/year, 2.5kg at 90 days",
        "kpis": ["Kits/litter 6-8", "Mortality", "Weight 2.5kg at 90 days", "5 litters/year/doe"],
        "risks": ["Coccidiosis -> clean cages", "Heat stress", "Mites", "Niche market"],
        "market_timing": "Contract with hotel / butcher BEFORE breeding. Rabbit meat is premium, not mass. Rabbit meat KES 500-700/kg. Sell to hotels / supermarkets.",
        "consortium": "Bulk feed, group sale to hotels",
        "input_calculator": {"feed_kg_per_doe_per_day": 0.15, "cage_cost": 2000},
        "breeds": ["New Zealand White", "California White", "Chinchilla", "Flemish Giant", "Angora"],
        "breed_notes": {"New Zealand White": "2.5kg at 90 days, white, best meat.", "California White": "2.5kg, black ears.", "Chinchilla": "2kg, fur + meat.", "Flemish Giant": "4-5kg, slow, pet.", "Angora": "Wool 1kg/year."},
        "checklist": "Cage dry? Water? Kits counted?",
    },
    # ===== CROPS - CORE + CASH CROPS (DEEP) =====
    "maize": {
        "overview": "Maize: Land prep to harvest 90-120 days. Sell window 2-3 months after harvest for best price. Maize is Kenya's staple. Profit depends on yield + drying to 13.5% (aflatoxin). Use certified seed, soil test, dry properly - wet maize = aflatoxin = rejected by miller.",
        "cycle_days": 120, "group": "grains_pulses",
        "housing": "Store in hermetic PICS bags, raised off floor, dry.",
        "feeding": "DAP 50kg/acre at planting + CAN 50kg/acre at knee-high. Manure 2 tonnes/acre if available. Lime if pH <5.5.",
        "health": "Fall Armyworm: spray Emamectin when you see window-pane leaves. Check weekly. Maize Lethal Necrosis: use certified seed. Stem borer, cutworms.",
        "stages": [
            {"day": "0-14", "name": "Land Prep + Soil Test", "inputs": ["Plough, harrow", "Soil test", "Manure"], "practice": "Plough, harrow, soil test. Lime if pH <5.5. Apply manure.", "why": "Good tilth = good germination"},
            {"day": "15-30", "name": "Planting", "inputs": ["Seed 10kg/acre", "DAP 50kg/acre"], "practice": "Spacing 75x30cm, 1 seed/hole, DAP in hole, cover 3cm. Plant at onset of rains.", "why": "Spacing determines yield"},
            {"day": "31-60", "name": "Top Dress + Weeding", "inputs": ["CAN/UREA 50kg/acre at 4-6 weeks"], "practice": "Weed 2x, scout Fall Armyworm, thin to 1/hole, check cutworms", "why": "Weeds cut yield 30%"},
            {"day": "61-120", "name": "Harvest + Drying", "inputs": ["Hermetic bags, moisture meter"], "practice": "Harvest at <14% moisture, dry on tarpaulin / crib to 13.5% - bite test: grain cracks, not dents. Store in PICS bags. Test aflatoxin if selling to miller.", "why": "Aflatoxin risk if wet"},
        ],
        "expected_output": "12-18 bags (90kg)/acre with good practice, 6-8 bags without, 15-25 bags/acre",
        "kpis": ["Yield bags/acre 15-25", "Moisture % 13.5%", "Aflatoxin test", "Cost KES 25,000/acre", "Break-even 8 bags"],
        "risks": ["Fall Armyworm -> scout weekly", "Aflatoxin -> dry properly", "Drought", "Price crash at harvest -> store 2 months if you can"],
        "market_timing": "Do NOT sell all at harvest. Store 50%, sell 2 months later (+15-25% typical). Harvest season cheapest - if you can store to lean season, price +40%. Check Price Oracle seasonality.",
        "consortium": "Bulk input buying, shared sheller, warehouse receipt",
        "input_calculator": {"seed_kg_per_acre": 10, "dap_kg_per_acre": 50, "can_kg_per_acre": 50},
        "breeds": ["DK 8031", "H614", "H6213", "Pioneer", "Local / Other"],
        "breed_notes": {"DK 8031": "Mid-altitude, 25 bags/acre, drought tolerant.", "H614": "Highland, 30 bags, needs rain.", "H6213": "Highland, 28 bags.", "Pioneer": "Hybrid, 25 bags.", "Local / Other": "10-12 bags, hardy."},
        "checklist": "Soil tested? Certified seed? Weeded twice? Armyworm checked weekly? Dried to 13.5%?",
    },
    "beans": {
        "overview": "Beans: Plant to harvest 75-90 days. Fast cash crop, fix nitrogen, sell dry. Beans fix nitrogen + pay fast. Nyota is best - fast, high yield, disease resistant.",
        "cycle_days": 90, "group": "grains_pulses",
        "housing": "Store dry, in PICS. Dry to 13%.",
        "feeding": "DAP 25kg/acre at planting. No CAN - beans fix own nitrogen.",
        "health": "Bean fly, root rot if wet. Spray. Aphids.",
        "stages": [
            {"day": "0-14", "name": "Land Prep", "inputs": ["Plough, harrow", "DAP 25kg/acre"], "practice": "Fine tilth, plant at rains onset", "why": "Even germination"},
            {"day": "15-45", "name": "Growth", "inputs": ["Weed 2x", "Scout bean fly / aphids"], "practice": "Weed early, stake climbing varieties, weed twice", "why": "Weeds cut yield 40%"},
            {"day": "46-90", "name": "Harvest + Dry", "inputs": ["Tarpaulin, hermetic bags"], "practice": "Harvest when pods dry, thresh, dry to <13%, water critical at flowering, spray bean fly", "why": "Wet beans rot / weevils"},
        ],
        "expected_output": "6-9 bags (90kg)/acre, 6-10 bags/acre",
        "kpis": ["Yield bags/acre 6-10", "Moisture %", "Weevil damage %"],
        "risks": ["Bean fly", "Root rot if wet", "Rain at harvest -> mould"],
        "market_timing": "Store 1-2 months after harvest - price rises as supply falls. Sell at harvest peaks - check price.",
        "consortium": "Bulk seed, shared thresher",
        "input_calculator": {"seed_kg_per_acre": 25, "dap_kg_per_acre": 25},
        "breeds": ["Rosecoco", "Nyota", "Mwitemania", "Red Haricot", "Other"],
        "breed_notes": {"Rosecoco": "Popular, 8 bags/acre.", "Nyota": "10 bags, fast, resistant.", "Mwitemania": "8 bags, black bean.", "Red Haricot": "Export, 7 bags.", "Other": "Local."},
        "checklist": "Weeded? Sprayed? Dried to 13%?",
    },
    "rice": {
        "overview": "Rice (Mwea / rainfed): Nursery to harvest 110-140 days. Rice needs paddy + water. Basmati premium.",
        "cycle_days": 130, "group": "grains_pulses",
        "housing": "Dry store. Dry to 14%.",
        "feeding": "DAP + Urea. NPK. Water control - keep flooded.",
        "health": "Blast, birds. Bird control.",
        "stages": [
            {"day": "0-21", "name": "Nursery", "inputs": ["Seed 20kg/acre", "Nursery bed"], "practice": "Level nursery, keep wet", "why": "Strong seedlings = strong crop"},
            {"day": "22-60", "name": "Transplant + Tillering", "inputs": ["DAP / NPK", "Water control"], "practice": "Transplant 2-3 seedlings/hill, weed, keep flooded", "why": "Tillering sets yield"},
            {"day": "61-130", "name": "Grain Fill + Harvest", "inputs": ["Top dress CAN", "Bird control"], "practice": "Harvest at 85% yellowing, dry to 14%", "why": "Shattering loss if late"},
        ],
        "expected_output": "15-22 bags (50kg paddy)/acre, 20-30 bags/acre",
        "kpis": ["Yield bags/acre", "Milling recovery %", "Moisture %"],
        "risks": ["Birds", "Blast disease"],
        "market_timing": "Sell milled rice, not paddy - +30% margin. Sell milled for 2x price. Check Oracle for paddy vs milled spread.",
        "consortium": "Shared mill, bulk inputs",
        "input_calculator": {"seed_kg_per_acre": 20, "fertilizer_kg_per_acre": 75},
        "breeds": ["Basmati", "IR 2793", "NERICA", "Other"],
        "breed_notes": {"Basmati": "Premium, 20 bags.", "IR 2793": "25 bags.", "NERICA": "Upland, 20 bags.", "Other": "Local."},
        "checklist": "Water? Birds controlled? Dried to 14%?",
    },
    "tomato": {
        "overview": "Tomato: Nursery to harvest 75-90 days. High value, high risk - price swings 2x in a week. Tomatoes = high profit, high risk. Tuta can wipe 100% in 2 weeks. Greenhouse is safer.",
        "cycle_days": 90, "group": "vegetables",
        "housing": "Greenhouse or stakes. Crates, not sacks.",
        "feeding": "DAP + CAN + foliar calcium (prevents blossom end rot). NPK.",
        "health": "Tuta absoluta: pheromone traps + spray. Blight: spray weekly. Late blight.",
        "stages": [
            {"day": "0-21", "name": "Nursery", "inputs": ["Seed 100g/acre", "Nursery trays"], "practice": "Seedbed, shade, hardening 3 days before transplant", "why": "Weak seedlings die"},
            {"day": "22-60", "name": "Growth + Staking", "inputs": ["CAN, NPK", "Fungicide (blight)", "Stakes / twine"], "practice": "Transplant spacing 60x45cm, stakes, stake early, prune, scout Tuta, spray Tuta/blight weekly", "why": "Tuta can wipe 80%"},
            {"day": "61-90", "name": "Harvest", "inputs": ["Crates, not sacks"], "practice": "Harvest every 2-3 days, grade, sell same day, pick red stage", "why": "Tomato bruises = 50% loss"},
        ],
        "expected_output": "8-12 tonnes/acre with staking + spray, 150-250 crates/acre",
        "kpis": ["Crates/acre 150-250", "Marketable %", "Loss %"],
        "risks": ["Tuta absoluta", "Late blight", "Price crash at glut", "Blight", "Price crash"],
        "market_timing": "Stagger planting 2 weeks apart. Never plant all at once - glut kills price. Sell same day - tomatoes rot in 3 days. Morning market best.",
        "consortium": "Shared spray pump, bulk crates, joint transport to Marikiti",
        "input_calculator": {"seed_g_per_acre": 100, "fertilizer_kg_per_acre": 100, "crates_per_acre": 400},
        "breeds": ["Anna F1", "Rambo F1", "Maya F1", "Other"],
        "breed_notes": {"Anna F1": "Best greenhouse, 250 crates/acre.", "Rambo F1": "Open field, 200 crates.", "Maya F1": "200 crates.", "Other": "Local."},
        "checklist": "Traps? Sprayed? Staked?",
    },
    "onion": {
        "overview": "Onion: Nursery to harvest 120-150 days. Stores well - best seller holds 2-3 months. Onions store well - you can wait for price. Red Creole best storage.",
        "cycle_days": 140, "group": "vegetables",
        "housing": "Cure 2 weeks in shade, store ventilated. Curing shed, nets.",
        "feeding": "DAP + CAN.",
        "health": "Thrips + purple blotch - spray. Purple blotch.",
        "stages": [
            {"day": "0-35", "name": "Nursery", "inputs": ["Seed 1kg/acre"], "practice": "Seedbed, thin nursery, water daily", "why": "Thick seedlings = small bulbs"},
            {"day": "36-110", "name": "Bulbing", "inputs": ["CAN top dress", "Weed 3x"], "practice": "Weed, water, stop watering 2 weeks before harvest", "why": "Dry necks store longer"},
            {"day": "111-140", "name": "Harvest + Cure", "inputs": ["Curing shed, nets"], "practice": "Harvest when tops fall, cure 10 days in shade, grade, cure 2 weeks", "why": "Cured onion stores 3 months"},
        ],
        "expected_output": "8-12 tonnes/acre, 80-100 bags/acre",
        "kpis": ["Bags/acre 80-100", "Storage loss %"],
        "risks": ["Purple blotch", "Thrips"],
        "market_timing": "Cure + store 1 month - price typically +20% after harvest glut. Store 2-3 months, sell when price rises.",
        "consortium": "Bulk seed, shared curing shed",
        "input_calculator": {"seed_kg_per_acre": 1, "fertilizer_kg_per_acre": 100},
        "breeds": ["Red Creole", "Bombay Red", "Texas Grano", "Other"],
        "breed_notes": {"Red Creole": "Best storage, 90 bags.", "Bombay Red": "80 bags.", "Texas Grano": "White, 80 bags.", "Other": "Local."},
        "checklist": "Cured? Graded?",
    },
    "potato": {
        "overview": "Potato: Plant to harvest 90-120 days. Seed quality = 50% of yield. Potatoes pay fast but blight kills in 7 days if not sprayed. Shangi is market king.",
        "cycle_days": 110, "group": "vegetables",
        "housing": "Store in dark, cool, ventilated. No light - green = poison.",
        "feeding": "DAP 75-100kg/acre + manure.",
        "health": "Late blight: spray Mancozeb weekly from Day 30, especially if rain. Bacterial wilt: rotate, certified seed.",
        "stages": [
            {"day": "0-14", "name": "Planting", "inputs": ["Certified seed 800kg/acre", "DAP 100kg/acre"], "practice": "Sprout seed 2 weeks, spacing 75x30cm, certified seed", "why": "Certified seed doubles yield"},
            {"day": "15-70", "name": "Growth + Earthing", "inputs": ["Earth up 2x", "Blight spray"], "practice": "Earth up at 4 + 8 weeks, scout blight, spray blight weekly, earth up twice", "why": "Blight kills in 7 days"},
            {"day": "71-110", "name": "Harvest", "inputs": ["Sacks, grading"], "practice": "Harvest when leaves yellow, grade, store dark, cure 7 days in shade", "why": "Green potato = poison + no sale"},
        ],
        "expected_output": "60-100 bags (50kg)/acre certified seed, 30-40 uncertified, 80-120 bags/acre (50kg)",
        "kpis": ["Bags/acre 80-120", "Blight incidence", "Storage loss %"],
        "risks": ["Late blight", "Bacterial wilt - rotate"],
        "market_timing": "Grade: 1st grade to Marikiti, 2nd to local. Don't mix. Sell at harvest. Don't hold >2 weeks - sprouts.",
        "consortium": "Bulk certified seed, shared sprayer",
        "input_calculator": {"seed_kg_per_acre": 800, "dap_kg_per_acre": 100},
        "breeds": ["Shangi", "Dutch Robijn", "Tigoni", "Asante", "Other"],
        "breed_notes": {"Shangi": "Fast, market favourite, 100 bags/acre.", "Dutch Robijn": "Red, 90 bags.", "Tigoni": "White, 80 bags.", "Asante": "80 bags.", "Other": "Local."},
        "checklist": "Certified seed? Sprayed weekly? Earthed twice?",
    },
    "egg": {
        "overview": "Eggs: See layers guide. This is the selling guide - grade, pack, price per tray.",
        "cycle_days": 504, "group": "poultry",
        "housing": "Cool store, crates, not sacks.",
        "feeding": "Layers mash 110g/bird/day, oyster shell.",
        "health": "Newcastle, Gumboro. Clean eggs.",
        "stages": [{"day": "0-504", "name": "Laying (see layers)", "inputs": ["Layers mash", "Oyster shell"], "practice": "Collect 2x/day, grade, store cool", "why": "Clean graded eggs fetch +15%"}],
        "expected_output": "280-300 eggs/hen/year",
        "kpis": ["Lay %", "Breakage %", "Feed per tray"],
        "risks": ["Breakage -> crates", "Price drop -> contract buyer"],
        "market_timing": "Contract with school / hotel / shop - daily off-take beats spot market.",
        "consortium": "Bulk crates, joint delivery route",
        "input_calculator": {"feed_kg_per_bird_per_day": 0.11},
        "breeds": ["ISA Brown", "Hyline", "Lohmann"],
        "breed_notes": {"ISA Brown": "300 eggs.", "Hyline": "310 eggs.", "Lohmann": "305 eggs."},
        "checklist": "Collected 2x/day? Graded?",
    },
    "milk": {
        "overview": "Milk: See dairy_cattle guide. This is daily selling - hygiene + cold chain.",
        "cycle_days": 305, "group": "cattle",
        "housing": "Cooler, clean cans, chill within 2h.",
        "feeding": "Dairy meal, minerals.",
        "health": "Mastitis - hygiene, CMT test.",
        "stages": [{"day": "0-305", "name": "Lactation (see dairy_cattle)", "inputs": ["Dairy meal", "Minerals"], "practice": "Milk 2x/day, chill within 2h", "why": "Warm milk sours, buyer rejects"}],
        "expected_output": "15-25L/day peak",
        "kpis": ["Litres/day", "Rejection %"],
        "risks": ["Mastitis", "No cooler -> souring"],
        "market_timing": "Deliver morning + evening. Processor contract = stable price.",
        "consortium": "Collection centre + cooler",
        "input_calculator": {"dairy_meal_kg_per_day": 4},
        "breeds": ["Friesian", "Ayrshire", "Jersey", "Guernsey", "Sahiwal", "Boran crosses"],
        "breed_notes": {"Friesian": "20-28L/day.", "Ayrshire": "15-20L/day.", "Jersey": "12-18L/day, 4.8% fat."},
        "checklist": "Chilled within 2h? Teats cleaned?",
    },
    "tea": {
        "overview": "Tea: #1 export. Plant to first pluck 18-24 months, productive 30+ years.",
        "cycle_days": 730, "group": "traditional_cash_crops",
        "housing": "Factory delivery same day. No storage - green leaf spoils.",
        "feeding": "Fertilizer 150kg/acre/year, NPK. Mulch.",
        "health": "Hail, pests. Prune to table height.",
        "stages": [
            {"day": "0-180", "name": "Establishment", "inputs": ["Seedlings 5000/acre", "Mulch", "NPK"], "practice": "Shade, water, weed", "why": "Establishment sets 30-year yield"},
            {"day": "181-730", "name": "Formative Pruning", "inputs": ["Pruning", "Fertilizer"], "practice": "Prune to table height, pluck light", "why": "Table shape = plucking efficiency"},
            {"day": "731+", "name": "Plucking", "inputs": ["Fertilizer 150kg/acre/year", "Plucking labour"], "practice": "Pluck 2 leaves + bud every 7-10 days, deliver same day", "why": "Fine plucking = premium price"},
        ],
        "expected_output": "800-1200kg made tea/acre/year mature",
        "kpis": ["Kg green leaf/acre", "Quality %", "Fertilizer use"],
        "risks": ["Hail", "Low factory price", "Labour shortage"],
        "market_timing": "Deliver to factory same day. KTDA / factory contract is everything.",
        "consortium": "Factory / cooperative, bulk fertilizer",
        "input_calculator": {"seedlings_per_acre": 5000, "fertilizer_kg_per_acre_per_year": 150},
        "breeds": ["Tea"],
        "breed_notes": {"Tea": "#1 export in Kenya."},
        "checklist": "Plucked 2 leaves + bud? Delivered same day?",
    },
    "coffee": {
        "overview": "Coffee: Arabica / Robusta. Plant to first crop 24-30 months, productive 20+ years.",
        "cycle_days": 900, "group": "traditional_cash_crops",
        "housing": "Pulping same day, drying shed.",
        "feeding": "CAN, NPK 200kg/acre/year. Manure. Shade.",
        "health": "Coffee Berry Disease, Leaf Rust. Prune to 2-3 stems.",
        "stages": [
            {"day": "0-180", "name": "Establishment", "inputs": ["Seedlings 600/acre", "Manure", "Shade"], "practice": "Shade + water first year", "why": "Survival first year"},
            {"day": "181-900", "name": "Growth + Pruning", "inputs": ["CAN, NPK", "Pruning"], "practice": "Prune to 2-3 stems, control CBD / CLR", "why": "Pruning = light + air = yield"},
            {"day": "901+", "name": "Harvest", "inputs": ["Picking labour", "Pulping"], "practice": "Pick ripe red cherry only, deliver same day", "why": "Ripe cherry = premium grade"},
        ],
        "expected_output": "800-1500kg cherry/acre/year mature",
        "kpis": ["Kg cherry/acre", "Grade AA %", "Disease %"],
        "risks": ["Coffee Berry Disease", "Leaf Rust", "Price volatility - auction"],
        "market_timing": "Cooperative / auction. Quality = AA premium.",
        "consortium": "Cooperative pulping, bulk inputs",
        "input_calculator": {"seedlings_per_acre": 600, "fertilizer_kg_per_acre_per_year": 200},
        "breeds": ["Arabica", "Robusta"],
        "breed_notes": {"Arabica": "Highland, premium.", "Robusta": "Lowland, hardy."},
        "checklist": "Picked red only? Delivered same day?",
    },
    "avocado": {
        "overview": "Avocado: Hass / Fuerte. Graft to first fruit 2-3 years, peak 5-15 years.",
        "cycle_days": 1095, "group": "fruits",
        "housing": "Crates, handle gentle. Cold room if exporting.",
        "feeding": "NPK 2kg/tree/year. Manure. Mulch, water dry season.",
        "health": "Thrips, fruit fly. Prune for light. Spray record for export.",
        "stages": [
            {"day": "0-365", "name": "Establishment", "inputs": ["Grafted seedlings 100/acre", "Manure", "Water"], "practice": "Mulch, water dry season", "why": "First year survival"},
            {"day": "366-1095", "name": "Growth", "inputs": ["NPK", "Pruning"], "practice": "Prune for light, control thrips", "why": "Light = fruit size"},
            {"day": "1096+", "name": "Fruiting / Harvest", "inputs": ["Harvest labour", "Crates"], "practice": "Pick mature, handle gentle, START LOOKING FOR BUYERS 30 DAYS BEFORE HARVEST", "why": "Bruised avocado = rejection"},
        ],
        "expected_output": "5-10 tonnes/acre/year mature Hass",
        "kpis": ["Kg/tree", "Export %", "Rejection %"],
        "risks": ["Thrips", "Fruit fly", "Export rejection - spray record"],
        "market_timing": "Export contract BEFORE harvest. Local market = fallback, lower price.",
        "consortium": "Export group, shared packing, bulk seedlings",
        "input_calculator": {"seedlings_per_acre": 100, "fertilizer_kg_per_tree_per_year": 2},
        "breeds": ["Hass", "Fuerte"],
        "breed_notes": {"Hass": "Export king.", "Fuerte": "Local + export."},
        "checklist": "Spray record? Buyer booked 30 days before?",
    },
    "macadamia": {
        "overview": "Macadamia: Graft to first nut 3-4 years, peak 8-20 years. High value, low labour.",
        "cycle_days": 1460, "group": "nuts_oil_crops",
        "housing": "Dry to 10%, store dry. Nets for harvest.",
        "feeding": "NPK. Mulch, water.",
        "health": "Stink bug = nut drop. Prune.",
        "stages": [
            {"day": "0-365", "name": "Establishment", "inputs": ["Grafted seedlings 70/acre"], "practice": "Mulch, water", "why": "Survival"},
            {"day": "366-1460", "name": "Growth", "inputs": ["NPK", "Pruning"], "practice": "Prune, control stink bug", "why": "Stink bug = nut drop"},
            {"day": "1461+", "name": "Harvest", "inputs": ["Harvest nets"], "practice": "Pick fallen nuts weekly, dry to 10%", "why": "Wet nuts = mould"},
        ],
        "expected_output": "1-2 tonnes/acre/year mature",
        "kpis": ["Kg/tree", "Kernel recovery %"],
        "risks": ["Stink bug", "Price volatility - processor"],
        "market_timing": "Processor contract. Dry + store, don't sell wet.",
        "consortium": "Bulk seedlings, group sale to processor",
        "input_calculator": {"seedlings_per_acre": 70},
        "breeds": ["Macadamia"],
        "breed_notes": {"Macadamia": "High value, low labour."},
        "checklist": "Dried to 10%? Stink bug checked?",
    },
}

# ------------------------------------------------------------------
# 4. Helpers - KEPT, NOT REMOVED
# ------------------------------------------------------------------
def _norm(p: str) -> str:
    p = (p or "").lower().strip().replace(" ", "_").replace("-", "_").replace("/", "_")
    aliases = {
        "dairy": "dairy_cattle", "cow": "dairy_cattle", "cattle": "dairy_cattle",
        "chicken": "broiler", "broilers": "broilers", "broiler": "broilers", "poultry": "broilers",
        "eggs": "egg", "layer": "layers", "layer_hen": "layers",
        "maize_flour": "maize", "corn": "maize",
        "milk_cow": "dairy_cattle", "tomatoes": "tomato", "onions": "onion",
        "potatoes": "potato", "cabbage_head": "cabbage", "sukuma": "kale",
        "bulb_onions": "onion", "cabbages": "cabbage", "kales": "kale",
        "dairy_goat": "dairy_goats", "meat_goat": "meat_goats",
        "wool_sheep": "wool_sheep", "meat_sheep": "meat_hair_sheep", "meat_hair_sheep": "meat_hair_sheep",
        "honey": "honey_bees", "fish": "tilapia",
        "dagaa_omena": "dagaa", "omena": "dagaa",
        "french_beans": "beans", "green_grams": "beans",
        "dual_purpose": "dual_purpose_cattle", "dual_purpose_cattle": "dual_purpose_cattle",
        "indigenous_zebu": "indigenous_zebu", "east_african_zebu": "indigenous_zebu",
        "dual_indigenous_goats": "dual_indigenous_goats", "dual___indigenous_goats": "dual_indigenous_goats",
        "small_east_african": "dual_indigenous_goats", "small_east_african_goat": "meat_goats",
        "kienyeji___indigenous_chicken": "kienyeji_chicken",
        "pigeons___doves": "pigeons", "pigeons_doves": "pigeons",
        "mudfish___lungfish": "mudfish", "african_catfish___clarias": "catfish",
    }
    return aliases.get(p, p)

def _find_in_catalogs(p: str) -> dict | None:
    """Look up a product in LIVESTOCK / CROPS catalogs - returns group + breeds/varieties."""
    for group, data in LIVESTOCK.items():
        for subtype, breeds in data["types"].items():
            if _norm(subtype) == p:
                return {"kind": "livestock", "group": group, "label": data["label"], "subtype": subtype, "breeds": breeds}
            for b in breeds:
                if _norm(b) == p:
                    return {"kind": "livestock", "group": group, "label": data["label"], "subtype": subtype, "breeds": breeds, "breed": b}
    for group, data in CROPS.items():
        for item in data["items"]:
            if _norm(item) == p:
                return {"kind": "crop", "group": group, "label": data["label"], "item": item, "note": data.get("notes", {}).get(item, "")}
    return None

def _catalog_guide(p: str, found: dict) -> dict:
    """Auto-guide for any catalog item without a detailed GUIDES entry."""
    is_livestock = found["kind"] == "livestock"
    if is_livestock:
        return {
            "product": p, "group": found["group"], "kind": "livestock",
            "breeds": found.get("breeds", []),
            "overview": f"{p.replace('_',' ').title()}: Full detailed guide coming - use this cycle. Breeds: {', '.join(found.get('breeds', []))}.",
            "cycle_days": 180,
            "housing": "Clean, dry, ventilated housing. No draught at animal level.",
            "feeding": "Feed per breed requirement + clean water always.",
            "health": "Vaccinate on schedule, deworm, check weekly.",
            "stages": [
                {"day": "0-30", "name": "Start / Stock", "inputs": ["Quality stock / breeds above", "Housing", "Feed"], "practice": "Source certified stock, prepare housing early", "why": "Start determines outcome"},
                {"day": "31-120", "name": "Grow", "inputs": ["Feed", "Vaccines / Deworming", "Clean water"], "practice": "Monitor weekly, vaccinate on schedule", "why": "Early detection saves stock"},
                {"day": "121-180", "name": "Market", "inputs": ["Transport", "Buyer contract"], "practice": "START LOOKING FOR BUYERS 30 DAYS BEFORE SALE", "why": "No buyer = forced low price"},
            ],
            "expected_output": "See KPIs below",
            "kpis": ["Growth / Yield", "Mortality / Loss %", "Cost per unit"],
            "risks": ["Disease -> vaccinate", "Price drop -> contract buyer"],
            "market_timing": "Start buyer search 30 days before sale. Contract buyer beats spot market.",
            "consortium": "Bulk buy inputs, bulk sell, shared transport",
            "input_calculator": {},
            "breed_notes": {},
            "checklist": "Housing dry? Feed weighed? Vaccinated?",
        }
    return {
        "product": p, "group": found["group"], "kind": "crop",
        "note": found.get("note", ""),
        "overview": f"{p.replace('_',' ').title()}: {found.get('note','')} Full detailed guide coming - use this cycle.",
        "cycle_days": 120,
        "housing": "Store dry, ventilated, no light for tubers.",
        "feeding": "Fertilizer per soil test + manure.",
        "health": "Scout pests weekly, spray on threshold.",
        "stages": [
            {"day": "0-14", "name": "Land Prep", "inputs": ["Plough, harrow", "Soil test"], "practice": "Prepare early, soil test", "why": "Good tilth = good germination"},
            {"day": "15-60", "name": "Planting + Growth", "inputs": ["Seed / Seedlings", "Fertilizer", "Pest control"], "practice": "Plant at rains onset, weed 2x", "why": "Weeds cut yield 30%"},
            {"day": "61-120", "name": "Harvest + Sell", "inputs": ["Harvest, grading, transport"], "practice": "START LOOKING FOR BUYERS 14 DAYS BEFORE HARVEST", "why": "No buyer = forced low price"},
        ],
        "expected_output": "See KPIs below",
        "kpis": ["Yield / acre", "Quality grade %", "Cost per kg"],
        "risks": ["Pests / Disease", "Price crash at harvest -> store if you can"],
        "market_timing": "Start buyer search 14 days before harvest. Grade: 1st grade to export / Marikiti, 2nd local.",
        "consortium": "Bulk buy inputs, bulk sell, shared transport",
        "input_calculator": {},
        "breed_notes": {},
        "checklist": "Soil tested? Weeded? Sprayed?",
    }

def get_guide(product: str):
    p = _norm(product)
    if p in GUIDES:
        return {**GUIDES[p], "product": p}
    found = _find_in_catalogs(p)
    if found:
        return _catalog_guide(p, found)
    return {
        "product": p,
        "overview": f"{product.title()}: Full guide coming - use generic cycle below.",
        "cycle_days": 90,
        "housing": "Clean, dry housing / store.",
        "feeding": "Feed / fertilizer per requirement.",
        "health": "Vaccinate / spray on schedule.",
        "stages": [
            {"day": "0-30", "name": "Start", "inputs": ["Seed / Stock", "Inputs per acre / per animal"], "practice": "Prepare early, source quality inputs", "why": "Start determines outcome"},
            {"day": "31-60", "name": "Grow", "inputs": ["Feed / Fertilizer", "Pest / Disease control"], "practice": "Monitor weekly", "why": "Early detection saves yield"},
            {"day": "61-90", "name": "Harvest / Sell", "inputs": ["Harvest, storage, transport"], "practice": "START LOOKING FOR BUYERS 14 DAYS BEFORE HARVEST", "why": "No buyer = forced low price"},
        ],
        "expected_output": "See KPIs below",
        "kpis": ["Yield", "Cost per unit", "Mortality / Loss %"],
        "risks": ["Price drop", "Disease / Pests"],
        "market_timing": "Start buyer search 14 days before harvest.",
        "consortium": "Bulk buy inputs, bulk sell",
        "input_calculator": {},
        "breed_notes": {},
        "checklist": "Prepared early? Monitored weekly?",
    }

def input_calc(product: str, qty: float):
    g = get_guide(product)
    calc = g.get("input_calculator", {})
    out = {k: round(v * qty, 2) for k, v in calc.items() if isinstance(v, (int, float))}
    return {
        "product": _norm(product),
        "quantity": qty,
        "quantity_unit": "birds" if "bird" in str(calc) else "acres" if "acre" in str(calc) else "units",
        "requirements": out,
        "note": "Multiply per-bird / per-acre rate by your quantity",
    }

def timeline_alerts(product: str, start_day: int = 0):
    g = get_guide(product)
    return [{"stage": s["name"], "when": s["day"], "action": s["practice"], "inputs": s["inputs"], "why": s.get("why", "")} for s in g["stages"]]

def list_guides() -> list[dict]:
    return [{"product": k, "overview": v["overview"], "cycle_days": v["cycle_days"], "group": v.get("group", "")} for k, v in GUIDES.items()]

def list_livestock() -> dict:
    return LIVESTOCK

def list_crops() -> dict:
    return CROPS

def list_all_products() -> list[str]:
    out = list(GUIDES.keys())
    for data in LIVESTOCK.values():
        for subtype in data["types"]:
            if _norm(subtype) not in out:
                out.append(_norm(subtype))
    for data in CROPS.values():
        for item in data["items"]:
            if _norm(item) not in out:
                out.append(_norm(item))
    return sorted(out)

def profitability(product: str, qty: float, sell_price_per_unit: float, input_cost_per_unit: float, other_cost_per_unit: float = 0.0) -> dict:
    g = get_guide(product)
    revenue = sell_price_per_unit * qty
    cost = (input_cost_per_unit + other_cost_per_unit) * qty
    profit = revenue - cost
    return {
        "product": _norm(product),
        "quantity": qty,
        "revenue": round(revenue, 2),
        "total_cost": round(cost, 2),
        "profit": round(profit, 2),
        "margin_pct": round((profit / revenue) * 100, 1) if revenue else 0.0,
        "expected_output": g.get("expected_output", ""),
        "verdict": "PROFITABLE" if profit > 0 else "LOSS - check sell price / feed cost",
    }

```python
        "quantity_unit": "birds" if "bird" in str(calc) else "acres" if "acre" in str(calc) else "units",
        "requirements": out,
        "note": "Multiply per-bird / per-acre rate by your quantity",
    }

def timeline_alerts(product: str, start_day: int = 0):
    g = get_guide(product)
    return [{"stage": s["name"], "when": s["day"], "action": s["practice"], "inputs": s["inputs"], "why": s.get("why", "")} for s in g["stages"]]

def list_guides() -> list[dict]:
    return [{"product": k, "overview": v["overview"], "cycle_days": v["cycle_days"], "group": v.get("group", "")} for k, v in GUIDES.items()]

def list_livestock() -> dict:
    return LIVESTOCK

def list_crops() -> dict:
    return CROPS

def list_all_products() -> list[str]:
    out = list(GUIDES.keys())
    for data in LIVESTOCK.values():
        for subtype in data["types"]:
            if _norm(subtype) not in out:
                out.append(_norm(subtype))
    for data in CROPS.values():
        for item in data["items"]:
            if _norm(item) not in out:
                out.append(_norm(item))
    return sorted(out)

def profitability(product: str, qty: float, sell_price_per_unit: float, input_cost_per_unit: float, other_cost_per_unit: float = 0.0) -> dict:
    g = get_guide(product)
    revenue = sell_price_per_unit * qty
    cost = (input_cost_per_unit + other_cost_per_unit) * qty
    profit = revenue - cost
    return {
        "product": _norm(product),
        "quantity": qty,
        "revenue": round(revenue, 2),
        "total_cost": round(cost, 2),
        "profit": round(profit, 2),
        "margin_pct": round((profit / revenue) * 100, 1) if revenue else 0.0,
        "expected_output": g.get("expected_output", ""),
        "verdict": "PROFITABLE" if profit > 0 else "LOSS - check sell price / feed cost",
    }
