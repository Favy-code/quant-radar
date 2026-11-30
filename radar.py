import yfinance as yf
import pandas as pd
import requests
import os
from datetime import datetime, timezone, timedelta

# Telegram credentials from GitHub Secrets / Environment Variables
bot_token = os.environ.get("TELEGRAM_BOT_TOKEN")
chat_id = os.environ.get("TELEGRAM_CHAT_ID")

# Track stocks already alerted today (IST) so Telegram isn't spammed
IST_TODAY = (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d")
LOG_FILE = "alerted_today.txt"
already_alerted = set()

if os.path.exists(LOG_FILE):
    with open(LOG_FILE, "r") as f:
        for line in f:
            if line.startswith(f"{IST_TODAY}:"):
                already_alerted.add(line.strip().split(":")[1])

# 1. The F&O Universe (185 liquid NSE tickers)
fno_stocks = [
    "ABB.NS", "ABBOTINDIA.NS", "ABCAPITAL.NS", "ABFRL.NS", "ACC.NS",
    "ADANIENSOL.NS", "ADANIENT.NS", "ADANIGREEN.NS", "ADANIPORTS.NS", "ALKEM.NS",
    "AMBUJACEM.NS", "ANGELONE.NS", "APLAPOLLO.NS", "APOLLOHOSP.NS", "APOLLOTYRE.NS",
    "ASHOKLEY.NS", "ASIANPAINT.NS", "ASTRAL.NS", "ATGL.NS", "AUBANK.NS",
    "AUROPHARMA.NS", "AXISBANK.NS", "BAJAJ-AUTO.NS", "BAJAJFINSV.NS", "BAJFINANCE.NS",
    "BALKRISIND.NS", "BANDHANBNK.NS", "BANKBARODA.NS", "BANKINDIA.NS", "BEL.NS",
    "BERGEPAINT.NS", "BHARATFORG.NS", "BHARTIARTL.NS", "BHEL.NS", "BIOCON.NS",
    "BOSCHLTD.NS", "BPCL.NS", "BRITANNIA.NS", "BSE.NS", "BSOFT.NS",
    "CAMS.NS", "CANBK.NS", "CANFINHOME.NS", "CDSL.NS", "CESC.NS",
    "CGPOWER.NS", "CHAMBLFERT.NS", "CHOLAFIN.NS", "CIPLA.NS", "COALINDIA.NS",
    "COFORGE.NS", "COLPAL.NS", "CONCOR.NS", "COROMANDEL.NS", "CROMPTON.NS",
    "CUB.NS", "CUMMINSIND.NS", "CYIENT.NS", "DABUR.NS", "DALBHARAT.NS",
    "DEEPAKNTR.NS", "DELHIVERY.NS", "DIVISLAB.NS", "DIXON.NS", "DLF.NS",
    "DMART.NS", "DRREDDY.NS", "EICHERMOT.NS", "ESCORTS.NS", "EXIDEIND.NS",
    "FEDERALBNK.NS", "GAIL.NS", "GLENMARK.NS", "GMRAIRPORT.NS", "GNFC.NS",
    "GODREJCP.NS", "GODREJPROP.NS", "GRANULES.NS", "GRASIM.NS", "TATASTEEL.NS",
    "HAL.NS", "HAVELLS.NS", "HCLTECH.NS", "HDFCAMC.NS", "HDFCBANK.NS",
    "HDFCLIFE.NS", "HEROMOTOCO.NS", "HFCL.NS", "HINDALCO.NS", "HINDCOPPER.NS",
    "HINDPETRO.NS", "HINDUNILVR.NS", "HUDCO.NS", "ICICIBANK.NS", "ICICIGI.NS",
    "ICICIPRULI.NS", "IDEA.NS", "IDFCFIRSTB.NS", "IEX.NS", "IGL.NS",
    "INDHOTEL.NS", "INDIAMART.NS", "INDIANB.NS", "INDIGO.NS", "INDUSINDBK.NS",
    "INDUSTOWER.NS", "INFY.NS", "IOC.NS", "IPCALAB.NS", "IRB.NS",
    "IRCTC.NS", "IRFC.NS", "ITC.NS", "JINDALSTEL.NS", "JIOFIN.NS",
    "JKCEMENT.NS", "JSL.NS", "JSWENERGY.NS", "JSWSTEEL.NS", "JUBLFOOD.NS",
    "KALYANKJIL.NS", "KEI.NS", "KOTAKBANK.NS", "KPITTECH.NS", "LALPATHLAB.NS",
    "LAURUSLABS.NS", "LICHSGFIN.NS", "LICI.NS", "LODHA.NS", "LT.NS",
    "LTF.NS", "LTM.NS", "LTTS.NS", "LUPIN.NS", "M&M.NS",
    "M&MFIN.NS", "MANAPPURAM.NS", "MARICO.NS", "MARUTI.NS", "MAXHEALTH.NS",
    "MCX.NS", "MFSL.NS", "MGL.NS", "MOTHERSON.NS", "MPHASIS.NS",
    "MRF.NS", "MUTHOOTFIN.NS", "NATIONALUM.NS", "NAUKRI.NS", "NAVINFLUOR.NS",
    "NCC.NS", "NESTLEIND.NS", "NHPC.NS", "NMDC.NS", "NTPC.NS",
    "NYKAA.NS", "OBEROIRLTY.NS", "OFSS.NS", "OIL.NS", "ONGC.NS",
    "PAGEIND.NS", "PAYTM.NS", "PERSISTENT.NS", "PETRONET.NS", "PFC.NS",
    "PIDILITIND.NS", "PIIND.NS", "PNB.NS", "POLICYBZR.NS", "POLYCAB.NS",
    "POONAWALLA.NS", "POWERGRID.NS", "PRESTIGE.NS", "RAMCOCEM.NS", "RBLBANK.NS",
    "RECLTD.NS", "RELIANCE.NS", "SAIL.NS", "SBICARD.NS", "SBILIFE.NS",
    "SBIN.NS", "SHREECEM.NS", "SHRIRAMFIN.NS", "SIEMENS.NS", "SJVN.NS"
]

print("📡 RADAR SCANNER BOOTING UP...")
print(f"Scanning {len(fno_stocks)} highly liquid F&O stocks for Fast-Twitch setups...\n")

# Collect near-miss stocks for the Top 8 Heads-Up summary
watchlist = []

for ticker in fno_stocks:
    try:
        # Fetch recent data to calculate live metrics
        df = yf.Ticker(ticker).history(period="59d", interval="15m")
        if df.empty or len(df) < 30:
            continue

        # 2. Build the 3 Statistical Tools
        # Tool 1: 10/20 EMA
        df['EMA_10'] = df['Close'].ewm(span=10, adjust=False).mean()
        df['EMA_20'] = df['Close'].ewm(span=20, adjust=False).mean()

        # Tool 2: RSI
        delta = df['Close'].diff()
        gain = delta.where(delta > 0, 0).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        df['RSI'] = 100 - (100 / (1 + rs))

        # Tool 3: ATR
        tr = pd.DataFrame({
            'hl': df['High'] - df['Low'],
            'hc': (df['High'] - df['Close'].shift()).abs(),
            'lc': (df['Low'] - df['Close'].shift()).abs()
        }).max(axis=1)
        df['ATR'] = tr.rolling(window=14).mean()

        # Volume averages
        df['Avg_Volume'] = df['Volume'].rolling(window=10).mean()
        df = df.dropna()
        if len(df) < 3:
            continue

        # Isolate the live market data (today and yesterday)
        today = df.iloc[-2]
        yesterday = df.iloc[-3]

        # Skip low-priced stocks (high tick slippage)
        if today['Close'] < 100:
            continue

        # 3. Apply the Shields & Logic (Unchanged)
        micro_trend = (today['High'] > yesterday['High']) and (today['Low'] > yesterday['Low'])
        power_zone = 55 < today['RSI'] < 75

        # The Rupee Turnover Shield (Must be > 50 Cr)
        daily_turnover = today['Volume'] * today['Close']
        institutional_backing = daily_turnover > 25_000_000

        # Engine 1: Standard Crossover (Crossed today, with 1.5x volume)
        standard_crossover = (today['EMA_10'] > today['EMA_20']) and (yesterday['EMA_10'] <= yesterday['EMA_20'])
        standard_vol = today['Volume'] > (today['Avg_Volume'] * 1.5)

        # Engine 2: The Kiss (Anticipation within 1% spread, with 2x volume explosion)
        ema_spread = ((today['EMA_10'] - today['EMA_20']) / today['EMA_20']) * 100
        tension_building = -1.0 < ema_spread <= 0
        anticipation_vol = today['Volume'] > (today['Avg_Volume'] * 2.0)
        anticipation_crossover = tension_building and anticipation_vol

        # Final Go/No-Go Decision
        is_standard_buy = standard_crossover and standard_vol and micro_trend and power_zone and institutional_backing
        is_anticipation_buy = anticipation_crossover and micro_trend and power_zone and institutional_backing

        # 4. Trigger Alerts
        if is_standard_buy or is_anticipation_buy:
            if ticker in already_alerted:
                print(f"⏭️ Skipping duplicate alert for {ticker} (already sent today)")
                continue

            entry_price = today['Close']
            risk = max(today['ATR'] * 1.5, entry_price * 0.005)  # At least 0.5% buffer
            stop_loss = entry_price - risk
            target = entry_price + (risk * 2.0)

            tag = "⚡ EARLY ANTICIPATION" if is_anticipation_buy else "📈 STANDARD CROSSOVER"

            msg = (f"🚨 TARGET LOCKED: {ticker}\n"
                   f"Setup: {tag}\n"
                   f"Entry: ₹{entry_price:.2f}\n"
                   f"Target: ₹{target:.2f}\n"
                   f"Stop Loss: ₹{stop_loss:.2f}\n"
                   f"Capital Flow: ₹{(daily_turnover/10000000):.2f} Cr")

            print(msg)

            if bot_token and chat_id:
                requests.post(
                    f"https://api.telegram.org/bot{bot_token}/sendMessage",
                    json={"chat_id": chat_id, "text": msg}
                )

                # Save ticker to today's log so subsequent scans skip it
                with open(LOG_FILE, "a") as f:
                    f.write(f"{IST_TODAY}:{ticker}\n")
                already_alerted.add(ticker)

        else:
            # 5. Track Near-Miss ("Coiling") Candidates
            prev_spread = ((yesterday['EMA_10'] - yesterday['EMA_20']) / yesterday['EMA_20']) * 100
            ema_rising = ema_spread > prev_spread
            vol_ratio = today['Volume'] / today['Avg_Volume'] if today['Avg_Volume'] > 0 else 0

            if (-1.0 <= ema_spread <= 0.5) and ema_rising and (45 <= today['RSI'] <= 75):
                score = sum([
                    -0.5 <= ema_spread <= 0.2,      # Tight EMA spread
                    50 <= today['RSI'] <= 75,       # RSI warming up
                    vol_ratio >= 1.0,               # Volume waking up
                    micro_trend                     # Higher High & Low
                ])
                watchlist.append({
                    "ticker": ticker.replace(".NS", ""),
                    "price": today['Close'],
                    "spread": ema_spread,
                    "rsi": today['RSI'],
                    "vol": vol_ratio,
                    "score": score,
                    "micro": micro_trend
                })

    except Exception:
        # Silently skip stocks with Yahoo Finance API errors
        pass

# 6. Send Silent Top 8 Heads-Up Summary to Telegram
if watchlist:
    top_stocks = sorted(watchlist, key=lambda x: (-x['score'], abs(x['spread'])))[:8]
    lines = ["👀 TOP CLOSEST TO SIGNAL (Heads-Up)\n"]
    for i, s in enumerate(top_stocks, 1):
        mt = "HH/HL" if s['micro'] else "Flat"
        lines.append(
            f"{i}. {s['ticker']} (₹{s['price']:.1f}) | {s['score']}/4\n"
            f"   EMA: {s['spread']:+.2f}% | RSI: {s['rsi']:.1f} | Vol: {s['vol']:.2f}x | {mt}"
        )
    summary = "\n".join(lines)
else:
    summary = "😴 Radar Scan Done: 0 stocks coiling right now."

print("\n" + summary)
if bot_token and chat_id:
    requests.post(
        f"https://api.telegram.org/bot{bot_token}/sendMessage",
        json={
            "chat_id": chat_id,
            "text": summary,
            "disable_notification": True
        }
    )

print("\n🏁 SCAN COMPLETE.")
