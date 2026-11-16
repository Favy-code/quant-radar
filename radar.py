import yfinance as yf
import pandas as pd
import requests
import os

# 1. The F&O Universe (Paste the rest of the 185 tickers here)
fno_stocks = [
    "RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "ICICIBANK.NS", 
    "TATAMOTORS.NS", "SBIN.NS", "BHARTIARTL.NS", "ITC.NS", "LT.NS"
]

print("📡 RADAR SCANNER BOOTING UP...")
print(f"Scanning {len(fno_stocks)} highly liquid F&O stocks for Fast-Twitch setups...\n")

for ticker in fno_stocks:
    try:
        # Fetch recent data to calculate live metrics
        df = yf.Ticker(ticker).history(period="3mo", interval="1d")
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

        # Isolate the live market data (today and yesterday)
        today = df.iloc[-1]
        yesterday = df.iloc[-2]

        # 3. Apply the Shields & Logic
        micro_trend = (today['High'] > yesterday['High']) and (today['Low'] > yesterday['Low'])
        power_zone = 55 < today['RSI'] < 75
        
        # The Rupee Turnover Shield (Must be > 50 Cr)
        daily_turnover = today['Volume'] * today['Close']
        institutional_backing = daily_turnover > 500000000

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
            entry_price = today['Close']
            stop_loss = entry_price - (today['ATR'] * 1.5)
            target = entry_price + (today['ATR'] * 3.0)
            
            tag = "⚡ EARLY ANTICIPATION" if is_anticipation_buy else "📈 STANDARD CROSSOVER"
            
            # Format the exact message for your phone
            msg = (f"🚨 TARGET LOCKED: {ticker}\n"
                   f"Setup: {tag}\n"
                   f"Entry: ₹{entry_price:.2f}\n"
                   f"Target: ₹{target:.2f}\n"
                   f"Stop Loss: ₹{stop_loss:.2f}\n"
                   f"Capital Flow: ₹{(daily_turnover/10000000):.2f} Cr")
            
            print(msg) # Keep this so you can still see it on your laptop
            
            # 🚀 FIRE TO TELEGRAM
            # We use os.environ so GitHub can inject your passwords secretly later
            bot_token = os.environ.get("9015585780:AAGfWz_ecRHsvlVt3OwGd_5yowJRtpCaW3s")
            chat_id = os.environ.get("7289077385")
            
            if bot_token and chat_id:
                url = f"https://api.telegram.org/bot{bot_token}/sendMessage?chat_id={chat_id}&text={msg}"
                requests.get(url)

    except Exception as e:
        # Silently skip stocks with Yahoo Finance API errors
        pass

print("🏁 SCAN COMPLETE.")