import requests
import time
import pytz
from datetime import datetime, timedelta
import random
import statistics

# ---------------- CONFIG ----------------
SYMBOL = "XAUUSD"
LOT_SIZE = 0.01
SL_AMOUNT = 2.5   # $ per trade
TP_AMOUNT = 8.5   # $ per trade
CHECK_EVERY_SEC = 60

# Sessions PKT
LONDON_START = 13.5
LONDON_END   = 17.5
NY_START     = 18.0
NY_END       = 23.0

# Telegram
BOT_TOKEN = "7293309091:AAH1Ln3XDtKKnvqUo4JMwYUmWJWNEaUiKcI"
CHAT_ID = "8410854765"

# Alerts per day
MAX_ALERTS_PER_DAY = 2

# Twelve Data API
API_KEY = "5be1b12e0de6475a850cc5caeea9ac72"

# ---------------- UTILS ----------------
def now_pkt():
    return datetime.now(pytz.timezone("Asia/Karachi"))

def send_telegram(msg):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {"chat_id": CHAT_ID, "text": msg}
    try:
        requests.post(url, data=payload, timeout=10)
    except Exception as e:
        print("Telegram send error:", e)

def in_session():
    t = now_pkt().hour + now_pkt().minute/60.0
    # Avoid first 45 min of London open
    if LONDON_START <= t < (LONDON_START + 0.75):
        return False
    return (LONDON_START <= t < LONDON_END) or (NY_START <= t < NY_END)

def get_live_price():
    try:
        url = f"https://api.twelvedata.com/price?symbol=XAU/USD&apikey={API_KEY}"
        r = requests.get(url, timeout=10).json()
        return float(r["price"])
    except Exception as e:
        print("Price fetch error:", e)
        return None

# ---------------- PRICE ACTION TOOLS ----------------
def round_levels(price):
    p = round(price)
    return (p - p % 50, p - p % 50 + 50)

def atr_filter(prices, period=14):
    if len(prices) < period + 1:
        return False
    ranges = [abs(prices[i] - prices[i-1]) for i in range(-period, 0)]
    atr = statistics.mean(ranges)
    return atr > 1.5  # Only trade if volatility > $1.5

def detect_liquidity_sweep(candles):
    if len(candles) < 3:
        return None
    prev_low = candles[-3]["low"]
    prev_high = candles[-3]["high"]
    wick = candles[-1]
    if wick["low"] < prev_low and wick["close"] > wick["open"]:
        return "BUY"
    if wick["high"] > prev_high and wick["close"] < wick["open"]:
        return "SELL"
    return None

def detect_fvg(candles):
    if len(candles) < 3:
        return None
    c1, c2, c3 = candles[-3], candles[-2], candles[-1]
    if c1["high"] < c2["low"] and c3["low"] > c2["high"]:
        return True
    return False

def detect_order_block(candles):
    if len(candles) < 2:
        return None
    last = candles[-2]
    if last["close"] < last["open"]:
        return (last["open"], last["high"])  # bearish OB
    else:
        return (last["low"], last["open"])  # bullish OB

# ---------------- MAIN LOOP ----------------
def main():
    send_telegram(f"🚀 {SYMBOL} 15M Smart Money Bot Started (PKT)")

    alerts_today = 0
    prices_buffer = []
    candles_buffer = []  # [{open,high,low,close}]

    while True:
        try:
            now = now_pkt()

            if not in_session() or alerts_today >= MAX_ALERTS_PER_DAY:
                time.sleep(CHECK_EVERY_SEC)
                continue

            price = get_live_price()
            if not price:
                time.sleep(CHECK_EVERY_SEC)
                continue

            prices_buffer.append(price)
            if len(prices_buffer) > 100:
                prices_buffer.pop(0)

            # Fake candle generator (replace with real OHLC fetch if available)
            candle = {"open": price - random.uniform(0.5, 1.5),
                      "close": price,
                      "high": price + random.uniform(0.2, 1.0),
                      "low": price - random.uniform(0.2, 1.0)}
            candles_buffer.append(candle)
            if len(candles_buffer) > 100:
                candles_buffer.pop(0)

            # Filters
            if not atr_filter(prices_buffer):
                time.sleep(CHECK_EVERY_SEC)
                continue

            sweep_signal = detect_liquidity_sweep(candles_buffer)
            fvg_zone = detect_fvg(candles_buffer)
            ob_zone = detect_order_block(candles_buffer)

            if not sweep_signal:
                time.sleep(CHECK_EVERY_SEC)
                continue

            # Direction confirmed
            direction = sweep_signal

            # SL / TP fixed for clean risk management
            if direction == "BUY":
                sl_price = price - SL_AMOUNT
                tp_price = price + TP_AMOUNT
            else:
                sl_price = price + SL_AMOUNT
                tp_price = price - TP_AMOUNT

            session_name = "London" if (LONDON_START <= now.hour + now.minute/60.0 < LONDON_END) else "New York"

            # Round levels
            round_zone = round_levels(price)

            msg = (
                f"🔥 {SYMBOL} 15M Smart Setup\n\n"
                f"Signal: {direction}\n"
                f"Entry Price: {price:.3f}\n"
                f"Stop Loss: {sl_price:.3f}\n"
                f"Take Profit: {tp_price:.3f}\n"
                f"Session: {session_name}\n"
                f"Round Level Zone: {round_zone}\n"
                f"FVG near: {fvg_zone}\n"
                f"Order Block: {ob_zone}\n"
                f"Time: {now.strftime('%H:%M:%S %d-%m-%Y')}"
            )

            print(f"[{now}] Alert -> {direction} @ {price:.3f}")
            send_telegram(msg)

            alerts_today += 1
            time.sleep(CHECK_EVERY_SEC)

        except Exception as e:
            print("Error:", e)
            time.sleep(CHECK_EVERY_SEC)

if __name__ == "__main__":
    main()
