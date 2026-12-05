import os
import sys
import numpy as np
from data import send_telegram, fetch_and_prepare_candles

TEST_MODE = os.environ.get("TEST_MODE", "false").lower() == "true"
RISK_USD = 200.0


def run_strategy(df):
    res = sup = level = None
    dir_state = pos_dir = 0
    entry = sl = be_trig = tp = None
    be_moved = False
    lots = 0.0
    last_events = []
    last_idx = len(df) - 1

    for i in range(15, len(df)):
        events = []
        r = df.iloc[i]
        prev = df.iloc[i - 1]
        atr = r["atr14"]

        if not np.isnan(r["swing_high"]):
            res = r["swing_high"]
        if not np.isnan(r["swing_low"]):
            sup = r["swing_low"]

        # Manage open trade
        if pos_dir == 1:
            if r["low"] <= sl:
                tag = "Break-Even SL" if be_moved else "Stop-Loss"
                events.append(f"🔴 <b>POSITION CLOSED (LONG - {tag})</b>\n• <b>Level:</b> {sl:.2f}\n• <b>Bar (NY):</b> {r['datetime']}")
                pos_dir = 0; be_moved = False
            elif r["high"] >= tp:
                events.append(f"🟢 <b>POSITION CLOSED (LONG - 6R TP)</b>\n• <b>Level:</b> {tp:.2f}\n• <b>Bar (NY):</b> {r['datetime']}")
                pos_dir = 0; be_moved = False
            elif not be_moved and r["high"] >= be_trig:
                sl = entry; be_moved = True
                events.append(f"🟡 <b>MOVE SL TO BREAK-EVEN (LONG 4R)</b>\n• <b>Lots:</b> {lots:.2f}\n• <b>New SL:</b> {sl:.2f}\n• <b>TP:</b> {tp:.2f}")

        elif pos_dir == -1:
            if r["high"] >= sl:
                tag = "Break-Even SL" if be_moved else "Stop-Loss"
                events.append(f"🔴 <b>POSITION CLOSED (SHORT - {tag})</b>\n• <b>Level:</b> {sl:.2f}\n• <b>Bar (NY):</b> {r['datetime']}")
                pos_dir = 0; be_moved = False
            elif r["low"] <= tp:
                events.append(f"🟢 <b>POSITION CLOSED (SHORT - 6R TP)</b>\n• <b>Level:</b> {tp:.2f}\n• <b>Bar (NY):</b> {r['datetime']}")
                pos_dir = 0; be_moved = False
            elif not be_moved and r["low"] <= be_trig:
                sl = entry; be_moved = True
                events.append(f"🟡 <b>MOVE SL TO BREAK-EVEN (SHORT 4R)</b>\n• <b>Lots:</b> {lots:.2f}\n• <b>New SL:</b> {sl:.2f}\n• <b>TP:</b> {tp:.2f}")

        # Concurrency purge
        if pos_dir != 0 and dir_state != 0:
            dir_state = 0; level = None

        # Pre-entry invalidation
        if pos_dir == 0 and dir_state == 1 and level is not None and r["close"] < level - 3.0 * atr:
            dir_state = 0; level = None
        elif pos_dir == 0 and dir_state == -1 and level is not None and r["close"] > level + 3.0 * atr:
            dir_state = 0; level = None

        # Retest entry
        entered = False
        if pos_dir == 0 and dir_state == 1 and level is not None and r["low"] <= level and r["close"] > level:
            sd = 2.0 * atr
            lots = round((RISK_USD / sd) / 100.0, 2)
            pos_dir = 1; entry = level; sl = level - sd; be_trig = level + 4.0 * sd; tp = level + 6.0 * sd
            be_moved = False; dir_state = 0; level = None; entered = True
            events.append(f"🚀 <b>NEW BUY SIGNAL (XAUUSD H4)</b>\n• <b>Action:</b> BUY at Next Open\n• <b>cTrader Lots:</b> {lots:.2f}\n• <b>Entry/BE Ref:</b> {entry:.2f}\n• <b>Stop-Loss:</b> {sl:.2f}\n• <b>4R BE Trigger:</b> {be_trig:.2f}\n• <b>Take-Profit (6R):</b> {tp:.2f}\n• <b>Bar (NY):</b> {r['datetime']}")

        elif pos_dir == 0 and dir_state == -1 and level is not None and r["high"] >= level and r["close"] < level:
            sd = 2.0 * atr
            lots = round((RISK_USD / sd) / 100.0, 2)
            pos_dir = -1; entry = level; sl = level + sd; be_trig = level - 4.0 * sd; tp = level - 6.0 * sd
            be_moved = False; dir_state = 0; level = None; entered = True
            events.append(f"🔻 <b>NEW SELL SIGNAL (XAUUSD H4)</b>\n• <b>Action:</b> SELL at Next Open\n• <b>cTrader Lots:</b> {lots:.2f}\n• <b>Entry/BE Ref:</b> {entry:.2f}\n• <b>Stop-Loss:</b> {sl:.2f}\n• <b>4R BE Trigger:</b> {be_trig:.2f}\n• <b>Take-Profit (6R):</b> {tp:.2f}\n• <b>Bar (NY):</b> {r['datetime']}")

        # Breakout arming
        if not entered and pos_dir == 0 and dir_state == 0:
            if res is not None and prev["close"] <= res and r["close"] > res:
                dir_state = 1; level = res; res = None
            elif sup is not None and prev["close"] >= sup and r["close"] < sup:
                dir_state = -1; level = sup; sup = None

        if i == last_idx:
            last_events = events

    return last_events, df.iloc[last_idx]


if __name__ == "__main__":
    if TEST_MODE:
        send_telegram("✅ <b>XAUUSD H4 Bot Connected!</b>\n• <b>Account:</b> $50,000 Swap-Free ($200 Risk)\n• <b>Status:</b> GitHub Actions + Telegram Ready")
        sys.exit(0)

    df = fetch_and_prepare_candles()
    alerts, bar = run_strategy(df)
    print(f"Latest closed bar: {bar['datetime']} | Close: {bar['close']}")
    for a in alerts:
        send_telegram(a)
