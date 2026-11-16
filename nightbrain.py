import yfinance as yf
import nltk
from nltk.sentiment.vader import SentimentIntensityAnalyzer
import requests
import os
from datetime import datetime, timezone, timedelta

# Download VADER lexicon quietly on the GitHub runner
nltk.download('vader_lexicon', quiet=True)
sia = SentimentIntensityAnalyzer()

# Core high-beta F&O watchlist to scan for post-market news catalysts
watchlist = [
    "RELIANCE.NS", "HDFCBANK.NS", "ICICIBANK.NS", "SBIN.NS", "PNB.NS",
    "INFY.NS", "TCS.NS", "BHARTIARTL.NS", "LT.NS", "BAJFINANCE.NS",
    "ADANIENT.NS", "ADANIPORTS.NS", "TATASTEEL.NS", "HINDALCO.NS", "JSWSTEEL.NS",
    "M&M.NS", "MARUTI.NS", "SUNPHARMA.NS", "BEL.NS", "HAL.NS",
    "NTPC.NS", "POWERGRID.NS", "COALINDIA.NS", "TRENT.NS", "ZOMATO.NS"
]

ist_now = (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).strftime("%d %b %Y")
report_lines = [f"🧠 NIGHTBRAIN BRIEFING ({ist_now})\n"]
alerts_found = 0

for ticker in watchlist:
    try:
        stock = yf.Ticker(ticker)
        news_items = stock.news
        if not news_items:
            continue

        scores = []
        top_headline = ""

        for item in news_items[:5]:
            # Handle both old and new yfinance news dictionary formats
            content = item.get("content", item)
            title = content.get("title", "")
            if not title:
                continue
            if not top_headline:
                top_headline = title
            score = sia.polarity_scores(title)["compound"]
            scores.append(score)

        if not scores:
            continue

        avg_sentiment = sum(scores) / len(scores)

        # Flag only strong positive (> 0.25) or strong negative (< -0.25) catalysts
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

final_msg = "\n\n".join(report_lines[:12])  # Keep well within Telegram message limits
print(final_msg)

bot_token = os.environ.get("TELEGRAM_BOT_TOKEN")
chat_id = os.environ.get("TELEGRAM_CHAT_ID")

if bot_token and chat_id:
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    requests.post(url, data={"chat_id": chat_id, "text": final_msg})