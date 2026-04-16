import os
import smtplib
from email.mime.text import MIMEText
import requests
import redis
import time
import logging
from backend.pg_db import get_pg_connection, release_pg_connection

ALERT_EMAIL = os.getenv("ALERT_EMAIL")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD")
SLACK_WEBHOOK = os.getenv("SLACK_WEBHOOK")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
r = redis.Redis.from_url(REDIS_URL)

REPORT_INTERVAL = int(os.getenv("REPORT_INTERVAL", 3600))  # seconds


def get_trade_report():
    conn = get_pg_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT timestamp, symbol, side, quantity, price, status, (quantity*price) as value
                FROM trades
                WHERE timestamp > NOW() - INTERVAL '1 hour'
                ORDER BY timestamp DESC
            """)
            trades = cur.fetchall()
    finally:
        release_pg_connection(conn)
    profit = 0
    report_lines = []
    for t in trades:
        # Simple P&L: positive for sell, negative for buy
        pnl = t['value'] if t['side'].lower() == 'sell' else -t['value']
        profit += pnl
        report_lines.append(f"{t['timestamp']} | {t['symbol']} | {t['side']} | Qty: {t['quantity']} | Price: {t['price']} | P&L: {pnl:.2f}")
    summary = f"Total P&L (last hour): {profit:.2f}\n" + "\n".join(report_lines)
    return summary

def send_email(msg):
    if ALERT_EMAIL:
        mime = MIMEText(msg)
        mime["Subject"] = "Trading System Profit/Loss Report"
        mime["From"] = ALERT_EMAIL
        mime["To"] = ALERT_EMAIL
        try:
            with smtplib.SMTP("smtp.gmail.com", 587) as server:
                server.starttls()
                server.login(ALERT_EMAIL, EMAIL_PASSWORD)
                server.sendmail(ALERT_EMAIL, [ALERT_EMAIL], mime.as_string())
        except Exception as e:
            import logging
            logger = logging.getLogger("auto_report")
            logger.error(f"Email report failed: {e}")

def send_telegram(msg):
    if TELEGRAM_TOKEN and TELEGRAM_CHAT_ID:
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        requests.post(url, data={"chat_id": TELEGRAM_CHAT_ID, "text": msg})

def send_slack(msg):
    if SLACK_WEBHOOK:
        requests.post(SLACK_WEBHOOK, json={"text": msg})

if __name__ == "__main__":
    import logging
    logger = logging.getLogger("auto_report")
    while True:
        report = get_trade_report()
        send_email(report)
        send_telegram(report)
        send_slack(report)
        logger.info(f"Report sent: {report}")
        time.sleep(REPORT_INTERVAL)
