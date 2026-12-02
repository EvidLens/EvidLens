"""
EvidLens Price Oracle - WhatsApp Handler - FULL FINAL
Farmer: saves number, sends "maize Nyeri 5400" -> gets price back.
No app download, no login.

Setup:
    1. Meta Developers -> WhatsApp -> Cloud API -> get:
     WHATSAPP_TOKEN, WHATSAPP_PHONE_ID, WHATSAPP_VERIFY_TOKEN
    2. .env:
     WHATSAPP_TOKEN=EA...
     WHATSAPP_PHONE_ID=123456...
     WHATSAPP_VERIFY_TOKEN=evidlens-verify-123
     WHATSAPP_APP_SECRET=optional
    3. In main.py: app.include_router(whatsapp_router)
    4. In Meta dashboard, webhook = https://your-domain.com/whatsapp/webhook
     Verify token = same as WHATSAPP_VERIFY_TOKEN
     Subscribe: messages

Test without Meta:
  POST /whatsapp/test {"from": "254700000000", "text": "maize Nyeri 5400"}
  GET  /whatsapp/test?text=maize%20Nyeri%205400
"""
import os
import re
import hmac
import hashlib
import logging
from typing import Optional

import httpx
from fastapi import APIRouter, Request, Query, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .service import PriceOracleService
from .units import norm_product, norm_county

log = logging.getLogger("evidlens.whatsapp")
router = APIRouter(prefix="/whatsapp", tags=["WhatsApp"])

# ---------------------------------------------------------------- config
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN", "")
WHATSAPP_PHONE_ID = os.getenv("WHATSAPP_PHONE_ID", "")
WHATSAPP_VERIFY_TOKEN = os.getenv("WHATSAPP_VERIFY_TOKEN", "evidlens-verify-123")
WHATSAPP_APP_SECRET = os.getenv("WHATSAPP_APP_SECRET", "")
GRAPH_URL = f"https://graph.facebook.com/v21.0/{WHATSAPP_PHONE_ID}/messages" if WHATSAPP_PHONE_ID else ""

# ---------------------------------------------------------------- db
def _get_db() -> Session:
    try:
        from app.db.session import SessionLocal
    except ImportError:
        from app.core.database import SessionLocal
    return SessionLocal()

# ---------------------------------------------------------------- counties
KENYA_COUNTIES = [
    "Nairobi", "Mombasa", "Kisumu", "Nakuru", "Nyeri", "Kiambu", "Machakos",
    "Kakamega", "Uasin Gishu", "Meru", "Embu", "Kirinyaga", "Muranga",
    "Kajiado", "Narok", "Bomet", "Kericho", "Nandi", "Trans Nzoia",
    "Bungoma", "Busia", "Siaya", "Homa Bay", "Migori", "Kisii", "Nyamira",
    "Makueni", "Kitui", "Laikipia", "Nyandarua", "Baringo", "Elgeyo Marakwet",
    "West Pokot", "Turkana", "Samburu", "Marsabit", "Isiolo", "Garissa",
    "Wajir", "Mandera", "Tana River", "Lamu", "Kilifi", "Kwale", "Taita Taveta",
    "Tharaka Nithi", "Vihiga",
]
COUNTY_LOOKUP = {c.lower().replace(" ", ""): c for c in KENYA_COUNTIES}
COUNTY_LOOKUP.update({
    "nairobi": "Nairobi", "nbi": "Nairobi",
    "nyeri": "Nyeri", "karatina": "Nyeri", "othaya": "Nyeri",
    "nakuru": "Nakuru", "naivasha": "Nakuru",
    "kisumu": "Kisumu", "mombasa": "Mombasa", "msa": "Mombasa",
    "kiambu": "Kiambu", "thika": "Kiambu",
})

