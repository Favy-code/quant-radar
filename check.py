import yfinance as yf
import pandas as pd
import requests
import sys
import os

# Accept ticker from GitHub Actions input or laptop terminal
raw_ticker = os.environ.get("TARGET_TICKER") or (sys.argv[1] if len(sys.argv) > 1 else "SBIN")
ticker = raw_ticker.strip().upper()
if not ticker.endswith(".NS") and not ticker.endswith(".BO"):
    ticker += ".NS"

df = yf.Ticker(ticker).history(period="60d", interval="15min")
if df.empty or len(df) < 30:
    print(f"❌ Could not fetch enough data for {ticker}")
    sys.exit(1)

# 1. 10/20 EMA
df['EMA_10'] = df['Close'].ewm(span=10, adjust=False).mean()
df['EMA_20'] = df['Close'].ewm(span=20, adjust=False).mean()

# 2. 14-Day RSI
delta = df['Close'].diff()
gain = delta.where(delta > 0, 0).rolling(window=14).mean()
loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
df['RSI'] = 100 - (100 / (1 + (gain / loss)))

# 3. 14-Day ATR & Volume
tr = pd.DataFrame({
    'hl': df['High'] - df['Low'],
    'hc': (df['High'] - df['Close'].shift()).abs(),
    'lc': (df['Low'] - df['Close'].shift()).abs()
}).max(axis=1)
df['ATR'] = tr.rolling(window=14).mean()
df['Avg_Volume'] = df['Volume'].rolling(window=10).mean()
df = df.dropna()

today = df.iloc[-1]
yesterday = df.iloc[-2]

# Evaluate every rule individually so you see WHY it passes or fails
ema_spread = ((today['EMA_10'] - today['EMA_20']) / today['EMA_20']) * 100
standard_cross = (today['EMA_10'] > today['EMA_20']) and (yesterday['EMA_10'] <= yesterday['EMA_20'])
kiss_zone = -1.0 < ema_spread <= 0

vol_ratio = today['Volume'] / today['Avg_Volume']
turnover_cr = (today['Volume'] * today['Close']) / 10000000
micro_trend = (today['High'] > yesterday['High']) and (today['Low'] > yesterday['Low'])
power_zone = 55 < today['RSI'] < 75

# Risk Levels
entry = today['Close']
sl = entry - (today['ATR'] * 1.5)
target = entry + (today['ATR'] * 3.0)

# Verdict
if standard_cross and vol_ratio > 1.5 and micro_trend and power_zone and turnover_cr > 50:
    verdict = "🚨 BUY SIGNAL (Standard Crossover)"
elif kiss_zone and vol_ratio > 2.0 and micro_trend and power_zone and turnover_cr > 50:
    verdict = "⚡ BUY SIGNAL (Early Anticipation Kiss)"
else:
    verdict = "⏳ NO TRADE (Conditions Not Met)"

report = (
    f"🔍 ON-DEMAND SCAN: {ticker}\n"
    f"Verdict: {verdict}\n\n"
    f"1️⃣ EMA (10/20): {'✅' if (standard_cross or kiss_zone) else '❌'} "
    f"(10E: {today['EMA_10']:.1f} | 20E: {today['EMA_20']:.1f} | Spread: {ema_spread:.2f}%)\n"
    f"2️⃣ RSI (55-75): {'✅' if power_zone else '❌'} ({today['RSI']:.1f})\n"
    f"3️⃣ Volume Spike: {'✅' if vol_ratio > 1.5 else '❌'} ({vol_ratio:.2f}x avg)\n"
    f"4️⃣ Micro-Trend: {'✅' if micro_trend else '❌'} (Higher High & Low)\n"
    f"5️⃣ Turnover (>50Cr): {'✅' if turnover_cr > 50 else '❌'} (₹{turnover_cr:.1f} Cr)\n\n"
    f"📐 ATR Levels (ATR: ₹{today['ATR']:.2f})\n"
    f"• CMP/Entry: ₹{entry:.2f}\n"
    f"• Target (3x ATR): ₹{target:.2f}\n"
    f"• Stop Loss (1.5x ATR): ₹{sl:.2f}"
)

print(report)

bot_token = os.environ.get("TELEGRAM_BOT_TOKEN")
chat_id = os.environ.get("TELEGRAM_CHAT_ID")
if bot_token and chat_id:
    requests.post(
        f"https://api.telegram.org/bot{bot_token}/sendMessage",
        data={"chat_id": chat_id, "text": report}
    )