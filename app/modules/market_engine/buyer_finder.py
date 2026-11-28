# app/modules/market_engine/buyer_finder.py - PRODUCTION - Buyer finding, LIVE ONLY
# Volza = UI + URL REMAINS, KEY REMOVED. No VOLZA_API_KEY, no paid API call.
# LinkedIn/Alibaba = deep-links, NOT scraping. No fake contacts.
# Free: ImportYeti + OpenCorporates live + ITC TradeMap + Alibaba/TradeKey + LinkedIn + KEPROBA
import urllib.parse
import httpx

# Volza website search URL REMAINS - user clicks through, no key needed
VOLZA_SEARCH_URL = "https://www.volza.com/search"

# Curated fairs - public event names/dates only, no trade values invented
TRADE_FAIRS = [
    {"name": "Fruit Logistica", "city": "Berlin, Germany", "month": "Feb", "url": "https://www.fruitlogistica.com", "products": ["avocado", "mango", "flowers", "french beans", "pineapple"]},
    {"name": "Gulfood", "city": "Dubai, UAE", "month": "Feb", "url": "https://www.gulfood.com", "products": ["tea", "coffee", "honey", "spices", "juice"]},
    {"name": "BioFach", "city": "Nuremberg, Germany", "month": "Feb", "url": "https://www.biofach.de", "products": ["tea", "coffee", "honey", "macadamia"]},
    {"name": "SIAL Paris", "city": "Paris, France", "month": "Oct", "url": "https://www.sialparis.com", "products": ["tea", "coffee", "avocado", "mango", "juice"]},
    {"name": "Anuga", "city": "Cologne, Germany", "month": "Oct", "url": "https://www.anuga.com", "products": ["tea", "coffee", "honey", "juice", "snacks"]},
    {"name": "IFTF - International Floriculture Trade Fair", "city": "Vijfhuizen, Netherlands", "month": "Nov", "url": "https://www.iftf.nl", "products": ["flowers", "roses"]},
    {"name": "Macfrut", "city": "Rimini, Italy", "month": "May", "url": "https://www.macfrut.com", "products": ["avocado", "mango", "pineapple", "tomato"]},
]

def linkedin_search_link(product: str, country: str):
    q = f"Import Manager {product} {country}"
    return f"https://www.linkedin.com/search/results/people/?keywords={urllib.parse.quote(q)}"

def alibaba_links(product: str, country: str):
    q = urllib.parse.quote(product)
    return [
        {"label": "Browse RFQs on Alibaba", "url": f"https://www.alibaba.com/trade/search?searchText={q}"},
        {"label": "Browse Buyers on TradeKey", "url": f"https://www.tradekey.com/buyer/{q}.html"},
        {"label": "Browse on Global Sources", "url": f"https://www.globalsources.com/suppliers/{q}.html"},
    ]

def keproba_action(product: str, country: str):
    return {
        "label": "Request introduction via KEPROBA / Make It Kenya",
        "url": "https://makeitkenya.com",
        "action": "POST /market/api/buyers/keproba-request - saves your request, you forward to KEPROBA",
    }

def matching_fairs(product: str):
    p = product.lower()
    out = [f for f in TRADE_FAIRS if any(k in p or p in k for k in f["products"])]
    return out if out else TRADE_FAIRS[:3]

def _opencorporates_live(query: str):
    # Free API, no key. Searches real company names containing the query.
    try:
        with httpx.Client(timeout=10) as c:
            r = c.get("https://api.opencorporates.com/companies/search", params={"q": query, "per_page": 5})
            if r.status_code != 200:
                return []
            out = []
            for item in r.json().get("results", [])[:5]:
                co = item.get("company", {})
                out.append({"name": co.get("name"), "country": co.get("country_code"), "address": co.get("registered_address_in_full"), "status": co.get("current_status"), "url": f"https://opencorporates.com/companies/{co.get('jurisdiction_code')}/{co.get('company_number')}"})
            return out
    except Exception:
        return []

async def find_buyers(product: str, hs: str, country: str):
    q = (product or "").strip()
    hs_clean = (hs or "").strip()
    country_clean = (country or "").strip()

    # 0. Volza - URL + UI REMAINS, KEY REMOVED. No API call, no Bearer token.
    volza = {
        "available": False,
        "buyers": [],
        "reason": "Volza Premium - key removed. Use the 6 free sources below for now.",
        "label": "Volza - Importer Shipments (Premium)",
        "url": f"{VOLZA_SEARCH_URL}?q={urllib.parse.quote(q + ' ' + hs_clean)}",
        "how": "Volza shows real importer names + shipment history. For now use ImportYeti free below for the same US data.",
    }

    # 1. ImportYeti - real US importer names + shipments, free website
    importyeti = {
        "label": f"ImportYeti - Real US importers of {q}",
        "url": f"https://www.importyeti.com/search?q={urllib.parse.quote(q + ' ' + hs_clean)}",
        "how": "Open it, search by HS, see consignee name, shipment count, supplier. Best for USA.",
    }

    # 2. OpenCorporates - live API, free, no key
    opencorporates = {
        "label": "OpenCorporates - Verify real companies (Free API)",
        "url": f"https://opencorporates.com/search/companies?q={urllib.parse.quote(q)}",
        "companies": _opencorporates_live(q),
        "how": "Live check below. Click a company to see address + status. Use it to verify any name from ImportYeti.",
    }

    # 3. ITC TradeMap - free with login, official market data
    trademap = {
        "label": f"ITC TradeMap - {q} to {country_clean} market data",
        "url": f"https://www.trademap.org/Country_SelProductCountry.aspx?nvpm=1%7c404%7c%7c%7c%7c{hs_clean}%7c%7c%7c2%7c1%7c1%7c1%7c1%7c%7c2%7c1%7c1%7c1",
        "fallback_url": "https://www.trademap.org/",
        "how": "Free login. Shows who buys, how much, growth, tariffs.",
    }

    # 4. Alibaba + TradeKey + Global Sources - your original function, kept
    marketplaces = alibaba_links(q, country_clean)

    # 5. LinkedIn - your original function, kept
    linkedin = {"label": "Search decision-makers on LinkedIn", "url": linkedin_search_link(q, country_clean)}

    # 6. KEPROBA - your original function, kept
    keproba = keproba_action(q, country_clean)

    return {
        "product": q, "hs": hs_clean, "country": country_clean,
        "volza": volza,
        "importyeti": importyeti,
        "opencorporates": opencorporates,
        "trademap": trademap,
        "marketplaces": marketplaces,
        "linkedin": linkedin,
        "keproba": keproba,
        "fairs": matching_fairs(q),
        "outreach_template": f"Subject: Kenya {q} - Direct exporter, HS {hs_clean}\n\nHello, we export {q} from Kenya (HS {hs_clean}) to {country_clean}. We supply [grade / volume / season]. Can I send our spec sheet + FOB price?\n\nRegards, [Your Name] | [Company] | [WhatsApp]",
    }
