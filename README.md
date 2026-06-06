# 📈 Market Pulse

> Pipeline de données boursières live avec dashboard thématique, signal engine et bot de trading automatisé.

![Python](https://img.shields.io/badge/Python-3.14-blue)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-blue)
![Streamlit](https://img.shields.io/badge/Streamlit-1.x-red)
![Deployed](https://img.shields.io/badge/Deployed-VPS%20Hetzner-orange)
![Status](https://img.shields.io/badge/Status-Live%2024%2F7-brightgreen)

## 🎯 Vue d'ensemble

Market Pulse est un système end-to-end de surveillance et d'analyse de marchés financiers, déployé sur un VPS et accessible 24/7 depuis n'importe quel navigateur.

Le projet couvre l'intégralité du pipeline data :
- **Ingestion** de données de marché en temps réel (pre-market inclus)
- **Stockage** dans une base PostgreSQL avec historique
- **Transformation** et calcul d'indicateurs techniques (RSI, Bollinger Bands)
- **Visualisation** interactive par thème sectoriel
- **Signal engine** avec score de confiance pour la détection de bottoms
- **Order bot** avec safety layer et mode dry-run (en cours)

## 🏗️ Architecture

```
yfinance (live data)
        │
        ▼
  ingestion.py  ──────────────►  PostgreSQL
  (toutes les 60s)               ├── raw_prices
                                 └── signals
                                      │
                    ┌────────────────┤
                    │                │
               signals.py      dashboard.py
             (RSI + BB +        (Streamlit)
              score bottom)         │
                    │               ▼
                    └──────► http://server:8501
```

## 📊 5 paniers thématiques

| Thème | Symboles | Indicateur |
|-------|----------|------------|
| 🚀 Space | ASTS, RKLB, MNTS, LUNR, RDW | 🟢 🟡 🔴 |
| ₿ BTC Miners | MARA, RIOT, CLSK, IREN, HUT | 🟢 🟡 🔴 |
| ⚛️ Quantique | IONQ, RGTI, QBTS, QUBT | 🟢 🟡 🔴 |
| 🧠 IA | PLTR, SOUN, BBAI, AI | 🟢 🟡 🔴 |
| 🥇 Or & Métaux | KGC, EQX, GFI, WPM, UEC | 🟢 🟡 🔴 |

## 🛠️ Stack technique

- **Ingestion** : `yfinance` — données live 1min, pre/post market
- **Base de données** : PostgreSQL 16 avec index sur symbol + timestamp
- **Indicateurs** : `ta` (RSI 14 périodes, Bollinger Bands 20 périodes)
- **Dashboard** : Streamlit + Plotly (bougies OHLCV, MA ajustable, RSI)
- **Infra** : VPS Hetzner CPX22, Ubuntu 24.04, systemd services
- **Sécurité** : firewall UFW, credentials via `.env`, jamais en clair

## 🚀 Installation

### Prérequis
- Python 3.10+
- PostgreSQL
- Compte Interactive Brokers (paper account recommandé)

### Setup

```bash
git clone https://github.com/vinceslater-dotcom/market-pulse.git
cd market-pulse

python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

pip install -r requirements.txt

cp .env.example .env
# Édite .env avec tes credentials
```

### Base de données

```sql
CREATE USER marketpulse WITH PASSWORD 'your_password';
CREATE DATABASE marketpulse OWNER marketpulse;

CREATE TABLE raw_prices (
    id          SERIAL PRIMARY KEY,
    symbol      VARCHAR(10) NOT NULL,
    timestamp   TIMESTAMPTZ NOT NULL,
    open        NUMERIC(12,4),
    high        NUMERIC(12,4),
    low         NUMERIC(12,4),
    close       NUMERIC(12,4),
    volume      BIGINT,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE signals (
    id          SERIAL PRIMARY KEY,
    symbol      VARCHAR(10) NOT NULL,
    timestamp   TIMESTAMPTZ NOT NULL,
    rsi         NUMERIC(8,4),
    bb_upper    NUMERIC(12,4),
    bb_lower    NUMERIC(12,4),
    bb_mid      NUMERIC(12,4),
    close       NUMERIC(12,4),
    signal_type VARCHAR(20),
    confidence  NUMERIC(4,2),
    created_at  TIMESTAMPTZ DEFAULT NOW()
);
```

### Lancement

```bash
# Pipeline d'ingestion
python ingestion.py

# Signal engine (dans un autre terminal)
python signals.py

# Dashboard
streamlit run dashboard.py --server.port 8501
```

## 📈 Signal engine — détection de bottoms

Le signal engine calcule un score de confiance (0 à 100%) basé sur :

| Critère | Poids | Condition |
|---------|-------|-----------|
| RSI | 50% | RSI < 30 (zone de survente) |
| Bollinger Bands | 50% | Prix ≤ bande inférieure |

Un signal **BUY** se déclenche uniquement si score = 100% (les deux critères simultanément), avec un cooldown de 30 minutes entre deux signaux sur le même symbole.

## 🔒 Safety layer (order bot)

Le bot d'ordres intègre plusieurs niveaux de protection :

- `DRY_RUN=true` — simule les ordres sans les envoyer
- Whitelist de symboles autorisés
- Daily loss limit automatique
- Stop-loss par position
- Logs complets de chaque décision

## 📁 Structure du projet

```
market-pulse/
├── ingestion.py      # Pipeline de données live
├── signals.py        # Signal engine RSI + Bollinger Bands
├── dashboard.py      # Dashboard Streamlit interactif
├── requirements.txt  # Dépendances Python
├── .env.example      # Template de configuration
└── README.md
```

## 🗺️ Roadmap

- [x] Pipeline d'ingestion live (yfinance)
- [x] Stockage PostgreSQL
- [x] Signal engine RSI + Bollinger Bands
- [x] Dashboard Streamlit thématique
- [x] Indicateurs BUY/SELL/HOLD par secteur
- [ ] Order bot IBKR avec safety layer
- [ ] Backtesting sur données historiques
- [ ] Alertes Telegram/email sur signal fort
- [ ] Support des options et crypto

## 👤 Auteur

**Vincent Philippot** — Data Analyst en reconversion, spécialisé BI et applied AI.

[LinkedIn](https://linkedin.com/in/vincentphilippot) · [GitHub](https://github.com/vinceslater-dotcom)

---

*Projet personnel — les signaux générés ne constituent pas des conseils financiers.*