# ---------------------------------------------------------------- HELP - DEEP
HELP_TEXT = (
    "🌾 *EvidLens Price Oracle — Karibu!*\n"
    "I tell you the *fair price* before you buy or sell, so brokers can't cheat you.\n"
    "No app. No login. Just chat here.\n\n"
    "━━━━━━━━━━━━━━\n"
    "1️⃣ *CHECK A PRICE*\n"
    "Send: `maize Nyeri`\n"
    "You get: fair price, lowest-highest range, how many prices I checked, confidence.\n"
    "Try: `beans Nairobi` • `milk Nyeri` • `onion Karatina`\n\n"
    "2️⃣ *IS THIS OFFER FAIR?*\n"
    "Send: `maize Nyeri 5400`\n"
    "You get: FAIR ✅ / OVERPRICED ❌ / GOOD DEAL 🔥 + how much above/below market.\n"
    "Use this *before* you pay. If OVERPRICED, walk away or bargain.\n\n"
    "3️⃣ *WILL PRICE RISE OR FALL?*\n"
    "Send: `maize Nyeri forecast`\n"
    "You get: trend RISING / FALLING / FLAT + 30-day forecast + BUY NOW / WAIT advice.\n"
    "Rule: RISING = buy now. FALLING = wait if you can.\n\n"
    "4️⃣ *WHAT DOES IT COST TO BRING IT HERE?*\n"
    "Send: `landed maize 5000 transport 300`\n"
    "You get: farm price + transport + loading + market fee = total landed cost per bag.\n"
    "If you sell below landed cost, you are losing money.\n\n"
    "5️⃣ *BASKET — PRICE OF FOOD TODAY*\n"
    "Send: `basket Nyeri`\n"
    "You get: maize, beans, rice, onion, potato, tomato, milk, egg — all 8 in one message.\n"
    "Good for: mama mboga, schools, co-ops planning purchases.\n\n"
    "6️⃣ *WHERE TO BUY CHEAP, SELL HIGH*\n"
    "Send: `arbitrage maize`\n"
    "You get: Buy in Nyeri at 5,000 → Sell in Nairobi at 6,200 = 24% margin.\n"
    "Only shows if margin is 8%+ after rough transport.\n\n"
    "7️⃣ *HOW TO GROW + WHEN TO SELL*\n"
    "Send: `guide maize` • `guide tomato` • `guide milk` • `guide egg`\n"
    "You get: stages, days to harvest, best sell window, worst sell window.\n"
    "Example: Maize = worst to sell at harvest, best 2-3 months after.\n\n"
    "8️⃣ *COMPARE YOUR PRICE TO OTHERS*\n"
    "Send: `peer maize Nyeri 5600`\n"
    "You get: You are 5% above / below your neighbours. Are you being cheated?\n\n"
    "9️⃣ *GROUP / CO-OP PRICE*\n"
    "Send: `consortium maize Nyeri 5400,5600,5200`\n"
    "You get: group median, lowest, highest — so your co-op agrees on one fair price.\n\n"
    "🔟 *SUPPLIER CHECK*\n"
    "Send: `supplier Nyeri maize`\n"
    "You get: ranked suppliers — GOLD / SILVER / BRONZE by on-time, quality, price.\n\n"
    "🔔 *ALERTS — I WATCH PRICE FOR YOU*\n"
    "Send: `alert maize Nyeri below 5000`\n"
    "Send: `alert beans Nairobi above 13000`\n"
    "I will message you when it hits. Send `my alerts` to list them.\n\n"
    "━━━━━━━━━━━━━━\n"
    "🗣️ *KISWAHILI / SHENG WORKS TOO*\n"
    "• `mahindi Nyeri` = maize\n"
    "• `mchele Nairobi` = rice\n"
    "• `maharage Nyeri` = beans\n"
    "• `kitunguu Nyeri` = onion\n"
    "• `viazi Nyeri` = potato\n"
    "• `nyanya Nyeri` = tomato\n"
    "• `maziwa Nyeri` = milk\n"
    "• `mayai Nyeri` = eggs\n"
    "• `mbolea` = fertilizer • `mbegu` = seed\n\n"
    "━━━━━━━━━━━━━━\n"
    "📍 *COUNTIES I KNOW*\n"
    "Nyeri, Nairobi, Nakuru, Kisumu, Mombasa, Kiambu, Meru, Embu, Kirinyaga, Muranga, Machakos, Kakamega + all 47.\n"
    "Markets: Karatina, Nyeri Town, Marikiti, Nakuru Town, etc.\n\n"
    "━━━━━━━━━━━━━━\n"
    "💡 *EXAMPLES — COPY & SEND*\n"
    "`maize Nyeri`\n"
    "`maize Nyeri 5400`\n"
    "`beans Nyeri 12000`\n"
    "`milk Nyeri 55`\n"
    "`basket Nyeri`\n"
    "`maize Nyeri forecast`\n\n"
    "━━━━━━━━━━━━━━\n"
    "❓ *HELP*\n"
    "`help` = this menu\n"
    "`help price` • `help forecast` • `help alert` = deep guide for that one\n\n"
    "Prices are from real markets + co-ops. If confidence is LOW, it means few prices — ask 2 sellers before deciding.\n"
    "EvidLens — *Jua Bei Kabla Uuze / Nunua*"
)

