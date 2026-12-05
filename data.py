
import os
import sys
import requests
import pandas as pd
import numpy as np

API_KEY = (os.environ.get("TWELVEDATA_API_KEY") or "").strip()
BOT_TOKEN = (os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
CHAT_ID = (os.environ.get("TELEGRAM_CHAT_ID") or "").strip()

SYMBOL = "XAU/USD"
INTERVAL = "4h"
TIMEZONE = "America/New_York"


def send_telegram(message: str):
    if not BOT_TOKEN or not CHAT_ID:
        print("Missing Telegram credentials.")
        sys.exit(1)
    base_tg = "https://" + "api.telegram.org"
    url = f"{base_tg}/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": message,
        "parse_mode": "HTML"
    }
    resp = requests.post(url, json=payload, timeout=15)
    resp.raise_for_status()


def fetch_and_prepare_candles() -> pd.DataFrame:
    base_td = "https://" + "https://twelvedata.com"
    url = f"{base_td}/time_series"
    params = {
        "symbol": SYMBOL,
        "interval": INTERVAL,
        "timezone": TIMEZONE,
        "outputsize": 500,
        "apikey": API_KEY
    }
    resp = requests.get(url, params=params, timeout=20).json()
    if "values" not in resp:
        raise RuntimeError(f"Twelve Data API Error: {resp}")

    df = pd.DataFrame(resp["values"])
    df["datetime"] = pd.to_datetime(df["datetime"])
    df = df.sort_values("datetime").reset_index(drop=True)

    for col in ["open", "high", "low", "close"]:
        df[col] = df[col].astype(float)

    # Drop unclosed bar (17:00 NY anchor)
    now_ny = pd.Timestamp.now(tz="America/New_York").tz_localize(None)
    shifted_now = now_ny + pd.Timedelta(hours=7)
    current_bar_open = (shifted_now.floor("4h")) - pd.Timedelta(hours=7)
    df = df[df["datetime"] < current_bar_open].reset_index(drop=True)

    # Wilder's ATR(14)
    prev_close = df["close"].shift(1)
    tr1 = df["high"] - df["low"]
    tr2 = (df["high"] - prev_close).abs()
    tr3 = (df["low"] - prev_close).abs()
    df["tr"] = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    df["atr14"] = df["tr"].ewm(alpha=1.0 / 14.0, adjust=False).mean()

    # Zero-Lookahead Pivots (5, 5)
    df["swing_high"] = np.nan
    df["swing_low"] = np.nan
    highs = df["high"].values
    lows = df["low"].values

    for i in range(10, len(df)):
        p = i - 5
        wh = highs[p - 5 : p + 6]
        wl = lows[p - 5 : p + 6]
        if highs[p] == np.max(wh) and np.sum(wh == highs[p]) == 1:
            df.at[i, "swing_high"] = highs[p]
        if lows[p] == np.min(wl) and np.sum(wl == lows[p]) == 1:
            df.at[i, "swing_low"] = lows[p]

    return df
