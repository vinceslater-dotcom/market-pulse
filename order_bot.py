import psycopg2
import pandas as pd
import os
import time
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv('/opt/.env')

DRY_RUN = os.getenv('DRY_RUN', 'true').lower() == 'true'
MAX_POSITION_SIZE = 1000  # $ max par ordre
STOP_LOSS_PCT = 0.05      # 5% stop loss
TAKE_PROFIT_PCT = 0.10    # 10% take profit
MAX_OPEN_POSITIONS = 3    # max positions ouvertes en même temps
INTERVAL = 60

def get_connection():
    return psycopg2.connect(
        host=os.getenv('DB_HOST'),
        dbname=os.getenv('DB_NAME'),
        user=os.getenv('DB_USER'),
        password=os.getenv('DB_PASSWORD')
    )

def get_latest_signal(symbol):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, signal_type, confidence, close, timestamp
        FROM signals
        WHERE symbol = %s AND signal_type = 'bottom'
        AND timestamp > NOW() - INTERVAL '2 minutes'
        ORDER BY timestamp DESC LIMIT 1
    """, (symbol,))
    result = cur.fetchone()
    cur.close()
    conn.close()
    return result

def get_open_positions():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM orders WHERE status = 'OPEN'")
    count = cur.fetchone()[0]
    cur.close()
    conn.close()
    return count

def has_open_position(symbol):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM orders WHERE symbol = %s AND status = 'OPEN'", (symbol,))
    count = cur.fetchone()[0]
    cur.close()
    conn.close()
    return count > 0

def place_order(symbol, signal_id, entry_price):
    quantity = int(MAX_POSITION_SIZE / entry_price)
    if quantity < 1:
        print(f"[{symbol}] Prix trop élevé pour la taille max ({entry_price:.2f}$)")
        return

    stop_loss = round(entry_price * (1 - STOP_LOSS_PCT), 4)
    take_profit = round(entry_price * (1 + TAKE_PROFIT_PCT), 4)

    if DRY_RUN:
        print(f"[DRY RUN] BUY {quantity} x {symbol} @ {entry_price:.4f}$ | SL: {stop_loss:.4f} | TP: {take_profit:.4f}")
    else:
        print(f"[LIVE] BUY {quantity} x {symbol} @ {entry_price:.4f}$")
        # TODO: appel API IBKR ici

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO orders (symbol, side, quantity, entry_price, stop_loss, take_profit, status, signal_id)
        VALUES (%s, 'BUY', %s, %s, %s, %s, 'OPEN', %s)
    """, (symbol, quantity, entry_price, stop_loss, take_profit, signal_id))
    conn.commit()
    cur.close()
    conn.close()

def check_exits():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, symbol, entry_price, stop_loss, take_profit, quantity FROM orders WHERE status = 'OPEN'")
    open_orders = cur.fetchall()
    cur.close()
    conn.close()

    for order in open_orders:
        order_id, symbol, entry_price, stop_loss, take_profit, quantity = order

        # Prix actuel
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT close FROM raw_prices
            WHERE symbol = %s ORDER BY timestamp DESC LIMIT 1
        """, (symbol,))
        result = cur.fetchone()
        cur.close()
        conn.close()

        if not result:
            continue

        current_price = float(result[0])
        exit_reason = None

        if current_price <= float(stop_loss):
            exit_reason = "STOP_LOSS"
        elif current_price >= float(take_profit):
            exit_reason = "TAKE_PROFIT"

        if exit_reason:
            pnl = (current_price - float(entry_price)) * quantity
            conn = get_connection()
            cur = conn.cursor()
            cur.execute("""
                UPDATE orders SET status='CLOSED', exit_price=%s, pnl=%s, closed_at=NOW()
                WHERE id=%s
            """, (current_price, pnl, order_id))
            conn.commit()
            cur.close()
            conn.close()
            print(f"[{symbol}] {exit_reason} — PnL: {pnl:+.2f}$")

def run():
    mode = "DRY RUN" if DRY_RUN else "LIVE"
    print(f"Order bot démarré — mode: {mode}")
    print(f"Max position: {MAX_POSITION_SIZE}$ | SL: {STOP_LOSS_PCT*100}% | TP: {TAKE_PROFIT_PCT*100}%\n")

    while True:
        try:
            # Vérifie les sorties sur positions ouvertes
            check_exits()

            # Cherche de nouveaux signaux
            open_pos = get_open_positions()
            if open_pos >= MAX_OPEN_POSITIONS:
                print(f"[BOT] Max positions atteint ({open_pos}/{MAX_OPEN_POSITIONS})")
            else:
                symbols = os.getenv('SYMBOLS', '').split(',')
                for symbol in symbols:
                    if has_open_position(symbol):
                        continue
                    signal = get_latest_signal(symbol)
                    if signal:
                        sig_id, sig_type, confidence, price, ts = signal
                        print(f"[{symbol}] Signal bottom détecté — confiance: {confidence:.0%} @ {price:.4f}$")
                        place_order(symbol, sig_id, float(price))

        except Exception as e:
            print(f"Erreur bot: {e}")

        time.sleep(INTERVAL)

if __name__ == '__main__':
    run()