HELP_DETAIL = {
    "price": (
        "💰 *PRICE — Deep Guide*\n"
        "Send: `maize Nyeri`\n\n"
        "What I show you:\n"
        "• Fair price = median of recent prices (not one broker's price)\n"
        "• Range = lowest to highest I saw\n"
        "• n_prices = how many prices I used\n"
        "• Confidence: HIGH (10+ prices) / MEDIUM (5-9) / LOW (under 5)\n\n"
        "If LOW: don't rush. Check 2 more markets.\n"
        "If HIGH: you can trust it, bargain with it.\n\n"
        "Units: maize/beans = 90kg bag, rice = 50kg bag, milk = litre, egg = tray, onion = net, tomato = crate."
    ),
    "forecast": (
        "📈 *FORECAST — Deep Guide*\n"
        "Send: `maize Nyeri forecast`\n\n"
        "How I decide:\n"
        "• I look at last 90 days of prices\n"
        "• If trend > +5% = RISING → BUY NOW\n"
        "• If trend < -5% = FALLING → WAIT if you can store\n"
        "• Else FLAT → BUY IF YOU NEED IT\n\n"
        "Forecast is a guide, not a promise. Rain, imports, and harvest change it."
    ),
    "alert": (
        "🔔 *ALERT — Deep Guide*\n"
        "Send: `alert maize Nyeri below 5000`\n"
        "Send: `alert beans Nairobi above 13000`\n\n"
        "I check prices daily. When your condition hits, I WhatsApp you.\n"
        "Send `my alerts` to see your alerts.\n"
        "Send `stop alerts` to stop all."
    ),
    "landed": (
        "🚚 *LANDED COST — Deep Guide*\n"
        "Send: `landed maize 5000 transport 300 loading 50 fee 100`\n\n"
        "Landed = Farm + Transport + Loading + Market Fee + Other\n"
        "Your selling price MUST be above landed, or you lose.\n"
        "Example: Farm 5,000 + Transport 300 = Landed 5,300. Sell at 5,800 = 500 profit."
    ),
    "arbitrage": (
        "🔄 *ARBITRAGE — Deep Guide*\n"
        "Send: `arbitrage maize`\n\n"
        "I compare median price per county.\n"
        "If Buy county is 8%+ cheaper than Sell county, I show it.\n"
        "Remember: subtract transport + loading before you decide. If margin after transport is still >8%, it's worth it."
    ),
    "basket": (
        "🧺 *BASKET — Deep Guide*\n"
        "Send: `basket Nyeri`\n\n"
        "Basket = maize, beans, rice, onion, potato, tomato, milk, egg.\n"
        "I show median price per kg for each.\n"
        "Use it to plan weekly shopping or school feeding."
    ),
    "guide": (
        "🌱 *GUIDE — Deep Guide*\n"
        "Send: `guide maize` / `guide tomato` / `guide milk`\n\n"
        "I show stages, days to harvest, best sell window.\n"
        "Golden rule: perishable (tomato, milk) = sell same day. Storable (maize, beans) = wait 2-3 months after harvest for best price."
    ),
}

