import logging
import os
from sqlmodel import Session, select
from app.core.db import engine
from app.core.models import Company, GeoData

logger = logging.getLogger(__name__)
SEED_ENABLED = os.getenv("SEED_ENABLED", "false").lower() in ("1", "true", "yes")

FUNDER_DISCLAIMER = (
    "Indicative only, checked November 2026. Banks price at CBR 8.75% + customer-specific premium. "
    "SACCO and MFI rates are reducing-balance unless stated. Government funds may charge admin fees. "
    "VC / Angels / DFI take equity or debt - no standard interest rate. Grants are non-repayable if you win. "
    "This is not a loan offer or approval. Confirm your written offer, APR, all fees, total cost, "
    "and repayment schedule with the provider before signing. EvidLens is not a lender."
)

# ================= 9 TEMPLATES =================
TEMPLATE_SEED = [
    {"name": "Executive Intelligence Brief", "report_type": "EXEC_BRIEF", "series": "EvidLens Business Briefs", "pages": "4-8", "audience": "C-Suite / Board", "is_premium": False, "description": "1-page snapshot, 5 key findings, implications, 90-day + 6-12 month actions, risks.", "sections": [{"key": "snapshot", "title": "1-Page Snapshot"}, {"key": "findings", "title": "5 Key Findings"}, {"key": "implications", "title": "Strategic Implications"}, {"key": "actions", "title": "Recommended Actions"}, {"key": "risks", "title": "Risks to Monitor"}]},
    {"name": "Market Feasibility Report - 12 Engines", "report_type": "MARKET_FEASIBILITY", "series": "EvidLens Market Intelligence", "pages": "10-15", "audience": "Strategy / Investment teams", "is_premium": False, "description": "12-engine feasibility: competitive, pricing, demand, location, consumer, risk, policy, funding, export, knowledge, AI.", "sections": [{"key": "executive_summary", "title": "Executive Summary"}, {"key": "methodology", "title": "Methodology"}, {"key": "findings", "title": "Pricing, Demand, County Comparison"}, {"key": "competitive", "title": "Competitive and Location"}, {"key": "consumer_risk", "title": "Consumer, Risk, Policy, Funding, Export"}, {"key": "recommendations", "title": "Recommendations and 30-Day Action Plan"}, {"key": "annex", "title": "Annex A + B"}]},
    {"name": "Industry Outlook", "report_type": "INDUSTRY_OUTLOOK", "series": "EvidLens Industry Outlook", "pages": "40-120", "audience": "Strategy / Investment teams", "is_premium": True, "description": "Flagship 14-chapter outlook: macro, structure, segments, pricing, margin, forecasts, scenarios.", "sections": [{"key": "executive_summary", "title": "Executive Summary"}, {"key": "macro", "title": "Macro Context"}, {"key": "structure", "title": "Industry Structure and Segments"}, {"key": "findings", "title": "Pricing, Demand, County Comparison"}, {"key": "margin", "title": "Pricing and Margin Analysis"}, {"key": "competitive", "title": "Competitive and Location"}, {"key": "consumer_risk", "title": "Consumer, Risk, Policy, Funding, Export"}, {"key": "forecasts", "title": "Forecasts and Scenarios"}, {"key": "recommendations", "title": "Recommendations"}, {"key": "annex", "title": "Annex A + B"}]},
    {"name": "Sector Pulse", "report_type": "SECTOR_PULSE", "series": "EvidLens Sector Pulse", "pages": "8-15", "audience": "Periodic monitoring", "is_premium": False, "description": "Short periodic pulse: snapshot, what changed, charts, watchlist.", "sections": [{"key": "snapshot", "title": "Sector Pulse Snapshot"}, {"key": "changed", "title": "What Changed"}, {"key": "charts", "title": "Pricing and Demand Charts"}, {"key": "watchlist", "title": "Watchlist"}]},
    {"name": "Consumer Insights Report", "report_type": "CONSUMER_ANALYSIS", "series": "EvidLens Consumer Insights", "pages": "20-40", "audience": "Strategy / Marketing", "is_premium": True, "description": "Segmentation, persona cards, journey map, pulse, pricing sensitivity.", "sections": [{"key": "segmentation", "title": "Consumer Segmentation"}, {"key": "personas", "title": "Persona Cards"}, {"key": "journey", "title": "Customer Journey Map"}, {"key": "pulse", "title": "Consumer Pulse"}, {"key": "pricing", "title": "Pricing Sensitivity"}]},
    {"name": "Product Watch", "report_type": "PRODUCT_WATCH", "series": "EvidLens Product Watch", "pages": "15-25", "audience": "Product teams", "is_premium": True, "description": "Product-focused watch: price, competitor, consumer.", "sections": [{"key": "price", "title": "Price Watch"}, {"key": "competitor", "title": "Competitor Watch"}, {"key": "consumer", "title": "Consumer Watch"}]},
    {"name": "Investor Pitch Deck", "report_type": "INVESTOR_PITCH", "series": "EvidLens Business Briefs", "pages": "10-15", "audience": "C-Suite / Investors", "is_premium": True, "description": "Problem, solution, market evidence, competition, use of funds, risks.", "sections": [{"key": "problem", "title": "Problem"}, {"key": "solution", "title": "Solution"}, {"key": "market", "title": "Market Evidence"}, {"key": "competition", "title": "Competition"}, {"key": "funds", "title": "Use of Funds"}, {"key": "risks", "title": "Risks"}]},
    {"name": "Bank Loan Pack", "report_type": "BUSINESS_PLAN", "series": "EvidLens Business Briefs", "pages": "15-25", "audience": "SME / Bank", "is_premium": True, "description": "Bank-ready pack: description, market evidence, competition, financial plan, licences, repayment.", "sections": [{"key": "description", "title": "Business Description"}, {"key": "market", "title": "Market Evidence"}, {"key": "competition", "title": "Competition"}, {"key": "financial", "title": "Financial Plan"}, {"key": "compliance", "title": "Licences and Compliance"}, {"key": "repayment", "title": "Repayment Plan"}]},
    {"name": "KRA Tax Report", "report_type": "KRA_TAX", "series": "EvidLens Business Briefs", "pages": "8-12", "audience": "Finance / Compliance", "is_premium": True, "description": "KRA obligations checklist + evidence base. Information only, not tax advice.", "sections": [{"key": "checklist", "title": "KRA Obligations Checklist"}, {"key": "evidence", "title": "Evidence Base"}]},
]

