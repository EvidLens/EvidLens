import os
import re
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from sqlmodel import select
from app.core.db import get_session as get_db
from .router import get_combined_feedback
from .enterprise_models import PulseTracker

# Env vars to set in Render:
# SMTP_HOST, SMTP_PORT, SMTP_USE_SSL, SMTP_USE_TLS, SMTP_USER, SMTP_PASS, REPORT_FROM_EMAIL, REPORT_TO_EMAILS (comma-separated)
#
# Example - Kenyan domain (cPanel / Truehost / HostPinnacle / Safaricom):
# SMTP_HOST=mail.evidlens.co.ke
# SMTP_PORT=465
# SMTP_USE_SSL=true
# SMTP_USE_TLS=false
# SMTP_USER=reports@evidlens.co.ke
# SMTP_PASS=your-cpanel-email-password
# REPORT_FROM_EMAIL=reports@evidlens.co.ke
# REPORT_TO_EMAILS=info@safaricom.co.ke, j.kamau@uonbi.ac.ke, team@company.co.ke, boss@gmail.com, info@brand.com
#
# Example - Gmail:
# SMTP_HOST=smtp.gmail.com
# SMTP_PORT=587
# SMTP_USE_SSL=false
# SMTP_USE_TLS=true
# SMTP_USER=you@gmail.com
# SMTP_PASS=your-gmail-app-password
# REPORT_FROM_EMAIL=you@gmail.com
# REPORT_TO_EMAILS=info@company.co.ke, someone@uonbi.ac.ke, team@school.ac.ke, boss@gmail.com
#
# Example - .ac.ke university:
# SMTP_HOST=mail.uonbi.ac.ke
# SMTP_PORT=587
# SMTP_USE_SSL=false
# SMTP_USE_TLS=true
# SMTP_USER=you@uonbi.ac.ke
# SMTP_PASS=your-password
# REPORT_FROM_EMAIL=you@uonbi.ac.ke
# REPORT_TO_EMAILS=student@uonbi.ac.ke, info@company.co.ke, boss@gmail.com

# --- EMAIL VALIDATION: allows ALL domains - no whitelist, no blocking ---
# Kenyan: .co.ke, .ac.ke, .or.ke, .go.ke, .ne.ke, .sc.ke, .me.ke, .mobi.ke, .info.ke, .ke
# Global: .com, .org, .net, .co, .io, .ai, .app, .digital, .africa, .edu
# Free mail: gmail.com, yahoo.com, outlook.com, hotmail.com, live.com, icloud.com, proton.me, zoho.com
# Old Kenyan ISPs: swiftkenya.com, africaonline.co.ke, wananchi.com, accesskenya.com, iconnect.co.ke, kenyaweb.com
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

ALLOWED_DOMAINS_NOTE = """
All allowed - no blocking:
Kenyan: co.ke, ac.ke, or.ke, go.ke, ne.ke, sc.ke, me.ke, mobi.ke, info.ke, ke
Global: com, org, net, co, io, ai, app, digital, africa, edu
Free: gmail.com, yahoo.com, outlook.com, hotmail.com, live.com, icloud.com, proton.me, zoho.com
Kenyan ISPs: swiftkenya.com, africaonline.co.ke, wananchi.com, accesskenya.com, iconnect.co.ke, kenyaweb.com
"""

def _is_valid_email(e: str) -> bool:
    e = (e or "").strip().lower()
    if not EMAIL_RE.match(e):
        return False
    # No domain is blocked - .com, .co.ke, .ac.ke, .go.ke, .or.ke, .sc.ke, .org, .net all pass
    return True

def _get_recipients():
    raw = os.getenv("REPORT_TO_EMAILS", "")
    emails = [e.strip() for e in raw.split(",") if e.strip()]
    valid = [e for e in emails if _is_valid_email(e)]
    invalid = [e for e in emails if e not in valid]
    if invalid:
        print(f"Weekly Pulse: skipped invalid emails: {invalid}")
    return valid

