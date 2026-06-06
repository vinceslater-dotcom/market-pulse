import yfinance as yf
import psycopg2
import os
import time
from datetime import datetime
from dotenv import load_dotenv

load_dotenv('/opt/.env')

SYMBOLS = os.getenv('SYMBOLS', '').split(',')
INTERVAL = 60

def get_connection():
    return psycopg2.connect(
        host=os.getenv('DB_HOST'),
        dbname=os.getenv('DB_NAME'),
        user=os.getenv('DB_USER'),
        password=os.getenv('DB_PASSWORD')
    )

def fetch_and_store(symbol):
    try:
        ticker = yf.Ticker(symbol)
        df = ticker.history(period='1d', interval='1m', prepost=True)
        if df.empty:
            print(f"[{symbol}] Pas de données")
            return

        last = df.iloc[-1]
        ts = df.index[-1].to_pydatetime()

        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO raw_prices (symbol, timestamp, open, high, low, close, volume)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT DO NOTHING
        """, (
            symbol, ts,
            float(last['Open']), float(last['High']),
            float(last['Low']), float(last['Close']),
            int(last['Volume'])
        ))
        conn.commit()
        cur.close()
        conn.close()

        session = "🌅 PRE" if ts.hour < 13 else "📈 MKT" if ts.hour < 21 else "🌙 POST"
        print(f"[{datetime.now().strftime('%H:%M:%S')}] {session} {symbol} — close: {last['Close']:.4f}")

    except Exception as e:
        print(f"[{symbol}] Erreur: {e}")

def run():
    print(f"Pipeline démarré — {len(SYMBOLS)} symboles — pre/post market activé")
    print(f"Symboles: {SYMBOLS}\n")
    while True:
        for symbol in SYMBOLS:
            fetch_and_store(symbol)
        time.sleep(INTERVAL)

if __name__ == '__main__':
    run()