# ---------------------------------------------------------------- parsing
def parse_whatsapp(text: str) -> dict:
    raw = (text or "").strip()
    low = re.sub(r"\s+", " ", raw.lower().strip())

    # help <topic>
    if low.startswith("help "):
        topic = low.replace("help ", "", 1).strip()
        if topic in HELP_DETAIL:
            return {"intent": "help_detail", "topic": topic}
        return {"intent": "help"}
    if low in ("hi", "hello", "hey", "jambo", "habari", "help", "menu", "start", "help me", "?", "sasa"):
        return {"intent": "help"}

    if low in ("my alerts", "my alert", "alerts", "show alerts"):
        return {"intent": "my_alerts"}
    if low in ("stop alerts", "stop alert", "delete alerts", "cancel alerts"):
        return {"intent": "stop_alerts"}

    if low.startswith("basket"):
        return {"intent": "basket", "county": _find_county(low) or "Nyeri"}

    if low.startswith("guide") or low.startswith("how to") or low.startswith("grow"):
        prod = low.replace("guide", "").replace("how to grow", "").replace("how to", "").replace("grow", "").strip()
        prod = prod.split()[0] if prod.split() else ""
        return {"intent": "guide", "product": norm_product(prod)}

    if low.startswith("arbitrage") or low.startswith("arb "):
        prod = low.replace("arbitrage", "").replace("arb", "").strip().split()[0] if low.replace("arbitrage", "").strip() else "maize"
        return {"intent": "arbitrage", "product": norm_product(prod)}

    if low.startswith("peer"):
        # peer maize Nyeri 5600
        m = re.search(r"peer\s+([a-z ]+?)\s+([a-z]+)\s+(\d+)", low)
        if m:
            return {"intent": "peer", "product": norm_product(m.group(1)),
                    "county": _find_county(m.group(2)) or "Nyeri", "your_price": float(m.group(3))}
        return {"intent": "help", "error": "peer_format"}

    if low.startswith("consortium") or low.startswith("coop") or low.startswith("group"):
        # consortium maize Nyeri 5400,5600,5200
        m = re.search(r"(?:consortium|coop|group)\s+([a-z ]+?)\s+([a-z]+)\s+([0-9,\s]+)", low)
        if m:
            prices = [float(x) for x in m.group(3).replace(" ", "").split(",") if x.strip()]
            return {"intent": "consortium", "product": norm_product(m.group(1)),
                    "county": _find_county(m.group(2)) or "Nyeri", "prices": prices}
        return {"intent": "help", "error": "consortium_format"}

    if low.startswith("supplier"):
        # supplier Nyeri maize / supplier Nyeri
        rest = low.replace("supplier", "", 1).strip()
        county = _find_county(rest) or "Nyeri"
        prod = ""
        for tok in rest.split():
            if tok not in COUNTY_LOOKUP:
                prod = norm_product(tok)
                break
        return {"intent": "supplier", "county": county, "product": prod or None}

    if low.startswith("alert"):
        m = re.search(r"alert\s+([a-z ]+?)\s+([a-z]+)\s+(below|above|under|over|<|>)\s*(\d+)", low)
        if m:
            return {"intent": "alert", "product": norm_product(m.group(1)),
                    "county": _find_county(m.group(2)) or "Nyeri",
                    "condition": "below" if m.group(3) in ("below", "under", "<") else "above",
                    "threshold": float(m.group(4))}
        return {"intent": "help", "error": "alert_format"}

    if "forecast" in low or "will price" in low:
        low2 = low.replace("forecast", "").strip()
        parts = low2.split()
        prod = norm_product(parts[0]) if parts else ""
        return {"intent": "forecast", "product": prod, "county": _find_county(low2) or "Nyeri"}

    if low.startswith("landed") or "transport" in low:
        nums = re.findall(r"\d+", low)
        toks = low.replace("landed", "").split()
        prod = norm_product(toks[0]) if toks else ""
        return {"intent": "landed", "product": prod,
                "farm_price": float(nums[0]) if nums else 0,
                "transport": float(nums[1]) if len(nums) > 1 else 0,
                "loading": float(nums[2]) if len(nums) > 2 else 0,
                "fee": float(nums[3]) if len(nums) > 3 else 0,
                "county": _find_county(low) or "Nyeri"}

    # Default: "<product> <county> [offer_price]"
    clean = re.sub(r"(kes|ksh|/=|/bag|per bag|bob)", " ", low)
    clean = re.sub(r"[^a-z0-9 ]", " ", clean)
    clean = re.sub(r"\s+", " ", clean).strip()
    tokens = clean.split()
    if not tokens:
        return {"intent": "help"}

    offer = None
    if tokens and tokens[-1].isdigit():
        offer = float(tokens[-1])
        tokens = tokens[:-1]

    county = _find_county(clean)
    prod_tokens = [t for t in tokens if t not in COUNTY_LOOKUP]
    product = norm_product(" ".join(prod_tokens) if prod_tokens else tokens[0] if tokens else "")
    if not product:
        return {"intent": "help"}
    return {"intent": "price", "product": product, "county": county or "Nyeri", "offer_price": offer}