def _send_email(subject: str, html: str, to_emails: list):
    host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    port = int(os.getenv("SMTP_PORT", "587"))
    user = os.getenv("SMTP_USER", "")
    password = os.getenv("SMTP_PASS", "")
    from_email = os.getenv("REPORT_FROM_EMAIL", user)
    use_ssl = os.getenv("SMTP_USE_SSL", "false").lower() == "true"
    use_tls = os.getenv("SMTP_USE_TLS", "true").lower() == "true"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = from_email
    msg["To"] = ", ".join(to_emails)
    msg.attach(MIMEText(html, "html"))

    # Port 465 = SSL, Port 587 = STARTTLS, Port 25 = plain
    # Kenyan cPanel often 465 SSL or 587 TLS - both supported
    if use_ssl or port == 465:
        with smtplib.SMTP_SSL(host, port, timeout=20) as server:
            if user and password:
                server.login(user, password)
            server.sendmail(from_email, to_emails, msg.as_string())
    else:
        with smtplib.SMTP(host, port, timeout=20) as server:
            if use_tls:
                server.starttls()
            if user and password:
                server.login(user, password)
            server.sendmail(from_email, to_emails, msg.as_string())

def send_weekly_pulse():
    """Called every Monday 8am Africa/Nairobi by APScheduler"""
    db = next(get_db())
    try:
        trackers = db.exec(select(PulseTracker).where(PulseTracker.is_active == True)).all()
        if not trackers:
            # Fallback: send for default topics if no trackers yet
            trackers = [PulseTracker(name="Default", keywords="coffee,maize,milk", countries="KE", language="all")]
        to_emails = _get_recipients()
        if not to_emails:
            print("Weekly Pulse: No REPORT_TO_EMAILS set, skipping")
            return
        print(f"Weekly Pulse: sending to {to_emails} - .com + .co.ke + .ac.ke + all others allowed")
        for t in trackers:
            keywords = [k.strip() for k in (t.keywords or "").split(",") if k.strip()]
            # FIXED: use tracker's real countries + language, not hardcoded KE
            countries = [c.strip().upper() for c in (t.countries or "KE").split(",") if c.strip()] or ["KE"]
            lang = (t.language or "all").lower()
            for kw in keywords[:3]:
                for country in countries[:2]:  # max 2 countries per email to avoid spam
                    feedback = get_combined_feedback(db, None, None, kw, country=country, language=lang)
                    pos = sum(1 for f in feedback if f["sentiment"] == "POSITIVE")
                    neg = sum(1 for f in feedback if f["sentiment"] == "NEGATIVE")
                    neu = sum(1 for f in feedback if f["sentiment"] == "NEUTRAL")
                    items_html = "".join([f"<li>[{f['sentiment']}] {f['text'][:200]} - <a href='{f.get('url','')}'>Source</a> ({f.get('platform','')})</li>" for f in feedback[:10]])
                    html = f"""
                    <h2>Weekly Pulse Report - {kw} ({country}) - {datetime.now().strftime('%Y-%m-%d')}</h2>
                    <p>Country: {country} | Language: {lang} | Total: {len(feedback)} | Positive: {pos} | Neutral: {neu} | Negative: {neg}</p>
                    <h3>Top Mentions</h3><ul>{items_html}</ul>
                    <p>Methodology: Rule-based lexicon English + Swahili/Sheng. Sources: Google News RSS (Verified) + User Submitted. If 0 mentions, we show 0.</p>
                    <p>View live: https://your-app.onrender.com/voice/?q={kw}&country={country}&language={lang}</p>
                    """
                    _send_email(
                        subject=f"Weekly Pulse - {kw} ({country}) - {datetime.now().strftime('%Y-%m-%d')}",
                        html=html,
                        to_emails=to_emails
                    )
                    print(f"Weekly Pulse sent for {kw} ({country}) to {to_emails}")
    except Exception as e:
        print(f"Weekly Pulse failed: {e}")
    finally:
        db.close()

def start_scheduler():
    # Needs: pip install apscheduler
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        from apscheduler.triggers.cron import CronTrigger
    except ImportError:
        print("APScheduler not installed - weekly email disabled. Add apscheduler to requirements.txt")
        return None
    sched = BackgroundScheduler(timezone="Africa/Nairobi")
    # Every Monday 8:00am Nairobi time
    sched.add_job(send_weekly_pulse, CronTrigger(day_of_week="mon", hour=8, minute=0))
    sched.start()
    print("Weekly Pulse scheduler started - Monday 8am Africa/Nairobi")
    return sched
