"""
EvidLens Price Oracle - Production Guides
Full Production Guide - structure for EVERY commodity.
Livestock (8 groups, Camel / Donkey removed) + Crops (7 groups, all cash crops).
Buyer asks "when do I sell?" - this answers "when do you start, what do you feed, when do you sell".
No DB, no HTTP - pure knowledge.
"""
from typing import Optional

# ------------------------------------------------------------------
# 1. LIVESTOCK CATALOG - Camel, Donkey / Equines, Others REMOVED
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
            "broiler": ["Cobb 500", "Ross 308", "Hubbard"],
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
        "notes": {"Avocado": "Hass, Fuerte", "Banana": "dessert + cooking for market", "Passion Fruit": "yellow, purple", "Citrus": "Oranges, Lemons, Limes, Tangerines", "Apples": "Wambugu apples, growing in Nyeri / Central", "Pears": "Pears, Plums, Peaches"},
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
# 3. DETAILED GUIDES - full stage-by-stage for the core products
# ------------------------------------------------------------------
GUIDES = {
    "broiler": {
        "overview": "Broiler: Day-old to market in 35-42 days. Economics driven by feed (70% of cost), mortality, and market timing.",
        "cycle_days": 42, "group": "poultry",
        "stages": [
            {"day": "0-7", "name": "Brooding", "inputs": ["Heat 32-34C", "Chick starter feed", "Glucose + vitamins", "Newcastle vaccine Day 7"], "practice": "Keep warm, clean water 24h, check chicks every 2h", "why": "First week determines 80% of survival"},
            {"day": "8-21", "name": "Growing", "inputs": ["Grower feed", "Gumboro vaccine Day 14", "Clean litter"], "practice": "Space 10 birds/m2, ventilation", "why": "Fast growth, bone development"},
            {"day": "22-35", "name": "Finishing", "inputs": ["Finisher feed", "Newcastle booster Day 21"], "practice": "Reduce heat, increase feeders", "why": "Weight gain peak"},
            {"day": "36-42", "name": "Marketing", "inputs": ["Withdraw feed 8h before slaughter"], "practice": "START LOOKING FOR BUYERS DAY 30", "why": "Every extra day eats margin - feed cost > price gain"},
        ],
        "expected_output": "2.0-2.2kg live weight at Day 42, FCR 1.6-1.8",
        "kpis": ["Mortality <5%", "FCR <1.8", "Avg weight 2.0kg", "Cost per bird"],
        "risks": ["Heat stress -> ventilation", "Coccidiosis -> clean litter", "Price drop -> sell on Day 35-38 not 45"],
        "market_timing": "Start buyer search Day 30. Sell Day 35-42. Do NOT hold beyond 45 days.",
        "consortium": "Bulk buy feed (save 10-15%), bulk sell to processors, shared transport",
        "input_calculator": {"chick_starter_kg_per_bird": 0.5, "grower_kg_per_bird": 1.5, "finisher_kg_per_bird": 1.8, "total_feed_kg_per_bird": 3.8},
        "breeds": ["Cobb 500", "Ross 308", "Hubbard"],
    },
    "layers": {
        "overview": "Layers: Chick to first egg 18-20 weeks, peak lay 26-32 weeks, end of lay 72 weeks.",
        "cycle_days": 504, "group": "poultry",
        "stages": [
            {"day": "0-56", "name": "Chick", "inputs": ["Chick mash", "Vaccines: Newcastle, Gumboro, Fowl Pox"], "practice": "Brooding 32C, debeaking Week 7-8", "why": "Uniform pullets = uniform lay"},
            {"day": "57-126", "name": "Pullet", "inputs": ["Grower mash", "Lighting 12h"], "practice": "Weigh weekly, target 1.4kg at 18w", "why": "Underweight pullets lay small eggs"},
            {"day": "127-504", "name": "Laying", "inputs": ["Layers mash 110g/bird/day", "Calcium + oyster shell"], "practice": "Lighting 16h, collect eggs 2x/day", "why": "Peak lay 90%+ if feed + light correct"},
        ],
        "expected_output": "280-300 eggs/hen/year, peak 90-95% lay",
        "kpis": ["Hen Housed Egg Production", "Feed per egg <140g", "Mortality <8%"],
        "risks": ["Egg drop -> check feed, water, disease", "Soft shells -> calcium"],
        "market_timing": "Secure egg buyer BEFORE point-of-lay (Week 16). Sell spent hens at Week 72.",
        "consortium": "Bulk feed, bulk egg collection, shared crates",
        "input_calculator": {"feed_kg_per_bird_per_day": 0.11, "total_feed_kg_per_bird_year": 40},
        "breeds": ["ISA Brown", "Hyline", "Lohmann"],
    },
    "maize": {
        "overview": "Maize: Land prep to harvest 90-120 days. Sell window 2-3 months after harvest for best price.",
        "cycle_days": 120, "group": "grains_pulses",
        "stages": [
            {"day": "0-14", "name": "Land Prep", "inputs": ["Plough, harrow", "DAP 50kg/acre at planting"], "practice": "Soil test, early land prep", "why": "Good tilth = good germination"},
            {"day": "15-30", "name": "Planting", "inputs": ["Seed 10kg/acre", "DAP 50kg/acre"], "practice": "Spacing 75x30cm, plant at onset of rains", "why": "Spacing determines yield"},
            {"day": "31-60", "name": "Top Dress + Weeding", "inputs": ["CAN/UREA 50kg/acre at 4-6 weeks"], "practice": "Weed 2x, scout Fall Armyworm", "why": "Weeds cut yield 30%"},
            {"day": "61-120", "name": "Harvest + Drying", "inputs": ["Hermetic bags, moisture meter"], "practice": "Harvest at <14% moisture, dry on tarpaulin", "why": "Aflatoxin risk if wet"},
        ],
        "expected_output": "12-18 bags (90kg)/acre with good practice, 6-8 bags without",
        "kpis": ["Yield bags/acre", "Moisture %", "Aflatoxin test"],
        "risks": ["Fall Armyworm -> scout weekly", "Aflatoxin -> dry properly", "Price crash at harvest -> store 2 months if you can"],
        "market_timing": "Do NOT sell all at harvest. Store 50%, sell 2 months later (+15-25% typical). Check Price Oracle seasonality.",
        "consortium": "Bulk input buying, shared sheller, warehouse receipt",
        "input_calculator": {"seed_kg_per_acre": 10, "dap_kg_per_acre": 50, "can_kg_per_acre": 50},
    },
    "dairy_cattle": {
        "overview": "Dairy: Calf to first calving 24 months, lactation 305 days.",
        "cycle_days": 730, "group": "cattle",
        "stages": [
            {"day": "0-90", "name": "Calf", "inputs": ["Colostrum 4L in 6h", "Milk 4L/day", "Calf pellets"], "practice": "Clean housing, deworm", "why": "Calf growth = future milk"},
            {"day": "91-730", "name": "Heifer", "inputs": ["Hay, dairy meal, minerals"], "practice": "Target 350kg at 15 months for breeding", "why": "Late breeding = lost milk"},
            {"day": "730+", "name": "Lactation", "inputs": ["Dairy meal 2kg + 1kg per 2L milk", "Minerals, water 60L/day"], "practice": "Milk 2x/day, record yield", "why": "Feed drives 70% of milk"},
        ],
        "expected_output": "15-25L/day peak, 305-day lactation",
        "kpis": ["Litres/day", "Calving interval <13 months", "Somatic cell count"],
        "risks": ["Mastitis -> hygiene", "Feed shortage -> preserve silage"],
        "market_timing": "Lock milk buyer / processor contract BEFORE calving.",
        "consortium": "Milk collection centre, bulk feed, shared cooler",
        "input_calculator": {"dairy_meal_kg_per_day": 4, "hay_kg_per_day": 8},
        "breeds": ["Friesian", "Ayrshire", "Jersey", "Guernsey", "Sahiwal", "Boran crosses"],
    },
    "beef_cattle": {
        "overview": "Beef: Weaner to finish 12-18 months. Weight gain + feed cost = profit.",
        "cycle_days": 540, "group": "cattle",
        "stages": [
            {"day": "0-180", "name": "Weaner / Grower", "inputs": ["Pasture + minerals", "Deworm 3-monthly"], "practice": "Weigh monthly, target 0.7kg/day gain", "why": "Slow growth = lost margin"},
            {"day": "181-450", "name": "Growing", "inputs": ["Pasture + supplement", "Vaccines: FMD, LSD, Blackquarter"], "practice": "Rotate pasture, check body condition", "why": "Condition determines price"},
            {"day": "451-540", "name": "Finishing / Marketing", "inputs": ["High energy finish 60 days"], "practice": "START LOOKING FOR BUYERS 60 DAYS BEFORE SALE", "why": "Finished weight fetches premium"},
        ],
        "expected_output": "350-450kg live weight at sale",
        "kpis": ["Daily gain kg/day", "Cost per kg gain", "Dressing %"],
        "risks": ["Drought -> destock early", "Disease -> vaccinate"],
        "market_timing": "Sell at peak condition, not when cash runs out.",
        "consortium": "Shared dip, bulk vaccines, group sale to abattoir",
        "input_calculator": {"supplement_kg_per_day": 2, "mineral_kg_per_month": 1},
        "breeds": ["Boran", "Sahiwal", "Zebu", "Charolais", "Hereford", "Angus", "Brahman"],
    },
    "dairy_goats": {
        "overview": "Dairy Goats: Kid to first kidding 12-14 months, lactation 240-300 days, 1.5-3L/day.",
        "cycle_days": 420, "group": "goats",
        "stages": [
            {"day": "0-60", "name": "Kid", "inputs": ["Colostrum", "Milk 0.5L/day", "Kid pellets"], "practice": "Warm housing, deworm at 4w", "why": "Kid survival = future milk"},
            {"day": "61-365", "name": "Doeling", "inputs": ["Hay, dairy meal, minerals"], "practice": "Target 30kg at 8 months for breeding", "why": "Underweight = poor milk"},
            {"day": "366-420", "name": "Lactation", "inputs": ["Dairy meal 0.5kg/day", "Water 5L/day"], "practice": "Milk 2x/day, record yield", "why": "Feed drives milk"},
        ],
        "expected_output": "1.5-3L/day, 240-300 day lactation",
        "kpis": ["Litres/day", "Kidding interval", "Kid survival %"],
        "risks": ["Pneumonia -> ventilation", "Worms -> deworm"],
        "market_timing": "Lock milk buyer BEFORE kidding. Goat milk sells at premium.",
        "consortium": "Bulk feed, shared buck, group milk collection",
        "input_calculator": {"dairy_meal_kg_per_day": 0.5, "hay_kg_per_day": 1.5},
        "breeds": ["Toggenburg", "Saanen", "Alpine", "German Alpine"],
    },
    "meat_goats": {
        "overview": "Meat Goats: Kid to market 8-12 months, 25-35kg live weight.",
        "cycle_days": 300, "group": "goats",
        "stages": [
            {"day": "0-90", "name": "Kid", "inputs": ["Colostrum", "Milk", "Creep feed"], "practice": "Deworm, vaccinate PPR", "why": "PPR kills 80% if unvaccinated"},
            {"day": "91-300", "name": "Grower / Finishing", "inputs": ["Pasture + supplement", "Minerals"], "practice": "Weigh monthly, START LOOKING FOR BUYERS 30 DAYS BEFORE SALE", "why": "Festive season = best price"},
        ],
        "expected_output": "25-35kg live weight at 10 months",
        "kpis": ["Daily gain", "Mortality <10%", "Sale weight"],
        "risks": ["PPR -> vaccinate", "Drought -> sell early"],
        "market_timing": "Sell at Eid / Christmas / weddings - price +20-30%.",
        "consortium": "Bulk vaccines, group sale",
        "input_calculator": {"supplement_kg_per_day": 0.3},
        "breeds": ["Boer", "Galla", "Small East African Goat"],
    },
    "sheep": {
        "overview": "Sheep: Lamb to market 8-12 months. Dorper for meat, Merino for wool.",
        "cycle_days": 300, "group": "sheep",
        "stages": [
            {"day": "0-90", "name": "Lamb", "inputs": ["Colostrum", "Creep feed"], "practice": "Dock + deworm", "why": "Early growth sets frame"},
            {"day": "91-300", "name": "Grower / Finishing", "inputs": ["Pasture + supplement"], "practice": "Shear wool sheep at 8 months", "why": "Wool + meat = double income"},
        ],
        "expected_output": "30-40kg live weight (Dorper), wool 3-4kg/sheep/year (Merino)",
        "kpis": ["Daily gain", "Wool kg", "Mortality"],
        "risks": ["Worms", "Foot rot -> dry housing"],
        "market_timing": "Sell at festive season. Shear before rains.",
        "consortium": "Bulk vaccines, group shear / sale",
        "input_calculator": {"supplement_kg_per_day": 0.3},
        "breeds": ["Dorper", "Red Maasai", "Blackhead Persian", "Merino", "Corriedale"],
    },
    "pigs": {
        "overview": "Pigs: Piglet to market 6-7 months, 90-110kg. Feed 70% of cost.",
        "cycle_days": 200, "group": "pigs",
        "stages": [
            {"day": "0-56", "name": "Piglet", "inputs": ["Creep feed", "Iron injection Day 3"], "practice": "Warm pen, wean at 8 weeks", "why": "Weaning weight sets finish time"},
            {"day": "57-140", "name": "Grower", "inputs": ["Grower feed", "Deworm"], "practice": "Space 1m2/pig, clean pen daily", "why": "Clean = fast growth"},
            {"day": "141-200", "name": "Finisher / Marketing", "inputs": ["Finisher feed"], "practice": "START LOOKING FOR BUYERS DAY 150", "why": "Every extra week eats margin"},
        ],
        "expected_output": "90-110kg at 6-7 months, FCR 2.8-3.2",
        "kpis": ["Daily gain 0.7kg+", "FCR", "Mortality <8%"],
        "risks": ["African Swine Fever -> biosecurity, no swill", "Diarrhoea -> hygiene"],
        "market_timing": "Contract with butcher / processor BEFORE finishing.",
        "consortium": "Bulk feed, group sale to processor",
        "input_calculator": {"feed_kg_per_pig_total": 250},
        "breeds": ["Large White", "Landrace", "Duroc", "Hampshire", "Large Black", "Indigenous / Local pigs"],
    },
    "kienyeji_chicken": {
        "overview": "Kienyeji: Chick to market 5-6 months, hen to lay 6 months. Low input, hardy.",
        "cycle_days": 180, "group": "poultry",
        "stages": [
            {"day": "0-42", "name": "Chick", "inputs": ["Chick mash", "Newcastle vaccine"], "practice": "Brood 4 weeks, protect from predators", "why": "Chick loss is #1 loss"},
            {"day": "43-180", "name": "Grower / Lay", "inputs": ["Grower mash + scavenging", "Greens"], "practice": "Vaccinate Newcastle every 3 months", "why": "Newcastle wipes flock in days"},
        ],
        "expected_output": "1.2-1.5kg cock at 5-6 months, 120-150 eggs/hen/year",
        "kpis": ["Mortality", "Eggs/hen", "Sale weight"],
        "risks": ["Newcastle -> vaccinate", "Predators -> secure housing"],
        "market_timing": "Kienyeji fetches premium at festive season +30%.",
        "consortium": "Bulk vaccines, group sale",
        "input_calculator": {"feed_kg_per_bird_per_day": 0.06},
        "breeds": ["Kienyeji / Indigenous Chicken"],
    },
    "improved_kienyeji": {
        "overview": "Improved Kienyeji: Kenbro / Kuroiler / Rainbow Rooster - faster than kienyeji, hardier than broiler.",
        "cycle_days": 150, "group": "poultry",
        "stages": [
            {"day": "0-42", "name": "Chick", "inputs": ["Chick mash", "Vaccines"], "practice": "Brood 4 weeks", "why": "Uniform growth"},
            {"day": "43-150", "name": "Grower / Lay", "inputs": ["Grower + layers mash"], "practice": "Vaccinate Newcastle, sell cocks at 4-5 months", "why": "Cocks sell first, hens lay"},
        ],
        "expected_output": "Cock 2.0-2.5kg at 4-5 months, hen 180-220 eggs/year",
        "kpis": ["Weight", "Eggs/hen", "Mortality <10%"],
        "risks": ["Newcastle", "Feed cost"],
        "market_timing": "Sell cocks festive, keep hens for eggs.",
        "consortium": "Bulk feed, group sale",
        "input_calculator": {"feed_kg_per_bird_per_day": 0.08},
        "breeds": ["Kenbro", "Kuroiler", "Rainbow Rooster"],
    },
    "ducks": {
        "overview": "Ducks: Day-old to market 7-8 weeks (meat), lay from 5-6 months.",
        "cycle_days": 56, "group": "poultry",
        "stages": [
            {"day": "0-21", "name": "Duckling", "inputs": ["Starter", "Water for head-dipping"], "practice": "No swimming until 3 weeks, warm brooder", "why": "Chilling kills ducklings"},
            {"day": "22-56", "name": "Grower / Marketing", "inputs": ["Grower feed", "Greens"], "practice": "START LOOKING FOR BUYERS DAY 35", "why": "Duck market is niche - find buyer early"},
        ],
        "expected_output": "2.5-3.5kg Pekin at 7-8 weeks, 200+ eggs/year (Khaki Campbell)",
        "kpis": ["Weight", "Eggs/year", "Mortality"],
        "risks": ["Niche market -> secure buyer first", "Wet litter -> disease"],
        "market_timing": "Find restaurant / hotel buyer BEFORE hatching.",
        "consortium": "Group sale to restaurants",
        "input_calculator": {"feed_kg_per_bird_total": 7},
        "breeds": ["Pekin", "Muscovy", "Khaki Campbell"],
    },
    "turkeys": {
        "overview": "Turkeys: Poult to market 16-20 weeks, 7-12kg. Premium festive bird.",
        "cycle_days": 140, "group": "poultry",
        "stages": [
            {"day": "0-56", "name": "Poult", "inputs": ["Turkey starter 28% protein", "Heat 35C"], "practice": "Teach to eat / drink, keep dry", "why": "Poults starve if not taught"},
            {"day": "57-140", "name": "Grower / Finishing", "inputs": ["Grower feed", "Greens"], "practice": "START LOOKING FOR BUYERS DAY 90 - Christmas market", "why": "90% of turkey sales = Dec"},
        ],
        "expected_output": "7-12kg at 16-20 weeks",
        "kpis": ["Weight", "Mortality <15%", "Feed cost"],
        "risks": ["Blackhead disease", "Small market - buyer first"],
        "market_timing": "Hatch Aug-Sep for Christmas sale. No buyer = no sale.",
        "consortium": "Group Christmas sale",
        "input_calculator": {"feed_kg_per_bird_total": 25},
    },
    "geese": {
        "overview": "Geese: Gosling to market 16-20 weeks. Grass-fed, low feed cost.",
        "cycle_days": 140, "group": "poultry",
        "stages": [
            {"day": "0-28", "name": "Gosling", "inputs": ["Starter", "Grass"], "practice": "Warm, dry, grass access", "why": "Grass = cheap feed"},
            {"day": "29-140", "name": "Grower", "inputs": ["Grass + grain supplement"], "practice": "Pasture + water for swimming", "why": "Grass-fed = low cost"},
        ],
        "expected_output": "4-6kg at 16-20 weeks",
        "kpis": ["Weight", "Mortality"],
        "risks": ["Predators", "Niche market"],
        "market_timing": "Festive / hotel market. Buyer first.",
        "consortium": "Group sale",
        "input_calculator": {"grain_kg_per_bird_total": 8},
    },
    "guinea_fowl": {
        "overview": "Guinea Fowl: Keet to market 16-20 weeks. Hardy, noisy, pest control.",
        "cycle_days": 140, "group": "poultry",
        "stages": [
            {"day": "0-42", "name": "Keet", "inputs": ["Starter", "Heat"], "practice": "Keep dry, protect from cold", "why": "Keets chill easily"},
            {"day": "43-140", "name": "Grower", "inputs": ["Scavenging + supplement"], "practice": "Free range, START LOOKING FOR BUYERS DAY 100", "why": "Niche market"},
        ],
        "expected_output": "1.2-1.5kg at 16-20 weeks",
        "kpis": ["Weight", "Mortality"],
        "risks": ["Predators", "Niche market"],
        "market_timing": "Hotel / festive market.",
        "consortium": "Group sale",
        "input_calculator": {"feed_kg_per_bird_per_day": 0.05},
    },
    "quails": {
        "overview": "Quails: Chick to lay 6 weeks, to market 5-6 weeks. Fastest turnaround.",
        "cycle_days": 42, "group": "poultry",
        "stages": [
            {"day": "0-21", "name": "Chick", "inputs": ["Quail starter 28%", "Heat 35C"], "practice": "Small drinkers, no drowning", "why": "Quail chicks drown easily"},
            {"day": "22-42", "name": "Grower / Lay", "inputs": ["Layers mash", "Calcium"], "practice": "Lighting 16h, collect eggs 2x/day, START LOOKING FOR BUYERS DAY 25", "why": "Egg market is volatile - buyer first"},
        ],
        "expected_output": "250-300 eggs/hen/year, meat bird 150-200g at 5-6 weeks",
        "kpis": ["Lay %", "Eggs/year", "Mortality"],
        "risks": ["Egg price crash", "Heat stress"],
        "market_timing": "Contract egg buyer BEFORE stocking.",
        "consortium": "Bulk feed, group egg sale",
        "input_calculator": {"feed_kg_per_bird_per_day": 0.025},
    },
    "pigeons": {
        "overview": "Pigeons / Doves: Squab at 4 weeks. Low input, niche market.",
        "cycle_days": 28, "group": "poultry",
        "stages": [
            {"day": "0-28", "name": "Squab", "inputs": ["Parent-fed", "Grain for parents"], "practice": "Clean loft, pair breeding", "why": "Parents feed squab"},
        ],
        "expected_output": "Squab 300-400g at 4 weeks, 12-16 squabs/pair/year",
        "kpis": ["Squabs/pair/year", "Mortality"],
        "risks": ["Disease - clean loft", "Niche market"],
        "market_timing": "Restaurant / pet market. Buyer first.",
        "consortium": "Group sale",
        "input_calculator": {"grain_kg_per_pair_per_month": 3},
    },
    "honey_bees": {
        "overview": "Honey Bees: Hive to first harvest 3-6 months. Low labour, high margin.",
        "cycle_days": 180, "group": "bees",
        "stages": [
            {"day": "0-30", "name": "Colonisation", "inputs": ["Hive, wax foundation", "Bait"], "practice": "Place hive near flowers + water, shade", "why": "Colonisation = 50% fail if site wrong"},
            {"day": "31-180", "name": "Build-up + Harvest", "inputs": ["Hive inspection monthly"], "practice": "Inspect monthly, harvest when 70% capped", "why": "Harvest too early = unripe honey"},
        ],
        "expected_output": "10-20kg honey/hive/harvest, 2 harvests/year",
        "kpis": ["Honey kg/hive", "Colonisation %", "Absconding %"],
        "risks": ["Absconding -> shade + water", "Pests - wax moth", "Pesticide spray nearby"],
        "market_timing": "Sell raw + processed. Branded honey = 2x price.",
        "consortium": "Bulk hives, shared extractor, joint branding",
        "input_calculator": {"hives_per_acre": 5},
        "breeds": ["Apis mellifera scutellata"],
    },
    "stingless_bees": {
        "overview": "Stingless Bees: Small hive, medicinal honey, premium price.",
        "cycle_days": 365, "group": "bees",
        "stages": [
            {"day": "0-90", "name": "Colonisation", "inputs": ["Log / box hive"], "practice": "Shade, near flowers, no disturbance", "why": "Disturbance = absconding"},
            {"day": "91-365", "name": "Harvest", "inputs": ["Syringe harvest"], "practice": "Harvest 1-2x/year, leave 30% for colony", "why": "Over-harvest kills colony"},
        ],
        "expected_output": "0.5-1kg honey/hive/year, premium price 3-5x honey bee",
        "kpis": ["Honey kg/hive", "Survival %"],
        "risks": ["Over-harvest", "Ants"],
        "market_timing": "Medicinal / niche market. Buyer first.",
        "consortium": "Group branding",
        "input_calculator": {"hives_per_acre": 10},
    },
    "tilapia": {
        "overview": "Tilapia: Fingerling to market 6-8 months, 300-500g. Pond or cage.",
        "cycle_days": 210, "group": "fish",
        "stages": [
            {"day": "0-30", "name": "Fingerling", "inputs": ["Fingerlings 5g", "Pond fertilisation"], "practice": "Stock 3/m2, feed 5% body weight", "why": "Stocking density sets growth"},
            {"day": "31-180", "name": "Grow-out", "inputs": ["Floating feed 28%", "Water exchange"], "practice": "Feed 3x/day, check oxygen, START LOOKING FOR BUYERS DAY 150", "why": "Feed = 70% cost"},
            {"day": "181-210", "name": "Harvest", "inputs": ["Nets, ice"], "practice": "Harvest early morning, ice immediately", "why": "Fresh = price"},
        ],
        "expected_output": "300-500g at 6-8 months, FCR 1.5-1.8",
        "kpis": ["Weight", "FCR", "Survival >85%", "Oxygen mg/L"],
        "risks": ["Low oxygen -> aeration", "Feed cost -> use local + floating mix"],
        "market_timing": "Contract buyer / mama karanga BEFORE harvest. Fish spoils in hours.",
        "consortium": "Bulk fingerlings, bulk feed, shared transport + ice",
        "input_calculator": {"feed_kg_per_fish": 1.0},
        "breeds": ["Nile Tilapia"],
    },
    "catfish": {
        "overview": "Catfish: Fingerling to market 6-8 months, 800g-1.2kg. Hardy, air-breathing.",
        "cycle_days": 210, "group": "fish",
        "stages": [
            {"day": "0-30", "name": "Fingerling", "inputs": ["Fingerlings", "Tank / pond"], "practice": "Stock 5/m2, feed 5% body weight", "why": "Cannibalism if size mixed - grade"},
            {"day": "31-210", "name": "Grow-out", "inputs": ["Feed 32%", "Water change"], "practice": "Grade monthly, feed 2x/day", "why": "Grading stops cannibalism"},
        ],
        "expected_output": "800g-1.2kg at 6-8 months",
        "kpis": ["Weight", "Survival", "FCR"],
        "risks": ["Cannibalism -> grade", "Water quality"],
        "market_timing": "Catfish market is smaller - buyer first. Smoked catfish = higher margin.",
        "consortium": "Bulk feed, shared smoking kiln",
        "input_calculator": {"feed_kg_per_fish": 1.5},
        "breeds": ["African Catfish / Clarias"],
    },
    "rainbow_trout": {
        "overview": "Rainbow Trout: Cold water only (Nyeri highlands). Fingerling to market 9-12 months.",
        "cycle_days": 330, "group": "fish",
        "stages": [
            {"day": "0-60", "name": "Fry", "inputs": ["Fry", "Raceway / cold water 10-16C"], "practice": "Oxygen >6mg/L, feed 5% body weight", "why": "Warm water kills trout"},
            {"day": "61-330", "name": "Grow-out", "inputs": ["Trout feed 40% protein"], "practice": "Flow-through water, START LOOKING FOR BUYERS DAY 270", "why": "Hotel market = premium"},
        ],
        "expected_output": "300-500g at 9-12 months",
        "kpis": ["Weight", "Oxygen", "Survival"],
        "risks": ["Warm water", "Feed cost - imported"],
        "market_timing": "Hotel / restaurant contract BEFORE stocking.",
        "consortium": "Group fingerling order, shared feed import",
        "input_calculator": {"feed_kg_per_fish": 1.2},
    },
    "common_carp": {
        "overview": "Common Carp: Hardy pond fish, 6-9 months to market.",
        "cycle_days": 240, "group": "fish",
        "stages": [
            {"day": "0-30", "name": "Fingerling", "inputs": ["Fingerlings"], "practice": "Stock 2/m2", "why": "Carp grows on natural food + supplement"},
            {"day": "31-240", "name": "Grow-out", "inputs": ["Supplement feed", "Pond fertilisation"], "practice": "Feed 2x/day", "why": "Slow but cheap"},
        ],
        "expected_output": "500g-1kg at 6-9 months",
        "kpis": ["Weight", "Survival"],
        "risks": ["Mud taste -> purge 3 days in clean water"],
        "market_timing": "Purge before sale - muddy taste = rejection.",
        "consortium": "Bulk fingerlings",
        "input_calculator": {"feed_kg_per_fish": 0.8},
    },
    "mudfish": {
        "overview": "Mudfish / Lungfish: Hardy, air-breathing, swamp ponds. 8-12 months.",
        "cycle_days": 300, "group": "fish",
        "stages": [
            {"day": "0-60", "name": "Juvenile", "inputs": ["Juveniles", "Muddy pond"], "practice": "Low stocking, feed trash fish / pellets", "why": "Carnivorous - needs protein"},
            {"day": "61-300", "name": "Grow-out", "inputs": ["Protein feed"], "practice": "Feed evening, START LOOKING FOR BUYERS DAY 240", "why": "Niche market"},
        ],
        "expected_output": "500g-1kg at 8-12 months",
        "kpis": ["Weight", "Survival"],
        "risks": ["Escape - mudfish burrows", "Niche market"],
        "market_timing": "Local market / smoked. Buyer first.",
        "consortium": "Group sale",
        "input_calculator": {"feed_kg_per_fish": 1.0},
    },
    "nile_perch": {
        "overview": "Nile Perch: Lake Victoria fishery - NOT pond culture. Capture + cage.",
        "cycle_days": 365, "group": "fish",
        "stages": [
            {"day": "0-365", "name": "Capture / Cage", "inputs": ["Boat, nets / cage", "Licence"], "practice": "Legal mesh size, cold chain", "why": "Illegal mesh = fine + stock collapse"},
        ],
        "expected_output": "Depends on lake / cage - 1-3kg per fish",
        "kpis": ["Catch kg/day", "Cold chain hours"],
        "risks": ["Overfishing", "No cold chain = spoilage"],
        "market_timing": "Factory / export contract. Ice immediately.",
        "consortium": "Beach Management Unit, shared ice",
        "input_calculator": {"ice_kg_per_kg_fish": 1},
    },
    "dagaa": {
        "overview": "Dagaa / Omena: Lake capture, sun-dried. Small fish, big volume.",
        "cycle_days": 1, "group": "fish",
        "stages": [
            {"day": "0-1", "name": "Catch + Dry", "inputs": ["Boat, nets, drying racks"], "practice": "Dry same day on raised racks, not ground", "why": "Ground drying = sand + contamination"},
        ],
        "expected_output": "Sun-dried dagaa, 10kg fresh = 3kg dried",
        "kpis": ["Drying loss %", "Contamination"],
        "risks": ["Rain at drying", "Aflatoxin if damp"],
        "market_timing": "Sell dried to feed millers + human market. Dried stores 3 months.",
        "consortium": "Shared drying racks, bulk sale",
        "input_calculator": {"drying_rack_m2_per_100kg": 20},
    },
    "ornamental_fish": {
        "overview": "Ornamental Fish: Guppies, goldfish, cichlids. Aquarium market, export.",
        "cycle_days": 90, "group": "fish",
        "stages": [
            {"day": "0-30", "name": "Breeding", "inputs": ["Broodstock, tanks"], "practice": "Separate breeders, feed live food", "why": "Colour + health = price"},
            {"day": "31-90", "name": "Grow-out / Sale", "inputs": ["Tanks, oxygen"], "practice": "Grade by colour, START LOOKING FOR BUYERS DAY 60", "why": "Pet shop / export buyer first"},
        ],
        "expected_output": "Depends on species - 100s of fry per pair",
        "kpis": ["Fry survival", "Colour grade"],
        "risks": ["Disease - quarantine new fish", "Small market"],
        "market_timing": "Pet shop contract. Export needs licence.",
        "consortium": "Group export",
        "input_calculator": {"tanks_per_100_fish": 2},
    },
    "rabbits": {
        "overview": "Rabbits: Doe to kindling 31 days, kit to market 12-16 weeks, 2-2.5kg.",
        "cycle_days": 112, "group": "rabbits",
        "stages": [
            {"day": "0-31", "name": "Gestation", "inputs": ["Doe feed", "Nest box"], "practice": "Quiet, clean cage, nest box Day 28", "why": "Stress = abortion"},
            {"day": "32-112", "name": "Kindling / Grower", "inputs": ["Doe + kit feed", "Hay"], "practice": "Wean at 6-8 weeks, START LOOKING FOR BUYERS DAY 80", "why": "Rabbit market is niche - buyer first"},
        ],
        "expected_output": "2-2.5kg at 12-16 weeks, 6-8 kits/litter, 5 litters/year",
        "kpis": ["Kits/litter", "Mortality", "Weight"],
        "risks": ["Coccidiosis -> clean cages", "Heat stress", "Niche market"],
        "market_timing": "Contract with hotel / butcher BEFORE breeding. Rabbit meat is premium, not mass.",
        "consortium": "Bulk feed, group sale to hotels",
        "input_calculator": {"feed_kg_per_doe_per_day": 0.15},
        "breeds": ["New Zealand White", "California White", "Chinchilla", "Flemish Giant", "Angora"],
    },
    "beans": {
        "overview": "Beans: Plant to harvest 75-90 days. Fast cash crop, fix nitrogen, sell dry.",
        "cycle_days": 90, "group": "grains_pulses",
        "stages": [
            {"day": "0-14", "name": "Land Prep", "inputs": ["Plough, harrow", "DAP 25kg/acre"], "practice": "Fine tilth, plant at rains onset", "why": "Even germination"},
            {"day": "15-45", "name": "Growth", "inputs": ["Weed 2x", "Scout bean fly / aphids"], "practice": "Weed early, stake climbing varieties", "why": "Weeds cut yield 40%"},
            {"day": "46-90", "name": "Harvest + Dry", "inputs": ["Tarpaulin, hermetic bags"], "practice": "Harvest when pods dry, thresh, dry to <13%", "why": "Wet beans rot / weevils"},
        ],
        "expected_output": "6-9 bags (90kg)/acre",
        "kpis": ["Yield bags/acre", "Moisture %", "Weevil damage %"],
        "risks": ["Bean fly", "Rain at harvest -> mould"],
        "market_timing": "Store 1-2 months after harvest - price rises as supply falls.",
        "consortium": "Bulk seed, shared thresher",
        "input_calculator": {"seed_kg_per_acre": 25, "dap_kg_per_acre": 25},
    },
    "rice": {
        "overview": "Rice (Mwea / rainfed): Nursery to harvest 110-140 days.",
        "cycle_days": 130, "group": "grains_pulses",
        "stages": [
            {"day": "0-21", "name": "Nursery", "inputs": ["Seed 20kg/acre", "Nursery bed"], "practice": "Level nursery, keep wet", "why": "Strong seedlings = strong crop"},
            {"day": "22-60", "name": "Transplant + Tillering", "inputs": ["DAP / NPK", "Water control"], "practice": "Transplant 2-3 seedlings/hill, weed", "why": "Tillering sets yield"},
            {"day": "61-130", "name": "Grain Fill + Harvest", "inputs": ["Top dress CAN", "Bird control"], "practice": "Harvest at 85% yellowing, dry to 14%", "why": "Shattering loss if late"},
        ],
        "expected_output": "15-22 bags (50kg paddy)/acre",
        "kpis": ["Yield bags/acre", "Milling recovery %", "Moisture %"],
        "risks": ["Birds", "Blast disease"],
        "market_timing": "Sell milled rice, not paddy - +30% margin. Check Oracle for paddy vs milled spread.",
        "consortium": "Shared mill, bulk inputs",
        "input_calculator": {"seed_kg_per_acre": 20, "fertilizer_kg_per_acre": 75},
    },
    "tomato": {
        "overview": "Tomato: Nursery to harvest 75-90 days. High value, high risk - price swings 2x in a week.",
        "cycle_days": 90, "group": "vegetables",
        "stages": [
            {"day": "0-21", "name": "Nursery", "inputs": ["Seed 100g/acre", "Nursery trays"], "practice": "Hardening 3 days before transplant", "why": "Weak seedlings die"},
            {"day": "22-60", "name": "Growth + Staking", "inputs": ["CAN, NPK", "Fungicide (blight)", "Stakes / twine"], "practice": "Stake early, prune, scout Tuta absoluta", "why": "Tuta can wipe 80%"},
            {"day": "61-90", "name": "Harvest", "inputs": ["Crates, not sacks"], "practice": "Harvest every 2-3 days, grade, sell same day", "why": "Tomato bruises = 50% loss"},
        ],
        "expected_output": "8-12 tonnes/acre with staking + spray",
        "kpis": ["Crates/acre", "Marketable %", "Loss %"],
        "risks": ["Tuta absoluta", "Late blight", "Price crash at glut"],
        "market_timing": "Stagger planting 2 weeks apart. Never plant all at once - glut kills price.",
        "consortium": "Shared spray pump, bulk crates, joint transport to Marikiti",
        "input_calculator": {"seed_g_per_acre": 100, "fertilizer_kg_per_acre": 100, "crates_per_acre": 400},
    },
    "onion": {
        "overview": "Onion: Nursery to harvest 120-150 days. Stores well - best seller holds 2-3 months.",
        "cycle_days": 140, "group": "vegetables",
        "stages": [
            {"day": "0-35", "name": "Nursery", "inputs": ["Seed 1kg/acre"], "practice": "Thin nursery, water daily", "why": "Thick seedlings = small bulbs"},
            {"day": "36-110", "name": "Bulbing", "inputs": ["CAN top dress", "Weed 3x"], "practice": "Stop watering 2 weeks before harvest", "why": "Dry necks store longer"},
            {"day": "111-140", "name": "Harvest + Cure", "inputs": ["Curing shed, nets"], "practice": "Cure 10 days in shade, grade", "why": "Cured onion stores 3 months"},
        ],
        "expected_output": "8-12 tonnes/acre",
        "kpis": ["Bags/acre", "Storage loss %"],
        "risks": ["Purple blotch", "Thrips"],
        "market_timing": "Cure + store 1 month - price typically +20% after harvest glut.",
        "consortium": "Bulk seed, shared curing shed",
        "input_calculator": {"seed_kg_per_acre": 1, "fertilizer_kg_per_acre": 100},
    },
    "potato": {
        "overview": "Potato: Plant to harvest 90-120 days. Seed quality = 50% of yield.",
        "cycle_days": 110, "group": "vegetables",
        "stages": [
            {"day": "0-14", "name": "Planting", "inputs": ["Certified seed 800kg/acre", "DAP 100kg/acre"], "practice": "Sprout seed 2 weeks, spacing 75x30cm", "why": "Certified seed doubles yield"},
            {"day": "15-70", "name": "Growth + Earthing", "inputs": ["Earth up 2x", "Blight spray"], "practice": "Earth up at 4 + 8 weeks, scout blight", "why": "Blight kills in 7 days"},
            {"day": "71-110", "name": "Harvest", "inputs": ["Sacks, grading"], "practice": "Harvest when vines dry, grade, store dark", "why": "Green potato = poison + no sale"},
        ],
        "expected_output": "60-100 bags (50kg)/acre certified seed, 30-40 uncertified",
        "kpis": ["Bags/acre", "Blight incidence", "Storage loss %"],
        "risks": ["Late blight", "Bacterial wilt - rotate"],
        "market_timing": "Grade: 1st grade to Marikiti, 2nd to local. Don't mix.",
        "consortium": "Bulk certified seed, shared sprayer",
        "input_calculator": {"seed_kg_per_acre": 800, "dap_kg_per_acre": 100},
    },
    "egg": {
        "overview": "Eggs: See layers guide. This is the selling guide - grade, pack, price per tray.",
        "cycle_days": 504, "group": "poultry",
        "stages": [{"day": "0-504", "name": "Laying (see layers)", "inputs": ["Layers mash", "Oyster shell"], "practice": "Collect 2x/day, grade, store cool", "why": "Clean graded eggs fetch +15%"}],
        "expected_output": "280-300 eggs/hen/year",
        "kpis": ["Lay %", "Breakage %", "Feed per tray"],
        "risks": ["Breakage -> crates", "Price drop -> contract buyer"],
        "market_timing": "Contract with school / hotel / shop - daily off-take beats spot market.",
        "consortium": "Bulk crates, joint delivery route",
        "input_calculator": {"feed_kg_per_bird_per_day": 0.11},
    },
    "milk": {
        "overview": "Milk: See dairy_cattle guide. This is daily selling - hygiene + cold chain.",
        "cycle_days": 305, "group": "cattle",
        "stages": [{"day": "0-305", "name": "Lactation (see dairy_cattle)", "inputs": ["Dairy meal", "Minerals"], "practice": "Milk 2x/day, chill within 2h", "why": "Warm milk sours, buyer rejects"}],
        "expected_output": "15-25L/day peak",
        "kpis": ["Litres/day", "Rejection %"],
        "risks": ["Mastitis", "No cooler -> souring"],
        "market_timing": "Deliver morning + evening. Processor contract = stable price.",
        "consortium": "Collection centre + cooler",
        "input_calculator": {"dairy_meal_kg_per_day": 4},
    },
    "tea": {
        "overview": "Tea: #1 export. Plant to first pluck 18-24 months, productive 30+ years.",
        "cycle_days": 730, "group": "traditional_cash_crops",
        "stages": [
            {"day": "0-180", "name": "Establishment", "inputs": ["Seedlings 5000/acre", "Mulch", "NPK"], "practice": "Shade, water, weed", "why": "Establishment sets 30-year yield"},
            {"day": "181-730", "name": "Formative Pruning", "inputs": ["Pruning", "Fertilizer"], "practice": "Prune to table height, pluck light", "why": "Table shape = plucking efficiency"},
            {"day": "731+", "name": "Plucking", "inputs": ["Fertilizer 150kg/acre/year", "Plucking labour"], "practice": "Pluck 2 leaves + bud every 7-10 days", "why": "Fine plucking = premium price"},
        ],
        "expected_output": "800-1200kg made tea/acre/year mature",
        "kpis": ["Kg green leaf/acre", "Quality %", "Fertilizer use"],
        "risks": ["Hail", "Low factory price", "Labour shortage"],
        "market_timing": "Deliver to factory same day. KTDA / factory contract is everything.",
        "consortium": "Factory / cooperative, bulk fertilizer",
        "input_calculator": {"seedlings_per_acre": 5000, "fertilizer_kg_per_acre_per_year": 150},
    },
    "coffee": {
        "overview": "Coffee: Arabica / Robusta. Plant to first crop 24-30 months, productive 20+ years.",
        "cycle_days": 900, "group": "traditional_cash_crops",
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
    },
    "avocado": {
        "overview": "Avocado: Hass / Fuerte. Graft to first fruit 2-3 years, peak 5-15 years.",
        "cycle_days": 1095, "group": "fruits",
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
    },
    "macadamia": {
        "overview": "Macadamia: Graft to first nut 3-4 years, peak 8-20 years. High value, low labour.",
        "cycle_days": 1460, "group": "nuts_oil_crops",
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
    },
}