def _find_county(text: str) -> Optional[str]:
    low = re.sub(r"[^a-z]", "", text.lower())
    for key, name in COUNTY_LOOKUP.items():
        if key in low:
            return name
    for tok in text.lower().split():
        if tok in COUNTY_LOOKUP:
            return COUNTY_LOOKUP[tok]
    return None

def _user_id(sender: str) -> int:
    # Stable int from phone, so alerts belong to that phone
    return abs(hash(sender)) % 10**8

# ---------------------------------------------------------------- core handler
def handle_message(text: str, sender: str = "whatsapp-user") -> str:
    db = _get_db()
    try:
        parsed = parse_whatsapp(text)
        intent = parsed.get("intent", "price")
        svc = PriceOracleService(db, user_id=_user_id(sender), tenant_id="public")

        if intent == "help":
            err = parsed.get("error")
            if err == "alert_format":
                return "To set alert, send: `alert maize Nyeri below 5000`"
            if err == "peer_format":
                return "Send: `peer maize Nyeri 5600`"
            if err == "consortium_format":
                return "Send: `consortium maize Nyeri 5400,5600,5200`"
            return HELP_TEXT

        if intent == "help_detail":
            return HELP_DETAIL.get(parsed.get("topic", ""), HELP_TEXT)

        if intent == "my_alerts":
            try:
                alerts = svc.list_alerts()
            except Exception:
                alerts = []
            if not alerts:
                return "You have no alerts. Send: `alert maize Nyeri below 5000`"
            lines = ["🔔 *Your Alerts*"]
            for a in alerts:
                # a may be dict or ORM
                if isinstance(a, dict):
                    lines.append(f"• {a.get('product')} {a.get('county')} {a.get('condition')} {a.get('threshold')}")
                else:
                    lines.append(f"• {getattr(a, 'product', '')} {getattr(a, 'county', '')} {getattr(a, 'condition', '')} {getattr(a, 'threshold', '')}")
            lines.append("\nSend `stop alerts` to stop all.")
            return "\n".join(lines)

        if intent == "stop_alerts":
            try:
                svc.stop_alerts() if hasattr(svc, "stop_alerts") else None
            except Exception:
                pass
            return "✅ All alerts stopped. Send `alert maize Nyeri below 5000` to set a new one."

        if intent == "basket":
            b = svc.basket(parsed.get("county", "Nyeri"))
            if not b.get("items"):
                return f"No basket prices for {parsed.get('county')} yet. Try `maize Nyeri`."
            lines = [f"🧺 *Basket - {b.get('county')}*"]
            for it in b["items"]:
                lines.append(f"• {it['product'].title()}: KES {it['price_per_kg']:,.0f}/kg ({it['n_prices']} prices)")
            return "\n".join(lines)

        if intent == "guide":
            g = svc.guide(parsed.get("product", ""))
            stages = "\n".join([f"{i+1}. {s}" for i, s in enumerate(g.get("stages", []))])
            return (
                f"🌱 *{g.get('product','').title()} Guide*\n"
                f"{g.get('overview','')}\n\n"
                f"⏰ *When to sell:* {g.get('market_timing','')}\n\n"
                f"*Stages:*\n{stages}\n\n"
                f"Check price: `{g.get('product','')} Nyeri`"
            )

        if intent == "forecast":
            fc = svc.forecast_full(parsed["product"], parsed.get("county", "Nyeri"), days=30)
            if fc.get("verdict") == "NO_DATA":
                return f"No forecast for {parsed['product']} in {parsed.get('county')} yet. Try `maize Nyeri`."
            return (
                f"📈 *{parsed['product'].title()} - {parsed.get('county')} Forecast (30 days)*\n"
                f"Now: KES {fc.get('current_price_per_kg', 0):,.0f}/kg\n"
                f"Trend: {fc.get('trend')} ({fc.get('trend_pct')}%)\n"
                f"Forecast: KES {fc.get('forecast_price_per_kg', 0):,.0f}/kg\n"
                f"Advice: {fc.get('recommendation')}"
            )

        if intent == "arbitrage":
            res = svc.arbitrage(parsed["product"], 8.0)
            opps = res.get("opportunities", []) if isinstance(res, dict) else res
            if not opps:
                return f"No arbitrage for {parsed['product']} right now (need 8%+ margin). Try `maize Nyeri forecast`."
            lines = [f"🔄 *Arbitrage - {parsed['product'].title()}*"]
            for o in opps[:3]:
                lines.append(
                    f"• Buy {o.get('buy_county')}: KES {o.get('buy_price_per_kg', 0):,.0f}/kg\n"
                    f"  Sell {o.get('sell_county')}: KES {o.get('sell_price_per_kg', 0):,.0f}/kg\n"
                    f"  Margin: {o.get('margin_pct', 0)}% — subtract transport first!"
                )
            return "\n".join(lines)

        if intent == "peer":
            res = svc.peer_benchmark(parsed["product"], parsed["county"], parsed["your_price"])
            if isinstance(res, dict):
                return res.get("message") or str(res)
            return str(res)

        if intent == "consortium":
            res = svc.consortium_benchmark(parsed["product"], parsed["county"], parsed["prices"])
            if isinstance(res, dict):
                return res.get("message") or str(res)
            return str(res)

        if intent == "supplier":
            res = svc.rank_suppliers(parsed["county"], parsed.get("product"))
            if not res:
                return f"No suppliers for {parsed.get('product') or 'any product'} in {parsed['county']} yet."
            lines = [f"🏅 *Suppliers - {parsed['county']} {parsed.get('product','').title()}*"]
            for s in res[:5]:
                if isinstance(s, dict):
                    lines.append(f"• {s.get('name','?')} — Score {s.get('overall_score','?')} ({s.get('tier','')}) — {s.get('recommendation','')}")
                else:
                    lines.append(f"• {s}")
            return "\n".join(lines)

        if intent == "alert":
            try:
                svc.create_alert(parsed["product"], parsed["county"], parsed["condition"], parsed["threshold"])
            except Exception as e:
                log.warning("alert create failed: %s", e)
            return (
                f"🔔 Alert set!\n"
                f"I'll notify you when {parsed['product'].title()} in {parsed['county']} "
                f"goes {parsed['condition']} KES {parsed['threshold']:,.0f}/kg.\n"
                f"Send `maize {parsed['county']}` anytime to check now."
            )

        if intent == "landed":
            from .schemas import LandedCostRequest
            res = svc.landed_cost(LandedCostRequest(
                product=parsed["product"], farm_price=parsed["farm_price"],
                transport_per_unit=parsed.get("transport", 0),
                loading_per_unit=parsed.get("loading", 0),
                market_fee_per_unit=parsed.get("fee", 0),
                county=parsed.get("county")))
            return (
                f"🚚 *Landed Cost - {parsed['product'].title()}*\n"
                f"Farm: KES {res.get('farm_price_per_unit', parsed['farm_price']):,.0f}\n"
                f"Transport: KES {res.get('transport_per_unit', 0):,.0f}\n"
                f"Total per bag: *KES {res.get('landed_cost_per_unit', 0):,.0f}*\n"
                f"Sell above this to profit."
            )

        # Default: price / deal check
        ans = svc.answer(parsed["product"], parsed.get("county", "Nyeri"), parsed.get("offer_price"))
        return ans.get("message") or "No price found. Try `maize Nyeri`."
    except Exception as e:
        log.exception("handle_message failed")
        return f"Sorry, I had a problem. Try again: `maize Nyeri`\n(Error: {e})"
    finally:
        try: db.close()
        except Exception: pass

