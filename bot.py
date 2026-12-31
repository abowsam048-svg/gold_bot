import os
import requests
import yfinance as yf
import pandas as pd
import numpy as np

TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")
EVENT_NAME = os.environ.get("GITHUB_EVENT_NAME")

SYMBOL = "GC=F"
TIMEFRAME = "15m"

def send_telegram(message):
    url = "https://api." + "telegram.org" + "/bot" + str(TOKEN) + "/sendMessage"
    payload = {"chat_id": CHAT_ID, "text": message, "parse_mode": "Markdown"}
    requests.post(url, json=payload)

def check_market():
    df = yf.download(SYMBOL, period="5d", interval=TIMEFRAME, progress=False)
    if df.empty or len(df) < 50:
        return

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    key_value = 2.0
    atr_period = 10
    df['TR'] = np.maximum(df['High'] - df['Low'], 
                 np.maximum(abs(df['High'] - df['Close'].shift(1)), 
                            abs(df['Low'] - df['Close'].shift(1))))
    df['ATR'] = df['TR'].rolling(atr_period).mean()
    n_loss = key_value * df['ATR']

    trailing_stop = [0.0] * len(df)
    for i in range(1, len(df)):
        close = df['Close'].iloc[i]
        prev_close = df['Close'].iloc[i-1]
        prev_ts = trailing_stop[i-1]
        loss = n_loss.iloc[i]

        if close > prev_ts and prev_close > prev_ts:
            trailing_stop[i] = max(prev_ts, close - loss)
        elif close < prev_ts and prev_close < prev_ts:
            trailing_stop[i] = min(prev_ts, close + loss)
        elif close > prev_ts:
            trailing_stop[i] = close - loss
        else:
            trailing_stop[i] = close + loss

    df['TS'] = trailing_stop
    df['VWAP'] = (df['Volume'] * (df['High'] + df['Low'] + df['Close']) / 3).cumsum() / df['Volume'].cumsum()

    last_close = df['Close'].iloc[-2]
    prev_close = df['Close'].iloc[-3]
    last_ts = df['TS'].iloc[-2]
    prev_ts = df['TS'].iloc[-3]
    last_atr = df['ATR'].iloc[-2]
    last_vwap = df['VWAP'].iloc[-2]

    if prev_close <= prev_ts and last_close > last_ts and last_close > last_vwap:
        sl = last_close - (1.5 * last_atr)
        tp = last_close + (3.0 * last_atr)
        msg = (
            f"🟢 **إشارة شراء (BUY) - {SYMBOL}**\n"
            f"⏱ الفريم: {TIMEFRAME}\n"
            f"💰 سعر الدخول: `{last_close:.2f}`\n"
            f"🎯 الهدف (TP): `{tp:.2f}`\n"
            f"🛑 وقف الخسارة (SL): `{sl:.2f}`"
        )
        send_telegram(msg)

    elif prev_close >= prev_ts and last_close < last_ts and last_close < last_vwap:
        sl = last_close + (1.5 * last_atr)
        tp = last_close - (3.0 * last_atr)
        msg = (
            f"🔴 **إشارة بيع (SELL) - {SYMBOL}**\n"
            f"⏱ الفريم: {TIMEFRAME}\n"
            f"💰 سعر الدخول: `{last_close:.2f}`\n"
            f"🎯 الهدف (TP): `{tp:.2f}`\n"
            f"🛑 وقف الخسارة (SL): `{sl:.2f}`"
        )
        send_telegram(msg)
    else:
        print("لا توجد إشارة حالياً.")
        if EVENT_NAME == "workflow_dispatch":
            send_telegram(f"✅ **تم فحص السوق ({SYMBOL}) بنجاح!**\nالسعر الحالي: `{last_close:.2f}`\nلا توجد إشارة دخول حالياً، وسأواصل المراقبة تلقائياً كل 15 دقيقة.")

if __name__ == "__main__":
    check_market()
