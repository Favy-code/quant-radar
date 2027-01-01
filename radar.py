import csv
import os
import time
from datetime import datetime, time as dt_time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import requests
import yfinance as yf

IST = ZoneInfo("Asia/Kolkata")
NO_TRADE_START = dt_time(9, 15)
NO_TRADE_END = dt_time(9, 30)
PAPER_LOG_START = dt_time(10, 0)
PAPER_LOG_END = dt_time(15, 10)   # no paper entries too close to the 15:15 square-off
BAR_LENGTH = timedelta(minutes=5)
MAX_BAR_AGE = timedelta(minutes=15)  # ignore signals from stale data
MARKET_CLOSE = dt_time(15, 30)

bot_token = os.environ.get("TELEGRAM_BOT_TOKEN")
chat_id = os.environ.get("TELEGRAM_CHAT_ID")

ALERT_LOG_FILE = Path("alerted_today.txt")
TRADES_CSV_FILE = Path("trades_log.csv")
WATCHLIST_MSG_FILE = Path("watchlist_msg_id.txt")

CSV_FIELDS = [
    "timestamp_ist",
    "bar_ts",
    "ticker",
    "setup",
    "entry",
    "target",
    "stop_loss",
    "turnover_cr",
    "rsi",
    "vol_ratio",
]

# F&O Universe (185 liquid NSE tickers)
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
    "SBIN.NS", "SHREECEM.NS", "SHRIRAMFIN.NS", "SIEMENS.NS", "SJVN.NS",
]


def send_telegram(text: str, silent: bool = False):
    if bot_token and chat_id:
        try:
            resp = requests.post(
                f"https://api.telegram.org/bot{bot_token}/sendMessage",
                json={
                    "chat_id": chat_id,
                    "text": text,
                    "disable_notification": silent,
                },
                timeout=10,
            )
            if not resp.ok:
                print(f"[WARN] Telegram rejected message: HTTP {resp.status_code}", flush=True)
        except Exception as exc:
            print(f"[WARN] Telegram send failed: {type(exc).__name__}", flush=True)


