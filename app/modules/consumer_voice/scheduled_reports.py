import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from sqlmodel import Session, select
from app.core.db import get_session as get_db, engine
from .router import get_combined_feedback
from .enterprise_models import PulseTracker

# Env vars to set in Render:
# SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, REPORT_FROM_EMAIL, REPORT_TO_EMAILS (comma-separated)

def send_weekly_pulse():
    """Called every Monday 8am Africa/Nairobi by APScheduler"""
    db = next(get_db())
    try:
        trackers = db.exec(select(PulseTracker).where(PulseTracker.is_active == True)).all()
        if not trackers:
            # Fallback: send for default topics if no trackers yet
            trackers = [PulseTracker(name="Default", keywords="coffee,maize,milk", countries="KE")]
        to_emails = [e.strip() for e in os.getenv("REPORT_TO_EMAILS", "").split(",") if e.strip()]
        if not to_emails:
            print("Weekly Pulse: No REPORT_TO_EMAILS set, skipping")
            return
        for t in trackers:
            keywords = [k.strip() for k in (t.keywords or "").split(",") if k.strip()]
            for kw in keywords[:3]:
                feedback = get_combined_feedback(db, None, None, kw, country="KE", language="all")
                pos = sum(1 for f in feedback if f["sentiment"] == "POSITIVE")
                neg = sum(1 for f in feedback if f["sentiment"] == "NEGATIVE")
                neu = sum(1 for f in feedback if f["sentiment"] == "NEUTRAL")
                items_html = "".join([f"<li>[{f['sentiment']}] {f['text'][:200]} - <a href='{f.get('url','')}'>Source</a></li>" for f in feedback[:10]])
                html = f"""
                <h2>Weekly Pulse Report - {kw} - {datetime.now().strftime('%Y-%m-%d')}</h2>
                <p>Total: {len(feedback)} | Positive: {pos} | Neutral: {neu} | Negative: {neg}</p>
                <h3>Top Mentions</h3><ul>{items_html}</ul>
                <p>Methodology: Rule-based lexicon English + Swahili/Sheng. Sources: Google News RSS (Verified) + User Submitted. If 0 mentions, we show 0.</p>
                <p>View live: https://your-app.onrender.com/voice/?q={kw}</p>
                """
                msg = MIMEMultipart("alternative")
                msg["Subject"] = f"Weekly Pulse - {kw} - {datetime.now().strftime('%Y-%m-%d')}"
                msg["From"] = os.getenv("REPORT_FROM_EMAIL", os.getenv("SMTP_USER", ""))
                msg["To"] = ", ".join(to_emails)
                msg.attach(MIMEText(html, "html"))
                with smtplib.SMTP(os.getenv("SMTP_HOST", "smtp.gmail.com"), int(os.getenv("SMTP_PORT", "587"))) as server:
                    server.starttls()
                    server.login(os.getenv("SMTP_USER", ""), os.getenv("SMTP_PASS", ""))
                    server.sendmail(msg["From"], to_emails, msg.as_string())
                print(f"Weekly Pulse sent for {kw} to {to_emails}")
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