# ------------------------------------------------------------------
# 4. Helpers
# ------------------------------------------------------------------
def _norm(p: str) -> str:
    p = (p or "").lower().strip().replace(" ", "_").replace("-", "_").replace("/", "_")
    aliases = {
        "dairy": "dairy_cattle", "cow": "dairy_cattle", "cattle": "dairy_cattle",
        "chicken": "broiler", "broilers": "broiler", "poultry": "broiler",
        "eggs": "egg", "layer": "layers", "layer_hen": "layers",
        "maize_flour": "maize", "corn": "maize",
        "milk_cow": "dairy_cattle", "tomatoes": "tomato", "onions": "onion",
        "potatoes": "potato", "cabbage_head": "cabbage", "sukuma": "kale",
        "bulb_onions": "onion", "cabbages": "cabbage", "kales": "kale",
        "dairy_goat": "dairy_goats", "meat_goat": "meat_goats",
        "wool_sheep": "sheep", "meat_sheep": "sheep",
        "honey": "honey_bees", "fish": "tilapia",
        "dagaa_omena": "dagaa", "omena": "dagaa",
        "french_beans": "beans", "green_grams": "beans",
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
        }
    return {
        "product": p, "group": found["group"], "kind": "crop",
        "note": found.get("note", ""),
        "overview": f"{p.replace('_',' ').title()}: {found.get('note','')} Full detailed guide coming - use this cycle.",
        "cycle_days": 120,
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
    }

def input_calc(product: str, qty: float):
    g = get_guide(product)
    calc = g.get("input_calculator", {})
    out = {k: round(v * qty, 2) for k, v in calc.items()}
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