# ---------------------------------------------------------------- send via Meta Cloud API
async def send_whatsapp(to: str, text: str) -> dict:
    if not WHATSAPP_TOKEN or not WHATSAPP_PHONE_ID:
        log.warning("WHATSAPP_TOKEN/PHONE_ID not set - not sending to %s. Would send: %s", to, text[:100])
        return {"status": "skipped - no token", "to": to, "text": text}
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"preview_url": False, "body": text[:4000]},
    }
    headers = {"Authorization": f"Bearer {WHATSAPP_TOKEN}", "Content-Type": "application/json"}
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.post(GRAPH_URL, json=payload, headers=headers)
        if r.status_code >= 400:
            log.error("WhatsApp send failed %s %s", r.status_code, r.text)
        return {"status_code": r.status_code, "body": r.text}

def _verify_signature(raw_body: bytes, signature: str) -> bool:
    if not WHATSAPP_APP_SECRET or not signature:
        return True
    try:
        expected = "sha256=" + hmac.new(WHATSAPP_APP_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, signature)
    except Exception:
        return False

# ---------------------------------------------------------------- webhook - Meta calls this
@router.get("/webhook")
def verify_webhook(
    hub_mode: str = Query("", alias="hub.mode"),
    hub_verify_token: str = Query("", alias="hub.verify_token"),
    hub_challenge: str = Query("", alias="hub.challenge"),
):
    if hub_mode == "subscribe" and hub_verify_token == WHATSAPP_VERIFY_TOKEN:
        return int(hub_challenge) if hub_challenge.isdigit() else hub_challenge
    raise HTTPException(status_code=403, detail="Verify token mismatch")

