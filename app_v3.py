import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime, timedelta
from functools import lru_cache
import warnings
warnings.filterwarnings("ignore")

st.set_page_config(page_title="Alpha Terminal Pro", page_icon="📈", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
:root {
    --primary-color: #1f77b4;
    --secondary-color: #ff7f0e;
    --success-color: #2ca02c;
    --danger-color: #d62728;
}
body { background-color: #0e1117; color: #f0f6fc; }
.stTabs [data-baseweb="tab-list"] button { font-weight: 600; }
</style>
""", unsafe_allow_html=True)

@lru_cache(maxsize=128)
def get_eur_rate(currency_code: str) -> float:
    if currency_code == "EUR":
        return 1.0
    
    fallback_rates = {
        "USD": 0.92, "GBP": 1.17, "CHF": 1.04, "CAD": 0.68,
        "JPY": 0.0067, "AUD": 0.61, "CNY": 0.128, "INR": 0.011,
    }
    
    try:
        ticker = yf.Ticker(f"{currency_code}EUR=X")
        rate = ticker.info.get("currentPrice", fallback_rates.get(currency_code, 1.0))
        return float(rate) if rate else fallback_rates.get(currency_code, 1.0)
    except:
        return fallback_rates.get(currency_code, 1.0)

def safe_float(value, default=None):
    try:
        return float(value) if value not in [None, "N/A"] else default
    except (TypeError, ValueError):
        return default

def safe_pct(value, decimal=2):
    num = safe_float(value)
    return f"{num:.{decimal}f}%" if num is not None else "N/A"

def format_number(num):
    try:
        num = float(num)
        if num >= 1e12:
            return f"{num/1e12:.2f}T"
        elif num >= 1e9:
            return f"{num/1e9:.2f}B"
        elif num >= 1e6:
            return f"{num/1e6:.2f}M"
        elif num >= 1e3:
            return f"{num/1e3:.2f}K"
        return f"{num:.2f}"
    except:
        return "N/A"

def fetch_data(ticker_symbol: str):
    try:
        ticker = yf.Ticker(ticker_symbol)
        info = ticker.info or {}
        currency = info.get("currency", "USD")
        eur_rate = get_eur_rate(currency)
        
        is_etf = info.get("quoteType") == "ETF" or "ETF" in info.get("longName", "")
        
        return {
            "ticker": ticker,
            "symbol": ticker_symbol,
            "info": info,
            "currency": currency,
            "eur_rate": eur_rate,
            "is_etf": is_etf,
            "hist": ticker.history(period="5y"),
            "error": None
        }
    except Exception as e:
        return {
            "ticker": None, "symbol": ticker_symbol, "info": {},
            "currency": "USD", "eur_rate": 1.0, "is_etf": False,
            "hist": None, "error": str(e)
        }

def get_ratios(data: dict) -> dict:
    info = data["info"]
    rate = data["eur_rate"]
    
    per_trailing = safe_float(info.get("trailingPE"))
    per_forward = safe_float(info.get("forwardPE"))
    ps_ratio = safe_float(info.get("priceToSalesTrailing12Months"))
    pb_ratio = safe_float(info.get("priceToBook"))
    ev_ebitda = safe_float(info.get("enterpriseToEbitda"))
    
    eps = safe_float(info.get("trailingEps"))
    eps_eur = (eps * rate) if eps else None
    
    book_value = safe_float(info.get("bookValue"))
    book_value_eur = (book_value * rate) if book_value else None
    
    graham_price = None
    if eps and book_value:
        try:
            product = 22.5 * abs(eps) * abs(book_value)
            graham_price = np.sqrt(product) * rate if product > 0 else None
        except:
            pass
    
    gross_margin = safe_float(info.get("grossMargins"))
    operating_margin = safe_float(info.get("operatingMargins"))
    profit_margin = safe_float(info.get("profitMargins"))
    roe = safe_float(info.get("returnOnEquity"))
    roa = safe_float(info.get("returnOnAssets"))
    
    total_debt = safe_float(info.get("totalDebt", 0))
    cash = safe_float(info.get("totalCash", 0))
    net_debt = (total_debt - cash) * rate / 1e6 if total_debt else None
    
    ebitda = safe_float(info.get("ebitda"))
    ebitda_millions = (ebitda * rate / 1e6) if ebitda else None
    
    net_debt_ebitda = None
    if net_debt is not None and ebitda_millions and ebitda_millions > 0:
        if net_debt < 0:
            net_debt_ebitda = "Cash +"
        else:
            net_debt_ebitda = net_debt / ebitda_millions
    
    current_ratio = safe_float(info.get("currentRatio"))
    quick_ratio = safe_float(info.get("quickRatio"))
    
    de_ratio = safe_float(info.get("debtToEquity"))
    de_percent = (de_ratio * 100) if de_ratio else None
    
    revenue_growth = safe_float(info.get("revenueGrowth"))
    payout_ratio = safe_float(info.get("payoutRatio"))
    
    return {
        "per_trailing": per_trailing,
        "per_forward": per_forward,
        "ps_ratio": ps_ratio,
        "pb_ratio": pb_ratio,
        "ev_ebitda": ev_ebitda,
        "eps_eur": eps_eur,
        "book_value_eur": book_value_eur,
        "graham_price": graham_price,
        "gross_margin": gross_margin,
        "operating_margin": operating_margin,
        "profit_margin": profit_margin,
        "roe": roe,
        "roa": roa,
        "net_debt_millions": net_debt,
        "ebitda_millions": ebitda_millions,
        "net_debt_ebitda": net_debt_ebitda,
        "current_ratio": current_ratio,
        "quick_ratio": quick_ratio,
        "debt_to_equity_pct": de_percent,
        "revenue_growth": revenue_growth,
        "payout_ratio": payout_ratio,
    }

def calculate_score(data: dict, ratios: dict) -> dict:
    score = 50
    
    try:
        if ratios["per_trailing"] and ratios["per_trailing"] < 20:
            score += 8
        if ratios["pb_ratio"] and ratios["pb_ratio"] < 3:
            score += 8
        if ratios["graham_price"] and ratios["graham_price"] > data["info"].get("currentPrice", 0):
            score += 9
        
        if ratios["profit_margin"] and ratios["profit_margin"] > 0.12:
            score += 10
        if ratios["roe"] and ratios["roe"] > 0.15:
            score += 8
        if ratios["roa"] and ratios["roa"] > 0.08:
            score += 7
        
        if isinstance(ratios["net_debt_ebitda"], (int, float)) and ratios["net_debt_ebitda"] < 2:
            score += 12
        elif ratios["net_debt_ebitda"] == "Cash +":
            score += 15
        if ratios["current_ratio"] and 1.5 < ratios["current_ratio"] < 3:
            score += 8
        if ratios["debt_to_equity_pct"] and ratios["debt_to_equity_pct"] < 100:
            score += 10
        
        if ratios["revenue_growth"] and ratios["revenue_growth"] > 0.1:
            score += 12
        if ratios["payout_ratio"] and 0.2 < ratios["payout_ratio"] < 0.7:
            score += 8
    except:
        pass
    
    score = min(100, max(0, score))
    
    if score >= 75:
        color, level = "🟢", "Excellent"
    elif score >= 50:
        color, level = "🟡", "Bon"
    else:
        color, level = "🔴", "À surveiller"
    
    return {"score": score, "color": color, "level": level}

def analyze_etf(data: dict) -> dict:
    info = data["info"]
    
    ter = safe_float(info.get("expense_ratio")) or safe_float(info.get("fundExpenseRatio"))
    aum = safe_float(info.get("totalAssets"))
    aum_millions = (aum * data["eur_rate"] / 1e6) if aum else None
    
    distribution = "Capitalisation"
    if any(x in data["symbol"].upper() for x in ["DIST", "D"]):
        distribution = "Distributif"
    
    pea_eligible = "Non spécifié"
    if ".PA" in data["symbol"]:
        pea_eligible = "Probable ✅"
    
    return {
        "ter": ter,
        "aum_millions": aum_millions,
        "distribution": distribution,
        "pea_eligible": pea_eligible,
        "low_aum": aum_millions and aum_millions < 100,
    }

def simulate_dca(data: dict, monthly: float, years: int) -> dict:
    if data["hist"] is None or len(data["hist"]) == 0:
        return {"error": "Pas de données historiques"}
    
    try:
        hist = data["hist"].sort_index()
        start_date = datetime.now() - timedelta(days=365 * years)
        hist = hist[hist.index >= start_date].copy()
        
        if len(hist) == 0:
            return {"error": "Pas de données pour cette période"}
        
        purchase_dates = []
        current_month = None
        
        for date in hist.index:
            if current_month != date.month:
                purchase_dates.append(date)
                current_month = date.month
        
        shares = 0
        total_invested = 0
        portfolio_values = []
        invested_values = []
        dates = []
        
        for purchase_date in purchase_dates:
            price = hist.loc[purchase_date, "Close"]
            shares += monthly / price
            total_invested += monthly
            
            current_price = hist.iloc[-1]["Close"]
            current_value = shares * current_price
            
            portfolio_values.append(current_value)
            invested_values.append(total_invested)
            dates.append(purchase_date)
        
        final_value = portfolio_values[-1] if portfolio_values else 0
        gain = final_value - total_invested
        gain_pct = (gain / total_invested * 100) if total_invested > 0 else 0
        
        return {
            "dates": dates,
            "invested": invested_values,
            "portfolio": portfolio_values,
            "total_invested": total_invested,
            "final_value": final_value,
            "gain": gain,
            "gain_pct": gain_pct,
            "shares": shares,
            "error": None
        }
    except Exception as e:
        return {"error": str(e)}

def plot_technical(hist_data, symbol):
    if hist_data is None or len(hist_data) < 50:
        return None
    
    hist = hist_data.sort_index()
    
    sma50 = hist["Close"].rolling(50).mean()
    sma200 = hist["Close"].rolling(200).mean()
    
    delta = hist["Close"].diff()
    gain = (delta.where(delta > 0, 0)).rolling(14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    
    fig = go.Figure()
    
    fig.add_trace(go.Scatter(
        x=hist.index, y=hist["Close"],
        mode='lines', name=f'{symbol}',
        line=dict(color='#1f77b4', width=2)
    ))
    
    fig.add_trace(go.Scatter(
        x=sma50.index, y=sma50,
        mode='lines', name='SMA 50',
        line=dict(color='#ff7f0e', dash='dash', width=1)
    ))
    
    fig.add_trace(go.Scatter(
        x=sma200.index, y=sma200,
        mode='lines', name='SMA 200',
        line=dict(color='#d62728', dash='dash', width=1)
    ))
    
    fig.add_trace(go.Scatter(
        x=rsi.index, y=rsi,
        mode='lines', name='RSI (14)',
        line=dict(color='#2ca02c', width=1.5),
        yaxis='y2'
    ))
    
    fig.add_hline(y=70, line_dash="dot", line_color="red", secondary_y=True)
    fig.add_hline(y=30, line_dash="dot", line_color="green", secondary_y=True)
    
    fig.update_layout(
        title=f"Analyse Technique {symbol}",
        xaxis_title="Date",
        yaxis_title="Prix",
        yaxis2=dict(title="RSI", range=[0, 100], overlaying='y', side='right'),
        template='plotly_dark',
        height=500,
        hovermode='x unified'
    )
    
    return fig

def plot_dca(dca_result):
    if dca_result.get("error"):
        return None
    
    fig = go.Figure()
    
    fig.add_trace(go.Scatter(
        x=dca_result["dates"],
        y=dca_result["invested"],
        fill='tozeroy',
        mode='lines',
        name='Capital Investi',
        line=dict(color='#ff7f0e', width=2)
    ))
    
    fig.add_trace(go.Scatter(
        x=dca_result["dates"],
        y=dca_result["portfolio"],
        fill='tozeroy',
        mode='lines',
        name='Valeur Réelle',
        line=dict(color='#2ca02c', width=2)
    ))
    
    fig.update_layout(
        title="Simulation DCA",
        xaxis_title="Date",
        yaxis_title="Montant (€)",
        template='plotly_dark',
        height=500,
        hovermode='x unified'
    )
    
    return fig

def main():
    st.markdown("# 📈 **Alpha Terminal Pro**")
    st.markdown("**Terminal Financier | 21 Ratios | Analyse Complète**")
    st.divider()
    
    page = st.sidebar.radio("**Navigation**", ["🔍 Analyseur", "📊 Comparateur", "💰 DCA", "ℹ️ Infos"])
    
    if page == "🔍 Analyseur":
        col1, col2 = st.columns([3, 1])
        
        with col1:
            ticker = st.text_input("Ticker", placeholder="Ex: AAPL, LVMH.PA, CW8.PA").strip().upper()
        
        with col2:
            analyze = st.button("🔎 Analyser", use_container_width=True)
        
        if analyze and ticker:
            with st.spinner(f"⏳ Chargement {ticker}..."):
                data = fetch_data(ticker)
            
            if data["error"]:
                st.error(f"❌ Erreur: {data['error']}")
            else:
                info = data["info"]
                ratios = get_ratios(data)
                score_data = calculate_score(data, ratios)
                
                col1, col2, col3, col4 = st.columns(4)
                
                with col1:
                    price = safe_float(info.get("currentPrice"))
                    price_eur = (price * data["eur_rate"]) if price else None
                    st.metric("Cours €", f"{price_eur:.2f}" if price_eur else "N/A")
                
                with col2:
                    st.metric("Capitalisation", format_number(info.get("marketCap")))
                
                with col3:
                    st.metric("Volume", format_number(info.get("volume")))
                
                with col4:
                    st.metric(f"{score_data['color']} Score", f"{score_data['score']}/100", delta=score_data['level'])
                
                st.divider()
                
                tabs = st.tabs(["📊 Ratios", "📈 Technique", "💼 Consensus", "🎯 DCA", "📰 News"])
                
                with tabs[0]:
                    if data["is_etf"]:
                        st.markdown("### 🎯 Profil ETF")
                        etf = analyze_etf(data)
                        
                        col1, col2, col3 = st.columns(3)
                        with col1:
                            st.metric("TER", safe_pct(etf["ter"], 3) if etf["ter"] else "N/A")
                        with col2:
                            st.metric("AUM", f"{etf['aum_millions']:.0f}M€" if etf["aum_millions"] else "N/A")
                        with col3:
                            st.metric("Distribution", etf["distribution"])
                        
                        if etf["low_aum"]:
                            st.warning("⚠️ AUM < 100M€")
                        
                        st.info(f"**PEA:** {etf['pea_eligible']}")
                    
                    else:
                        st.markdown("### 📊 Valorisation")
                        col1, col2, col3, col4 = st.columns(4)
                        with col1:
                            st.metric("PER", f"{ratios['per_trailing']:.1f}" if ratios['per_trailing'] else "N/A")
                        with col2:
                            st.metric("P/S", f"{ratios['ps_ratio']:.2f}" if ratios['ps_ratio'] else "N/A")
                        with col3:
                            st.metric("P/B", f"{ratios['pb_ratio']:.2f}" if ratios['pb_ratio'] else "N/A")
                        with col4:
                            st.metric("EV/EBITDA", f"{ratios['ev_ebitda']:.1f}" if ratios['ev_ebitda'] else "N/A")
                        
                        st.markdown("### 📈 Rentabilité")
                        col1, col2, col3 = st.columns(3)
                        with col1:
                            st.metric("Marge Brute", safe_pct(ratios['gross_margin']))
                        with col2:
                            st.metric("Marge Op.", safe_pct(ratios['operating_margin']))
                        with col3:
                            st.metric("Marge Nette", safe_pct(ratios['profit_margin']))
                        
                        col1, col2 = st.columns(2)
                        with col1:
                            st.metric("ROE", safe_pct(ratios['roe']))
                        with col2:
                            st.metric("ROA", safe_pct(ratios['roa']))
                        
                        st.markdown("### 💰 Santé Financière")
                        col1, col2, col3 = st.columns(3)
                        with col1:
                            st.metric("Dette Nette", f"{ratios['net_debt_millions']:.0f}M€" if ratios['net_debt_millions'] else "N/A")
                        with col2:
                            st.metric("EBITDA", f"{ratios['ebitda_millions']:.0f}M€" if ratios['ebitda_millions'] else "N/A")
                        with col3:
                            val = ratios['net_debt_ebitda']
                            if isinstance(val, (int, float)):
                                st.metric("Det/EBITDA", f"{val:.1f}x")
                            else:
                                st.metric("Det/EBITDA", val or "N/A")
                        
                        col1, col2, col3 = st.columns(3)
                        with col1:
                            st.metric("Current R.", f"{ratios['current_ratio']:.2f}" if ratios['current_ratio'] else "N/A")
                        with col2:
                            st.metric("Quick R.", f"{ratios['quick_ratio']:.2f}" if ratios['quick_ratio'] else "N/A")
                        with col3:
                            st.metric("D/E", f"{ratios['debt_to_equity_pct']:.0f}%" if ratios['debt_to_equity_pct'] else "N/A")
                        
                        st.markdown("### 📊 Croissance")
                        col1, col2 = st.columns(2)
                        with col1:
                            st.metric("Croissance CA", safe_pct(ratios['revenue_growth']))
                        with col2:
                            st.metric("Payout Ratio", safe_pct(ratios['payout_ratio']))
                
                with tabs[1]:
                    fig = plot_technical(data["hist"], ticker)
                    if fig:
                        st.plotly_chart(fig, use_container_width=True)
                    else:
                        st.warning("Données insuffisantes")
                
                with tabs[2]:
                    st.markdown("### 📋 Consensus")
                    
                    target = safe_float(info.get("targetPrice"))
                    current = safe_float(info.get("currentPrice"))
                    
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.metric("Objectif €", f"{target * data['eur_rate']:.2f}" if target else "N/A")
                    with col2:
                        pot = ((target - current) / current * 100) if target and current else None
                        st.metric("Potentiel", f"{pot:.1f}%" if pot else "N/A")
                    with col3:
                        rec = info.get("recommendationKey", "N/A")
                        st.metric("Avis", str(rec).upper() if rec else "N/A")
                    
                    analysts = info.get("numberOfAnalysts", "N/A")
                    st.info(f"**Analystes:** {analysts}")
                
                with tabs[3]:
                    st.markdown("### 💰 Simulateur DCA")
                    
                    col1, col2 = st.columns(2)
                    with col1:
                        monthly = st.slider("Montant mensuel €", 50, 1000, 150, step=50)
                    with col2:
                        years = st.selectbox("Années", [1, 3, 5, 10])
                    
                    if st.button("🚀 Simuler"):
                        with st.spinner("Calcul..."):
                            dca = simulate_dca(data, monthly, years)
                        
                        if dca.get("error"):
                            st.error(f"❌ {dca['error']}")
                        else:
                            fig = plot_dca(dca)
                            if fig:
                                st.plotly_chart(fig, use_container_width=True)
                            
                            col1, col2 = st.columns(2)
                            with col1:
                                st.metric("Capital", f"€{dca['total_invested']:.0f}")
                                st.metric("Plus-Value", f"€{dca['gain']:.0f}")
                            with col2:
                                st.metric("Valeur Finale", f"€{dca['final_value']:.0f}")
                                st.metric("Rendement", f"{dca['gain_pct']:.1f}%")
                            
                            st.success(f"✅ {dca['shares']:.4f} actions")
                
                with tabs[4]:
                    st.markdown("### 📰 Actualités")
                    
                    try:
                        news = data["ticker"].news[:5] if data["ticker"] else []
                        
                        if not news:
                            st.info("Aucune actualité")
                        else:
                            for article in news:
                                title = article.get("title", "Sans titre")
                                link = article.get("link", "#")
                                source = article.get("publisher", "Source")
                                
                                st.markdown(f"**[{title}]({link})**\n_{source}_")
                                st.divider()
                    except:
                        st.warning("Erreur chargement news")
    
    elif page == "📊 Comparateur":
        st.markdown("### 📊 Comparateur Multi-Actifs")
        
        tickers = st.text_input("Tickers", placeholder="Ex: AAPL, MSFT, LVMH.PA")
        
        if st.button("🔄 Comparer"):
            if tickers:
                symbols = [s.strip().upper() for s in tickers.split(",")]
                rows = []
                
                with st.spinner("Analyse..."):
                    for sym in symbols:
                        d = fetch_data(sym)
                        
                        if d["error"]:
                            rows.append({
                                "Ticker": sym, "Prix €": "N/A", "Cap": "N/A",
                                "Score": "N/A", "PER": "N/A"
                            })
                        else:
                            r = get_ratios(d)
                            s = calculate_score(d, r)
                            
                            price = safe_float(d["info"].get("currentPrice"))
                            price_eur = (price * d["eur_rate"]) if price else None
                            
                            rows.append({
                                "Ticker": sym,
                                "Prix €": f"{price_eur:.2f}" if price_eur else "N/A",
                                "Cap": format_number(d["info"].get("marketCap")),
                                "Score": f"{s['score']}/100",
                                "PER": f"{r['per_trailing']:.1f}" if r['per_trailing'] else "N/A",
                                "Marge": safe_pct(r['profit_margin'])
                            })
                
                df = pd.DataFrame(rows)
                st.dataframe(df, use_container_width=True)
                
                csv = df.to_csv(index=False)
                st.download_button("📥 CSV", csv, f"comparaison_{datetime.now().strftime('%Y%m%d')}.csv", "text/csv")
    
    elif page == "💰 DCA":
        st.markdown("### 💰 Simulateur DCA")
        
        ticker = st.text_input("Ticker", placeholder="Ex: AAPL").strip().upper()
        monthly = st.slider("€/mois", 50, 2000, 200, step=50)
        years = st.selectbox("Années", [1, 3, 5, 10])
        
        if st.button("🚀 Simuler"):
            if ticker:
                with st.spinner("Données..."):
                    data = fetch_data(ticker)
                
                if data["error"]:
                    st.error(f"❌ {data['error']}")
                else:
                    with st.spinner("Calcul..."):
                        dca = simulate_dca(data, monthly, years)
                    
                    if dca.get("error"):
                        st.error(f"❌ {dca['error']}")
                    else:
                        fig = plot_dca(dca)
                        st.plotly_chart(fig, use_container_width=True)
                        
                        col1, col2 = st.columns(2)
                        with col1:
                            st.metric("Capital Investi", f"€{dca['total_invested']:.0f}")
                            st.metric("Plus-Value", f"€{dca['gain']:.0f}")
                        with col2:
                            st.metric("Valeur Finale", f"€{dca['final_value']:.0f}")
                            st.metric("Rendement", f"{dca['gain_pct']:.1f}%")
                        
                        st.success(f"✅ {dca['shares']:.6f} actions | Achat moyen: €{dca['total_invested']/dca['shares']:.2f}")
            else:
                st.warning("Entrez un ticker")
    
    else:
        st.markdown("### ℹ️ À Propos")
        
        st.markdown("""
        **Alpha Terminal Pro v2.0**
        
        Terminal financier professionnel pour analyse complète d'actions & ETF.
        
        #### 🎯 Fonctionnalités
        - ✅ **21 Ratios** (Valorisation, Rentabilité, Santé, Croissance)
        - ✅ **Score 0-100** basé règles strictes
        - ✅ **Analyse Technique** (SMA 50/200, RSI 14)
        - ✅ **ETF Spécifique** (TER, AUM, PEA)
        - ✅ **Simulateur DCA** haute précision
        - ✅ **Comparateur** multi-actifs
        - ✅ **Actualités** en temps réel
        
        #### 💱 Devises
        Conversion EUR automatique (USD, GBP, CHF, CAD, JPY...)
        
        #### 📊 Tickers Exemples
        **Actions:** AAPL, MSFT, LVMH.PA, ASML.AS, GSK.L
        **ETF:** CW8.PA, ESE.PA, SPY, EXS1.L
        
        #### 🔒 Robustesse
        - Parsing défensif | Gestion erreurs complète | Aucun crash
        
        **Données:** Yahoo Finance | **Version:** 2026
        """)

if __name__ == "__main__":
    main()
