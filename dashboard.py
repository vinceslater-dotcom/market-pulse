import streamlit as st
import pandas as pd
from sqlalchemy import create_engine
import plotly.graph_objects as go
from datetime import datetime, timedelta
import time
import yfinance as yf

DB_URL = "postgresql://marketpulse:mpulse2024@localhost/marketpulse"
engine = create_engine(DB_URL, pool_size=5, max_overflow=2, pool_pre_ping=True)

THEMES = {
    "🚀 Space":        ["ASTS", "RKLB", "MNTS", "LUNR", "RDW"],
    "₿ BTC Miners":   ["MARA", "RIOT", "CLSK", "IREN", "HUT"],
    "⚛️ Quantique":    ["IONQ", "RGTI", "QBTS", "QUBT"],
    "🧠 IA":           ["PLTR", "SOUN", "BBAI", "AI"],
    "🥇 Or & Métaux":  ["KGC", "EQX", "GFI", "WPM", "UEC"],
}
ALL_SYMBOLS = [s for syms in THEMES.values() for s in syms]

st.set_page_config(page_title="Market Pulse", page_icon="📈", layout="wide")
st.title("📈 Market Pulse Dashboard")
st.caption(f"Dernière mise à jour : {datetime.now().strftime('%H:%M:%S')}")

def get_latest_prices():
    try:
        rows = []
        for sym in ALL_SYMBOLS:
            df = pd.read_sql("""
                SELECT close, timestamp FROM raw_prices
                WHERE symbol = %(s)s
                ORDER BY timestamp DESC LIMIT 2
            """, engine, params={'s': sym})
            if not df.empty:
                current = float(df.iloc[0]['close'])
                previous = float(df.iloc[1]['close']) if len(df) > 1 else current
                pct = (current - previous) / previous * 100 if previous else 0
                rows.append({'symbol': sym, 'close': current, 'pct': pct})
        return pd.DataFrame(rows)
    except:
        return pd.DataFrame()

def get_latest_signals():
    try:
        return pd.read_sql("""
            SELECT DISTINCT ON (symbol) symbol, rsi, confidence, signal_type, timestamp
            FROM signals
            ORDER BY symbol, timestamp DESC
        """, engine)
    except:
        return pd.DataFrame()

def theme_indicator(prices_df, signals_df, symbols):
    if prices_df.empty:
        return 0, "⚪", "neutral", "HOLD"
    sub = prices_df[prices_df['symbol'].isin(symbols)]
    if sub.empty:
        return 0, "⚪", "neutral", "HOLD"
    avg_pct = sub['pct'].mean()

    sig_sub = signals_df[signals_df['symbol'].isin(symbols)] if not signals_df.empty else pd.DataFrame()
    avg_rsi = sig_sub['rsi'].mean() if not sig_sub.empty else 50
    avg_conf = sig_sub['confidence'].mean() if not sig_sub.empty else 0

    # Couleur basée sur performance
    if avg_pct > 1:
        color = "🟢"
        color_name = "green"
    elif avg_pct < -1:
        color = "🔴"
        color_name = "red"
    else:
        color = "🟡"
        color_name = "orange"

    # Signal buy/sell/hold
    if avg_rsi < 35 or avg_conf >= 0.8:
        signal = "🟢 BUY"
    elif avg_rsi > 65:
        signal = "🔴 SELL"
    else:
        signal = "🟡 HOLD"

    return avg_pct, color, color_name, signal

# Chargement des données
prices_df = get_latest_prices()
signals_df = get_latest_signals()

# ── SECTION 1 : INDICATEURS PAR THÈME ──
st.subheader("Indicateurs par thème")
theme_cols = st.columns(len(THEMES))

for i, (theme_name, symbols) in enumerate(THEMES.items()):
    avg_pct, color, color_name, signal = theme_indicator(prices_df, signals_df, symbols)
    with theme_cols[i]:
        st.markdown(f"""
        <div style="
            background: var(--background-color);
            border: 0.5px solid {'#2ecc71' if color_name=='green' else '#e74c3c' if color_name=='red' else '#f39c12'};
            border-radius: 12px;
            padding: 16px;
            text-align: center;
        ">
            <div style="font-size: 28px;">{color}</div>
            <div style="font-size: 13px; font-weight: 500; margin: 6px 0 4px;">{theme_name}</div>
            <div style="font-size: 18px; font-weight: 500; color: {'#2ecc71' if avg_pct >= 0 else '#e74c3c'}">
                {avg_pct:+.2f}%
            </div>
            <div style="margin-top: 8px; font-size: 14px; font-weight: 500;">{signal}</div>
        </div>
        """, unsafe_allow_html=True)