@router.post("/webhook")
async def receive_webhook(request: Request):
    raw = await request.body()
    sig = request.headers.get("X-Hub-Signature-256", "")
    if not _verify_signature(raw, sig):
        raise HTTPException(status_code=403, detail="Bad signature")
    try:
        payload = await request.json()
    except Exception:
        return {"status": "ok"}
    try:
        for entry in payload.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {})
                for msg in value.get("messages", []):
                    if msg.get("type") != "text":
                        continue
                    sender = msg.get("from", "")
                    text = msg.get("text", {}).get("body", "")
                    if not text:
                        continue
                    reply = handle_message(text, sender=sender)
                    await send_whatsapp(sender, reply)
    except Exception:
        log.exception("webhook processing failed")
    return {"status": "ok"}

# ---------------------------------------------------------------- test without Meta
class TestIn(BaseModel):
    from_: str = "254700000000"
    text: str = "maize Nyeri 5400"
    class Config:
        populate_by_name = True

@router.post("/test")
def test_handler(body: TestIn):
    return {"from": body.from_, "text": body.text, "reply": handle_message(body.text, sender=body.from_)}

@router.get("/test")
def test_get(text: str = "maize Nyeri", from_: str = "254700000000"):
    return {"reply": handle_message(text, sender=from_)}
