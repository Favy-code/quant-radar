import xml.etree.ElementTree as ET
from urllib.parse import quote
import nltk
from nltk.sentiment.vader import SentimentIntensityAnalyzer
import requests
import os
from datetime import datetime, timezone, timedelta

# Download VADER lexicon quietly on the GitHub runner
nltk.download('vader_lexicon', quiet=True)
sia = SentimentIntensityAnalyzer()

# Map each NSE ticker to its exact company name to stop false matches (e.g. M&M candy)
WATCHLIST = {
    "RELIANCE.NS": "Reliance Industries",
    "HDFCBANK.NS": "HDFC Bank",
    "ICICIBANK.NS": "ICICI Bank",
    "SBIN.NS": "State Bank of India",
    "PNB.NS": "Punjab National Bank",
    "INFY.NS": "Infosys",
    "TCS.NS": "Tata Consultancy Services",
    "BHARTIARTL.NS": "Bharti Airtel",
    "LT.NS": "Larsen & Toubro",
    "BAJFINANCE.NS": "Bajaj Finance",
    "ADANIENT.NS": "Adani Enterprises",
    "ADANIPORTS.NS": "Adani Ports",
    "TATASTEEL.NS": "Tata Steel",
    "HINDALCO.NS": "Hindalco",
    "JSWSTEEL.NS": "JSW Steel",
    "M&M.NS": "Mahindra & Mahindra",
    "MARUTI.NS": "Maruti Suzuki",
    "SUNPHARMA.NS": "Sun Pharma",
    "BEL.NS": "Bharat Electronics",
    "HAL.NS": "Hindustan Aeronautics",
    "NTPC.NS": "NTPC",
    "POWERGRID.NS": "Power Grid",
    "COALINDIA.NS": "Coal India",
    "TRENT.NS": "Trent",
    "ZOMATO.NS": "Zomato"
}

def fetch_google_news(company_name, limit=5):
    """Fetch recent India-scoped stock headlines from Google News RSS."""
    query = quote(f'"{company_name}" (stock OR shares OR NSE) when:2d')
    url = f"https://news.google.com/rss/search?q={query}&hl=en-IN&gl=IN&ceid=IN:en"
    headers = {"User-Agent": "Mozilla/5.0"}

    resp = requests.get(url, headers=headers, timeout=10)
    resp.raise_for_status()

    root = ET.fromstring(resp.content)
    titles = []
    for item in root.findall(".//item")[:limit]:
        title = item.findtext("title", "").strip()
        if title:
            titles.append(title)
    return titles

ist_now = (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).strftime("%d %b %Y")
report_lines = [f"🧠 NIGHTBRAIN BRIEFING ({ist_now})"]
alerts_found = 0

for ticker, company in WATCHLIST.items():
    try:
        headlines = fetch_google_news(company, limit=5)
        if not headlines:
            continue

        scores = []
        for h in headlines:
            # Strip publisher suffix (" - Mint", " - Economic Times") before scoring
            clean_text = h.rsplit(" - ", 1)[0]
            scores.append(sia.polarity_scores(clean_text)["compound"])

        avg_sentiment = sum(scores) / len(scores)
        top_headline = headlines[0]

        # Flag only strong positive (>= 0.25) or strong negative (<= -0.25) catalysts
        if avg_sentiment >= 0.25:
            alerts_found += 1
            report_lines.append(f"🟢 {ticker} (+{avg_sentiment:.2f}): {top_headline}")
        elif avg_sentiment <= -0.25:
            alerts_found += 1
            report_lines.append(f"🔴 {ticker} ({avg_sentiment:.2f}): {top_headline}")

    except Exception:
        continue

if alerts_found == 0:
    report_lines.append("No extreme news catalysts detected across core F&O watchlist.")

final_msg = "\n\n".join(report_lines[:12])
print(final_msg)

bot_token = os.environ.get("TELEGRAM_BOT_TOKEN")
chat_id = os.environ.get("TELEGRAM_CHAT_ID")

if bot_token and chat_id:
    requests.post(
        f"https://api.telegram.org/bot{bot_token}/sendMessage",
        json={"chat_id": chat_id, "text": final_msg}
    )