# ================= 55 FUNDERS =================
FUNDER_SEED = [
    # 1-7 BANKS
    {"name": "Equity Bank - SME Loan", "type": "Bank", "sector": "All Sectors", "county": "All Counties", "min_amount": 50000, "max_amount": 50000000, "rate_display": "13-16% p.a. indicative", "rate_min": 13.0, "rate_max": 16.0, "rate_type": "indicative_range", "rating": 4.5, "requirements": "ID, Business registration, 6 months statements. Rate is CBR 8.75% + risk premium. Confirm written offer.", "apply_link": "https://equitygroupholdings.com/ke/borrow/", "source_url": "https://www.centralbank.go.ke/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "KCB Bank - Biashara Loan", "type": "Bank", "sector": "All Sectors", "county": "All Counties", "min_amount": 100000, "max_amount": 10000000, "rate_display": "13-17% p.a. indicative", "rate_min": 13.0, "rate_max": 17.0, "rate_type": "indicative_range", "rating": 4.5, "requirements": "ID, KCB account, 6 months M-Pesa / bank statements. Rate is CBR + risk premium.", "apply_link": "https://ke.kcbgroup.com/for-business/borrow", "source_url": "https://www.centralbank.go.ke/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Co-operative Bank - MSME Loan", "type": "Bank", "sector": "Agriculture, Retail", "county": "All Counties", "min_amount": 50000, "max_amount": 10000000, "rate_display": "12-16% p.a. indicative", "rate_min": 12.0, "rate_max": 16.0, "rate_type": "indicative_range", "rating": 4.2, "requirements": "ID, Business registration, 6 months statements. Best for SACCO-linked traders and distributors.", "apply_link": "https://www.co-opbank.co.ke/business-banking/", "source_url": "https://www.centralbank.go.ke/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Stanbic Bank - SME Loan", "type": "Bank", "sector": "All Sectors", "county": "All Counties", "min_amount": 100000, "max_amount": 25000000, "rate_display": "12-14% p.a. indicative - prime borrowers", "rate_min": 12.0, "rate_max": 14.0, "rate_type": "indicative_range", "rating": 4.4, "requirements": "ID, Business registration, clean books, 12 months statements. Lowest average rate, strictest underwriting.", "apply_link": "https://www.stanbicbank.co.ke/kenya/personal", "source_url": "https://www.centralbank.go.ke/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "NCBA Bank - SME / Stawi Loan", "type": "Bank", "sector": "Retail, Services", "county": "All Counties", "min_amount": 50000, "max_amount": 5000000, "rate_display": "13-16% p.a. indicative", "rate_min": 13.0, "rate_max": 16.0, "rate_type": "indicative_range", "rating": 4.2, "requirements": "ID, Business registration, Lipa na M-Pesa till history or bank statements.", "apply_link": "https://www.ncbagroup.com/ke/", "source_url": "https://www.centralbank.go.ke/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Absa Bank - Biashara / LPO Finance", "type": "Bank", "sector": "All Sectors", "county": "All Counties", "min_amount": 100000, "max_amount": 20000000, "rate_display": "14-16% p.a. indicative", "rate_min": 14.0, "rate_max": 16.0, "rate_type": "indicative_range", "rating": 4.1, "requirements": "ID, Business registration, LPO / tender documents for LPO finance, 6 months statements.", "apply_link": "https://www.absabank.co.ke/", "source_url": "https://www.centralbank.go.ke/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Family Bank - Biashara Boost", "type": "Bank", "sector": "Retail, Services", "county": "All Counties", "min_amount": 30000, "max_amount": 2000000, "rate_display": "Check with bank - not verified", "rate_min": None, "rate_max": None, "rate_type": "unverified", "rating": 4.0, "requirements": "ID, Business registration. Confirm rate, fees, and total cost in writing before signing.", "apply_link": "https://familybank.co.ke/", "source_url": "https://familybank.co.ke/", "verification_status": "unverified", "disclaimer": FUNDER_DISCLAIMER},
    # 8-11 SACCOS
    {"name": "Stima SACCO - Business Loan", "type": "SACCO", "sector": "All Sectors", "county": "All Counties", "min_amount": 50000, "max_amount": 5000000, "rate_display": "12% p.a. reducing balance - indicative", "rate_min": 12.0, "rate_max": 12.0, "rate_type": "indicative_range", "rating": 4.3, "requirements": "SACCO membership, 6 months savings, up to 3x savings. Confirm membership and loan multiple.", "apply_link": "https://www.stima-sacco.com/", "source_url": "https://www.sasra.go.ke/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Unaitas SACCO - Biashara Loan", "type": "SACCO", "sector": "All Sectors", "county": "All Counties", "min_amount": 50000, "max_amount": 5000000, "rate_display": "1.2% per month reducing - indicative", "rate_min": 14.4, "rate_max": 14.4, "rate_type": "indicative_range", "rating": 4.2, "requirements": "Open membership, savings, up to 3x savings. Best for entrepreneurs and youth.", "apply_link": "https://www.unaitas.com/", "source_url": "https://www.sasra.go.ke/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Mwalimu National SACCO - Development Loan", "type": "SACCO", "sector": "Education, All Sectors", "county": "All Counties", "min_amount": 50000, "max_amount": 5000000, "rate_display": "12-14.5% p.a. reducing - indicative", "rate_min": 12.0, "rate_max": 14.5, "rate_type": "indicative_range", "rating": 4.3, "requirements": "Membership via TSC, education staff, spouses, children. Up to 4x-5x deposits.", "apply_link": "https://mwalimunational.coop/", "source_url": "https://www.sasra.go.ke/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Harambee SACCO - Business Loan", "type": "SACCO", "sector": "All Sectors", "county": "All Counties", "min_amount": 50000, "max_amount": 3000000, "rate_display": "12-13% p.a. reducing - indicative", "rate_min": 12.0, "rate_max": 13.0, "rate_type": "indicative_range", "rating": 4.1, "requirements": "Membership, savings, up to 3x savings. Karibu loan available after 1 month for new members - confirm.", "apply_link": "https://harambeesacco.com/", "source_url": "https://www.sasra.go.ke/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    # 12-13 MFIs
    {"name": "Faulu Microfinance - Biashara Loan", "type": "MFI", "sector": "All Sectors", "county": "All Counties", "min_amount": 30000, "max_amount": 5000000, "rate_display": "16% p.a. indicative - confirm APR + fees", "rate_min": 16.0, "rate_max": 16.0, "rate_type": "indicative_range", "rating": 4.0, "requirements": "ID, Business registration, 6 months statements. For businesses banks reject.", "apply_link": "https://www.faulukenya.com/", "source_url": "https://www.centralbank.go.ke/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "KWFT - Group / Biashara Loan", "type": "MFI", "sector": "All Sectors", "county": "All Counties", "min_amount": 5000, "max_amount": 500000, "rate_display": "16% p.a. indicative - confirm APR + fees", "rate_min": 16.0, "rate_max": 16.0, "rate_type": "indicative_range", "rating": 4.1, "requirements": "ID, group membership. Largest MFI by clients, women and rural focus, all 47 counties.", "apply_link": "https://www.kwftdtm.com/", "source_url": "https://www.centralbank.go.ke/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    # 14-20 GOVERNMENT
    {"name": "Youth Enterprise Development Fund", "type": "Grant / Government", "sector": "Youth-led Businesses", "county": "All Counties", "min_amount": 20000, "max_amount": 5000000, "rate_display": "0% group + 5% fee, other products 8%", "rate_min": 0.0, "rate_max": 8.0, "rate_type": "government_fee", "rating": 4.0, "requirements": "Age 18-35, ID, group or business registration. Group loans 0% + 5% fee. Vuka / Agri-Biz up to 5M at 8% - confirm product.", "apply_link": "https://www.youthfund.go.ke/", "source_url": "https://www.youthfund.go.ke/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Uwezo Fund", "type": "Grant / Government", "sector": "Women, Youth, PWD Groups", "county": "All Counties", "min_amount": 50000, "max_amount": 500000, "rate_display": "0% + 5% admin fee, first loan 50k-100k", "rate_min": 0.0, "rate_max": 0.0, "rate_type": "government_fee", "rating": 4.0, "requirements": "Registered group, ID, minutes. First loan Wezesha 50k-100k. Repeat Endeleza up to 500k. Apply at constituency, do not pay to apply.", "apply_link": "https://www.uwezofund.go.ke/", "source_url": "https://www.uwezofund.go.ke/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Women Enterprise Fund - Tuinuke", "type": "Grant / Government", "sector": "Women-led Businesses", "county": "All Counties", "min_amount": 100000, "max_amount": 750000, "rate_display": "0% interest + 6% one-time admin fee", "rate_min": 0.0, "rate_max": 0.0, "rate_type": "government_fee", "rating": 4.2, "requirements": "Registered women group, group bank account. First cycle 100k, rising to 750k by 5th cycle. Apply at constituency office.", "apply_link": "https://www.wef.co.ke/", "source_url": "https://www.wef.co.ke/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Kenya Industrial Estates - SME Loan", "type": "Government Loan", "sector": "Manufacturing, Processing", "county": "All Counties", "min_amount": 100000, "max_amount": 20000000, "rate_display": "Up to 10% p.a. - confirm current limit", "rate_min": 0.0, "rate_max": 10.0, "rate_type": "indicative_range", "rating": 4.0, "requirements": "ID, Business registration, business plan, machinery / working capital purpose.", "apply_link": "https://www.kie.co.ke/", "source_url": "https://www.kie.co.ke/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Biashara Kenya Fund", "type": "Government Loan", "sector": "Youth, Women, PWD Businesses", "county": "All Counties", "min_amount": 50000, "max_amount": 2500000, "rate_display": "6% retained cost - confirm", "rate_min": 6.0, "rate_max": 6.0, "rate_type": "government_fee", "rating": 3.9, "requirements": "Youth 35% / Women 35% / PWD 10% allocation. Merged YEDF + WEF + Uwezo. Confirm current product at county office.", "apply_link": "https://biasharakenya.go.ke/", "source_url": "https://biasharakenya.go.ke/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "NYOTA Project", "type": "Grant / Government", "sector": "Youth-led Businesses", "county": "All Counties", "min_amount": 50000, "max_amount": 50000, "rate_display": "Grant - 0% - non-repayable", "rate_min": 0.0, "rate_max": 0.0, "rate_type": "grant", "rating": 4.0, "requirements": "Age 18-29, up to 35 for PWD. Non-repayable youth capital. Windows open periodically - confirm if open.", "apply_link": "https://www.nyota.go.ke/", "source_url": "https://www.nyota.go.ke/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Hustler Fund - Business", "type": "Government Loan", "sector": "Micro Businesses", "county": "All Counties", "min_amount": 500, "max_amount": 200000, "rate_display": "8% p.a., Personal 500-50k, SME 10k-200k", "rate_min": 8.0, "rate_max": 8.0, "rate_type": "government_fee", "rating": 3.8, "requirements": "ID, phone, *254#. Personal 500-50k, 14 days. SME tier 10k-200k for registered business. 5% goes to savings.", "apply_link": "https://www.hustlerfund.go.ke/", "source_url": "https://www.hustlerfund.go.ke/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    # 21-34 VENTURE CAPITAL - 14
    {"name": "Novastar Ventures", "type": "Venture Capital", "sector": "Agriculture, Health, Fintech, Energy", "county": "All Counties", "min_amount": 65000000, "max_amount": 390000000, "rate_display": "Equity - no interest, takes equity stake", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.6, "requirements": "Revenue, scalable model, pitch deck, 12-24 months traction. $500K-$3M ticket.", "apply_link": "https://www.novastarventures.com/", "source_url": "https://www.novastarventures.com/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Savannah Fund", "type": "Venture Capital", "sector": "Technology, Fintech, Edtech, Agtech", "county": "All Counties", "min_amount": 3250000, "max_amount": 65000000, "rate_display": "Equity - no interest, takes equity stake", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.4, "requirements": "Tech startup, MVP, team, pitch deck. $25K-$500K seed.", "apply_link": "https://savannahfund.com/", "source_url": "https://savannahfund.com/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Enza Capital", "type": "Venture Capital", "sector": "Fintech, Logistics, Energy, Health", "county": "All Counties", "min_amount": 6500000, "max_amount": 260000000, "rate_display": "Equity - no interest, takes equity stake", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.5, "requirements": "Tech company solving large problem, traction, Nairobi office. $50K+ checks.", "apply_link": "https://www.enzacapital.com/", "source_url": "https://www.enzacapital.com/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "54 Collective (Founders Factory Africa)", "type": "Venture Capital", "sector": "Technology, All Sectors", "county": "All Counties", "min_amount": 5200000, "max_amount": 260000000, "rate_display": "Equity - no interest, takes equity stake", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.4, "requirements": "Early-stage tech, venture studio + VC. $40K-$2M.", "apply_link": "https://54collective.com/", "source_url": "https://54collective.com/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "DOB Equity", "type": "Venture Capital", "sector": "Food, Agriculture, Agribusiness", "county": "All Counties", "min_amount": 130000000, "max_amount": 494000000, "rate_display": "Equity - no interest, takes equity stake", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.5, "requirements": "Food / agri SME with revenue, impact. $1M-$3.8M.", "apply_link": "https://www.dobequity.com/", "source_url": "https://www.dobequity.com/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Equator VC", "type": "Venture Capital", "sector": "Technology, Climate, Fintech", "county": "All Counties", "min_amount": 13000000, "max_amount": 390000000, "rate_display": "Equity - no interest, takes equity stake", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.3, "requirements": "Seed to Series B, tech-enabled, pitch + traction.", "apply_link": "https://www.equator.vc/", "source_url": "https://www.equator.vc/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Catalyst Fund", "type": "Venture Capital", "sector": "Fintech, Climate, Health", "county": "All Counties", "min_amount": 6500000, "max_amount": 130000000, "rate_display": "Equity - no interest, takes equity stake", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.3, "requirements": "Pre-seed / seed, inclusive fintech / climate. Accelerator + investment.", "apply_link": "https://www.thecatalystfund.com/", "source_url": "https://www.thecatalystfund.com/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Delta40", "type": "Venture Capital", "sector": "Technology, Energy, Agriculture", "county": "All Counties", "min_amount": 6500000, "max_amount": 130000000, "rate_display": "Equity - no interest, takes equity stake", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.2, "requirements": "Pre-seed / seed, African founders, pitch + MVP.", "apply_link": "https://www.delta40.com/", "source_url": "https://www.delta40.com/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "TLcom Capital - TIDE Africa", "type": "Venture Capital", "sector": "Technology, Fintech, Commerce", "county": "All Counties", "min_amount": 65000000, "max_amount": 1300000000, "rate_display": "Equity - no interest, takes equity stake", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.6, "requirements": "Series A+, strong revenue, large market. $500K-$10M.", "apply_link": "https://tlcomcapital.com/", "source_url": "https://tlcomcapital.com/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Acumen Fund", "type": "Venture Capital", "sector": "Agriculture, Health, Energy, Education", "county": "All Counties", "min_amount": 6500000, "max_amount": 260000000, "rate_display": "Equity / Debt - impact, patient capital", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.5, "requirements": "Social enterprise, measurable impact, revenue model.", "apply_link": "https://acumen.org/", "source_url": "https://acumen.org/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Safaricom Spark Fund", "type": "Venture Capital", "sector": "Technology, Mobile, Fintech", "county": "All Counties", "min_amount": 6500000, "max_amount": 65000000, "rate_display": "Equity - no interest, takes equity stake", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.4, "requirements": "Mobile / tech startup using Safaricom ecosystem, MVP + traction. Up to $500K.", "apply_link": "https://www.safaricom.co.ke/sparkfund", "source_url": "https://www.safaricom.co.ke/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Antler East Africa", "type": "Venture Capital", "sector": "Technology, All Sectors", "county": "Nairobi", "min_amount": 6500000, "max_amount": 13000000, "rate_display": "Equity - day-zero, takes equity stake", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.3, "requirements": "Founder, idea stage accepted. Nairobi residency program. Up to $100K.", "apply_link": "https://www.antler.co/locations/east-africa", "source_url": "https://www.antler.co/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Launch Africa Ventures", "type": "Venture Capital", "sector": "Technology, Fintech", "county": "All Counties", "min_amount": 6500000, "max_amount": 130000000, "rate_display": "Equity - no interest, takes equity stake", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.2, "requirements": "Seed tech, pan-African, traction + team.", "apply_link": "https://www.launchafrica.vc/", "source_url": "https://www.launchafrica.vc/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Chandaria Capital", "type": "Venture Capital", "sector": "Retail Tech, Health, Energy", "county": "All Counties", "min_amount": 6500000, "max_amount": 195000000, "rate_display": "Equity - no interest, takes equity stake", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.3, "requirements": "Seed to Series A, Kenyan founder, revenue / traction.", "apply_link": "https://www.chandariacapital.com/", "source_url": "https://www.chandariacapital.com/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    # 35-38 ANGEL NETWORKS - 4
    {"name": "Nairobi Business Angel Network (NaiBAN)", "type": "Angel Network", "sector": "Technology, All Sectors", "county": "Nairobi", "min_amount": 1300000, "max_amount": 32500000, "rate_display": "Equity - angel, takes equity stake", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.4, "requirements": "Pre-seed / seed, pitch deck, MVP. $10K-$250K. Member-led decision.", "apply_link": "https://www.naiban.com/", "source_url": "https://www.naiban.com/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "ViKtoria Business Angels Network (VBAN)", "type": "Angel Network", "sector": "Technology, All Sectors", "county": "All Counties", "min_amount": 6500000, "max_amount": 65000000, "rate_display": "Equity - angel, takes equity stake", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.3, "requirements": "Tech-enabled, East Africa, pitch + screening. $50K-$500K.", "apply_link": "https://www.viktoria.co.ke/", "source_url": "https://www.viktoria.co.ke/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Angaza Capital", "type": "Angel Network", "sector": "All Sectors", "county": "All Counties", "min_amount": 1300000, "max_amount": 19500000, "rate_display": "Equity - angel, takes equity stake", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.1, "requirements": "Early-stage, founder-led, pitch. $10K-$150K.", "apply_link": "https://angazacapital.com/", "source_url": "https://angazacapital.com/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Chalo Group", "type": "Angel Network", "sector": "All Sectors", "county": "All Counties", "min_amount": 3250000, "max_amount": 9750000, "rate_display": "Equity - angel, takes equity stake", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.0, "requirements": "Local / female founders preferred, referral. $25K-$75K.", "apply_link": "https://www.chalogroup.com/", "source_url": "https://www.chalogroup.com/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    # 39-47 DEVELOPMENT FINANCE - 9
    {"name": "DEG Germany (KfW)", "type": "Development Finance", "sector": "All Sectors, Energy, Agriculture", "county": "All Counties", "min_amount": 13000000, "max_amount": 1300000000, "rate_display": "Grant / Debt / Equity - DFI, confirm terms", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.6, "requirements": "Most active backer in Kenya - 34 startups. Grants + debt. Apply via program / partner.", "apply_link": "https://www.deginvest.de/", "source_url": "https://www.deginvest.de/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "British International Investment (BII)", "type": "Development Finance", "sector": "All Sectors, Energy, Financial Services", "county": "All Counties", "min_amount": 130000000, "max_amount": 2600000000, "rate_display": "Debt / Equity - DFI, confirm terms", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.6, "requirements": "Large SME / infrastructure, via bank / fund partner. Co-invested in M-Kopa $200M.", "apply_link": "https://www.bii.co.uk/", "source_url": "https://www.bii.co.uk/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "IFC - International Finance Corporation", "type": "Development Finance", "sector": "All Sectors", "county": "All Counties", "min_amount": 65000000, "max_amount": 2600000000, "rate_display": "Debt / Equity - DFI, confirm terms", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.5, "requirements": "Growth SME, via bank / fund. Co-invested in M-Kopa.", "apply_link": "https://www.ifc.org/", "source_url": "https://www.ifc.org/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "FMO - Dutch Development Bank", "type": "Development Finance", "sector": "Energy, Agriculture, Financial Services", "county": "All Counties", "min_amount": 65000000, "max_amount": 1300000000, "rate_display": "Debt / Equity - DFI, confirm terms", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.5, "requirements": "Via fund / bank partner, impact + revenue.", "apply_link": "https://www.fmo.nl/", "source_url": "https://www.fmo.nl/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Norfund", "type": "Development Finance", "sector": "Clean Energy, Green Infrastructure, Financial Institutions", "county": "All Counties", "min_amount": 65000000, "max_amount": 1300000000, "rate_display": "Debt / Equity - DFI, confirm terms", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.4, "requirements": "Clean energy, green infra, scalable enterprise. Norwegian DFI.", "apply_link": "https://www.norfund.no/", "source_url": "https://www.norfund.no/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "African Guarantee Fund (AGF)", "type": "Development Finance", "sector": "All Sectors", "county": "All Counties", "min_amount": 50000, "max_amount": 50000000, "rate_display": "Guarantee - helps you get bank loan, no direct loan", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.3, "requirements": "SME rejected by bank for collateral. AGF guarantees 50-75% to bank. Apply via partner bank.", "apply_link": "https://www.africanguaranteefund.com/", "source_url": "https://www.africanguaranteefund.com/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Afreximbank", "type": "Development Finance", "sector": "Trade, Manufacturing, Export", "county": "All Counties", "min_amount": 13000000, "max_amount": 2600000000, "rate_display": "Trade finance / Debt - confirm terms", "rate_min": None, "rate_max": None, "rate_type": "indicative_range", "rating": 4.4, "requirements": "Export / trade, via bank. Trade finance, project finance.", "apply_link": "https://www.afreximbank.com/", "source_url": "https://www.afreximbank.com/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Trade and Development Bank (TDB)", "type": "Development Finance", "sector": "Trade, Infrastructure, Energy", "county": "All Counties", "min_amount": 13000000, "max_amount": 2600000000, "rate_display": "Debt - DFI, confirm terms", "rate_min": None, "rate_max": None, "rate_type": "indicative_range", "rating": 4.3, "requirements": "Trade / project, via bank / direct.", "apply_link": "https://www.tdbgroup.org/", "source_url": "https://www.tdbgroup.org/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Mirova", "type": "Development Finance", "sector": "Energy, Solar, Climate", "county": "All Counties", "min_amount": 130000000, "max_amount": 39000000000, "rate_display": "Debt - DFI, confirm terms", "rate_min": None, "rate_max": None, "rate_type": "indicative_range", "rating": 4.5, "requirements": "Large energy / solar. Led d.light $300M debt in 2025.", "apply_link": "https://www.mirova.com/", "source_url": "https://www.mirova.com/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    # 48-55 GRANTS - 8
    {"name": "Tony Elumelu Foundation", "type": "Grant", "sector": "All Sectors", "county": "All Counties", "min_amount": 650000, "max_amount": 650000, "rate_display": "Grant - $5,000 non-repayable + training", "rate_min": 0.0, "rate_max": 0.0, "rate_type": "grant", "rating": 4.6, "requirements": "African entrepreneur, business idea / <3 years. Annual application, $5,000 + mentorship.", "apply_link": "https://www.tefconnect.net/", "source_url": "https://www.tefconnect.net/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Kenya Climate Innovation Center (KCIC)", "type": "Grant", "sector": "Climate, Energy, Agriculture, Water", "county": "All Counties", "min_amount": 650000, "max_amount": 13000000, "rate_display": "Grant / Incubation - KES 500K-10M", "rate_min": 0.0, "rate_max": 0.0, "rate_type": "grant", "rating": 4.4, "requirements": "Climate-smart business, incubation + grant. Apply via KCIC program.", "apply_link": "https://www.kenyacic.org/", "source_url": "https://www.kenyacic.org/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Kenya Climate Ventures (KCV)", "type": "Grant", "sector": "Climate, Energy, Agriculture", "county": "All Counties", "min_amount": 6500000, "max_amount": 65000000, "rate_display": "Patient capital - equity / debt, confirm terms", "rate_min": None, "rate_max": None, "rate_type": "equity", "rating": 4.3, "requirements": "Climate-smart SME, early / growth stage, patient capital + support.", "apply_link": "https://www.kcv.co.ke/", "source_url": "https://www.kcv.co.ke/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "PREO - Powering Renewable Energy Opportunities", "type": "Grant", "sector": "Renewable Energy", "county": "All Counties", "min_amount": 1300000, "max_amount": 65000000, "rate_display": "Grant - non-repayable", "rate_min": 0.0, "rate_max": 0.0, "rate_type": "grant", "rating": 4.4, "requirements": "Renewable energy productive use, grant to 13 startups so far in Kenya.", "apply_link": "https://www.preo.org/", "source_url": "https://www.preo.org/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "USAID Kenya Investment Mechanism", "type": "Grant", "sector": "Agriculture, Health, Energy", "county": "All Counties", "min_amount": 6500000, "max_amount": 260000000, "rate_display": "Grant / Technical Assistance", "rate_min": 0.0, "rate_max": 0.0, "rate_type": "grant", "rating": 4.2, "requirements": "Via partner / program, not direct walk-in. Check current windows.", "apply_link": "https://www.usaid.gov/kenya", "source_url": "https://www.usaid.gov/kenya", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Google for Startups - Black Founders Fund", "type": "Grant", "sector": "Technology", "county": "All Counties", "min_amount": 6500000, "max_amount": 13000000, "rate_display": "Grant - non-repayable, no equity", "rate_min": 0.0, "rate_max": 0.0, "rate_type": "grant", "rating": 4.5, "requirements": "Black-led tech startup, traction. $50K-$100K grant, annual cohort.", "apply_link": "https://startup.google.com/", "source_url": "https://startup.google.com/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Standard Chartered Women in Technology", "type": "Grant", "sector": "Technology, Women-led", "county": "All Counties", "min_amount": 1170000, "max_amount": 15730000, "rate_display": "Grant - $9K-$121K non-repayable", "rate_min": 0.0, "rate_max": 0.0, "rate_type": "grant", "rating": 4.4, "requirements": "Women-led tech, Kenya cohort, pitch + incubation.", "apply_link": "https://www.sc.com/ke/", "source_url": "https://www.sc.com/ke/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
    {"name": "Anzisha Prize", "type": "Grant", "sector": "Youth Entrepreneurs, All Sectors", "county": "All Counties", "min_amount": 650000, "max_amount": 3900000, "rate_display": "Grant / Prize - non-repayable", "rate_min": 0.0, "rate_max": 0.0, "rate_type": "grant", "rating": 4.3, "requirements": "Age 15-22, young entrepreneur, pitch competition. $5K-$30K prize.", "apply_link": "https://anzishaprize.org/", "source_url": "https://anzishaprize.org/", "verification_status": "indicative", "disclaimer": FUNDER_DISCLAIMER},
]

# ================= COUNTIES + COMPANIES (your original) =================
COUNTIES = [
    ("001", "Mombasa", "Coast", "Mombasa"), ("002", "Kwale", "Coast", "Kwale"), ("003", "Kilifi", "Coast", "Kilifi"),
    ("004", "Tana River", "Coast", "Hola"), ("005", "Lamu", "Coast", "Lamu"), ("006", "Taita-Taveta", "Coast", "Voi"),
    ("007", "Garissa", "North Eastern", "Garissa"), ("008", "Wajir", "North Eastern", "Wajir"), ("009", "Mandera", "North Eastern", "Mandera"),
    ("010", "Marsabit", "Eastern", "Marsabit"), ("011", "Isiolo", "Eastern", "Isiolo"), ("012", "Meru", "Eastern", "Meru"),
    ("013", "Tharaka-Nithi", "Eastern", "Chuka"), ("014", "Embu", "Eastern", "Embu"), ("015", "Kitui", "Eastern", "Kitui"),
    ("016", "Machakos", "Eastern", "Machakos"), ("017", "Makueni", "Eastern", "Wote"), ("018", "Nyandarua", "Central", "Ol Kalou"),
    ("019", "Nyeri", "Central", "Nyeri"), ("020", "Kirinyaga", "Central", "Kerugoya"), ("021", "Murang'a", "Central", "Murang'a"),
    ("022", "Kiambu", "Central", "Kiambu"), ("023", "Turkana", "Rift Valley", "Lodwar"), ("024", "West Pokot", "Rift Valley", "Kapenguria"),
    ("025", "Samburu", "Rift Valley", "Maralal"), ("026", "Trans Nzoia", "Rift Valley", "Kitale"), ("027", "Uasin Gishu", "Rift Valley", "Eldoret"),
    ("028", "Elgeyo-Marakwet", "Rift Valley", "Iten"), ("029", "Nandi", "Rift Valley", "Kapsabet"), ("030", "Baringo", "Rift Valley", "Kabarnet"),
    ("031", "Laikipia", "Rift Valley", "Rumuruti"), ("032", "Nakuru", "Rift Valley", "Nakuru"), ("033", "Narok", "Rift Valley", "Narok"),
    ("034", "Kajiado", "Rift Valley", "Kajiado"), ("035", "Kericho", "Rift Valley", "Kericho"), ("036", "Bomet", "Rift Valley", "Bomet"),
    ("037", "Kakamega", "Western", "Kakamega"), ("038", "Vihiga", "Western", "Mbale"), ("039", "Bungoma", "Western", "Bungoma"),
    ("040", "Busia", "Western", "Busia"), ("041", "Siaya", "Nyanza", "Siaya"), ("042", "Kisumu", "Nyanza", "Kisumu"),
    ("043", "Homa Bay", "Nyanza", "Homa Bay"), ("044", "Migori", "Nyanza", "Migori"), ("045", "Kisii", "Nyanza", "Kisii"),
    ("046", "Nyamira", "Nyanza", "Nyamira"), ("047", "Nairobi", "Nairobi", "Nairobi"),
]

COMPANIES = [
    ("Safaricom PLC", "Telcos & ISPs", "Nairobi"), ("Equity Bank Kenya", "Banks", "Nairobi"), ("KCB Group", "Banks", "Nairobi"),
    ("Co-operative Bank", "Banks", "Nairobi"), ("ABSA Bank Kenya", "Banks", "Nairobi"), ("NCBA Group", "Banks", "Nairobi"),
    ("Stanbic Bank Kenya", "Banks", "Nairobi"), ("Diamond Trust Bank", "Banks", "Nairobi"), ("I&M Bank", "Banks", "Nairobi"),
    ("Family Bank", "Banks", "Nairobi"), ("Britam Holdings", "Insurance & HMOs", "Nairobi"), ("Jubilee Insurance", "Insurance & HMOs", "Nairobi"),
    ("CIC Insurance", "Insurance & HMOs", "Nairobi"), ("Sanlam Kenya", "Insurance & HMOs", "Nairobi"), ("Kenya Re", "Insurance & HMOs", "Nairobi"),
    ("East African Breweries", "FMCG - Food & Beverage", "Nairobi"), ("Kenya Airways", "Aviation & Airlines", "Nairobi"),
    ("KenGen", "Energy - Electricity Generation", "Nairobi"), ("Kenya Power", "Energy - Utilities & Water", "Nairobi"),
    ("Kakuzi PLC", "Agribusiness - Crops & Farming", "Murang'a"), ("Sasini PLC", "Agribusiness - Crops & Farming", "Kiambu"),
    ("Williamson Tea", "Agribusiness - Crops & Farming", "Kericho"), ("Kapchorua Tea", "Agribusiness - Crops & Farming", "Nandi"),
    ("Limuru Tea", "Agribusiness - Crops & Farming", "Kiambu"), ("TotalEnergies Kenya", "Energy - Oil & Gas", "Nairobi"),
    ("Bamburi Cement", "Manufacturing - Construction Materials", "Mombasa"), ("East African Portland Cement", "Manufacturing - Construction Materials", "Machakos"),
    ("Nation Media Group", "Media & Broadcasting", "Nairobi"), ("Standard Group", "Media & Broadcasting", "Nairobi"),
    ("Royal Media Services", "Media & Broadcasting", "Nairobi"), ("Nairobi Securities Exchange", "Capital Markets & Investment Banks", "Nairobi"),
    ("Centum Investment", "Capital Markets & Investment Banks", "Nairobi"), ("TransCentury", "Construction & Infrastructure", "Nairobi"),
    ("Car & General", "Automotive - Dealerships", "Nairobi"), ("Sameer Africa", "Manufacturing - Automotive & Assembly", "Nairobi"),
    ("Naivas Supermarket", "Retail - Supermarkets & Chains", "Nairobi"), ("Quickmart", "Retail - Supermarkets & Chains", "Nairobi"),
    ("Carrefour Kenya", "Retail - Supermarkets & Chains", "Nairobi"), ("Brookside Dairy", "Agribusiness - Livestock & Dairy", "Kiambu"),
    ("New Kenya Co-operative Creameries", "Agribusiness - Livestock & Dairy", "Nakuru"), ("Bidco Africa", "Manufacturing - Food Processing", "Nairobi"),
    ("Unilever Kenya", "FMCG - Personal Care & Household", "Nairobi"), ("PZ Cussons", "FMCG - Personal Care & Household", "Nairobi"),
    ("BAT Kenya", "Manufacturing - Food Processing", "Nairobi"), ("Crown Paints", "Manufacturing - Chemicals & Plastics", "Nairobi"),
    ("Kenya Pipeline", "Energy - Oil & Gas", "Nairobi"), ("Mumias Sugar", "Agribusiness - Crops & Farming", "Kakamega"),
    ("Nzoia Sugar", "Agribusiness - Crops & Farming", "Bungoma"),
]

def get_counties():
    return [name for _, name, _, _ in COUNTIES]

def get_counties_expanded():
    return [{"code": code, "name": name, "region": region, "headquarters": hq} for code, name, region, hq in COUNTIES]

def get_companies():
    return list(COMPANIES)

def seed_counties(db: Session):
    inserted = 0
    existing = {r.name for r in db.exec(select(GeoData).where(GeoData.type == "county")).all()}
    for code, name, region, hq in COUNTIES:
        if name not in existing:
            row = GeoData(name=name, type="county", county=name)
            if hasattr(row, "code"): row.code = code
            if hasattr(row, "region"): row.region = region
            if hasattr(row, "headquarters"): row.headquarters = hq
            db.add(row); inserted += 1
    if inserted: db.commit()
    return inserted

def seed_companies(db: Session = None):
    close = False
    if db is None:
        db = Session(engine); close = True
    try:
        inserted = 0
        existing = {r.name for r in db.exec(select(Company)).all()}
        for name, sector, county in COMPANIES:
            if name not in existing:
                db.add(Company(name=name, sector=sector, county=county)); inserted += 1
        if inserted: db.commit()
        return {"status": "seeded", "inserted": inserted}
    finally:
        if close: db.close()

def seed_templates(db: Session):
    from app.modules.report_builder.models import ReportTemplate
    inserted = 0
    for row in TEMPLATE_SEED:
        ex = db.exec(select(ReportTemplate).where(ReportTemplate.report_type == row["report_type"])).first()
        if not ex:
            db.add(ReportTemplate(**row)); inserted += 1
    if inserted: db.commit()
    logger.info("seed_templates: %s", inserted)
    return inserted

def seed_funders(db: Session):
    from app.modules.report_builder.models import Funder
    inserted = 0
    for row in FUNDER_SEED:
        ex = db.exec(select(Funder).where(Funder.name == row["name"])).first()
        if not ex:
            db.add(Funder(**row)); inserted += 1
    if inserted: db.commit()
    logger.info("seed_funders: %s / total in file %s", inserted, len(FUNDER_SEED))
    return inserted

def seed_reference_data():
    with Session(engine) as db:
        c = seed_counties(db)
        comp = seed_companies(db)["inserted"]
        t = seed_templates(db)
        f = seed_funders(db)
    logger.info("seed_reference_data: counties=%s companies=%s templates=%s funders=%s", c, comp, t, f)
    return {"counties": c, "companies": comp, "templates": t, "funders": f}

def seed_all():
    ref = seed_reference_data()
    if not SEED_ENABLED:
        logger.info("seed_all live scrapers disabled, reference seeded: %s", ref)
        return {"status": "reference_seeded", "inserted": sum(ref.values()), **ref}
    inserted = sum(ref.values())
    try:
        from app.modules.jobs.scrapers import scrape_kpin_prices, fetch_real_news
        inserted += int(scrape_kpin_prices() or 0)
        inserted += int(fetch_real_news() or 0)
    except Exception as e:
        logger.warning("Live scraper seed failed: %s", e)
    try:
        from app.core.seed_master_plans import seed_plans_modules
        with Session(engine) as db:
            seed_plans_modules(db)
    except Exception as e:
        logger.warning("seed_plans_modules failed: %s", e)
    return {"status": "seeded", "inserted": inserted, "counties_kept": len(COUNTIES), "companies_kept": len(COMPANIES), **ref}

def seed_prices():
    return {"status": "disabled", "inserted": 0, "message": "Prices come only from live KPIN scraper, never seeded."}

def seed_metrics():
    return {"status": "disabled", "inserted": 0, "message": "Metrics come only from live KPIN scraper."}

def seed_news():
    if not SEED_ENABLED:
        return {"status": "disabled", "inserted": 0}
    try:
        from app.modules.jobs.scrapers import fetch_real_news
        return {"status": "seeded_from_live_sources", "inserted": int(fetch_real_news() or 0)}
    except Exception as e:
        logger.warning("News scraper failed: %s", e)
        return {"status": "failed", "inserted": 0}

if __name__ == "__main__":
    print(seed_all())