st.divider()

# ── SECTION 2 : TABLEAU RÉCAP PAR THÈME ──
st.subheader("Récapitulatif par thème")
for theme_name, symbols in THEMES.items():
    with st.expander(f"{theme_name} — {len(symbols)} symboles", expanded=False):
        sub = prices_df[prices_df['symbol'].isin(symbols)] if not prices_df.empty else pd.DataFrame()
        sig_sub = signals_df[signals_df['symbol'].isin(symbols)] if not signals_df.empty else pd.DataFrame()

        cols = st.columns(len(symbols))
        for j, sym in enumerate(symbols):
            p = sub[sub['symbol'] == sym] if not sub.empty and 'symbol' in sub.columns else pd.DataFrame()
            s = sig_sub[sig_sub['symbol'] == sym] if not sig_sub.empty and 'symbol' in sig_sub.columns else pd.DataFrame()
            with cols[j]:
                if not p.empty:
                    pct = float(p.iloc[0]['pct'])
                    close = float(p.iloc[0]['close'])
                    rsi = float(s.iloc[0]['rsi']) if not s.empty else None
                    st.metric(sym, f"${close:.2f}", f"{pct:+.2f}%")
                    if rsi:
                        st.caption(f"RSI {rsi:.0f}")
                else:
                    st.metric(sym, "—", "")

st.divider()

# ── SECTION 3 : GRAPHIQUES ──
st.subheader("Graphiques")

selected_theme = st.selectbox("Thème", list(THEMES.keys()))
selected_symbols = THEMES[selected_theme]

period = st.select_slider("Période", ['1h', '4h', '1j', 'Tout'], value='1j')
ma_period = st.slider("Moving Average", 5, 50, 20)

period_map = {'1h': 60, '4h': 240, '1j': 1440, 'Tout': 99999}
since = datetime.utcnow() - timedelta(minutes=period_map[period])

for symbol in selected_symbols:
    df = pd.read_sql("""
        SELECT DISTINCT ON (timestamp) timestamp, open, high, low, close, volume
        FROM raw_prices
        WHERE symbol = %(s)s AND timestamp >= %(since)s
        ORDER BY timestamp ASC
    """, engine, params={'s': symbol, 'since': since})

    if df.empty:
        st.warning(f"{symbol} — pas encore de données")
        continue

    close = df['close'].astype(float)
    ma = close.rolling(window=ma_period).mean()

    fig = go.Figure()
    fig.add_trace(go.Candlestick(
        x=df['timestamp'], open=df['open'], high=df['high'],
        low=df['low'], close=df['close'], name=symbol,
        increasing_line_color='#26a69a', decreasing_line_color='#ef5350'
    ))
    fig.add_trace(go.Scatter(
        x=df['timestamp'], y=ma,
        line=dict(color='#FFD700', width=1.5), name=f'MA{ma_period}'
    ))

    sig = pd.read_sql("""
        SELECT timestamp, bb_upper, bb_lower, bb_mid, signal_type
        FROM signals WHERE symbol = %(s)s AND timestamp >= %(since)s
        ORDER BY timestamp ASC
    """, engine, params={'s': symbol, 'since': since})

    if not sig.empty:
        fig.add_trace(go.Scatter(x=sig['timestamp'], y=sig['bb_upper'],
            line=dict(color='rgba(255,100,100,0.4)', width=1), name='BB Upper'))
        fig.add_trace(go.Scatter(x=sig['timestamp'], y=sig['bb_lower'],
            line=dict(color='rgba(100,100,255,0.4)', width=1), name='BB Lower',
            fill='tonexty', fillcolor='rgba(150,150,255,0.05)'))
        fig.add_trace(go.Scatter(x=sig['timestamp'], y=sig['bb_mid'],
            line=dict(color='rgba(200,200,200,0.3)', width=1, dash='dash'), name='BB Mid'))
        bottoms = sig[sig['signal_type'] == 'bottom']
        if not bottoms.empty:
            fig.add_trace(go.Scatter(
                x=bottoms['timestamp'], y=bottoms['bb_lower'],
                mode='markers', marker=dict(symbol='triangle-up', size=14, color='lime'),
                name='Bottom signal'
            ))

    fig.update_layout(
        title=symbol, xaxis_rangeslider_visible=False,
        height=400, template='plotly_dark',
        margin=dict(l=0, r=0, t=40, b=0),
        legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1)
    )
    st.plotly_chart(fig, use_container_width=True)

    sig_rsi = pd.read_sql("""
        SELECT timestamp, rsi FROM signals
        WHERE symbol = %(s)s AND timestamp >= %(since)s ORDER BY timestamp ASC
    """, engine, params={'s': symbol, 'since': since})

    if not sig_rsi.empty:
        fig_rsi = go.Figure()
        fig_rsi.add_trace(go.Scatter(x=sig_rsi['timestamp'], y=sig_rsi['rsi'],
            line=dict(color='#BB86FC', width=1.5), name='RSI'))
        fig_rsi.add_hline(y=30, line_dash='dash', line_color='#ef5350', annotation_text='30')
        fig_rsi.add_hline(y=70, line_dash='dash', line_color='#26a69a', annotation_text='70')
        fig_rsi.update_layout(height=150, template='plotly_dark',
            margin=dict(l=0, r=0, t=10, b=0), yaxis=dict(range=[0, 100]), showlegend=False)
        st.plotly_chart(fig_rsi, use_container_width=True)
    st.divider()