def append_csv(row: dict):
    file_exists = TRADES_CSV_FILE.exists()
    with open(TRADES_CSV_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        if not file_exists:
            writer.writeheader()
        writer.writerow(row)


def load_already_alerted(today_str: str) -> set:
    alerted = set()
    if ALERT_LOG_FILE.exists():
        with open(ALERT_LOG_FILE, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split(":", 1)
                if len(parts) == 2 and parts[0] == today_str:
                    alerted.add(parts[1])
    return alerted


def update_live_watchlist(summary_text: str, today_str: str):
    """Creates one heads-up message per day and edits it in place on subsequent scans."""
    if not (bot_token and chat_id):
        return

    saved_msg_id = None
    if WATCHLIST_MSG_FILE.exists():
        parts = WATCHLIST_MSG_FILE.read_text(encoding="utf-8").strip().split(":", 1)
        if len(parts) == 2 and parts[0] == today_str:
            saved_msg_id = int(parts[1])

    if saved_msg_id:
        try:
            resp = requests.post(
                f"https://api.telegram.org/bot{bot_token}/editMessageText",
                json={
                    "chat_id": chat_id,
                    "message_id": saved_msg_id,
                    "text": summary_text,
                },
                timeout=10,
            ).json()
            if resp.get("ok") or "message is not modified" in resp.get("description", ""):
                return
        except Exception as exc:
            print(f"[WARN] Watchlist edit failed: {type(exc).__name__}", flush=True)

    try:
        resp = requests.post(
            f"https://api.telegram.org/bot{bot_token}/sendMessage",
            json={
                "chat_id": chat_id,
                "text": summary_text,
                "disable_notification": True,
            },
            timeout=10,
        ).json()
        if resp.get("ok"):
            new_id = resp["result"]["message_id"]
            WATCHLIST_MSG_FILE.write_text(f"{today_str}:{new_id}", encoding="utf-8")
    except Exception as exc:
        print(f"[WARN] Watchlist send failed: {type(exc).__name__}", flush=True)


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["EMA_10"] = df["Close"].ewm(span=10, adjust=False).mean()
    df["EMA_20"] = df["Close"].ewm(span=20, adjust=False).mean()

    delta = df["Close"].diff()
    gain = delta.where(delta > 0, 0).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df["RSI"] = 100 - (100 / (1 + rs))

    tr = pd.DataFrame({
        "hl": df["High"] - df["Low"],
        "hc": (df["High"] - df["Close"].shift()).abs(),
        "lc": (df["Low"] - df["Close"].shift()).abs(),
    }).max(axis=1)
    df["ATR"] = tr.rolling(window=14).mean()
    df["Avg_Volume"] = df["Volume"].rolling(window=10).mean()
    return df.dropna()


def completed_bars(df: pd.DataFrame, now_ist: datetime) -> pd.DataFrame:
    """Return only candles that have fully closed, indexed in IST."""
    if df.index.tz is None:
        df = df.tz_localize(IST)
    else:
        df = df.tz_convert(IST)
    return df[df.index + BAR_LENGTH <= now_ist]


def run_scan_cycle(now_ist: datetime, already_alerted: set, send_heads_up: bool = True):
    today_str = now_ist.strftime("%Y-%m-%d")
    watchlist = []
    fresh_count = 0

    print(f"[{now_ist.strftime('%H:%M:%S IST')}] Batch-scanning {len(fno_stocks)} F&O tickers (5m bars)...", flush=True)
    data = yf.download(
        tickers=fno_stocks,
        period="5d",
        interval="5m",
        group_by="ticker",
        threads=True,
        progress=False,
    )

    for ticker in fno_stocks:
        try:
            df = data[ticker] if ticker in data.columns.get_level_values(0) else pd.DataFrame()
            df = df.dropna(how="all")
            if df.empty:
                continue

            df = completed_bars(df, now_ist)
            if len(df) < 30:
                continue

            df = compute_indicators(df)
            if len(df) < 2:
                continue

            # Latest fully closed candle and the one before it
            today = df.iloc[-1]
            yesterday = df.iloc[-2]

            bar_dt = today.name
            bar_close = bar_dt + BAR_LENGTH
            if bar_close.date() != now_ist.date() or now_ist - bar_close > MAX_BAR_AGE:
                continue
            fresh_count += 1

            if today["Close"] < 100 or pd.isna(today["Avg_Volume"]) or today["Avg_Volume"] <= 0:
                continue

            micro_trend = (today["High"] > yesterday["High"]) and (today["Low"] > yesterday["Low"])
            power_zone = 55 < today["RSI"] < 75
            turnover = today["Volume"] * today["Close"]
            institutional_backing = turnover > 25_000_000

            standard_crossover = (today["EMA_10"] > today["EMA_20"]) and (yesterday["EMA_10"] <= yesterday["EMA_20"])
            standard_vol = today["Volume"] > (today["Avg_Volume"] * 1.5)

            ema_spread = ((today["EMA_10"] - today["EMA_20"]) / today["EMA_20"]) * 100
            tension_building = -1.0 < ema_spread <= 0
            anticipation_vol = today["Volume"] > (today["Avg_Volume"] * 2.0)
            anticipation_crossover = tension_building and anticipation_vol

            is_standard_buy = standard_crossover and standard_vol and micro_trend and power_zone and institutional_backing
            is_anticipation_buy = anticipation_crossover and micro_trend and power_zone and institutional_backing

            vol_ratio = today["Volume"] / today["Avg_Volume"]

            if is_standard_buy or is_anticipation_buy:
                entry_price = float(today["Close"])
                risk = max(float(today["ATR"]) * 1.5, entry_price * 0.005)
                stop_loss = entry_price - risk
                target = entry_price + (risk * 2.0)
                setup_label = "EARLY_ANTICIPATION" if is_anticipation_buy else "STANDARD_CROSSOVER"
                alert_key = f"{ticker}:{setup_label}"
                # A bare ticker is the old file format: treat it as already alerted
                if alert_key in already_alerted or ticker in already_alerted:
                    continue

                tag = "⚡ EARLY ANTICIPATION" if is_anticipation_buy else "📈 STANDARD CROSSOVER"

                msg = (
                    f"🚨 TARGET LOCKED: {ticker}\n"
                    f"Setup: {tag}\n"
                    f"Entry: ₹{entry_price:.2f}\n"
                    f"Target: ₹{target:.2f}\n"
                    f"Stop Loss: ₹{stop_loss:.2f}\n"
                    f"Capital Flow: ₹{(turnover / 10_000_000):.2f} Cr"
                )
                print(msg, flush=True)
                send_telegram(msg, silent=False)

                with open(ALERT_LOG_FILE, "a", encoding="utf-8") as f:
                    f.write(f"{today_str}:{alert_key}\n")
                already_alerted.add(alert_key)

                # Log only post-10:00 AM IST standard crossovers for paper-trade evaluation
                if is_standard_buy and PAPER_LOG_START <= bar_close.time() <= PAPER_LOG_END:
                    append_csv({
                        "timestamp_ist": now_ist.isoformat(),
                        "bar_ts": str(bar_dt),
                        "ticker": ticker,
                        "setup": setup_label,
                        "entry": round(entry_price, 2),
                        "target": round(target, 2),
                        "stop_loss": round(stop_loss, 2),
                        "turnover_cr": round(turnover / 10_000_000, 2),
                        "rsi": round(float(today["RSI"]), 2),
                        "vol_ratio": round(float(vol_ratio), 2),
                    })
            else:
                prev_spread = ((yesterday["EMA_10"] - yesterday["EMA_20"]) / yesterday["EMA_20"]) * 100
                ema_rising = ema_spread > prev_spread
                if (-1.0 <= ema_spread <= 0.5) and ema_rising and (45 <= today["RSI"] <= 75):
                    score = sum([
                        -0.5 <= ema_spread <= 0.2,
                        50 <= today["RSI"] <= 75,
                        vol_ratio >= 1.0,
                        micro_trend,
                    ])
                    watchlist.append({
                        "ticker": ticker.replace(".NS", ""),
                        "price": float(today["Close"]),
                        "spread": float(ema_spread),
                        "rsi": float(today["RSI"]),
                        "vol": float(vol_ratio),
                        "score": score,
                        "micro": micro_trend,
                    })
        except Exception as exc:
            print(f"[WARN] {ticker}: {exc}", flush=True)

    print(f"Fresh candles for {fresh_count}/{len(fno_stocks)} tickers", flush=True)

    if send_heads_up:
        if watchlist:
            top_stocks = sorted(watchlist, key=lambda x: (-x["score"], abs(x["spread"])))[:8]
            lines = [f"👀 TOP CLOSEST TO SIGNAL ({now_ist.strftime('%H:%M IST')})\n"]
            for i, s in enumerate(top_stocks, 1):
                mt = "HH/HL" if s["micro"] else "Flat"
                lines.append(
                    f"{i}. {s['ticker']} (₹{s['price']:.1f}) | {s['score']}/4\n"
                    f"   EMA: {s['spread']:+.2f}% | RSI: {s['rsi']:.1f} | Vol: {s['vol']:.2f}x | {mt}"
                )
            summary = "\n".join(lines)
        else:
            summary = f"😴 Radar Scan ({now_ist.strftime('%H:%M IST')}): 0 stocks coiling right now."

        print("\n" + summary, flush=True)
        update_live_watchlist(summary, today_str)


def run_loop(max_minutes: int = 185):
    start_ts = time.time()
    deadline_ts = start_ts + (max_minutes * 60)
    now_ist = datetime.now(IST)
    today_str = now_ist.strftime("%Y-%m-%d")

    print(f"🚀 Quant Radar started at {now_ist.strftime('%Y-%m-%d %H:%M:%S IST')} (max {max_minutes}m)", flush=True)
    already_alerted = load_already_alerted(today_str)
    last_scanned_slot = None
    initial_scan_done = False

    while time.time() < deadline_ts:
        now_ist = datetime.now(IST)
        current_t = now_ist.time()

        if current_t >= MARKET_CLOSE:
            print(f"🔔 Market closed ({now_ist.strftime('%H:%M:%S IST')}). Ending session loop.", flush=True)
            break

        if NO_TRADE_START <= current_t < NO_TRADE_END:
            print(f"⏳ Opening volatility filter ({now_ist.strftime('%H:%M:%S IST')}). Waiting until 09:30 IST...", flush=True)
            time.sleep(15)
            continue

        if current_t < NO_TRADE_START:
            print(f"⏳ Pre-market ({now_ist.strftime('%H:%M:%S IST')}). Waiting for 09:15 IST...", flush=True)
            time.sleep(20)
            continue

        slot_key = now_ist.strftime("%Y-%m-%d %H:%M")
        is_5m_boundary = (now_ist.minute % 5 == 0) and (now_ist.second >= 3)

        if (not initial_scan_done) or (is_5m_boundary and slot_key != last_scanned_slot):
            try:
                run_scan_cycle(now_ist, already_alerted, send_heads_up=True)
            except Exception as exc:
                print(f"[WARN] Scan failed, retrying next candle: {exc}", flush=True)
            last_scanned_slot = slot_key
            initial_scan_done = True

        time.sleep(2)


if __name__ == "__main__":
    max_mins = int(os.environ.get("MAX_RUN_MINUTES", "185"))
    run_loop(max_minutes=max_mins)