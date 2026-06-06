import pandas as pd
import ta
import os
import time
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv
from sqlalchemy import create_engine
import psycopg2

load_dotenv('/opt/.env')

SYMBOLS = os.getenv('SYMBOLS', 'EQX,MARA,RIOT,UEC,KGC').split(',')
INTERVAL = 60
DB_URL = os.getenv("DB_URL", "postgresql://marketpulse:changeme@localhost/marketpulse")
COOLDOWN_MINUTES = 30

def get_engine():
    return create_engine(DB_URL)

def get_connection():
    return psycopg2.connect(
        host=os.getenv('DB_HOST'),
        dbname=os.getenv('DB_NAME'),
        user=os.getenv('DB_USER'),
        password=os.getenv('DB_PASSWORD')
    )

def get_prices(symbol, limit=100):
    engine = get_engine()
    df = pd.read_sql("""
        SELECT DISTINCT ON (timestamp)
               symbol, timestamp, open, high, low, close, volume
        FROM raw_prices
        WHERE symbol = %(symbol)s
        ORDER BY timestamp DESC
        LIMIT %(limit)s
    """, engine, params={'symbol': symbol, 'limit': limit})
    return df.sort_values('timestamp').reset_index(drop=True)

def last_signal_time(symbol):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT MAX(timestamp) FROM signals
        WHERE symbol = %s AND signal_type = 'bottom'
    """, (symbol,))
    result = cur.fetchone()[0]
    cur.close()
    conn.close()
    return result

def compute_signals(symbol):
    df = get_prices(symbol)

    if len(df) < 20:
        print(f"[{symbol}] Pas assez de données ({len(df)}/20 bougies)")
        return

    close = df['close'].astype(float)
    rsi = ta.momentum.RSIIndicator(close, window=14).rsi()
    bb = ta.volatility.BollingerBands(close, window=20, window_dev=2)

    last_rsi = rsi.iloc[-1]
    last_close = close.iloc[-1]
    last_bb_lower = bb.bollinger_lband().iloc[-1]
    last_bb_upper = bb.bollinger_hband().iloc[-1]
    last_bb_mid = bb.bollinger_mavg().iloc[-1]

    confidence = 0.0
    signal_type = 'neutral'

    if last_rsi < 30:
        confidence += 0.5
    if last_close <= last_bb_lower:
        confidence += 0.5

    if confidence >= 1.0:
        # Vérifie le cooldown
        last_sig = last_signal_time(symbol)
        now = datetime.now(timezone.utc)
        if last_sig and last_sig.tzinfo:
            diff = (now - last_sig).total_seconds() / 60
            if diff < COOLDOWN_MINUTES:
                print(f"[{datetime.now().strftime('%H:%M:%S')}] {symbol} — "
                      f"bottom ignoré (cooldown {diff:.0f}/{COOLDOWN_MINUTES} min)")
                signal_type = 'neutral'
                confidence = 0.0
            else:
                signal_type = 'bottom'
        else:
            signal_type = 'bottom'

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO signals
            (symbol, timestamp, rsi, bb_upper, bb_lower, bb_mid, close, signal_type, confidence)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
    """, (
        symbol, datetime.now(timezone.utc),
        float(last_rsi), float(last_bb_upper), float(last_bb_lower),
        float(last_bb_mid), float(last_close), signal_type, float(confidence)
    ))
    conn.commit()
    cur.close()
    conn.close()

    print(f"[{datetime.now().strftime('%H:%M:%S')}] {symbol} — "
          f"RSI: {last_rsi:.1f} | Close: {last_close:.4f} | "
          f"BB_low: {last_bb_lower:.4f} | Signal: {signal_type} ({confidence:.0%})")

def run():
    print(f"Signal engine démarré — symboles: {SYMBOLS}\n")
    while True:
        for symbol in SYMBOLS:
            try:
                compute_signals(symbol)
            except Exception as e:
                print(f"[{symbol}] Erreur: {e}")
        time.sleep(INTERVAL)

if __name__ == '__main__':
    run()