# ── SECTION 4 : COMPARAISON NORMALISÉE ──
st.subheader(f"Comparaison {selected_theme} (% variation)")
fig_comp = go.Figure()
for symbol in selected_symbols:
    df = pd.read_sql("""
        SELECT DISTINCT ON (timestamp) timestamp, close FROM raw_prices
        WHERE symbol = %(s)s AND timestamp >= %(since)s ORDER BY timestamp ASC
    """, engine, params={'s': symbol, 'since': since})
    if not df.empty and len(df) > 1:
        base = float(df.iloc[0]['close'])
        df['norm'] = (df['close'].astype(float) / base - 1) * 100
        fig_comp.add_trace(go.Scatter(x=df['timestamp'], y=df['norm'].round(2),
            name=symbol, mode='lines'))
fig_comp.update_layout(height=300, template='plotly_dark',
    yaxis_title="% variation", margin=dict(l=0, r=0, t=20, b=0))
st.plotly_chart(fig_comp, use_container_width=True)

# Auto-refresh
# ── SECTION 5 : ORDER BOT ──
st.divider()
st.subheader("🤖 Order Bot — Simulation DRY RUN")

col1, col2, col3 = st.columns(3)
try:
    orders_all = pd.read_sql("SELECT * FROM orders", engine)
    if not orders_all.empty:
        open_orders = orders_all[orders_all['status'] == 'OPEN']
        closed_orders = orders_all[orders_all['status'] == 'CLOSED']
        total_pnl = closed_orders['pnl'].sum() if not closed_orders.empty else 0
        col1.metric("Positions ouvertes", len(open_orders))
        col2.metric("Trades fermés", len(closed_orders))
        col3.metric("P&L total simulé", f"{total_pnl:+.2f}$")
        if not open_orders.empty:
            st.markdown("**Positions ouvertes**")
            st.dataframe(open_orders[['symbol','quantity','entry_price','stop_loss','take_profit','created_at']], use_container_width=True)
        if not closed_orders.empty:
            st.markdown("**Historique des trades**")
            st.dataframe(closed_orders[['symbol','quantity','entry_price','exit_price','pnl','closed_at']], use_container_width=True)
    else:
        st.info("Aucun ordre simulé — en attente de signaux à l'ouverture du marché (15h30).")
except Exception as e:
    st.warning(f"Order bot: {e}")

time.sleep(1)
st.rerun()


# ── SECTION 5 : ORDER BOT ──
st.divider()
st.subheader("🤖 Order Bot — Simulation DRY RUN")

col1, col2, col3 = st.columns(3)

orders_all = pd.read_sql("SELECT * FROM orders", engine)
if not orders_all.empty:
    open_orders = orders_all[orders_all['status'] == 'OPEN']
    closed_orders = orders_all[orders_all['status'] == 'CLOSED']
    total_pnl = closed_orders['pnl'].sum() if not closed_orders.empty else 0
    col1.metric("Positions ouvertes", len(open_orders))
    col2.metric("Trades fermés", len(closed_orders))
    col3.metric("P&L total simulé", f"{total_pnl:+.2f}$")
    if not open_orders.empty:
        st.markdown("**Positions ouvertes**")
        st.dataframe(open_orders[['symbol','quantity','entry_price','stop_loss','take_profit','created_at']], use_container_width=True)
    if not closed_orders.empty:
        st.markdown("**Historique des trades**")
        st.dataframe(closed_orders[['symbol','quantity','entry_price','exit_price','pnl','closed_at']], use_container_width=True)
else:
    st.info("Aucun ordre simulé — en attente de signaux à l'ouverture du marché (15h30).")
