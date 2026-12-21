import streamlit as st
import pandas as pd
import numpy as np
import yfinance as yf
import plotly.graph_objects as grp
from plotly.subplots import make_subplots
import requests
import json
from arch import arch_model
from scipy import stats
from scipy.signal import argrelextrema
import os
import re
import base64
from dotenv import load_dotenv
from urllib.parse import quote
import streamlit.components.v1 as components

# Carica le chiavi dal file .env (se presente)
load_dotenv()

st.set_page_config(layout="wide", page_title="QuantAnalisys Pro", page_icon="logo_fmjp.png", initial_sidebar_state="collapsed")

# ==============================================================================
# --- SCHERMATA DI ACCESSO (LOGIN PAGE CON SFONDO PERSONALIZZATO) ---
# ==============================================================================
if "autenticato" not in st.session_state:
    st.session_state["autenticato"] = False

# Legge eventuali parametri URL in arrivo da Telegram prima del login
params_init = st.query_params
if "ticker" in params_init and not st.session_state.get("url_gia_letto", False):
    tk_url = str(params_init["ticker"]).upper().strip()
    tf_url = str(params_init.get("tf", "Giornaliero (Daily)")).strip()
    st.session_state["menu_navigazione_moduli"] = "🧪 TradingView Pro"
    st.session_state["tv_test_tk"] = tk_url
    st.session_state["can_tk"] = tk_url
    st.session_state["can_tf"] = tf_url
    st.session_state["url_gia_letto"] = True

def _get_base64_bg(percorso_img):
    if os.path.exists(percorso_img):
        with open(percorso_img, "rb") as f:
            return base64.b64encode(f.read()).decode()
    return ""

if not st.session_state["autenticato"]:
    bg_b64 = _get_base64_bg("sfondo_login.png")
    bg_css = (
        f"background-image: linear-gradient(rgba(7, 8, 13, 0.45), rgba(7, 8, 13, 0.72)), url('data:image/png;base64,{bg_b64}');"
        if bg_b64
        else "background: radial-gradient(circle at top right, #111524 0%, #07080d 100%);"
    )

    st.markdown(f"""
    <style>
        /* Nasconde sidebar e header nella pagina di login */
        section[data-testid="stSidebar"] {{ display: none !important; }}
        header[data-testid="stHeader"] {{ background: transparent !important; }}

        /* Sfondo a tutto schermo con l'immagine caricata */
        .stApp {{
            {bg_css}
            background-size: cover !important;
            background-position: center center !important;
            background-attachment: fixed !important;
        }}

        /* Box vetro scuro compatto centrato per il form di login */
        div[data-testid="stForm"] {{
            background: rgba(9, 11, 17, 0.72) !important;
            backdrop-filter: blur(10px) !important;
            border: 1px solid rgba(56, 189, 248, 0.35) !important;
            border-radius: 16px !important;
            padding: 18px 20px !important;
            max-width: 350px !important;
            margin: 0 auto !important;
            box-shadow: 0 15px 35px rgba(0, 0, 0, 0.8) !important;
        }}

        div[data-testid="stForm"] input {{
            background-color: rgba(15, 23, 42, 0.88) !important;
            color: #f8fafc !important;
            border: 1px solid #334155 !important;
            border-radius: 8px !important;
            padding: 6px 10px !important;
            font-size: 13px !important;
        }}

        div[data-testid="stFormSubmitButton"] > button {{
            background: linear-gradient(135deg, #2563eb 0%, #dc2626 100%) !important;
            color: #ffffff !important;
            font-weight: 700 !important;
            font-size: 13px !important;
            border: none !important;
            border-radius: 8px !important;
            padding: 0.45rem 1rem !important;
            width: 100% !important;
            margin-top: 6px !important;
        }}
    </style>
    """, unsafe_allow_html=True)

    st.markdown("<div style='height: 12vh;'></div>", unsafe_allow_html=True)

    col_sx, col_centro, col_dx = st.columns([1.4, 1.6, 1.4])
    with col_centro:
        with st.form("form_login_quant"):
            st.markdown("""
                <div style='text-align: center; margin-bottom: 18px;'>
                    <h2 style='margin:0; color:#f8fafc; font-weight:700;'>📐 QUANTANALISYS PRO</h2>
                    <p style='margin:4px 0 0 0; color:#94a3b8; font-size:14px;'>Area Riservata — Inserisci le credenziali di accesso</p>
                </div>
            """, unsafe_allow_html=True)

            user_in = st.text_input("👤 Nome Utente", placeholder="Inserisci username...")
            pass_in = st.text_input("🔑 Password", type="password", placeholder="Inserisci password...")
            submit_login = st.form_submit_button("🚀 Accedi alla Dashboard")

            if submit_login:
                user_corretto = os.getenv("APP_USERNAME", "admin")
                pass_corretta = os.getenv("APP_PASSWORD", "1234")

                if user_in.strip() == user_corretto and pass_in == pass_corretta:
                    st.session_state["autenticato"] = True
                    st.rerun()
                else:
                    st.error("❌ Credenziali non valide. Riprova.")

    st.stop()


# ==============================================================================
# STILE DARK PREMIUM DA PREVIEW GRAFICA (SIDEBAR COORDINATA)
# ==============================================================================
st.markdown("""
<style>
    
    /* Riduce leggermente il font dei valori delle metriche per evitare troncamenti */
    div[data-testid="stMetricValue"] > div {
        font-size: 1.55rem !important;
        white-space: normal !important;
        line-height: 1.2 !important;
    }

    /* Cursore a croce (crosshair) stile TradingView su tutti i grafici */
    .js-plotly-plot .plotly .nsewdrag,
    .js-plotly-plot .plotly .drag,
    .js-plotly-plot .plotly .cursor-crosshair {
        cursor: crosshair !important;
    }

    @import url('https://googleapis.com');
    
    /* Sfondo principale con gradiente radiale scuro */
    .stApp { 
        background: radial-gradient(circle at top right, #111524 0%, #07080d 100%) !important; 
        font-family: 'Plus Jakarta Sans', sans-serif !important; 
        color: #f1f5f9 !important; 
    }
    
    /* Barra Laterale (Sidebar) Hi-Tech */
    section[data-testid="stSidebar"] {
        background-color: #090b11 !important;
        border-right: 1px solid rgba(56, 189, 248, 0.08) !important;
    }
    
    /* Nasconde il pallino nativo brutto dei radio button di Streamlit */
    section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] label [data-testid="stWidgetBorder"] {
        display: none !important;
    }
    section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] [data-testid="stMarkdownContainer"] p {
        font-size: 14px !important;
        font-weight: 600 !important;
    }
    
    /* Trasforma i testi dei radio button in pulsanti rettangolari con icone visibili */
    section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] label {
        background: rgba(255, 255, 255, 0.01) !important;
        border: 1px solid rgba(255, 255, 255, 0.03) !important;
        padding: 12px 16px !important;
        border-radius: 10px !important;
        margin-bottom: 8px !important;
        transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
        display: flex !important;
        align-items: center !important;
        color: #94a3b8 !important;
        cursor: pointer !important;
    }
    
    /* Effetto Hover sulle voci del menu laterale */
    section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] label:hover {
        background: rgba(56, 189, 248, 0.04) !important;
        border-color: rgba(56, 189, 248, 0.2) !important;
        color: #38bdf8 !important;
        box-shadow: 0 4px 12px rgba(56, 189, 248, 0.05);
    }
    
    /* STATO ATTIVO SELEZIONATO: Pulsante illuminato al neon a sinistra */
    section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] [data-checked="true"] {
        background: linear-gradient(90deg, rgba(79, 70, 229, 0.15) 0%, rgba(59, 130, 246, 0.05) 100%) !important;
        border-color: rgba(56, 189, 248, 0.6) !important;
        color: #38bdf8 !important;
        font-weight: 700 !important;
        box-shadow: inset 3px 0px 0px #38bdf8, 0 4px 20px rgba(56, 189, 248, 0.1);
    }
    
    /* Box delle metriche finanziarie stile Frosted Glass */
    div[data-testid="stMetric"] { 
        background: rgba(13, 17, 28, 0.7) !important; 
        border: 1px solid rgba(56, 189, 248, 0.1) !important; 
        border-radius: 12px !important; 
        backdrop-filter: blur(12px);
    }
    
    /* Bottoni di azione con gradiente lineare */
    div.stButton > button:first-child { 
        background: linear-gradient(135deg, #4f46e5 0%, #3b82f6 100%) !important; 
        color: #ffffff !important; 
        font-weight: 600 !important; 
        border-radius: 10px !important; 
        padding: 0.7rem 2.2rem !important; 
        border: none !important;
    }
    
    /* Input e selettori a tendina coordinati scuri */
    div[data-baseweb="select"], input, textarea { 
        background-color: #0f172a !important; 
        border-color: #334155 !important; 
        color: #f8fafc !important; 
    }
</style>
""", unsafe_allow_html=True)

if "asset_type_index" not in st.session_state:
    st.session_state.asset_type_index = 0

# PROTEZIONE: Recupero sicuro dei dati sensibili dall'ambiente
T_ID = os.getenv("TELEGRAM_CHAT_ID", "2072895073")
BOT_TOKEN = os.getenv("TELEGRAM_TOKEN")
TESTA_INTERNET = {"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"}
# ==============================================================================
# MOTORE UNIVERSALE PANIERI GIORNALIERI (USA, ITALIA, EUROPA, CRYPTO TOTAL 1-3)
# ==============================================================================
FALLBACK_USA = "AAPL,MSFT,NVDA,AMZN,GOOGL,META,TSLA,BRK-B,JPM,V,AVGO,COST,NFLX,AMD,PLTR"
FALLBACK_ITA = (
    "A2A.MI,ACE.MI,ADB.MI,AEF.MI,AMP.MI,ANIM.MI,AP.MI,ARN.MI,ASC.MI,AVIO.MI,AZM.MI,BAMI.MI,BC.MI,BDB.MI,BEC.MI,"
    "BF.MI,BFE.MI,BGN.MI,BIES.MI,BMED.MI,BMPS.MI,BND.MI,BPER.MI,BPSO.MI,BRE.MI,BSS.MI,CAI.MI,CAR.MI,CE.MI,CEM.MI,"
    "CIR.MI,CMB.MI,CPR.MI,CSP.MI,DAL.MI,DAN.MI,DBG.MI,DEA.MI,DEL.MI,DIA.MI,DLG.MI,DOV.MI,ELN.MI,EM.MI,ENAV.MI,"
    "ENEL.MI,ENI.MI,EQU.MI,ERG.MI,ETH.MI,EVO.MI,EXAI.MI,FBK.MI,FILA.MI,FIN.MI,FNM.MI,G.MI,GABET.MI,GAR.MI,GEF.MI,"
    "GPI.MI,GVS.MI,HER.MI,IG.MI,IGD.MI,ILL.MI,IND.MI,INT.MI,INW.MI,IP.MI,IRCE.MI,IRE.MI,ISP.MI,ITM.MI,IVG.MI,"
    "JUVE.MI,LDB.MI,LDO.MI,LIT.MI,LUCE.MI,LVE.MI,MAIRE.MI,MARR.MI,MB.MI,MOL.MI,MON.MI,MONC.MI,MS.MI,MT.MI,MTP.MI,"
    "NEXI.MI,NEWL.MI,NOE.MI,NR.MI,NVT.MI,OVS.MI,PHN.MI,PIA.MI,PINF.MI,PIRC.MI,PLC.MI,PLT.MI,POL.MI,PRT.MI,PRY.MI,"
    "PST.MI,RACE.MI,REC.MI,RWAY.MI,SAB.MI,SAES.MI,SAL.MI,SBS.MI,SER.MI,SES.MI,SFER.MI,SIT.MI,SL.MI,SOL.MI,SOM.MI,"
    "SPM.MI,SRG.MI,SRS.MI,SSL.MI,STAR7.MI,STLAM.MI,STMPA.MI,SWT.MI,TEN.MI,TGYM.MI,TIP.MI,TISG.MI,TPRO.MI,TRN.MI,"
    "TXT.MI,UCG.MI,UNI.MI,UNIR.MI,US.MI,VAL.MI,VLA.MI,WIIT.MI,ZIGN.MI"
)

FALLBACK_EU = (
    "ASML.AS,SAP.DE,MC.PA,OR.PA,SIE.DE,TTE.PA,SAN.MC,ALV.DE,AIR.PA,SU.PA,DTE.DE,IBE.MC,BNP.PA,CS.PA,ENEL.MI,ISP.MI,"
    "UCG.MI,ENI.MI,RACE.MI,STLAM.MI,PRX.AS,INGA.AS,AD.AS,ABI.BR,BAS.DE,BAYN.DE,BMW.DE,MBG.DE,VOW3.DE,ADS.DE,DBK.DE,"
    "CBK.DE,DPW.DE,IFX.DE,MUV2.DE,RWE.DE,EOAN.DE,HEN3.DE,MRK.DE,FRE.DE,HEI.DE,MTX.DE,SY1.DE,ZAL.DE,KER.PA,RMS.PA,"
    "EL.PA,DG.PA,AI.PA,SAF.PA,SGO.PA,CAP.PA,DSY.PA,STMPA.PA,ORA.PA,VIV.PA,ENGI.PA,GLE.PA,ACA.PA,CA.PA,ML.PA,RI.PA,"
    "BBVA.MC,ITX.MC,TEF.MC,REP.MC,AMS.MC,FER.MC,ELE.MC,CLNX.MC,AENA.MC,NOKIA.HE,NESTE.HE,KNEBV.HE,UPM.HE"
)

FALLBACK_CRYPTO = (
    "BTC-USD,ETH-USD,USDT-USD,XRP-USD,BNB-USD,SOL-USD,DOGE-USD,ADA-USD,TRX-USD,AVAX-USD,SHIB-USD,TON-USD,LINK-USD,"
    "DOT-USD,XLM-USD,BCH-USD,SUI-USD,LTC-USD,PEPE-USD,NEAR-USD,UNI-USD,APT-USD,ICP-USD,ETC-USD,POL-USD,RENDER-USD,"
    "FET-USD,VET-USD,ARB-USD,FIL-USD,ATOM-USD,OP-USD,INJ-USD,IMX-USD,STX-USD,GRT-USD,AAVE-USD,THETA-USD,ALGO-USD,"
    "FTM-USD,RUNE-USD,SAND-USD,MANA-USD,AXS-USD,EGLD-USD,FLOW-USD,XTZ-USD,EOS-USD,GALA-USD,CHZ-USD,CRV-USD,LDO-USD,"
    "MKR-USD,SNX-USD,COMP-USD,DYDX-USD,ENS-USD,1INCH-USD,ZEC-USD,DASH-USD,KAVA-USD,CELO-USD,BAT-USD,ZIL-USD,ENJ-USD"
)

GERARCHIA_MERCATI = {
    "🇺🇸 USA": {
        "S&P 500": ["Large Cap (>10B)", "Tutte (500 titoli)"],
        "NASDAQ (Tutti / Tech)": ["Large Cap (>10B)", "Mid Cap (2B–10B)", "Small Cap (300M–2B)"],
        "NASDAQ 100": ["Large Cap (>10B)"],
        "NYSE (New York Stock Exchange)": ["Large Cap (>10B)", "Mid Cap (2B–10B)", "Small Cap (300M–2B)"],
    },
    "🇮🇹 Italia (Borsa Italiana)": {
        "FTSE MIB": ["Large Cap (>10B)"],
        "FTSE Italia Mid Cap": ["Mid Cap (2B–10B)"],
        "FTSE Italia Small Cap": ["Small Cap (300M–2B)"],
        "Tutte (.MI Completo)": ["Tutte le Cap"],
    },
    "🇪🇺 Europa": {
        "EURO STOXX 50": ["Large Cap (>10B)"],
        "DAX 40 (Germania .DE)": ["Large Cap (>10B)"],
        "CAC 40 (Francia .PA)": ["Large Cap (>10B)"],
        "IBEX 35 (Spagna .MC)": ["Large Cap (>10B)"],
        "AEX 25 (Olanda .AS)": ["Large Cap (>10B)"],
        "Europa Top 300 (Combinato)": ["Large Cap (>10B)"],
    },
    "🪙 Crypto": {
        "TOTAL 1 & 2 (Top 30)": ["Large Cap (>10B)"],
        "TOTAL 3 Altcoins (Rank 31–200)": ["Mid / Small Cap"],
    },
    "📊 Futures & Indici Globali": {
        "Indici Azionari USA (ES, NQ, YM, RTY)": ["Contratti Futures"],
        "Indici Azionari Europa (DAX, STOXX, FTSE MIB)": ["Contratti Futures / Indici"],
        "Metalli & Energia (Oro, Argento, Petrolio, Gas)": ["Contratti Futures"],
        "Obbligazioni & Valute (T-Note, Bund, EUR/USD)": ["Contratti Futures / FX"],
        "Paniere Completo Futures (Tutti)": ["Contratti Futures"],
    },
        "🏭 Settori & ETF Tematici": {
        "USA — Tutti gli 11 Settori SPDR (XLK, XLF, XLC...)": ["ETF Settoriali USA"],
        "USA — Settori Ciclici & Growth (XLK, XLY, XLC, XLF, XLI)": ["ETF Settoriali USA"],
        "USA — Settori Difensivi & Real Asset (XLV, XLP, XLU, XLB, XLRE, XLE)": ["ETF Settoriali USA"],
        "Europa — Settori STOXX 600 (.DE — Banche, Tech, Auto, Difesa...)": ["ETF Settoriali Europa"],
        "Macro & Tematici USA (Semiconduttori, Biotech, Bond, Oro, Difesa)": ["ETF Tematici & Macro"],
    }

}
def _parse_market_cap(val):
    try:
        if val is None or val == "" or str(val).upper() in ("NA", "N/A", "NONE"):
            return 0.0
        s = str(val).replace("$", "").replace(",", "").strip().upper()
        if s.endswith("T"):
            return float(s[:-1]) * 1e12
        if s.endswith("B"):
            return float(s[:-1]) * 1e9
        if s.endswith("M"):
            return float(s[:-1]) * 1e6
        return float(s)
    except Exception:
        return 0.0

@st.cache_data(ttl=86400, show_spinner=False)
def scarica_paniere_universale(macro_mercato, borsa_indice, cap_scelta):
    headers_nq = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://www.nasdaq.com",
        "Referer": "https://www.nasdaq.com/"
    }
    motivo_err = ""

    def _filtra_cap_usa(rows_list):
        out = []
        for r in rows_list:
            sym = str(r.get("symbol", "")).strip()
            if not sym or "^" in sym or "/" in sym or "." in sym or len(sym) > 5:
                continue
            mc = _parse_market_cap(r.get("marketCap", "0"))
            if "Large Cap" in cap_scelta and mc >= 10_000_000_000:
                out.append(sym)
            elif "Mid Cap" in cap_scelta and 2_000_000_000 <= mc < 10_000_000_000:
                out.append(sym)
            elif "Small Cap" in cap_scelta and 300_000_000 <= mc < 2_000_000_000:
                out.append(sym)
            elif "Tutte" in cap_scelta:
                out.append(sym)
        return list(dict.fromkeys(out))

    try:
        # 1. USA — Usa esclusivamente l'endpoint ufficiale NASDAQ Screener
        if "USA" in macro_mercato:
            if borsa_indice == "S&P 500":
                url_sp = "https://api.nasdaq.com/api/screener/stocks?tableonly=true&limit=25&offset=0&download=true"
                res = requests.get(url_sp, headers=headers_nq, timeout=15)
                if res.status_code == 200:
                    rows_all = res.json().get("data", {}).get("rows", [])
                    cand = []
                    for r in rows_all:
                        sym = str(r.get("symbol", "")).strip()
                        if not sym or "^" in sym or "/" in sym or "." in sym or len(sym) > 5:
                            continue
                        mc = _parse_market_cap(r.get("marketCap", "0"))
                        if mc > 0:
                            cand.append((sym, mc))
                    # Top 500 società USA per Market Cap decrescente (S&P 500)
                    cand.sort(key=lambda x: x[1], reverse=True)
                    top_500 = cand[:500]
                    if "Large Cap" in cap_scelta:
                        selezionati = [s for s, mc in top_500 if mc >= 10_000_000_000]
                    else:
                        selezionati = [s for s, _ in top_500]
                    if len(selezionati) > 20:
                        return ",".join(selezionati), f"🌐 Live S&P 500 ({len(selezionati)} titoli)"
                motivo_err = f"HTTP {res.status_code}"

            elif borsa_indice == "NASDAQ 100":
                url_nq100 = "https://api.nasdaq.com/api/screener/stocks?tableonly=true&limit=25&offset=0&download=true"
                res = requests.get(url_nq100, headers=headers_nq, timeout=15)
                if res.status_code == 200:
                    rows_nq = res.json().get("data", {}).get("rows", [])
                    cand_nq = []
                    for r in rows_nq:
                        sym = str(r.get("symbol", "")).strip()
                        if not sym or "^" in sym or "/" in sym or "." in sym or len(sym) > 5:
                            continue
                        mc = _parse_market_cap(r.get("marketCap", "0"))
                        if mc > 0:
                            cand_nq.append((sym, mc))
                    cand_nq.sort(key=lambda x: x[1], reverse=True)
                    nq_syms = [s for s, _ in cand_nq[:100]]
                    if len(nq_syms) >= 50:
                        return ",".join(nq_syms), f"🌐 Live NASDAQ 100 ({len(nq_syms)} titoli)"
                motivo_err = f"HTTP {res.status_code}"

            else:
                exch_param = "&exchange=NASDAQ" if "NASDAQ" in borsa_indice else ("&exchange=NYSE" if "NYSE" in borsa_indice else "")
                url_us = f"https://api.nasdaq.com/api/screener/stocks?tableonly=true&limit=25&offset=0{exch_param}&download=true"
                res = requests.get(url_us, headers=headers_nq, timeout=15)
                if res.status_code == 200:
                    selezionati = _filtra_cap_usa(res.json().get("data", {}).get("rows", []))
                    if len(selezionati) > 15:
                        return ",".join(selezionati), f"🌐 Live {borsa_indice} ({len(selezionati)} titoli)"
                motivo_err = f"HTTP {res.status_code}"

        # 2. ITALIA — Screener Ufficiale Yahoo Finance integrato in yfinance (Zero blocchi)
        elif "Italia" in macro_mercato:
            q_it = yf.EquityQuery("and", [
                yf.EquityQuery("eq", ["region", "it"]),
                yf.EquityQuery("eq", ["exchange", "MIL"])
            ])
            res_it = yf.screen(q_it, size=250, sortField="intradaymarketcap", sortAsc=False)
            quotes_it = res_it.get("quotes", []) if isinstance(res_it, dict) else []
            titoli_mi = []
            for q in quotes_it:
                sym = str(q.get("symbol", "")).strip()
                mc = float(q.get("marketCap", 0) or 0)
                if sym.endswith(".MI"):
                    titoli_mi.append((sym, mc))

            if borsa_indice == "FTSE MIB":
                selezionati = [s for s, _ in titoli_mi[:40]]
            elif borsa_indice == "FTSE Italia Mid Cap":
                selezionati = [s for s, _ in titoli_mi[40:100]]
            elif borsa_indice == "FTSE Italia Small Cap":
                selezionati = [s for s, mc in titoli_mi[100:] if mc >= 30_000_000]
            else:
                selezionati = [s for s, _ in titoli_mi]

            selezionati = list(dict.fromkeys(selezionati))
            return ",".join(selezionati), f"🌐 Live Yahoo Screener Italia ({len(selezionati)} titoli .MI)"

        # 3. EUROPA — Screener Ufficiale Yahoo Finance integrato in yfinance
        elif "Europa" in macro_mercato:
            cfg_eu = {
                "DAX 40 (Germania .DE)": ("de", "GER", ".DE", 40),
                "CAC 40 (Francia .PA)": ("fr", "PAR", ".PA", 40),
                "IBEX 35 (Spagna .MC)": ("es", "MCE", ".MC", 35),
                "AEX 25 (Olanda .AS)": ("nl", "AMS", ".AS", 25),
            }
            if borsa_indice in cfg_eu:
                reg, exch_yf, suffisso, top_n = cfg_eu[borsa_indice]
                q_eu = yf.EquityQuery("and", [
                    yf.EquityQuery("eq", ["region", reg]),
                    yf.EquityQuery("eq", ["exchange", exch_yf])
                ])
                res_eu = yf.screen(q_eu, size=top_n + 20, sortField="intradaymarketcap", sortAsc=False)
                quotes_eu = res_eu.get("quotes", []) if isinstance(res_eu, dict) else []
                selezionati = [
                    str(q.get("symbol", "")).strip()
                    for q in quotes_eu
                    if str(q.get("symbol", "")).strip().endswith(suffisso)
                ]
                selezionati = list(dict.fromkeys(selezionati))[:top_n]
                return ",".join(selezionati), f"🌐 Live Yahoo Screener {borsa_indice} ({len(selezionati)} titoli)"
            else:
                combinati = []
                for reg, exch_yf, suffisso, top_n in [
                    ("de", "GER", ".DE", 25),
                    ("fr", "PAR", ".PA", 25),
                    ("nl", "AMS", ".AS", 15),
                    ("es", "MCE", ".MC", 15),
                    ("it", "MIL", ".MI", 15),
                ]:
                    q_m = yf.EquityQuery("and", [
                        yf.EquityQuery("eq", ["region", reg]),
                        yf.EquityQuery("eq", ["exchange", exch_yf])
                    ])
                    res_m = yf.screen(q_m, size=top_n + 5, sortField="intradaymarketcap", sortAsc=False)
                    for q in (res_m.get("quotes", []) if isinstance(res_m, dict) else []):
                        sym = str(q.get("symbol", "")).strip()
                        if sym.endswith(suffisso):
                            combinati.append((sym, float(q.get("marketCap", 0) or 0)))
                combinati.sort(key=lambda x: x[1], reverse=True)
                limite_eu = 50 if "50" in borsa_indice else 100
                selezionati = list(dict.fromkeys([s for s, _ in combinati]))[:limite_eu]
                return ",".join(selezionati), f"🌐 Live Yahoo Screener {borsa_indice} ({len(selezionati)} titoli)"

        # 4. CRYPTO (Endpoint Ufficiale CoinPaprika Tickers — Top 2.000 per Market Cap, Zero API Key)
        elif "Crypto" in macro_mercato:
            stable = {
                "USDT", "USDC", "DAI", "FDUSD", "TUSD", "USDE", "BUSD", "USDS",
                "PYUSD", "FRAX", "USDD", "EUR", "AEUR", "EURI", "WBTC", "STETH", "WSTETH",
                "CBBTC", "USD1", "USYC", "RLUSD"
            }
            url_cp = "https://api.coinpaprika.com/v1/tickers"
            res_cp = requests.get(url_cp, headers={"Accept": "application/json"}, timeout=15)
            if res_cp.status_code == 200:
                dati_cp = res_cp.json()
                # Ordina per rank ufficiale (1 = Bitcoin, 2 = Ethereum, ecc.) ed esclude stablecoin/wrapped
                dati_cp.sort(key=lambda x: int(x.get("rank") or 999999))
                coins = []
                for c in dati_cp:
                    sym = str(c.get("symbol", "")).strip().upper()
                    if sym and sym not in stable and sym.isalnum():
                        coins.append(f"{sym}-USD")
                coins = list(dict.fromkeys(coins))

                if len(coins) >= 50:
                    if "TOTAL 1 & 2" in borsa_indice:
                        lista_c = coins[:30]
                    else:
                        # TOTAL 3: tutte le Altcoins dal rank #31 al #280
                        lista_c = coins[30:280]
                    return ",".join(lista_c), f"🌐 Live CoinPaprika API ({len(lista_c)} crypto)"
            motivo_err = f"CP HTTP {res_cp.status_code}"
        # 5. FUTURES & INDICI GLOBALI (Contratti Continui Yahoo Finance)
        elif "Futures" in macro_mercato:
            mappa_fut = {
                "Indici Azionari USA (ES, NQ, YM, RTY)": "ES=F,NQ=F,YM=F,RTY=F,^GSPC,^NDX,^DJI,^RUT",
                "Indici Azionari Europa (DAX, STOXX, FTSE MIB)": "^GDAXI,^STOXX50E,FTSEMIB.MI,^FCHI,^IBEX,^AEX",
                "Metalli & Energia (Oro, Argento, Petrolio, Gas)": "GC=F,SI=F,HG=F,PL=F,CL=F,BZ=F,NG=F,RB=F",
                "Obbligazioni & Valute (T-Note, Bund, EUR/USD)": "ZB=F,ZN=F,ZF=F,ZT=F,EURUSD=X,JPY=X,GBPUSD=X,DX-Y.NYB",
            }
            if borsa_indice in mappa_fut:
                lista_f = mappa_fut[borsa_indice]
            else:
                lista_f = ",".join(dict.fromkeys(",".join(mappa_fut.values()).split(",")))
            return lista_f, f"🌐 Listino Futures & Indici ({len(lista_f.split(','))} strumenti)"
        # 6. SETTORI AZIONARI USA, EUROPA & ETF MACRO/TEMATICI
        elif "Settori" in macro_mercato:
            mappa_settori = {
                "USA — Tutti gli 11 Settori SPDR (XLK, XLF, XLC...)": "XLK,XLF,XLC,XLV,XLY,XLP,XLE,XLI,XLB,XLU,XLRE",
                "USA — Settori Ciclici & Growth (XLK, XLY, XLC, XLF, XLI)": "XLK,XLY,XLC,XLF,XLI",
                "USA — Settori Difensivi & Real Asset (XLV, XLP, XLU, XLB, XLRE, XLE)": "XLV,XLP,XLU,XLB,XLRE,XLE",
                "Europa — Settori STOXX 600 (.DE — Banche, Tech, Auto, Difesa...)": "EXV1.DE,EXV3.DE,EXV4.DE,EXV5.DE,EXV6.DE,EXH1.DE,EXH4.DE,EXH5.DE,EXH9.DE,EXI5.DE",
                "Macro & Tematici USA (Semiconduttori, Biotech, Bond, Oro, Difesa)": "SMH,SOXX,XBI,ITA,KRE,XHB,TLT,HYG,GLD,SLV,URA",
            }
            lista_s = mappa_settori.get(borsa_indice, "XLK,XLF,XLC,XLV,XLY,XLP,XLE,XLI,XLB,XLU,XLRE")
            return lista_s, f"🌐 Listino ETF Settoriali & Tematici ({len(lista_s.split(','))} ETF)"


    except Exception as ex:
        motivo_err = str(ex)[:40]

    info_extra = f" ({motivo_err})" if motivo_err else ""
    if "Italia" in macro_mercato:
        return FALLBACK_ITA, f"📋 Listino Italia ({len(FALLBACK_ITA.split(','))} titoli .MI){info_extra}"
    if "Europa" in macro_mercato:
        return FALLBACK_EU, f"📋 Listino Europa ({len(FALLBACK_EU.split(','))} titoli){info_extra}"
    if "Crypto" in macro_mercato:
        all_c = FALLBACK_CRYPTO.split(",")
        sub_c = all_c[:25] if "TOTAL 1 & 2" in borsa_indice else all_c[25:]
        return ",".join(sub_c), f"📋 Listino Crypto ({len(sub_c)} asset){info_extra}"
    return FALLBACK_USA, f"📋 Listino USA ({len(FALLBACK_USA.split(','))} titoli){info_extra}"

NOMI_STRUMENTI_NOTI = {
    "ES=F": "E-Mini S&P 500 Future",
    "NQ=F": "E-Mini Nasdaq-100 Future",
    "YM=F": "Mini Dow Jones ($5) Future",
    "RTY=F": "E-Mini Russell 2000 Future",
    "^GSPC": "Indice S&P 500 (Cash)",
    "^NDX": "Indice Nasdaq-100 (Cash)",
    "^DJI": "Indice Dow Jones Industrial",
    "^RUT": "Indice Russell 2000",
    "^GDAXI": "Indice DAX 40 (Germania)",
    "^STOXX50E": "Indice EURO STOXX 50",
    "FTSEMIB.MI": "Indice FTSE MIB (Italia)",
    "^FCHI": "Indice CAC 40 (Francia)",
    "^IBEX": "Indice IBEX 35 (Spagna)",
    "^AEX": "Indice AEX 25 (Olanda)",
    "GC=F": "Oro (Gold Future)",
    "SI=F": "Argento (Silver Future)",
    "HG=F": "Rame (Copper Future)",
    "PL=F": "Platino (Platinum Future)",
    "CL=F": "Petrolio WTI (Crude Oil)",
    "BZ=F": "Petrolio Brent (Brent Crude)",
    "NG=F": "Gas Naturale (Natural Gas)",
    "RB=F": "Benzina RBOB (Gasoline)",
    "ZB=F": "US Treasury Bond 30Y",
    "ZN=F": "US Treasury Note 10Y",
    "ZF=F": "US Treasury Note 5Y",
    "ZT=F": "US Treasury Note 2Y",
    "EURUSD=X": "Cambio EUR / USD",
    "JPY=X": "Cambio USD / JPY",
    "GBPUSD=X": "Cambio GBP / USD",
    "DX-Y.NYB": "US Dollar Index (DXY)",    
    # 11 Settori USA (SPDR)
    "XLK": "USA — Tecnologia (Technology Select SPDR)",
    "XLF": "USA — Finanziari (Financial Select SPDR)",
    "XLC": "USA — Comunicazione & Media (Comm. Services SPDR)",
    "XLV": "USA — Sanità & Pharma (Health Care Select SPDR)",
    "XLY": "USA — Consumi Discrezionali (Consumer Discret. SPDR)",
    "XLP": "USA — Beni di Prima Necessità (Consumer Staples SPDR)",
    "XLE": "USA — Energia & Petrolio (Energy Select SPDR)",
    "XLI": "USA — Industriali & Difesa (Industrial Select SPDR)",
    "XLB": "USA — Materiali di Base (Materials Select SPDR)",
    "XLU": "USA — Utility & Energia Elettrica (Utilities Select SPDR)",
    "XLRE": "USA — Immobiliare & REIT (Real Estate Select SPDR)",
    # Settori Europa (iShares STOXX Europe 600 Xetra .DE)
    "EXV1.DE": "Europa — Banche (STOXX Europe 600 Banks)",
    "EXV3.DE": "Europa — Tecnologia (STOXX Europe 600 Tech)",
    "EXV4.DE": "Europa — Sanità & Pharma (STOXX Europe 600 Health)",
    "EXV5.DE": "Europa — Auto & Componentistica (STOXX Europe 600 Auto)",
    "EXV6.DE": "Europa — Risorse di Base & Minerari (STOXX 600 Basic Res.)",
    "EXH1.DE": "Europa — Petrolio & Gas (STOXX Europe 600 Oil & Gas)",
    "EXH4.DE": "Europa — Beni Industriali (STOXX Europe 600 Industrial)",
    "EXH5.DE": "Europa — Assicurazioni (STOXX Europe 600 Insurance)",
    "EXH9.DE": "Europa — Utility & Energia (STOXX Europe 600 Utilities)",
    "EXI5.DE": "Europa — Telecomunicazioni (STOXX Europe 600 Telecom)",
    # ETF Macro & Tematici USA
    "SMH": "Semiconduttori (VanEck Semiconductor ETF)",
    "SOXX": "Semiconduttori PHLX (iShares Semiconductor ETF)",
    "XBI": "Biotecnologie (SPDR S&P Biotech ETF)",
    "ITA": "Aerospazio & Difesa (iShares US Aerospace & Defense)",
    "KRE": "Banche Regionali USA (SPDR S&P Regional Banking)",
    "XHB": "Costruzioni & Immobiliare (SPDR S&P Homebuilders)",
    "TLT": "Treasury USA 20+ Anni (iShares 20+ Year Treasury Bond)",
    "HYG": "Obbligazioni High Yield (iShares iBoxx High Yield)",
    "GLD": "Oro Fisico Spot (SPDR Gold Shares)",
    "SLV": "Argento Fisico Spot (iShares Silver Trust)",
    "URA": "Uranio & Nucleare (Global X Uranium ETF)",
}

@st.cache_data(ttl=86400, show_spinner=False)
def _ottieni_descrizione_ticker(simbolo):
    if simbolo in NOMI_STRUMENTI_NOTI:
        return NOMI_STRUMENTI_NOTI[simbolo]
    try:
        info = yf.Ticker(simbolo).fast_info
        nome = getattr(info, "shortName", None) or getattr(info, "longName", None)
        if not nome:
            info_dict = yf.Ticker(simbolo).info
            nome = info_dict.get("shortName") or info_dict.get("longName")
        if nome:
            return str(nome).strip()
    except Exception:
        pass
    return simbolo.replace("-USD", " (Crypto)").replace(".MI", " (Milano)")


@st.cache_data(ttl=1800, show_spinner=False)
def calcola_stats_drawdown_paniere(lista_tickers, periodo_storico="5y", benchmark_ticker="SPY"):
    risultati_dd = []
    record_mensili = []

    bench_close = pd.Series(dtype=float)
    try:
        df_bm = yf.download(
            tickers=benchmark_ticker,
            period=periodo_storico,
            interval="1d",
            auto_adjust=False,
            multi_level_index=False,
            progress=False
        )
        if df_bm is not None and not df_bm.empty:
            df_bm.columns = [str(c).strip() for c in df_bm.columns]
            bench_close = df_bm["Close"].astype(float).dropna()
    except Exception:
        bench_close = pd.Series(dtype=float)

    def _estrai_df_dd(df_raw, simbolo):
        if df_raw is None or df_raw.empty:
            return pd.DataFrame()
        if isinstance(df_raw.columns, pd.MultiIndex):
            if simbolo not in df_raw.columns.get_level_values(0):
                return pd.DataFrame()
            return df_raw[simbolo].dropna(subset=["Close", "High", "Low"])
        return df_raw.dropna(subset=["Close", "High", "Low"])

    for i in range(0, len(lista_tickers), 25):
        blocco = lista_tickers[i:i + 25]
        try:
            df_batch = yf.download(
                tickers=blocco,
                period=periodo_storico,
                interval="1d",
                group_by="ticker",
                auto_adjust=False,
                threads=False,
                progress=False
            )
        except Exception:
            df_batch = pd.DataFrame()

        for tk in blocco:
            df_t = _estrai_df_dd(df_batch, tk)
            if len(df_t) < 60:
                continue

            desc_nome = _ottieni_descrizione_ticker(tk)
            close_s = df_t["Close"].astype(float)
            high_s = df_t["High"].astype(float)
            low_s = df_t["Low"].astype(float)
            vol_s = df_t["Volume"].astype(float) if "Volume" in df_t.columns else pd.Series(0.0, index=df_t.index)

            # 1. Flussi Istituzionali: Chaikin Money Flow (CMF 20) & RVOL (5gg vs 20gg)
            hl_range = (high_s - low_s).replace(0, np.nan)
            mf_mult = ((close_s - low_s) - (high_s - close_s)) / hl_range
            mf_vol = mf_mult.fillna(0.0) * vol_s
            vol_sum20 = vol_s.rolling(20).sum().replace(0, np.nan)
            cmf_20 = float((mf_vol.rolling(20).sum() / vol_sum20).iloc[-1]) if vol_s.sum() > 0 else 0.0
            if np.isnan(cmf_20):
                cmf_20 = 0.0

            vol_5d = float(vol_s.tail(5).mean()) if vol_s.sum() > 0 else 0.0
            vol_20d = float(vol_s.tail(20).mean()) if vol_s.sum() > 0 else 0.0
            rvol_5d = round(vol_5d / vol_20d, 2) if vol_20d > 0 else 1.0

            # 2. Forza Relativa (RS) vs Benchmark
            rs_1m_pct = 0.0
            rs_3m_pct = 0.0
            rs_sopra_ema = False
            if not bench_close.empty and tk != benchmark_ticker:
                bm_aligned = bench_close.reindex(close_s.index).ffill().bfill()
                if len(bm_aligned) >= 65 and float(bm_aligned.iloc[-1]) > 0:
                    rs_line = close_s / bm_aligned.replace(0, np.nan)
                    rs_ema20 = rs_line.ewm(span=20, adjust=False).mean()
                    rs_sopra_ema = bool(rs_line.iloc[-1] > rs_ema20.iloc[-1])

                    ret_tk_1m = (close_s.iloc[-1] / close_s.iloc[-22] - 1.0) * 100.0
                    ret_bm_1m = (bm_aligned.iloc[-1] / bm_aligned.iloc[-22] - 1.0) * 100.0
                    rs_1m_pct = round(float(ret_tk_1m - ret_bm_1m), 2)

                    ret_tk_3m = (close_s.iloc[-1] / close_s.iloc[-64] - 1.0) * 100.0
                    ret_bm_3m = (bm_aligned.iloc[-1] / bm_aligned.iloc[-64] - 1.0) * 100.0
                    rs_3m_pct = round(float(ret_tk_3m - ret_bm_3m), 2)

            # 3. Drawdown & Cicli Storici
            roll_peak = close_s.cummax()
            dd_series = ((close_s - roll_peak) / roll_peak) * 100.0

            cicli_info = []
            mese_durate = {m: [] for m in range(1, 13)}
            in_dd = False
            start_idx = 0
            min_dd_ciclo = 0.0
            mese_min_ciclo = 1

            dd_vals = dd_series.values
            mesi_idx = pd.to_datetime(df_t.index).month

            for k in range(len(dd_vals)):
                val_d = float(dd_vals[k])
                if val_d < -0.5:
                    if not in_dd:
                        in_dd = True
                        start_idx = k
                        min_dd_ciclo = val_d
                        mese_min_ciclo = int(mesi_idx[k])
                    elif val_d < min_dd_ciclo:
                        min_dd_ciclo = val_d
                        mese_min_ciclo = int(mesi_idx[k])
                else:
                    if in_dd:
                        dur_gg = k - start_idx
                        if dur_gg >= 2 and min_dd_ciclo <= -2.0:
                            cicli_info.append((min_dd_ciclo, dur_gg))
                            mese_durate[mese_min_ciclo].append(dur_gg)
                        in_dd = False

            df_tmp_m = pd.DataFrame({"Mese": mesi_idx, "DD": dd_vals})
            for m_num in range(1, 13):
                sub_m = df_tmp_m[df_tmp_m["Mese"] == m_num]["DD"]
                if not sub_m.empty:
                    rec_gg = float(np.mean(mese_durate[m_num])) if len(mese_durate[m_num]) > 0 else np.nan
                    record_mensili.append({
                        "Mese_Num": m_num,
                        "DD_Medio": float(sub_m.mean()),
                        "DD_Peggiore": float(sub_m.min()),
                        "Giorni_Recupero": rec_gg
                    })
            dd_attuale = float(dd_series.iloc[-1])
            max_dd = float(dd_series.min())
            dd_mediano = float(dd_series.median())
            dd_p75 = float(np.percentile(dd_series, 25))
            dd_p90 = float(np.percentile(dd_series, 10))
            severita_pct = float((dd_series >= dd_attuale).mean() * 100.0)
            ulcer_idx = float(np.sqrt(np.mean(np.square(dd_series))))

            sotto_picco = (close_s < roll_peak).values
            giorni_uw = 0
            for flag in reversed(sotto_picco):
                if flag:
                    giorni_uw += 1
                else:
                    break

            soglia_simile = min(-2.0, dd_attuale * 0.6)
            cicli_simili = [dur for prof, dur in cicli_info if prof <= soglia_simile]
            if not cicli_simili:
                cicli_simili = [dur for _, dur in cicli_info]

            durata_media_rec = int(round(np.mean(cicli_simili))) if cicli_simili else 0
            durata_max_rec = int(max(cicli_simili)) if cicli_simili else 0
            gg_stimati_mancanti = max(0, durata_media_rec - giorni_uw) if dd_attuale < -0.5 else 0

            fwd_60 = ((close_s.shift(-60) - close_s) / close_s) * 100.0
            fwd_90 = ((close_s.shift(-90) - close_s) / close_s) * 100.0
            mask_zona_dd = dd_series <= dd_p75
            ret_60_post = float(fwd_60[mask_zona_dd].dropna().mean()) if mask_zona_dd.sum() > 5 else np.nan
            ret_90_post = float(fwd_90[mask_zona_dd].dropna().mean()) if mask_zona_dd.sum() > 5 else np.nan
            leva_sicura = round(min(10.0, 50.0 / max(5.0, abs(dd_p90))), 1)

            # Punteggio Smart Money (0-100)
            score_soldi = 0.0
            if rs_sopra_ema:
                score_soldi += 35.0
            if rs_1m_pct > 0:
                score_soldi += min(25.0, rs_1m_pct * 3.0)
            if cmf_20 > 0:
                score_soldi += min(25.0, cmf_20 * 100.0)
            if rvol_5d > 1.0:
                score_soldi += min(15.0, (rvol_5d - 1.0) * 30.0)
            score_soldi = round(max(0.0, min(100.0, score_soldi)), 1)

            if rs_sopra_ema and cmf_20 > 0.05 and rs_1m_pct > 0:
                flusso_lbl = "💰 FORTE INGRESSO SOLDI"
            elif rs_sopra_ema and (cmf_20 > 0 or rs_1m_pct > 0):
                flusso_lbl = "🟢 ACCUMULO IN CORSO"
            elif not rs_sopra_ema and cmf_20 < -0.05:
                flusso_lbl = "🔴 DEFLUSSO / VENDITE"
            else:
                flusso_lbl = "⚪ NEUTRALE"

            if severita_pct < 50.0 and rs_sopra_ema and rs_1m_pct > 0:
                stato_dd = "🏆 LEADER RESILIENTE"
            elif severita_pct >= 65.0 and rs_sopra_ema:
                stato_dd = "🟢 ACCUMULO SU CALO"
            elif severita_pct < 50.0 and not rs_sopra_ema and rs_1m_pct < -2.0:
                stato_dd = "🟠 DEBOLEZZA NASCOSTA"
            elif severita_pct >= 65.0 and not rs_sopra_ema:
                stato_dd = "🔴 COLTELLO CHE CADE"
            else:
                stato_dd = "🔵 IN LINEA"

            risultati_dd.append({
                "Ticker": tk,
                "Descrizione": desc_nome,
                "Prezzo": round(float(close_s.iloc[-1]), 4 if "-USD" in tk or "=X" in tk else 2),
                "Flusso Capitali": flusso_lbl,
                "Score Smart Money": score_soldi,
                "CMF (20g)": round(cmf_20, 2),
                "RVOL (5g)": f"{rvol_5d:.2f}x",
                "DD Attuale %": round(dd_attuale, 2),
                "Severità Storica (Pct)": round(severita_pct, 1),
                f"RS 1M vs {benchmark_ticker} %": rs_1m_pct,
                f"RS 3M vs {benchmark_ticker} %": rs_3m_pct,
                "Regime Drawdown + RS": stato_dd,
                "DD Mediano %": round(dd_mediano, 2),
                "DD 90° Pct %": round(dd_p90, 2),
                "Max DD Storico %": round(max_dd, 2),
                "Ulcer Index": round(ulcer_idx, 2),
                "Giorni Underwater": int(giorni_uw),
                "Recupero Storico Medio (gg)": durata_media_rec,
                "Recupero Max Storico (gg)": durata_max_rec,
                "Giorni Stimati al Recupero": gg_stimati_mancanti,
                "Ret. Medio 60g Post-DD %": round(ret_60_post, 2) if not np.isnan(ret_60_post) else None,
                "Ret. Medio 90g Post-DD %": round(ret_90_post, 2) if not np.isnan(ret_90_post) else None,
                "Leva Max Sicura": f"{leva_sicura}x",
            })

    df_titoli_out = pd.DataFrame(risultati_dd)
    if record_mensili:
        nomi_mesi = {
            1: "01 - Gennaio", 2: "02 - Febbraio", 3: "03 - Marzo", 4: "04 - Aprile",
            5: "05 - Maggio", 6: "06 - Giugno", 7: "07 - Luglio", 8: "08 - Agosto",
            9: "09 - Settembre", 10: "10 - Ottobre", 11: "11 - Novembre", 12: "12 - Dicembre"
        }
        df_m_raw = pd.DataFrame(record_mensili)
        df_mesi_out = df_m_raw.groupby("Mese_Num", as_index=False).agg(
            DD_Medio_Pct=("DD_Medio", "mean"),
            DD_Peggiore_Pct=("DD_Peggiore", "min"),
            Giorni_Medi_Recupero=("Giorni_Recupero", "mean")
        )
        df_mesi_out["Mese"] = df_mesi_out["Mese_Num"].map(nomi_mesi)
        df_mesi_out["DD_Medio_Pct"] = df_mesi_out["DD_Medio_Pct"].round(2)
        df_mesi_out["DD_Peggiore_Pct"] = df_mesi_out["DD_Peggiore_Pct"].round(2)
        df_mesi_out["Giorni_Medi_Recupero"] = df_mesi_out["Giorni_Medi_Recupero"].fillna(0).round(0).astype(int)
        df_mesi_out = df_mesi_out[["Mese", "DD_Medio_Pct", "DD_Peggiore_Pct", "Giorni_Medi_Recupero"]].sort_values(by="DD_Medio_Pct", ascending=True).reset_index(drop=True)
    else:
        df_mesi_out = pd.DataFrame()

    return df_titoli_out, df_mesi_out

def invia_messaggio_telegram_sbloccato(chat_id, testo_messaggio):
    if not BOT_TOKEN:
        return False
    payload = {"chat_id": int(chat_id), "text": str(testo_messaggio), "parse_mode": "HTML", "disable_web_page_preview": False}
    try:
        # PROTEZIONE: URL composto dinamicamente usando la variabile d'ambiente
        url_pulito = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        res = requests.post(url_pulito, data=json.dumps(payload), headers=TESTA_INTERNET, timeout=12)
        return res.status_code == 200
    except Exception:
        return False

def calc_vp(df, div=200):
    if df.empty: return None, None, None, [], []
    p_min, p_max = float(df['Low'].min()), float(df['High'].max())
    if p_max - p_min <= 0: return p_min, p_min, p_min, [], []
    bins = np.linspace(p_min, p_max, div + 1)
    vols = np.zeros(div)
    highs, lows, volumes = df['High'].values, df['Low'].values, df['Volume'].values
    for h, l, v in zip(highs, lows, volumes):
        if v <= 0 or h == l: continue
        mask = (bins[1:] >= l) & (bins[:-1] <= h)
        vols[mask] += v / max(1, np.sum(mask))
    prices = [float((bins[i] + bins[i+1]) / 2) for i in range(div)]
    vols_list = vols.tolist()
    poc_idx = vols_list.index(max(vols_list))
    poc = prices[poc_idx]
    v_total, v_target = sum(vols_list), sum(vols_list) * 0.70
    v_current, idx_b, idx_a = vols_list[poc_idx], poc_idx, poc_idx
    while v_current < v_target:
        v_s = vols_list[idx_b - 1] if idx_b > 0 else 0
        v_p = vols_list[idx_a + 1] if idx_a < div - 1 else 0
        if v_s == 0 and v_p == 0: break
        if v_s >= v_p: idx_b -= 1; v_current += v_s
        else: idx_a += 1; v_current += v_p
    return poc, prices[min(div - 1, idx_a)], prices[max(0, idx_b)], prices, vols_list
    
def applica_crosshair_tv(fig, height=None, hovermode="x", sync_all_x=True):
    layout_upd = dict(
        hovermode=hovermode,
        spikedistance=-1,
        hoverdistance=-1,
    )
    if height is not None:
        layout_upd["height"] = height
    fig.update_layout(**layout_upd)

    x_upd = dict(
        showspikes=True,
        spikemode="across",
        spikesnap="cursor",
        spikedash="dash",
        spikecolor="rgba(148, 163, 184, 0.85)",
        spikethickness=1,
    )
    if sync_all_x:
        x_upd["matches"] = "x"

    fig.update_xaxes(**x_upd)
    fig.update_yaxes(
        showspikes=True,
        spikemode="across+toaxis",
        spikesnap="cursor",
        spikedash="dash",
        spikecolor="rgba(148, 163, 184, 0.85)",
        spikethickness=1,
    )
    return fig


@st.cache_data(ttl=1800, show_spinner=False)
def scansiona_poc_paniere(lista_tickers, timeframe="1d", giorni_recenti=90):
    risultati = []
    for i in range(0, len(lista_tickers), 25):
        blocco = lista_tickers[i:i + 25]
        try:
            df_batch = yf.download(
                tickers=blocco,
                period="max",
                interval=timeframe,
                group_by="ticker",
                auto_adjust=False,
                threads=False,
                progress=False
            )
        except Exception:
            continue

        for tk in blocco:
            try:
                if isinstance(df_batch.columns, pd.MultiIndex):
                    if tk not in df_batch.columns.get_level_values(0):
                        continue
                    df_t = df_batch[tk].dropna(subset=["Close", "High", "Low", "Volume"])
                else:
                    df_t = df_batch.dropna(subset=["Close", "High", "Low", "Volume"])

                if len(df_t) < 30:
                    continue

                close_s = df_t["Close"].astype(float)
                high_s = df_t["High"].astype(float)
                p_att = float(close_s.iloc[-1])
                ath = float(high_s.max())
                d_ath = high_s.idxmax()
                dd_ath = ((p_att - ath) / ath) * 100.0 if ath > 0 else 0.0

                p1, _, _, _, _ = calc_vp(df_t, div=100)
                df_ath = df_t.loc[d_ath:]
                if len(df_ath) < 10:
                    df_ath = df_t.tail(15)
                p2, _, _, _, _ = calc_vp(df_ath, div=80)
                p3, _, _, _, _ = calc_vp(df_t.tail(giorni_recenti), div=80)

                if None in (p1, p2, p3):
                    continue

                d1 = ((p_att - p1) / p1) * 100.0
                d2 = ((p_att - p2) / p2) * 100.0
                d3 = ((p_att - p3) / p3) * 100.0

                sopra_tutti = (p_att >= p1) and (p_att >= p2) and (p_att >= p3)
                sotto_tutti = (p_att < p1) and (p_att < p2) and (p_att < p3)
                regime = "🟢 SOPRA TUTTI I 3 POC" if sopra_tutti else ("🔴 SOTTO TUTTI I 3 POC" if sotto_tutti else "🟡 MISTO / TRANSIZIONE")

                dec = 4 if "-USD" in tk or "=X" in tk else 2
                risultati.append({
                    "Ticker": tk,
                    "Prezzo": round(p_att, dec),
                    "DD ATH %": round(dd_ath, 2),
                    "POC Storico": round(p1, dec),
                    "Dist. Storico %": round(d1, 2),
                    "POC ATH": round(p2, dec),
                    "Dist. ATH %": round(d2, 2),
                    "POC Recente": round(p3, dec),
                    "Dist. Recente %": round(d3, 2),
                    "Regime 3-POC": regime
                })
            except Exception:
                continue

    return pd.DataFrame(risultati)

@st.cache_data(ttl=1800, show_spinner=False)
def analizza_analoghi_storici_dd(df_det, dd_attuale, tolleranza_dd=3.5):
    if df_det is None or len(df_det) < 100 or dd_attuale >= -2.0:
        return pd.DataFrame()

    c = df_det["Close"].astype(float)
    h = df_det["High"].astype(float)
    l = df_det["Low"].astype(float)
    o = df_det["Open"].astype(float)

    peak = c.cummax()
    dd_s = ((c - peak) / peak) * 100.0

    # Calcolo Z-Score (50) & SMA 9 sull'intero storico
    n_z = 50
    x_z = np.arange(n_z)
    sx, sx2 = x_z.sum(), (x_z**2).sum()
    den_z = n_z * sx2 - (sx**2)
    sy = c.rolling(window=n_z).sum()
    sy2 = (c**2).rolling(window=n_z).sum()
    xy_c = np.convolve(c.values, x_z[::-1], mode="valid")
    sxy = pd.Series(np.nan, index=c.index)
    sxy.iloc[n_z - 1:] = xy_c
    m_z = (n_z * sxy - sx * sy) / den_z
    q_z = (sx2 * sy - sx * sxy) / den_z
    p_teo = m_z * n_z + q_z
    mx, vx = sx / n_z, sx2 / n_z - ((sx / n_z)**2)
    my, vy = sy / n_z, sy2 / n_z - ((sy / n_z)**2)
    cov_z = sxy / n_z - (mx * my)
    std_res = np.sqrt(np.clip(vy - (2 * m_z * cov_z) + (m_z**2 * vx), 1e-5, None))
    z_s = ((c - p_teo) / std_res).fillna(0.0)
    z_ma9 = z_s.rolling(9).mean().fillna(0.0)

    # Esclude gli ultimi 45 giorni per evitare di includere il ciclo attuale
    limite_ricerca = len(df_det) - 45
    episodi = []
    ultimo_idx = -999

    for i in range(60, limite_ricerca):
        val_dd = float(dd_s.iloc[i])
        # Verifica se in quel punto il drawdown era nella stessa fascia di quello attuale
        if abs(val_dd - dd_attuale) <= tolleranza_dd and (i - ultimo_idx) >= 40:
            # Cerca il punto di minimo locale nei 15 giorni intorno all'evento
            finestra_min = dd_s.iloc[max(0, i - 5):min(limite_ricerca, i + 15)]
            idx_min_dt = finestra_min.idxmin()
            pos_min = df_det.index.get_loc(idx_min_dt)

            if pos_min >= limite_ricerca or (pos_min - ultimo_idx) < 40:
                continue

            ultimo_idx = pos_min
            p_min = float(c.iloc[pos_min])
            dd_min_ep = float(dd_s.iloc[pos_min])

            # 1. Comportamento successivo a 30g e 60g di borsa
            p_30g = float(c.iloc[min(len(df_det) - 1, pos_min + 30)])
            p_60g = float(c.iloc[min(len(df_det) - 1, pos_min + 60)])
            ret_30g = ((p_30g - p_min) / p_min) * 100.0
            ret_60g = ((p_60g - p_min) / p_min) * 100.0
            esito_str = "🟢 RISALITO" if ret_60g > 3.0 else ("🔴 SCESO ANCORA" if ret_60g < -3.0 else "🟡 LATERALE")

            # 2. Posizione del POC Storico esistente fino a quella data (Point-in-Time)
            poc_pit, _, _, _, _ = calc_vp(df_det.iloc[:pos_min + 1], div=80)
            if poc_pit and poc_pit > 0:
                dist_poc_pit = ((p_min - poc_pit) / poc_pit) * 100.0
                if abs(dist_poc_pit) <= 2.5:
                    pos_poc_str = f"🎯 SUL POC ({dist_poc_pit:+.1f}%)"
                elif dist_poc_pit > 2.5:
                    pos_poc_str = f"🟢 Sopra POC ({dist_poc_pit:+.1f}%)"
                else:
                    pos_poc_str = f"🔴 Sotto POC ({dist_poc_pit:+.1f}%)"
            else:
                poc_pit = 0.0
                pos_poc_str = "N/D"

            # 3. Candela che ha rotto il pattern di bottom (rottura max ultimi 10gg entro 20 sedute)
            res_bottom = float(h.iloc[max(0, pos_min - 10):pos_min + 1].max())
            candela_brk = "Nessuna rottura (20g)"
            data_brk_str = "—"
            for k in range(pos_min + 1, min(len(df_det), pos_min + 21)):
                if float(c.iloc[k]) > res_bottom:
                    o_k, h_k, l_k, c_k = float(o.iloc[k]), float(h.iloc[k]), float(l.iloc[k]), float(c.iloc[k])
                    rng_k = max(1e-6, h_k - l_k)
                    body_pct = ((c_k - o_k) / rng_k) * 100.0
                    low_wick_pct = ((min(o_k, c_k) - l_k) / rng_k) * 100.0
                    data_brk_str = pd.to_datetime(df_det.index[k]).strftime("%d/%m/%Y")
                    if body_pct >= 70.0:
                        candela_brk = f"🔥 Marubozu Bull ({body_pct:.0f}%)"
                    elif low_wick_pct >= 50.0:
                        candela_brk = f"🔨 Hammer / Pinbar"
                    else:
                        candela_brk = f"🕯️ Bullish Engulf/Std ({body_pct:.0f}%)"
                    break

            # 4. Cambio di Momentum Z-Score al momento del bottom / ripartenza
            z_al_min = float(z_s.iloc[pos_min])
            z_dopo_5g = float(z_s.iloc[min(len(df_det) - 1, pos_min + 5)])
            ma9_dopo_5g = float(z_ma9.iloc[min(len(df_det) - 1, pos_min + 5)])
            cross_up = (z_dopo_5g > ma9_dopo_5g) and (z_al_min <= float(z_ma9.iloc[pos_min]))

            if z_al_min <= -1.5 and cross_up:
                mom_str = f"🚀 Inversione da Ipervenduto (Z: {z_al_min:.2f} → Cross SMA9)"
            elif cross_up:
                mom_str = f"🟢 Cross Rialzista Z > SMA9 (Z: {z_al_min:.2f})"
            elif z_al_min <= -1.8:
                mom_str = f"❄️ Ipervenduto Estremo (Z: {z_al_min:.2f})"
            else:
                mom_str = f"⚪ Neutro (Z: {z_al_min:.2f})"

            episodi.append({
                "Data Test DD": pd.to_datetime(idx_min_dt).strftime("%d/%m/%Y"),
                "DD Toccato %": round(dd_min_ep, 2),
                "Prezzo Min": round(p_min, 2),
                "Esito (60g)": esito_str,
                "Ret. 30g %": round(ret_30g, 2),
                "Ret. 60g %": round(ret_60g, 2),
                "POC Storico All'Epoca": pos_poc_str,
                "Data Rottura Bottom": data_brk_str,
                "Candela Rottura Pattern": candela_brk,
                "Momentum Z-Score (50)": mom_str
            })

    return pd.DataFrame(episodi)


def rileva_wedge_e_marubozu(df_in, finestra=35, soglia_corpo_pct=75.0):
    res_default = {
        "wedge_valido": False, "breakout_marubozu": False,
        "x_dates": [], "upper_y": [], "lower_y": [],
        "upper_oggi": 0.0, "pct_corpo": 0.0,
        "marubozu_list": []
    }
    if df_in is None or len(df_in) < finestra:
        return res_default

    sub = df_in.tail(finestra).copy()
    x_idx = np.arange(len(sub))
    highs = sub["High"].astype(float).values
    lows = sub["Low"].astype(float).values
    opens = sub["Open"].astype(float).values
    closes = sub["Close"].astype(float).values

    maru_found = []
    for k in range(len(sub)):
        rng = highs[k] - lows[k]
        if rng > 0:
            body = abs(closes[k] - opens[k])
            pct = (body / rng) * 100.0
            if pct >= soglia_corpo_pct:
                is_bull = closes[k] > opens[k]
                maru_found.append({
                    "date": sub.index[k],
                    "price": highs[k] if is_bull else lows[k],
                    "is_bull": is_bull,
                    "pct": round(pct, 1)
                })
    res_default["marubozu_list"] = maru_found

    m_up, q_up = np.polyfit(x_idx[:-1], highs[:-1], 1)
    m_low, q_low = np.polyfit(x_idx[:-1], lows[:-1], 1)

    if m_up < 0 and m_low < 0 and m_up < m_low:
        upper_line = m_up * x_idx + q_up
        lower_line = m_low * x_idx + q_low

        o_last, c_last = float(opens[-1]), float(closes[-1])
        h_last, l_last = float(highs[-1]), float(lows[-1])
        pct_last = round((abs(c_last - o_last) / max(1e-6, h_last - l_last)) * 100.0, 1)
        upper_oggi = float(upper_line[-1])
        is_breakout = (c_last > o_last) and (c_last > upper_oggi) and (pct_last >= soglia_corpo_pct)

        res_default.update({
            "wedge_valido": True,
            "breakout_marubozu": is_breakout,
            "x_dates": sub.index.tolist(),
            "upper_y": upper_line.tolist(),
            "lower_y": lower_line.tolist(),
            "upper_oggi": upper_oggi,
            "pct_corpo": pct_last
        })

    return res_default

def rileva_choch_bos_fib(df_in, swing_order=5, lookback=180):
    res_vuoto = {"valido": False}
    if df_in is None or len(df_in) < max(40, swing_order * 4):
        return res_vuoto

    sub = df_in.tail(lookback).copy()
    highs = sub["High"].astype(float).values
    lows = sub["Low"].astype(float).values
    closes = sub["Close"].astype(float).values
    dates = sub.index

    sh_raw = argrelextrema(highs, np.greater_equal, order=swing_order)[0]
    sl_raw = argrelextrema(lows, np.less_equal, order=swing_order)[0]
    sh_idx = [int(i) for k, i in enumerate(sh_raw) if k == 0 or (i - sh_raw[k - 1]) >= swing_order]
    sl_idx = [int(i) for k, i in enumerate(sl_raw) if k == 0 or (i - sl_raw[k - 1]) >= swing_order]

    if len(sh_idx) < 3 or len(sl_idx) < 2:
        return res_vuoto

    # Trova il minimo assoluto recente (Punto 1 di Fibonacci) nella seconda metà della finestra
    meta_idx = len(sub) // 4
    sl_candidati = [i for i in sl_idx if i >= meta_idx]
    if not sl_candidati:
        return res_vuoto

    idx_l1 = min(sl_candidati, key=lambda i: lows[i])
    val_l1 = float(lows[idx_l1])

    # Trova i massimi decrescenti prima del minimo L1
    sh_prima = [i for i in sh_idx if i < idx_l1]
    if len(sh_prima) < 2:
        return res_vuoto

    idx_choch_lvl = sh_prima[-1]
    val_choch_lvl = float(highs[idx_choch_lvl])

    # Verifica che ci sia stata almeno una struttura ribassista (massimo precedente > val_choch_lvl)
    sh_decrescenti = [i for i in sh_prima if highs[i] >= val_choch_lvl]
    if len(sh_decrescenti) < 2:
        return res_vuoto

    # Verifica rottura CHoCH dopo L1 (chiusura sopra val_choch_lvl)
    idx_brk_choch = None
    for j in range(idx_l1 + 1, len(sub)):
        if closes[j] > val_choch_lvl:
            idx_brk_choch = j
            break

    if idx_brk_choch is None:
        return res_vuoto

    # Punto 0 di Fibonacci: massimo toccato dopo la rottura del CHoCH
    idx_h0 = idx_brk_choch + int(np.argmax(highs[idx_brk_choch:]))
    val_h0 = float(highs[idx_h0])
    escursione = val_h0 - val_l1
    if escursione <= 0:
        return res_vuoto

    # Livelli Fibonacci (0 = Massimo CHoCH, 1 = Minimo Assoluto)
    fib_levels = {
        "0.0": round(val_h0, 4),
        "0.236": round(val_h0 - 0.236 * escursione, 4),
        "0.382": round(val_h0 - 0.382 * escursione, 4),
        "0.5": round(val_h0 - 0.500 * escursione, 4),
        "0.618": round(val_h0 - 0.618 * escursione, 4),
        "0.786": round(val_h0 - 0.786 * escursione, 4),
        "1.0": round(val_l1, 4),
    }

    # Identifica i BOS ribassisti prima di L1
    bos_list = []
    sl_prima = [i for i in sl_idx if i < idx_l1]
    for s_i in sl_prima[-2:]:
        val_s = float(lows[s_i])
        for k_b in range(s_i + 1, idx_l1 + 1):
            if closes[k_b] < val_s:
                bos_list.append({"x0": dates[s_i], "x1": dates[k_b], "y": val_s})
                break

    # Trendline ribassista dai massimi decrescenti
    idx_top_tl = sh_decrescenti[0]
    val_top_tl = float(highs[idx_top_tl])
    dist_tl = max(1, idx_choch_lvl - idx_top_tl)
    m_tl = (val_choch_lvl - val_top_tl) / dist_tl
    y_tl_end = val_top_tl + m_tl * (len(sub) - 1 - idx_top_tl)

    # Target strutturali TP1, TP2, TP3 dai precedenti massimi decrescenti sopra H0
    massimi_sup = sorted(list({float(highs[i]) for i in sh_decrescenti if highs[i] > val_h0 * 1.005}))
    tp1 = massimi_sup[0] if len(massimi_sup) >= 1 else round(val_h0 + 0.272 * escursione, 4)
    tp2 = massimi_sup[1] if len(massimi_sup) >= 2 else round(val_h0 + 0.618 * escursione, 4)
    tp3 = massimi_sup[2] if len(massimi_sup) >= 3 else round(val_h0 + 1.000 * escursione, 4)

    p_att = float(closes[-1])
    entry_ote = fib_levels["0.618"]
    sl_ote = round(val_l1 * 0.995, 4)
    rr_tp2 = round((tp2 - entry_ote) / max(1e-6, entry_ote - sl_ote), 2)

    if p_att < val_l1:
        stato = "🔴 INVALIDATO (Sotto Minimo 1)"
    elif fib_levels["0.786"] * 0.995 <= p_att <= fib_levels["0.618"] * 1.008:
        stato = "🎯 IN ZONA ENTRY OTE (0.618–0.786)"
    elif fib_levels["0.618"] < p_att <= val_h0:
        stato = "⏳ ATTESA RITRACCIO FIB (Sopra 0.618)"
    else:
        stato = "🚀 IMPULSO SOPRA CHoCH (0.0)"

    return {
        "valido": True,
        "stato": stato,
        "prezzo_attuale": p_att,
        "choch_x0": dates[idx_choch_lvl],
        "choch_x1": dates[idx_brk_choch],
        "choch_y": val_choch_lvl,
        "bos_list": bos_list,
        "tl_x": [dates[idx_top_tl], dates[-1]],
        "tl_y": [val_top_tl, y_tl_end],
        "fib_x0": dates[idx_l1],
        "fib_x1": dates[-1],
        "fib_levels": fib_levels,
        "entry_ote": entry_ote,
        "sl_ote": sl_ote,
        "tp1": round(tp1, 4),
        "tp2": round(tp2, 4),
        "tp3": round(tp3, 4),
        "rr_tp2": rr_tp2
    }

def rileva_inversione_doppio_minimo(df_in, lookback=90, soglia_corpo_pct=65.0):
    """
    Rileva il pattern di inversione dal fondo:
    1. Discesa con minimo recente (W-Bottom / Doppio Minimo o False Breakdown)
    2. Massimo intermedio (Neckline / Swing High)
    3. Rottura decisa della Neckline con candela impulsiva (Marubozu) e volumi in aumento
    """
    if df_in is None or len(df_in) < lookback:
        return {"valido": False}

    sub = df_in.tail(lookback).copy()
    highs = sub["High"].astype(float).values
    lows = sub["Low"].astype(float).values
    opens = sub["Open"].astype(float).values
    closes = sub["Close"].astype(float).values
    vols = sub["Volume"].astype(float).values if "Volume" in sub.columns else np.ones(len(sub))

    o_last, h_last, l_last, c_last = float(opens[-1]), float(highs[-1]), float(lows[-1]), float(closes[-1])
    rng_last = max(1e-6, h_last - l_last)
    body_pct = ((c_last - o_last) / rng_last) * 100.0

    # 1. Verifica candela impulsiva rialzista nell'ultima seduta
    if not (c_last > o_last and body_pct >= soglia_corpo_pct):
        return {"valido": False}

    # 2. Cerca il minimo assoluto negli ultimi 45 giorni (esclusi gli ultimi 3 giorni)
    finestra_bot = lows[-45:-3]
    if len(finestra_bot) < 10:
        return {"valido": False}

    idx_min2_rel = int(np.argmin(finestra_bot))
    idx_min2 = len(sub) - 45 + idx_min2_rel
    val_min2 = float(lows[idx_min2])

    # 3. Cerca il massimo intermedio (Neckline) tra il minimo e oggi
    if idx_min2 >= len(sub) - 3:
        return {"valido": False}

    zona_neck = highs[idx_min2 + 1 : -1]
    if len(zona_neck) == 0:
        return {"valido": False}

    neckline = float(np.max(zona_neck))
    c_prev = float(closes[-2])

    # 4. La rottura della Neckline deve avvenire oggi (ieri sotto/vicino neckline, oggi chiusura sopra)
    if not (c_prev <= neckline * 1.005 and c_last > neckline):
        return {"valido": False}

    # 5. Calcolo RVOL, Stop Loss, Target (Resistenza/POC) e Rapporto R:R
    vol_med = float(np.mean(vols[-21:-1])) if len(vols) >= 21 else float(np.mean(vols))
    rvol = round(float(vols[-1]) / max(1.0, vol_med), 2)
    target_resistenza = float(np.max(highs[:-1]))
    stop_loss = round(val_min2 * 0.99, 4 if c_last < 10 else 2)
    rr_ratio = round((target_resistenza - c_last) / max(1e-4, c_last - stop_loss), 2)

    return {
        "valido": True,
        "prezzo_attuale": round(c_last, 4 if c_last < 10 else 2),
        "neckline": round(neckline, 4 if neckline < 10 else 2),
        "minimo_bottom": round(val_min2, 4 if val_min2 < 10 else 2),
        "stop_loss": stop_loss,
        "target_resistenza": round(target_resistenza, 4 if target_resistenza < 10 else 2),
        "corpo_candela_pct": round(body_pct, 1),
        "rvol": rvol,
        "rr": rr_ratio
    }
    
@st.cache_data(ttl=900, show_spinner=False)
def carica_dati_home_live(lista_tickers_alert):
    macro_list = [
        "^GSPC", "^VIX", "FTSEMIB.MI", "BTC-USD",
        "EURUSD=X", "GBPUSD=X", "AUDUSD=X", "NZDUSD=X",
        "JPY=X", "CHF=X", "CAD=X", "EURCHF=X",
        "DX-Y.NYB", "FXE"
    ]
    settori_list = ["XLK", "XLF", "XLC", "XLV", "XLY", "XLP", "XLE", "XLI", "XLB", "XLU", "XLRE"]
    tutti_simboli = list(dict.fromkeys(macro_list + settori_list + list(lista_tickers_alert)))

    try:
        df_b = yf.download(
            tickers=tutti_simboli,
            period="6mo",
            interval="1d",
            group_by="ticker",
            auto_adjust=False,
            threads=False,
            progress=False
        )
    except Exception:
        df_b = pd.DataFrame()

    def _get_s(sim):
        if df_b is None or df_b.empty:
            return pd.DataFrame()
        if isinstance(df_b.columns, pd.MultiIndex):
            if sim not in df_b.columns.get_level_values(0):
                return pd.DataFrame()
            return df_b[sim].dropna(subset=["Close"])
        return df_b.dropna(subset=["Close"])

    macro_out = {}
    for m_tk in macro_list:
        df_m = _get_s(m_tk)
        if len(df_m) >= 2:
            c_m = df_m["Close"].astype(float)
            p_now = float(c_m.iloc[-1])
            p_prev = float(c_m.iloc[-2])
            chg_1d = ((p_now - p_prev) / p_prev) * 100.0 if p_prev > 0 else 0.0
            dd_6m = ((p_now - float(c_m.max())) / float(c_m.max())) * 100.0 if float(c_m.max()) > 0 else 0.0
            macro_out[m_tk] = {"prezzo": p_now, "chg_1d": chg_1d, "dd_6m": dd_6m}

    # --- CALCOLO TERMOMETRO SINTETICO HIGN-LOWN (52W) PER S&P 500 & FTSE MIB ---
    def _calc_hl_home(tickers_pan):
        try:
            raw_h = yf.download(tickers=tickers_pan, period="15mo", interval="1d", auto_adjust=False, progress=False)
            if raw_h is None or raw_h.empty or not isinstance(raw_h.columns, pd.MultiIndex):
                return None
            H = raw_h["High"].ffill()
            L = raw_h["Low"].ffill()
            valid = [c for c in tickers_pan if c in H.columns and H[c].dropna().shape[0] > 255]
            if len(valid) < 10:
                return None
            H_v, L_v = H[valid], L[valid]
            nh = int((H_v.iloc[-1] >= H_v.iloc[-253:-1].max()).sum())
            nl = int((L_v.iloc[-1] <= L_v.iloc[-253:-1].min()).sum())
            return {"net": nh - nl, "nh": nh, "nl": nl, "tot": len(valid)}
        except Exception:
            return None

    sp_str, _ = scarica_paniere_universale("🇺🇸 USA", "S&P 500", "Large Cap (>10B)")
    it_str, _ = scarica_paniere_universale("🇮🇹 Italia (Borsa Italiana)", "FTSE MIB", "Large Cap (>10B)")
    sp_list = [t.strip() for t in sp_str.split(",") if t.strip()][:100]
    it_list = [t.strip() for t in it_str.split(",") if t.strip()][:40]

    macro_out["HL_SP500"] = _calc_hl_home(sp_list)
    macro_out["HL_FTSEMIB"] = _calc_hl_home(it_list)

    prezzi_alert = {}
    for a_tk in lista_tickers_alert:
        df_a = _get_s(a_tk)
        if not df_a.empty:
            prezzi_alert[a_tk] = float(df_a["Close"].astype(float).iloc[-1])

    df_spy = _get_s("^GSPC")
    c_spy = df_spy["Close"].astype(float) if len(df_spy) >= 25 else pd.Series(dtype=float)

    settori_rows = []
    for s_tk in settori_list:
        df_s = _get_s(s_tk)
        if len(df_s) >= 25:
            c_s = df_s["Close"].astype(float)
            h_s = df_s["High"].astype(float)
            l_s = df_s["Low"].astype(float)
            v_s = df_s["Volume"].astype(float) if "Volume" in df_s.columns else pd.Series(0.0, index=df_s.index)

            hl = (h_s - l_s).replace(0, np.nan)
            mf_m = (((c_s - l_s) - (h_s - c_s)) / hl).fillna(0.0) * v_s
            cmf = float((mf_m.rolling(20).sum() / v_s.rolling(20).sum().replace(0, np.nan)).iloc[-1]) if v_s.sum() > 0 else 0.0
            if np.isnan(cmf):
                cmf = 0.0

            rs_1m = 0.0
            rs_up = False
            if not c_spy.empty:
                spy_al = c_spy.reindex(c_s.index).ffill().bfill()
                if len(spy_al) >= 22 and float(spy_al.iloc[-1]) > 0:
                    rs_l = c_s / spy_al
                    rs_up = bool(rs_l.iloc[-1] > rs_l.ewm(span=20, adjust=False).mean().iloc[-1])
                    rs_1m = float(((c_s.iloc[-1] / c_s.iloc[-22] - 1.0) - (spy_al.iloc[-1] / spy_al.iloc[-22] - 1.0)) * 100.0)

            score = 0.0
            if rs_up:
                score += 40.0
            if rs_1m > 0:
                score += min(30.0, rs_1m * 4.0)
            if cmf > 0:
                score += min(30.0, cmf * 120.0)
            score = round(max(0.0, min(100.0, score)), 1)

            settori_rows.append({
                "Ticker": s_tk,
                "Settore": _ottieni_descrizione_ticker(s_tk).replace("USA — ", ""),
                "Score": score,
                "RS 1M %": round(rs_1m, 2),
                "CMF 20g": round(cmf, 2)
            })

    df_settori_home = pd.DataFrame(settori_rows).sort_values(by="Score", ascending=False).reset_index(drop=True) if settori_rows else pd.DataFrame()
    return macro_out, prezzi_alert, df_settori_home


@st.cache_data(ttl=900, show_spinner=False)
def carica_calendario_macro_3stelle(v_cache=5):
    import xml.etree.ElementTree as ET

    giorni_it = {0: "Lunedì", 1: "Martedì", 2: "Mercoledì", 3: "Giovedì", 4: "Venerdì", 5: "Sabato", 6: "Domenica"}
    bandiere = {
        "UNITED STATES": "🇺🇸 USA (USD)", "US": "🇺🇸 USA (USD)", "USD": "🇺🇸 USA (USD)",
        "EURO AREA": "🇪🇺 Eurozona (EUR)", "EUROPEAN UNION": "🇪🇺 Eurozona (EUR)", "EUR": "🇪🇺 Eurozona (EUR)", "EU": "🇪🇺 Eurozona (EUR)",
        "GERMANY": "🇩🇪 Germania (EUR)", "DE": "🇩🇪 Germania (EUR)",
        "ITALY": "🇮🇹 Italia (EUR)", "IT": "🇮🇹 Italia (EUR)",
        "FRANCE": "🇫🇷 Francia (EUR)", "FR": "🇫🇷 Francia (EUR)",
        "SPAIN": "🇪🇸 Spagna (EUR)", "ES": "🇪🇸 Spagna (EUR)",
        "UNITED KINGDOM": "🇬🇧 UK (GBP)", "UK": "🇬🇧 UK (GBP)", "GB": "🇬🇧 UK (GBP)", "GBP": "🇬🇧 UK (GBP)",
        "JAPAN": "🇯🇵 Giappone (JPY)", "JP": "🇯🇵 Giappone (JPY)", "JPY": "🇯🇵 Giappone (JPY)",
        "SWITZERLAND": "🇨🇭 Svizzera (CHF)", "CH": "🇨🇭 Svizzera (CHF)", "CHF": "🇨🇭 Svizzera (CHF)",
        "CANADA": "🇨🇦 Canada (CAD)", "CA": "🇨🇦 Canada (CAD)", "CAD": "🇨🇦 Canada (CAD)",
        "AUSTRALIA": "🇦🇺 Australia (AUD)", "AU": "🇦🇺 Australia (AUD)", "AUD": "🇦🇺 Australia (AUD)",
        "NEW ZEALAND": "🇳🇿 Nuova Zelanda (NZD)", "NZ": "🇳🇿 Nuova Zelanda (NZD)", "NZD": "🇳🇿 Nuova Zelanda (NZD)",
        "CHINA": "🇨🇳 Cina (CNY)", "CN": "🇨🇳 Cina (CNY)", "CNY": "🇨🇳 Cina (CNY)"
    }
    paesi_major_consentiti = set(bandiere.keys())

    def _pulisci_valore_macro(val):
        if val is None or pd.isna(val):
            return "—"
        s = str(val).strip()
        if s.lower() in ("", "nan", "<na>", "none", "null", "nat", "-"):
            return "—"
        return s

    def _estrai_campo_riga(row_obj, parole_chiave):
        for col_name in row_obj.index:
            c_low = str(col_name).lower()
            if any(pk in c_low for pk in parole_chiave):
                v_clean = _pulisci_valore_macro(row_obj[col_name])
                if v_clean != "—":
                    return v_clean
        return "—"

    ora_it = pd.Timestamp.now(tz="Europe/Rome")
    oggi_it = ora_it.normalize()
    lunedi_corrente = oggi_it - pd.Timedelta(days=oggi_it.weekday())

    giorni_lavorativi = [
        lunedi_corrente + pd.Timedelta(days=d)
        for d in range(12)
        if (lunedi_corrente + pd.Timedelta(days=d)).weekday() < 5
    ]

    righe_3s = []

    # FONTE 1: Feed XML Ufficiale Settimana Corrente & Prossima
    for url_x in ["https://faireconomy.media", "https://faireconomy.media"]:
        try:
            res_ff = requests.get(
                url_x,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36", "Accept": "application/xml,text/xml"},
                timeout=8
            )
            if res_ff.status_code == 200 and "<event>" in res_ff.text:
                root = ET.fromstring(res_ff.text)
                for ev in root.findall("event"):
                    if (ev.findtext("impact") or "").strip().lower() not in ("high", "red"):
                        continue
                    titolo_ev = (ev.findtext("title") or "").strip()
                    valuta = (ev.findtext("country") or "").strip().upper()
                    if not titolo_ev or valuta not in paesi_major_consentiti:
                        continue

                    data_raw = (ev.findtext("date") or "").strip()
                    ora_raw = (ev.findtext("time") or "").strip().lower()
                    attuale = _pulisci_valore_macro(ev.findtext("actual"))
                    previsto = _pulisci_valore_macro(ev.findtext("forecast"))
                    precedente = _pulisci_valore_macro(ev.findtext("previous"))

                    dt_base = pd.to_datetime(data_raw, format="%m-%d-%Y", errors="coerce")
                    if pd.isna(dt_base):
                        dt_base = pd.to_datetime(data_raw, errors="coerce")
                    if pd.isna(dt_base):
                        continue

                    if ":" in ora_raw and ("am" in ora_raw or "pm" in ora_raw):
                        dt_full = pd.to_datetime(f"{dt_base.strftime('%Y-%m-%d')} {ora_raw}", errors="coerce")
                        if pd.notna(dt_full):
                            dt_it = dt_full.tz_localize("America/New_York").tz_convert("Europe/Rome")
                            ora_str_it = dt_it.strftime("%H:%M")
                        else:
                            dt_it = dt_base.tz_localize("Europe/Rome")
                            ora_str_it = ora_raw
                    else:
                        dt_it = dt_base.tz_localize("Europe/Rome")
                        ora_str_it = "Giornata"

                    if dt_it.weekday() >= 5:
                        continue

                    is_oggi = dt_it.normalize() == oggi_it
                    nome_g = giorni_it.get(dt_it.weekday(), "")
                    tab_giorno = f"🔥 OGGI ({dt_it.strftime('%d/%m')})" if is_oggi else f"📅 {nome_g} {dt_it.strftime('%d/%m')}"
                    righe_3s.append({
                        "Tab_Giorno": tab_giorno,
                        "Data_Ord": dt_it.strftime("%Y-%m-%d"),
                        "Ora (IT)": ora_str_it,
                        "Impatto": "⭐⭐⭐ ALTO",
                        "Area / Valuta": bandiere[valuta],
                        "Evento Macroeconomico (3 Stelle)": titolo_ev,
                        "Attuale": attuale,
                        "Previsto": previsto,
                        "Precedente": precedente,
                    })
        except Exception:
            continue

    # FONTE 2: Yahoo Finance giorno per giorno con lettura dinamica di Actual / Estimate / Prior
    if not righe_3s:
        kw_3stelle_strict = (
            "nonfarm", "non-farm", "payroll", "cpi", "consumer price", "inflation", "pce",
            "gdp", "gross domestic", "fomc", "fed", "interest rate", "rate decision",
            "ecb", "boe", "boj", "snb", "rba", "rbnz", "boc", "pmi", "ism",
            "retail sales", "unemployment rate", "jobless claims", "ppi", "producer price",
            "jolts", "adp", "powell", "lagarde", "bailey", "ueda", "zew", "ifo"
        )
        for g_day in giorni_lavorativi[:8]:
            try:
                s_day = g_day.strftime("%Y-%m-%d")
                e_day = (g_day + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
                cal_yf = yf.Calendars(start=s_day, end=e_day)
                df_eco_yf = cal_yf.get_economic_events_calendar(limit=100)
                if df_eco_yf is None or df_eco_yf.empty:
                    continue
                df_reset = df_eco_yf.reset_index()
                for _, row_y in df_reset.iterrows():
                    paese = _estrai_campo_riga(row_y, ("country", "region")).upper()
                    if paese not in paesi_major_consentiti:
                        continue

                    titolo_ev = _estrai_campo_riga(row_y, ("event", "title", "index"))
                    if titolo_ev == "—":
                        titolo_ev = _pulisci_valore_macro(row_y.iloc[0])
                    if titolo_ev == "—" or not any(k in titolo_ev.lower() for k in kw_3stelle_strict):
                        continue

                    dt_raw = None
                    for col_dt in row_y.index:
                        if any(k_d in str(col_dt).lower() for k_d in ("time", "date", "index")):
                            cand_dt = pd.to_datetime(row_y[col_dt], utc=True, errors="coerce")
                            if pd.notna(cand_dt):
                                dt_raw = cand_dt
                                break
                    dt_it = dt_raw.tz_convert("Europe/Rome") if dt_raw is not None else g_day
                    if dt_it.weekday() >= 5:
                        continue

                    att_v = _estrai_campo_riga(row_y, ("actual", "reported", "value"))
                    prev_v = _estrai_campo_riga(row_y, ("estimate", "consensus", "forecast", "expected"))
                    prec_v = _estrai_campo_riga(row_y, ("prior", "previous", "last"))

                    is_oggi = dt_it.normalize() == oggi_it
                    nome_g = giorni_it.get(dt_it.weekday(), "")
                    tab_giorno = f"🔥 OGGI ({dt_it.strftime('%d/%m')})" if is_oggi else f"📅 {nome_g} {dt_it.strftime('%d/%m')}"
                    righe_3s.append({
                        "Tab_Giorno": tab_giorno,
                        "Data_Ord": dt_it.strftime("%Y-%m-%d"),
                        "Ora (IT)": dt_it.strftime("%H:%M") if dt_raw is not None else "Giornata",
                        "Impatto": "⭐⭐⭐ ALTO",
                        "Area / Valuta": bandiere[paese],
                        "Evento Macroeconomico (3 Stelle)": titolo_ev,
                        "Attuale": att_v,
                        "Previsto": prev_v,
                        "Precedente": prec_v,
                    })
            except Exception:
                continue

    if not righe_3s:
        return pd.DataFrame()

    df_cal = pd.DataFrame(righe_3s).drop_duplicates(subset=["Data_Ord", "Area / Valuta", "Evento Macroeconomico (3 Stelle)"])
    return df_cal.sort_values(by=["Data_Ord", "Ora (IT)"], ascending=True).reset_index(drop=True)

# ==============================================================================
# GESTIONE NAVIGAZIONE MODULI (CON CRONOLOGIA & TASTO INDIETRO INTELLIGENTE)
# ==============================================================================
opzioni_menu = [
    "🏠 Home Page",
    "📰 Briefing Domenicale (Piano Settimanale)",
    "📊 Area Analisi Tecnica & Grafica",
    "⛓️ Catena Opzioni, Open Interest & Max Pain (Call / Put)",
    "🏔️ Picchi Annuali & Rendimenti Forward",
    "🤖 Area Scanner & Verdetti AI",
    "📉 Area Rischio, Volatilità & Drawdown",
    "💼 Area Portafoglio, Allocation & Bond",
    "🧪 TradingView Pro",
    "🌪️ Entropia dei Mercati",
    "📁 Analisi Triple-POC",
    "📉 Studio Drawdown & Futures",
    "🎯 Radar POC & Audit AI",
    "🚀 Breakout Swing & Higher Low",
    "📈 Analisi GARCH Volatilità",
    "🚦 Verdetto Quantitativo (Compra/Scarta)",
    "📊 Dashboard Drawdown & Recovery",
    "🧭 Scanner Quantitativo 8-Pilastri",
    "📈 Frontiera Efficiente Markowitz",
    "🏛️ Simulatore Obbligazioni & BTP",
    "⚖️ Gestione Portafoglio Live (Gross/Net & Corr)",
    "🔬 Area Statistica, Regimi & Stagionalità",
    "🧭 Regime Hurst & Test ADF",
    "📅 Scanner Stagionalità & T-Test",
    "🔀 Test di Shuffle & Drift",
    "🎯 Area Pattern, Buyback & Trimestrali",
    "⚖️ Pairs Trading & Cointegrazione",
    "📊 Event Study Trimestrali (PEAD)",
    "💎 Edge Statistico Buyback",
    "🧪 Area Stress Test, Simulazioni & AI",
    "🎲 Monte Carlo & Value at Risk",
    "🤖 Meta-Labeling AI (Random Forest)",
    "🔬 Walk-Forward & Deflated Sharpe",
    "📡 Area Segnali, Macro Breadth & Esecuzione FinecoX",
    "🛡️ Screener Indici & VIX",
    "📉 Drop Giornaliero Cumulato",
    "🌍 Scanner Globale Indici & Ampiezza (RSP / SPY)",
    "🤖 Esecuzione OMS / EMS (Bracket API)",
    "📐 Strategia CHoCH + BOS + Fibonacci",  
    "📊 Comparazione Asset",  
    "💤 Aziende da Coma",
    "🎯 Checklist Swing Trading Pro",
    "📊 Swing-to-Swing Volume Profile",
    "📶 Ampiezza 52W High-Low (HIGN-LOWN)",
    "📉 Gap Negativo & Nuovo Minimo (Weekly)",

]

if "modulo_attivo" not in st.session_state:
    st.session_state["modulo_attivo"] = "🏠 Home Page"
if "cronologia_moduli" not in st.session_state:
    st.session_state["cronologia_moduli"] = []

def naviga_a(destinazione):
    """Registra la pagina corrente in cronologia e naviga verso la destinazione."""
    corrente = st.session_state.get("modulo_attivo", "🏠 Home Page")
    if destinazione and destinazione != corrente:
        if destinazione == "🏠 Home Page":
            st.session_state["cronologia_moduli"] = []
        else:
            crono_att = st.session_state.get("cronologia_moduli", [])
            if not crono_att or crono_att[-1] != corrente:
                crono_att.append(corrente)
            st.session_state["cronologia_moduli"] = crono_att[-15:]
        st.session_state["modulo_attivo"] = destinazione
        st.session_state["menu_navigazione_moduli"] = destinazione
        
def invia_a_oms_finecox(ticker, entry, sl, tp, qty, side="BUY (Long)"):
    """Popola i campi dell'OMS FinecoX e apre immediatamente il modulo."""
    st.session_state["t40_oms_tk_in"] = str(ticker).strip().upper()
    st.session_state["t40_oms_ent_in"] = round(float(entry), 4 if float(entry) < 10 else 2)
    st.session_state["t40_oms_sl_in"] = round(float(sl), 4 if float(sl) < 10 else 2)
    st.session_state["t40_oms_tp_in"] = round(float(tp), 4 if float(tp) < 10 else 2)
    st.session_state["t40_oms_qty_in"] = max(0.01, round(float(qty), 2))
    st.session_state["t40_oms_side_sel"] = side
    st.session_state["menu_navigazione_moduli"] = "🤖 Esecuzione OMS / EMS (Bracket API)"
    st.session_state["jump_to_modulo"] = "🤖 Esecuzione OMS / EMS (Bracket API)"

def _sync_file_github(percorso_file, contenuto_dict, messaggio_commit):
    """Sincronizza un file JSON locale con il repository GitHub."""
    gh_token = os.getenv("GITHUB_TOKEN")
    gh_repo = os.getenv("GITHUB_REPO")
    if not gh_token or not gh_repo:
        return False, "Variabili GITHUB_TOKEN o GITHUB_REPO non configurate."

    url_api = f"https://api.github.com/repos/{gh_repo}/contents/{percorso_file}"
    headers = {"Authorization": f"token {gh_token}", "Accept": "application/vnd.github.v3+json"}

    sha_esistente = None
    try:
        r_get = requests.get(url_api, headers=headers, timeout=10)
        if r_get.status_code == 200:
            sha_esistente = r_get.json().get("sha")
    except Exception:
        pass

    payload = {
        "message": messaggio_commit,
        "content": base64.b64encode(json.dumps(contenuto_dict, indent=4).encode("utf-8")).decode("utf-8")
    }
    if sha_esistente:
        payload["sha"] = sha_esistente

    try:
        r_put = requests.put(url_api, headers=headers, json=payload, timeout=10)
        return (r_put.status_code in (200, 201)), f"HTTP {r_put.status_code}"
    except Exception as ex:
        return False, str(ex)

def carica_json_cloud(percorso_file):
    """Carica un file JSON locale; se mancante, lo scarica automaticamente da GitHub."""
    if not os.path.exists(percorso_file):
        gh_token = os.getenv("GITHUB_TOKEN")
        gh_repo = os.getenv("GITHUB_REPO")
        if gh_token and gh_repo:
            try:
                url_api = f"https://github.com{gh_repo.strip('/')}/contents/{percorso_file}"
                headers = {"Authorization": f"token {gh_token}", "Accept": "application/vnd.github.v3+json"}
                res = requests.get(url_api, headers=headers, timeout=8)
                if res.status_code == 200:
                    raw_txt = base64.b64decode(res.json().get("content", "")).decode("utf-8")
                    with open(percorso_file, "w", encoding="utf-8") as f_init:
                        f_init.write(raw_txt)
            except Exception:
                pass

    if os.path.exists(percorso_file):
        try:
            with open(percorso_file, "r", encoding="utf-8") as f_r:
                dati = json.load(f_r)
            return dati if isinstance(dati, dict) else {}
        except Exception:
            return {}
    return {}


def salva_json_cloud(percorso_file, contenuto_dict, messaggio_commit):
    """Salva un dizionario su file JSON locale e lo sincronizza su GitHub."""
    with open(percorso_file, "w", encoding="utf-8") as f_w:
        json.dump(contenuto_dict, f_w, indent=4)
    return _sync_file_github(percorso_file, contenuto_dict, messaggio_commit)


def gestisci_alert_cloud(azione="leggi", nuovi_items=None, filtra_rimozione=None, msg_commit="Aggiornamento alert"):
    """Punto unico di accesso per leggere, aggiungere o eliminare alert in alerts_geometrici_v2.json."""
    file_alerts = "alerts_geometrici_v2.json"
    db_alerts = carica_json_cloud(file_alerts)

    if azione == "leggi":
        return db_alerts, True, ""

    if azione == "aggiungi" and isinstance(nuovi_items, dict):
        db_alerts.update(nuovi_items)
        ok_gh, msg_gh = salva_json_cloud(file_alerts, db_alerts, msg_commit)
        return db_alerts, ok_gh, msg_gh

    if azione == "elimina" and callable(filtra_rimozione):
        chiavi_da_togliere = [k for k, v in db_alerts.items() if filtra_rimozione(k, v)]
        if chiavi_da_togliere:
            for k in chiavi_da_togliere:
                del db_alerts[k]
            ok_gh, msg_gh = salva_json_cloud(file_alerts, db_alerts, msg_commit)
            return db_alerts, ok_gh, msg_gh
        return db_alerts, True, "Nessun alert da rimuovere"

    return db_alerts, False, "Azione non valida"

def registra_posizione_in_portafoglio(ticker, direzione, pezzi, prezzo_ingresso, stop_loss=0.0, take_profit=0.0, strategia="FinecoX OMS"):
    """Salva una posizione reale in posizioni_z.json e sincronizza su GitHub."""
    file_pos = "posizioni_z.json"
    db_pos = carica_json_cloud(file_pos)

    tk_clean = str(ticker).strip().upper()
    dir_clean = "LONG" if "BUY" in str(direzione).upper() or "LONG" in str(direzione).upper() else "SHORT"
    key_id = f"{tk_clean}_{dir_clean}_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}"

    db_pos[key_id] = {
        "Ticker_Puro": tk_clean,
        "Direzione": dir_clean,
        "Taglia_Pz": round(float(pezzi), 4),
        "Prezzo_Ingresso": round(float(prezzo_ingresso), 4),
        "Stop_Loss": round(float(stop_loss), 4),
        "Take_Profit": round(float(take_profit), 4),
        "Strategia": str(strategia),
        "Data_Apertura": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M")
    }

    return salva_json_cloud(file_pos, db_pos, f"Aperta posizione {dir_clean} {tk_clean}")


def registra_allocazione_batch_portafoglio(lista_ordini, sovrascrivi=False):
    """Salva un intero paniere di posizioni in posizioni_z.json con un unico sync su GitHub."""
    file_pos = "posizioni_z.json"
    db_pos = {} if sovrascrivi else carica_json_cloud(file_pos)

    ts_now = pd.Timestamp.now().strftime("%Y%m%d_%H%M%S")
    data_str = pd.Timestamp.now().strftime("%Y-%m-%d %H:%M")
    aggiunti = 0

    for idx_o, item in enumerate(lista_ordini):
        qty = float(item.get("pezzi", 0.0))
        if qty <= 0:
            continue
        tk_clean = str(item.get("ticker", "")).strip().upper()
        key_id = f"{tk_clean}_LONG_{ts_now}_{idx_o}"
        db_pos[key_id] = {
            "Ticker_Puro": tk_clean,
            "Direzione": "LONG",
            "Taglia_Pz": round(qty, 4),
            "Prezzo_Ingresso": round(float(item.get("prezzo", 0.0)), 4),
            "Stop_Loss": 0.0,
            "Take_Profit": 0.0,
            "Strategia": str(item.get("strategia", "Markowitz")),
            "Data_Apertura": data_str
        }
        aggiunti += 1

    ok_gh, msg_gh = salva_json_cloud(file_pos, db_pos, f"Allocazione portafoglio ({aggiunti} asset)")
    return aggiunti, ok_gh, msg_gh

# Intercetta jump_to_modulo (es. dai click sulle tabelle interattive)
if st.session_state.get("jump_to_modulo"):
    dest_jump = st.session_state.pop("jump_to_modulo")
    naviga_a(dest_jump)

scelta_modulo = st.session_state["modulo_attivo"]

# Nasconde sempre la sidebar
st.markdown("""
<style>
    section[data-testid="stSidebar"] { display: none !important; }
    button[kind="header"] { display: none !important; }
</style>
""", unsafe_allow_html=True)

logo_b64 = _get_base64_bg("logo_fmjp.png")

# ==============================================================================
# --- COMMAND BAR GLOBALE (RICERCA MODULI, TICKER CONDIVISO & SCORCIATOIE) ---
# ==============================================================================
if "ticker_globale_attivo" not in st.session_state:
    st.session_state["ticker_globale_attivo"] = "NVDA"

def _propaga_ticker_globale(nuovo_tk):
    tk_clean = str(nuovo_tk).strip().upper()
    if not tk_clean:
        return
    st.session_state["ticker_globale_attivo"] = tk_clean
    # Precompila automaticamente tutti i principali laboratori
    chiavi_tk = [
        "tv_test_tk", "garch_tk_input", "bt_tk_in", "smc_tk_in",
        "v_tk_in", "s8_custom_tk_in", "hurst_tk_in", "seas_tk_in",
        "t24_sh_tk_in", "t35_pead_tk", "mc_tk_in", "t36_ai_tk",
        "t34_wf_tk", "t40_oms_tk_in", "sw_chk_tk"
    ]
    for k_t in chiavi_tk:
        st.session_state[k_t] = tk_clean

# Esclude le macro-aree dal menu di ricerca diretta lasciando solo Home + Studi operativi
moduli_ricercabili = [m for m in opzioni_menu if not m.startswith(("📊 Area", "🤖 Area", "📉 Area", "💼 Area", "🔬 Area", "🎯 Area", "🧪 Area", "📡 Area"))]

with st.container(border=True):
    cb_r1_c1, cb_r1_c2, cb_r1_c3, cb_r1_c4 = st.columns([1.15, 2.25, 0.85, 0.65])
    with cb_r1_c1:
        if logo_b64:
            st.markdown(
                f"<div style='display:flex; align-items:center; gap:9px; padding-top:4px;'>"
                f"<img src='data:image/png;base64,{logo_b64}' style='width:38px; border-radius:8px;'>"
                f"<span style='color:#38bdf8; font-weight:800; font-size:14px; letter-spacing:0.3px;'>QUANTANALISYS</span></div>",
                unsafe_allow_html=True
            )
        else:
            st.markdown("<div style='color:#38bdf8; font-weight:800; font-size:15px; padding-top:6px;'>📐 QUANTANALISYS</div>", unsafe_allow_html=True)

    with cb_r1_c2:
        idx_corrente_cb = moduli_ricercabili.index(scelta_modulo) if scelta_modulo in moduli_ricercabili else 0
        def _on_select_modulo_cb():
            dest_cb = st.session_state["cmd_bar_search_mod"]
            if dest_cb and dest_cb != st.session_state.get("modulo_attivo"):
                naviga_a(dest_cb)

        st.selectbox(
            "🔎 Cerca & Salta al Modulo (digita nome studio):",
            options=moduli_ricercabili,
            index=idx_corrente_cb,
            label_visibility="collapsed",
            key="cmd_bar_search_mod",
            on_change=_on_select_modulo_cb
        )

    with cb_r1_c3:
        st.button(
            "🏠 Home",
            use_container_width=True,
            disabled=(scelta_modulo == "🏠 Home Page"),
            key="cmd_bar_btn_home",
            on_click=lambda: naviga_a("🏠 Home Page")
        )

    with cb_r1_c4:
        if st.button("🔒 Esci", use_container_width=True, key="cmd_bar_btn_logout"):
            st.session_state["autenticato"] = False
            st.rerun()

    # Seconda riga della Command Bar: Ticker Globale + 4 Pulsanti Rapidi
    cb_r2_c1, cb_r2_c2, cb_r2_c3, cb_r2_c4, cb_r2_c5, cb_r2_c6 = st.columns([1.15, 0.95, 0.95, 0.95, 0.95, 0.95])
    with cb_r2_c1:
        def _on_change_tk_globale():
            _propaga_ticker_globale(st.session_state["cmd_bar_tk_in"])

        tk_glob_val = st.text_input(
            "🎯 Ticker:",
            value=st.session_state["ticker_globale_attivo"],
            placeholder="Ticker (es. NVDA)",
            label_visibility="collapsed",
            key="cmd_bar_tk_in",
            on_change=_on_change_tk_globale
        ).strip().upper()

    def _salta_con_ticker(dest_mod):
        _propaga_ticker_globale(st.session_state.get("cmd_bar_tk_in", "NVDA"))
        naviga_a(dest_mod)

    with cb_r2_c2:
        st.button("🧪 TV Pro", use_container_width=True, key="cb_pin_tv", on_click=lambda: _salta_con_ticker("🧪 TradingView Pro"))
    with cb_r2_c3:
        st.button("🚦 Verdetto", use_container_width=True, key="cb_pin_verd", on_click=lambda: _salta_con_ticker("🚦 Verdetto Quantitativo (Compra/Scarta)"))
    with cb_r2_c4:
        st.button("🧭 8-Pilastri", use_container_width=True, key="cb_pin_8p", on_click=lambda: _salta_con_ticker("🧭 Scanner Quantitativo 8-Pilastri"))
    with cb_r2_c5:
        st.button("🎯 Radar POC", use_container_width=True, key="cb_pin_poc", on_click=lambda: _salta_con_ticker("🎯 Radar POC & Audit AI"))
    with cb_r2_c6:
        st.button("⚖️ Portafoglio", use_container_width=True, key="cb_pin_pf", on_click=lambda: naviga_a("⚖️ Gestione Portafoglio Live (Gross/Net & Corr)"))

    # Riga Breadcrumb / Cronologia Recenti
    crono_cb = st.session_state.get("cronologia_moduli", [])
    if scelta_modulo != "🏠 Home Page":
        percorso_str = "  ›  ".join((crono_cb[-2:] + [scelta_modulo]))
        b_col_sx, b_col_dx = st.columns([3.2, 1.0])
        with b_col_sx:
            st.caption(f"📍 **Percorso:** {percorso_str}  |  🎯 **Ticker Attivo:** `{tk_glob_val}`")
        with b_col_dx:
            if len(crono_cb) > 0:
                def _back_cb():
                    if st.session_state["cronologia_moduli"]:
                        prev_m = st.session_state["cronologia_moduli"].pop()
                        st.session_state["modulo_attivo"] = prev_m
                        st.session_state["menu_navigazione_moduli"] = prev_m
                st.button("⬅️ Indietro", use_container_width=True, key="cb_btn_back", on_click=_back_cb)

if scelta_modulo == "🏠 Home Page":
    st.session_state["cronologia_moduli"] = []
    st.markdown("""
    <div style='padding: 4px 0 8px 0;'>
        <h2 style='margin:0; font-size: 1.75rem; color: #f8fafc;'>📐 SALA OPERATIVA QUANTITATIVA</h2>
        <p style='margin:2px 0 0 0; color: #94a3b8; font-size: 13.5px;'>Usa la barra superiore per cercare qualsiasi studio o lanciare un ticker direttamente nei laboratori.</p>
    </div>
    """, unsafe_allow_html=True)
else:
    st.title(f"{scelta_modulo}")


# ==============================================================================
# DISCOVERY COMPONENT: NOTE DI ARCHITETTURA E SCOPO OPERATIVO DEL MODULO SELEZIONATO
# ==============================================================================
descrizioni_moduli = {
    "🏠 Home Page": (
        "**Control Room Giornaliera:** Sintesi in tempo reale dei principali indici macro, monitoraggio automatico "
        "degli **Alert di Prezzo e Scadenze Temporali** attivi su GitHub, radar dei flussi istituzionali sui settori USA "
        "e accesso rapido a tutti gli studi quantitativi della piattaforma."
    ),
    "⛓️ Catena Opzioni, Open Interest & Max Pain (Call / Put)": (
        "**Analisi Flussi Opzioni Reali (Call & Put):** Legge l'intera Option Chain live per individuare "
        "il **Call Wall (Resistenza)**, il **Put Wall (Supporto)**, il livello magnetico di **Max Pain**, "
        "il **Put/Call Ratio (Volumi e Open Interest)** e lo **Skew di Volatilità Implicita**."
    ),
    "🌪️ Entropia dei Mercati": (
        "**Teoria dell'Informazione Applicata ai Mercati (Shannon & Permutation Entropy):** Misura quanto il prezzo "
        "si muove in modo ordinato e leggibile oppure caotico. Integra i 6 studi completi: **Panoramica 3 Entropie**, "
        "**Permutation Entropy (P33)**, **Regime → Forward Returns**, **Scatter Entropia vs Ritorni (r e p-value)**, "
        "**Percentile Storico (<20° / >80°)** e **Heatmap Stagionale Anno × Mese**."
    ),
    "🏔️ Picchi Annuali & Rendimenti Forward": (
        "**Analisi Stagionale dei Massimi Annuali & Distribuzione Probabilistica Forward:** "
        "Individua in quali mesi dell'anno l'asset segna statisticamente il proprio **massimo intraday annuale** "
        "prima di ritracciare e calcola i **5 istogrammi dei rendimenti futuri (`1W / 1M / 3M / 6M / 12M`)** "
        "con Media, Mediana, Win Rate e Asimmetria (Skewness) per pianificare prese di profitto e orizzonti di detenzione."
    ),
    "📶 Ampiezza 52W High-Low (HIGN-LOWN)": (
        "**Indicatore di Ampiezza di Mercato (52-Week High-Low Index):** Calcola la differenza netta tra i titoli "
        "che toccano un **nuovo massimo a 52 settimane (252 sedute)** e quelli che segnano un **nuovo minimo a 52 settimane**, "
        "rilevando divergenze rispetto all'indice di riferimento e aree storiche di capitolazione o euforia."
    ),
    "📉 Gap Negativo & Nuovo Minimo (Weekly)": (
        "**Event Study Settimanale (Weekly):** Intercetta le settimane in cui l'asset apre con un gap negativo "
        "e tocca un nuovo minimo rolling a N settimane. Include Event Study (1–60 settimane), Box/Violin Plot, "
        "Heatmap di robustezza parametrica e analisi del rischio post-segnale (Max Drawdown & Correlazione di Spearman)."
    ),
    "📊 Swing-to-Swing Volume Profile": (
        "**Microstruttura Volumetrica per Gambe Direzionali:** Suddivide automaticamente lo storico in rally e discese "
        "alternando Swing High e Swing Low, calcola il **POC** e l'istogramma volumetrico dentro ogni singola gamba "
        "e classifica dove sono concentrati i capitali (**Accumulo Sano**, **Prese di Profitto / PISAC**, **Assorbimento** o **Resistenza Pesante**)."
    ),
    "📁 Analisi Triple-POC": (
        "**Scopo Operativo & Architettura:** Motore istituzionale di analisi volumetrica multi-orizzonte che confronta "
        "simultaneamente tre profili di volume (**Storico Completo**, **Dall'ATH** e **Finestra Recente 3M/6M/9M**) per isolare "
        "i veri nodi di liquidità (**POC**, **VAH**, **VAL**). Integra calcolo automatico di **Entry, Stop Loss e Take Profit (R:R 1:2 su ATR 14)**, "
        "trendline dinamica sui massimi decrescenti, riconoscimento pattern **Falling Wedge + candele Marubozu** e pannelli sincronizzati "
        "di **RSI (14)**, **ATR (14)** e **Z-Score (50) con SMA 9**."
    ),
        "🧪 TradingView Pro": (
        "**Scopo Operativo & Architettura:** Workstation grafica quantitativa multi-timeframe (15m–1M) "
        "con barra contesto in tempo reale (**Esponente di Hurst**, **ATR 14**, **RVOL** e **Calendario Earnings**). "
        "Integra indicatori sovrapponibili (EMA 20/50/100/200, Bande di Bollinger, VWAP, Swing High/Low), "
        "oscillatori sincronizzati (RSI, MACD, Z-Score ±2), Triple Volume Profile, strumenti di disegno "
        "con **Position Sizing automatico** nel Tool R:R e salvataggio alert su **GitHub (`alerts_geometrici_v2.json`)**."
     ),
        "📐 Strategia CHoCH + BOS + Fibonacci": (
        "**Smart Money Concepts (SMC):** Rileva automaticamente la sequenza di **BOS ribassisti**, "
        "il cambio di carattere (**CHoCH rialzista**), la trendline discendente e il ritracciamento nella **Zona OTE di Fibonacci (0.618 – 0.786)** "
        "con target strutturali **TP1, TP2 e TP3** sui precedenti massimi decrescenti."
    ),
        "📈 Analisi GARCH Volatilità": (
        "**Scopo Operativo & Architettura:** Modellizza i fenomeni finanziari dei cluster di volatilità (*volatility clustering*) "
        "e i picchi asimmetrici generati dal panico di mercato. Sfrutta la libreria econometrica `arch` per configurare i parametri "
        "condizionali e confrontare le varianti Standard GARCH (simmetrico), GJR-GARCH (effetto leva a soglia) ed EGARCH (esponenziale), "
        "sovrapponendo la varianza annualizzata ai rendimenti logaritmici."
    ),
        "📉 Studio Drawdown & Futures": (
        "**Scopo Operativo & Architettura:** Laboratorio statistico per l'analisi della profondità, durata (*Time Underwater*) "
        "e velocità di recupero dei **Drawdown** su panieri azionari, crypto e **contratti Futures**. Calcola il **Percentile di Severità** "
        "del calo attuale rispetto alla storia dell'asset, l'**Ulcer Index**, i **rendimenti medi attesi a 60/90 giorni** dopo un ritracciamento "
        "e la **Leva Massima Prudenziale** per calibrare stop loss e marginazione senza farsi espellere dal rumore di mercato."
    ),
        "🎯 Radar POC & Audit AI": (
        "**Scopo Operativo & Architettura:** Motore istituzionale di selezione *Mean-Reversion* che isola gli asset "
        "appoggiati sul proprio **POC Storico (±2%)** confrontandone il ritracciamento dall'ATH con il **Drawdown Medio dell'Indice**. "
        "Integra memoria storica degli episodi passati, report copiabile con alert Telegram e un **Audit Decisionale AI a 6 filtri** "
        "(Earnings Anti-Gap, Volatilità/Poisson, Hurst, Z-Score/RSI, Random Forest e Price Action) per stabilire se entrare subito o attendere."
    ),
        "🚀 Breakout Swing & Higher Low": (
        "**Scopo Operativo & Architettura:** Motore strutturale di rilevamento **Swing High** (resistenze a gradini tratteggiate in giallo) "
        "e **Swing Low / Higher Low** durante le discese (supporti crescenti tratteggiati in azzurro). Esegue il backtest quantitativo "
        "multi-frazione sui breakout confermati da candele impulsive e dal filtro **Z-Score (50)**, gestendo l'uscita parziale a **1:4 o su GEO-POC**, "
        "lo spostamento automatico dello Stop Loss a **Break-Even** e la corsa della seconda frazione fino all'**All-Time High (ATH)**."
    ),
        "🚦 Verdetto Quantitativo (Compra/Scarta)": (
        "**Motore Decisionale Unificato:** Fonde in un unico clic **7 studi quantitativi** (Shuffle Drift, Ergodicità, "
        "Esponente di Hurst, Triple-POC & EMA 200, Cluster di Poisson, Monte Carlo VaR 95% e Filtro Earnings/Macro) "
        "per stabilire con uno **Score 0–100** se comprare il titolo ora, attendere conferma o scartarlo."
    ),
        "📊 Dashboard Drawdown & Recovery": (
        "**Laboratorio Comparativo Multi-Mercato:** Confronta i listini **USA (S&P 500, NASDAQ 100, NASDAQ Completo, NYSE)**, "
        "**Italia**, **Europa** e **Crypto** su rendimento, rischio e resilienza ai ribassi. Calcola il **Recovery Rate %** "
        "per ogni fascia di drawdown (`-10%` → `-80%`), i tempi mediani di recupero e la mappa di efficienza dei singoli titoli."
    ),
    "🧭 Scanner Quantitativo 8-Pilastri": (
        "**Scopo Operativo & Architettura:** Motore decisionale unificato multi-paniere (Azioni USA, Italia, Europa, Crypto, Futures e Settori) "
        "che fonde **Forza & Leadership** (Nuovi Massimi ATH, Forza Relativa 3M, PAC 36M, SMA 200), **Volumi & Microstruttura** (Triple-POC, Hurst) "
        "e **Rischio Statistico** (Shuffle Drift, Ergodicità/Kelly, Volatilità/Poisson, Monte Carlo VaR 95%) in uno **Score 0–100**, "
        "mostrando lo studio completo e gli 8 grafici per ogni titolo cliccato."
    ),
    "📊 Comparazione Asset": (
        "**Dashboard Interattiva Multi-Asset:** Confronta asset finanziari su lunghe serie storiche (anche dal 1950). "
        "Include scorciatoie rapide, checklist dinamica con Export/Import CSV, Price Comparison in scala logaritmica, "
        "Rolling Returns (1–20 anni), distribuzione rendimenti, curva Drawdown Underwater e Heatmap di correlazione."
    ),
    "💤 Aziende da Coma": (
        "**Screener Compounder Secolari & Studio degli Eccessi:** Filtra i panieri per isolare aziende con almeno 20 anni di storico, "
        "tutti i 3 POC (Storico, ATH, Recente) sempre sotto il prezzo, Rolling Returns a 5 anni positivi e misurazione degli eccessi "
        "(Z-Score, RSI, Distanza SMA 200) per individuare i punti di ingresso."
    ),
    "🎯 Checklist Swing Trading Pro": (
        "**Workstation Operativa Swing Trading (2–8 Settimane):** Scansiona interi panieri o singoli titoli applicando "
        "il metodo oggettivo a 4 Fasi (**Filtro Sicurezza/Earnings**, **Contesto & Reattività**, **Trigger Volumetrico/POC**, "
        "**Gestione Rischio Asimmetrica**). Cliccando su qualsiasi riga genera automaticamente il **Piano Operativo Narrativo** "
        "con prezzi esatti, taglia in azioni e invio diretto a TradingView Pro o FinecoX."
    ),
    "🌍 Scanner Globale Indici & Ampiezza (RSP / SPY)": (
        "**Scopo Operativo & Architettura:** Confronta in un colpo d'occhio i principali indici mondiali (USA, Europa, Asia, Oro e Bitcoin) "
        "su **Percentile YTD nella nuvola storica**, **Performance del mese corrente**, **Orizzonte rolling 100% positivo** e **Punteggio Buy-the-Dip**. "
        "Integra il grafico del rapporto **`RSP / SPY` (Equal-Weight vs Market-Cap)** e il confronto con **Dow Jones** e **Russell 2000** "
        "per misurare la reale rotazione di liquidità tra mega-cap e resto del mercato."
    ),

}

if scelta_modulo in descrizioni_moduli:
    st.markdown(f"""
    <div style='background: rgba(56, 189, 248, 0.05); padding: 16px; border-radius: 12px; margin-bottom: 25px; border: 1px solid rgba(56, 189, 248, 0.15);'>
        <p style='margin:0; font-size:14px; line-height:1.6; color:#94a3b8;'>
            💡 {descrizioni_moduli[scelta_modulo]}
        </p>
    </div>
    """, unsafe_allow_html=True)

# ==============================================================================
# TAB 00: HOME PAGE — SALA OPERATIVA & MONITOR ALERT (PARTE 1/2)
# ==============================================================================
if scelta_modulo == "🏠 Home Page":

    @st.dialog("🤖 Palinsesto & Funzioni Scanner Automatici (Telegram)", width="large")
    def _mostra_info_scanner():
        st.markdown("""
        Tutti i bot girano automaticamente nel cloud tramite **GitHub Actions** e inviano notifiche al tuo bot Telegram secondo questo calendario (**ora solare italiana CET**; con l'ora legale estiva gli orari slittano avanti di **+1 ora**):
        """)
        df_bot_info = pd.DataFrame([
            {
                "Workflow GitHub": "Vigilante Alert TradingView Pro",
                "Script": "vigilante_alert_tv.py",
                "Orario (IT)": "Ogni 30 min (08:00–22:30)",
                "Giorni": "Lun–Ven",
                "Invio Telegram": "Solo su segnale",
                "Cosa controlla / Funzione": "Rottura linee orizzontali, trendline, rettangoli, scadenze verticali, EMA 200 e Z-Score su alerts_geometrici_v2.json"
            },
            {
                "Workflow GitHub": "Sentinella Portafoglio Live & VIX",
                "Script": "sentinella_portafoglio_vix.py",
                "Orario (IT)": "Al min :15 (09:15–22:15)",
                "Giorni": "Lun–Ven",
                "Invio Telegram": "Solo su allarme",
                "Cosa controlla / Funzione": "Monitora posizioni_z.json (distanza ≤ 1.5% da SL/TP), correlazione > 0.75, spike VIX (≥ 25 o +15%) e segnali ETF Fineco"
            },
            {
                "Workflow GitHub": "Radar POC Storico & Audit AI",
                "Script": "radar_poc_serale.py",
                "Orario (IT)": "17:45 (EU/ITA) | 22:15 (USA/Crypto)",
                "Giorni": "Lun–Ven",
                "Invio Telegram": "Solo su segnale",
                "Cosa controlla / Funzione": "Rimbalzi sul POC Storico (±2.5%) con Score ≥ 70 nell'Audit AI a 6 filtri + candela Marubozu/Engulfing"
            },
            {
                "Workflow GitHub": "Scanner Breakout Swing & 8-Pilastri",
                "Script": "scanner_breakout_8p.py",
                "Orario (IT)": "17:55 (EU/ITA) | 22:25 (USA/Crypto)",
                "Giorni": "Lun–Ven",
                "Invio Telegram": "Solo su segnale",
                "Cosa controlla / Funzione": "Rottura Swing High con candela Marubozu (≥ 75%), picco RVOL (≥ 1.3x), CMF > 0 e Score 8-Pilastri ≥ 75"
            },
            {
                "Workflow GitHub": "Routine Giornaliera Serale",
                "Script": "routine_giornaliera.py",
                "Orario (IT)": "22:30",
                "Giorni": "Lun–Ven",
                "Invio Telegram": "SEMPRE (Report)",
                "Cosa controlla / Funzione": "Controlla chiusura 1d/1wk su Canvas, target Z-Score su posizioni_z.json ed esposizione Gross/Net del portafoglio"
            },
            {
                "Workflow GitHub": "Routine Settimanale Weekend",
                "Script": "routine_settimanale.py",
                "Orario (IT)": "10:00",
                "Giorni": "Sabato",
                "Invio Telegram": "SEMPRE (Report)",
                "Cosa controlla / Funzione": "Pianificazione settimanale con regime S&P 500/VIX e Top 3 setup Breakout/Bottom filtrati da Random Forest AI"
            },
            {
                "Workflow GitHub": "Scanner Swing Trading Pro (Serale)",
                "Script": "scanner_swing_serale.py",
                "Orario (IT)": "18:05 (ITA) | 22:35 (USA)",
                "Giorni": "Lun–Ven",
                "Invio Telegram": "Solo su segnale",
                "Cosa controlla / Funzione": "Checklist 4 Fasi (Fondamentali 5 min, Anti-Gap Earnings > 15g, POC 90g, Rottura Max 10g Marubozu/Engulfing e Position Sizing)"
            },

        ])
        st.dataframe(df_bot_info, use_container_width=True, hide_index=True)
        st.caption("⏱️ Nota: nei momenti di punta GitHub Actions può impiegare 3–10 minuti per avviare il job dalla coda.")

    h_top1, h_top2, h_top3 = st.columns([2.7, 0.75, 0.85])
    with h_top1:
        st.subheader("🧭 Panoramica Mercati, Cross Major, Alert & Calendario Macro")
    with h_top2:
        if st.button("🤖 Info Scanner", use_container_width=True, key="btn_info_scanner_home"):
            _mostra_info_scanner()
    with h_top3:
        if st.button("🔄 Aggiorna Dati Live", use_container_width=True, key="btn_refresh_home"):
            carica_dati_home_live.clear()
            carica_calendario_macro_3stelle.clear()
            st.rerun()

            
    db_alert_home, _, _ = gestisci_alert_cloud(azione="leggi")
    db_pf_home = carica_json_cloud("posizioni_z.json")

    tickers_con_alert = [
        str(v.get("Ticker", "")).strip().upper()
        for v in db_alert_home.values()
        if isinstance(v, dict) and v.get("Stato") == "ATTIVO" and v.get("Ticker")
    ]

    posizioni_reali_home = [
        v for v in db_pf_home.values()
        if isinstance(v, dict) and v.get("Direzione") in ["LONG", "SHORT"] and v.get("Ticker_Puro")
    ]
    tickers_pf_home = [str(p.get("Ticker_Puro", "")).strip().upper() for p in posizioni_reali_home]

    tutti_tickers_home = tuple(dict.fromkeys(tickers_con_alert + tickers_pf_home))

    with st.spinner("Sincronizzazione indici macro, cross valutari, portafoglio live e flussi settoriali..."):
        macro_dati, prezzi_al_map, df_settori_h = carica_dati_home_live(tutti_tickers_home)

    @st.dialog("📊 Radiografia Quantitativa Rapida", width="large")
    def _apri_scheda_macro_rapida(simbolo_m, titolo_m):
        st.markdown(f"### {titolo_m} (`{simbolo_m}`)")
        with st.spinner(f"Elaborazione studi quantitativi su {titolo_m}..."):
            df_q = yf.download(tickers=simbolo_m, period="5y", interval="1d", auto_adjust=False, multi_level_index=False, progress=False)

        if df_q is None or df_q.empty or len(df_q) < 60:
            st.error("❌ Dati storici non sufficienti per questo strumento.")
            return

        df_q.columns = [str(c).strip() for c in df_q.columns]
        c_s = df_q["Close"].astype(float).dropna()
        h_s = df_q["High"].astype(float).reindex(c_s.index).ffill()
        l_s = df_q["Low"].astype(float).reindex(c_s.index).ffill()

        dec = 4 if ("=X" in simbolo_m or ("-USD" in simbolo_m and float(c_s.iloc[-1]) < 10)) else 2
        p_now = float(c_s.iloc[-1])
        ath_5y = float(h_s.max())
        dd_5y = ((p_now - ath_5y) / ath_5y) * 100.0 if ath_5y > 0 else 0.0

        # 1. Esponente di Hurst (126g)
        lp = np.log(c_s.tail(126).values)
        lgs = range(10, min(35, len(lp) // 2))
        tau = [max(1e-8, float(np.std(lp[lg:] - lp[:-lg]))) for lg in lgs]
        hurst_v = float(np.clip(np.polyfit(np.log(list(lgs)), np.log(tau), 1)[0] * 2.0, 0.05, 0.95)) if len(tau) >= 5 else 0.50
        reg_h = "🚀 Trend-Following" if hurst_v > 0.55 else ("🔄 Mean-Reverting" if hurst_v < 0.45 else "🎲 Random Walk")

        # 2. Triple-POC (Storico 5Y & Recente 90g)
        poc_st, _, _, _, _ = calc_vp(df_q, div=80)
        poc_90, _, _, _, _ = calc_vp(df_q.tail(90), div=60)
        dist_poc = ((p_now - poc_st) / poc_st * 100.0) if poc_st else 0.0

        # 3. Z-Score (50) & RSI (14)
        ma50, sd50 = c_s.rolling(50).mean(), c_s.rolling(50).std().replace(0, 1e-6)
        z_now = float(((c_s - ma50) / sd50).iloc[-1])
        dc = c_s.diff()
        rsi_now = float((100.0 - (100.0 / (1.0 + dc.where(dc > 0, 0).rolling(14).mean() / (-dc.where(dc < 0, 0)).rolling(14).mean().replace(0, 1e-5)))).iloc[-1])

        # 4. EMA 200 & ATR(14)
        ema200 = c_s.ewm(span=200, adjust=False).mean()
        ema200_now = float(ema200.iloc[-1])
        tr = pd.concat([h_s - l_s, (h_s - c_s.shift(1)).abs(), (l_s - c_s.shift(1)).abs()], axis=1).max(axis=1)
        atr_now = float(tr.rolling(14).mean().bfill().iloc[-1])

        k1, k2, k3, k4 = st.columns(4)
        with k1:
            st.metric("Prezzo & DD 5Y", f"{p_now:.{dec}f}", f"DD Max 5Y: {dd_5y:.1f}%", delta_color="off")
        with k2:
            st.metric("🧭 Regime Hurst", f"H = {hurst_v:.2f}", reg_h, delta_color="off")
        with k3:
            st.metric("📊 POC Storico (5Y)", f"{poc_st:.{dec}f}" if poc_st else "N/D", f"Dist: {dist_poc:+.2f}% | 90g: {poc_90:.{dec}f}" if poc_90 else "N/D")
        with k4:
            st.metric("🌀 Z-Score & RSI", f"Z: {z_now:+.2f}", f"RSI(14): {rsi_now:.1f} | ATR: {atr_now:.{dec}f}", delta_color="off")

        trend_txt = "sopra" if p_now >= ema200_now else "sotto"
        poc_txt = "sopra" if (poc_st and p_now >= poc_st) else "sotto"
        st.info(
            f"💡 **Diagnosi al Volo:** Il prezzo quota **{trend_txt} la EMA 200** (`{ema200_now:.{dec}f}`) e **{poc_txt} il POC Storico** (`{poc_st:.{dec}f}`). "
            f"Il regime statistico è **{reg_h}** (`H={hurst_v:.2f}`) con tensione **Z-Score = {z_now:+.2f}** e **RSI = {rsi_now:.1f}**."
        )

        df_p = df_q.tail(252)
        fig_pop = grp.Figure()
        fig_pop.add_trace(grp.Candlestick(
            x=df_p.index, open=df_p["Open"].astype(float), high=df_p["High"].astype(float),
            low=df_p["Low"].astype(float), close=df_p["Close"].astype(float), name=simbolo_m
        ))
        fig_pop.add_trace(grp.Scatter(x=df_p.index, y=ema200.reindex(df_p.index), mode="lines", name="EMA 200", line=dict(color="#f59e0b", width=1.6)))
        if poc_st:
            fig_pop.add_hline(y=poc_st, line_color="#ef4444", line_width=1.8, annotation_text=f"POC 5Y: {poc_st:.{dec}f}")
        if poc_90:
            fig_pop.add_hline(y=poc_90, line_color="#38bdf8", line_dash="dash", line_width=1.6, annotation_text=f"POC 90g: {poc_90:.{dec}f}")

        fig_pop.update_layout(template="plotly_dark", height=390, margin=dict(l=15, r=15, t=15, b=15), xaxis_rangeslider_visible=False, showlegend=False)
        st.plotly_chart(fig_pop, use_container_width=True, key=f"pop_chart_{simbolo_m}")

        b1, b2 = st.columns(2)
        with b1:
            if st.button("🧪 Apri Grafico Completo in TradingView Pro", type="primary", use_container_width=True, key=f"pop_tv_{simbolo_m}"):
                st.session_state["tv_test_tk"] = simbolo_m
                naviga_a("🧪 TradingView Pro")
                st.rerun()
        with b2:
            if st.button("🧭 Analizza negli 8 Pilastri", use_container_width=True, key=f"pop_8p_{simbolo_m}"):
                st.session_state["s8_custom_tk_in"] = simbolo_m
                st.session_state["auto_run_s8"] = True
                naviga_a("🧭 Scanner Quantitativo 8-Pilastri")
                st.rerun()

    st.markdown("""
    <style>
    div[class*="st-key-lente_"] button {
        background: transparent !important;
        border: none !important;
        box-shadow: none !important;
        padding: 0 4px !important;
        min-height: 0 !important;
        height: 22px !important;
        line-height: 1 !important;
        font-size: 14px !important;
    }
    </style>
    """, unsafe_allow_html=True)

    def _render_card_macro_lente(tk_sym, lbl_titolo, val_str, delta_str, is_positive, key_suffix, is_vix=False):
        key_pulita = re.sub(r"[^a-zA-Z0-9]", "", f"{key_suffix}_{tk_sym}")
        if st.button(f"{lbl_titolo}  🔍", key=f"lente_{key_pulita}", help=f"Apri radiografia quantitativa {lbl_titolo}"):
            _apri_scheda_macro_rapida(tk_sym, lbl_titolo)
        if val_str != "N/D":
            st.metric(
                label=lbl_titolo,
                label_visibility="collapsed",
                value=val_str,
                delta=delta_str,
                delta_color="inverse" if is_vix else "normal"
            )
        else:
            st.metric(label=lbl_titolo, label_visibility="collapsed", value="N/D", delta="Dati non disp.", delta_color="off")

    # 1A. FASCIA MACRO: 4 INDICI CHIAVE + 2 TERMOMETRI HIGN-LOWN (52W BREADTH)
    st.markdown("##### 🌍 1. Termometro Macro, Volatilità & Ampiezza 52W (`HIGN-LOWN`)")
    m_specs = [
        ("^GSPC", "🇺🇸 S&P 500", False, " pt"),
        ("^VIX", "⚡ Indice VIX (Paura)", True, ""),
        ("FTSEMIB.MI", "🇮🇹 FTSE MIB", False, " pt"),
        ("BTC-USD", "🪙 Bitcoin (BTC)", False, " $"),
    ]
    cols_macro = st.columns(6)
    for idx_mc, (tk_m, lbl_m, is_vix, unit_m) in enumerate(m_specs):
        with cols_macro[idx_mc]:
            info_m = macro_dati.get(tk_m)
            if info_m:
                p_m, c_1d, dd_m = info_m["prezzo"], info_m["chg_1d"], info_m["dd_6m"]
                val_str = f"{p_m:,.2f}{unit_m}" if p_m < 10000 else f"{p_m:,.0f}{unit_m}"
                sub_str = f"{c_1d:+.2f}% oggi | DD: {dd_m:.1f}%"
                _render_card_macro_lente(tk_m, lbl_m, val_str, sub_str, (c_1d >= 0), "mc", is_vix=is_vix)
            else:
                _render_card_macro_lente(tk_m, lbl_m, "N/D", "", True, "mc", is_vix=is_vix)

    # Card 5: HIGN-LOWN S&P 500
    with cols_macro[4]:
        if st.button("📶 HIGN-LOWN USA  ↗️", key="lente_hl_sp500", help="Apri studio completo Ampiezza 52W High-Low"):
            naviga_a("📶 Ampiezza 52W High-Low (HIGN-LOWN)")
            st.rerun()
        hl_sp = macro_dati.get("HL_SP500")
        if hl_sp:
            net_sp = hl_sp["net"]
            st.metric(
                label="HIGN-LOWN USA",
                label_visibility="collapsed",
                value=f"{net_sp:+d}",
                delta=f"Max 52W: {hl_sp['nh']} | Min: {hl_sp['nl']}",
                delta_color="normal"
            )
        else:
            st.metric(label="HIGN-LOWN USA", label_visibility="collapsed", value="N/D", delta="Dati non disp.", delta_color="off")

    # Card 6: HIGN-LOWN FTSE MIB
    with cols_macro[5]:
        if st.button("📶 HIGN-LOWN ITA  ↗️", key="lente_hl_ftsemib", help="Apri studio completo Ampiezza 52W High-Low"):
            naviga_a("📶 Ampiezza 52W High-Low (HIGN-LOWN)")
            st.rerun()
        hl_it = macro_dati.get("HL_FTSEMIB")
        if hl_it:
            net_it = hl_it["net"]
            st.metric(
                label="HIGN-LOWN ITA",
                label_visibility="collapsed",
                value=f"{net_it:+d}",
                delta=f"Max 52W: {hl_it['nh']} | Min: {hl_it['nl']}",
                delta_color="normal"
            )
        else:
            st.metric(label="HIGN-LOWN ITA", label_visibility="collapsed", value="N/D", delta="Dati non disp.", delta_color="off")

    # 1B. MATRICE VALUTE SPECULARI
    st.markdown("##### 💱 Matrice Valute & Correlazioni Speculari (Sopra: USD Denominatore / DXY — Sotto: USD Numeratore / Euro)")

    fx_riga_sopra = [
        ("EURUSD=X", "🇪🇺/🇺🇸 EUR / USD", 4),
        ("GBPUSD=X", "🇬🇧/🇺🇸 GBP / USD", 4),
        ("AUDUSD=X", "🇦🇺/🇺🇸 AUD / USD", 4),
        ("NZDUSD=X", "🇳🇿/🇺🇸 NZD / USD", 4),
        ("DX-Y.NYB", "💵 Dollar Index (DXY)", 2),
    ]
    cols_fx_top = st.columns(5)
    for idx_ft, (tk_ft, lbl_ft, dec_ft) in enumerate(fx_riga_sopra):
        with cols_fx_top[idx_ft]:
            info_ft = macro_dati.get(tk_ft)
            if info_ft:
                c_1d = info_ft["chg_1d"]
                _render_card_macro_lente(tk_ft, lbl_ft, f"{info_ft['prezzo']:.{dec_ft}f}", f"{c_1d:+.2f}% oggi", (c_1d >= 0), "fxt")
            else:
                _render_card_macro_lente(tk_ft, lbl_ft, "N/D", "", True, "fxt")

    fx_riga_sotto = [
        ("CHF=X", "🇺🇸/🇨🇭 USD / CHF (Inv. EUR)", 4),
        ("JPY=X", "🇺🇸/🇯🇵 USD / JPY", 2),
        ("CAD=X", "🇺🇸/🇨🇦 USD / CAD (Inv. AUD)", 4),
        ("EURCHF=X", "🇪🇺/🇨🇭 EUR / CHF", 4),
        ("FXE", "🇪🇺 Euro Index (ETF FXE)", 2),
    ]
    cols_fx_bot = st.columns(5)
    for idx_fb, (tk_fb, lbl_fb, dec_fb) in enumerate(fx_riga_sotto):
        with cols_fx_bot[idx_fb]:
            info_fb = macro_dati.get(tk_fb)
            if info_fb:
                c_1d = info_fb["chg_1d"]
                _render_card_macro_lente(tk_fb, lbl_fb, f"{info_fb['prezzo']:.{dec_fb}f}", f"{c_1d:+.2f}% oggi", (c_1d >= 0), "fxb")
            else:
                _render_card_macro_lente(tk_fb, lbl_fb, "N/D", "", True, "fxb")

    st.markdown("---")
    
    # 2. FASCIA CENTRALE: CENTRO ALLARMI PRIORITARI & RADAR ROTAZIONE SETTORIALE
    col_left_home, col_right_home = st.columns([1.25, 1.0])

    with col_left_home:
        # WIDGET RAPIDO: SINTESI PORTAFOGLIO LIVE
        st.markdown("##### ⚖️ Sintesi Portafoglio Live (Posizioni Reali)")
        if posizioni_reali_home:
            long_h, short_h, pnl_tot_h = 0.0, 0.0, 0.0
            for p_h in posizioni_reali_home:
                tk_h = str(p_h.get("Ticker_Puro", "")).strip().upper()
                qty_h = float(p_h.get("Taglia_Pz", 0.0))
                p_carico = float(p_h.get("Prezzo_Ingresso", 0.0))
                p_live_h = prezzi_al_map.get(tk_h, p_carico)
                noz_h = qty_h * p_live_h

                if p_h.get("Direzione") == "LONG":
                    long_h += noz_h
                    pnl_tot_h += (p_live_h - p_carico) * qty_h
                else:
                    short_h += noz_h
                    pnl_tot_h += (p_carico - p_live_h) * qty_h

            gross_h = long_h + short_h
            net_h = long_h - short_h
            
            val_pf = "€"
            pf_w1, pf_w2, pf_w3 = st.columns(3)
            with pf_w1:
                st.metric("Posizioni Reali", f"{len(posizioni_reali_home)} attive", f"L: {long_h:,.0f} | S: {short_h:,.0f}", delta_color="off")
            with pf_w2:
                st.metric("Gross / Net Exp.", f"{gross_h:,.0f}", f"Net: {net_h:+,.0f}", delta_color="off")
            with pf_w3:
                st.metric("PnL Aperto Live", f"{pnl_tot_h:+,.2f}", "Prezzi aggiornati", delta_color="normal")
        else:
            st.info("📭 Nessuna posizione reale aperta in `posizioni_z.json`.")

        st.button(
            "⚖️ Apri Gestione Portafoglio Live (Dettaglio & Correlazioni)",
            use_container_width=True,
            key="home_btn_open_pf",
            on_click=lambda: naviga_a("⚖️ Gestione Portafoglio Live (Gross/Net & Corr)")
        )
        st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)
        
        st.markdown("##### 🚨 2. Centro Allarmi & Scadenze Temporali (In Primo Piano)")
        righe_alert_home = []
        oggi_dt = pd.Timestamp.now().normalize()

        for k_a, v_a in db_alert_home.items():
            if not isinstance(v_a, dict) or v_a.get("Stato") != "ATTIVO":
                continue
            tk_a = str(v_a.get("Ticker", "")).upper()
            tipo_a = str(v_a.get("Tipo_Geometria", "")).lower()
            regola_a = str(v_a.get("Regola", ""))
            tf_a = str(v_a.get("Timeframe_Label", v_a.get("Timeframe", "")))

            if tipo_a == "vertical":
                data_scad = pd.to_datetime(str(v_a.get("x0", ""))[:10], errors="coerce")
                gg_manc = int((data_scad - oggi_dt).days) if pd.notna(data_scad) else 999
                priorita_score = abs(gg_manc)
                urgenza = "🔥 OGGI / SCADUTO" if gg_manc <= 0 else (f"⏳ TRA {gg_manc} GG" if gg_manc <= 7 else f"📅 Tra {gg_manc} gg")
                righe_alert_home.append({
                    "Urgenza": urgenza,
                    "Ticker": tk_a,
                    "Tipo": "TEMPO",
                    "Dettaglio / Regola": regola_a,
                    "Distanza": f"{gg_manc} gg",
                    "Timeframe": tf_a,
                    "_ord": priorita_score
                })
            else:
                target_p = float(v_a.get("y0", 0.0))
                curr_p = prezzi_al_map.get(tk_a, 0.0)
                if curr_p > 0 and target_p > 0:
                    dist_pct = ((target_p - curr_p) / curr_p) * 100.0
                    abs_d = abs(dist_pct)
                    urgenza = "🚨 VICINISSIMO (<1.5%)" if abs_d <= 1.5 else ("🟠 IN AVVICINAMENTO (<4%)" if abs_d <= 4.0 else "🟢 MONITORATO")
                    dist_str = f"{dist_pct:+.2f}% (Att: {curr_p:.2f})"
                else:
                    abs_d = 50.0
                    urgenza = "🟢 ATTIVO"
                    dist_str = f"Target: {target_p:.2f}"

                righe_alert_home.append({
                    "Urgenza": urgenza,
                    "Ticker": tk_a,
                    "Tipo": tipo_a.upper(),
                    "Dettaglio / Regola": regola_a,
                    "Distanza": dist_str,
                    "Timeframe": tf_a,
                    "_ord": abs_d
                })

        if righe_alert_home:
            df_al_h = pd.DataFrame(righe_alert_home).sort_values(by="_ord", ascending=True).drop(columns=["_ord"]).reset_index(drop=True)
            st.caption("💡 Clicca su una riga dell'alert per aprire immediatamente il grafico del titolo su **TradingView Pro**.")
            ev_al_home = st.dataframe(
                df_al_h,
                use_container_width=True,
                hide_index=True,
                height=310,
                on_select="rerun",
                selection_mode="single-row",
                key="home_alerts_table"
            )
            sel_al = ev_al_home.get("selection", {}).get("rows", []) if isinstance(ev_al_home, dict) else getattr(ev_al_home.selection, "rows", [])
            if len(sel_al) > 0 and sel_al[0] < len(df_al_h):
                tk_jump_al = str(df_al_h.iloc[sel_al[0]]["Ticker"])
                def _apri_al_tv(s_tk=tk_jump_al):
                    st.session_state["tv_test_tk"] = s_tk
                    st.session_state["menu_navigazione_moduli"] = "🧪 TradingView Pro"
                    naviga_a("🧪 TradingView Pro")
                st.button(f"🧪 Apri Subito {tk_jump_al} su TradingView Pro", type="primary", use_container_width=True, on_click=_apri_al_tv)
        else:
            st.info("📭 Nessun alert attivo trovato in `alerts_geometrici_v2.json`. Disegna una linea o una scadenza temporale in **TradingView Pro** per vederla qui in primo piano.")
    # ==========================================================================
    # TAB 00: HOME PAGE — RADAR SETTORI, CALENDARIO 3 STELLE & HUB (PARTE 2/2)
    # ==========================================================================
    with col_right_home:
        st.markdown("##### 💰 3. Radar Rotazione Settoriale (Dove Entrano i Soldi)")
        if not df_settori_h.empty:
            fig_sec_h = grp.Figure()
            df_plot_s = df_settori_h.iloc[::-1]
            bar_cols = ["#22c55e" if sc >= 60 else ("#38bdf8" if sc >= 40 else "#ef4444") for sc in df_plot_s["Score"]]
            fig_sec_h.add_trace(grp.Bar(
                x=df_plot_s["Score"],
                y=df_plot_s["Ticker"] + " — " + df_plot_s["Settore"].str.slice(0, 18),
                orientation="h",
                marker_color=bar_cols,
                text=[f"{int(s)}/100 ({r:+.1f}%)" for s, r in zip(df_plot_s["Score"], df_plot_s["RS 1M %"])],
                textposition="auto"
            ))
            fig_sec_h.update_layout(
                template="plotly_dark",
                height=340,
                margin=dict(l=10, r=15, t=10, b=10),
                xaxis=dict(title="Smart Money Score (0–100)", range=[0, 105]),
                yaxis=dict(title="")
            )
            st.plotly_chart(fig_sec_h, use_container_width=True, key="home_sector_rotation_chart")
        else:
            st.warning("Dati settoriali non disponibili al momento.")

    st.markdown("---")

    # 4. CALENDARIO MACROECONOMICO DINAMICO — LINGUETTE GIORNI LAVORATIVI (TUTTE LE NEWS 3 STELLE)
    st.markdown("##### 📰 4. Calendario Macroeconomico Dinamico — Solo News ⭐⭐⭐ (Tutti i Mercati)")
    df_macro_3s = carica_calendario_macro_3stelle()

    if not df_macro_3s.empty:
        giorni_disponibili = list(dict.fromkeys(df_macro_3s["Tab_Giorno"].tolist()))
        st.caption("💡 Clicca sulle linguette dei giorni lavorativi per scorrere tutte le notizie macro ad alto impatto (3 Stelle) in orario italiano.")

        tabs_giorni = st.tabs(giorni_disponibili)
        for tab_g, nome_tab_g in zip(tabs_giorni, giorni_disponibili):
            with tab_g:
                df_g_sel = df_macro_3s[df_macro_3s["Tab_Giorno"] == nome_tab_g][
                    ["Ora (IT)", "Impatto", "Area / Valuta", "Evento Macroeconomico (3 Stelle)", "Attuale", "Previsto", "Precedente"]
                ].reset_index(drop=True)

                if "OGGI" in nome_tab_g:
                    st.warning(f"⚠️ **Attenzione Volatilità Oggi:** {len(df_g_sel)} eventi macro a 3 Stelle in programma.")

                st.dataframe(
                    df_g_sel,
                    use_container_width=True,
                    hide_index=True,
                    height=min(300, 42 + len(df_g_sel) * 36)
                )
    else:
        st.info("✅ Nessun evento macroeconomico a 3 Stelle trovato per la finestra selezionata.")

    st.markdown("---")    

    # 5. HUB STUDI DIVISI PER CATEGORIA (PANNELLI INTERATTIVI)
    st.markdown("##### 🗂️ 5. Esplora i Laboratori Quantitativi per Categoria")

    CATEGORIE_STUDI = {
        "📊 Area Analisi Tecnica & Grafica": {
            "sottotitolo": "Workstation grafiche, profili volumetrici multi-orizzonte, livelli istituzionali, breakout e Smart Money Concepts.",
            "badge": "4 Studi Disponibili",
            "key_cat": "cat_tec_graf",
            "moduli": [
                {
                    "titolo": "🧪 TradingView Pro",
                    "desc": "Grafici multi-timeframe, livelli istituzionali (PWH/PMH), disegni interattivi e salvataggio alert su GitHub.",
                    "key_btn": "go_tv_cat"
                },
                {
                    "titolo": "📊 Swing-to-Swing Volume Profile",
                    "desc": "Volume Profile e POC calcolati su ogni singola gamba di rialzo e ribasso per individuare accumulo, distribuzione e assorbimento.",
                    "key_btn": "go_sw_vp_cat"
                },
                {
                    "titolo": "📁 Analisi Triple-POC",
                    "desc": "Scanner Volumetrico su 3 orizzonti (Storico, ATH, Recente), Falling Wedge, Marubozu e livello Entry/SL/TP.",
                    "key_btn": "go_poc_cat"
                },
                {
                    "titolo": "🚀 Breakout Swing & Higher Low",
                    "desc": "Livelli a gradini su tutti gli Swing High (gialli) e Higher Low (azzurri) con backtest multi-frazione e Break-Even.",
                    "key_btn": "go_brk_cat"
                },
                {
                    "titolo": "📐 Strategia CHoCH + BOS + Fibonacci",
                    "desc": "Inversioni Smart Money: rottura BOS/CHoCH, ritracciamento Zona OTE (0.618–0.786) e target TP1/TP2/TP3.",
                    "key_btn": "go_choch_cat"
                },
            ]
        },
        "🤖 Area Scanner & Verdetti AI": {
            "sottotitolo": "Algoritmi decisionali multi-fattore, audit AI a 6 filtri e screening automatico sui panieri globali.",
            "badge": "3 Studi Disponibili",
            "key_cat": "cat_scan_ai",
            "moduli": [
                {
                    "titolo": "🎯 Radar POC & Audit AI",
                    "desc": "Scansiona i titoli in area ±2% sul POC Storico, confronta il DD con l'indice ed esegue l'Audit AI a 6 filtri per l'ingresso.",
                    "key_btn": "go_conf_cat"
                },
                {
                    "titolo": "🚦 Verdetto Quantitativo (Compra/Scarta)",
                    "desc": "Unisce 7 studi statistici e volumetrici in un solo clic e ti dice se comprare il titolo, a che prezzo e con quale size.",
                    "key_btn": "go_verdetto_cat"
                },
                {
                    "titolo": "🧭 Scanner Quantitativo 8-Pilastri",
                    "desc": "Fusione completa tra Scanner 5-Fattori e Semaforo Quantitativo (ATH, RS, PAC 36M, SMA 200, Hurst, Triple-POC, Shuffle, Ergodicità e VaR).",
                    "key_btn": "go_8pilastri_cat"
                },
                {
                    "titolo": "💤 Aziende da Coma",
                    "desc": "Screener ≥20Y storico, tutti i 3 POC sotto il prezzo, Rolling 5Y positivi e studio degli eccessi.",
                    "key_btn": "go_coma_cat"
                },
                {
                    "titolo": "🎯 Checklist Swing Trading Pro",
                    "desc": "Scanner multi-paniere & analisi singola a 4 Fasi con Piano Operativo Narrativo step-by-step e Position Sizing.",
                    "key_btn": "go_sw_chk_cat"
                },
            ]
        },
        "📉 Area Rischio, Volatilità & Drawdown": {
            "sottotitolo": "Analisi econometrica GARCH, statistiche di profondità/recupero dei drawdown e calibrazione leva.",
            "badge": "3 Studi Disponibili",
            "key_cat": "cat_risk_dd",
            "moduli": [
                {
                    "titolo": "⛓️ Catena Opzioni, Open Interest & Max Pain (Call / Put)",
                    "desc": "Muri di Open Interest (Call Wall / Put Wall), livello magnetico Max Pain, Put/Call Ratio e Volatility Smile.",
                    "key_btn": "go_opt_cat"
                },
                {
                    "titolo": "📉 Studio Drawdown & Futures",
                    "desc": "Statistica profondità/durata dei cali, tempi stimati di recupero, Forza Relativa (RS) e flussi Smart Money.",
                    "key_btn": "go_dd_cat"
                },
                {
                    "titolo": "📈 Analisi GARCH Volatilità",
                    "desc": "Modellazione econometrica GJR-GARCH / EGARCH per individuare Squeeze e picchi di panico prima del trend.",
                    "key_btn": "go_garch_cat"
                },
                {
                    "titolo": "📊 Dashboard Drawdown & Recovery",
                    "desc": "Confronta mercati USA, Italia ed Europa su rischio, CAGR e % di recupero per fasce di drawdown (-10% / -80%).",
                    "key_btn": "go_dd_rec_cat"
                },
            ]
        },        
        "💼 Area Portafoglio, Allocation & Bond": {
            "sottotitolo": "Ottimizzazione pesi Markowitz, Risk Parity, gestione esposizione live e simulazione BTP / Obbligazioni.",
            "badge": "3 Studi Attivi",
            "key_cat": "cat_port_bond",
            "moduli": [
                {
                    "titolo": "📈 Frontiera Efficiente Markowitz",
                    "desc": "Trova l'allocazione matematica ottimale (Max Sharpe e Minima Volatilità) con simulazione Monte Carlo.",
                    "key_btn": "go_mk_cat"
                },
                {
                    "titolo": "🏛️ Simulatore Obbligazioni & BTP",
                    "desc": "Calcola TIR, MIRR, cedole step-up e guadagno reale nettissimo dopo tasse (12,5%/26%) e bollo (0,20%).",
                    "key_btn": "go_bond_cat"
                },
                {
                    "titolo": "⚖️ Gestione Portafoglio Live (Gross/Net & Corr)",
                    "desc": "Monitora esposizione Lorda/Netta, correlazione live tra posizioni aperte e ribilanciamento Risk-Parity.",
                    "key_btn": "go_pf_live_cat"
                },
                {
                    "titolo": "📊 Comparazione Asset",
                    "desc": "Confronto storico multi-asset (dal 1950): scala log, Rolling Returns 1–20Y, Drawdown Underwater e Heatmap.",
                    "key_btn": "go_comp_asset"
                },
            ]
        },
        "🔬 Area Statistica, Regimi & Stagionalità": {
            "sottotitolo": "Identificazione regimi Hurst/ADF, anomalie calendariali con T-Test e permutazioni Monte Carlo Shuffle.",
            "badge": "3 Studi Attivi",
            "key_cat": "cat_stat_reg",
            "moduli": [
                {
                    "titolo": "🌪️ Entropia dei Mercati",
                    "desc": "Shannon (Returns, Volatilità, Skewness), Permutation Entropy (P33), Forward Returns, Scatter r/p-value e Heatmap.",
                    "key_btn": "go_entropia_cat"  
                },
                {
                    "titolo": "🏔️ Picchi Annuali & Rendimenti Forward",
                    "desc": "Identifica in quali mesi dell'anno l'asset segna il massimo prima di ritracciare e mappa i rendimenti forward (1W–12M).",
                    "key_btn": "go_picchi_cat"
                },
                {
                    "titolo": "📉 Gap Negativo & Nuovo Minimo (Weekly)",
                    "desc": "Event study settimanale su gap ribassisti + nuovi minimi rolling, heatmap robustezza e rischio drawdown.",
                    "key_btn": "go_gap_wk_cat"
                },
                {
                    "titolo": "🧭 Regime Hurst & Test ADF",
                    "desc": "Misura la memoria dell'asset (Trend-Following H > 0.55 vs Mean-Reverting H < 0.45) e la stazionarietà.",
                    "key_btn": "go_hurst_cat"
                },
                {
                    "titolo": "📅 Scanner Stagionalità & T-Test",
                    "desc": "Matrice rendimenti mensili/settimanali e Test T di Student per isolare anomalie statisticamente significative.",
                    "key_btn": "go_seas_cat"
                },
                {
                    "titolo": "🔀 Test di Shuffle & Drift",
                    "desc": "Mescola 1.000+ volte i rendimenti storici per verificare se il trend è reale o frutto del caso.",
                    "key_btn": "go_shuf_cat"
                },
            ]
        },
        "🎯 Area Pattern, Buyback & Trimestrali": {
            "sottotitolo": "Arbitraggio Market Neutral su coppie cointegrate, deriva post-trimestrale (PEAD) e riacquisti azioni proprie.",
            "badge": "3 Studi Attivi",
            "key_cat": "cat_pat_bb",
            "moduli": [
                {
                    "titolo": "⚖️ Pairs Trading & Cointegrazione",
                    "desc": "Arbitraggio Market Neutral basato sul test di Engle-Granger, Half-Life e Z-Score dello spread.",
                    "key_btn": "go_pairs_cat"
                },
                {
                    "titolo": "📊 Event Study Trimestrali (PEAD)",
                    "desc": "Misura l'Alpha post-trimestrale dopo una sorpresa sugli utili e segnala il rischio gap imminente.",
                    "key_btn": "go_pead_cat"
                },
                {
                    "titolo": "💎 Edge Statistico Buyback",
                    "desc": "Analizza i riacquisti azioni proprie dai bilanci ufficiali e calcola l'extra-rendimento a +20/+60 giorni.",
                    "key_btn": "go_bb_cat"
                },
            ]
        },
        "🧪 Area Stress Test, Simulazioni & AI": {
            "sottotitolo": "Simulazioni stocastiche Monte Carlo/VaR, validazione anti-overfitting Walk-Forward e filtri Random Forest.",
            "badge": "3 Studi Attivi",
            "key_cat": "cat_stress_ai",
            "moduli": [
                {
                    "titolo": "🎲 Monte Carlo & Value at Risk",
                    "desc": "Proietta migliaia di scenari futuri (GBM & Bootstrap) con Fan Chart e calcolo VaR/CVaR 95%.",
                    "key_btn": "go_mc_cat"
                },
                {
                    "titolo": "🤖 Meta-Labeling AI (Random Forest)",
                    "desc": "Addestra un modello Random Forest sui fattori quantitativi per stimare la probabilità di successo del trade.",
                    "key_btn": "go_rf_cat"
                },
                {
                    "titolo": "🔬 Walk-Forward & Deflated Sharpe",
                    "desc": "Valida le strategie su finestre al buio Out-of-Sample e calcola il Deflated Sharpe Ratio anti-overfitting.",
                    "key_btn": "go_wf_cat"
                },
            ]
        },
        "📡 Area Segnali, Macro Breadth & Esecuzione FinecoX": {
            "sottotitolo": "Screener Indici/VIX con backtest ETF Fineco, indicatore stress Market Breadth, Scanner Globale e ticket ordini.",
            "badge": "4 Studi Attivi",
            "key_cat": "cat_oms_macro",
            "moduli": [
                {
                    "titolo": "🛡️ Screener Indici & VIX",
                    "desc": "Correlazione rolling Indici/VIX, p-value, regimi di panico, monitor VVIX e segnali swing su ETF Fineco.",
                    "key_btn": "go_vix_cat"
                },
                {
                    "titolo": "📉 Drop Giornaliero Cumulato",
                    "desc": "Misura lo stress interno (Market Breadth) contando i crolli giornalieri su S&P 500 e NASDAQ 100.",
                    "key_btn": "go_drop_cat"
                },
                {
                    "titolo": "🌍 Scanner Globale Indici & Ampiezza (RSP / SPY)",
                    "desc": "Tabella comparativa indici mondiali (percentili YTD, Buy-the-Dip) e rapporto RSP/SPY per la rotazione di liquidità.",
                    "key_btn": "go_glob_cat"
                },
                {
                    "titolo": "🤖 Esecuzione OMS / EMS (Bracket API)",
                    "desc": "Genera ticket operativi FinecoX (Entry + Stop Loss + Take Profit), calcola commissioni e esporta Basket CSV.",
                    "key_btn": "go_oms_cat"
                },
                {
                    "titolo": "📶 Ampiezza 52W High-Low (HIGN-LOWN)",
                    "desc": "Differenza netta Nuovi Massimi vs Nuovi Minimi a 52 settimane, zone di capitolazione e divergenze indice.",
                    "key_btn": "go_hign_lown_cat"
                },

            ]
        },


    }

    cat_items = list(CATEGORIE_STUDI.items())
    for r_idx in range(0, len(cat_items), 3):
        riga_cat = cat_items[r_idx:r_idx + 3]
        cols_cat = st.columns(3)
        for idx_cat, (nome_cat, info_cat) in enumerate(riga_cat):
            with cols_cat[idx_cat]:
                elenco_nomi = " • ".join([m["titolo"].split(" ", 1)[1] for m in info_cat["moduli"]])
                num_studi_reali = len(info_cat["moduli"])
                badge_auto = f"{num_studi_reali} Studi Attivi" if num_studi_reali != 1 else "1 Studio Attivo"
                st.markdown(f"""
                <div style='background: linear-gradient(145deg, rgba(15, 23, 42, 0.85) 0%, rgba(17, 24, 39, 0.95) 100%); border: 1px solid rgba(56, 189, 248, 0.35); border-radius: 14px; padding: 18px; min-height: 185px; margin-bottom: 10px; box-shadow: 0 6px 20px rgba(0,0,0,0.35);'>
                    <div style='display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;'>
                        <span style='font-size: 16px; font-weight: 700; color: #38bdf8;'>{nome_cat}</span>
                        <span style='background: rgba(56, 189, 248, 0.15); color: #7dd3fc; font-size: 11px; font-weight: 600; padding: 3px 8px; border-radius: 999px; white-space: nowrap;'>{badge_auto}</span>
                    </div>
                    <div style='font-size: 13px; color: #cbd5e1; line-height: 1.5; margin-bottom: 12px;'>{info_cat['sottotitolo']}</div>
                    <div style='font-size: 11.5px; color: #94a3b8; border-top: 1px solid rgba(148, 163, 184, 0.15); padding-top: 8px;'>
                        📌 <b>Include:</b> {elenco_nomi}
                    </div>
                </div>
                """, unsafe_allow_html=True)

                def _apri_categoria(dest_cat=nome_cat):
                    naviga_a(dest_cat)

                st.button(
                    f"Apri {nome_cat.split(' ', 1)[1]} ➡️",
                    type="primary",
                    use_container_width=True,
                    key=info_cat["key_cat"],
                    on_click=_apri_categoria
                )
        st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

# ==============================================================================
# PAGINE DEDICATE ALLE CATEGORIE DI STUDI
# ==============================================================================
CATEGORIE_PAGINE = {
    "📊 Area Analisi Tecnica & Grafica": {
        "descrizione": "Strumenti avanzati per l'analisi grafica, i nodi volumetrici multi-orizzonte, breakout e Smart Money Concepts.",
        "moduli": [
            {
                "titolo": "🧪 TradingView Pro",
                "desc": "Grafici multi-timeframe, livelli istituzionali (PWH/PMH), disegni interattivi e salvataggio alert su GitHub.",
                "key_btn": "go_tv_sub"
            },
            {
                "titolo": "📊 Swing-to-Swing Volume Profile",
                "desc": "Volume Profile e POC calcolati su ogni singola gamba di rialzo e ribasso per individuare accumulo, distribuzione e assorbimento.",
                "key_btn": "go_sw_vp_sub"
            },
            {
                "titolo": "📁 Analisi Triple-POC",
                "desc": "Scanner Volumetrico su 3 orizzonti (Storico, ATH, Recente), Falling Wedge, Marubozu e livello Entry/SL/TP.",
                "key_btn": "go_poc_sub"
            },
            {
                "titolo": "🚀 Breakout Swing & Higher Low",
                "desc": "Livelli a gradini su tutti gli Swing High (gialli) e Higher Low (azzurri) con backtest multi-frazione e Break-Even.",
                "key_btn": "go_brk_sub"
            },
            {
                "titolo": "📐 Strategia CHoCH + BOS + Fibonacci",
                "desc": "Inversioni Smart Money: rottura BOS/CHoCH, ritracciamento Zona OTE (0.618–0.786) e target TP1/TP2/TP3.",
                "key_btn": "go_choch_sub"
            },
        ]
    },

    "🤖 Area Scanner & Verdetti AI": {
        "descrizione": "Motori quantitativi multi-fattore e intelligenza artificiale per filtrare i migliori titoli del mercato.",
        "moduli": [
            {
                "titolo": "🎯 Radar POC & Audit AI",
                "desc": "Scansiona i titoli in area ±2% sul POC Storico, confronta il DD con l'indice ed esegue l'Audit AI a 6 filtri per l'ingresso.",
                "key_btn": "go_conf_sub"
            },
            {
                "titolo": "🚦 Verdetto Quantitativo (Compra/Scarta)",
                "desc": "Unisce 7 studi statistici e volumetrici in un solo clic e ti dice se comprare il titolo, a che prezzo e con quale size.",
                "key_btn": "go_verdetto_sub"
            },
            {
                "titolo": "🧭 Scanner Quantitativo 8-Pilastri",
                "desc": "Fusione completa tra Scanner 5-Fattori e Semaforo Quantitativo (ATH, RS, PAC 36M, SMA 200, Hurst, Triple-POC, Shuffle, Ergodicità e VaR).",
                "key_btn": "go_8pilastri_sub"
            },
                {
                    "titolo": "💤 Aziende da Coma",
                    "desc": "Screener ≥20Y storico, tutti i 3 POC sotto il prezzo, Rolling 5Y positivi e studio degli eccessi.",
                    "key_btn": "go_coma_sub"
                },

                {
                    "titolo": "🎯 Checklist Swing Trading Pro",
                    "desc": "Scanner multi-paniere & analisi singola a 4 Fasi con Piano Operativo Narrativo step-by-step e Position Sizing.",
                    "key_btn": "go_sw_chk_sub" 
                },
        ]
    },
    "📉 Area Rischio, Volatilità & Drawdown": {
        "descrizione": "Laboratori econometrici per misurare la volatilità GARCH, i tempi di recupero dei drawdown e la leva prudenziale.",
        "moduli": [
            {
                "titolo": "⛓️ Catena Opzioni, Open Interest & Max Pain (Call / Put)",
                "desc": "Muri di Open Interest (Call Wall / Put Wall), livello magnetico Max Pain, Put/Call Ratio e Volatility Smile.",
                "key_btn": "go_opt_sub"
            },
            {
                "titolo": "📉 Studio Drawdown & Futures",
                "desc": "Statistica profondità/durata dei cali, tempi stimati di recupero, Forza Relativa (RS) e flussi Smart Money.",
                "key_btn": "go_dd_sub"
            },
            {
                "titolo": "📈 Analisi GARCH Volatilità",
                "desc": "Modellazione econometrica GJR-GARCH / EGARCH per individuare Squeeze e picchi di panico prima del trend.",
                "key_btn": "go_garch_sub"
            },
            {
                "titolo": "📊 Dashboard Drawdown & Recovery",
                "desc": "Confronta mercati USA, Italia ed Europa su rischio, CAGR e % di recupero per fasce di drawdown (-10% / -80%).",
                "key_btn": "go_dd_rec_sub"
            },
        ]
    },
    "💼 Area Portafoglio, Allocation & Bond": {
        "descrizione": "Strumenti quantitativi per l'ottimizzazione dei pesi di portafoglio, la decorrelazione e l'analisi obbligazionaria.",
        "moduli": [
            {
                "titolo": "📈 Frontiera Efficiente Markowitz",
                "desc": "Trova l'allocazione matematica ottimale (Max Sharpe e Minima Volatilità) con simulazione Monte Carlo.",
                "key_btn": "go_mk_sub"
            },
            {
                "titolo": "🏛️ Simulatore Obbligazioni & BTP",
                "desc": "Calcola TIR, MIRR, cedole step-up e guadagno reale nettissimo dopo tasse (12,5%/26%) e bollo (0,20%).",
                "key_btn": "go_bond_sub"
            },
            {
                "titolo": "⚖️ Gestione Portafoglio Live (Gross/Net & Corr)",
                "desc": "Monitora esposizione Lorda/Netta, correlazione live tra posizioni aperte e ribilanciamento Risk-Parity.",
                "key_btn": "go_pf_live_sub"
            },
            {
                "titolo": "📊 Comparazione Asset",
                "desc": "Confronto storico multi-asset (dal 1950): scala log, Rolling Returns 1–20Y, Drawdown Underwater e Heatmap.",
                "key_btn": "go_comp_asset_sub"
            },
        ]
    },
    "🔬 Area Statistica, Regimi & Stagionalità": {
        "descrizione": "Test econometrici e statistici per identificare la personalità del prezzo, la stagionalità e la solidità del drift.",
        "moduli": [
             {
                "titolo": "🌪️ Entropia dei Mercati",
                "desc": "Shannon (Returns, Volatilità, Skewness), Permutation Entropy (P33), Forward Returns, Scatter r/p-value e Heatmap.",
                "key_btn": "go_entropia_sub"  
            },
            {
                "titolo": "🏔️ Picchi Annuali & Rendimenti Forward",
                "desc": "Identifica in quali mesi dell'anno l'asset segna il massimo prima di ritracciare e mappa i rendimenti forward (1W–12M).",
                "key_btn": "go_picchi_sub"
            },
            {
                "titolo": "📉 Gap Negativo & Nuovo Minimo (Weekly)",
                "desc": "Event study settimanale su gap ribassisti + nuovi minimi rolling, heatmap robustezza e rischio drawdown.",
                "key_btn": "go_gap_wk_sub"
            },
            {
                "titolo": "🧭 Regime Hurst & Test ADF",
                "desc": "Misura la memoria dell'asset (Trend-Following H > 0.55 vs Mean-Reverting H < 0.45) e la stazionarietà.",
                "key_btn": "go_hurst_sub"
            },
            {
                "titolo": "📅 Scanner Stagionalità & T-Test",
                "desc": "Matrice rendimenti mensili/settimanali e Test T di Student per isolare anomalie statisticamente significative.",
                "key_btn": "go_seas_sub"
            },
            {
                "titolo": "🔀 Test di Shuffle & Drift",
                "desc": "Mescola 1.000+ volte i rendimenti storici per verificare se il trend è reale o frutto del caso.",
                "key_btn": "go_shuf_sub"
            },
        ]
    },
    "🎯 Area Pattern, Buyback & Trimestrali": {
        "descrizione": "Strategie quantitative basate su inefficienze strutturali: cointegrazione statistica, trimestrali e buyback aziendali.",
        "moduli": [
            {
                "titolo": "⚖️ Pairs Trading & Cointegrazione",
                "desc": "Arbitraggio Market Neutral basato sul test di Engle-Granger, Half-Life e Z-Score dello spread.",
                "key_btn": "go_pairs_sub"
            },
            {
                "titolo": "📊 Event Study Trimestrali (PEAD)",
                "desc": "Misura l'Alpha post-trimestrale dopo una sorpresa sugli utili e segnala il rischio gap imminente.",
                "key_btn": "go_pead_sub"
            },
            {
                "titolo": "💎 Edge Statistico Buyback",
                "desc": "Analizza i riacquisti azioni proprie dai bilanci ufficiali e calcola l'extra-rendimento a +20/+60 giorni.",
                "key_btn": "go_bb_sub"
            },
        ]
    },
    "🧪 Area Stress Test, Simulazioni & AI": {
        "descrizione": "Strumenti istituzionali di stress-test previsionale, validazione fuori campione e Machine Learning applicato.",
        "moduli": [
            {
                "titolo": "🎲 Monte Carlo & Value at Risk",
                "desc": "Proietta migliaia di scenari futuri (GBM & Bootstrap) con Fan Chart e calcolo VaR/CVaR 95%.",
                "key_btn": "go_mc_sub"
            },
            {
                "titolo": "🤖 Meta-Labeling AI (Random Forest)",
                "desc": "Addestra un modello Random Forest sui fattori quantitativi per stimare la probabilità di successo del trade.",
                "key_btn": "go_rf_sub"
            },
            {
                "titolo": "🔬 Walk-Forward & Deflated Sharpe",
                "desc": "Valida le strategie su finestre al buio Out-of-Sample e calcola il Deflated Sharpe Ratio anti-overfitting.",
                "key_btn": "go_wf_sub"
            },
        ]
    },
    "📡 Area Segnali, Macro Breadth & Esecuzione FinecoX": {
        "descrizione": "Monitoraggio sistemico di volatilità, rotazione globale e ampiezza di mercato abbinato ai ticket ordini FinecoX.",
        "moduli": [
            {
                "titolo": "🛡️ Screener Indici & VIX",
                "desc": "Correlazione rolling Indici/VIX, p-value, regimi di panico, monitor VVIX e segnali swing su ETF Fineco.",
                "key_btn": "go_vix_sub"
            },
            {
                "titolo": "📉 Drop Giornaliero Cumulato",
                "desc": "Misura lo stress interno (Market Breadth) contando i crolli giornalieri su S&P 500 e NASDAQ 100.",
                "key_btn": "go_drop_sub"
            },
            {
                "titolo": "🌍 Scanner Globale Indici & Ampiezza (RSP / SPY)",
                "desc": "Tabella comparativa indici mondiali (percentili YTD, Buy-the-Dip) e rapporto RSP/SPY per la rotazione di liquidità.",
                "key_btn": "go_glob_sub"
            },
            {
                "titolo": "🤖 Esecuzione OMS / EMS (Bracket API)",
                "desc": "Genera ticket operativi FinecoX (Entry + Stop Loss + Take Profit), calcola commissioni e esporta Basket CSV.",
                "key_btn": "go_oms_sub"
            },
            {
                "titolo": "📶 Ampiezza 52W High-Low (HIGN-LOWN)",
                "desc": "Differenza netta Nuovi Massimi vs Nuovi Minimi a 52 settimane, zone di capitolazione e divergenze indice.",
                "key_btn": "go_hign_lown_sub"
            },

        ]
    },

}

if scelta_modulo in CATEGORIE_PAGINE:
    dati_cat = CATEGORIE_PAGINE[scelta_modulo]
    st.markdown(f"""
    <div style='background: rgba(56, 189, 248, 0.06); padding: 16px; border-radius: 12px; margin-bottom: 24px; border: 1px solid rgba(56, 189, 248, 0.2);'>
        <p style='margin:0; font-size:14.5px; color:#cbd5e1;'>🧭 {dati_cat['descrizione']}</p>
    </div>
    """, unsafe_allow_html=True)

    n_moduli = len(dati_cat["moduli"])
    n_cols = 2 if n_moduli == 4 else 3
    for r_i in range(0, n_moduli, n_cols):
        riga_mod = dati_cat["moduli"][r_i : r_i + n_cols]
        c_sub = st.columns(n_cols)
        for idx_s, md in enumerate(riga_mod):
            with c_sub[idx_s]:
                st.markdown(f"""
                <div style='background: rgba(15, 23, 42, 0.78); border: 1px solid rgba(56, 189, 248, 0.28); border-radius: 12px; padding: 16px; min-height: 155px; margin-bottom: 10px;'>
                    <div style='font-size: 16px; font-weight: 700; color: #38bdf8; margin-bottom: 8px;'>{md['titolo']}</div>
                    <div style='font-size: 13px; color: #cbd5e1; line-height: 1.5;'>{md['desc']}</div>
                </div>
                """, unsafe_allow_html=True)

                def _jump_sub(dest_mod=md["titolo"]):
                    naviga_a(dest_mod)

                st.button(
                    f"Apri {md['titolo'].split(' ', 1)[1]}",
                    type="primary",
                    use_container_width=True,
                    key=md["key_btn"],
                    on_click=_jump_sub
                )

# ==========================================
# --- TAB 1: TRE POC SCANNER (PARTE 1/6) ---
# ==========================================
if scelta_modulo == "📁 Analisi Triple-POC":

    st.subheader("📊 Analisi Grafica Avanzata Volume Profile & Indicatori")

    with st.expander("📖 Guida Operativa: Come Funziona e Come Leggere il Triple-POC Scanner", expanded=False):
        st.markdown("""
        ### 🎯 A cosa serve questo modulo?
        Il prezzo si muove da un'area di equilibrio volumetrico all'altra. Questo modulo affianca **3 orizzonti temporali**:
        1. **Profilo Generale (Storico Completo):** Mostra dove i grandi capitali hanno scambiato di più in tutta la vita del titolo (supporti/resistenze macro).
        2. **Profilo Dall'ATH (All-Time High):** Isola i volumi accumulati *dopo* il massimo assoluto, rivelando dove sono intrappolati i compratori o dove si forma la base di riaccumulo.
        3. **Profilo Recente (3 / 6 / 9 Mesi):** Fotografa l'equilibrio attuale di breve-medio periodo per calibrare l'ingresso.

        ---

        ### 🧠 Perché abbiamo inserito **Falling Wedge** e **Candele Marubozu**?
        * **📐 Falling Wedge (Cuneo Discendente):** Figura di compressione in cui massimi e minimi scendono convergendo (i venditori perdono spinta). Vicino a un **POC** o alla **VAL**, anticipa un'inversione rialzista.
        * **🔥 Candela Marubozu:** Candela impulsiva con corpo ampio e pochissime ombre: certifica l'ingresso deciso dei compratori o venditori e filtra i falsi breakout.
        """)

    st.markdown("##### ⚙️ Personalizzazione Livelli Grafici")
    
    # Riga 1 (4 colonne)
    t_col1, t_col2, t_col3, t_col4 = st.columns(4)
    with t_col1:
        mostra_poc = st.checkbox("Mostra Linea POC Entry (Rosso)", value=True, key="chk_poc")
    with t_col2:
        mostra_va = st.checkbox("Mostra Value Area & Istogrammi (VAH/VAL)", value=True, key="chk_va")
    with t_col3:
        mostra_rr = st.checkbox("Mostra Zone Target / Stop Loss Strategici (ATR 1:2)", value=True, key="chk_rr")
    with t_col4:
        mostra_bb = st.checkbox("Mostra Bande di Bollinger (Volatilità Price)", value=True, key="chk_bb")
    
    # Riga 2 (4 colonne allineate: Trendline | RSI | SL/TP | ATR)
    c_col1, c_col2, c_col3, c_col4 = st.columns(4)
    with c_col1:
        mostra_trend = st.checkbox("📐 Mostra Trendline Dinamica sui Massimi (Linea Bianca)", value=True, key="chk_trend")
    with c_col2:
        mostra_rsi = st.checkbox("📊 Mostra Indicatore RSI (14)", value=True, key="chk_rsi")
    with c_col3:
        mostra_sl_tp = st.checkbox("🎯 Mostra Linee Orizzontali SL / TP (Gialla e Azzurra)", value=True, key="chk_sltp")
    with c_col4:
        mostra_atr = st.checkbox("📈 Mostra Indicatore ATR (14)", value=True, key="chk_atr")
    
    st.markdown("---")
    m_col1, m_col2, m_col3 = st.columns(3)
    with m_col1:
        macro_scelto = st.selectbox("1️⃣ Macro Mercato:", list(GERARCHIA_MERCATI.keys()), key="an_macro")
    with m_col2:
        borse_disp = list(GERARCHIA_MERCATI[macro_scelto].keys())
        borsa_scelta = st.selectbox("2️⃣ Borsa / Indice:", borse_disp, key=f"an_borsa_{macro_scelto}")
    with m_col3:
        cap_disp = GERARCHIA_MERCATI[macro_scelto][borsa_scelta]
        cap_scelta = st.selectbox("3️⃣ Capitalizzazione:", cap_disp, key=f"an_cap_{macro_scelto}_{borsa_scelta}")

    paniere_selezionato = f"{macro_scelto} — {borsa_scelta} ({cap_scelta})"
    ticker_caricati, fonte_paniere = scarica_paniere_universale(macro_scelto, borsa_scelta, cap_scelta)
    st.caption(f"📌 **{paniere_selezionato}** | {fonte_paniere}")
    st.session_state.asset_type_index = 1 if "Crypto" in macro_scelto else 0

    col2, col3, col4 = st.columns(3)
    with col2:
        tickers_input = st.text_input(
            "Ticker specifici (vuoto = tutto il paniere):",
            value="",
            placeholder="Es: AAPL, NVDA o BTC-USD",
            key=f"an_area_{paniere_selezionato}"
        )
    with col3:
        period_label = st.selectbox("Estensione Profilo Recente:", ["3 Mesi", "6 Mesi", "9 Mesi"], key="an_period")
        g3 = {"3 Mesi": 90, "6 Mesi": 180, "9 Mesi": 270}[period_label]
    with col4:
        tf_label = st.selectbox("Timeframe Candele:", ["Giornaliero (Daily)", "Settimanale (Weekly)"], key="an_timeframe")
        tf_attivo = {"Giornaliero (Daily)": "1d", "Settimanale (Weekly)": "1wk"}[tf_label]

    # Determina automaticamente il tipo asset senza bisogno del menu a tendina
    if tickers_input.strip():
        primo_tk = tickers_input.split(",")[0].strip().upper()
        asset_type = "Criptovaluta" if primo_tk.endswith("-USD") else "Azione"
    else:
        asset_type = "Criptovaluta" if "Crypto" in macro_scelto else "Azione"

    if st.button("🌐 Scansiona Tutto il Paniere & Calcola i 3 POC", type="secondary", use_container_width=True):
        lista_target = [t.strip().upper() for t in (tickers_input if tickers_input.strip() else ticker_caricati).split(",") if t.strip()]
        with st.spinner(f"Download batch e calcolo 3 POC su tutti i {len(lista_target)} asset ({paniere_selezionato})..."):
            st.session_state["df_scan_poc_cache"] = scansiona_poc_paniere(lista_target, timeframe=tf_attivo, giorni_recenti=g3)
            st.session_state["scan_paniere_nome"] = paniere_selezionato

    if "df_scan_poc_cache" in st.session_state and not st.session_state["df_scan_poc_cache"].empty:
        df_raw_poc = st.session_state["df_scan_poc_cache"].copy()
        st.success(f"✅ Visualizzati tutti i **{len(df_raw_poc)} titoli** ({st.session_state.get('scan_paniere_nome', '')})!")

        # Protezione: se in session_state c'è ancora il formato vecchio della tabella, resetta
        # Protezione: se in session_state c'è ancora il formato vecchio della tabella, resetta
        if "Dist. Recente %" not in df_raw_poc.columns or "DD ATH %" not in df_raw_poc.columns:
            del st.session_state["df_scan_poc_cache"]
            st.info("🔄 Aggiornamento struttura tabella: clicca di nuovo su **Scansiona Tutto il Paniere**.")
            st.stop()

        f_col1, f_col2, f_col3 = st.columns(3)
        with f_col1:
            filtro_poc_vista = st.selectbox(
                "🎯 Quale POC vuoi visionare nella tabella:",
                [
                    "Tutti i 3 POC (Completo)",
                    "1. Solo POC Storico (Generale)",
                    "2. Solo POC Dall'ATH",
                    "3. Solo POC Recente"
                ],
                key="sel_filtro_poc_vista"
            )
        with f_col2:
            filtro_dir_poc = st.selectbox(
                "🧭 Filtra Posizione Prezzo rispetto al POC:",
                [
                    "Tutti i titoli (inclusi N/D)",
                    "🟢 Solo LONG (Prezzo sopra il POC)",
                    "🔴 Solo SHORT (Prezzo sotto il POC)"
                ],
                key="sel_filtro_dir_poc"
            )
        with f_col3:
            min_dd_ath = st.slider(
                "📉 Drawdown minimo dall'ATH (%):",
                min_value=0, max_value=95, value=0, step=5,
                help="Es: impostando 30 vedrai solo i titoli che hanno perso almeno il 30% dai massimi storici (DD <= -30%).",
                key="sl_dd_ath_poc"
            )

        # 1. Selezione colonne e colonna di riferimento
        if filtro_poc_vista == "1. Solo POC Storico (Generale)":
            col_dist = "Dist. Storico %"
            cols_show = ["Ticker", "Prezzo", "DD ATH %", "POC Storico", "Dist. Storico %", "Regime 3-POC"]
        elif filtro_poc_vista == "2. Solo POC Dall'ATH":
            col_dist = "Dist. ATH %"
            cols_show = ["Ticker", "Prezzo", "DD ATH %", "POC ATH", "Dist. ATH %", "Regime 3-POC"]
        elif filtro_poc_vista == "3. Solo POC Recente":
            col_dist = "Dist. Recente %"
            cols_show = ["Ticker", "Prezzo", "DD ATH %", "POC Recente", "Dist. Recente %", "Regime 3-POC"]
        else:
            col_dist = "Dist. Recente %"
            cols_show = ["Ticker", "Prezzo", "DD ATH %", "POC Storico", "Dist. Storico %", "POC ATH", "Dist. ATH %", "POC Recente", "Dist. Recente %", "Regime 3-POC"]

        # 2. Creazione df_filtrato e applicazione filtri
        df_filtrato = df_raw_poc.copy()
        if filtro_dir_poc == "🟢 Solo LONG (Prezzo sopra il POC)":
            df_filtrato = df_filtrato[df_filtrato[col_dist].notna() & (df_filtrato[col_dist] >= 0)]
        elif filtro_dir_poc == "🔴 Solo SHORT (Prezzo sotto il POC)":
            df_filtrato = df_filtrato[df_filtrato[col_dist].notna() & (df_filtrato[col_dist] < 0)]

        if min_dd_ath > 0:
            df_filtrato = df_filtrato[df_filtrato["DD ATH %"].notna() & (df_filtrato["DD ATH %"] <= -float(min_dd_ath))]

        # 3. Ordina dal titolo più VICINO al POC al più lontano
        df_filtrato["_dist_abs"] = df_filtrato[col_dist].abs()
        df_filtrato = df_filtrato.sort_values(by="_dist_abs", ascending=True, na_position="last").drop(columns=["_dist_abs"]).reset_index(drop=True)

        # 3. Ordina dal titolo più VICINO al POC al più lontano
        df_filtrato["_dist_abs"] = df_filtrato[col_dist].abs()
        df_filtrato = df_filtrato.sort_values(by="_dist_abs", ascending=True, na_position="last").drop(columns=["_dist_abs"]).reset_index(drop=True)

        st.caption("💡 Clicca su una riga della tabella per inviare subito il titolo a **TradingView Pro** o ai **Grafici 3-POC**.")
        ev_tab_poc = st.dataframe(
            df_filtrato[cols_show],
            use_container_width=True,
            hide_index=True,
            on_select="rerun",
            selection_mode="single-row",
            key="tabella_poc_interattiva"
        )

        righe_sel = ev_tab_poc.get("selection", {}).get("rows", []) if isinstance(ev_tab_poc, dict) else getattr(ev_tab_poc.selection, "rows", [])
        if len(righe_sel) > 0 and righe_sel[0] < len(df_filtrato):
            tk_scelto = str(df_filtrato.iloc[righe_sel[0]]["Ticker"])
            st.markdown(f"**🎯 Asset selezionato dalla tabella:** `{tk_scelto}`")
            act_c1, act_c2 = st.columns(2)
            with act_c1:
                def _vai_a_tv(simbolo_sel=tk_scelto):
                    st.session_state["tv_test_tk"] = simbolo_sel
                    st.session_state["menu_navigazione_moduli"] = "🧪 TradingView Pro"
                    st.session_state["jump_to_modulo"] = "🧪 TradingView Pro"

                st.button(f"🧪 Apri {tk_scelto} su TradingView Pro", type="primary", use_container_width=True, on_click=_vai_a_tv)

            with act_c2:
                def _carica_e_apri_3poc(simbolo_sel=tk_scelto, key_area=f"an_area_{paniere_selezionato}"):
                    st.session_state[key_area] = simbolo_sel
                    st.session_state["auto_run_3poc"] = True

                st.button(f"📊 Apri Grafici 3-POC per {tk_scelto}", type="primary", use_container_width=True, on_click=_carica_e_apri_3poc)

    # ==========================================
    # --- TAB 1: TRE POC SCANNER (PARTE 2/6) ---
    # ==========================================    
    
    if st.button("🔍 Avvia Analisi Grafica Nodes", type="primary") or st.session_state.pop("auto_run_3poc", False):

        if tickers_input.strip() == "":
            tickers = [t.strip().upper() for t in ticker_caricati.split(',') if t.strip()]
        else:
            tickers = [t.strip().upper() for t in tickers_input.split(',') if t.strip()]
            
        if not tickers: 
            st.warning("Inserisci almeno un ticker valido.")
        else:
            if len(tickers) > 15:
                st.info(f"⚠️ Paniere ampio ({len(tickers)} titoli): elaborazione limitata ai primi **15 ticker** per evitare blocchi API di Yahoo Finance.")
                tickers = tickers[:15]

            st.success("Generazione fogli ticker...")
            fogli_ticker = st.tabs([t.replace("-USD", "") for t in tickers])
            for ticker, foglio_attivo in zip(tickers, fogli_ticker):
                with foglio_attivo:
                    tk_yf = ticker + "-USD" if asset_type == "Criptovaluta" and not ticker.endswith("-USD") else ticker
                    df_c = yf.download(tickers=tk_yf, period="max", interval=tf_attivo, auto_adjust=False, multi_level_index=False, progress=False)
                    if df_c is not None and len(df_c) > 50:
                        df_c.columns = [str(c).strip() for c in df_c.columns]
                        close_series = df_c["Close"].astype(float)
                        high_series = df_c["High"].astype(float)
                        low_series = df_c["Low"].astype(float)
                        d_ath = high_series.idxmax()
                        p_att = float(close_series.iloc[-1])
                        
                        df_c["EMA200"] = close_series.ewm(span=200, min_periods=20, adjust=False).mean()
                        ema200_att = float(df_c["EMA200"].iloc[-1])
                        delta = close_series.diff()
                        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
                        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
                        df_c["RSI"] = 100 - (100 / (1 + (gain / np.where(loss == 0, 0.00001, loss))))
                        
                        tr = pd.concat([high_series-low_series, (high_series-close_series.shift(1)).abs(), (low_series-close_series.shift(1)).abs()], axis=1).max(axis=1)
                        df_c["ATR"] = tr.rolling(window=14).mean().bfill()
                        atr_att = float(df_c["ATR"].iloc[-1])

                        # Calcolo Z-Score (50) + SMA 9
                        n_z = min(50, max(10, len(close_series) // 2))
                        x_z = np.arange(n_z)
                        sx, sx2 = x_z.sum(), (x_z**2).sum()
                        den_z = n_z * sx2 - (sx**2)
                        sy = close_series.rolling(window=n_z).sum()
                        sy2 = (close_series**2).rolling(window=n_z).sum()
                        xy_c = np.convolve(close_series.values, x_z[::-1], mode="valid")
                        sxy = pd.Series(np.nan, index=close_series.index)
                        sxy.iloc[n_z - 1:] = xy_c
                        m_z = (n_z * sxy - sx * sy) / den_z
                        q_z = (sx2 * sy - sx * sxy) / den_z
                        p_teo = m_z * n_z + q_z
                        mx, vx = sx / n_z, sx2 / n_z - ((sx / n_z)**2)
                        my, vy = sy / n_z, sy2 / n_z - ((sy / n_z)**2)
                        cov_z = sxy / n_z - (mx * my)
                        std_res = np.sqrt(np.clip(vy - (2 * m_z * cov_z) + (m_z**2 * vx), 1e-5, None))
                        df_c["Z_Score"] = ((close_series - p_teo) / std_res).fillna(0.0)
                        df_c["Z_Score_MA9"] = df_c["Z_Score"].rolling(9).mean()
                        
                        df_ath_raw = df_c.loc[d_ath:].copy()
                        df2 = df_ath_raw if len(df_ath_raw) >= 15 else df_c.tail(15).copy()
                        df1, df3 = df_c.copy(), df_c.tail(g3).copy()
                        
                        p1, vh1, vl1, prz1, vl_v1 = calc_vp(df1)
                        p2, vh2, vl2, prz2, vl_v2 = calc_vp(df2)
                        p3, vh3, vl3, prz3, vl_v3 = calc_vp(df3)
                        
                        if None in [p1, vh1, vl1, p2, vh2, vl2, p3, vh3, vl3]:
                            st.warning(f"Impossibile calcolare il Volume Profile per {ticker}.")
                            continue
                        
                        is_long_1 = p_att >= p1
                        is_long_2 = p_att >= p2
                        is_long_3 = p_att >= p3
                        
                        sl_1 = p_att - (1.5 * atr_att) if is_long_1 else p_att + (1.5 * atr_att)
                        tp_1 = p_att + (3.0 * atr_att) if is_long_1 else p_att - (3.0 * atr_att)
                        sl_2 = p_att - (1.5 * atr_att) if is_long_2 else p_att + (1.5 * atr_att)
                        tp_2 = p_att + (3.0 * atr_att) if is_long_2 else p_att - (3.0 * atr_att)
                        sl_3 = p_att - (1.5 * atr_att) if is_long_3 else p_att + (1.5 * atr_att)
                        tp_3 = p_att + (3.0 * atr_att) if is_long_3 else p_att - (3.0 * atr_att)
                        
                        dec_f = 4 if asset_type == "Criptovaluta" else 2
                        st.markdown(f"""
                        <div style='background: rgba(15, 23, 42, 0.6); padding: 15px; border-radius: 14px; margin-bottom: 25px; border: 1px solid rgba(56, 189, 248, 0.2);'>
                            <h4 style='margin-top:0; color:#38bdf8; font-family: "Plus Jakarta Sans", sans-serif;'>🎯 Riepilogo Ingressi Operativi & Risk Management</h4>
                            <p style='margin-bottom:6px; font-size:15px;'>📈 <b>1. Profilo Generale (Storico):</b> <span style='color:{"#22c55e" if is_long_1 else "#ef4444"}; font-weight:bold;'>{'LONG 🟢' if is_long_1 else 'SHORT 🔴'}</span> | Entry: <b>{round(p_att, dec_f)}</b> | POC: <b>{round(p1, dec_f)}</b> | <span style='color:#f59e0b;'>SL: {round(sl_1, dec_f)}</span> | <span style='color:#06b6d4;'>TP: {round(tp_1, dec_f)}</span></p>
                            <p style='margin-bottom:6px; font-size:15px;'>🏛️ <b>2. Profilo Dall'ATH:</b> <span style='color:{"#22c55e" if is_long_2 else "#ef4444"}; font-weight:bold;'>{'LONG 🟢' if is_long_2 else 'SHORT 🔴'}</span> | Entry: <b>{round(p_att, dec_f)}</b> | POC: <b>{round(p2, dec_f)}</b> | <span style='color:#f59e0b;'>SL: {round(sl_2, dec_f)}</span> | <span style='color:#06b6d4;'>TP: {round(tp_2, dec_f)}</span></p>
                            <p style='margin-bottom:0; font-size:15px;'>⚡ <b>3. Profilo Recente ({period_label}):</b> <span style='color:{"#22c55e" if is_long_3 else "#ef4444"}; font-weight:bold;'>{'LONG 🟢' if is_long_3 else 'SHORT 🔴'}</span> | Entry: <b>{round(p_att, dec_f)}</b> | POC: <b>{round(p3, dec_f)}</b> | <span style='color:#f59e0b;'>SL: {round(sl_3, dec_f)}</span> | <span style='color:#06b6d4;'>TP: {round(tp_3, dec_f)}</span></p>
                        </div>
                        """, unsafe_allow_html=True)
                        # ==========================================
                        # --- TAB 1: TRE POC SCANNER (PARTE 3/6) ---
                        # ==========================================
                        sub_titles = [
                            f"1. STORICO COMPLETO ({ticker}) — {'LONG 🟢' if is_long_1 else 'SHORT 🔴'} Entry: {round(p_att, dec_f)} | POC: {round(p1, dec_f)} | EMA200: {round(ema200_att, dec_f)}", 
                            f"2. DALL'ATH ({d_ath.strftime('%d/%m/%Y')}) — {'LONG 🟢' if is_long_2 else 'SHORT 🔴'} Entry: {round(p_att, dec_f)} | POC: {round(p2, dec_f)}", 
                            f"3. PROFILO RECENTE {period_label.upper()} — {'LONG 🟢' if is_long_3 else 'SHORT 🔴'} Entry: {round(p_att, dec_f)} | POC: {round(p3, dec_f)}"
                        ]
                        r_heights = [0.22, 0.22, 0.24]
                        if mostra_rsi:
                            sub_titles.append("📊 RSI (14) — Momentum di Filtro")
                            r_heights.append(0.11)
                        if mostra_atr:
                            sub_titles.append("📈 ATR (14) — Volatilità Dinamica")
                            r_heights.append(0.11)
                        sub_titles.append("🌀 Z-SCORE (50) & SMA 9 (Arancione) — Deviazione Statistica")
                        r_heights.append(0.14)

                        n_tot_rows = len(sub_titles)
                        fig = make_subplots(rows=n_tot_rows, cols=1, vertical_spacing=0.045, row_heights=r_heights, subplot_titles=tuple(sub_titles))

                        cfg = [(1, df1, prz1, vl_v1, p1, vh1, vl1, "Generale"), (2, df2, prz2, vl_v2, p2, vh2, vl2, "ATH"), (3, df3, prz3, vl_v3, p3, vh3, vl3, f"{g3}D")]
                        for r_idx, df_s, p_vp, v_vp, p_poc, p_vh, p_vl, nm in cfg:
                            if df_s.empty:
                                continue
                            fig.add_trace(grp.Candlestick(x=df_s.index, open=df_s["Open"].astype(float), high=df_s["High"].astype(float), low=df_s["Low"].astype(float), close=df_s["Close"].astype(float), name=nm), row=r_idx, col=1)
                            fig.add_trace(grp.Scatter(x=df_s.index, y=df_s["EMA200"], mode="lines", name="EMA 200", line=dict(color="#f43f5e", width=1.5)), row=r_idx, col=1)
                            
                            if mostra_bb and len(df_s) > 20:
                                b_m = df_s["Close"].rolling(20).mean()
                                b_s = df_s["Close"].rolling(20).std()
                                fig.add_trace(grp.Scatter(x=df_s.index, y=b_m+(b_s*2), mode="lines", line=dict(color="rgba(56,189,248,0.25)", width=1, dash="dash")), row=r_idx, col=1)
                                fig.add_trace(grp.Scatter(x=df_s.index, y=b_m-(b_s*2), mode="lines", line=dict(color="rgba(56,189,248,0.25)", width=1, dash="dash")), row=r_idx, col=1)
                            
                            if mostra_va and v_vp and max(v_vp) > 0:
                                m_v, d_i, d_f = max(v_vp), df_s.index.min(), df_s.index.max()
                                ext = max(1, (d_f - d_i).days)
                                step_k = max(1, len(v_vp) // 50)
                                for i in range(0, len(v_vp), step_k):
                                    idx_f = min(i + step_k, len(v_vp) - 1)
                                    y0_v, y1_v = float(p_vp[i]), float(p_vp[idx_f])
                                    if y0_v == y1_v:
                                        sp_m = max(1e-5, (max(p_vp) - min(p_vp)) * 0.005)
                                        y0_v -= sp_m
                                        y1_v += sp_m
                                    w = (float(v_vp[i]) / m_v) * (ext * 0.18) if m_v > 0 else 0
                                    fig.add_shape(type="rect", x0=d_i, x1=d_i + pd.Timedelta(days=int(w) if w > 0 else 1), y0=y0_v, y1=y1_v, fillcolor="rgba(242,142,43,0.20)" if p_vl <= p_vp[i] <= p_vh else "rgba(0,165,181,0.06)", line=dict(width=0), row=r_idx, col=1)
                            
                            is_long = p_att >= p_poc
                            sl = p_att - (1.5 * atr_att) if is_long else p_att + (1.5 * atr_att)
                            tp = p_att + (3.0 * atr_att) if is_long else p_att - (3.0 * atr_att)
                            col_z = "rgba(34, 197, 94, 0.08)" if is_long else "rgba(239, 68, 68, 0.08)"
                            ic, dir_n = ("🟢", "LONG") if is_long else ("🔴", "SHORT")
                            
                            d_lf = df_s.index[-1]
                            d_li_rischio = df_s.index[-8] if len(df_s) > 8 else df_s.index[0]
                                
                            if mostra_rr and not np.isnan(atr_att):
                                fig.add_shape(type="rect", x0=d_li_rischio, x1=d_lf, y0=min(p_att, tp), y1=max(p_att, tp), fillcolor=col_z, line=dict(width=0), row=r_idx, col=1)
                            
                            if mostra_poc:
                                fig.add_shape(type="line", x0=df_s.index.min(), x1=d_lf, y0=p_poc, y1=p_poc, line=dict(color="#ef4444", width=2.5), row=r_idx, col=1)
                            
                            fig.add_shape(type="line", x0=df_s.index.min(), x1=d_lf, y0=p_att, y1=p_att, line=dict(color="#a855f7", width=2, dash="dot"), row=r_idx, col=1)
                            
                            if mostra_sl_tp and not np.isnan(atr_att):
                                fig.add_shape(type="line", x0=d_li_rischio, x1=d_lf, y0=sl, y1=sl, line=dict(color="#f59e0b", width=2, dash="dash"), row=r_idx, col=1)
                                fig.add_shape(type="line", x0=d_li_rischio, x1=d_lf, y0=tp, y1=tp, line=dict(color="#06b6d4", width=2, dash="solid"), row=r_idx, col=1)
                            # ==========================================
                            # --- TAB 1: TRE POC SCANNER (PARTE 4/6) ---
                            # ==========================================
                            if mostra_trend and r_idx == 3 and len(df_s) > 20:
                                idx_max_assoluto = df_s["High"].idxmax()
                                val_max_assoluto = float(df_s["High"].max())
                                date_max_assoluto = pd.to_datetime(idx_max_assoluto)
                                df_successivo = df_s.loc[date_max_assoluto:]
                                
                                if len(df_successivo) > 5:
                                    punti_swing_lh = []
                                    k_finestra = 3  
                                    for i in range(k_finestra, len(df_successivo) - k_finestra):
                                        data_corrente = df_successivo.index[i]
                                        val_corrente = float(df_successivo["High"].iloc[i])
                                        max_sinistro = df_successivo["High"].iloc[i - k_finestra : i].max()
                                        max_destro = df_successivo["High"].iloc[i + 1 : i + k_finestra + 1].max()
                                        if val_corrente >= max_sinistro and val_corrente >= max_destro and val_corrente < val_max_assoluto:
                                            punti_swing_lh.append((data_corrente, val_corrente))
                                                
                                    if not punti_swing_lh:
                                        for d_c, r_c in df_successivo.iloc[2:].iterrows():
                                            if float(r_c["High"]) < val_max_assoluto:
                                                punti_swing_lh.append((d_c, float(r_c["High"])))
                                                
                                    miglior_data_swing = None
                                    pendenza_ottimale = -999999.0
                                    for data_sw, val_sw in punti_swing_lh:
                                        dist_giorni = (data_sw - date_max_assoluto).days
                                        if dist_giorni > 0:
                                            m_trend = (val_sw - val_max_assoluto) / dist_giorni
                                            intersezione_rilevata = False
                                            for verif_idx in range(1, len(df_successivo)):
                                                giorni_check = (df_successivo.index[verif_idx] - date_max_assoluto).days
                                                if float(df_successivo["High"].iloc[verif_idx]) > val_max_assoluto + (m_trend * giorni_check) + 0.01:
                                                    intersezione_rilevata = True
                                                    break
                                            if not intersezione_rilevata and m_trend > pendenza_ottimale:
                                                pendenza_ottimale = m_trend
                                                miglior_data_swing = data_sw
                                                
                                    if miglior_data_swing is None and len(punti_swing_lh) > 0:
                                        punti_swing_lh.sort(key=lambda item: item[1], reverse=True)
                                        data_primo, val_primo = punti_swing_lh[0]
                                        miglior_data_swing = pd.to_datetime(data_primo)
                                        dist_giorni = (miglior_data_swing - date_max_assoluto).days
                                        if dist_giorni > 0:
                                            pendenza_ottimale = (val_primo - val_max_assoluto) / dist_giorni

                                            
                                    if miglior_data_swing is not None:
                                        giorni_tot = (df_s.index[-1] - date_max_assoluto).days
                                        val_proj = val_max_assoluto + (pendenza_ottimale * giorni_tot)
                                        fig.add_trace(grp.Scatter(x=[date_max_assoluto, df_s.index[-1]], y=[val_max_assoluto, val_proj], mode="lines", line=dict(color="#ffffff", width=2.5), showlegend=False), row=r_idx, col=1)
                            # ==========================================
                            # --- TAB 1: TRE POC SCANNER (PARTE 5/6) ---
                            # ==========================================
                            if r_idx == 3 and len(df_s) >= 15:
                                res_wedge = rileva_wedge_e_marubozu(df_s, finestra=45, soglia_corpo_pct=68.0)
                                maru_list = res_wedge.get("marubozu_list", [])
                                if maru_list:
                                    bull_m = [m for m in maru_list if m.get("is_bull")]
                                    bear_m = [m for m in maru_list if not m.get("is_bull")]
                                    if bull_m:
                                        fig.add_trace(grp.Scatter(
                                            x=[m["date"] for m in bull_m],
                                            y=[m["price"] * 1.008 for m in bull_m],
                                            mode="markers+text",
                                            marker=dict(color="#22c55e", size=11, symbol="triangle-up"),
                                            text=[f"🔥M {m['pct']}%" for m in bull_m],
                                            textposition="top center",
                                            textfont=dict(color="#22c55e", size=9),
                                            showlegend=False
                                        ), row=r_idx, col=1)
                                    if bear_m:
                                        fig.add_trace(grp.Scatter(
                                            x=[m["date"] for m in bear_m],
                                            y=[m["price"] * 0.992 for m in bear_m],
                                            mode="markers+text",
                                            marker=dict(color="#ef4444", size=11, symbol="triangle-down"),
                                            text=[f"🔻M {m['pct']}%" for m in bear_m],
                                            textposition="bottom center",
                                            textfont=dict(color="#ef4444", size=9),
                                            showlegend=False
                                        ), row=r_idx, col=1)

                                if res_wedge.get("wedge_valido", False):
                                    is_brk = res_wedge.get("breakout_marubozu", False)
                                    colore_w = "#22c55e" if is_brk else "#38bdf8"
                                    fig.add_trace(grp.Scatter(x=res_wedge.get("x_dates", []), y=res_wedge.get("upper_y", []), mode="lines", line=dict(color=colore_w, width=2.2, dash="dashdot"), showlegend=False), row=r_idx, col=1)
                                    fig.add_trace(grp.Scatter(x=res_wedge.get("x_dates", []), y=res_wedge.get("lower_y", []), mode="lines", line=dict(color=colore_w, width=2.2, dash="dashdot"), showlegend=False), row=r_idx, col=1)
                                    if is_brk and res_wedge.get("x_dates"):
                                        fig.add_annotation(
                                            x=res_wedge["x_dates"][-1], y=res_wedge.get("upper_oggi", 0.0),
                                            text=f"🚀 WEDGE BREAKOUT ({res_wedge.get('pct_corpo', 0)}% Marubozu)",
                                            showarrow=True, arrowhead=2, arrowcolor="#22c55e", ax=-50, ay=-40,
                                            bgcolor="#22c55e", font=dict(color="white", size=10, weight="bold"),
                                            row=r_idx, col=1
                                        )
                            
                            txt_label_grafico = f"📊 ENTRY {dir_n} {round(p_att, dec_f)}<br>🔸 SL: {round(sl, dec_f)}<br>🔹 TP: {round(tp, dec_f)}"
                            fig.add_annotation(
                                x=d_lf, y=p_att, text=txt_label_grafico,
                                showarrow=True, arrowhead=2, arrowcolor="#22c55e" if is_long else "#ef4444",
                                ax=20, ay=0, xanchor="left", align="left",
                                font=dict(color="white", size=9),
                                bgcolor="#22c55e" if is_long else "#ef4444",
                                bordercolor="white", borderwidth=1, borderpad=5,
                                row=r_idx, col=1
                            )

                            y_pos_leg = {1: 0.99, 2: 0.77, 3: 0.55}[r_idx]
                            txt_leg = f"<b>📊 PROFILO {nm.upper()}</b><br>Setup: {ic} {dir_n}<br>🟣 ENTRY: {round(p_att, dec_f)}<br>🔴 POC: {round(p_poc, dec_f)}<br>🟠 VAH: {round(p_vh, dec_f)}<br>🔵 VAL: {round(p_vl, dec_f)}"
                            fig.add_annotation(xref="paper", yref="paper", x=0.01, y=y_pos_leg, text=txt_leg, showarrow=False, align="left", bgcolor="rgba(20,24,33,0.95)", bordercolor="rgba(242,142,43,0.4)", borderwidth=1.5, borderpad=8, font=dict(color="white", size=10))
                        
                        # ==========================================
                        # --- TAB 1: TRE POC SCANNER (PARTE 6/6) ---
                        # ==========================================
                        df_recent_ind = df3.copy()
                        curr_r = 4

                        if mostra_rsi:
                            fig.add_trace(grp.Scatter(x=df_recent_ind.index, y=df_recent_ind["RSI"], mode="lines", name="RSI", line=dict(color="#a855f7", width=2)), row=curr_r, col=1)
                            fig.add_shape(type="line", x0=df_recent_ind.index.min(), x1=df_recent_ind.index[-1], y0=75, y1=75, line=dict(color="rgba(239, 68, 68, 0.4)", width=1.5, dash="dot"), row=curr_r, col=1)
                            fig.add_shape(type="line", x0=df_recent_ind.index.min(), x1=df_recent_ind.index[-1], y0=25, y1=25, line=dict(color="rgba(34, 197, 94, 0.4)", width=1.5, dash="dot"), row=curr_r, col=1)
                            fig.update_xaxes(matches="x3", row=curr_r, col=1)
                            curr_r += 1

                        if mostra_atr:
                            fig.add_trace(grp.Scatter(x=df_recent_ind.index, y=df_recent_ind["ATR"], mode="lines", name="ATR", line=dict(color="#10b981", width=2)), row=curr_r, col=1)
                            fig.update_xaxes(matches="x3", row=curr_r, col=1)
                            curr_r += 1

                        # Pannello Z-Score + SMA 9 Arancione
                        fig.add_trace(grp.Scatter(x=df_recent_ind.index, y=df_recent_ind["Z_Score"], mode="lines", name="Z-Score", line=dict(color="#38bdf8", width=1.8)), row=curr_r, col=1)
                        fig.add_trace(grp.Scatter(x=df_recent_ind.index, y=df_recent_ind["Z_Score_MA9"], mode="lines", name="SMA 9 Z-Score", line=dict(color="#f59e0b", width=1.6)), row=curr_r, col=1)
                        fig.add_shape(type="line", x0=df_recent_ind.index.min(), x1=df_recent_ind.index[-1], y0=2.0, y1=2.0, line=dict(color="#22c55e", width=1.2, dash="dash"), row=curr_r, col=1)
                        fig.add_shape(type="line", x0=df_recent_ind.index.min(), x1=df_recent_ind.index[-1], y0=0.0, y1=0.0, line=dict(color="rgba(255, 255, 255, 0.25)", width=1), row=curr_r, col=1)
                        fig.add_shape(type="line", x0=df_recent_ind.index.min(), x1=df_recent_ind.index[-1], y0=-2.0, y1=-2.0, line=dict(color="#ef4444", width=1.2, dash="dash"), row=curr_r, col=1)
                        fig.update_xaxes(matches="x3", row=curr_r, col=1)

                        fig.update_layout(
                            template="plotly_dark",
                            dragmode="pan",
                            height=1750 + (220 * (n_tot_rows - 4)),
                            showlegend=False
                        )
                        fig.update_xaxes(rangeslider_visible=False, fixedrange=False)
                        fig.update_yaxes(fixedrange=False)
                        applica_crosshair_tv(fig, hovermode="x", sync_all_x=False)
                        st.plotly_chart(
                            fig,
                            use_container_width=True,
                            key=f"chart_{ticker}",
                            config={"scrollZoom": True, "displayModeBar": True}
                        )

                    else: 
                        st.warning(f"Dati storici insufficienti per {ticker}.")
# ==============================================================================
# TAB 03: STUDIO STATISTICO DRAWDOWN & FUTURES (PARTE 1/4)
# ==============================================================================
if scelta_modulo == "📉 Studio Drawdown & Futures":

    st.subheader("📉 Studio Statistico dei Drawdown, Recovery & Calibrazione Futures")

    with st.expander("📖 Guida Operativa: Drawdown, Forza Relativa (RS) & Radar Flussi Istituzionali", expanded=False):
        st.markdown("""
        ### 💰 Perché abbiamo integrato il Radar Flussi Istituzionali (Smart Money)?
        Un titolo in drawdown non rimbalza solo perché è "sceso molto": risale quando i grandi capitali ricominciano ad accumularlo. Per distinguere i veri ingressi istituzionali dai rimbalzi fasulli, il motore calcola uno **Smart Money Score (0–100)** incrociando **3 fattori volumetrici e di forza**:
        1. **Forza Relativa (RS) sopra la EMA 20:** L'asset sta già battendo il suo benchmark di riferimento.
        2. **Chaikin Money Flow (`CMF 20g > 0`):** Misura la pressione reale in acquisto: valori positivi indicano che le candele chiudono sistematicamente vicino ai massimi accompagnate da volumi in crescita (*accumulo istituzionale*).
        3. **Volumi Relativi (`RVOL 5g > 1.0x`):** Verifica che negli ultimi 5 giorni ci sia un afflusso di scambi superiore alla media mensile.

        ---

        ### 🎯 Cosa deduci incrociando Drawdown e Forza Relativa (RS vs Benchmark)
        Confrontando il **Drawdown** con la **Forza Relativa contro l'Indice di riferimento**, distingui i veri leader dalle *value traps*:

        | Incrocio Drawdown + Forza Relativa | Cosa sta succedendo | Deduzione Operativa |
        | :--- | :--- | :--- |
        | **🏆 1. Leader Resiliente** *(DD Basso + RS Forte)* | Mentre l'indice scende, questo titolo o settore perde molto meno e la sua linea RS rompe al rialzo sopra la EMA 20. | **Primo titolo da comprare** appena il mercato rimbalza: massima domanda istituzionale nascosta. |
        | **🟢 2. Accumulo / Inversione** *(DD Profondo >65° pct + RS in Ripresa)* | Il titolo ha già scontato un forte calo, ma nelle ultime sedute smette di sottoperformare l'indice (RS sopra EMA 20). | **Punto di ingresso ottimale** per strategie *mean-reversion*: i venditori hanno esaurito la spinta. |
        | **🟠 3. Debolezza Nascosta** *(DD Contenuto + RS in Calo)* | Il prezzo sembra reggere, ma sta crescendo molto meno del suo indice di riferimento. | **Evitare o alleggerire**: alla prossima ondata di vendite sarà tra i primi a cedere. |
        | **🔴 4. Coltello che Cade** *(DD Profondo + RS Debole)* | Il titolo continua a perdere più dell'indice giorno dopo giorno senza segnali di stabilizzazione. | **Non mediare al ribasso**: anche se sembra "a sconto" rispetto all'ATH, manca ancora accumulo. |

        ---

        ### 📊 Altri Indicatori nella Tabella
        * **📅 Stagionalità Mensile:** Individua in quali mesi dell'anno il paniere soffre i ritracciamenti peggiori e quanti giorni di borsa impiega mediamente a recuperarli.
        * **⏱️ Giorni Stimati al Recupero:** Confronta i giorni già trascorsi sotto il picco con la durata media storica dei cali simili di quel singolo strumento.
        * **⚖️ Leva Max Sicura (Futures / CFD):** Calcola la leva massima sostenibile affinché un ritracciamento al **90° percentile storico** non eroda più del 50% del margine allocato.
        """)

    dd_c1, dd_c2, dd_c3, dd_c4 = st.columns([1.2, 1.3, 1.1, 1.0])
    with dd_c1:
        dd_macro = st.selectbox("1️⃣ Macro Mercato:", list(GERARCHIA_MERCATI.keys()), index=4, key="dd_macro_sel")
    with dd_c2:
        dd_borse = list(GERARCHIA_MERCATI[dd_macro].keys())
        dd_borsa = st.selectbox("2️⃣ Borsa / Indice / Futures:", dd_borse, key=f"dd_borsa_{dd_macro}")
    with dd_c3:
        dd_caps = GERARCHIA_MERCATI[dd_macro][dd_borsa]
        dd_cap = st.selectbox("3️⃣ Categoria / Cap:", dd_caps, key=f"dd_cap_{dd_macro}_{dd_borsa}")
    with dd_c4:
        dd_per_map = {"2 Anni": "2y", "5 Anni": "5y", "10 Anni": "10y", "Storico Massimo": "max"}
        dd_per_lbl = st.selectbox("4️⃣ Storico Analisi:", list(dd_per_map.keys()), index=1, key="dd_per_sel")
        dd_per_val = dd_per_map[dd_per_lbl]

    dd_tickers_str, dd_fonte_lbl = scarica_paniere_universale(dd_macro, dd_borsa, dd_cap)
    st.caption(f"📌 **{dd_macro} — {dd_borsa} ({dd_cap})** | {dd_fonte_lbl}")

    dd_custom_tk = st.text_input(
        "Ticker personalizzati (lascia vuoto per analizzare tutto il paniere selezionato):",
        value="",
        placeholder="Es: ES=F, NQ=F, GC=F, CL=F, AAPL, ENEL.MI, BTC-USD",
        key=f"dd_custom_{dd_macro}_{dd_borsa}"
    )

    if "Italia" in dd_macro:
        bm_scelto = "FTSEMIB.MI"
    elif "Europa" in dd_macro:
        bm_scelto = "^STOXX50E"
    elif "Crypto" in dd_macro:
        bm_scelto = "BTC-USD"
    else:
        bm_scelto = "SPY"

    if st.button("📊 Calcola Statistiche Drawdown su Tutto il Paniere", type="primary", use_container_width=True, key="btn_run_dd_study"):
        lista_dd_target = [t.strip().upper() for t in (dd_custom_tk if dd_custom_tk.strip() else dd_tickers_str).split(",") if t.strip()]
        with st.spinner(f"Elaborazione serie storiche, stagionalità mensile e recovery su {len(lista_dd_target)} strumenti ({dd_per_lbl} | Benchmark: {bm_scelto})..."):
            df_t_res, df_m_res = calcola_stats_drawdown_paniere(lista_dd_target, periodo_storico=dd_per_val, benchmark_ticker=bm_scelto)
            st.session_state["df_dd_study_cache"] = df_t_res
            st.session_state["df_dd_months_cache"] = df_m_res
            st.session_state["dd_study_title"] = f"{dd_borsa} ({dd_per_lbl})"
            st.session_state["dd_study_bench"] = bm_scelto

    # ==========================================================================
    # TAB 03: STUDIO STATISTICO DRAWDOWN & FUTURES (PARTE 2/4)
    # ==========================================================================
    if "df_dd_study_cache" in st.session_state and not st.session_state["df_dd_study_cache"].empty:
        df_dd_res = st.session_state["df_dd_study_cache"].copy()
        df_dd_months = st.session_state.get("df_dd_months_cache", pd.DataFrame())

        if (
            "Giorni Stimati al Recupero" not in df_dd_res.columns
            or "Descrizione" not in df_dd_res.columns
            or "Recupero Max Storico (gg)" not in df_dd_res.columns
        ):
            del st.session_state["df_dd_study_cache"]
            st.info("🔄 Aggiornamento struttura calcolo: clicca di nuovo su **Calcola Statistiche Drawdown su Tutto il Paniere**.")
            st.stop()

        st.markdown(f"##### 🌐 Sintesi Statistica Paniere: **{st.session_state.get('dd_study_title', '')}** ({len(df_dd_res)} strumenti)")
        kpi_d1, kpi_d2, kpi_d3, kpi_d4 = st.columns(4)
        with kpi_d1:
            st.metric("DD Attuale Medio Paniere", f"{df_dd_res['DD Attuale %'].mean():.2f}%", f"Mediana: {df_dd_res['DD Attuale %'].median():.2f}%", delta_color="off")
        with kpi_d2:
            st.metric("Max DD Storico Medio", f"{df_dd_res['Max DD Storico %'].mean():.2f}%", f"Peggiore: {df_dd_res['Max DD Storico %'].min():.2f}%", delta_color="off")
        with kpi_d3:
            st.metric("Recupero Storico Medio", f"{int(df_dd_res['Recupero Storico Medio (gg)'].mean())} gg", "Giorni di borsa fino all'ATH", delta_color="off")
        with kpi_d4:
            ret90_avg = df_dd_res["Ret. Medio 90g Post-DD %"].dropna().mean()
            st.metric("Rimbalzo Medio 90g Post-DD", f"{ret90_avg:+.2f}%" if not np.isnan(ret90_avg) else "N/D", "+Dopo ingresso in zona 75° pct" if not np.isnan(ret90_avg) else "N/D", delta_color="normal")

        if not df_dd_months.empty:
            st.markdown("---")
            st.markdown("##### 📅 Stagionalità Mensile: Mesi con Drawdown Maggiore & Tempo Medio di Recupero")
            m_col_sx, m_col_dx = st.columns([1.35, 1.0])
            with m_col_sx:
                fig_m_dd = make_subplots(specs=[[{"secondary_y": True}]])
                fig_m_dd.add_trace(
                    grp.Bar(
                        x=df_dd_months["Mese"],
                        y=df_dd_months["DD_Medio_Pct"],
                        name="DD Medio Mensile (%)",
                        marker_color="#ef4444",
                        opacity=0.8
                    ),
                    secondary_y=False
                )
                fig_m_dd.add_trace(
                    grp.Scatter(
                        x=df_dd_months["Mese"],
                        y=df_dd_months["Giorni_Medi_Recupero"],
                        name="Giorni Medi Recupero",
                        mode="lines+markers",
                        line=dict(color="#38bdf8", width=2.5),
                        marker=dict(size=8)
                    ),
                    secondary_y=True
                )
                fig_m_dd.update_layout(
                    template="plotly_dark",
                    height=330,
                    margin=dict(l=15, r=15, t=20, b=15),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
                )
                fig_m_dd.update_yaxes(title_text="Drawdown Medio (%)", secondary_y=False)
                fig_m_dd.update_yaxes(title_text="Giorni Borsa Recupero", secondary_y=True)
                st.plotly_chart(fig_m_dd, use_container_width=True, key="chart_stagionalita_dd_mesi")

            with m_col_dx:
                st.dataframe(
                    df_dd_months.rename(columns={
                        "DD_Medio_Pct": "DD Medio %",
                        "DD_Peggiore_Pct": "Picco Peggiore %",
                        "Giorni_Medi_Recupero": "Recupero Medio (gg)"
                    }),
                    use_container_width=True,
                    hide_index=True,
                    height=330
                )
        st.markdown("---")
        # ======================================================================
        # TAB 03: STUDIO STATISTICO DRAWDOWN & FUTURES (PARTE 3/4)
        # ======================================================================
        if "Score Smart Money" not in df_dd_res.columns:
            del st.session_state["df_dd_study_cache"]
            st.info("🔄 Aggiornamento flussi istituzionali: clicca di nuovo su **Calcola Statistiche Drawdown & Forza Relativa**.")
            st.stop()

        bm_usato = st.session_state.get("dd_study_bench", "SPY")
        col_rs_1m = f"RS 1M vs {bm_usato} %"
        col_rs_3m = f"RS 3M vs {bm_usato} %"

        # RADAR IMMEDIATO: TOP 5 ASSET SU CUI STANNO ENTRANDO I SOLDI
        top_money = df_dd_res[df_dd_res["Score Smart Money"] >= 50.0].sort_values(by="Score Smart Money", ascending=False).head(5)
        st.markdown("##### 💰 Radar Flussi Istituzionali: Dove Stanno Entrando i Capitali Ora")
        if not top_money.empty:
            cols_top = st.columns(len(top_money))
            for idx_m, (_, r_m) in enumerate(top_money.iterrows()):
                with cols_top[idx_m]:
                    rs_v = float(r_m.get(col_rs_1m, 0.0))
                    st.metric(
                        label=f"{r_m['Ticker']} • {str(r_m['Descrizione'])[:18]}",
                        value=f"Score {int(r_m['Score Smart Money'])}/100",
                        delta=f"{rs_v:+.2f}% vs {bm_usato} (1M) | CMF {r_m['CMF (20g)']:+.2f}",
                        delta_color="normal"
                    )
        else:
            st.info("Nessun asset del paniere mostra al momento un forte afflusso istituzionale (Score >= 50). Prova un altro paniere o settore.")

        st.markdown("---")

        fd1, fd2, fd3 = st.columns([1.1, 1.1, 1.3])
        with fd1:
            filtro_flussi = st.selectbox(
                "💰 Filtra per Flusso Capitali:",
                [
                    "Tutti gli strumenti",
                    "💰 Solo dove entrano i soldi (Forte Ingresso + Accumulo)",
                    "🟢 Solo Accumulo su Calo (DD >65° pct + RS in Ripresa)",
                    "🏆 Solo Leader Resilienti (DD Basso + RS Forte)"
                ],
                key="sel_filtro_flussi_dd"
            )
        with fd2:
            min_sev_dd = st.slider(
                "🎯 Severità Storica minima DD (Pct):",
                min_value=0, max_value=95, value=0, step=5,
                key="sl_dd_sev_filter"
            )
        with fd3:
            sort_dd_col = st.selectbox(
                "🔃 Ordina tabella per:",
                [
                    "💰 Score Smart Money (Dove entrano i soldi prima)",
                    f"Forza Relativa 1M vs {bm_usato} (Leader prima)",
                    "Severità Storica (Pct) (Più estremi prima)",
                    "DD Attuale % (Più profondi prima)",
                    "Giorni Stimati al Recupero (Più rapidi prima)",
                    "Ret. Medio 90g Post-DD % (Miglior rimbalzo storico)"
                ],
                key="sel_sort_dd_study"
            )

        df_dd_view = df_dd_res[df_dd_res["Severità Storica (Pct)"] >= min_sev_dd].copy()
        if "Solo dove entrano i soldi" in filtro_flussi:
            df_dd_view = df_dd_view[df_dd_view["Flusso Capitali"].str.contains("INGRESSO|ACCUMULO", na=False)]
        elif "Solo Accumulo su Calo" in filtro_flussi:
            df_dd_view = df_dd_view[df_dd_view["Regime Drawdown + RS"].str.contains("ACCUMULO", na=False)]
        elif "Solo Leader Resilienti" in filtro_flussi:
            df_dd_view = df_dd_view[df_dd_view["Regime Drawdown + RS"].str.contains("LEADER", na=False)]

        if "Score Smart Money" in sort_dd_col:
            df_dd_view = df_dd_view.sort_values(by="Score Smart Money", ascending=False)
        elif "Forza Relativa 1M" in sort_dd_col and col_rs_1m in df_dd_view.columns:
            df_dd_view = df_dd_view.sort_values(by=col_rs_1m, ascending=False)
        elif "Severità" in sort_dd_col:
            df_dd_view = df_dd_view.sort_values(by="Severità Storica (Pct)", ascending=False)
        elif "DD Attuale" in sort_dd_col:
            df_dd_view = df_dd_view.sort_values(by="DD Attuale %", ascending=True)
        elif "Giorni Stimati" in sort_dd_col:
            df_dd_view = df_dd_view.sort_values(by="Giorni Stimati al Recupero", ascending=True)
        else:
            df_dd_view = df_dd_view.sort_values(by="Ret. Medio 90g Post-DD %", ascending=False, na_position="last")
        df_dd_view = df_dd_view.reset_index(drop=True)

        st.caption(f"💡 Visualizzati **{len(df_dd_view)}** strumenti. Clicca su una riga per analizzare **Curva Underwater**, **Forza Relativa** e **Giorni al Recupero**.")
        ev_dd_tab = st.dataframe(
            df_dd_view,
            use_container_width=True,
            hide_index=True,
            on_select="rerun",
            selection_mode="single-row",
            key="tabella_dd_interattiva"
        )

        sel_rows_dd = ev_dd_tab.get("selection", {}).get("rows", []) if isinstance(ev_dd_tab, dict) else getattr(ev_dd_tab.selection, "rows", [])
        idx_dd_sel = sel_rows_dd[0] if (len(sel_rows_dd) > 0 and sel_rows_dd[0] < len(df_dd_view)) else (0 if len(df_dd_view) > 0 else None)
        # ======================================================================
        # TAB 03: STUDIO STATISTICO DRAWDOWN & FUTURES (PARTE 4/4)
        # ======================================================================
        if idx_dd_sel is not None:
            riga_sel = df_dd_view.iloc[idx_dd_sel]
            tk_dd_focus = str(riga_sel["Ticker"])
            desc_dd_focus = str(riga_sel["Descrizione"])

            st.markdown("---")
            hc_dd1, hc_dd2 = st.columns([2.5, 1.2])
            with hc_dd1:
                st.markdown(f"#### 🌊 Analisi Storica Underwater & Forza Relativa: **{desc_dd_focus}**")
            with hc_dd2:
                def _apri_dd_in_tv(sim_dd=tk_dd_focus):
                    st.session_state["tv_test_tk"] = sim_dd
                    st.session_state["menu_navigazione_moduli"] = "🧪 TradingView Pro"
                    st.session_state["jump_to_modulo"] = "🧪 TradingView Pro"
                st.button(f"🧪 Analizza {desc_dd_focus} su TradingView Pro", use_container_width=True, on_click=_apri_dd_in_tv)

            df_focus = yf.download(tickers=tk_dd_focus, period=dd_per_val, interval="1d", auto_adjust=False, multi_level_index=False, progress=False)
            df_bm_foc = yf.download(tickers=bm_usato, period=dd_per_val, interval="1d", auto_adjust=False, multi_level_index=False, progress=False)
            if df_focus is not None and len(df_focus) > 30:
                df_focus.columns = [str(c).strip() for c in df_focus.columns]
                c_foc = df_focus["Close"].astype(float)
                peak_foc = c_foc.cummax()
                uw_foc = ((c_foc - peak_foc) / peak_foc) * 100.0
                p75_val = float(np.percentile(uw_foc, 25))
                p90_val = float(np.percentile(uw_foc, 10))

                has_rs_plot = False
                if df_bm_foc is not None and not df_bm_foc.empty and tk_dd_focus != bm_usato:
                    df_bm_foc.columns = [str(c).strip() for c in df_bm_foc.columns]
                    bm_s_foc = df_bm_foc["Close"].astype(float).reindex(c_foc.index).ffill().bfill()
                    if len(bm_s_foc) > 10 and float(bm_s_foc.iloc[0]) > 0:
                        rs_raw_f = (c_foc / bm_s_foc.replace(0, np.nan)).ffill().bfill()
                        rs_norm_f = (rs_raw_f / float(rs_raw_f.iloc[0])) * 100.0
                        rs_ema20_f = rs_norm_f.ewm(span=20, adjust=False).mean()
                        has_rs_plot = True

                fig_uw = make_subplots(
                    rows=3 if has_rs_plot else 2,
                    cols=2,
                    column_widths=[0.72, 0.28],
                    row_heights=[0.38, 0.34, 0.28] if has_rs_plot else [0.52, 0.48],
                    specs=[[{"colspan": 2}, None], [{}, {}], [{"colspan": 2}, None]] if has_rs_plot else [[{"colspan": 2}, None], [{}, {}]],
                    vertical_spacing=0.09,
                    horizontal_spacing=0.06,
                    subplot_titles=(
                        f"1. Prezzo & Massimi Storici Rolling — {desc_dd_focus}",
                        "2. Curva Underwater (Drawdown % dai Massimi)",
                        "Distribuzione Frequenza DD",
                        f"3. Forza Relativa (RS) vs {bm_usato} (Verde) & EMA 20 (Arancione) — Sopra EMA = Leader/Accumulo"
                    ) if has_rs_plot else (
                        f"1. Prezzo & Massimi Storici Rolling — {desc_dd_focus}",
                        "2. Curva Underwater (Drawdown % dai Massimi)",
                        "Distribuzione Frequenza DD"
                    )
                )

                fig_uw.add_trace(grp.Scatter(x=df_focus.index, y=c_foc, mode="lines", name="Prezzo Close", line=dict(color="#38bdf8", width=2)), row=1, col=1)
                fig_uw.add_trace(grp.Scatter(x=df_focus.index, y=peak_foc, mode="lines", name="Massimo Precedente", line=dict(color="rgba(250, 204, 21, 0.55)", width=1.2, dash="dot")), row=1, col=1)

                fig_uw.add_trace(grp.Scatter(x=df_focus.index, y=uw_foc, mode="lines", name="Drawdown %", line=dict(color="#ef4444", width=1.6), fill="tozeroy", fillcolor="rgba(239, 68, 68, 0.22)"), row=2, col=1)
                fig_uw.add_hline(y=p75_val, line_dash="dash", line_color="#f59e0b", annotation_text=f"75° pct ({p75_val:.1f}%)", row=2, col=1)
                fig_uw.add_hline(y=p90_val, line_dash="dash", line_color="#a855f7", annotation_text=f"90° pct ({p90_val:.1f}%)", row=2, col=1)

                fig_uw.add_trace(grp.Histogram(y=uw_foc, nbinsy=35, marker_color="rgba(56, 189, 248, 0.55)", name="Frequenza", showlegend=False), row=2, col=2)
                fig_uw.add_hline(y=float(uw_foc.iloc[-1]), line_color="#22c55e", line_width=2.2, annotation_text=f"Oggi: {uw_foc.iloc[-1]:.1f}%", row=2, col=2)

                if has_rs_plot:
                    fig_uw.add_trace(grp.Scatter(x=df_focus.index, y=rs_norm_f, mode="lines", name=f"RS vs {bm_usato}", line=dict(color="#22c55e", width=2.0)), row=3, col=1)
                    fig_uw.add_trace(grp.Scatter(x=df_focus.index, y=rs_ema20_f, mode="lines", name="EMA 20 RS", line=dict(color="#f59e0b", width=1.4, dash="dash")), row=3, col=1)
                    fig_uw.add_hline(y=100.0, line_dash="dot", line_color="rgba(255,255,255,0.25)", row=3, col=1)

                fig_uw.update_layout(template="plotly_dark", height=760 if has_rs_plot else 620, margin=dict(l=20, r=20, t=35, b=20), showlegend=False)
                applica_crosshair_tv(fig_uw, hovermode="x", sync_all_x=True)
                st.plotly_chart(fig_uw, use_container_width=True, key=f"uw_chart_{tk_dd_focus}_{bm_usato}")

                gg_attuali_uw = int(riga_sel["Giorni Underwater"])
                gg_storici_rec = int(riga_sel["Recupero Storico Medio (gg)"])
                gg_max_rec = int(riga_sel.get("Recupero Max Storico (gg)", gg_storici_rec))
                gg_mancanti_rec = int(riga_sel["Giorni Stimati al Recupero"])
                dd_oggi_val = float(riga_sel["DD Attuale %"])
                picco_da_rec = float(peak_foc.iloc[-1])
                prezzo_oggi_foc = float(c_foc.iloc[-1])
                rialzo_necessario = ((picco_da_rec - prezzo_oggi_foc) / prezzo_oggi_foc) * 100.0 if prezzo_oggi_foc > 0 else 0.0

                data_inizio_studio = pd.to_datetime(df_focus.index.min()).strftime("%d/%m/%Y")
                data_fine_studio = pd.to_datetime(df_focus.index.max()).strftime("%d/%m/%Y")
                data_picco_ath = pd.to_datetime(c_foc.idxmax()).strftime("%d/%m/%Y")
                tot_sedute_studio = len(df_focus)

                st.markdown(f"##### ⏱️ Analisi Tempi di Recupero — **{desc_dd_focus}**")
                st.caption(
                    f"📅 **Finestra Storica Analizzata:** dal **{data_inizio_studio}** al **{data_fine_studio}** ({tot_sedute_studio} sedute di borsa)  |  "
                    f"🏔️ **Data Massimo di Riferimento (ATH):** **{data_picco_ath}** (Quota **{picco_da_rec:.2f}**)"
                )

                rc1, rc2, rc3, rc4 = st.columns(4)
                with rc1:
                    st.metric(
                        f"1. Giorni dal Picco ({data_picco_ath})",
                        f"{gg_attuali_uw} gg borsa",
                        f"{dd_oggi_val:+.2f}% dal massimo" if abs(dd_oggi_val) > 0.01 else "+0.00% (Sui Massimi oggi)",
                        delta_color="normal"
                    )
                with rc2:
                    st.metric(
                        "2. Tempo Medio Cali Simili",
                        f"{gg_storici_rec} gg borsa",
                        f"Record max storico: {gg_max_rec} gg",
                        delta_color="off"
                    )
                with rc3:
                    if abs(dd_oggi_val) <= 0.5:
                        st.metric("3. Stato Recupero", "Sui Massimi ✅", "+Pronto per nuovi record", delta_color="normal")
                    elif gg_mancanti_rec > 0:
                        st.metric("3. Giorni Mancanti (Stima)", f"~ {gg_mancanti_rec} gg", f"+Circa {round(gg_mancanti_rec / 21, 1)} mesi al target", delta_color="normal")
                    elif gg_attuali_uw <= gg_max_rec:
                        residui_max = gg_max_rec - gg_attuali_uw
                        st.metric("3. Fase Estesa (Oltre Media)", f"Max +{residui_max} gg", f"-Oltre media (entro record {gg_max_rec}g)", delta_color="normal")
                    else:
                        st.metric("3. Calo Fuori Scala", "Record Storico ⚠️", f"-Superati i {gg_max_rec} gg max", delta_color="normal")
                with rc4:
                    st.metric(
                        f"4. Target Pari (ATH {data_picco_ath})",
                        f"{picco_da_rec:.2f}",
                        f"+{rialzo_necessario:.2f}% potenziale al target",
                        delta_color="normal"
                    )
                # ==============================================================
                # NUOVI STUDI QUANTITATIVI: SOGLIA 150 GG, 100 PEGGIORI GG & BEAR
                # ==============================================================
                st.markdown("---")
                st.markdown(f"##### 🧠 Studio Avanzato Drawdown Annuale (Soglia 150 Giorni) & Reattività Buy-the-Dip — **{desc_dd_focus}**")

                # Scarica storico massimo per avere più anni solari possibili nello scatter
                df_max_yr = yf.download(tickers=tk_dd_focus, period="max", interval="1d", auto_adjust=False, multi_level_index=False, progress=False)
                if df_max_yr is not None and len(df_max_yr) > 252:
                    df_max_yr.columns = [str(c).strip() for c in df_max_yr.columns]
                    c_my = df_max_yr["Close"].astype(float).dropna()
                else:
                    c_my = c_foc

                # 1. Calcolo Max Drawdown Intra-Anno, Giorni in Drawdown nell'Anno & Rendimento Finale Anno
                anni_unici = sorted(list(set(c_my.index.year)))
                righe_anni_dd = []
                for yr in anni_unici:
                    sub_y = c_my[c_my.index.year == yr]
                    if len(sub_y) < 40:
                        continue
                    p_ini_y = float(sub_y.iloc[0])
                    p_fin_y = float(sub_y.iloc[-1])
                    ret_anno_pct = ((p_fin_y - p_ini_y) / p_ini_y) * 100.0
                    pk_y = sub_y.cummax()
                    dd_y = ((sub_y - pk_y) / pk_y) * 100.0
                    max_dd_y = float(dd_y.min())
                    gg_in_dd_y = int((dd_y < -2.0).sum())
                    righe_anni_dd.append({
                        "Anno": int(yr),
                        "Max_DD_Anno": round(max_dd_y, 2),
                        "Giorni_in_DD": gg_in_dd_y,
                        "Chiusura_Anno_Pct": round(ret_anno_pct, 2),
                        "Esito": "🟢 Positivo" if ret_anno_pct >= 0 else "🔴 Negativo"
                    })

                df_anni_dd = pd.DataFrame(righe_anni_dd)

                # 2. Reattività dopo i 100 Peggiori Giorni (entro 10 sedute arriva uno dei 100 Migliori?)
                ret_1d_my = c_my.pct_change().dropna()
                n_estremi = min(100, max(10, len(ret_1d_my) // 15))
                idx_worst = set(ret_1d_my.nsmallest(n_estremi).index)
                idx_best = set(ret_1d_my.nlargest(n_estremi).index)

                dates_my = list(ret_1d_my.index)
                rimbalzi_10g = 0
                for pos_w, dt_w in enumerate(dates_my):
                    if dt_w in idx_worst:
                        finestra_10 = dates_my[pos_w + 1 : min(len(dates_my), pos_w + 11)]
                        if any(d_f in idx_best for d_f in finestra_10):
                            rimbalzi_10g += 1
                prob_rimb_100 = (rimbalzi_10g / len(idx_worst) * 100.0) if idx_worst else 0.0

                # 3. Distanza tra Bear Market (-20%) e successivo ritracciamento (-10%)
                pk_all = c_my.cummax()
                dd_all = ((c_my - pk_all) / pk_all) * 100.0
                distanze_bear_10 = []
                in_bear = False
                idx_bear_start = 0
                for k_b in range(len(dd_all)):
                    val_b = float(dd_all.iloc[k_b])
                    if not in_bear and val_b <= -20.0:
                        in_bear = True
                        idx_bear_start = k_b
                    elif in_bear and val_b > -5.0:
                        # Uscito dal bear market: cerca dopo quanti giorni arriva un nuovo -10%
                        for k_next in range(k_b + 1, len(dd_all)):
                            if float(dd_all.iloc[k_next]) <= -10.0:
                                distanze_bear_10.append(k_next - k_b)
                                break
                        in_bear = False
                med_gg_post_bear = int(np.median(distanze_bear_10)) if distanze_bear_10 else 0

                # KPI Sintetici
                if not df_anni_dd.empty:
                    anni_entro_20 = df_anni_dd[df_anni_dd["Max_DD_Anno"] >= -20.0]
                    wr_entro_20 = (anni_entro_20["Chiusura_Anno_Pct"] >= 0).mean() * 100.0 if not anni_entro_20.empty else 0.0

                    anni_oltre_150g = df_anni_dd[df_anni_dd["Giorni_in_DD"] > 150]
                    wr_oltre_150g = (anni_oltre_150g["Chiusura_Anno_Pct"] >= 0).mean() * 100.0 if not anni_oltre_150g.empty else 0.0

                    q_c1, q_c2, q_c3, q_c4 = st.columns(4)
                    with q_c1:
                        st.metric(
                            "Recupero Anno se DD ≤ -20%",
                            f"{wr_entro_20:.0f}% degli anni",
                            f"Su {len(anni_entro_20)} anni con calo entro -20%",
                            delta_color="normal"
                        )
                    with q_c2:
                        st.metric(
                            "Chiusura Positiva > 150gg in DD",
                            f"{wr_oltre_150g:.0f}% degli anni",
                            f"Su {len(anni_oltre_150g)} anni oltre soglia 150g",
                            delta_color="inverse" if wr_oltre_150g < 40 else "normal"
                        )
                    with q_c3:
                        st.metric(
                            f"Reattività Post-{n_estremi} Peggiori GG",
                            f"{prob_rimb_100:.1f}%",
                            "Prob. Top Giorno entro 10 sedute (S&P ~72%)",
                            delta_color="normal" if prob_rimb_100 >= 55 else "off"
                        )
                    with q_c4:
                        st.metric(
                            "Pausa Post-Bear (-20% → -10%)",
                            f"{med_gg_post_bear} gg borsa" if med_gg_post_bear > 0 else "N/D",
                            "Giorni mediani prima di nuovo -10%",
                            delta_color="off"
                        )

                    # Due Grafici Scatter: (Sx) Max DD Anno vs Chiusura Anno | (Dx) Giorni in DD vs Chiusura Anno (Soglia 150g)
                    sc_1, sc_2 = st.columns(2)
                    with sc_1:
                        fig_sc_dd = grp.Figure()
                        fig_sc_dd.add_trace(grp.Scatter(
                            x=df_anni_dd["Max_DD_Anno"],
                            y=df_anni_dd["Chiusura_Anno_Pct"],
                            mode="markers+text",
                            text=df_anni_dd["Anno"].astype(str),
                            textposition="top center",
                            textfont=dict(size=9, color="#cbd5e1"),
                            marker=dict(
                                size=10,
                                color=["#22c55e" if v >= 0 else "#ef4444" for v in df_anni_dd["Chiusura_Anno_Pct"]]
                            ),
                            hovertemplate="Anno: %{text}<br>Max DD: %{x:.1f}%<br>Chiusura Anno: %{y:+.1f}%<extra></extra>"
                        ))
                        fig_sc_dd.add_hline(y=0, line_dash="dash", line_color="rgba(255,255,255,0.4)")
                        fig_sc_dd.add_vline(x=-20.0, line_dash="dot", line_color="#f59e0b", annotation_text="Soglia -20%")
                        fig_sc_dd.update_layout(
                            template="plotly_dark",
                            title="Max Drawdown Annuale vs Chiusura d'Anno (%)",
                            xaxis_title="Max Drawdown Intra-Anno (%)",
                            yaxis_title="Rendimento Finale Anno (%)",
                            height=380,
                            margin=dict(l=15, r=15, t=40, b=15),
                            showlegend=False
                        )
                        st.plotly_chart(fig_sc_dd, use_container_width=True, key=f"sc_dd_yr_{tk_dd_focus}")

                    with sc_2:
                        fig_sc_150 = grp.Figure()
                        fig_sc_150.add_trace(grp.Scatter(
                            x=df_anni_dd["Giorni_in_DD"],
                            y=df_anni_dd["Chiusura_Anno_Pct"],
                            mode="markers+text",
                            text=df_anni_dd["Anno"].astype(str),
                            textposition="top center",
                            textfont=dict(size=9, color="#cbd5e1"),
                            marker=dict(
                                size=10,
                                color=["#22c55e" if v >= 0 else "#ef4444" for v in df_anni_dd["Chiusura_Anno_Pct"]]
                            ),
                            hovertemplate="Anno: %{text}<br>Giorni in DD: %{x} gg<br>Chiusura Anno: %{y:+.1f}%<extra></extra>"
                        ))
                        fig_sc_150.add_hline(y=0, line_dash="dash", line_color="rgba(255,255,255,0.4)")
                        fig_sc_150.add_vline(x=150, line_dash="dash", line_color="#ef4444", annotation_text="Soglia Critica 150 gg")
                        fig_sc_150.update_layout(
                            template="plotly_dark",
                            title="Giorni in Drawdown nell'Anno vs Chiusura d'Anno (Soglia 150gg)",
                            xaxis_title="Giorni Borsa in Drawdown (<-2%)",
                            yaxis_title="Rendimento Finale Anno (%)",
                            height=380,
                            margin=dict(l=15, r=15, t=40, b=15),
                            showlegend=False
                        )
                        st.plotly_chart(fig_sc_150, use_container_width=True, key=f"sc_150_yr_{tk_dd_focus}")

# ==========================================================================
    # MODULO: TRADINGVIEW PRO — WORKSTATION 60 FPS (BLOCCO 1/6)
    # ==========================================================================
if scelta_modulo == "🧪 TradingView Pro":
    st.subheader("🧪 TradingView Pro — Workstation Grafica 60 FPS & Alert Prezzo/Tempo")

    tv_c1, tv_c2, tv_c3, tv_c4, tv_c5 = st.columns([1.1, 1.2, 1.1, 1.0, 0.9])
    with tv_c1:
        tv_ticker = st.text_input("Simbolo / Ticker:", value="NVDA", key="tv_test_tk").strip().upper()
    with tv_c2:
        tv_tf_map = {
            "15 Minuti (15m)": "15m",
            "1 Ora (1h)": "1h",
            "4 Ore (4h)": "4h",
            "Giornaliero (1D)": "1d",
            "Settimanale (1W)": "1wk",
            "Mensile (1M)": "1mo",
        }
        tv_tf_label = st.selectbox("Timeframe:", list(tv_tf_map.keys()), index=3, key="tv_test_tf")
        tv_tf = tv_tf_map[tv_tf_label]
    with tv_c3:
        if tv_tf == "15m":
            opz_per = {"5 Giorni": "5d", "1 Mese": "1mo", "2 Mesi": "60d"}
        elif tv_tf in ["1h", "4h"]:
            opz_per = {"1 Mese": "1mo", "3 Mesi": "3mo", "6 Mesi": "6mo", "1 Anno": "1y", "2 Anni": "2y"}
        else:
            opz_per = {"6 Mesi": "6mo", "1 Anno": "1y", "2 Anni": "2y", "5 Anni": "5y", "Massimo": "max"}
        tv_per_label = st.selectbox("Orizzonte Storico:", list(opz_per.keys()), index=min(1, len(opz_per) - 1), key="tv_test_per")
        tv_per = opz_per[tv_per_label]
    with tv_c4:
        tv_capitale = st.number_input("Capitale ($/€):", min_value=500, value=10000, step=500, key="tv_test_cap")
    with tv_c5:
        tv_rischio_pct = st.number_input("Rischio %:", min_value=0.1, max_value=10.0, value=1.0, step=0.25, key="tv_test_risk")

    # Riga parametri tecnici compatti (senza expander)
    p_r1, p_r2, p_r3, p_r4 = st.columns(4)
    with p_r1:
        tv_bench_rs = st.selectbox("Benchmark RS:", ["SPY", "QQQ", "FTSEMIB.MI", "BTC-USD"], index=0, key="tv_rs_bench_sel")
    with p_r2:
        tv_z_win = st.number_input("Finestra Z-Score:", min_value=20, max_value=100, value=50, step=5, key="tv_z_win_sl")
    with p_r3:
        tv_swing_order = st.number_input("Sensibilità Swing:", min_value=2, max_value=15, value=5, step=1, key="tv_swing_ord")
    with p_r4:
        tv_rr_ratio = st.selectbox("Rapporto R:R Default:", [1.5, 2.0, 2.5, 3.0, 4.0], index=2, key="tv_test_rr_mult")

    @st.cache_data(ttl=300, show_spinner=False)
    def _dl_tv_pro_fast(simbolo, tf_code):
        per_dl = "60d" if tf_code == "15m" else ("730d" if tf_code in ["1h", "4h"] else "max")
        if tf_code == "4h":
            raw_1h = yf.download(tickers=simbolo, period=per_dl, interval="1h", auto_adjust=False, multi_level_index=False, progress=False)
            if raw_1h is None or raw_1h.empty:
                return pd.DataFrame()
            raw_1h.columns = [str(c).strip() for c in raw_1h.columns]
            return raw_1h.resample("4h").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna(subset=["Open", "High", "Low", "Close"])
        df_out = yf.download(tickers=simbolo, period=per_dl, interval=tf_code, auto_adjust=False, multi_level_index=False, progress=False)
        if df_out is None or df_out.empty:
            return pd.DataFrame()
        df_out.columns = [str(c).strip() for c in df_out.columns]
        return df_out.dropna(subset=["Open", "High", "Low", "Close"])

    with st.spinner(f"Caricamento workstation {tv_ticker} ({tv_tf_label})..."):
        df_tv = _dl_tv_pro_fast(tv_ticker, tv_tf)

    if df_tv is None or df_tv.empty:
        st.error("❌ Impossibile caricare i dati per il ticker/timeframe selezionato.")
        st.stop()

    # ==========================================================================
    # MODULO: TRADINGVIEW PRO — METRICHE & LIVELLI (BLOCCO 2/6)
    # ==========================================================================
    close_s = df_tv["Close"].astype(float)
    high_s = df_tv["High"].astype(float)
    low_s = df_tv["Low"].astype(float)
    open_s = df_tv["Open"].astype(float)
    vol_s = df_tv["Volume"].astype(float) if "Volume" in df_tv.columns else pd.Series(0.0, index=df_tv.index)

    dec_tv = 4 if ("=X" in tv_ticker or ("-USD" in tv_ticker and float(close_s.iloc[-1]) < 10)) else 2
    p_now_tv = float(close_s.iloc[-1])

    tr_tv = pd.concat([high_s - low_s, (high_s - close_s.shift(1)).abs(), (low_s - close_s.shift(1)).abs()], axis=1).max(axis=1)
    atr_now_tv = float(tr_tv.rolling(14).mean().bfill().iloc[-1])
    atr_pct_tv = (atr_now_tv / p_now_tv * 100.0) if p_now_tv > 0 else 0.0

    vol_sma20_tv = vol_s.rolling(20).mean()
    v_sma_last_tv = float(vol_sma20_tv.iloc[-1]) if len(vol_sma20_tv) >= 20 else 0.0
    rvol_now_tv = (float(vol_s.iloc[-1]) / v_sma_last_tv) if (v_sma_last_tv > 0 and not np.isnan(v_sma_last_tv)) else 1.0

    log_c_tv = np.log(close_s.dropna().to_numpy())
    hurst_tv = 0.50
    if len(log_c_tv) >= 50:
        sub_h = log_c_tv[-min(126, len(log_c_tv)):]
        lags_tv = range(10, min(35, len(sub_h) // 2))
        tau_tv = [max(1e-8, float(np.std(sub_h[lg:] - sub_h[:-lg]))) for lg in lags_tv]
        if len(tau_tv) >= 5:
            hurst_tv = float(np.clip(np.polyfit(np.log(list(lags_tv)), np.log(tau_tv), 1)[0] * 2.0, 0.05, 0.95))
    regime_tv_lbl = "🚀 Trend-Following" if hurst_tv > 0.55 else ("🔄 Mean-Reversion" if hurst_tv < 0.45 else "🎲 Random Walk")

    earn_lbl_tv, earn_delta_tv = "⚪ N/A", "Asset non azionario"
    if not any(x in tv_ticker for x in ["-USD", "=F", "=X", "^"]):
        try:
            ed_tv = yf.Ticker(tv_ticker).get_earnings_dates(limit=6)
            if ed_tv is not None and not ed_tv.empty:
                ed_idx = pd.to_datetime(ed_tv.index).tz_localize(None)
                oggi_tv = pd.Timestamp.now().tz_localize(None)
                fut_tv = ed_idx[ed_idx >= oggi_tv]
                if len(fut_tv) > 0:
                    gg_manc = int((fut_tv.min() - oggi_tv).days)
                    data_e_str = fut_tv.min().strftime("%d/%m/%Y")
                    earn_lbl_tv = f"🚨 TRA {gg_manc} GG" if gg_manc <= 12 else f"✅ Tra {gg_manc} gg"
                    earn_delta_tv = f"Rischio Gap ({data_e_str})" if gg_manc <= 12 else f"Data: {data_e_str}"
        except Exception:
            earn_lbl_tv, earn_delta_tv = "⚪ N/D", "Calendario non disp."

    q_k1, q_k2, q_k3, q_k4 = st.columns(4)
    with q_k1:
        st.metric("🧭 Regime Hurst", f"H = {hurst_tv:.2f}", regime_tv_lbl)
    with q_k2:
        st.metric("📏 ATR (14) & Stop Minimo", f"{atr_now_tv:.{dec_tv}f} ({atr_pct_tv:.2f}%)", f"1.5x ATR = {1.5 * atr_now_tv:.{dec_tv}f}")
    with q_k3:
        st.metric("📊 Volumi Relativi (RVOL)", f"{rvol_now_tv:.2f}x", "🔥 Sopra media" if rvol_now_tv >= 1.25 else "Nella norma")
    with q_k4:
        st.metric("📅 Prossimi Earnings", earn_lbl_tv, earn_delta_tv)

    is_intraday = tv_tf in ["15m", "1h", "4h"]
    times_list = [int(pd.to_datetime(dt).timestamp()) if is_intraday else pd.to_datetime(dt).strftime("%Y-%m-%d") for dt in df_tv.index]

    bars_js = [
        [times_list[i], round(float(open_s.iloc[i]), dec_tv + 2), round(float(high_s.iloc[i]), dec_tv + 2),
         round(float(low_s.iloc[i]), dec_tv + 2), round(float(close_s.iloc[i]), dec_tv + 2), float(vol_s.iloc[i])]
        for i in range(len(df_tv))
    ]

    vwap_js = []
    if vol_s.sum() > 0:
        tp_s = (high_s + low_s + close_s) / 3.0
        vw_s = (tp_s * vol_s).cumsum() / vol_s.cumsum().replace(0, np.nan)
        vwap_js = [{"time": times_list[i], "value": round(float(vw_s.iloc[i]), dec_tv + 2)} for i in range(len(df_tv)) if not np.isnan(vw_s.iloc[i])]

    rs_js = []
    df_b_rs = _dl_tv_pro_fast(tv_bench_rs, tv_tf)
    if not df_b_rs.empty:
        b_close = df_b_rs["Close"].astype(float).reindex(df_tv.index).ffill().bfill()
        rs_raw = (close_s / b_close.replace(0, np.nan)).ffill().bfill()
        rs_js = [
            {"time": times_list[i], "value": float(rs_raw.iloc[i])}
            if not np.isnan(rs_raw.iloc[i]) else {"time": times_list[i]}
            for i in range(len(df_tv))
        ]

    hlines_auto = []
    if len(df_tv) > 10:
        p1, _, _, _, _ = calc_vp(df_tv, div=100)
        idx_ath = high_s.idxmax()
        p2, _, _, _, _ = calc_vp(df_tv.loc[idx_ath:], div=80) if len(df_tv.loc[idx_ath:]) > 5 else (None, None, None, [], [])
        p3, _, _, _, _ = calc_vp(df_tv.tail(min(120, len(df_tv))), div=80)
        for pv, pc, pl, pdash in [(p1, "#ef4444", "POC Storico", 0), (p2, "#3b82f6", "POC ATH", 2), (p3, "#10b981", "POC Recente", 3)]:
            if pv is not None:
                hlines_auto.append({"price": round(float(pv), dec_tv), "color": pc, "title": pl, "style": pdash, "cat": "poc"})

    if tv_tf in ["15m", "1h", "4h", "1d"]:
        df_htf = _dl_tv_pro_fast(tv_ticker, "1d")
        if len(df_htf) >= 25:
            df_w = df_htf.resample("W-FRI").agg({"High": "max", "Low": "min"}).dropna()
            df_m = df_htf.resample("ME").agg({"High": "max", "Low": "min"}).dropna()
            if len(df_w) >= 2:
                hlines_auto.append({"price": round(float(df_w["High"].iloc[-2]), dec_tv), "color": "#38bdf8", "title": "PWH", "style": 2, "cat": "htf"})
                hlines_auto.append({"price": round(float(df_w["Low"].iloc[-2]), dec_tv), "color": "#38bdf8", "title": "PWL", "style": 2, "cat": "htf"})
            if len(df_m) >= 2:
                hlines_auto.append({"price": round(float(df_m["High"].iloc[-2]), dec_tv), "color": "#f59e0b", "title": "PMH", "style": 1, "cat": "htf"})
                hlines_auto.append({"price": round(float(df_m["Low"].iloc[-2]), dec_tv), "color": "#f59e0b", "title": "PML", "style": 1, "cat": "htf"})

    smc_tv = rileva_choch_bos_fib(df_tv, swing_order=tv_swing_order, lookback=180)
    if smc_tv.get("valido", False):
        hlines_auto.append({"price": round(float(smc_tv["choch_y"]), dec_tv), "color": "#22c55e", "title": "CHoCH", "style": 0, "cat": "smc"})
        hlines_auto.append({"price": round(float(smc_tv["fib_levels"]["0.618"]), dec_tv), "color": "#facc15", "title": "OTE 0.618", "style": 2, "cat": "smc"})
        hlines_auto.append({"price": round(float(smc_tv["fib_levels"]["0.786"]), dec_tv), "color": "#38bdf8", "title": "OTE 0.786", "style": 2, "cat": "smc"})

    swing_markers_js = []
    if len(df_tv) > (tv_swing_order * 2 + 1):
        sh_raw = argrelextrema(high_s.values, np.greater_equal, order=tv_swing_order)[0]
        sl_raw = argrelextrema(low_s.values, np.less_equal, order=tv_swing_order)[0]
        for idx_h in [int(i) for k, i in enumerate(sh_raw) if k == 0 or (i - sh_raw[k - 1]) >= tv_swing_order]:
            swing_markers_js.append({"time": times_list[idx_h], "position": "aboveBar", "color": "#ef4444", "shape": "arrowDown", "text": f"{float(high_s.iloc[idx_h]):.{dec_tv}f}"})
        for idx_l in [int(i) for k, i in enumerate(sl_raw) if k == 0 or (i - sl_raw[k - 1]) >= tv_swing_order]:
            swing_markers_js.append({"time": times_list[idx_l], "position": "belowBar", "color": "#22c55e", "shape": "arrowUp", "text": f"{float(low_s.iloc[idx_l]):.{dec_tv}f}"})

    # --- CALCOLO SWING-TO-SWING VOLUME PROFILE PER TRADINGVIEW PRO ---
    sv_legs_tv_js = []
    if len(df_tv) > (tv_swing_order * 3):
        h_arr = high_s.values
        l_arr = low_s.values
        n_tv = len(df_tv)
        sh_r = argrelextrema(h_arr, np.greater_equal, order=tv_swing_order)[0]
        sl_r = argrelextrema(l_arr, np.less_equal, order=tv_swing_order)[0]
        pts = [(int(i), "H", float(h_arr[i])) for i in sh_r] + [(int(i), "L", float(l_arr[i])) for i in sl_r]
        pts.sort(key=lambda x: x[0])

        alt = []
        for idx_p, tipo_p, val_p in pts:
            if not alt:
                alt.append([idx_p, tipo_p, val_p])
            else:
                li, lt, lv = alt[-1]
                if tipo_p == lt:
                    if (tipo_p == "H" and val_p >= lv) or (tipo_p == "L" and val_p <= lv):
                        alt[-1] = [idx_p, tipo_p, val_p]
                elif (idx_p - li) >= 2:
                    alt.append([idx_p, tipo_p, val_p])

        if len(alt) >= 2:
            li, lt, _ = alt[-1]
            if li < n_tv - 1:
                if lt == "L":
                    itop = li + int(np.argmax(h_arr[li:]))
                    if itop > li:
                        alt.append([itop, "H", float(h_arr[itop])])
                else:
                    ibot = li + int(np.argmin(l_arr[li:]))
                    if ibot > li:
                        alt.append([ibot, "L", float(l_arr[ibot])])

            for k in range(len(alt) - 1):
                i0, t0, v0 = alt[k]
                i1, t1, v1 = alt[k + 1]
                df_leg = df_tv.iloc[i0 : i1 + 1]
                if len(df_leg) < 2:
                    continue
                poc_l, _, _, pr_l, vl_l = calc_vp(df_leg, div=35)
                if poc_l is None:
                    continue

                poc_val = float(poc_l)
                p_min_l, p_max_l = float(df_leg["Low"].min()), float(df_leg["High"].max())
                pos_pct = ((poc_val - p_min_l) / max(1e-6, p_max_l - p_min_l)) * 100.0
                is_rally = (t0 == "L" and t1 == "H")
                in_corso = (i1 == n_tv - 1)

                idx_touch = None
                if not in_corso:
                    for j in range(i1 + 1, n_tv):
                        if l_arr[j] <= poc_val <= h_arr[j]:
                            idx_touch = j
                            break

                idx_proj = idx_touch if idx_touch is not None else (n_tv - 1)
                if is_rally:
                    col_p = "#22c55e" if pos_pct < 45.0 else ("#f59e0b" if pos_pct > 55.0 else "#38bdf8")
                else:
                    col_p = "#a855f7" if pos_pct < 45.0 else ("#ef4444" if pos_pct > 55.0 else "#94a3b8")

                vp_rows = []
                max_vl = max(vl_l) if vl_l else 0.0
                if max_vl > 0 and len(pr_l) > 1:
                    step_b = max(1, len(pr_l) // 30)
                    hh = (pr_l[1] - pr_l[0]) * 0.5
                    for bi in range(0, len(pr_l), step_b):
                        ie = min(bi + step_b - 1, len(pr_l) - 1)
                        vp_rows.append({"p0": round(float(pr_l[bi]) - hh, dec_tv + 2), "p1": round(float(pr_l[ie]) + hh, dec_tv + 2), "v": float(np.mean(vl_l[bi : ie + 1]))})

                sv_legs_tv_js.append({
                    "num": k + 1, "isRally": is_rally,
                    "i0": i0, "i1": i1, "iProj": idx_proj,
                    "t0": times_list[i0], "t1": times_list[i1], "tProj": times_list[idx_proj],
                    "poc": round(poc_val, dec_tv), "color": col_p,
                    "touched": (idx_touch is not None), "virgin": (idx_touch is None),
                    "inCorso": in_corso, "vpRows": vp_rows, "maxVol": float(max_vl)
                })
    
    db_geo_view, _, _ = gestisci_alert_cloud(azione="leggi")
    markers_js = []
    cloud_lines_js = []
    cloud_z_js = []
    for k_gv, cfg_gv in db_geo_view.items():
        if isinstance(cfg_gv, dict) and cfg_gv.get("Ticker") == tv_ticker and cfg_gv.get("Stato") == "ATTIVO":
            tg_v = cfg_gv.get("Tipo_Geometria")
            if tg_v == "horizontal":
                hlines_auto.append({"price": round(float(cfg_gv["y0"]), dec_tv), "color": "#22c55e", "title": "🔔 ALERT", "style": 0, "cat": "alert"})
            elif tg_v == "line":
                cloud_lines_js.append({"t1": str(cfg_gv["x0"])[:10], "p1": float(cfg_gv["y0"]), "t2": str(cfg_gv["x1"])[:10], "p2": float(cfg_gv["y1"]), "title": "🔔"})
            elif tg_v == "vertical":
                markers_js.append({"time": str(cfg_gv["x0"])[:10], "position": "aboveBar", "color": "#c084fc", "shape": "circle", "text": "⏳ TIME"})
            elif tg_v == "zscore":
                cloud_z_js.append(round(float(cfg_gv["y0"]), 2))

    mappa_barre_per = {"5d": 150, "1mo": 30, "60d": 60, "3mo": 65, "6mo": 126, "1y": 252, "2y": 504, "5y": 1260, "max": 999999}
    n_barre_init = mappa_barre_per.get(tv_per, 252)
    if tv_tf in ["1h", "4h"] and tv_per in ["1mo", "3mo", "6mo", "1y", "2y"]:
        n_barre_init = n_barre_init * (6 if tv_tf == "1h" else 2)

    tv_payload_json = json.dumps({
        "ticker": tv_ticker, "tf": tv_tf, "tfLabel": tv_tf_label,
        "isIntraday": is_intraday, "logScale": False,
        "capitale": float(tv_capitale), "rischioPct": float(tv_rischio_pct), "rrMult": float(tv_rr_ratio),
        "atr": round(atr_now_tv, dec_tv), "nBarsInit": n_barre_init,
        "showVol": True, "showBB": False, "showPoc": True, "showHtf": False,
        "showSwings": False, "showSmc": False, "showVwap": False,
        "emas": ["EMA 20", "EMA 50", "EMA 200"],
        "oscs": ["Forza Relativa vs Benchmark (RS)", "RSI (14)"],
        "benchRs": tv_bench_rs, "zWin": int(tv_z_win),
        "bars": bars_js, "vwap": vwap_js, "rs": rs_js,
        "markers": markers_js, "swingMarkers": swing_markers_js,
        "hlines": hlines_auto, "tlines": cloud_lines_js, "zlines": cloud_z_js,
        "ghToken": str(os.getenv("GITHUB_TOKEN") or ""),
        "ghRepo": str(os.getenv("GITHUB_REPO") or ""),
        "ghPath": "alerts_geometrici_v2.json",
        "ghBranch": "main",
        "showSwVp": False,
        "svLegs": sv_legs_tv_js,

    })


    # ==========================================================================
    # MODULO: TRADINGVIEW PRO — HTML & TOOLBAR (BLOCCO 3/6)
    # ==========================================================================
    html_tv_1 = """<!DOCTYPE html>
<html lang="it">
<head>
  <meta charset="utf-8">
  <script>
    function loadTVChartLib() {
      const s = document.createElement("script");
      s.src = "https://cdn.jsdelivr.net/npm/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js";
      s.onload = () => { if (typeof bootTVPro === "function") bootTVPro(); };
      document.head.appendChild(s);
    }
    window.addEventListener("DOMContentLoaded", loadTVChartLib);
  </script>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { background: #090b11; color: #e2e8f0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; font-size: 13px; }
    .tb-row { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; background: #111622; padding: 7px 10px; border: 1px solid #1e293b; border-radius: 10px; margin-bottom: 6px; }
    .tb-lbl { font-size: 11px; font-weight: 700; color: #38bdf8; text-transform: uppercase; letter-spacing: 0.4px; margin-right: 6px; min-width: 95px; }
    .tb-lbl.osc { color: #c084fc; }
    .btn { background: #1e293b; color: #e2e8f0; border: 1px solid #334155; padding: 5px 10px; border-radius: 6px; cursor: pointer; font-size: 12px; font-weight: 600; }
    .btn:hover { border-color: #38bdf8; color: #fff; }
    .btn.on { background: rgba(56, 189, 248, 0.22); border-color: #38bdf8; color: #38bdf8; }
    .btn.rr.on { background: rgba(34, 197, 94, 0.22); border-color: #22c55e; color: #22c55e; }
    .btn.del.on { background: rgba(239, 68, 68, 0.22); border-color: #ef4444; color: #ef4444; }
    .btn.save-gh { background: #16a34a; border-color: #22c55e; color: #fff; font-weight: 700; }
    .btn.save-gh:hover { background: #15803d; }
    .sep { width: 1px; height: 18px; background: #334155; margin: 0 3px; }
    label.chk { display: inline-flex; align-items: center; gap: 5px; cursor: pointer; font-size: 12px; color: #cbd5e1; user-select: none; padding: 3px 7px; background: rgba(30, 41, 59, 0.55); border: 1px solid rgba(51, 65, 85, 0.6); border-radius: 6px; }
    label.chk:hover { border-color: #38bdf8; color: #fff; }
    #tv-leg { background: #0f172a; padding: 7px 10px; border-radius: 6px; border: 1px solid #1e293b; margin-bottom: 6px; font-size: 12px; line-height: 1.5; }
    #tv-wrap { border: 1px solid #1e293b; border-radius: 10px; overflow: hidden; background: #131722; }
    #tv-main { position: relative; width: 100%; height: 480px; }
    #tv-vp-cv { position: absolute; top: 0; left: 0; pointer-events: none; z-index: 4; }
    .sub-wrap { position: relative; width: 100%; height: 140px; border-top: 1px solid #1e293b; }
    .sub-lbl { position: absolute; top: 6px; left: 10px; z-index: 10; background: rgba(15, 23, 42, 0.85); padding: 2px 8px; border-radius: 4px; font-size: 11px; font-weight: 700; pointer-events: none; border: 1px solid rgba(148,163,184,0.2); }
    #tv-hint { margin-top: 6px; color: #fbbf24; font-weight: 600; min-height: 18px; font-size: 12px; }
    .out-box { margin-top: 8px; background: #111622; border: 1px solid #1e293b; border-radius: 10px; padding: 10px; }
    table { width: 100%; border-collapse: collapse; font-size: 12px; }
    th, td { padding: 5px 8px; border-bottom: 1px solid #1e293b; text-align: left; }
    th { color: #94a3b8; }
  </style>
</head>
<body>
  <!-- RIGA 1: STRUMENTI DI DISEGNO & SALVATAGGIO DIRETTO -->
  <div class="tb-row" id="tv-tb">
    <span class="tb-lbl">✏️ Disegno:</span>
    <button type="button" class="btn on" data-m="cursor">🖱️ Cursore</button>
    <button type="button" class="btn" data-m="h">➖ Orizzontale (1 Clic)</button>
    <button type="button" class="btn" data-m="t">📐 Trendline (2 Clic)</button>
    <button type="button" class="btn" data-m="v">⏳ Verticale Tempo (1 Clic)</button>
    <button type="button" class="btn" data-m="rect">⬜ Rettangolo (2 Clic)</button>
    <button type="button" class="btn" data-m="fib">🌀 Fibonacci (2 Clic)</button>
    <button type="button" class="btn rr" data-m="rr">🎯 Posizione R:R + Size (2 Clic)</button>
    <button type="button" class="btn del" data-m="del">🗑️ Elimina</button>
    <div class="sep"></div>
    <label class="chk"><input type="checkbox" id="tv-mag" checked> 🧲 Calamita OHLC</label>
    <div class="sep"></div>
    <select id="tv-maru" class="btn" style="padding:4px 6px;">
      <option value="80">Corpo ≥ 80%</option>
      <option value="98">Marubozu 100%</option>
      <option value="0">Immediato (0%)</option>
    </select>
    <button type="button" class="btn save-gh" id="tv-save-gh">💾 Salva Alert su GitHub (0)</button>
  </div>

  <!-- RIGA 2: SOLO INDICATORI SUL GRAFICO -->
  <div class="tb-row" id="tv-ind-bar">
    <span class="tb-lbl">📊 Indicatori:</span>
    <label class="chk"><input type="checkbox" id="chk-vol"> Volumi</label>
    <label class="chk"><input type="checkbox" id="chk-e20"> EMA 20</label>
    <label class="chk"><input type="checkbox" id="chk-e50"> EMA 50</label>
    <label class="chk"><input type="checkbox" id="chk-e100"> EMA 100</label>
    <label class="chk"><input type="checkbox" id="chk-e200"> EMA 200</label>
    <label class="chk"><input type="checkbox" id="chk-bb"> Bande Bollinger</label>
    <label class="chk"><input type="checkbox" id="chk-vwap"> VWAP</label>
    <label class="chk"><input type="checkbox" id="chk-poc"> 🏛️ 3 Volume Profile & POC</label>
    <label class="chk"><input type="checkbox" id="chk-swvp"> 📊 Swing-to-Swing VP</label>
    <label class="chk"><input type="checkbox" id="chk-htf"> 🏛️ Livelli HTF (PWH/PMH)</label>
    <label class="chk"><input type="checkbox" id="chk-swings"> 🔺🔻 Swing High/Low</label>
    <label class="chk"><input type="checkbox" id="chk-smc"> 📐 SMC (CHoCH+Fib)</label>
  </div>

  <!-- RIGA 3 (A CAPO): SOLO OSCILLATORI INFERIORI -->
  <div class="tb-row" id="tv-osc-bar">
    <span class="tb-lbl osc">📉 Oscillatori:</span>
    <label class="chk"><input type="checkbox" id="chk-rs"> Forza Relativa (RS)</label>
    <label class="chk"><input type="checkbox" id="chk-rsi"> RSI (14)</label>
    <label class="chk"><input type="checkbox" id="chk-macd"> MACD (12, 26, 9)</label>
    <label class="chk"><input type="checkbox" id="chk-z"> Z-Score (±2)</label>
  </div>

  <div id="tv-leg"></div>
  <div id="tv-wrap"><div id="tv-main"><canvas id="tv-vp-cv"></canvas></div><div id="tv-subs"></div></div>
  <div id="tv-hint"></div>
  <div class="out-box" id="tv-out-box" style="display:none;">
    <div id="tv-tbl"></div>
  </div>
<script>
const P = __TV_PAYLOAD__;
""".replace("__TV_PAYLOAD__", tv_payload_json)

    # ==========================================================================
    # MODULO: TRADINGVIEW PRO — MOTORE JS CANDELE & LIVELLI (BLOCCO 4/6)
    # ==========================================================================
    html_tv_2 = """
const ST = { mode: "cursor", p1: null, drawn: new Array(), panes: new Array(), vpSegs: new Array(), vpRaf: 0 };
const $ = (id) => document.getElementById(id);
const lastBar = P.bars.length ? P.bars[P.bars.length - 1] : new Array(0, 0, 0, 0, 0, 0);
const dp = lastBar[4] < 10 ? 4 : 2;
const fmt = (v, d = dp) => (v == null || !Number.isFinite(v) ? "—" : v.toFixed(d));

function ema(v, n) {
  const o = new Array(v.length).fill(NaN); if (v.length < n) return o;
  let s = 0; for (let i = 0; i < n; i++) s += v[i];
  let e = s / n; o[n - 1] = e; const k = 2 / (n + 1);
  for (let i = n; i < v.length; i++) { e = k * v[i] + (1 - k) * e; o[i] = e; }
  return o;
}
function sma(v, n) {
  const o = new Array(v.length).fill(NaN); let s = 0;
  for (let i = 0; i < v.length; i++) { s += v[i]; if (i >= n) s -= v[i - n]; if (i >= n - 1) o[i] = s / n; }
  return o;
}
function stdev(v, n) {
  const o = new Array(v.length).fill(NaN);
  for (let i = n - 1; i < v.length; i++) {
    let m = 0; for (let j = i - n + 1; j <= i; j++) m += v[j]; m /= n;
    let q = 0; for (let j = i - n + 1; j <= i; j++) q += (v[j] - m) * (v[j] - m);
    o[i] = Math.sqrt(q / n);
  }
  return o;
}
function rma(v, n) {
  const o = new Array(v.length).fill(NaN); let prev = NaN, s = 0, c = 0;
  for (let i = 0; i < v.length; i++) {
    if (!Number.isFinite(v[i])) continue;
    if (Number.isNaN(prev)) { s += v[i]; c++; if (c === n) { prev = s / n; o[i] = prev; } }
    else { prev = (prev * (n - 1) + v[i]) / n; o[i] = prev; }
  }
  return o;
}
function zscore(close, n) {
  const T = close.length, z = new Array(T).fill(0); if (T < n) return z;
  const sx = (n * (n - 1)) / 2, sx2 = ((n - 1) * n * (2 * n - 1)) / 6, den = n * sx2 - sx * sx;
  for (let i = n - 1; i < T; i++) {
    let sy = 0, sy2 = 0, sxy = 0, st = i - n + 1;
    for (let k = 0; k < n; k++) { const y = close[st + k]; sy += y; sy2 += y * y; sxy += k * y; }
    const m = (n * sxy - sx * sy) / den, q = (sx2 * sy - sx * sxy) / den, teor = m * n + q;
    const mx = sx / n, vx = sx2 / n - mx * mx, my = sy / n, vy = sy2 / n - my * my, cov = sxy / n - mx * my;
    const std = Math.sqrt(Math.max(vy - 2 * m * cov + m * m * vx, 0.00001));
    z[i] = (close[i] - teor) / std;
  }
  return z;
}

function buildTripleVP(bars) {
  const N = bars.length; if (N < 10) return new Array();
  let ath = 0; for (let i = 1; i < N; i++) if (bars[i][2] > bars[ath][2]) ath = i;
  let gMin = Infinity, gMax = -Infinity;
  bars.forEach((b) => { if (b[3] < gMin) gMin = b[3]; if (b[2] > gMax) gMax = b[2]; });
  const rowH = Math.max((gMax - gMin) / 90, 1e-9);
  const segs = new Array(
    { i0: 0, i1: N - 1, fill: "rgba(239, 68, 68, 0.24)", line: "#ef4444", dash: new Array(), lbl: "POC Storico" },
    { i0: ath, i1: N - 1, fill: "rgba(59, 130, 246, 0.26)", line: "#3b82f6", dash: new Array(6, 4), lbl: "POC ATH" },
    { i0: Math.max(0, N - 120), i1: N - 1, fill: "rgba(16, 185, 129, 0.28)", line: "#10b981", dash: new Array(2, 4), lbl: "POC Recente" }
  );
  return segs.map((s) => {
    const map = new Map();
    for (let i = s.i0; i <= s.i1; i++) {
      const b = bars[i], lo = b[3], hi = b[2], vol = b[5] || 0;
      if (!(vol > 0)) continue;
      const a = Math.floor((lo - gMin) / rowH), z = Math.floor((hi - gMin) / rowH);
      if (hi <= lo || a === z) { map.set(a, (map.get(a) || 0) + vol); continue; }
      const span = hi - lo;
      for (let k = a; k <= z; k++) {
        const ov = Math.min(hi, gMin + (k + 1) * rowH) - Math.max(lo, gMin + k * rowH);
        if (ov > 0) map.set(k, (map.get(k) || 0) + (vol * ov) / span);
      }
    }
    const rows = new Array(); let pocK = null, pocV = -1;
    map.forEach((v, k) => { rows.push({ p0: gMin + k * rowH, p1: gMin + (k + 1) * rowH, v }); if (v > pocV) { pocV = v; pocK = k; } });
    return Object.assign({}, s, { rows, poc: pocK === null ? null : gMin + (pocK + 0.5) * rowH, maxVol: pocV });
  });
}

function mkOpts(el, h, logMode = false) {
  return {
    width: Math.max(el.clientWidth, 300), height: h,
    layout: { attributionLogo: false, background: { type: "solid", color: "#131722" }, textColor: "#94a3b8" },
    grid: { vertLines: { color: "#1e222d" }, horzLines: { color: "#1e222d" } },
    rightPriceScale: { borderColor: "#2a2e39", mode: logMode ? 1 : 0, minimumWidth: 74 },
    timeScale: { borderColor: "#2a2e39", rightOffset: 10, timeVisible: P.isIntraday },
    crosshair: { mode: 0, vertLine: { color: "rgba(148, 163, 184, 0.7)", style: 2, width: 1 }, horzLine: { color: "rgba(148, 163, 184, 0.7)", style: 2, width: 1 } }
  };
}

function renderTV(keepRange) {
  let prevRange = null;
  if (keepRange && ST.panes.length) {
    try { prevRange = ST.panes[0].chart.timeScale().getVisibleLogicalRange(); } catch (e) {}
  }
  if (ST.vpRaf) cancelAnimationFrame(ST.vpRaf);
  ST.panes.forEach((p) => { try { p.chart.remove(); } catch (e) {} });
  ST.panes = new Array();
  $("tv-subs").innerHTML = "";

  const bars = P.bars, N = bars.length;
  const times = bars.map((b) => b[0]), close = bars.map((b) => b[4]);
  const tMap = new Map(times.map((t, i) => [t, i]));
  const toL = (arr) => arr.map((v, i) => Number.isFinite(v) ? { time: times[i], value: v } : { time: times[i] });
  const lCfg = (c, w = 1.6, st = 0, title = "") => ({ color: c, lineWidth: w, lineStyle: st, title: title, lastValueVisible: Boolean(title), priceLineVisible: false, crosshairMarkerVisible: false });

  const elM = $("tv-main");
  const main = LightweightCharts.createChart(elM, mkOpts(elM, 480, P.logScale));
  const candle = main.addCandlestickSeries({
    upColor: "#089981", downColor: "#f23645", wickUpColor: "#089981", wickDownColor: "#f23645",
    borderVisible: false, priceFormat: { type: "price", precision: dp, minMove: Math.pow(10, -dp) }
  });
  candle.setData(bars.map((b) => ({ time: b[0], open: b[1], high: b[2], low: b[3], close: b[4] })));

  const showVol = $("chk-vol").checked;
  main.priceScale("right").applyOptions({ scaleMargins: { top: 0.06, bottom: showVol ? 0.22 : 0.06 } });
  if (showVol) {
    const vs = main.addHistogramSeries({ priceFormat: { type: "volume" }, priceScaleId: "vol", lastValueVisible: false, priceLineVisible: false });
    vs.setData(bars.map((b) => ({ time: b[0], value: b[5], color: b[4] >= b[1] ? "rgba(8,153,129,.35)" : "rgba(242,54,69,.35)" })));
    main.priceScale("vol").applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });
  }

  const e20 = $("chk-e20").checked ? ema(close, 20) : null;
  const e50 = $("chk-e50").checked ? ema(close, 50) : null;
  const e100 = $("chk-e100").checked ? ema(close, 100) : null;
  const e200 = $("chk-e200").checked ? ema(close, 200) : null;

  if (e20) main.addLineSeries(lCfg("#38bdf8", 1.6, 0, "EMA 20")).setData(toL(e20));
  if (e50) main.addLineSeries(lCfg("#f59e0b", 1.6, 0, "EMA 50")).setData(toL(e50));
  if (e100) main.addLineSeries(lCfg("#a855f7", 1.6, 0, "EMA 100")).setData(toL(e100));
  if (e200) main.addLineSeries(lCfg("#ef4444", 1.8, 0, "EMA 200")).setData(toL(e200));

  if ($("chk-bb").checked) {
    const m = sma(close, 20), s = stdev(close, 20);
    main.addLineSeries(lCfg("rgba(56,189,248,.55)", 1.2, 0, "BB Up")).setData(toL(m.map((v, i) => v + 2 * s[i])));
    main.addLineSeries(lCfg("rgba(56,189,248,.55)", 1.2, 0, "BB Low")).setData(toL(m.map((v, i) => v - 2 * s[i])));
  }
  if ($("chk-vwap").checked && P.vwap && P.vwap.length) {
    main.addLineSeries(lCfg("#eab308", 1.8, 2, "VWAP")).setData(P.vwap);
  }

  (P.hlines || []).forEach((h) => {
    const cat = h.cat || "alert";
    const vis = (cat === "poc" && $("chk-poc").checked) ||
                (cat === "htf" && $("chk-htf").checked) ||
                (cat === "smc" && $("chk-smc").checked) ||
                (cat === "alert");
    if (vis) {
      candle.createPriceLine({ price: h.price, color: h.color, lineWidth: 2, lineStyle: h.style || 0, lineVisible: true, axisLabelVisible: true, title: h.title });
    }
  });

  ST.vpSegs = $("chk-poc").checked ? buildTripleVP(bars) : new Array();
  
  ST.svLegs = $("chk-swvp").checked ? (P.svLegs || new Array()) : new Array();
  ST.svLegs.forEach((g) => {
    if (g.t0 !== g.t1) {
      main.addLineSeries({ color: g.color, lineWidth: 2.6, lineStyle: 0, lastValueVisible: false, priceLineVisible: false, crosshairMarkerVisible: false })
          .setData([{ time: g.t0, value: g.poc }, { time: g.t1, value: g.poc }]);
    }
    if (!g.inCorso && g.tProj !== g.t1) {
      main.addLineSeries({ color: g.color, lineWidth: 1.6, lineStyle: 2, lastValueVisible: false, priceLineVisible: false, crosshairMarkerVisible: false })
          .setData([{ time: g.t1, value: g.poc }, { time: g.tProj, value: g.poc }]);
    }
    if (g.virgin && !g.inCorso) {
      candle.createPriceLine({ price: g.poc, color: g.color, lineWidth: 1, lineStyle: 2, lineVisible: false, axisLabelVisible: true, title: `🧲 SW#${g.num}` });
    }
  });


  const mks = new Array(...(P.markers || new Array()), ...($("chk-swings").checked ? (P.swingMarkers || new Array()) : new Array()));
 
  const drawLine = (t1, p1, t2, p2, col, title = "") => {
    const i1 = tMap.get(t1), i2 = tMap.get(t2);
    if (i1 !== undefined && i2 !== undefined && i1 !== i2) {
      const s = main.addLineSeries({ color: col, lineWidth: 2, lastValueVisible: Boolean(title), title, priceLineVisible: false, crosshairMarkerVisible: false });
      const pts = new Array({ time: times[i1], value: p1 }, { time: times[i2], value: p2 });
      if (N - 1 > i2) pts.push({ time: times[N - 1], value: p1 + ((p2 - p1) / (i2 - i1)) * (N - 1 - i1) });
      s.setData(pts);
    }
  };
  (P.tlines || []).forEach((tl) => drawLine(tl.t1, tl.p1, tl.t2, tl.p2, "#22c55e", tl.title));

"""

    # ==========================================================================
    # MODULO: TRADINGVIEW PRO — DISEGNO & OSCILLATORI JS (BLOCCO 5/6)
    # ==========================================================================
    html_tv_3 = """
  ST.drawn.forEach((d) => {
    if (d.type === "horizontal") candle.createPriceLine({ price: d.y0, color: "#06b6d4", lineWidth: 2, axisLabelVisible: true, title: "🔔" });
    else if (d.type === "vertical") mks.push({ time: d.x0, position: "aboveBar", color: "#c084fc", shape: "circle", text: "⏳ " + String(d.x0).slice(0, 10) });
    else if (d.type === "trendline") drawLine(d.x0, d.y0, d.x1, d.y1, "#d946ef", "🔔");
    else if (d.type === "rect") {
      candle.createPriceLine({ price: Math.max(d.y0, d.y1), color: "#facc15", lineWidth: 1.6, lineStyle: 2, axisLabelVisible: true, title: "ZONA TOP" });
      candle.createPriceLine({ price: Math.min(d.y0, d.y1), color: "#facc15", lineWidth: 1.6, lineStyle: 2, axisLabelVisible: true, title: "ZONA BOT" });
    } else if (d.type === "fibo") {
      const lo = Math.min(d.y0, d.y1), hi = Math.max(d.y0, d.y1), df = hi - lo;
      [[0, "#ef4444"], [0.382, "#eab308"], [0.5, "#22c55e"], [0.618, "#06b6d4"], [0.786, "#3b82f6"], [1, "#a855f7"]].forEach(([lv, cl]) => {
        candle.createPriceLine({ price: Number((hi - df * lv).toFixed(dp)), color: cl, lineWidth: 1.2, lineStyle: 2, axisLabelVisible: true, title: `Fib ${(lv * 100).toFixed(1)}%` });
      });
    } else if (d.type === "rr_tool") {
      candle.createPriceLine({ price: d.y0, color: "#ffffff", lineWidth: 1.8, lineStyle: 2, axisLabelVisible: true, title: `ENTRY (${d.pezzi} Pz)` });
      candle.createPriceLine({ price: d.y1, color: "#ef4444", lineWidth: 2, axisLabelVisible: true, title: "🛑 SL" });
      candle.createPriceLine({ price: d.tp, color: "#22c55e", lineWidth: 2, axisLabelVisible: true, title: `🎯 TP (1:${P.rrMult})` });
    }
  });
  if (ST.p1) candle.createPriceLine({ price: ST.p1.y, color: "#facc15", lineWidth: 1, lineStyle: 3, axisLabelVisible: true, title: "1° Punto" });

  mks.sort((a, b) => (a.time < b.time ? -1 : a.time > b.time ? 1 : 0));
  candle.setMarkers(mks);
  ST.panes.push({ chart: main, series: candle, getVal: (i) => close[i], updLbl: null });

  const subBox = $("tv-subs");
  let renormalizeRS = null;

  if ($("chk-rs").checked && P.rs && P.rs.length) {
    const wrap = document.createElement("div"); wrap.className = "sub-wrap";
    const lbl = document.createElement("div"); lbl.className = "sub-lbl"; lbl.style.color = "#22c55e"; wrap.appendChild(lbl);
    subBox.appendChild(wrap);
    const ch = LightweightCharts.createChart(wrap, mkOpts(wrap, 140, false));
    const s1 = ch.addLineSeries(lCfg("#22c55e", 1.8, 0, "RS"));
    const s2 = ch.addLineSeries(lCfg("#f59e0b", 1.3, 2, "EMA20 RS"));
    s1.createPriceLine({ price: 100, color: "rgba(148, 163, 184, 0.45)", lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: "100" });

    const rsRawArr = P.rs.map((x) => (x.value !== undefined && Number.isFinite(x.value)) ? x.value : NaN);
    let rsNormArr = new Array(N).fill(NaN);
    let lastBaseIdx = -1;

    renormalizeRS = (fromLogical) => {
      let startIdx = Math.max(0, Math.min(N - 1, Math.floor(fromLogical || 0)));
      while (startIdx < N && !Number.isFinite(rsRawArr[startIdx])) startIdx++;
      if (startIdx >= N || startIdx === lastBaseIdx) return;
      lastBaseIdx = startIdx;
      const baseVal = rsRawArr[startIdx];
      if (!(baseVal > 0)) return;
      rsNormArr = rsRawArr.map((v) => Number.isFinite(v) ? (v / baseVal) * 100.0 : NaN);
      s1.setData(toL(rsNormArr));
      s2.setData(toL(ema(rsNormArr, 20)));
    };

    renormalizeRS(P.nBarsInit >= N ? 0 : N - P.nBarsInit);

    const updRs = (i) => {
      const v = rsNormArr[i];
      const diff = Number.isFinite(v) ? (v - 100).toFixed(2) : "—";
      const sign = Number.isFinite(v) && v >= 100 ? "+" : "";
      lbl.textContent = `📊 Forza Relativa vs ${P.benchRs} (Base 100): ${fmt(v, 2)} (${sign}${diff}%)`;
    };
    updRs(N - 1);
    ST.panes.push({ chart: ch, series: s1, getVal: (i) => Number.isFinite(rsNormArr[i]) ? rsNormArr[i] : 100, updLbl: updRs, isRS: true });
  }

  if ($("chk-rsi").checked) {
    const wrap = document.createElement("div"); wrap.className = "sub-wrap";
    const lbl = document.createElement("div"); lbl.className = "sub-lbl"; lbl.style.color = "#c084fc"; wrap.appendChild(lbl);
    subBox.appendChild(wrap);
    const ch = LightweightCharts.createChart(wrap, mkOpts(wrap, 140, false));
    const chg = close.map((v, i) => i === 0 ? NaN : v - close[i - 1]);
    const g = rma(chg.map((v) => Number.isFinite(v) ? Math.max(v, 0) : NaN), 14);
    const l = rma(chg.map((v) => Number.isFinite(v) ? Math.max(-v, 0) : NaN), 14);
    const rsi = g.map((a, i) => Number.isFinite(a) && Number.isFinite(l[i]) ? (l[i] === 0 ? 100 : 100 - 100 / (1 + a / l[i])) : NaN);
    const s = ch.addLineSeries(lCfg("#a855f7", 1.8, 0, "RSI 14")); s.setData(toL(rsi));
    s.createPriceLine({ price: 70, color: "#ef4444", lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: "70" });
    s.createPriceLine({ price: 30, color: "#22c55e", lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: "30" });
    const updRsi = (i) => { lbl.textContent = `🟣 RSI (14): ${fmt(rsi[i], 1)}`; };
    updRsi(N - 1);
    ST.panes.push({ chart: ch, series: s, getVal: (i) => Number.isFinite(rsi[i]) ? rsi[i] : 50, updLbl: updRsi });
  }
  if ($("chk-macd").checked) {
    const wrap = document.createElement("div"); wrap.className = "sub-wrap";
    const lbl = document.createElement("div"); lbl.className = "sub-lbl"; lbl.style.color = "#38bdf8"; wrap.appendChild(lbl);
    subBox.appendChild(wrap);
    const ch = LightweightCharts.createChart(wrap, mkOpts(wrap, 140, false));
    const m = ema(close, 12).map((v, i) => v - ema(close, 26)[i]);
    const sg = ema(m.map((v) => Number.isFinite(v) ? v : NaN), 9);
    const hs = ch.addHistogramSeries({ lastValueVisible: false, priceLineVisible: false });
    hs.setData(m.map((v, i) => Number.isFinite(v - sg[i]) ? { time: times[i], value: v - sg[i], color: (v - sg[i]) >= 0 ? "rgba(8,153,129,.55)" : "rgba(242,54,69,.55)" } : { time: times[i] }));
    const sm = ch.addLineSeries(lCfg("#38bdf8", 1.5, 0, "MACD")); sm.setData(toL(m));
    ch.addLineSeries(lCfg("#f59e0b", 1.5, 0, "Signal")).setData(toL(sg));
    const updMacd = (i) => { lbl.textContent = `📉 MACD (12, 26, 9): ${fmt(m[i], 2)} | Signal: ${fmt(sg[i], 2)}`; };
    updMacd(N - 1);
    ST.panes.push({ chart: ch, series: sm, getVal: (i) => Number.isFinite(m[i]) ? m[i] : 0, updLbl: updMacd });
  }

  if ($("chk-z").checked) {
    const wrap = document.createElement("div"); wrap.className = "sub-wrap";
    const lbl = document.createElement("div"); lbl.className = "sub-lbl"; lbl.style.color = "#38bdf8"; wrap.appendChild(lbl);
    subBox.appendChild(wrap);
    const ch = LightweightCharts.createChart(wrap, mkOpts(wrap, 140, false));
    const zv = zscore(close, P.zWin || 50), zma = sma(zv, 9);
    const s = ch.addLineSeries(lCfg("#38bdf8", 1.8, 0, "Z-Score"));
    s.setData(zv.map((v, i) => i >= (P.zWin || 50) - 1 ? { time: times[i], value: v } : { time: times[i] }));
    ch.addLineSeries(lCfg("#f59e0b", 1.5, 0, "SMA 9")).setData(toL(zma));
    s.createPriceLine({ price: 2, color: "#22c55e", lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: "+2" });
    s.createPriceLine({ price: -2, color: "#ef4444", lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: "-2" });

    (P.zlines || []).forEach((zvSaved) => {
      s.createPriceLine({ price: zvSaved, color: "#22c55e", lineWidth: 2, axisLabelVisible: true, title: `🔔 Z ${zvSaved}` });
    });

    ST.drawn.forEach((d) => {
      if (d.type === "zscore_line") {
        s.createPriceLine({ price: d.y0, color: "#06b6d4", lineWidth: 2, axisLabelVisible: true, title: `🔔 Z ${d.y0}` });
      }
    });

    ch.subscribeClick((p) => {
      if (!p || !p.point) return;
      if (ST.mode === "del") {
        if (ST.drawn.length) { ST.drawn.pop(); updOut(); renderTV(true); }
        return;
      }
      if (ST.mode === "h" || ST.mode === "cursor") {
        const zPrice = s.coordinateToPrice(p.point.y);
        if (zPrice == null || !Number.isFinite(zPrice)) return;
        const zVal = Number(zPrice.toFixed(2));
        const tStr = String(p.time || times[N - 1]);
        ST.drawn.push({
          ticker: P.ticker, type: "zscore_line", x0: tStr, y0: zVal,
          Regola: `🌀 Z-Score (${P.zWin || 50}) incrocia ${zVal > 0 ? "+" + zVal : zVal}`
        });
        setM("cursor"); updOut(); renderTV(true);
      }
    });

    const updZ = (i) => { lbl.textContent = `🌀 Z-Score (${P.zWin || 50}): ${fmt(zv[i], 2)} | SMA 9: ${fmt(zma[i], 2)}`; };
    updZ(N - 1);
    ST.panes.push({ chart: ch, series: s, getVal: (i) => Number.isFinite(zv[i]) ? zv[i] : 0, updLbl: updZ });
  }

  ST.panes.forEach((p) => {
    if (prevRange) p.chart.timeScale().setVisibleLogicalRange(prevRange);
    else if (P.nBarsInit >= N) p.chart.timeScale().fitContent();
    else p.chart.timeScale().setVisibleLogicalRange({ from: N - P.nBarsInit, to: N + 10 });
  });

  function drawVPCanvas() {
    const cv = $("tv-vp-cv");
    if (!cv || !ST.panes.length) return;
    const el = $("tv-main"), w = el.clientWidth, h = el.clientHeight, dpr = window.devicePixelRatio || 1;
    if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) {
      cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr);
      cv.style.width = w + "px"; cv.style.height = h + "px";
    }
    const g = cv.getContext("2d");
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, w, h);

    const hasTriple = ST.vpSegs && ST.vpSegs.length > 0;
    const hasSwVp = ST.svLegs && ST.svLegs.length > 0;
    if (!hasTriple && !hasSwVp) return;

    const main = ST.panes[0].chart, candle = ST.panes[0].series, ts = main.timeScale();
    const plotR = w - 74, plotB = h - 26;
    g.save();
    g.beginPath();
    g.rect(0, 0, plotR, plotB);
    g.clip();

    // 1. Triple Volume Profile (se attivo)
    if (hasTriple) {
      ST.vpSegs.forEach((seg) => {
        const x0 = ts.logicalToCoordinate(seg.i0), x1 = ts.logicalToCoordinate(seg.i1);
        if (x0 === null || x1 === null || x1 < 0) return;
        const xs = Math.max(x0, 0), maxW = Math.max(36, Math.min(plotR * 0.24, (Math.max(x1, plotR) - xs) * 0.85));
        g.fillStyle = seg.fill;
        seg.rows.forEach((r) => {
          const ya = candle.priceToCoordinate(r.p1), yb = candle.priceToCoordinate(r.p0);
          if (ya === null || yb === null) return;
          g.fillRect(xs, ya, (r.v / seg.maxVol) * maxW, Math.max(1, yb - ya - 0.5));
        });
      });
    }

    // 2. Swing-to-Swing Volume Profile Inside-Leg (indipendente dal Triple VP)
    if (hasSwVp) {
      ST.svLegs.forEach((leg) => {
        if (!leg.vpRows || !leg.vpRows.length || !(leg.maxVol > 0)) return;
        const x0 = ts.logicalToCoordinate(leg.i0), x1 = ts.logicalToCoordinate(leg.i1);
        if (x0 === null || x1 === null || x1 < 0 || x0 > plotR) return;
        const legW = Math.max(18, (x1 - x0) * 0.78);
        g.fillStyle = leg.isRally ? "rgba(34, 197, 94, 0.26)" : "rgba(239, 68, 68, 0.26)";
        leg.vpRows.forEach((r) => {
          const ya = candle.priceToCoordinate(r.p1), yb = candle.priceToCoordinate(r.p0);
          if (ya === null || yb === null) return;
          g.fillRect(x0, ya, (r.v / leg.maxVol) * legW, Math.max(1.2, yb - ya - 0.5));
        });
      });
    }

    g.restore();
  }

  let vpSig = "";
  function loopVP() {
    if (!ST.panes.length) return;
    try {
      const ts = ST.panes[0].chart.timeScale(), c = ST.panes[0].series;
      const s2 = [
        ts.logicalToCoordinate(0),
        ts.logicalToCoordinate(N - 1),
        c.priceToCoordinate(1),
        c.priceToCoordinate(1000),
        $("chk-poc").checked,
        $("chk-swvp").checked
      ].join("|");
      if (s2 !== vpSig) {
        vpSig = s2;
        drawVPCanvas();
      }
    } catch (e) {}
    ST.vpRaf = requestAnimationFrame(loopVP);
  }
  drawVPCanvas();
  loopVP();

  const updMainLeg = (i) => {
    const b = bars[i], pr = i > 0 ? bars[i - 1][4] : b[1], chg = pr ? ((b[4] - pr) / pr) * 100 : 0;
    let extra = "";
    if (e20 && Number.isFinite(e20[i])) extra += ` · <span style="color:#38bdf8">EMA20: ${fmt(e20[i])}</span>`;
    if (e50 && Number.isFinite(e50[i])) extra += ` · <span style="color:#f59e0b">EMA50: ${fmt(e50[i])}</span>`;
    if (e100 && Number.isFinite(e100[i])) extra += ` · <span style="color:#a855f7">EMA100: ${fmt(e100[i])}</span>`;
    if (e200 && Number.isFinite(e200[i])) extra += ` · <span style="color:#ef4444">EMA200: ${fmt(e200[i])}</span>`;
    $("tv-leg").innerHTML = `<b>${P.ticker}</b> · A ${fmt(b[1])} · Max ${fmt(b[2])} · Min ${fmt(b[3])} · C <b style="color:${b[4]>=pr?'#22c55e':'#ef4444'}">${fmt(b[4])} (${chg>=0?'+':''}${chg.toFixed(2)}%)</b>${extra}`;
  };
  updMainLeg(N - 1);

  let lockRange = false, lockCross = false;
  ST.panes.forEach((src) => {
    src.chart.timeScale().subscribeVisibleLogicalRangeChange((r) => {
      if (lockRange || !r) return; lockRange = true;
      if (renormalizeRS) {
        renormalizeRS(r.from);
        const lastVis = Math.max(0, Math.min(N - 1, Math.floor(r.to)));
        const rsPane = ST.panes.find((p) => p.isRS);
        if (rsPane && rsPane.updLbl) rsPane.updLbl(lastVis);
      }
      ST.panes.forEach((o) => { if (o !== src) try { o.chart.timeScale().setVisibleLogicalRange(r); } catch (e) {} });
      lockRange = false;
    });

    src.chart.subscribeCrosshairMove((param) => {
      if (lockCross) return;
      lockCross = true;
      const idx = param && param.time && tMap.has(param.time) ? tMap.get(param.time) : N - 1;
      updMainLeg(idx);
      ST.panes.forEach((o) => {
        if (o.updLbl) o.updLbl(idx);
        if (o !== src) {
          try {
            if (param && param.time) o.chart.setCrosshairPosition(o.getVal(idx), param.time, o.series);
            else o.chart.clearCrosshairPosition();
          } catch (e) {}
        }
      });
      lockCross = false;
    });
  });

  main.subscribeClick((p) => {
    if (ST.mode === "cursor" || !p || !p.point) return;
    if (ST.mode === "del") { if (ST.drawn.length) { ST.drawn.pop(); updOut(); renderTV(true); } return; }
    let price = candle.coordinateToPrice(p.point.y);
    if (price == null || !Number.isFinite(price)) return;
    const idx = p.time && tMap.has(p.time) ? tMap.get(p.time) : undefined;
    if ($("tv-mag").checked && idx !== undefined) {
      const b = bars[idx], p2 = candle.coordinateToPrice(p.point.y + 18), tol = p2 == null ? 0 : Math.abs(p2 - price);
      let best = price, bd = tol;
      [b[1], b[2], b[3], b[4]].forEach((v) => { const d = Math.abs(v - price); if (d <= bd) { bd = d; best = v; } });
      price = best;
    }
    price = Number(price.toFixed(dp));
    const tStr = String(p.time || times[N - 1]);

    if (ST.mode === "h") {
      ST.drawn.push({ ticker: P.ticker, type: "horizontal", x0: tStr, y0: price, Regola: `Rottura Livello Orizzontale (${price})` });
      setM("cursor"); updOut(); renderTV(true);
    } else if (ST.mode === "v") {
      ST.drawn.push({ ticker: P.ticker, type: "vertical", x0: tStr.slice(0, 10), y0: price, Regola: `⏳ Scadenza Temporale (${tStr.slice(0, 10)})` });
      setM("cursor"); updOut(); renderTV(true);
    } else {
      if (!ST.p1) { ST.p1 = { x: tStr, y: price }; $("tv-hint").textContent = `1° Punto fissato a ${price} — Ora clicca il 2° punto...`; renderTV(true); }
      else {
        const a = ST.p1; ST.p1 = null;
        if (ST.mode === "t" && a.x !== tStr) ST.drawn.push({ ticker: P.ticker, type: "trendline", x0: a.x, y0: a.y, x1: tStr, y1: price, Regola: `Breakout Trendline (${a.y} -> ${price})` });
        else if (ST.mode === "rect") ST.drawn.push({ ticker: P.ticker, type: "rect", x0: a.x, y0: a.y, x1: tStr, y1: price, Regola: `Breakout Rettangolo (${Math.min(a.y, price)} - ${Math.max(a.y, price)})` });
        else if (ST.mode === "fib") ST.drawn.push({ ticker: P.ticker, type: "fibo", x0: a.x, y0: Math.min(a.y, price), x1: tStr, y1: Math.max(a.y, price), Regola: `Fibonacci (${Math.min(a.y, price)} - ${Math.max(a.y, price)})` });
        else if (ST.mode === "rr" && a.y !== price) {
          const tp = Number((a.y + (a.y - price) * P.rrMult).toFixed(dp));
          const pz = Number(((P.capitale * (P.rischioPct / 100)) / Math.abs(a.y - price)).toFixed(2));
          ST.drawn.push({ ticker: P.ticker, type: "rr_tool", x0: a.x, y0: a.y, x1: tStr, y1: price, tp, pezzi: pz, Regola: `Setup R:R Entry ${a.y} | SL ${price} | TP ${tp} (${pz} Pz)` });
        }
        setM("cursor"); updOut(); renderTV(true);
      }
    }
  });
}

function setM(m) {
  ST.mode = m; ST.p1 = null;
  document.querySelectorAll("#tv-tb button[data-m]").forEach((b) => b.classList.toggle("on", b.dataset.m === m));
  const h = { h: "Clicca sul grafico (o sullo Z-Score) per linea orizzontale...", v: "Clicca la data per linea verticale temporale...", t: "Clicca il 1° punto della trendline...", rect: "Clicca il 1° angolo del rettangolo...", fib: "Clicca il 1° estremo di Fibonacci...", rr: "Clicca il livello di ENTRY (poi lo Stop Loss)...", del: "Clicca sul grafico per rimuovere l'ultimo disegno..." };
  $("tv-hint").textContent = h[m] || "";
}

function updOut() {
  const box = $("tv-out-box"), tb = $("tv-tbl"), btn = $("tv-save-gh");
  if (btn) btn.textContent = `💾 Salva Alert su GitHub (${ST.drawn.length})`;
  if (!ST.drawn.length) {
    if (box) box.style.display = "none";
    return;
  }
  if (box) box.style.display = "block";
  if (tb) {
    tb.innerHTML = `<table><thead><tr><th>Strumento</th><th>Dettaglio Alert Pronto</th></tr></thead><tbody>${ST.drawn.map((d) => `<tr><td><b>${d.type.toUpperCase()}</b></td><td>${d.Regola}</td></tr>`).join("")}</tbody></table>`;
  }
}

async function salvaDisegniSuGitHub() {
  if (!ST.drawn.length) {
    $("tv-hint").textContent = "⚠️ Disegna prima una linea sul grafico o clicca un livello sullo Z-Score.";
    return;
  }
  if (!P.ghToken || !P.ghRepo) {
    $("tv-hint").textContent = "❌ Credenziali GitHub mancanti in st.secrets (GITHUB_TOKEN / GITHUB_REPO).";
    return;
  }

  const btn = $("tv-save-gh");
  btn.disabled = true;
  btn.textContent = "⏳ Salvataggio su GitHub...";

  try {
    const apiUrl = `https://api.github.com/repos/${P.ghRepo}/contents/${P.ghPath}?ref=${P.ghBranch || "main"}`;
    const headers = {
      "Authorization": `Bearer ${P.ghToken}`,
      "Accept": "application/vnd.github.v3+json",
      "Content-Type": "application/json"
    };

    let db = {};
    let sha = null;
    const resGet = await fetch(apiUrl, { headers, cache: "no-store" });
    if (resGet.ok) {
      const fileData = await resGet.json();
      sha = fileData.sha;
      const decoded = decodeURIComponent(escape(atob(fileData.content.replace(/[^A-Za-z0-9+/=]/g, ""))));
      db = decoded.trim() ? JSON.parse(decoded) : {};
    }

    const baseIdx = Object.keys(db).length;
    const maruPct = Number($("tv-maru") ? $("tv-maru").value : 80);
    const dEndStr = String(P.bars[P.bars.length - 1][0]).slice(0, 10);
    let aggiunti = 0;

    ST.drawn.forEach((shp) => {
      const stT = shp.type;
      if (stT === "zscore_line") {
        const kId = `${P.ticker}_${P.tf}_zscore_${baseIdx + aggiunti}`;
        db[kId] = {
          Ticker: P.ticker, Timeframe_Label: P.tfLabel, Timeframe: P.tf,
          Tipo_Geometria: "zscore", x0: String(shp.x0 || dEndStr), x1: dEndStr,
          y0: Number(shp.y0), y1: Number(P.zWin || 50),
          Regola: shp.Regola, Soglia_Corpo_Pct: 0.0, Stato: "ATTIVO"
        };
        aggiunti++;
      } else if (stT === "vertical") {
        const dtV = String(shp.x0 || "").slice(0, 10);
        const kId = `${P.ticker}_${P.tf}_vertical_${baseIdx + aggiunti}`;
        db[kId] = {
          Ticker: P.ticker, Timeframe_Label: P.tfLabel, Timeframe: P.tf,
          Tipo_Geometria: "vertical", x0: dtV, x1: dtV,
          y0: Number(shp.y0), y1: Number(shp.y0),
          Regola: `⏳ Scadenza Temporale (${dtV})`, Soglia_Corpo_Pct: 0.0, Stato: "ATTIVO"
        };
        aggiunti++;
      } else if (stT === "horizontal") {
        const kId = `${P.ticker}_${P.tf}_horizontal_${baseIdx + aggiunti}`;
        db[kId] = {
          Ticker: P.ticker, Timeframe_Label: P.tfLabel, Timeframe: P.tf,
          Tipo_Geometria: "horizontal", x0: String(shp.x0 || dEndStr), x1: dEndStr,
          y0: Number(shp.y0), y1: Number(shp.y0),
          Regola: shp.Regola, Soglia_Corpo_Pct: maruPct, Stato: "ATTIVO"
        };
        aggiunti++;
      } else if (stT === "trendline") {
        const kId = `${P.ticker}_${P.tf}_line_${baseIdx + aggiunti}`;
        db[kId] = {
          Ticker: P.ticker, Timeframe_Label: P.tfLabel, Timeframe: P.tf,
          Tipo_Geometria: "line", x0: String(shp.x0), x1: String(shp.x1),
          y0: Number(shp.y0), y1: Number(shp.y1),
          Regola: shp.Regola, Soglia_Corpo_Pct: maruPct, Stato: "ATTIVO"
        };
        aggiunti++;
      } else if (stT === "rect") {
        const yTop = Math.max(Number(shp.y0), Number(shp.y1));
        const yBot = Math.min(Number(shp.y0), Number(shp.y1));
        const kId = `${P.ticker}_${P.tf}_rectangle_${baseIdx + aggiunti}`;
        db[kId] = {
          Ticker: P.ticker, Timeframe_Label: P.tfLabel, Timeframe: P.tf,
          Tipo_Geometria: "rectangle", x0: String(shp.x0), x1: dEndStr,
          y0: yTop, y1: yBot,
          Regola: shp.Regola, Soglia_Corpo_Pct: maruPct, Stato: "ATTIVO"
        };
        aggiunti++;
      } else if (stT === "rr_tool") {
        [["Entry R:R", shp.y0], ["Stop Loss R:R", shp.y1], ["Take Profit R:R", shp.tp]].forEach(([lbl, val]) => {
          const kId = `${P.ticker}_${P.tf}_horizontal_${baseIdx + aggiunti}`;
          db[kId] = {
            Ticker: P.ticker, Timeframe_Label: P.tfLabel, Timeframe: P.tf,
            Tipo_Geometria: "horizontal", x0: dEndStr, x1: dEndStr,
            y0: Number(val), y1: Number(val),
            Regola: `Alert ${lbl} (${val})`, Soglia_Corpo_Pct: 0.0, Stato: "ATTIVO"
          };
          aggiunti++;
        });
      }
    });

    const jsonStr = JSON.stringify(db, null, 2);
    const contentB64 = btoa(unescape(encodeURIComponent(jsonStr)));
    const putBody = {
      message: `Nuovi alert ${P.ticker}`,
      content: contentB64,
      branch: P.ghBranch || "main"
    };
    if (sha) putBody.sha = sha;

    const resPut = await fetch(`https://api.github.com/repos/${P.ghRepo}/contents/${P.ghPath}`, {
      method: "PUT", headers, body: JSON.stringify(putBody)
    });

    if (!resPut.ok) throw new Error(`HTTP ${resPut.status}`);

    ST.drawn.forEach((d) => {
      if (d.type === "horizontal") (P.hlines = P.hlines || []).push({ price: d.y0, color: "#22c55e", title: "🔔 ALERT", style: 0 });
      if (d.type === "zscore_line") (P.zlines = P.zlines || []).push(d.y0);
    });
    ST.drawn = [];
    updOut();
    renderTV(true);
    $("tv-hint").innerHTML = `<span style="color:#22c55e;">✅ ${aggiunti} alert salvati istantaneamente su GitHub!</span>`;
  } catch (err) {
    $("tv-hint").innerHTML = `<span style="color:#ef4444;">❌ Errore salvataggio GitHub: ${err.message}</span>`;
  } finally {
    btn.disabled = false;
    btn.textContent = `💾 Salva Alert su GitHub (${ST.drawn.length})`;
  }
}

document.querySelectorAll("#tv-tb button[data-m]").forEach((b) => b.addEventListener("click", () => setM(b.dataset.m === ST.mode && b.dataset.m !== "cursor" ? "cursor" : b.dataset.m)));
if ($("tv-save-gh")) $("tv-save-gh").addEventListener("click", salvaDisegniSuGitHub);

function bootTVPro() {
  $("chk-vol").checked = Boolean(P.showVol);
  $("chk-e20").checked = (P.emas || new Array()).includes("EMA 20");
  $("chk-e50").checked = (P.emas || new Array()).includes("EMA 50");
  $("chk-e100").checked = (P.emas || new Array()).includes("EMA 100");
  $("chk-e200").checked = (P.emas || new Array()).includes("EMA 200");
  $("chk-bb").checked = Boolean(P.showBB);
  $("chk-vwap").checked = Boolean(P.showVwap && P.vwap && P.vwap.length);
  $("chk-poc").checked = Boolean(P.showPoc);
  $("chk-htf").checked = Boolean(P.showHtf);
  $("chk-swings").checked = Boolean(P.showSwings);
  $("chk-smc").checked = Boolean(P.showSmc);
  $("chk-rs").checked = (P.oscs || new Array()).includes("Forza Relativa vs Benchmark (RS)");
  $("chk-rsi").checked = (P.oscs || new Array()).includes("RSI (14)");
  $("chk-macd").checked = (P.oscs || new Array()).includes("MACD (12, 26, 9)");
  $("chk-z").checked = (P.oscs || new Array()).includes("Z-Score (±2)");
  $("chk-swvp").checked = Boolean(P.showSwVp);
  ["chk-vol", "chk-e20", "chk-swvp", "chk-e50", "chk-e100", "chk-e200", "chk-bb", "chk-vwap", "chk-poc", "chk-htf", "chk-swings", "chk-smc", "chk-rs", "chk-rsi", "chk-macd", "chk-z"].forEach((id) => $(id).addEventListener("change", () => renderTV(true)));
  renderTV(false);
  updOut();
}
if (typeof LightweightCharts !== "undefined") bootTVPro();
</script>
</body>
</html>
"""

    import streamlit.components.v1 as components
    components.html(html_tv_1 + html_tv_2 + html_tv_3, height=920, scrolling=False)
    
    # ==========================================================================
    # MODULO: TRADINGVIEW PRO — CALCOLATORE FINECOX OMS (BLOCCO 6/9)
    # ==========================================================================
    with st.expander("🎯 Calcolatore Esatto Posizione & Invio Ticket FinecoX OMS", expanded=False):
        rischio_usd_tv = float(tv_capitale) * (float(tv_rischio_pct) / 100.0)
        pc1, pc2, pc3, pc4 = st.columns(4)
        with pc1:
            man_entry = st.number_input("Prezzo Entry:", value=round(p_now_tv, dec_tv), step=0.10, key="tv_man_entry")
        with pc2:
            man_sl = st.number_input("Stop Loss:", value=round(p_now_tv - (1.5 * atr_now_tv), dec_tv), step=0.10, key="tv_man_sl")
        with pc3:
            tp_default = man_entry + ((man_entry - man_sl) * tv_rr_ratio)
            man_tp = st.number_input("Take Profit:", value=round(tp_default, dec_tv), step=0.10, key="tv_man_tp")
        with pc4:
            dist_man = abs(man_entry - man_sl)
            pz_man = (rischio_usd_tv / dist_man) if dist_man > 0 else 0.0
            st.metric("Taglia Calcolata", f"{pz_man:.2f} Pz", f"Noz: {pz_man * man_entry:,.0f} | Rischio: {rischio_usd_tv:.0f}")

        lato_tv = "BUY (Long)" if man_entry >= man_sl else "SELL (Short - Marginazione)"
        st.button(
            f"🇮🇹 Precompila Ticket FinecoX ({tv_ticker})",
            type="primary",
            use_container_width=True,
            disabled=(man_entry == man_sl or pz_man <= 0),
            key="tv_btn_send_oms",
            on_click=lambda: invia_a_oms_finecox(tv_ticker, man_entry, man_sl, man_tp, pz_man, lato_tv)
        )

    # ==========================================================================
    # MODULO: TRADINGVIEW PRO — ALERT SU INDICATORI & REGIMI (BLOCCO 8/9)
    # ==========================================================================
    st.markdown("##### 🧠 2. Arma Alert su Indicatori & Regimi (Senza Disegnare Linee)")
    ind_a1, ind_a2 = st.columns([2.2, 1.3])
    with ind_a1:
        cond_ind_scelta = st.selectbox(
            "Seleziona condizione quantitativa da monitorare:",
            [
                "📉 Z-Score Estremo (Incrocio ±2.0)",
                f"🚀 Forza Relativa (RS incrocia al rialzo EMA 20 vs {tv_bench_rs})",
                "🏛️ Trend Strutturale (Chiusura sopra/sotto EMA 200)",
                "🌀 Volatility Squeeze (Compressione Bande Bollinger < 15° pct)",
                "📐 Inversione SMC (CHoCH + Ritracciamento Fib 0.618–0.786)"
            ],
            key="tv_ind_alert_sel"
        )
    with ind_a2:
        st.markdown("<div style='padding-top:28px;'></div>", unsafe_allow_html=True)
        if st.button("⚡ Arma Alert Indicatore su GitHub", use_container_width=True, key="tv_btn_ind_alert"):
            db_esistente, _, _ = gestisci_alert_cloud(azione="leggi")
            k_ind = f"{tv_ticker}_{tv_tf}_indicator_{len(db_esistente)}"
            nuovo_ind = {
                k_ind: {
                    "Ticker": tv_ticker, "Timeframe_Label": tv_tf_label, "Timeframe": tv_tf,
                    "Tipo_Geometria": "indicator", "x0": str(df_tv.index[-1])[:10], "x1": str(df_tv.index[-1])[:10],
                    "y0": p_now_tv, "y1": p_now_tv, "Regola": cond_ind_scelta,
                    "Soglia_Corpo_Pct": 0.0, "Stato": "ATTIVO"
                }
            }
            _, ok_gh_i, msg_gh_i = gestisci_alert_cloud(azione="aggiungi", nuovi_items=nuovo_ind, msg_commit=f"Alert indicatore {tv_ticker}")
            carica_dati_home_live.clear()
            if ok_gh_i:
                st.success("✅ Alert indicatore armato e sincronizzato su GitHub!")
                st.rerun()
            else:
                st.warning(f"⚠️ Salvato in locale, ma sync GitHub non riuscito: {msg_gh_i}")
    # ==========================================================================
    # MODULO: TRADINGVIEW PRO — REGISTRO ALERT & DISARMO (BLOCCO 9/9)
    # ==========================================================================
    if db_geo_view:
        righe_alert_tv = []
        chiavi_alert_tv = []
        for k_al, v_al in db_geo_view.items():
            if isinstance(v_al, dict) and v_al.get("Stato") == "ATTIVO":
                chiavi_alert_tv.append(k_al)
                t_g_str = str(v_al.get("Tipo_Geometria", "")).upper()
                rif_str = str(v_al.get("x0", ""))[:10] if t_g_str == "VERTICAL" else f"{float(v_al.get('y0', 0.0)):.{dec_tv}f}"
                righe_alert_tv.append({
                    "ID": k_al,
                    "Ticker": v_al.get("Ticker"),
                    "Timeframe": v_al.get("Timeframe_Label"),
                    "Tipo": t_g_str,
                    "Target (Prezzo / Data)": rif_str,
                    "Regola": v_al.get("Regola", ""),
                    "Corpo %": f"{int(v_al.get('Soglia_Corpo_Pct', 0))}%"
                })
        if righe_alert_tv:
            st.markdown("##### 📋 Registro Alert Attivi sul Cloud (Prezzo, Tempo & Indicatori)")
            st.dataframe(pd.DataFrame(righe_alert_tv), use_container_width=True, hide_index=True)

            del_c1, del_c2 = st.columns([2.5, 1.5])
            with del_c1:
                id_del_tv = st.selectbox(
                    "Seleziona alert da disarmare:",
                    options=chiavi_alert_tv,
                    format_func=lambda x: f"{db_geo_view[x]['Ticker']} — {db_geo_view[x]['Regola']} ({db_geo_view[x]['Timeframe_Label']})",
                    label_visibility="collapsed",
                    key="tv_lab_sel_del"
                )
            with del_c2:
                if st.button("❌ Disarma & Elimina Alert Selezionato", use_container_width=True, key="tv_lab_btn_del"):
                    if id_del_tv in db_geo_view:
                        tk_rem = db_geo_view[id_del_tv]["Ticker"]
                        gestisci_alert_cloud(azione="elimina", filtra_rimozione=lambda k, v: k == id_del_tv, msg_commit=f"Eliminato alert {tk_rem}")
                        carica_dati_home_live.clear()
                        st.rerun()


# ==========================================
# TAB 02: ANALISI GARCH Volatilità (PARTE 1/3)
# ==========================================
if scelta_modulo == "📈 Analisi GARCH Volatilità":

    st.subheader("📈 Studio Quantitativo della Volatilità (GARCH) & Anticipo Cambio Trend")

    with st.expander("📖 Guida Dettagliata all'Utilizzo: Come Configurare, Leggere e Anticipare il Trend", expanded=True):
        st.markdown("""
        ### 🎯 Cosa fa questo modulo e perché anticipa i cambi di trend?
        I modelli **GARCH** (*Generalized Autoregressive Conditional Heteroskedasticity*) non prevedono direttamente se il prezzo salirà o scenderà, ma **prevedono l'energia e il nervosismo del mercato**. Nei mercati finanziari, **la volatilità cambia regime prima che il trend del prezzo diventi evidente a tutti**:
        * **Prima di un grande rialzo:** La volatilità si comprime ai minimi (*Volatility Squeeze*). Il mercato sembra "addormentato", ma sta accumulando energia.
        * **Alla fine di un crollo:** La volatilità esplode verso un picco di panico (*Climax*). Nel momento esatto in cui la curva GARCH smette di salire e inizia a piegare verso il basso, il trend ribassista è spesso già finito.
        * **All'inizio di un crollo:** La volatilità inizia a salire bruscamente mentre il prezzo perde la sua media di breve periodo (EMA 21).

        ---

        ### ⚙️ Come si usa (Configurazione Parametri)
        1. **Ticker & Orizzonte:** Inserisci il simbolo (es. `AAPL`, `NVDA`, `^GSPC`, `BTC-USD`). Usa **3 Anni** o **5 Anni** per avere abbastanza cicli di mercato.
        2. **Parametri (p, q):**
           * **`p = 1, q = 1`** è lo standard istituzionale più stabile e affidabile.
           * Aumenta **`p` (es. 2 o 3)** se vuoi che il modello reagisca più velocemente agli shock degli ultimi giorni.
        3. **Variante Modello:**
           * **GJR-GARCH (Consigliato per Azioni e Indici):** Cattura l'*effetto leva* (i crolli generano più panico dei rialzi) ed è il più efficace per individuare i minimi di panico.
           * **EGARCH:** Ideale per Crypto e asset molto esplosivi, perché modella la volatilità in scala logaritmica.
           * **Standard GARCH:** Modello simmetrico di base.

        ---

        ### 🚦 Come leggere i Segnali Anticipatori sul Grafico
        Il motore incrocia la **Volatilità Condizionale GARCH** con la **EMA 21** e i **Percentili Storici (252 giorni)** per generare 3 segnali visivi direttamente sul grafico:
        * **🟣 Rombo Viola — SQUEEZE (Compressione Estrema):** La volatilità GARCH è scesa sotto il **15° percentile** dell'ultimo anno. Indica calma piatta prima di un movimento direzionale violento (prepara ordini in breakout).
        * **🟢 Triangolo Verde — INVERSIONE DA PANICO (Climax Bottom):** La volatilità GARCH ha superato l'**85° percentile** (panico estremo) e sta **iniziando a scendere**, mentre il prezzo recupera forza. Spesso anticipa l'inversione rialzista prima degli oscillatori tradizionali.
        * **🔴 Triangolo Rosso — ESPANSIONE RIBASSISTA (Trend Break):** La volatilità GARCH accelera sopra la sua media (+15%) mentre il prezzo rompe al ribasso la **EMA 21**. Segnala l'avvio di una fase distributiva o ribassista.
        """)

    g_col1, g_col2, g_col3 = st.columns(3)
    with g_col1:
        garch_ticker = st.text_input("Inserisci Ticker da analizzare (es. AAPL, BTC-USD, ^GSPC):", value="AAPL", key="garch_tk_input")
        garch_periodo = st.selectbox("Orizzonte storico dati:", ["1 Anno", "3 Anni", "5 Anni", "10 Anni", "Storico Massimo"], index=1, key="garch_per_sel")
        mappa_periodi_garch = {"1 Anno": "1y", "3 Anni": "3y", "5 Anni": "5y", "10 Anni": "10y", "Storico Massimo": "max"}
    with g_col2:
        param_p = st.slider("Ordine Autoregressivo - Shock Recenti (p):", min_value=1, max_value=5, value=1, key="garch_p")
        param_q = st.slider("Ordine Media Mobile - Persistenza Volatilità (q):", min_value=1, max_value=5, value=1, key="garch_q")
    with g_col3:
        mod_type = st.selectbox("Variante Modello GARCH:", ["GJR-GARCH (Asimmetrico)", "EGARCH", "Standard GARCH"], index=0, key="garch_type")
        finestra_regime = st.slider("Finestra Regimi Volatilità (Giorni):", min_value=60, max_value=504, value=252, step=21, key="garch_win_reg")

    st.markdown("---")
    if mod_type == "Standard GARCH":
        st.info(f"ℹ️ **Standard GARCH ({param_p}, {param_q}) [Simmetrico]:** Un rialzo del +5% e un crollo del -5% hanno lo stesso identico impatto sulla volatilità futura.")
    elif mod_type == "GJR-GARCH (Asimmetrico)":
        st.info(f"ℹ️ **GJR-GARCH ({param_p}, {param_q}) [Asimmetrico a Soglia]:** Attiva un fattore extra (*Gamma*) quando i rendimenti sono negativi, catturando il panico da crollo.")
    elif mod_type == "EGARCH":
        st.info(f"ℹ️ **EGARCH ({param_p}, {param_q}) [Esponenziale]:** Modella il logaritmo della volatilità, adattandosi rapidamente a shock estremi senza distorsioni.")
    st.markdown("---")

    # ==========================================
    # TAB 02: MOTORE ECONOMETRICO & KPI (PARTE 2/3)
    # ==========================================
    if st.button("📊 Elabora Modello Volatilità & Segnali Trend", type="primary", key="garch_btn_start"):
        st.info(f"Recupero dati storici e calcolo regimi GARCH per {garch_ticker}...")
        df_g = yf.download(tickers=garch_ticker, period=mappa_periodi_garch[garch_periodo], interval="1d", auto_adjust=False, multi_level_index=False, progress=False)
        
        if df_g is not None and len(df_g) > 100:
            df_g.columns = [str(c).strip() for c in df_g.columns]
            df_g["Close_F"] = df_g["Close"].astype(float)
            df_g["Returns"] = 100 * np.log(df_g["Close_F"] / df_g["Close_F"].shift(1))
            df_g = df_g.dropna().copy()
            
            with st.spinner("Stima econometrica GARCH e rilevamento cambi di regime..."):
                try:
                    if mod_type == "Standard GARCH":
                        mod = arch_model(df_g["Returns"], p=param_p, q=param_q, vol="GARCH", dist="normal")
                    elif mod_type == "GJR-GARCH (Asimmetrico)":
                        mod = arch_model(df_g["Returns"], p=param_p, o=1, q=param_q, vol="GARCH", dist="normal")
                    elif mod_type == "EGARCH":
                        mod = arch_model(df_g["Returns"], p=param_p, q=param_q, vol="EGARCH", dist="normal")
                        
                    res_garch = mod.fit(disp="off")
                    
                    df_g["Cond_Vol"] = res_garch.conditional_volatility * np.sqrt(252)
                    df_g["EMA21"] = df_g["Close_F"].ewm(span=21, adjust=False).mean()
                    
                    win_eff = min(finestra_regime, max(30, len(df_g) // 2))
                    df_g["Vol_Rank"] = df_g["Cond_Vol"].rolling(win_eff).rank(pct=True) * 100.0
                    df_g["Vol_SMA10"] = df_g["Cond_Vol"].rolling(10).mean()
                    df_g["Vol_Diff"] = df_g["Cond_Vol"].diff()

                    cond_squeeze = (df_g["Vol_Rank"] <= 15.0) & (df_g["Vol_Rank"].shift(1) > 15.0)
                    
                    cond_panic_rev = (
                        (df_g["Vol_Rank"].shift(1) >= 85.0) &
                        (df_g["Vol_Diff"] < 0) &
                        (df_g["Vol_Diff"].shift(1) >= 0) &
                        (df_g["Close_F"] > df_g["Close_F"].shift(1))
                    )
                    
                    cond_bear_break = (
                        (df_g["Cond_Vol"] > df_g["Vol_SMA10"] * 1.15) &
                        (df_g["Close_F"] < df_g["EMA21"]) &
                        (df_g["Close_F"].shift(1) >= df_g["EMA21"].shift(1))
                    )

                    vol_attuale = float(df_g["Cond_Vol"].iloc[-1])
                    rank_attuale = float(df_g["Vol_Rank"].iloc[-1]) if not np.isnan(df_g["Vol_Rank"].iloc[-1]) else 50.0
                    prezzo_last = float(df_g["Close_F"].iloc[-1])
                    ema21_last = float(df_g["EMA21"].iloc[-1])
                    var_vol_1d = float(df_g["Vol_Diff"].iloc[-1])

                    if rank_attuale <= 15.0:
                        regime_txt = "🟣 COMPRESSIONE (Squeeze)"
                        azione_txt = "Energia accumulata: attendi breakout"
                    elif rank_attuale >= 85.0 and var_vol_1d < 0:
                        regime_txt = "🟢 PICCO PANICO IN CALO"
                        azione_txt = "Possibile inversione rialzista"
                    elif rank_attuale >= 85.0 and var_vol_1d >= 0:
                        regime_txt = "🚨 PANICO IN ESPANSIONE"
                        azione_txt = "Alta turbolenza: attendi stabilizzazione"
                    elif prezzo_last > ema21_last and var_vol_1d <= 0:
                        regime_txt = "🔵 TREND RIALZISTA ORDINATO"
                        azione_txt = "Volatilità sotto controllo"
                    else:
                        regime_txt = "🟡 TRANSIZIONE / NEUTRALE"
                        azione_txt = "Monitora incrocio EMA 21"

                    k1, k2, k3, k4 = st.columns(4)
                    with k1:
                        st.metric("Volatilità GARCH Attuale", f"{round(vol_attuale, 2)} %", f"{round(var_vol_1d, 2)}% vs ieri")
                    with k2:
                        st.metric("Percentile Storico Volatilità", f"{round(rank_attuale, 1)}° pct", f"Finestra {win_eff}g")
                    with k3:
                        st.metric("Prezzo vs EMA 21", f"$ {round(prezzo_last, 2)}", f"EMA21: $ {round(ema21_last, 2)}")
                    with k4:
                        st.metric("Regime & Segnale Trend", regime_txt, azione_txt)
                    # ==========================================
                    # TAB 02: GRAFICI E REGISTRO SEGNALI (PARTE 3/3)
                    # ==========================================
                    st.markdown("##### 📊 Correlazione Prezzo, EMA 21, Segnali Anticipatori e Volatilità GARCH")
                    fig_combined = grp.Figure()

                    fig_combined.add_trace(grp.Scatter(
                        x=df_g.index, y=df_g["Close_F"], mode="lines",
                        name=f"Prezzo ({garch_ticker})", line=dict(color="#38bdf8", width=2)
                    ))
                    fig_combined.add_trace(grp.Scatter(
                        x=df_g.index, y=df_g["EMA21"], mode="lines",
                        name="EMA 21 (Trend Breve)", line=dict(color="#facc15", width=1.4, dash="dot")
                    ))
                    fig_combined.add_trace(grp.Scatter(
                        x=df_g.index, y=df_g["Cond_Vol"], mode="lines",
                        name=f"Volatilità {mod_type} (%)", line=dict(color="#f43f5e", width=1.7),
                        yaxis="y2"
                    ))

                    df_sq = df_g[cond_squeeze]
                    if not df_sq.empty:
                        fig_combined.add_trace(grp.Scatter(
                            x=df_sq.index, y=df_sq["Close_F"], mode="markers",
                            marker=dict(color="#a855f7", size=10, symbol="diamond"),
                            name="🟣 Squeeze (Compressione)"
                        ))

                    df_pr = df_g[cond_panic_rev]
                    if not df_pr.empty:
                        fig_combined.add_trace(grp.Scatter(
                            x=df_pr.index, y=df_pr["Close_F"], mode="markers",
                            marker=dict(color="#22c55e", size=13, symbol="triangle-up"),
                            name="🟢 Inversione da Panico"
                        ))

                    df_bb = df_g[cond_bear_break]
                    if not df_bb.empty:
                        fig_combined.add_trace(grp.Scatter(
                            x=df_bb.index, y=df_bb["Close_F"], mode="markers",
                            marker=dict(color="#ef4444", size=13, symbol="triangle-down"),
                            name="🔴 Espansione Ribassista"
                        ))

                    fig_combined.update_layout(
                        template="plotly_dark",
                        height=500,
                        margin=dict(l=20, r=20, t=15, b=20),
                        xaxis_rangeslider_visible=False,
                        dragmode="pan",
                        hovermode="x unified",
                        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                        xaxis=dict(gridcolor="rgba(51, 65, 85, 0.25)", fixedrange=False),
                        yaxis=dict(
                            title=dict(text=f"Prezzo {garch_ticker} (USD)", font=dict(color="#38bdf8")),
                            tickfont=dict(color="#38bdf8"),
                            gridcolor="rgba(51, 65, 85, 0.25)",
                            fixedrange=False
                        ),
                        yaxis2=dict(
                            title=dict(text="Volatilità Annualizzata GARCH (%)", font=dict(color="#f43f5e")),
                            tickfont=dict(color="#f43f5e"),
                            anchor="x",
                            overlaying="y",
                            side="right",
                            gridcolor="rgba(0, 0, 0, 0)",
                            fixedrange=False
                        )
                    )                    
                    applica_crosshair_tv(fig_combined, hovermode="x", sync_all_x=True)
                    st.plotly_chart(fig_combined, use_container_width=True, key="garch_combined_chart", config={"scrollZoom": True})

                    st.markdown("##### 🌡️ Termometro Regime di Volatilità (Percentile Rolling 0–100%)")
                    fig_rank = grp.Figure()
                    fig_rank.add_trace(grp.Scatter(
                        x=df_g.index, y=df_g["Vol_Rank"], mode="lines",
                        name="Percentile Volatilità", line=dict(color="#f59e0b", width=1.8),
                        fill="tozeroy", fillcolor="rgba(245, 158, 11, 0.12)"
                    ))
                    fig_rank.add_hline(y=85, line_dash="dash", line_color="#ef4444", annotation_text="Zona Panico (85°)")
                    fig_rank.add_hline(y=15, line_dash="dash", line_color="#a855f7", annotation_text="Zona Squeeze (15°)")
                    fig_rank.update_layout(
                        template="plotly_dark",
                        height=260,
                        margin=dict(l=20, r=20, t=15, b=20),
                        dragmode="pan",
                        yaxis=dict(title="Percentile (%)", range=[0, 100], fixedrange=False),
                        xaxis=dict(fixedrange=False),
                        showlegend=False
                    )
                    st.plotly_chart(fig_rank, use_container_width=True, key="garch_rank_chart", config={"scrollZoom": True})

                    st.markdown("##### 📋 Registro Ultimi Segnali Anticipatori Rilevati")
                    eventi_garch = []
                    for idx_dt, row_g in df_g.iterrows():
                        if cond_squeeze.loc[idx_dt]:
                            eventi_garch.append({"Data": idx_dt.strftime("%d/%m/%Y"), "Segnale": "🟣 SQUEEZE (Compressione)", "Prezzo ($)": round(row_g["Close_F"], 2), "Volatilità GARCH (%)": round(row_g["Cond_Vol"], 2)})
                        if cond_panic_rev.loc[idx_dt]:
                            eventi_garch.append({"Data": idx_dt.strftime("%d/%m/%Y"), "Segnale": "🟢 INVERSIONE DA PANICO", "Prezzo ($)": round(row_g["Close_F"], 2), "Volatilità GARCH (%)": round(row_g["Cond_Vol"], 2)})
                        if cond_bear_break.loc[idx_dt]:
                            eventi_garch.append({"Data": idx_dt.strftime("%d/%m/%Y"), "Segnale": "🔴 ESPANSIONE RIBASSISTA", "Prezzo ($)": round(row_g["Close_F"], 2), "Volatilità GARCH (%)": round(row_g["Cond_Vol"], 2)})

                    if eventi_garch:
                        df_ev_garch = pd.DataFrame(eventi_garch).iloc[::-1].head(15)
                        st.dataframe(df_ev_garch, use_container_width=True, hide_index=True)
                    else:
                        st.info("Nessun segnale estremo rilevato nella finestra selezionata.")

                except Exception as ex:
                    st.error(f"Errore durante la convergenza del modello GARCH: {ex}")
        else:
            st.warning("Dati storici insufficienti. Prova ad estendere l'orizzonte temporale o verifica il ticker")

# ==============================================================================
# TAB 04: BREAKOUT SWING HIGH, MARUBOZU, POC ATH & VOLUMI (PARTE 1/7 - GUIDA & UI)
# ==============================================================================
if scelta_modulo == "🚀 Breakout Swing & Higher Low":

    st.subheader("🚀 Breakout Swing High (Marubozu), POC Storico/ATH & Flussi Istituzionali")

    with st.expander("📖 Guida Dettagliata Completa: POC Storico/ATH, Swing High, Volumi, Momentum & Gestione Posizione", expanded=True):
        st.markdown("""
        ### 🎯 Obiettivo e Architettura del Modulo
        Questo laboratorio combina **analisi strutturale del prezzo**, **flussi volumetrici istituzionali ("dove sono i soldi")**, **accelerazione statistica (Z-Score)** e **money management multi-frazione** in un unico flusso decisionale oggettivo.

        ---

        ### 1️⃣ I Due Pilastri Volumetrici Assoluti (Calcolati sempre su Storico `MAX`)
        Calcolare un Volume Profile su pochi anni falsa i livelli perché taglia fuori il vero **All-Time High (ATH)**. Il motore scarica **sempre l'intero storico massimo (`MAX`)** per estrarre i due nodi istituzionali reali:
        * **🔴 POC Storico Assoluto (`MAX`):** Il livello di prezzo con il maggior volume scambiato in tutta la vita del titolo.
        * **🔵 POC dall'ATH Assoluto:** Isola i volumi scambiati **dal giorno del massimo storico assoluto ad oggi**. Quando il prezzo rompe al rialzo anche il **POC dall'ATH**, significa che l'intero blocco di venditori/intrappolati post-crollo è stato assorbito.

        ---

        ### 2️⃣ Struttura del Prezzo: Livelli a Gradini Swing High (Linee Tratteggiate Gialle)
        * **Rilevamento oggettivo:** Identifica ogni massimo relativo (*Swing High*, confermato da $N$ candele più basse a destra e sinistra) e proietta una **linea orizzontale tratteggiata gialla** verso destra finché il prezzo non la rompe al rialzo.

        ---

        ### 3️⃣ Trigger di Ingresso: Candela Marubozu + Volumi + Cambio Momentum
        La rottura della linea tratteggiata gialla viene convalidata **solo** se concorrono questi fattori:
        * **🔥 Candela Marubozu:** Chiusura rialzista sopra lo Swing High con corpo pieno ($\ge$ soglia Marubozu impostata, es. `75%` del range `High-Low`), filtrando i falsi breakout fatti con lunghe ombre.
        * **💵 Esplosione Volumi (`RVOL ≥ Soglia`) & Accumulazione (`CMF 20g > 0`):** Certificano l'ingresso reale dei capitali istituzionali (barre dorate nel pannello volumi).
        * **🔄 Cambio Momentum (`Z-Score > SMA 9`):** Nel pannello inferiore, quando lo **Z-Score** incrocia al rialzo la **SMA 9 arancione** (pallini verdi), l'accelerazione gira in positivo.

        ---

        ### 4️⃣ Simulatore Operativo a Due Frazioni (Break-Even & Runner ATH)
        All'apertura della candela successiva alla Marubozu di rottura (`t+1`), il simulatore entra con **Rischio Fisso Frazionario** (stop loss posizionato sul minimo dello swing precedente) dividendo la taglia in **2 contratti**:
        * **Frazione A (Target Rapido 1:4 o GEO-POC):** Viene liquidata al raggiungimento del rapporto **1:4** oppure al primo **GEO-POC** superiore.
        * **Frazione B (Runner ad Oltranza a Rischio Zero):** Appena la Frazione A va a target, lo Stop Loss della Frazione B viene **spostato automaticamente a Break-Even (al prezzo di ingresso)**, lasciando correre il profitto senza rischio fino all'**All-Time High (ATH)**.
        """)
    tab_brk_singolo, tab_brk_scanner = st.tabs([
        "🔍 1. Analisi Singolo Ticker & Backtest Continuazione",
        "🌐 2. Scanner Multi-Paniere Inversioni Bottom + Marubozu"
    ])

    with tab_brk_singolo:

        b_col1, b_col2, b_col3 = st.columns(3)
    
        with b_col1:
            st.markdown("#### 🗂️ 1. Asset & Finestra Grafico")
            bt_ticker = st.text_input("Ticker da analizzare:", value="NVDA", key="bt_tk_in").strip().upper()
            bt_periodo = st.selectbox("Finestra Grafico & Backtest (POC sempre su MAX):", ["1 Anno", "3 Anni", "5 Anni", "Storico Massimo"], index=2, key="bt_per_in")
            mappa_barre_vis = {"1 Anno": 252, "3 Anni": 756, "5 Anni": 1260, "Storico Massimo": 999999}
            bt_tf_label = st.selectbox("Timeframe operativo:", ["Giornaliero (Daily)", "Settimanale (Weekly)", "Mensile (Monthly)"], key="bt_tf_sel")
            bt_tf_attivo = {"Giornaliero (Daily)": "1d", "Settimanale (Weekly)": "1wk", "Mensile (Monthly)": "1mo"}[bt_tf_label]
    
        with b_col2:
            st.markdown("#### 💰 2. Filtri Flussi Volumetrici (Smart Money)")
            bt_min_rvol = st.slider(
                "🔥 RVOL Minimo Candela Marubozu (x Media 20g):",
                min_value=0.8, max_value=3.0, value=1.4, step=0.1,
                help="1.4x significa che la candela di breakout deve avere almeno il +40% di volumi rispetto alla media a 20 giorni.",
                key="bt_rvol_sl"
            )
            bt_min_cmf = st.slider(
                "💵 Chaikin Money Flow Minimo (CMF 20g):",
                min_value=-0.10, max_value=0.25, value=0.02, step=0.01,
                help="Valori > 0 indicano accumulazione istituzionale attiva.",
                key="bt_cmf_sl"
            )
            bt_marubozu_pct = st.slider(
                "🕯️ Corpo Minimo Candela Marubozu (%):",
                min_value=60, max_value=95, value=75, step=5,
                key="bt_maru_pct_sl"
            )
    
        with b_col3:
            st.markdown("#### 🎯 3. Swing, Momentum & Size")
            bt_swing_order = st.slider("Sensibilità Swing High (Candele dx/sx):", min_value=2, max_value=15, value=5, step=1, key="bt_swing_ord_sl")
            finestra_regressione = st.slider("Finestra Z-Score:", min_value=20, max_value=100, value=50, step=5, key="bt_win_sl")
            soglia_zscore = st.slider("Soglia Z-Score Impulso:", min_value=1.0, max_value=3.5, value=1.5, step=0.1, key="bt_z_sl")
            capitale_iniziale = st.number_input("Capitale ($):", min_value=100, value=10000, step=500, key="bt_cap_in")
            geo_rischio_pct = st.slider("Rischio per Trade (%):", min_value=0.2, max_value=5.0, value=1.0, step=0.1, key="bt_risk_pct_sel")
    
        chk_v1, chk_v2, chk_v3 = st.columns(3)
        with chk_v1:
            richiedi_sopra_poc = st.checkbox("📊 Richiedi Prezzo SOPRA POC Storico & POC ATH", value=True, key="bt_chk_poc")
        with chk_v2:
            richiedi_mom_cross = st.checkbox("🔄 Richiedi Z-Score sopra SMA 9 (Momentum attivo)", value=True, key="bt_chk_mom_cross")
        with chk_v3:
            mostra_vp_istogramma = st.checkbox("🏛️ Mostra Istogramma Volume Profile (Dall'ATH)", value=True, key="bt_chk_vp_hist")
    
        comun_fee = 1.99
        st.markdown("---")
        # ==========================================================================
        # TAB 04: BREAKOUT SWING HIGH (PARTE 2/7 - DOWNLOAD MAX, POC & INDICATORI)
        # ==========================================================================
        if st.button("🚀 Avvia Analisi Storica (MAX), POC ATH & Breakout Swing High", type="primary", use_container_width=True, key="bt_btn_start"):
            with st.spinner(f"Download storico completo (MAX), calcolo POC Storico/ATH e Swing High per {bt_ticker}..."):
                df_full = yf.download(tickers=bt_ticker, period="max", interval=bt_tf_attivo, auto_adjust=False, multi_level_index=False, progress=False)
    
            if df_full is not None and len(df_full) > max(finestra_regressione, bt_swing_order * 3):
                df_full.columns = [str(c).strip() for c in df_full.columns]
                df_full = df_full.dropna(subset=["Open", "High", "Low", "Close"]).copy()
    
                # 1. Calcolo POC Storico Assoluto & POC dall'ATH Assoluto sull'intero storico MAX
                high_full = df_full["High"].astype(float)
                d_ath_assoluto = high_full.idxmax()
                val_ath_assoluto = float(high_full.max())
    
                poc_storico_max, vah_storico_max, val_storico_max, _, _ = calc_vp(df_full, div=150)
    
                df_da_ath = df_full.loc[d_ath_assoluto:].copy()
                if len(df_da_ath) < 10:
                    df_da_ath = df_full.tail(15).copy()
                poc_ath_max, vah_ath_max, val_ath_max, vp_prices_ath, vp_vols_ath = calc_vp(df_da_ath, div=120)
    
                # Taglio alla finestra selezionata per la visualizzazione grafica e il backtest
                barre_vis = mappa_barre_vis[bt_periodo]
                if bt_tf_attivo == "1wk":
                    barre_vis = max(60, barre_vis // 5)
                elif bt_tf_attivo == "1mo":
                    barre_vis = max(24, barre_vis // 21)
    
                df_bt = df_full.tail(barre_vis).copy() if len(df_full) > barre_vis else df_full.copy()
    
                close_series = pd.Series(df_bt["Close"].values.flatten(), index=df_bt.index).astype(float)
                high_series = pd.Series(df_bt["High"].values.flatten(), index=df_bt.index).astype(float)
                low_series = pd.Series(df_bt["Low"].values.flatten(), index=df_bt.index).astype(float)
                open_series = pd.Series(df_bt["Open"].values.flatten(), index=df_bt.index).astype(float)
                vol_series = pd.Series(df_bt["Volume"].values.flatten(), index=df_bt.index).astype(float) if "Volume" in df_bt.columns else pd.Series(0.0, index=df_bt.index)
                n_punti = len(df_bt)
    
                df_bt["Rolling_ATH"] = high_series.cummax()
    
                # 2. Indicatori Volumetrici Istituzionali (RVOL, CMF 20, OBV)
                vol_sma20 = vol_series.rolling(20).mean().replace(0, np.nan)
                df_bt["RVOL"] = (vol_series / vol_sma20).fillna(1.0)
    
                hl_range = (high_series - low_series).replace(0, np.nan)
                mf_mult = ((close_series - low_series) - (high_series - close_series)) / hl_range
                mf_vol = mf_mult.fillna(0.0) * vol_series
                df_bt["CMF_20"] = (mf_vol.rolling(20).sum() / vol_series.rolling(20).sum().replace(0, np.nan)).fillna(0.0)
    
                obv_dir = np.sign(close_series.diff().fillna(0.0))
                df_bt["OBV"] = (obv_dir * vol_series).cumsum()
                df_bt["OBV_EMA20"] = df_bt["OBV"].ewm(span=20, adjust=False).mean()
    
                # 3. Calcolo Z-Score & SMA 9 (Cambio Momentum)
                n = finestra_regressione
                x = np.arange(n)
                sum_x, sum_x2 = x.sum(), (x**2).sum()
                denominatore = n * sum_x2 - (sum_x**2)
    
                sum_y = close_series.rolling(window=n).sum()
                sum_y2 = (close_series**2).rolling(window=n).sum()
                xy_conv = np.convolve(close_series.values, x[::-1], mode="valid")
                sum_xy = pd.Series(np.nan, index=close_series.index)
                sum_xy.iloc[n - 1:] = xy_conv
    
                m_series = (n * sum_xy - sum_x * sum_y) / denominatore
                q_series = (sum_x2 * sum_y - sum_x * sum_xy) / denominatore
                prezzi_teorici_series = m_series * n + q_series
    
                mean_x, var_x = sum_x / n, sum_x2 / n - ((sum_x / n)**2)
                mean_y, var_y = sum_y / n, sum_y2 / n - ((sum_y / n)**2)
                cov_xy = sum_xy / n - (mean_x * mean_y)
    
                var_residui = var_y - (2 * m_series * cov_xy) + (m_series**2 * var_x)
                std_residui_series = np.sqrt(np.clip(var_residui, 0.00001, None))
                df_bt["Z_Score"] = ((close_series - prezzi_teorici_series) / std_residui_series).fillna(0.0)
                df_bt["Z_Score_MA9"] = df_bt["Z_Score"].rolling(9).mean().fillna(0.0)
                df_bt["Momentum_Cross_Up"] = (df_bt["Z_Score"] > df_bt["Z_Score_MA9"]) & (df_bt["Z_Score"].shift(1) <= df_bt["Z_Score_MA9"].shift(1))
                # ==================================================================
                # TAB 04: BREAKOUT SWING HIGH (PARTE 3/7 - SWING HIGH & MARUBOZU)
                # ==================================================================
                ord_sw = int(bt_swing_order)
                sh_tuple = argrelextrema(high_series.values, np.greater_equal, order=ord_sw)
                sh_indices = np.asarray(sh_tuple).flatten()
                sh_clean = [int(idx) for k, idx in enumerate(sh_indices) if k == 0 or (int(idx) - int(sh_indices[k - 1])) >= ord_sw]
    
                segmenti_swing_high = []
                segnali_breakout_long = {}
                range_totale = high_series - low_series
                soglia_maru_dec = float(bt_marubozu_pct) / 100.0
    
                for idx_sh in sh_clean:
                    val_sh = float(high_series.iloc[idx_sh])
                    dt_start_sh = df_bt.index[idx_sh]
                    dt_end_sh = df_bt.index[-1]
                    rotto_istituzionale = False
                    dt_brk_up = None
                    info_brk_lbl = ""
    
                    for j in range(idx_sh + 1, n_punti):
                        if float(high_series.iloc[j]) > val_sh:
                            dt_end_sh = df_bt.index[j]
                            c_open = float(open_series.iloc[j])
                            c_close = float(close_series.iloc[j])
                            rng_c = float(range_totale.iloc[j])
                            body_c = c_close - c_open
                            pct_c = (body_c / rng_c) if rng_c > 0 else 0.0
    
                            rvol_j = float(df_bt["RVOL"].iloc[j])
                            cmf_j = float(df_bt["CMF_20"].iloc[j])
    
                            is_maru_bull = (c_close > val_sh) and (body_c > 0) and (pct_c >= soglia_maru_dec)
                            vol_ok = (rvol_j >= float(bt_min_rvol)) and (cmf_j >= float(bt_min_cmf))
                            poc_st_ok = (c_close >= poc_storico_max) if (richiedi_sopra_poc and poc_storico_max is not None) else True
                            poc_ath_ok = (c_close >= poc_ath_max) if (richiedi_sopra_poc and poc_ath_max is not None) else True
                            mom_ok = bool(df_bt["Z_Score"].iloc[j] > df_bt["Z_Score_MA9"].iloc[j]) if richiedi_mom_cross else True
    
                            if is_maru_bull and vol_ok and poc_st_ok and poc_ath_ok and mom_ok:
                                rotto_istituzionale = True
                                dt_brk_up = df_bt.index[j]
                                pct_corpo_brk = round(pct_c * 100.0, 1)
                                info_brk_lbl = f"🔥M {pct_corpo_brk}% | {rvol_j:.1f}x Vol"
                                finestra_sl = low_series.iloc[max(0, idx_sh):j + 1]
                                segnali_breakout_long[j] = {
                                    "tipo": "LONG",
                                    "livello": val_sh,
                                    "pct_maru": pct_corpo_brk,
                                    "rvol": round(rvol_j, 2),
                                    "cmf": round(cmf_j, 2),
                                    "stop_loss_base": float(finestra_sl.min())
                                }
                            break
    
                    segmenti_swing_high.append({
                        "x0": dt_start_sh,
                        "x1": dt_end_sh,
                        "y": val_sh,
                        "rotto": rotto_istituzionale,
                        "dt_brk": dt_brk_up,
                        "lbl": info_brk_lbl
                    })
    
                # Calcolo GEO-POC sui picchi di accelerazione Z-Score
                df_bt["Accelerazione_Geometrica"] = np.where(df_bt["Z_Score"] >= soglia_zscore, 1, 0)
                linee_poc_momentum = []
                stato_prec = 0
                ultimo_idx_inn = -999
                for i in range(finestra_regressione, n_punti):
                    st_att = df_bt["Accelerazione_Geometrica"].iloc[i]
                    if st_att == 1 and stato_prec == 0 and (i - ultimo_idx_inn) >= 15:
                        p_poc, _, _, _, _ = calc_vp(df_bt.iloc[i:min(n_punti, i + 35)], div=80)
                        if p_poc is not None:
                            linee_poc_momentum.append((df_bt.index[i], float(p_poc)))
                            ultimo_idx_inn = i
                    stato_prec = st_att
                # ==================================================================
                # TAB 04: BREAKOUT SWING HIGH (PARTE 4/7 - MOTORE BACKTEST)
                # ==================================================================
                capitale = float(capitale_iniziale)
                in_posizione = False
                trade_history = []
    
                for idx_c in range(finestra_regressione, n_punti):
                    data_corrente = df_bt.index[idx_c]
                    prezzo_apertura = float(df_bt["Open"].iloc[idx_c])
                    prezzo_high = float(df_bt["High"].iloc[idx_c])
                    prezzo_low = float(df_bt["Low"].iloc[idx_c])
                    ath_corrente = float(df_bt["Rolling_ATH"].iloc[idx_c])
    
                    if in_posizione:
                        if not trade_corrente["frazione_a_chiusa"]:
                            ha_toccato_poc_sup = False
                            target_parziale_effettivo = trade_corrente["tp_parziale"]
                            for _, val_poc in linee_poc_momentum:
                                if val_poc > trade_corrente["prezzo_ingresso"] and prezzo_high >= val_poc:
                                    target_parziale_effettivo = val_poc
                                    ha_toccato_poc_sup = True
                                    break
    
                            if prezzo_high >= trade_corrente["tp_parziale"] or ha_toccato_poc_sup:
                                pnl_a = (target_parziale_effettivo - trade_corrente["prezzo_ingresso"]) * trade_corrente["taglia_frazione"] - (comun_fee * 2)
                                capitale += pnl_a
                                trade_corrente["frazione_a_chiusa"] = True
                                trade_corrente["sl_b"] = trade_corrente["prezzo_ingresso"]
    
                                trade_history.append({
                                    "Data Ingresso": trade_corrente["data"], "Data Uscita": data_corrente.strftime("%d/%m/%Y"),
                                    "Tipo": "PARZIALE LONG (A)", "Marubozu": f"{trade_corrente['pct_maru']}%",
                                    "RVOL / CMF": f"{trade_corrente['rvol']}x / {trade_corrente['cmf']:+.2f}",
                                    "Prezzo Ingresso": round(trade_corrente["prezzo_ingresso"], 2),
                                    "Stop Loss": round(trade_corrente["sl_a"], 2), "Esito": "TP PARZIALE 1:4 / POC",
                                    "PnL ($)": round(pnl_a, 2), "Capitale ($)": round(capitale, 2)
                                })
    
                            elif prezzo_low <= trade_corrente["sl_a"]:
                                pnl_totale = (trade_corrente["sl_a"] - trade_corrente["prezzo_ingresso"]) * (trade_corrente["taglia_frazione"] * 2) - (comun_fee * 4)
                                capitale += pnl_totale
                                trade_history.append({
                                    "Data Ingresso": trade_corrente["data"], "Data Uscita": data_corrente.strftime("%d/%m/%Y"),
                                    "Tipo": "LONG COMPLETO", "Marubozu": f"{trade_corrente['pct_maru']}%",
                                    "RVOL / CMF": f"{trade_corrente['rvol']}x / {trade_corrente['cmf']:+.2f}",
                                    "Prezzo Ingresso": round(trade_corrente["prezzo_ingresso"], 2),
                                    "Stop Loss": round(trade_corrente["sl_a"], 2), "Esito": "STOP LOSS SWING LOW",
                                    "PnL ($)": round(pnl_totale, 2), "Capitale ($)": round(capitale, 2)
                                })
                                in_posizione = False
    
                        else:
                            if prezzo_high >= ath_corrente:
                                pnl_b = (ath_corrente - trade_corrente["prezzo_ingresso"]) * trade_corrente["taglia_frazione"] - (comun_fee * 2)
                                capitale += pnl_b
                                trade_history.append({
                                    "Data Ingresso": trade_corrente["data"], "Data Uscita": data_corrente.strftime("%d/%m/%Y"),
                                    "Tipo": "RUNNER LONG (B)", "Marubozu": f"{trade_corrente['pct_maru']}%",
                                    "RVOL / CMF": f"{trade_corrente['rvol']}x / {trade_corrente['cmf']:+.2f}",
                                    "Prezzo Ingresso": round(trade_corrente["prezzo_ingresso"], 2),
                                    "Stop Loss": round(trade_corrente["sl_b"], 2), "Esito": "TARGET ATH COMPLETATO",
                                    "PnL ($)": round(pnl_b, 2), "Capitale ($)": round(capitale, 2)
                                })
                                in_posizione = False
                            elif prezzo_low <= trade_corrente["sl_b"]:
                                pnl_b = (trade_corrente["sl_b"] - trade_corrente["prezzo_ingresso"]) * trade_corrente["taglia_frazione"] - (comun_fee * 2)
                                capitale += pnl_b
                                trade_history.append({
                                    "Data Ingresso": trade_corrente["data"], "Data Uscita": data_corrente.strftime("%d/%m/%Y"),
                                    "Tipo": "RUNNER LONG (B)", "Marubozu": f"{trade_corrente['pct_maru']}%",
                                    "RVOL / CMF": f"{trade_corrente['rvol']}x / {trade_corrente['cmf']:+.2f}",
                                    "Prezzo Ingresso": round(trade_corrente["prezzo_ingresso"], 2),
                                    "Stop Loss": round(trade_corrente["sl_b"], 2), "Esito": "CHIUSURA BREAK-EVEN",
                                    "PnL ($)": round(pnl_b, 2), "Capitale ($)": round(capitale, 2)
                                })
                                in_posizione = False
    
                    if not in_posizione and (idx_c - 1) in segnali_breakout_long:
                        dati_brk = segnali_breakout_long[idx_c - 1]
                        distanza_stop = prezzo_apertura - dati_brk["stop_loss_base"]
    
                        if distanza_stop > 0:
                            rischio_monetario = capitale * (geo_rischio_pct / 100)
                            taglia_totale = rischio_monetario / distanza_stop
    
                            if taglia_totale > 0:
                                trade_corrente = {
                                    "data": data_corrente.strftime("%d/%m/%Y"), "prezzo_ingresso": prezzo_apertura,
                                    "pct_maru": dati_brk["pct_maru"],
                                    "rvol": dati_brk["rvol"],
                                    "cmf": dati_brk["cmf"],
                                    "sl_a": dati_brk["stop_loss_base"], "sl_b": dati_brk["stop_loss_base"],
                                    "tp_parziale": prezzo_apertura + (4.0 * distanza_stop),
                                    "taglia_frazione": taglia_totale / 2.0, "frazione_a_chiusa": False
                                }
                                in_posizione = True
                # ==================================================================
                # TAB 04: BREAKOUT SWING HIGH (PARTE 5/7 - CRUSCOTTO KPI LIVE)
                # ==================================================================
                p_oggi = float(close_series.iloc[-1])
                rvol_oggi = float(df_bt["RVOL"].iloc[-1])
                cmf_oggi = float(df_bt["CMF_20"].iloc[-1])
                z_last = float(df_bt["Z_Score"].iloc[-1])
                ma9_last = float(df_bt["Z_Score_MA9"].iloc[-1])
    
                st.markdown(f"##### 💰 Radiografia Flussi & Nodi Volumetrici Assoluti (Storico Completo) — **{bt_ticker}** (ATH: `{val_ath_assoluto:.2f}$` il `{d_ath_assoluto.strftime('%d/%m/%Y')}`)")
                vk1, vk2, vk3, vk4 = st.columns(4)
                with vk1:
                    dist_st_pct = ((p_oggi - poc_storico_max) / poc_storico_max * 100.0) if poc_storico_max else 0.0
                    st.metric(
                        "🔴 POC Storico Assoluto (MAX)",
                        f"{poc_storico_max:.2f} $" if poc_storico_max else "N/D",
                        f"{dist_st_pct:+.2f}% ({'SOPRA Supporto 🟢' if dist_st_pct >= 0 else 'SOTTO Resistenza 🔴'})"
                    )
                with vk2:
                    dist_ath_poc_pct = ((p_oggi - poc_ath_max) / poc_ath_max * 100.0) if poc_ath_max else 0.0
                    st.metric(
                        "🔵 POC dall'ATH Assoluto",
                        f"{poc_ath_max:.2f} $" if poc_ath_max else "N/D",
                        f"{dist_ath_poc_pct:+.2f}% ({'SOPRA Base ATH 🟢' if dist_ath_poc_pct >= 0 else 'SOTTO Muro ATH 🔴'})"
                    )
                with vk3:
                    st.metric(
                        "💵 Chaikin Money Flow (20g)",
                        f"{cmf_oggi:+.2f}",
                        "🟢 Accumulo Istituzionale" if cmf_oggi > 0.05 else ("🔴 Distribuzione / Deflusso" if cmf_oggi < -0.05 else "⚪ Neutrale")
                    )
                with vk4:
                    st.metric(
                        "🔥 Volumi Relativi (RVOL)",
                        f"{rvol_oggi:.2f}x",
                        f"Z: {z_last:+.2f} vs SMA9: {ma9_last:+.2f}"
                    )
    
                hc_b1, hc_b2 = st.columns([2.6, 1.2])
                with hc_b1:
                    st.markdown(f"##### 📊 Mappa POC Storico/ATH, Swing High (Giallo), Marubozu (🔥M) & Volumi — **{bt_ticker}**")
                with hc_b2:
                    def _apri_bt_in_tv(sim_bt=bt_ticker):
                        st.session_state["tv_test_tk"] = sim_bt
                        st.session_state["menu_navigazione_moduli"] = "🧪 TradingView Pro"
                        st.session_state["jump_to_modulo"] = "🧪 TradingView Pro"
                    st.button(f"🧪 Apri {bt_ticker} su TradingView Pro", use_container_width=True, on_click=_apri_bt_in_tv)
                # ==================================================================
                # TAB 04: BREAKOUT SWING HIGH (PARTE 6/7 - GRAFICO PANNELLO PREZZO)
                # ==================================================================
                fig_bt = make_subplots(
                    rows=3, cols=1,
                    shared_xaxes=True,
                    vertical_spacing=0.05,
                    row_heights=[0.56, 0.20, 0.24],
                    subplot_titles=(
                        f"{bt_ticker} — Candele, POC Storico (Rosso), POC dall'ATH (Azzurro), Swing High & Marubozu",
                        "📊 Volumi & Accumulazione Istituzionale (Barre Dorate = RVOL ≥ Soglia)",
                        "🔄 Cambio Momentum: Z-Score (Azzurro) vs SMA 9 (Arancione)"
                    )
                )
    
                fig_bt.add_trace(grp.Candlestick(
                    x=df_bt.index, open=open_series, high=high_series,
                    low=low_series, close=close_series, name=bt_ticker
                ), row=1, col=1)
    
                if poc_storico_max is not None:
                    fig_bt.add_shape(type="line", x0=df_bt.index.min(), x1=df_bt.index[-1], y0=poc_storico_max, y1=poc_storico_max,
                                     line=dict(color="#ef4444", width=2.2), row=1, col=1)
                    fig_bt.add_annotation(x=df_bt.index[-1], y=poc_storico_max, text=f"🔴 POC Storico: {poc_storico_max:.2f}$",
                                          showarrow=False, xanchor="right", yshift=11, font=dict(color="#ef4444", size=10, weight="bold"),
                                          bgcolor="rgba(15,23,42,0.88)", row=1, col=1)
    
                if poc_ath_max is not None:
                    shift_ath_lbl = -14 if (poc_storico_max is not None and abs(poc_ath_max - poc_storico_max) < (high_series.max() - low_series.min()) * 0.04) else 11
                    fig_bt.add_shape(type="line", x0=df_bt.index.min(), x1=df_bt.index[-1], y0=poc_ath_max, y1=poc_ath_max,
                                     line=dict(color="#38bdf8", width=2.2, dash="dash"), row=1, col=1)
                    fig_bt.add_annotation(x=df_bt.index[-1], y=poc_ath_max, text=f"🔵 POC ATH ({d_ath_assoluto.strftime('%d/%m/%y')}): {poc_ath_max:.2f}$",
                                          showarrow=False, xanchor="right", yshift=shift_ath_lbl, font=dict(color="#38bdf8", size=10, weight="bold"),
                                          bgcolor="rgba(15,23,42,0.88)", row=1, col=1)
    
                if mostra_vp_istogramma and vp_vols_ath and max(vp_vols_ath) > 0:
                    m_v = max(vp_vols_ath)
                    d_i, d_f = df_bt.index.min(), df_bt.index[-1]
                    ext_days = max(1, (d_f - d_i).days)
                    step_k = max(1, len(vp_vols_ath) // 45)
                    p_min_vis, p_max_vis = float(low_series.min()) * 0.92, float(high_series.max()) * 1.08
                    for k_vp in range(0, len(vp_vols_ath), step_k):
                        y0_b = float(vp_prices_ath[k_vp])
                        if y0_b < p_min_vis or y0_b > p_max_vis:
                            continue
                        idx_end_vp = min(k_vp + step_k, len(vp_vols_ath) - 1)
                        w_days = int(max(1, (float(vp_vols_ath[k_vp]) / m_v) * (ext_days * 0.16)))
                        in_va = (val_ath_max <= y0_b <= vah_ath_max)
                        fig_bt.add_shape(
                            type="rect",
                            x0=d_i, x1=d_i + pd.Timedelta(days=w_days),
                            y0=y0_b, y1=float(vp_prices_ath[idx_end_vp]),
                            fillcolor="rgba(56, 189, 248, 0.20)" if in_va else "rgba(148, 163, 184, 0.08)",
                            line=dict(width=0), row=1, col=1
                        )
    
                maru_x, maru_y, maru_txt = [], [], []
                for idx_s, seg_h in enumerate(segmenti_swing_high):
                    fig_bt.add_trace(grp.Scatter(
                        x=[seg_h["x0"], seg_h["x1"]],
                        y=[seg_h["y"], seg_h["y"]],
                        mode="lines",
                        line=dict(color="#f59e0b", width=1.6, dash="dot"),
                        name="Swing High (Gradino)",
                        showlegend=(idx_s == 0),
                        hovertemplate=f"Swing High: <b>{seg_h['y']:.2f} $</b><extra></extra>"
                    ), row=1, col=1)
    
                    if seg_h["rotto"] and seg_h["dt_brk"] is not None:
                        maru_x.append(seg_h["dt_brk"])
                        maru_y.append(seg_h["y"])
                        maru_txt.append(seg_h["lbl"])
    
                if maru_x:
                    fig_bt.add_trace(grp.Scatter(
                        x=maru_x,
                        y=maru_y,
                        mode="markers+text",
                        marker=dict(color="#22c55e", size=11, symbol="triangle-up", line=dict(color="white", width=1)),
                        text=maru_txt,
                        textposition="top center",
                        textfont=dict(color="#22c55e", size=9, weight="bold"),
                        name="Breakout Marubozu + Volumi + POC"
                    ), row=1, col=1)
                # ==================================================================
                # TAB 04: BREAKOUT SWING HIGH (PARTE 7/7 - VOLUMI, Z-SCORE & LEDGER)
                # ==================================================================
                vol_cols = [
                    "#facc15" if (rv >= bt_min_rvol and c >= o) else ("#089981" if c >= o else "#f23645")
                    for c, o, rv in zip(close_series, open_series, df_bt["RVOL"])
                ]
                fig_bt.add_trace(grp.Bar(
                    x=df_bt.index, y=vol_series, marker_color=vol_cols, opacity=0.75,
                    name="Volume (Oro = Picco RVOL)", showlegend=False
                ), row=2, col=1)
                fig_bt.add_trace(grp.Scatter(
                    x=df_bt.index, y=vol_sma20, mode="lines",
                    line=dict(color="#38bdf8", width=1.3), name="Media Volumi 20g", showlegend=False
                ), row=2, col=1)
    
                fig_bt.add_trace(grp.Scatter(
                    x=df_bt.index, y=df_bt["Z_Score"], mode="lines",
                    name="Z-Score", line=dict(color="#38bdf8", width=1.6)
                ), row=3, col=1)
    
                fig_bt.add_trace(grp.Scatter(
                    x=df_bt.index, y=df_bt["Z_Score_MA9"], mode="lines",
                    name="SMA 9 (Signal Momentum)", line=dict(color="#f59e0b", width=1.6)
                ), row=3, col=1)
    
                df_cross_up = df_bt[df_bt["Momentum_Cross_Up"]]
                if not df_cross_up.empty:
                    fig_bt.add_trace(grp.Scatter(
                        x=df_cross_up.index, y=df_cross_up["Z_Score"], mode="markers",
                        marker=dict(color="#22c55e", size=7, symbol="circle"),
                        name="Cambio Momentum (Z > SMA 9)"
                    ), row=3, col=1)
    
                data_inizio_str = df_bt.index.min().strftime("%Y-%m-%d")
                data_fine_str = df_bt.index.max().strftime("%Y-%m-%d")
    
                fig_bt.add_shape(type="line", x0=data_inizio_str, x1=data_fine_str, y0=2, y1=2,
                                 line=dict(color="#22c55e", width=1.0, dash="dash"), row=3, col=1, yref="y3")
                fig_bt.add_shape(type="line", x0=data_inizio_str, x1=data_fine_str, y0=0, y1=0,
                                 line=dict(color="rgba(255,255,255,0.2)", width=1.0, dash="solid"), row=3, col=1, yref="y3")
                fig_bt.add_shape(type="line", x0=data_inizio_str, x1=data_fine_str, y0=-2, y1=-2,
                                 line=dict(color="#ef4444", width=1.0, dash="dash"), row=3, col=1, yref="y3")
    
                fig_bt.update_layout(
                    template="plotly_dark",
                    height=820,
                    margin=dict(l=20, r=20, t=30, b=15),
                    dragmode="pan",
                    showlegend=True,
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
                )
                fig_bt.update_yaxes(title_text=f"Prezzo {bt_ticker} ($)", fixedrange=False, row=1, col=1)
                fig_bt.update_yaxes(title_text="Volumi", fixedrange=False, row=2, col=1)
                fig_bt.update_yaxes(title_text="Z-Score & SMA 9", range=[-5.5, 5.5], fixedrange=False, row=3, col=1)
                fig_bt.update_xaxes(rangeslider_visible=False, fixedrange=False, row=1, col=1)
                fig_bt.update_xaxes(rangeslider_visible=False, fixedrange=False, row=2, col=1)
                fig_bt.update_xaxes(rangeslider_visible=False, fixedrange=False, row=3, col=1)
    
                applica_crosshair_tv(fig_bt, hovermode="x", sync_all_x=True)
                st.plotly_chart(fig_bt, use_container_width=True, key="bt_strat_chart_combined", config={"scrollZoom": True})
    
    
                stato_mom_live = "🟢 RIALZISTA (Z-Score sopra SMA 9)" if z_last > ma9_last else "🔴 DEBOLE / RIBASSISTA (Z-Score sotto SMA 9)"
                resistenze_attive = sorted([s["y"] for s in segmenti_swing_high if not s["rotto"]])
    
                lv_c1, lv_c2 = st.columns(2)
                with lv_c1:
                    st.info(f"🔄 **Momentum & Flussi Oggi:** {stato_mom_live} | CMF: `{cmf_oggi:+.2f}` | RVOL: `{rvol_oggi:.2f}x`")
                with lv_c2:
                    if resistenze_attive:
                        st.info(f"🟡 **Prossimi Swing High da Rompere con Marubozu + Volumi:** `{', '.join([f'{v:.2f}$' for v in resistenze_attive[:5]])}`")
                    else:
                        st.success("🟡 **Nessun livello Swing High sopra il prezzo:** Asset sui massimi assoluti del periodo!")
    
                st.subheader("📊 Performance Ledger: Breakout Marubozu + POC ATH + Volumi")
                if trade_history:
                    df_trades = pd.DataFrame(trade_history)
                    operazioni_vincenti = df_trades[df_trades["PnL ($)"] > 0]
                    win_rate = (len(operazioni_vincenti) / len(df_trades)) * 100
                    ritorno_percentuale = ((capitale - capitale_iniziale) / capitale_iniziale) * 100
    
                    c1, c2, c3 = st.columns(3)
                    with c1:
                        st.metric("Ritorno Totale Portafoglio", f"{round(ritorno_percentuale, 2)} %", f"Netto: $ {round(capitale - capitale_iniziale, 2)}")
                    with c2:
                        st.metric("Affidabilità (Win Rate)", f"{round(win_rate, 2)} %", f"{len(operazioni_vincenti)} su {len(df_trades)} Frazioni Chiuse")
                    with c3:
                        st.metric("Capitale Finale Bilancio", f"$ {round(capitale, 2)}", f"Iniziale: $ {capitale_iniziale}")
    
                    st.dataframe(df_trades, use_container_width=True, hide_index=True)
                else:
                    st.warning("⚠️ Nessun breakout ha superato contemporaneamente i filtri Marubozu + POC Storico/ATH + Volumi. Prova ad abbassare leggermente RVOL o CMF.")
            else:
                st.error("❌ Dati storici insufficienti per elaborare l'analisi su questo orizzonte temporale.")
    with tab_brk_scanner:
        st.markdown("##### 🌐 Scansiona interi listini a caccia di inversioni dal fondo (Doppio Minimo + Rottura Neckline Marubozu)")

        q_c1, q_c2, q_c3 = st.columns(3)
        with q_c1:
            q_macro = st.selectbox("1️⃣ Macro Mercato:", list(GERARCHIA_MERCATI.keys()), index=0, key="qfin_macro_sel")
        with q_c2:
            q_borse = list(GERARCHIA_MERCATI[q_macro].keys())
            q_borsa = st.selectbox("2️⃣ Borsa / Indice:", q_borse, index=0, key=f"qfin_borsa_{q_macro}")
        with q_c3:
            q_caps = GERARCHIA_MERCATI[q_macro][q_borsa]
            q_cap = st.selectbox("3️⃣ Capitalizzazione:", q_caps, index=0, key=f"qfin_cap_{q_macro}_{q_borsa}")

        qp1, qp2, qp3, qp4 = st.columns([1.0, 1.0, 1.0, 1.0])
        with qp1:
            q_corpo_min = st.slider("🕯️ Corpo Min Marubozu (%):", min_value=55, max_value=90, value=65, step=5, key="qfin_body_sl")
        with qp2:
            q_rvol_min = st.slider("🔥 RVOL Minimo (x Media 20g):", min_value=0.8, max_value=3.0, value=1.2, step=0.1, key="qfin_rvol_sl")
        with qp3:
            q_max_titoli = st.slider("Max Titoli da Scansionare:", min_value=25, max_value=500, value=150, step=25, key="qfin_max_sl")
        with qp4:
            q_capitale = st.number_input("Capitale Conto ($/€):", min_value=500, value=10000, step=500, key="qfin_cap_in")

        q_pan_str, q_pan_lbl = scarica_paniere_universale(q_macro, q_borsa, q_cap)
        q_custom_in = st.text_input(
            "Ticker specifici opzionali per test rapido (vuoto = scansiona tutto il paniere):",
            value="",
            placeholder="Es: QFIN, NVDA, PYPL, ENEL.MI, STLAM.MI",
            key="qfin_custom_tk"
        ).strip().upper()

        st.caption(f"📌 **{q_macro} — {q_borsa} ({q_cap})** | {q_pan_lbl}")

        if st.button("🚀 Scansiona Paniere per Inversioni Bottom + Marubozu", type="primary", use_container_width=True, key="btn_run_qfin_scanner"):
            lista_q_target = (
                [t.strip().upper() for t in q_custom_in.split(",") if t.strip()]
                if q_custom_in
                else [t.strip().upper() for t in q_pan_str.split(",") if t.strip()][:q_max_titoli]
            )

            if not lista_q_target:
                st.error("❌ Nessun ticker trovato nel paniere.")
                st.stop()

            risultati_qfin = []
            barra_q = st.progress(0.0, text="Scansione rotture Neckline con candela impulsiva...")

            for i in range(0, len(lista_q_target), 25):
                blocco = lista_q_target[i : i + 25]
                barra_q.progress(min(1.0, (i + len(blocco)) / len(lista_q_target)), text=f"Analisi batch {i + 1}–{min(i + len(blocco), len(lista_q_target))} di {len(lista_q_target)}...")
                try:
                    raw_q = yf.download(tickers=blocco, period="6mo", interval="1d", group_by="ticker", auto_adjust=False, threads=False, progress=False)
                except Exception:
                    continue

                for tk_q in blocco:
                    try:
                        df_q = raw_q[tk_q].dropna(subset=["Open", "High", "Low", "Close"]) if isinstance(raw_q.columns, pd.MultiIndex) else raw_q.dropna()
                        res_q = rileva_inversione_doppio_minimo(df_q, lookback=90, soglia_corpo_pct=float(q_corpo_min))

                        if res_q.get("valido", False) and res_q["rvol"] >= float(q_rvol_min):
                            rischio_usd = float(q_capitale) * 0.01
                            dist_sl = max(0.01, res_q["prezzo_attuale"] - res_q["stop_loss"])
                            taglia_pz = round(rischio_usd / dist_sl, 2)

                            risultati_qfin.append({
                                "Ticker": tk_q,
                                "Descrizione": _ottieni_descrizione_ticker(tk_q),
                                "Prezzo Chiusura": res_q["prezzo_attuale"],
                                "Neckline Rotta": res_q["neckline"],
                                "Stop Loss (Minimo)": res_q["stop_loss"],
                                "Target Resistenza": res_q["target_resistenza"],
                                "R:R Potenziale": f"1 : {res_q['rr']}",
                                "Marubozu %": f"{res_q['corpo_candela_pct']}%",
                                "RVOL": f"{res_q['rvol']}x",
                                "Taglia (1% Rischio)": taglia_pz
                            })
                    except Exception:
                        continue

            barra_q.empty()
            st.session_state["qfin_scanner_cache"] = pd.DataFrame(risultati_qfin) if risultati_qfin else pd.DataFrame()
            st.session_state["qfin_scanner_lbl"] = f"{q_macro} — {q_borsa}"

        # Visualizzazione persistente della tabella e azioni dirette
        if "qfin_scanner_cache" in st.session_state:
            df_q_view = st.session_state["qfin_scanner_cache"].copy()
            if not df_q_view.empty:
                df_q_view = df_q_view.sort_values(by="RVOL", ascending=False).reset_index(drop=True)
                st.success(f"✅ Trovati **{len(df_q_view)} setup di inversione** su **{st.session_state.get('qfin_scanner_lbl', '')}**!")
                st.caption("💡 Seleziona una riga per aprire il grafico su **TradingView Pro** oppure precompilare il ticket **FinecoX**.")

                ev_q = st.dataframe(
                    df_q_view,
                    use_container_width=True,
                    hide_index=True,
                    on_select="rerun",
                    selection_mode="single-row",
                    key="qfin_tabella_interattiva"
                )

                sel_q = ev_q.get("selection", {}).get("rows", []) if isinstance(ev_q, dict) else getattr(ev_q.selection, "rows", [])
                idx_q_sel = sel_q[0] if (len(sel_q) > 0 and sel_q[0] < len(df_q_view)) else 0
                riga_q = df_q_view.iloc[idx_q_sel]
                tk_sel_q = str(riga_q["Ticker"])

                act_q1, act_q2, act_q3 = st.columns(3)
                with act_q1:
                    def _jump_qfin_tv(s_tk=tk_sel_q):
                        st.session_state["tv_test_tk"] = s_tk
                        st.session_state["jump_to_modulo"] = "🧪 TradingView Pro"
                    st.button(f"🧪 Apri {tk_sel_q} su TradingView Pro", type="primary", use_container_width=True, on_click=_jump_qfin_tv, key="btn_qfin_tv")

                with act_q2:
                    st.button(
                        f"🇮🇹 Precompila FinecoX ({tk_sel_q})",
                        use_container_width=True,
                        key="btn_qfin_oms",
                        on_click=lambda r=riga_q: invia_a_oms_finecox(
                            r["Ticker"], r["Prezzo Chiusura"], r["Stop Loss (Minimo)"], r["Target Resistenza"], r["Taglia (1% Rischio)"], "BUY (Long)"
                        )
                    )

                with act_q3:
                    if st.button("📲 Invia Segnali su Telegram", use_container_width=True, key="btn_qfin_tg"):
                        righe_tg_q = [f"🚀 <b>SCANNER INVERSIONI BOTTOM + MARUBOZU ({st.session_state.get('qfin_scanner_lbl', '')})</b>\n"]
                        for _, r_tg in df_q_view.head(8).iterrows():
                            tk_c = str(r_tg["Ticker"]).replace(".MI", "").replace("-USD", "")
                            righe_tg_q.append(
                                f"• <b>#{tk_c}</b> — Close: <code>{r_tg['Prezzo Chiusura']}</code> (Neckline: <code>{r_tg['Neckline Rotta']}</code>)\n"
                                f"   ▪️ SL: <code>{r_tg['Stop Loss (Minimo)']}</code> | TP: <code>{r_tg['Target Resistenza']}</code> ({r_tg['R:R Potenziale']}) | Marubozu: {r_tg['Marubozu %']} | RVOL: {r_tg['RVOL']}"
                            )
                        if invia_messaggio_telegram_sbloccato(T_ID, "\n".join(righe_tg_q)):
                            st.success("✅ Setup inviati su Telegram!")
                        else:
                            st.error("❌ Invio fallito: verifica TELEGRAM_TOKEN.")
            else:
                st.info("Nessun titolo del paniere ha rotto oggi una Neckline con candela Marubozu. Prova ad abbassare leggermente il corpo minimo (es. 60%) o RVOL (es. 1.0x).")
# ==============================================================================
# MODULO: STRATEGIA SMC — CHoCH + BOS + FIBONACCI OTE (2 SEZIONI SEPARATE)
# ==============================================================================
if scelta_modulo == "📐 Strategia CHoCH + BOS + Fibonacci":

    st.subheader("📐 Strategia Smart Money: CHoCH + BOS + Fibonacci (Zona OTE 0.618–0.786)")

    with st.expander("📖 Guida Dettagliata: Cosa Analizza Questo Studio, Logica Operativa & Lettura Risultati", expanded=True):
        st.markdown("""
        ### 🎯 Cosa analizza questo modulo e a cosa serve?
        Questo laboratorio automatizza una strategia di inversione istituzionale (*Smart Money Concepts*) progettata per **non rincorrere i breakout**, ma entrare a sconto sul primo ritracciamento strutturale dopo un cambio di trend:

        1. **📉 1. Trend Ribassista & BOS (*Break of Structure* — Linee Blu Tratteggiate):**
           * **Cosa analizza:** Identifica una sequenza di massimi e minimi decrescenti in cui il prezzo rompe al ribasso i precedenti supporti (`BOS`), confermando la spinta dei venditori e tracciando la **trendline ribassista** sui massimi.
        2. **🔄 2. CHoCH (*Change of Character* — Linea Verde):**
           * **Cosa analizza:** Dopo aver toccato il minimo assoluto (`1`), l'algoritmo verifica se il prezzo riesce a chiudere sopra l'ultimo massimo decrescente (`CHoCH`). Questo evento certifica che i venditori hanno perso il controllo e che la struttura sta girando al rialzo.
        3. **🎯 3. Ritracciamento Fibonacci & Zona OTE (`0.618 – 0.786` — Area Gialla):**
           * **Cosa analizza:** Traccia i livelli di Fibonacci dal minimo assoluto (`1`) al nuovo massimo del CHoCH (`0`). Anziché comprare sui massimi, attende che il prezzo ritracci nella **Optimal Trade Entry (`0.618 – 0.786`)** — spesso in confluenza con il retest della trendline rotta — per posizionare l'**Entry Long** con **Stop Loss stretto sotto il minimo `1`**.
        4. **🏆 4. Target Strutturali (`TP1`, `TP2`, `TP3`) & Backtest Rolling:**
           * **Cosa analizza:** Proietta i 3 obiettivi di profitto sui precedenti massimi decrescenti della discesa, calcolando il **Rapporto Rischio/Rendimento (`R:R`)** su `TP2` e simulando nello storico quante volte il retest del livello `0.618` ha raggiunto il target prima dello stop.

        ---

        ### 🚦 Come interpretare gli Stati nella Tabella Scanner
        * **🎯 `IN ZONA ENTRY OTE (0.618–0.786)`:** Il titolo ha già confermato il `CHoCH` ed è **attualmente nella fascia ideale di ingresso** (pronto da valutare su TradingView Pro o FinecoX).
        * **⏳ `ATTESA RITRACCIO FIB (Sopra 0.618)`:** Il cambio di struttura (`CHoCH`) è avvenuto, ma il prezzo è ancora troppo alto: imposta un alert sul livello `0.618`.
        * **🚀 `IMPULSO SOPRA CHoCH (0.0)`:** Il titolo ha superato anche il massimo `0` senza ritracciare profondamente (forza elevata).
        """)

    tab_smc_singolo, tab_smc_scanner = st.tabs([
        "🔍 1. Analisi Singolo Ticker & Backtest",
        "🌐 2. Scanner Multi-Paniere & TradingView"
    ])
    # ==========================================================================
    # SEZIONE 1: ANALISI SINGOLO TICKER & BACKTEST
    # ==========================================================================
    with tab_smc_singolo:
        smc_c1, smc_c2, smc_c3, smc_c4 = st.columns([1.2, 1.1, 1.0, 1.0])
        with smc_c1:
            smc_ticker = st.text_input("Ticker da Analizzare:", value="NVDA", key="smc_tk_in").strip().upper()
        with smc_c2:
            smc_tf_lbl = st.selectbox("Timeframe:", ["Giornaliero (1D)", "Settimanale (1W)"], index=0, key="smc_tf_sel")
            smc_tf = "1d" if "1D" in smc_tf_lbl else "1wk"
        with smc_c3:
            smc_swing = st.slider("Sensibilità Swing (Candele):", min_value=3, max_value=12, value=5, step=1, key="smc_sw_sl")
        with smc_c4:
            smc_cap = st.number_input("Capitale ($/€):", min_value=500, value=10000, step=500, key="smc_cap_in")

        if st.button("📐 Analizza Struttura CHoCH + BOS + Fibonacci & Esegui Backtest", type="primary", use_container_width=True, key="btn_run_smc_single") or st.session_state.pop("auto_run_smc_single", False):
            with st.spinner(f"Analisi struttura CHoCH, BOS e ritracciamenti Fibonacci per {smc_ticker}..."):
                df_smc = yf.download(tickers=smc_ticker, period="3y", interval=smc_tf, auto_adjust=False, multi_level_index=False, progress=False)

            if df_smc is None or df_smc.empty or len(df_smc) < 60:
                st.error("❌ Dati storici insufficienti per questo ticker.")
            else:
                df_smc.columns = [str(c).strip() for c in df_smc.columns]
                df_smc = df_smc.dropna(subset=["Open", "High", "Low", "Close"]).copy()
                smc_res = rileva_choch_bos_fib(df_smc, swing_order=smc_swing, lookback=180)

                df_plot_smc = df_smc.tail(180).copy()
                fig_smc = grp.Figure()
                fig_smc.add_trace(grp.Candlestick(
                    x=df_plot_smc.index, open=df_plot_smc["Open"].astype(float),
                    high=df_plot_smc["High"].astype(float), low=df_plot_smc["Low"].astype(float),
                    close=df_plot_smc["Close"].astype(float), name=smc_ticker
                ))

                if smc_res.get("valido", False):
                    st.success(f"**Stato Struttura ({smc_ticker}):** {smc_res['stato']} — Rapporto Rischio/Rendimento su TP2: **1 : {smc_res['rr_tp2']}**")

                    k1, k2, k3, k4, k5 = st.columns(5)
                    with k1:
                        st.metric("🎯 Entry Long (Fib 0.618)", f"{smc_res['entry_ote']:.2f}", f"Attuale: {smc_res['prezzo_attuale']:.2f}")
                    with k2:
                        st.metric("🛑 Stop Loss (Sotto 1.0)", f"{smc_res['sl_ote']:.2f}", f"{((smc_res['sl_ote'] - smc_res['entry_ote'])/smc_res['entry_ote'])*100:.1f}%")
                    with k3:
                        st.metric("🥇 Target TP1", f"{smc_res['tp1']:.2f}", f"+{((smc_res['tp1'] - smc_res['entry_ote'])/smc_res['entry_ote'])*100:.1f}%")
                    with k4:
                        st.metric("🥈 Target TP2", f"{smc_res['tp2']:.2f}", f"+{((smc_res['tp2'] - smc_res['entry_ote'])/smc_res['entry_ote'])*100:.1f}%")
                    with k5:
                        st.metric("🥉 Target TP3", f"{smc_res['tp3']:.2f}", f"+{((smc_res['tp3'] - smc_res['entry_ote'])/smc_res['entry_ote'])*100:.1f}%")

                    fig_smc.add_trace(grp.Scatter(x=smc_res["tl_x"], y=smc_res["tl_y"], mode="lines", name="Trendline Ribassista", line=dict(color="#ffffff", width=2.0)))
                    fig_smc.add_shape(type="line", x0=smc_res["choch_x0"], x1=smc_res["choch_x1"], y0=smc_res["choch_y"], y1=smc_res["choch_y"], line=dict(color="#22c55e", width=2.5))
                    fig_smc.add_annotation(x=smc_res["choch_x1"], y=smc_res["choch_y"], text="CHoCH", showarrow=False, yshift=12, font=dict(color="#22c55e", size=11, weight="bold"), bgcolor="rgba(15,23,42,0.9)")

                    for b_it in smc_res["bos_list"]:
                        fig_smc.add_shape(type="line", x0=b_it["x0"], x1=b_it["x1"], y0=b_it["y"], y1=b_it["y"], line=dict(color="#3b82f6", width=1.8, dash="dot"))
                        fig_smc.add_annotation(x=b_it["x1"], y=b_it["y"], text="BOS", showarrow=False, yshift=-11, font=dict(color="#60a5fa", size=10, weight="bold"))

                    f_map = smc_res["fib_levels"]
                    d_f_end = df_plot_smc.index[-1]
                    fig_smc.add_shape(type="rect", x0=smc_res["fib_x0"], x1=d_f_end, y0=f_map["0.786"], y1=f_map["0.618"], fillcolor="rgba(250, 204, 21, 0.24)", line=dict(width=0))

                    for lvl_k, col_f in [("0.0", "#94a3b8"), ("0.236", "#ef4444"), ("0.382", "#f59e0b"), ("0.5", "#22c55e"), ("0.618", "#facc15"), ("0.786", "#38bdf8"), ("1.0", "#94a3b8")]:
                        fig_smc.add_shape(type="line", x0=smc_res["fib_x0"], x1=d_f_end, y0=f_map[lvl_k], y1=f_map[lvl_k], line=dict(color=col_f, width=1.3, dash="solid" if lvl_k in ("0.0", "1.0", "0.618") else "dot"))
                        lbl_fib = f"ENTRY LONG ({lvl_k}): {f_map[lvl_k]:.2f}" if lvl_k == "0.618" else f"Fib {lvl_k}: {f_map[lvl_k]:.2f}"
                        fig_smc.add_annotation(x=d_f_end, y=f_map[lvl_k], text=lbl_fib, showarrow=False, xanchor="right", yshift=8, font=dict(color=col_f, size=9, weight="bold" if lvl_k == "0.618" else "normal"))

                    for tp_n, tp_val, tp_col in [("TP1", smc_res["tp1"], "#38bdf8"), ("TP2", smc_res["tp2"], "#22c55e"), ("TP3", smc_res["tp3"], "#a855f7")]:
                        fig_smc.add_shape(type="line", x0=df_plot_smc.index[0], x1=d_f_end, y0=tp_val, y1=tp_val, line=dict(color=tp_col, width=1.8, dash="dash"))
                        fig_smc.add_annotation(x=df_plot_smc.index[0], y=tp_val, text=f"{tp_n}: {tp_val:.2f}", showarrow=False, xanchor="left", yshift=9, font=dict(color=tp_col, size=10, weight="bold"), bgcolor="rgba(15,23,42,0.85)")

                    fig_smc.update_layout(template="plotly_dark", height=580, margin=dict(l=20, r=20, t=25, b=20), xaxis_rangeslider_visible=False, dragmode="pan", showlegend=False)
                    applica_crosshair_tv(fig_smc, hovermode="x", sync_all_x=False)
                    st.plotly_chart(fig_smc, use_container_width=True, key=f"chart_smc_{smc_ticker}", config={"scrollZoom": True})

                    act_s1, act_s2 = st.columns(2)
                    with act_s1:
                        def _go_tv_single(s_tk=smc_ticker):
                            st.session_state["tv_test_tk"] = s_tk
                            st.session_state["tv_choch_smc_chk"] = True
                            st.session_state["menu_navigazione_moduli"] = "🧪 TradingView Pro"
                            st.session_state["jump_to_modulo"] = "🧪 TradingView Pro"
                        st.button(f"🧪 Apri {smc_ticker} su TradingView Pro", use_container_width=True, key=f"btn_smc_tv_{smc_ticker}", on_click=_go_tv_single)
                    with act_s2:
                        rischio_smc = float(smc_cap) * 0.01
                        qty_smc = round(rischio_smc / max(0.01, smc_res["entry_ote"] - smc_res["sl_ote"]), 2)
                        st.button(
                            f"🇮🇹 Precompila Ticket FinecoX ({smc_ticker})",
                            type="primary",
                            use_container_width=True,
                            key=f"btn_smc_oms_{smc_ticker}",
                            on_click=lambda: invia_a_oms_finecox(smc_ticker, smc_res["entry_ote"], smc_res["sl_ote"], smc_res["tp2"], qty_smc, "BUY (Long)")
                        )
                else:
                    st.warning(f"⚠️ Nessun pattern **CHoCH + BOS + Fibonacci** valido rilevato negli ultimi 180 periodi su `{smc_ticker}`.")
                    fig_smc.update_layout(template="plotly_dark", height=450, xaxis_rangeslider_visible=False)
                    st.plotly_chart(fig_smc, use_container_width=True, key=f"chart_smc_empty_{smc_ticker}")
                # Backtest Storico Rolling della Strategia (CHoCH + Retest 0.618 -> TP2 / SL)
                st.markdown("##### 📊 Backtest Storico Rolling (Ingressi su Retest Fib 0.618 post-CHoCH)")
                trades_smc = []
                i_bt = 90
                while i_bt < len(df_smc) - 20:
                    res_w = rileva_choch_bos_fib(df_smc.iloc[:i_bt], swing_order=smc_swing, lookback=120)
                    if res_w.get("valido", False) and res_w["prezzo_attuale"] > res_w["entry_ote"]:
                        ent_p, sl_p, tp_p = res_w["entry_ote"], res_w["sl_ote"], res_w["tp2"]
                        for k_f in range(i_bt, min(len(df_smc), i_bt + 40)):
                            if float(df_smc["Low"].iloc[k_f]) <= ent_p:
                                esito_t, ret_t = "⏳ Aperto", 0.0
                                for k_ex in range(k_f + 1, min(len(df_smc), k_f + 60)):
                                    if float(df_smc["Low"].iloc[k_ex]) <= sl_p:
                                        esito_t, ret_t = "🛑 Stop Loss", ((sl_p - ent_p) / ent_p) * 100.0
                                        i_bt = k_ex + 5
                                        break
                                    if float(df_smc["High"].iloc[k_ex]) >= tp_p:
                                        esito_t, ret_t = "🎯 Target TP2", ((tp_p - ent_p) / ent_p) * 100.0
                                        i_bt = k_ex + 5
                                        break
                                if esito_t != "⏳ Aperto":
                                    trades_smc.append({
                                        "Data Trigger": df_smc.index[k_f].strftime("%Y-%m-%d"),
                                        "Entry (0.618)": round(ent_p, 2),
                                        "Stop Loss": round(sl_p, 2),
                                        "Target TP2": round(tp_p, 2),
                                        "Esito": esito_t,
                                        "Rendimento %": round(ret_t, 2)
                                    })
                                break
                    i_bt += 5

                if trades_smc:
                    df_bt_smc = pd.DataFrame(trades_smc)
                    wr_smc = (df_bt_smc["Rendimento %"] > 0).mean() * 100.0
                    st.info(f"📈 **Risultati Backtest ({len(df_bt_smc)} setup completati):** Win Rate: **{wr_smc:.1f}%** | Rendimento Medio per Trade: **{df_bt_smc['Rendimento %'].mean():+.2f}%**")

                    def _stile_ret_smc(val):
                        try:
                            v = float(val)
                            if v > 0:
                                return "color: #22c55e; background-color: rgba(34, 197, 94, 0.16); font-weight: 700;"
                            elif v < 0:
                                return "color: #ef4444; background-color: rgba(239, 68, 68, 0.16); font-weight: 700;"
                        except Exception:
                            pass
                        return ""

                    styler_smc = df_bt_smc.style
                    if hasattr(styler_smc, "map"):
                        styler_smc = styler_smc.map(_stile_ret_smc, subset=["Rendimento %"])
                    else:
                        styler_smc = styler_smc.applymap(_stile_ret_smc, subset=["Rendimento %"])

                    st.dataframe(styler_smc.format({"Entry (0.618)": "{:.2f}", "Stop Loss": "{:.2f}", "Target TP2": "{:.2f}", "Rendimento %": "{:+.2f}%"}), use_container_width=True, hide_index=True)
                else:
                    st.caption("Nessun retest completo 0.618 → TP2/SL registrato nello storico selezionato.")
    # ==========================================================================
    # SEZIONE 2: SCANNER MULTI-PANIERE INDIPENDENTE & APERTURA IN TRADINGVIEW PRO
    # ==========================================================================
    with tab_smc_scanner:
        st.markdown("##### 🌐 Scansiona un intero listino per isolare i titoli in Zona OTE (0.618–0.786)")

        sc_m1, sc_m2, sc_m3 = st.columns(3)
        with sc_m1:
            smc_macro = st.selectbox("1️⃣ Macro Mercato:", list(GERARCHIA_MERCATI.keys()), key="smc_mac_sel")
        with sc_m2:
            smc_borsa = st.selectbox("2️⃣ Borsa / Indice:", list(GERARCHIA_MERCATI[smc_macro].keys()), key=f"smc_bor_{smc_macro}")
        with sc_m3:
            smc_cap_f = st.selectbox("3️⃣ Categoria:", GERARCHIA_MERCATI[smc_macro][smc_borsa], key=f"smc_cap_{smc_macro}_{smc_borsa}")

        sc_p1, sc_p2, sc_p3 = st.columns([1.2, 1.0, 1.3])
        with sc_p1:
            smc_scan_tf_lbl = st.selectbox("Timeframe Scansione:", ["Giornaliero (1D)", "Settimanale (1W)"], index=0, key="smc_scan_tf_sel")
            smc_scan_tf = "1d" if "1D" in smc_scan_tf_lbl else "1wk"
        with sc_p2:
            smc_scan_sw = st.slider("Sensibilità Swing:", min_value=3, max_value=12, value=5, step=1, key="smc_scan_sw_sl")
        with sc_p3:
            st.markdown("<div style='padding-top: 28px;'></div>", unsafe_allow_html=True)
            solo_zona_ote = st.checkbox("🎯 Mostra solo titoli già IN ZONA ENTRY OTE", value=False, key="smc_chk_solo_ote")

        smc_pan_str, smc_pan_lbl = scarica_paniere_universale(smc_macro, smc_borsa, smc_cap_f)
        st.caption(f"📌 **{smc_macro} — {smc_borsa}** | {smc_pan_lbl}")

        if st.button("🔍 Scansiona Paniere per Setup CHoCH + Fib OTE", type="primary", use_container_width=True, key="btn_smc_scan"):
            lista_smc = [t.strip().upper() for t in smc_pan_str.split(",") if t.strip()][:80]
            righe_smc_scan = []
            with st.spinner(f"Ricerca pattern CHoCH + BOS + Fibonacci su {len(lista_smc)} titoli..."):
                raw_smc_b = yf.download(tickers=lista_smc, period="2y", interval=smc_scan_tf, group_by="ticker", auto_adjust=False, threads=False, progress=False)
                for tk_s in lista_smc:
                    try:
                        df_s = raw_smc_b[tk_s].dropna(subset=["Open", "High", "Low", "Close"]) if isinstance(raw_smc_b.columns, pd.MultiIndex) else raw_smc_b.dropna()
                        res_s = rileva_choch_bos_fib(df_s, swing_order=smc_scan_sw, lookback=180)
                        if res_s.get("valido", False) and "INVALIDATO" not in res_s["stato"]:
                            righe_smc_scan.append({
                                "Ticker": tk_s,
                                "Descrizione": _ottieni_descrizione_ticker(tk_s),
                                "Stato Setup": res_s["stato"],
                                "Prezzo Attuale": round(res_s["prezzo_attuale"], 2),
                                "Entry OTE (0.618)": round(res_s["entry_ote"], 2),
                                "Stop Loss (1.0)": round(res_s["sl_ote"], 2),
                                "TP1": round(res_s["tp1"], 2),
                                "TP2": round(res_s["tp2"], 2),
                                "R:R (su TP2)": f"1 : {res_s['rr_tp2']}"
                            })
                    except Exception:
                        continue
            st.session_state["smc_scan_cache_df"] = pd.DataFrame(righe_smc_scan) if righe_smc_scan else pd.DataFrame()
            st.session_state["smc_scan_cache_lbl"] = f"{smc_macro} — {smc_borsa} ({smc_scan_tf_lbl})"

        if "smc_scan_cache_df" in st.session_state:
            df_smc_view = st.session_state["smc_scan_cache_df"].copy()
            if not df_smc_view.empty:
                if solo_zona_ote:
                    df_smc_view = df_smc_view[df_smc_view["Stato Setup"].str.contains("IN ZONA ENTRY OTE", na=False)].reset_index(drop=True)

                st.success(f"✅ Trovati **{len(df_smc_view)} titoli** ({st.session_state.get('smc_scan_cache_lbl', '')}). Clicca su una riga per aprirlo su **TradingView Pro**!")
                ev_smc_tab = st.dataframe(
                    df_smc_view,
                    use_container_width=True,
                    hide_index=True,
                    on_select="rerun",
                    selection_mode="single-row",
                    key="tabella_smc_interattiva"
                )

                sel_smc = ev_smc_tab.get("selection", {}).get("rows", []) if isinstance(ev_smc_tab, dict) else getattr(ev_smc_tab.selection, "rows", [])
                if len(sel_smc) > 0 and sel_smc[0] < len(df_smc_view):
                    tk_sel_smc = str(df_smc_view.iloc[sel_smc[0]]["Ticker"])
                    st.markdown(f"**🎯 Titolo selezionato:** `{tk_sel_smc}`")
                    b_sc1, b_sc2 = st.columns(2)
                    with b_sc1:
                        def _apri_smc_in_tv(sim_t=tk_sel_smc):
                            st.session_state["tv_test_tk"] = sim_t
                            st.session_state["tv_choch_smc_chk"] = True
                            st.session_state["menu_navigazione_moduli"] = "🧪 TradingView Pro"
                            st.session_state["jump_to_modulo"] = "🧪 TradingView Pro"
                        st.button(f"🧪 Apri {tk_sel_smc} su TradingView Pro (con CHoCH + Fib)", type="primary", use_container_width=True, on_click=_apri_smc_in_tv, key="btn_jump_smc_tv")
                    with b_sc2:
                        def _carica_smc_singolo(sim_t=tk_sel_smc):
                            st.session_state["smc_tk_in"] = sim_t
                            st.session_state["auto_run_smc_single"] = True
                        st.button(f"📐 Carica {tk_sel_smc} nella Scheda 1 (Analisi & Backtest)", use_container_width=True, on_click=_carica_smc_singolo, key="btn_jump_smc_single")

                if st.button("📲 Invia Setup CHoCH + Fib OTE su Telegram", use_container_width=True, key="btn_smc_send_tg"):
                    df_ote_tg = df_smc_view.head(10)
                    righe_tg = [f"📐 <b>SETUP SMC: CHoCH + BOS + FIB ({st.session_state.get('smc_scan_cache_lbl', '')})</b>\n"]
                    for _, r_t in df_ote_tg.iterrows():
                        righe_tg.append(
                            f"• <b>#{str(r_t['Ticker']).replace('.MI','').replace('-USD','')}</b> ({r_t['Stato Setup']})\n"
                            f"   ▪️ Entry 0.618: <code>{r_t['Entry OTE (0.618)']}</code> | SL: <code>{r_t['Stop Loss (1.0)']}</code> | TP2: <code>{r_t['TP2']}</code> ({r_t['R:R (su TP2)']})"
                        )
                    if invia_messaggio_telegram_sbloccato(T_ID, "\n".join(righe_tg)):
                        st.success(f"✅ Inviati {len(df_ote_tg)} setup su Telegram!")
                    else:
                        st.error("❌ Invio fallito: verifica TELEGRAM_TOKEN.")
            else:
                st.info("Nessun setup CHoCH + BOS + Fibonacci attivo trovato in questo paniere.")

# ==============================================================================
# TAB 05: RADAR RIMBALZI POC STORICO (±2%), BENCHMARK DD & AUDIT AI (PARTE 1/5)
# ==============================================================================
if scelta_modulo == "🎯 Radar POC & Audit AI":

    st.subheader("🎯 Radar Rimbalzi POC Storico (±2%), Benchmark Drawdown & Audit AI")

    with st.expander("📖 Guida Operativa & Architettura Decisionale: Come Funziona e Quando Entrare", expanded=False):
        st.markdown("""
        ### 🎯 Obiettivo del Modulo
        Questo laboratorio automatizza la ricerca di **rimbalzi istituzionali ad alta probabilità (*Mean-Reversion*)**, filtrando i falsi segnali e le *Value Trap* attraverso una selezione a **3 stadi**:

        #### 1️⃣ Fase 1 — Screening Volumetrico & Benchmark (La Tabella)
        * **Test del POC Storico (±2%):** Scansiona l'intero paniere e isola solo i titoli il cui prezzo attuale rientra nella fascia **±2%** attorno al *Point of Control* storico assoluto (oppure analizza direttamente i **ticker specifici** che inserisci manualmente).
        * **Confronto con il Drawdown Medio dell'Indice:** Rapporta il calo attuale del titolo dall'All-Time High (`DD ATH %`) al **Drawdown Medio Storico del suo Indice di riferimento** (`^GSPC`, `FTSEMIB.MI`, `^STOXX50E`, `BTC-USD`).
        * **Alert Automatici:** I titoli in area ±2% vengono salvati nel registro cloud (`alerts_geometrici_v2.json`) e notificati su **Telegram**.

        #### 2️⃣ Fase 2 — Memoria Storica del Drawdown (La Scheda Titolo)
        * Cliccando su una riga della tabella, l'algoritmo ricerca in tutto lo storico passato del titolo gli episodi in cui ha toccato una **profondità di drawdown simile a quella attuale (±3.5%)**, misurando quante volte è risalito a 30/60 giorni, la posizione del POC all'epoca, la candela di rottura e lo Z-Score.

        #### 3️⃣ Fase 3 — Verdetto Decisionale di Ingresso (Audit AI a 6 Filtri)
        Il semaforo finale assegna uno **Score (0–100)** verificando 6 condizioni:
        1. **🛡️ Calendario Earnings (Anti-Gap):** Blocca l'ingresso se la trimestrale dista meno di **12 giorni**.
        2. **⚡ Volatilità 30g & Poisson:** Verifica che le vendite forzate siano in esaurimento (volatilità in calo dai picchi).
        3. **🧭 Esponente di Hurst (126g):** Premia i titoli in regime *Mean-Reverting* ($H \\le 0.50$).
        4. **🌀 Z-Score (50) & RSI (14):** Conferma che il titolo sia statisticamente scarico.
        5. **🤖 Probabilità AI (Random Forest):** Stima la probabilità storica che il rimbalzo raggiunga il Take Profit (`3.0x ATR`) prima dello Stop Loss (`1.5x ATR`).
        6. **🔥 Rottura Strutturale (10g) + Marubozu / Bullish Engulfing:** Il segnale di acquisto scatta **solo** se il prezzo chiude sopra il massimo delle ultime **10 sedute** con una **Marubozu** (corpo ≥ 70%) o un **Bullish Engulfing**.
        """)

    c_col1, c_col2, c_col3 = st.columns(3)
    with c_col1:
        conf_macro = st.selectbox("1️⃣ Macro Mercato:", list(GERARCHIA_MERCATI.keys()), key="conf_macro")
    with c_col2:
        conf_borse = list(GERARCHIA_MERCATI[conf_macro].keys())
        conf_borsa = st.selectbox("2️⃣ Borsa / Indice:", conf_borse, key=f"conf_borsa_{conf_macro}")
    with c_col3:
        conf_caps = GERARCHIA_MERCATI[conf_macro][conf_borsa]
        conf_cap = st.selectbox("3️⃣ Capitalizzazione:", conf_caps, key=f"conf_cap_{conf_macro}_{conf_borsa}")

    if "Italia" in conf_macro:
        ticker_indice_rif = "FTSEMIB.MI"
    elif "Europa" in conf_macro:
        ticker_indice_rif = "^STOXX50E"
    elif "Crypto" in conf_macro:
        ticker_indice_rif = "BTC-USD"
    else:
        ticker_indice_rif = "^GSPC"

    f_c1, f_c2, f_c3 = st.columns([1.2, 1.2, 1.1])
    with f_c1:
        tolleranza_poc = st.slider("📏 Area tolleranza POC Storico (±%):", 0.5, 5.0, 2.0, 0.5, key="conf_dist_poc")
    with f_c2:
        solo_dd_oltre_indice = st.checkbox("📉 Solo titoli con DD ATH ≥ DD Medio Indice", value=False, key="chk_dd_oltre_idx")
    with f_c3:
        auto_alert_telegram = st.checkbox("📲 Salva Alert & Invia Telegram", value=True, key="chk_auto_alert_poc")

    conf_tickers_str, conf_fonte = scarica_paniere_universale(conf_macro, conf_borsa, conf_cap)
    st.caption(f"📌 **{conf_macro} — {conf_borsa}** | Benchmark: `{ticker_indice_rif}` | {conf_fonte}")

    conf_custom_tickers = st.text_input(
        "🔍 Analizza uno o più Ticker specifici (lascia vuoto per scansionare tutto il paniere):",
        value="",
        placeholder="Es: NVDA, AAPL, ENEL.MI, BTC-USD (analizza direttamente questi titoli anche fuori fascia ±2%)",
        key="conf_custom_tk_input"
    ).strip().upper()

     # ==========================================================================
    # TAB 05: SCANSIONE, TICKER SPECIFICI, ALERT TELEGRAM & KPI (PARTE 2/5)
    # ==========================================================================
    btn_label_conf = f"🎯 Analizza Ticker Specifici ({conf_custom_tickers})" if conf_custom_tickers else "🎯 Scansiona POC Storico (±2%) & Confronta DD Indice"

    if st.button(btn_label_conf, type="primary", use_container_width=True):
        if conf_custom_tickers:
            lista_conf = [t.strip().upper() for t in conf_custom_tickers.split(",") if t.strip()]
            is_ricerca_mirata = True
        else:
            lista_conf = [t.strip().upper() for t in conf_tickers_str.split(",") if t.strip()]
            is_ricerca_mirata = False

        with st.spinner(f"Calcolo POC Storico e Drawdown Medio dell'indice {ticker_indice_rif}..."):
            dd_medio_indice = 0.0
            dd_attuale_indice = 0.0
            try:
                df_idx = yf.download(tickers=ticker_indice_rif, period="max", interval="1d", auto_adjust=False, multi_level_index=False, progress=False)
                if df_idx is not None and not df_idx.empty:
                    df_idx.columns = [str(c).strip() for c in df_idx.columns]
                    c_idx = df_idx["Close"].astype(float).dropna()
                    peak_idx = c_idx.cummax()
                    dd_series_idx = ((c_idx - peak_idx) / peak_idx) * 100.0
                    dd_medio_indice = round(float(dd_series_idx.mean()), 2)
                    dd_attuale_indice = round(float(dd_series_idx.iloc[-1]), 2)
            except Exception:
                pass

            st.session_state["conf_idx_stats"] = {
                "ticker": ticker_indice_rif,
                "dd_medio": dd_medio_indice,
                "dd_attuale": dd_attuale_indice,
                "mirata": is_ricerca_mirata
            }

            df_poc_c = scansiona_poc_paniere(lista_conf, timeframe="1d", giorni_recenti=90)

            if not df_poc_c.empty:
                df_poc_c["Indice Rif."] = ticker_indice_rif
                df_poc_c["DD Medio Indice %"] = dd_medio_indice
                df_poc_c["Diff vs DD Medio Indice %"] = (df_poc_c["DD ATH %"] - dd_medio_indice).round(2)

                if is_ricerca_mirata:
                    # Se hai inserito ticker specifici, li mostra tutti senza escluderli per distanza POC
                    df_in_area = df_poc_c.copy()
                else:
                    cond_area = df_poc_c["Dist. Storico %"].abs() <= float(tolleranza_poc)
                    if solo_dd_oltre_indice:
                        cond_dd_idx = df_poc_c["DD ATH %"] <= dd_medio_indice
                        df_in_area = df_poc_c[cond_area & cond_dd_idx].copy()
                    else:
                        df_in_area = df_poc_c[cond_area].copy()

                df_in_area["_abs_d"] = df_in_area["Dist. Storico %"].abs()
                df_in_area = df_in_area.sort_values(by="_abs_d", ascending=True).drop(columns=["_abs_d"]).reset_index(drop=True)
                st.session_state["df_confluenza_cache"] = df_in_area

                # Arma alert automatici solo per i titoli effettivamente nella fascia +- tolleranza_poc
                df_per_alert = df_in_area[df_in_area["Dist. Storico %"].abs() <= float(tolleranza_poc)]
                if not df_per_alert.empty and auto_alert_telegram:
                    db_alerts, _, _ = gestisci_alert_cloud(azione="leggi")
                    oggi_str = pd.Timestamp.now().strftime("%Y-%m-%d")
                    nuovi_items_radar = {}
                    righe_tg = []

                    for _, row_a in df_per_alert.iterrows():
                        tk_a = str(row_a["Ticker"])
                        poc_val = float(row_a["POC Storico"])
                        prz_val = float(row_a["Prezzo"])
                        dist_val = float(row_a["Dist. Storico %"])
                        dd_az_val = float(row_a["DD ATH %"])
                        diff_idx_val = float(row_a["Diff vs DD Medio Indice %"])

                        k_id = f"{tk_a}_1d_poc_storico_{oggi_str}"
                        if k_id not in db_alerts:
                            nuovi_items_radar[k_id] = {
                                "Ticker": tk_a,
                                "Timeframe_Label": "Giornaliero (1D)",
                                "Timeframe": "1d",
                                "Tipo_Geometria": "horizontal",
                                "x0": oggi_str,
                                "x1": oggi_str,
                                "y0": poc_val,
                                "y1": poc_val,
                                "Regola": f"Test POC Storico {poc_val} (±{tolleranza_poc}%) | DD ATH: {dd_az_val:.1f}%",
                                "Soglia_Corpo_Pct": 0.0,
                                "Stato": "ATTIVO"
                            }
                            righe_tg.append(
                                f"• <b>{tk_a}</b>: Prz <code>{prz_val}</code> | POC <code>{poc_val}</code> ({dist_val:+.2f}%) | "
                                f"DD ATH: <code>{dd_az_val:.1f}%</code> (vs Indice: <code>{diff_idx_val:+.1f}%</code>)"
                            )

                    if nuovi_items_radar:
                        gestisci_alert_cloud(
                            azione="aggiungi",
                            nuovi_items=nuovi_items_radar,
                            msg_commit=f"Alert POC Storico {oggi_str}"
                        )
                        msg_tg = (
                            f"🎯 <b>ALERT RADAR POC STORICO (±{tolleranza_poc}%)</b>\n"
                            f"Indice: {ticker_indice_rif} (DD Medio: {dd_medio_indice:.2f}% | Attuale: {dd_attuale_indice:.2f}%)\n\n"
                            + "\n".join(righe_tg)
                        )
                        invia_messaggio_telegram_sbloccato(T_ID, msg_tg)
                        st.toast(f"🔔 {len(nuovi_items_radar)} nuovi alert salvati e inviati su Telegram!", icon="✅")
            else:
                st.session_state["df_confluenza_cache"] = pd.DataFrame()

    if "conf_idx_stats" in st.session_state:
        idx_st = st.session_state["conf_idx_stats"]
        df_res_conf = st.session_state.get("df_confluenza_cache", pd.DataFrame())

        k1, k2, k3 = st.columns(3)
        with k1:
            st.metric(f"📉 DD Medio Storico ({idx_st['ticker']})", f"{idx_st['dd_medio']:.2f}%", "Media storica dai massimi")
        with k2:
            st.metric(f"📍 DD Attuale Indice ({idx_st['ticker']})", f"{idx_st['dd_attuale']:.2f}%", f"{idx_st['dd_attuale'] - idx_st['dd_medio']:+.2f}% rispetto alla media")
        with k3:
            if not df_res_conf.empty:
                dd_med_titoli = float(df_res_conf["DD ATH %"].mean())
                st.metric("🎯 DD ATH Medio Titoli Analizzati", f"{dd_med_titoli:.2f}%", f"{dd_med_titoli - idx_st['dd_medio']:+.2f}% vs DD Medio Indice")
            else:
                st.metric("🎯 Titoli Rilevati", "0", "Nessun titolo nel range")

        # ======================================================================
        # TAB 05: TABELLA INTERATTIVA & METRICHE TITOLO SELEZIONATO (PARTE 3A)
        # ======================================================================
        if not df_res_conf.empty:
            st.success(f"✅ Trovati **{len(df_res_conf)} titoli** in area ±{tolleranza_poc}% dal POC Storico! Clicca su una riga per aprire l'analisi completa.")
            cols_mostra = [
                "Ticker", "Prezzo", "POC Storico", "Dist. Storico %",
                "DD ATH %", "DD Medio Indice %", "Diff vs DD Medio Indice %", "Regime 3-POC"
            ]
            ev_conf = st.dataframe(
                df_res_conf[cols_mostra],
                use_container_width=True,
                hide_index=True,
                on_select="rerun",
                selection_mode="single-row",
                key="tab_confluenza_interattiva"
            )
            sel_c = ev_conf.get("selection", {}).get("rows", []) if isinstance(ev_conf, dict) else getattr(ev_conf.selection, "rows", [])
            idx_sel_c = sel_c[0] if (len(sel_c) > 0 and sel_c[0] < len(df_res_conf)) else 0

            riga_c = df_res_conf.iloc[idx_sel_c]
            tk_conf_sel = str(riga_c["Ticker"])
            nome_esteso_sel = _ottieni_descrizione_ticker(tk_conf_sel)
            dec_c = 4 if "-USD" in tk_conf_sel or "=X" in tk_conf_sel else 2

            st.markdown("---")
            hc_c1, hc_c2, hc_c3 = st.columns([2.2, 1.1, 1.1])
            with hc_c1:
                st.markdown(f"#### 📊 Scheda Operativa: **{tk_conf_sel}** — *{nome_esteso_sel}*")
            with hc_c2:
                def _apri_conf_tv(s_tk=tk_conf_sel):
                    st.session_state["tv_test_tk"] = s_tk
                    st.session_state["menu_navigazione_moduli"] = "🧪 TradingView Pro"
                    st.session_state["jump_to_modulo"] = "🧪 TradingView Pro"
                st.button("🧪 Apri su TradingView Pro", type="primary", use_container_width=True, on_click=_apri_conf_tv)
            with hc_c3:
                if st.button("🗑️ Disarma Alert Titolo", use_container_width=True, key=f"del_al_{tk_conf_sel}"):
                    FILE_GEO = "alerts_geometrici_v2.json"
                    if os.path.exists(FILE_GEO):
                        try:
                            with open(FILE_GEO, "r") as f_r:
                                db_tmp = json.load(f_r)
                            chiavi_da_rimuovere = [k for k, v in db_tmp.items() if isinstance(v, dict) and v.get("Ticker") == tk_conf_sel and "poc_storico" in k]
                            for k_rem in chiavi_da_rimuovere:
                                del db_tmp[k_rem]
                            with open(FILE_GEO, "w") as f_w:
                                json.dump(db_tmp, f_w, indent=4)

                            gh_token = os.getenv("GITHUB_TOKEN")
                            gh_repo = os.getenv("GITHUB_REPO")
                            if gh_token and gh_repo:
                                url_api = f"https://api.github.com/repos/{gh_repo}/contents/{FILE_GEO}"
                                hdr_gh = {"Authorization": f"token {gh_token}", "Accept": "application/vnd.github.v3+json"}
                                r_get = requests.get(url_api, headers=hdr_gh, timeout=10)
                                sha_gh = r_get.json().get("sha") if r_get.status_code == 200 else None
                                b64_gh = base64.b64encode(json.dumps(db_tmp, indent=4).encode("utf-8")).decode("utf-8")
                                pay_gh = {"message": f"Rimosso alert POC {tk_conf_sel}", "content": b64_gh}
                                if sha_gh:
                                    pay_gh["sha"] = sha_gh
                                requests.put(url_api, headers=hdr_gh, json=pay_gh, timeout=10)

                            st.toast(f"Alert POC Storico rimosso per {tk_conf_sel}", icon="🗑️")
                        except Exception:
                            pass
                    
            with st.spinner(f"Caricamento storico completo, Volume Profile e Audit AI per {tk_conf_sel}..."):
                df_det = yf.download(tickers=tk_conf_sel, period="max", interval="1d", auto_adjust=False, multi_level_index=False, progress=False)

            if df_det is not None and len(df_det) > 30:
                df_det.columns = [str(c).strip() for c in df_det.columns]
                c_det = df_det["Close"].astype(float)
                h_det = df_det["High"].astype(float)
                l_det = df_det["Low"].astype(float)

                p_now_c = float(c_det.iloc[-1])
                ath_val_c = float(h_det.max())
                ath_dt_c = pd.to_datetime(h_det.idxmax()).strftime("%d/%m/%Y")
                dd_ath_c = ((p_now_c - ath_val_c) / ath_val_c) * 100.0 if ath_val_c > 0 else 0.0

                poc_st_c, vah_st_c, val_st_c, vp_prices_c, vp_vols_c = calc_vp(df_det, div=140)
                df_det["EMA200"] = c_det.ewm(span=200, min_periods=20, adjust=False).mean()
                tr_c = pd.concat([h_det - l_det, (h_det - c_det.shift(1)).abs(), (l_det - c_det.shift(1)).abs()], axis=1).max(axis=1)
                atr_c = float(tr_c.rolling(14).mean().bfill().iloc[-1])

                sl_op_c = p_now_c - (1.5 * atr_c)
                tp_op_c = p_now_c + (3.0 * atr_c)
                dist_poc_c = ((p_now_c - poc_st_c) / poc_st_c) * 100.0 if poc_st_c else 0.0
                res_strutturale_c = float(h_det.iloc[-11:-1].max())

                m1, m2, m3, m4 = st.columns(4)
                with m1:
                    st.metric("Prezzo Attuale", f"{p_now_c:.{dec_c}f}", f"ATH: {ath_val_c:.{dec_c}f} ({ath_dt_c})", delta_color="off")
                with m2:
                    st.metric("🔴 POC Storico (VAH / VAL)", f"{poc_st_c:.{dec_c}f}", f"Dist: {dist_poc_c:+.2f}% | VA: {val_st_c:.2f}–{vah_st_c:.2f}")
                with m3:
                    st.metric("📉 Drawdown dall'ATH", f"{dd_ath_c:.2f}%", f"vs DD Medio {idx_st['ticker']}: {dd_ath_c - idx_st['dd_medio']:+.2f}%")
                with m4:
                    st.metric("🎯 Livelli Operativi (ATR 1:2)", f"TP: {tp_op_c:.{dec_c}f}", f"SL: {sl_op_c:.{dec_c}f} | Trigger: >{res_strutturale_c:.{dec_c}f}", delta_color="off")
                # ==============================================================
                # TAB 05: GRAFICO PLOTLY INTERATTIVO (PARTE 3B)
                # ==============================================================
                df_plot_c = df_det.tail(756).copy()
                c_plot = df_plot_c["Close"].astype(float)
                peak_plot = c_det.cummax().reindex(df_plot_c.index)
                dd_plot = ((c_plot - peak_plot) / peak_plot) * 100.0

                fig_conf = make_subplots(
                    rows=2, cols=1,
                    shared_xaxes=True,
                    vertical_spacing=0.06,
                    row_heights=[0.68, 0.32],
                    subplot_titles=(
                        f"{tk_conf_sel} — Candele, POC Storico ({poc_st_c:.{dec_c}f}), Resistenza Trigger ({res_strutturale_c:.{dec_c}f}) & Livelli SL/TP",
                        f"Curva Drawdown % dall'ATH vs Drawdown Medio {idx_st['ticker']} ({idx_st['dd_medio']:.2f}%)"
                    )
                )

                fig_conf.add_trace(grp.Candlestick(
                    x=df_plot_c.index, open=df_plot_c["Open"].astype(float),
                    high=df_plot_c["High"].astype(float), low=df_plot_c["Low"].astype(float),
                    close=c_plot, name=tk_conf_sel
                ), row=1, col=1)

                fig_conf.add_trace(grp.Scatter(
                    x=df_plot_c.index, y=df_plot_c["EMA200"], mode="lines",
                    name="EMA 200", line=dict(color="#f59e0b", width=1.5)
                ), row=1, col=1)

                if vp_vols_c and max(vp_vols_c) > 0:
                    m_v = max(vp_vols_c)
                    d_i_c, d_f_c = df_plot_c.index.min(), df_plot_c.index.max()
                    ext_days_c = max(1, (d_f_c - d_i_c).days)
                    step_k = max(1, len(vp_vols_c) // 50)
                    p_min_vis, p_max_vis = float(df_plot_c["Low"].min()) * 0.90, float(df_plot_c["High"].max()) * 1.10
                    for k_vp in range(0, len(vp_vols_c), step_k):
                        y0_b = float(vp_prices_c[k_vp])
                        if y0_b < p_min_vis or y0_b > p_max_vis:
                            continue
                        idx_e = min(k_vp + step_k, len(vp_vols_c) - 1)
                        w_days = int(max(1, (float(vp_vols_c[k_vp]) / m_v) * (ext_days_c * 0.18)))
                        in_va = (val_st_c <= y0_b <= vah_st_c)
                        fig_conf.add_shape(
                            type="rect", x0=d_i_c, x1=d_i_c + pd.Timedelta(days=w_days),
                            y0=y0_b, y1=float(vp_prices_c[idx_e]),
                            fillcolor="rgba(56, 189, 248, 0.22)" if in_va else "rgba(148, 163, 184, 0.08)",
                            line=dict(width=0), row=1, col=1
                        )

                fig_conf.add_shape(type="rect", x0=df_plot_c.index.min(), x1=df_plot_c.index[-1], y0=poc_st_c * (1.0 - float(tolleranza_poc) / 100.0), y1=poc_st_c * (1.0 + float(tolleranza_poc) / 100.0), fillcolor="rgba(239, 68, 68, 0.14)", line=dict(width=0), row=1, col=1)
                fig_conf.add_shape(type="line", x0=df_plot_c.index.min(), x1=df_plot_c.index[-1], y0=poc_st_c, y1=poc_st_c, line=dict(color="#ef4444", width=2.4), row=1, col=1)
                fig_conf.add_annotation(x=df_plot_c.index[-1], y=poc_st_c, text=f"🔴 POC Storico: {poc_st_c:.{dec_c}f}", showarrow=False, xanchor="right", yshift=11, font=dict(color="#ef4444", size=10, weight="bold"), bgcolor="rgba(15,23,42,0.88)", row=1, col=1)

                d_box_start = df_plot_c.index[-min(15, len(df_plot_c))]
                fig_conf.add_shape(type="line", x0=d_box_start, x1=df_plot_c.index[-1], y0=res_strutturale_c, y1=res_strutturale_c, line=dict(color="#38bdf8", width=1.8, dash="dot"), row=1, col=1)
                fig_conf.add_shape(type="line", x0=d_box_start, x1=df_plot_c.index[-1], y0=tp_op_c, y1=tp_op_c, line=dict(color="#22c55e", width=1.8, dash="dash"), row=1, col=1)
                fig_conf.add_shape(type="line", x0=d_box_start, x1=df_plot_c.index[-1], y0=sl_op_c, y1=sl_op_c, line=dict(color="#f59e0b", width=1.8, dash="dash"), row=1, col=1)

                fig_conf.add_trace(grp.Scatter(x=df_plot_c.index, y=dd_plot, mode="lines", name="Drawdown Titolo %", line=dict(color="#38bdf8", width=1.8), fill="tozeroy", fillcolor="rgba(56, 189, 248, 0.18)"), row=2, col=1)
                fig_conf.add_hline(y=idx_st["dd_medio"], line_dash="dash", line_color="#ef4444", annotation_text=f"DD Medio {idx_st['ticker']}: {idx_st['dd_medio']:.2f}%", row=2, col=1)

                fig_conf.update_layout(template="plotly_dark", height=660, margin=dict(l=20, r=20, t=30, b=20), xaxis_rangeslider_visible=False, dragmode="pan", showlegend=False)
                applica_crosshair_tv(fig_conf, hovermode="x", sync_all_x=True)
                st.plotly_chart(fig_conf, use_container_width=True, key=f"conf_detail_chart_{tk_conf_sel}", config={"scrollZoom": True})

                # ==============================================================
                # TAB 05: CALCOLO AUDIT AI A 6 FILTRI (PARTE 4A)
                # ==============================================================
                st.markdown("---")
                st.markdown(f"#### 🚦 Verdetto Decisionale di Ingresso — **{tk_conf_sel}** (6 Filtri Istituzionali)")

                with st.spinner(f"Esecuzione audit multi-fattore (Earnings, Hurst, Poisson, Volatilità, AI, Pattern) su {tk_conf_sel}..."):
                    # 1. Controllo Prossimi Earnings (Anti-Gap)
                    gg_earn_c = 999
                    earn_msg_c = "⚪ N/A (Non Azione)"
                    if not any(x in tk_conf_sel for x in ["-USD", "=F", "=X", "^"]):
                        try:
                            ed_c = yf.Ticker(tk_conf_sel).get_earnings_dates(limit=6)
                            if ed_c is not None and not ed_c.empty:
                                ed_idx_c = pd.to_datetime(ed_c.index).tz_localize(None)
                                oggi_c = pd.Timestamp.now().tz_localize(None)
                                fut_c = ed_idx_c[ed_idx_c >= oggi_c]
                                if len(fut_c) > 0:
                                    gg_earn_c = int((fut_c.min() - oggi_c).days)
                                    earn_msg_c = f"🚨 TRA {gg_earn_c}g ({fut_c.min().strftime('%d/%m')})" if gg_earn_c <= 12 else f"✅ Tra {gg_earn_c}g ({fut_c.min().strftime('%d/%m')})"
                                else:
                                    earn_msg_c = "⚪ Data non pubblicata"
                        except Exception:
                            earn_msg_c = "⚪ Calendario N/D"

                    # 2. Esponente di Hurst (126g)
                    lp_c = np.log(c_det.tail(126).values)
                    lgs_c = range(10, 40)
                    tau_c = [max(1e-8, float(np.std(lp_c[lg:] - lp_c[:-lg]))) for lg in lgs_c]
                    hurst_c = float(np.clip(np.polyfit(np.log(list(lgs_c)), np.log(tau_c), 1)[0] * 2.0, 0.05, 0.95))

                    # 3. Volatilità Rolling 30g & Cluster di Poisson
                    lr_c = np.log(c_det / c_det.shift(1)).dropna()
                    vol30_c = lr_c.rolling(30).std() * np.sqrt(252) * 100.0
                    vol_now_c = float(vol30_c.iloc[-1])
                    vol_calo_c = float(vol30_c.diff(7).iloc[-1]) < 0

                    sog_crash_c = float(lr_c.mean()) - 2.0 * float(lr_c.std())
                    isc_c = (lr_c <= sog_crash_c).astype(int)
                    lam_c = float(isc_c.mean()) * 20
                    kc_recent_c = int(isc_c.rolling(20).sum().tail(10).max())
                    pval_pois_c = float(1.0 - stats.poisson.cdf(kc_recent_c - 1, mu=max(1e-6, lam_c))) if kc_recent_c > 0 else 1.0

                    # 4. Z-Score (50) & RSI (14)
                    ma50_c = c_det.rolling(50).mean()
                    sd50_c = c_det.rolling(50).std().replace(0, 1e-6)
                    z_series_c = (c_det - ma50_c) / sd50_c
                    z_now_c = float(z_series_c.iloc[-1])

                    dc_c = c_det.diff()
                    rsi_series_c = 100.0 - (100.0 / (1.0 + dc_c.where(dc_c > 0, 0).rolling(14).mean() / (-dc_c.where(dc_c < 0, 0)).rolling(14).mean().replace(0, 1e-5)))
                    rsi_now_c = float(rsi_series_c.iloc[-1])

                    # 5. Trigger Strutturale (Rottura Max 10g + Marubozu o Bullish Engulfing)
                    o_last_c = float(df_det["Open"].astype(float).iloc[-1])
                    h_last_c = float(h_det.iloc[-1])
                    l_last_c = float(l_det.iloc[-1])
                    o_prev_c = float(df_det["Open"].astype(float).iloc[-2])
                    p_prev_c = float(c_det.iloc[-2])

                    rottura_struttura_c = p_now_c > res_strutturale_c
                    rng_last_c = max(1e-6, h_last_c - l_last_c)
                    body_last_c = p_now_c - o_last_c
                    pct_body_c = (body_last_c / rng_last_c) * 100.0
                    is_marubozu_c = (body_last_c > 0) and (pct_body_c >= 70.0)
                    is_engulfing_c = (p_prev_c < o_prev_c) and (p_now_c > o_last_c) and (o_last_c <= p_prev_c * 1.002) and (p_now_c >= o_prev_c)

                    pattern_candela_ok = is_marubozu_c or is_engulfing_c
                    trigger_acquisto_valido = rottura_struttura_c and pattern_candela_ok

                    if is_marubozu_c:
                        nome_pattern_c = f"🔥 Marubozu Bull ({pct_body_c:.0f}%)"
                    elif is_engulfing_c:
                        nome_pattern_c = "🕯️ Bullish Engulfing"
                    else:
                        nome_pattern_c = f"⚪ Candela Standard ({max(0.0, pct_body_c):.0f}% corpo)"

                    # 6. Probabilità AI (Random Forest su rimbalzi storici)
                    prob_ai_c = 50.0
                    try:
                        from sklearn.ensemble import RandomForestClassifier
                        sma200_s_c = c_det.rolling(200).mean()
                        dist_sma_c = ((c_det - sma200_s_c) / sma200_s_c) * 100.0
                        atr_s_c = tr_c.rolling(14).mean()
                        sig_ai_c = ((z_series_c <= -1.2) & (z_series_c.shift(1) > -1.2)).astype(int).to_numpy()
                        ca, ha, la, atra = c_det.to_numpy(), h_det.to_numpy(), l_det.to_numpy(), atr_s_c.to_numpy()
                        da, za, ra, va = dist_sma_c.to_numpy(), z_series_c.to_numpy(), rsi_series_c.to_numpy(), vol30_c.reindex(c_det.index).bfill().to_numpy()

                        X_r, y_r = [], []
                        for idx_i in range(205, len(ca) - 20):
                            if sig_ai_c[idx_i] == 1 and atra[idx_i] > 0 and not np.isnan(da[idx_i]):
                                ep_i = ca[idx_i]
                                sl_i = ep_i - 1.5 * atra[idx_i]
                                tp_i = ep_i + 3.0 * atra[idx_i]
                                lbl_i = 0
                                for stp in range(1, 21):
                                    if la[idx_i + stp] <= sl_i:
                                        lbl_i = 0
                                        break
                                    if ha[idx_i + stp] >= tp_i:
                                        lbl_i = 1
                                        break
                                X_r.append([da[idx_i], za[idx_i], ra[idx_i], va[idx_i]])
                                y_r.append(lbl_i)
                        if len(X_r) >= 20 and len(set(y_r)) == 2:
                            clf_c = RandomForestClassifier(n_estimators=120, max_depth=3, random_state=42, class_weight="balanced")
                            clf_c.fit(np.array(X_r), np.array(y_r))
                            prob_ai_c = round(float(clf_c.predict_proba(np.array([[da[-1], za[-1], ra[-1], va[-1]]]))[0, 1]) * 100.0, 1)
                    except Exception:
                        prob_ai_c = 50.0
                # ==============================================================
                # TAB 05: SCORE DECISIONALE & SEMAFORO FINALE (PARTE 4B)
                # ==============================================================
                score_dec = 0
                righe_check = []

                if gg_earn_c > 12:
                    score_dec += 15
                    esito_e = "✅ PASSATO (Nessun gap imminente)"
                else:
                    score_dec -= 25
                    esito_e = "❌ BLOCCO (Trimestrale troppo vicina)"
                righe_check.append({"Criterio Decisionale": "1. Calendario Earnings (Anti-Gap)", "Valore Rilevato": earn_msg_c, "Esito": esito_e})

                if vol_calo_c and pval_pois_c < 0.10:
                    score_dec += 20
                    esito_v = "✅ OTTIMO (Capitolazione + Volatilità in rientro)"
                elif vol_calo_c:
                    score_dec += 15
                    esito_v = "✅ POSITIVO (Volatilità 30g in calo)"
                else:
                    esito_v = "⚠️ ATTENZIONE (Volatilità ancora in aumento)"
                righe_check.append({"Criterio Decisionale": "2. Volatilità 30g & Cluster Poisson", "Valore Rilevato": f"Vol: {vol_now_c:.1f}% ({'In calo' if vol_calo_c else 'In salita'}) | Pois p={pval_pois_c:.2f}", "Esito": esito_v})

                if hurst_c <= 0.50:
                    score_dec += 15
                    esito_h = "✅ IDEALE (Regime Mean-Reverting per rimbalzi)"
                else:
                    score_dec += 8
                    esito_h = "🟡 TREND-FOLLOWING (Richiede rottura massimi)"
                righe_check.append({"Criterio Decisionale": "3. Esponente di Hurst (126g)", "Valore Rilevato": f"H = {hurst_c:.2f}", "Esito": esito_h})

                if z_now_c <= -1.0 or rsi_now_c <= 45.0:
                    score_dec += 15
                    esito_z = "✅ SCARICO (Spazio per rimbalzo statistico)"
                else:
                    score_dec += 5
                    esito_z = "⚪ NEUTRO (Non in ipervenduto)"
                righe_check.append({"Criterio Decisionale": "4. Tensione Z-Score (50) & RSI (14)", "Valore Rilevato": f"Z: {z_now_c:+.2f} | RSI: {rsi_now_c:.1f}", "Esito": esito_z})

                if prob_ai_c >= 58.0:
                    score_dec += 15
                    esito_ai = "✅ APPROVATO DALL'AI (Alta probabilità TP)"
                elif prob_ai_c >= 50.0:
                    score_dec += 8
                    esito_ai = "🟡 NEUTRALE (Probabilità nella media)"
                else:
                    esito_ai = "❌ SCONSIGLIATO DALL'AI (Bassa probabilità)"
                righe_check.append({"Criterio Decisionale": "5. Probabilità AI (Random Forest)", "Valore Rilevato": f"{prob_ai_c:.1f} %", "Esito": esito_ai})

                if trigger_acquisto_valido:
                    score_dec += 20
                    esito_tr = f"✅ SEGNALE CONFERMATO ({nome_pattern_c} sopra Resistenza {res_strutturale_c:.{dec_c}f})"
                elif pattern_candela_ok and not rottura_struttura_c:
                    score_dec += 8
                    esito_tr = f"🟡 PATTERN RILEVATO ({nome_pattern_c}), MA MANCA ROTTURA RESISTENZA ({res_strutturale_c:.{dec_c}f})"
                elif rottura_struttura_c and not pattern_candela_ok:
                    score_dec += 5
                    esito_tr = f"🟡 ROTTURA RESISTENZA ({res_strutturale_c:.{dec_c}f}), MA CANDELA DEBOLE ({nome_pattern_c})"
                else:
                    esito_tr = f"⏳ ATTENDI ROTTURA STRUTTURALE ({res_strutturale_c:.{dec_c}f}) CON MARUBOZU / ENGULFING"
                righe_check.append({"Criterio Decisionale": "6. Rottura Strutturale (10g) + Marubozu/Engulfing", "Valore Rilevato": f"Close: {p_now_c:.{dec_c}f} vs Res: {res_strutturale_c:.{dec_c}f} | {nome_pattern_c}", "Esito": esito_tr})

                score_dec = max(0, min(100, score_dec))

                if gg_earn_c <= 12:
                    st.error(f"🛑 **NON ENTRARE ORA — RISCHIO EARNINGS ({tk_conf_sel}):** Trimestrale tra {gg_earn_c} giorni.")
                elif score_dec >= 70 and trigger_acquisto_valido:
                    st.success(f"🟢 **SEMAFORO VERDE — SEGNALE DI ACQUISTO ATTIVO ({tk_conf_sel} | Score: {score_dec}/100):** Rottura resistenza strutturale (`{res_strutturale_c:.{dec_c}f}`) confermata da **{nome_pattern_c}**!")
                elif score_dec >= 55:
                    st.warning(f"🟡 **SEMAFORO GIALLO — IN WATCHLIST, ATTENDI TRIGGER ({tk_conf_sel} | Score: {score_dec}/100):** Manca ancora una **Marubozu** o **Bullish Engulfing** sopra la resistenza strutturale a **`{res_strutturale_c:.{dec_c}f}`**.")
                else:
                    st.error(f"🔴 **SEMAFORO ROSSO — NON ENTRARE ({tk_conf_sel} | Score: {score_dec}/100):** Assenza di conferme strutturali o candele impulsive sopra `{res_strutturale_c:.{dec_c}f}`.")

                st.dataframe(pd.DataFrame(righe_check), use_container_width=True, hide_index=True)
                # ==============================================================
                # TAB 05: MEMORIA STORICA DRAWDOWN & REPORT VISUALE + TELEGRAM (PARTE 5)
                # ==============================================================
                st.markdown("---")
                st.markdown(f"#### 🕰️ Memoria Storica del Drawdown ({dd_ath_c:.2f}%): Comportamento Passato, POC & Z-Score")
                df_analoghi = analizza_analoghi_storici_dd(df_det, dd_ath_c, tolleranza_dd=3.5)

                if not df_analoghi.empty:
                    n_ep = len(df_analoghi)
                    n_risaliti = int((df_analoghi["Ret. 60g %"] > 0).sum())
                    prob_rimbalzo = (n_risaliti / n_ep) * 100.0
                    ret_medio_60 = float(df_analoghi["Ret. 60g %"].mean())
                    sul_poc_count = int(df_analoghi["POC Storico All'Epoca"].str.contains("SUL POC|Sopra POC", na=False).sum())

                    ak1, ak2, ak3, ak4 = st.columns(4)
                    with ak1:
                        st.metric("Episodi Storici Simili", f"{n_ep} volte", f"Fascia DD ~ {dd_ath_c:.1f}%", delta_color="off")
                    with ak2:
                        st.metric("Probabilità di Risalita (60g)", f"{prob_rimbalzo:.0f}%", f"{n_risaliti} risaliti su {n_ep}", delta_color="normal")
                    with ak3:
                        st.metric("Rendimento Medio a 60g", f"{ret_medio_60:+.2f}%", f"A 30g: {df_analoghi['Ret. 30g %'].mean():+.2f}%", delta_color="normal")
                    with ak4:
                        st.metric("Confluenza POC Passata", f"{sul_poc_count} su {n_ep}", "Episodi sopra/sul POC storico", delta_color="off")

                    st.dataframe(df_analoghi, use_container_width=True, hide_index=True)

                    candele_valide = df_analoghi[df_analoghi["Candela Rottura Pattern"] != "Nessuna rottura (20g)"]["Candela Rottura Pattern"]
                    top_candela = candele_valide.mode().iloc[0] if not candele_valide.empty else "Nessun pattern dominante"
                    top_z = df_analoghi["Momentum Z-Score (50)"].value_counts().index[0] if not df_analoghi.empty else "Neutro"
                    verdetto_storico = (
                        f"In passato <b>{tk_conf_sel}</b> ha toccato questa fascia di drawdown ({dd_ath_c:.2f}% ± 3.5%) in <b>{n_ep} occasioni</b>: "
                        f"nel <b>{prob_rimbalzo:.0f}% dei casi</b> ({n_risaliti}/{n_ep}) il titolo è risalito nei 60 giorni successivi "
                        f"(rendimento medio: <b>{ret_medio_60:+.2f}%</b>). Candela prevalente: {top_candela} | Z-Score: {top_z}."
                    )
                    verdetto_tg = (
                        f"• Passato ({n_ep} episodi): <b>{prob_rimbalzo:.0f}%</b> risaliti a 60g (media <code>{ret_medio_60:+.2f}%</code>)\n"
                        f"• Candela bottom: {top_candela} | Z-Score: {top_z}"
                    )
                else:
                    st.info(f"ℹ️ Nessun episodio storico comparabile nella fascia **{dd_ath_c:.2f}% ± 3.5%**.")
                    verdetto_storico = f"Nell'intero storico di <b>{tk_conf_sel}</b> non risultano altri episodi comparabili nella fascia {dd_ath_c:.2f}% ± 3.5%."
                    verdetto_tg = f"• Passato: nessun episodio comparabile nella fascia {dd_ath_c:.2f}% ± 3.5%."

                diff_idx_c = dd_ath_c - idx_st["dd_medio"]
                confronto_idx_txt = (
                    f"più profondo di <b>{abs(diff_idx_c):.2f}%</b> rispetto alla media storica di {idx_st['ticker']} ({idx_st['dd_medio']:.2f}%)"
                    if diff_idx_c < 0
                    else f"più contenuto di <b>{abs(diff_idx_c):.2f}%</b> rispetto alla media storica di {idx_st['ticker']} ({idx_st['dd_medio']:.2f}%)"
                )

                # 1. FORMATO VISUALE ELEGANTE PER LA DASHBOARD (SENZA TESTO GREZZO)
                st.markdown("---")
                st.markdown(f"""
                <div style='background: rgba(15, 23, 42, 0.78); border: 1px solid rgba(56, 189, 248, 0.30); border-radius: 12px; padding: 18px; line-height: 1.65; color: #e2e8f0; font-size: 14px;'>
                    <div style='font-size: 16px; font-weight: 700; color: #38bdf8; margin-bottom: 10px;'>
                        📋 Sintesi Esecutiva — {tk_conf_sel} ({nome_esteso_sel}) | Score Audit AI: {score_dec}/100 (Prob. AI: {prob_ai_c}%)
                    </div>
                    <p style='margin-bottom: 10px;'>
                        <b>1. Contesto Volumetrico & Drawdown:</b> Il titolo quota <b>{p_now_c:.{dec_c}f}</b> e si trova a <b>{dist_poc_c:+.2f}%</b> dal suo <b>POC Storico ({poc_st_c:.{dec_c}f})</b> (fascia ±{tolleranza_poc}%). Il drawdown dall'ATH è pari a <b>{dd_ath_c:.2f}%</b>, risultando {confronto_idx_txt}.
                    </p>
                    <p style='margin-bottom: 10px;'>
                        <b>2. Memoria Storica & Pattern di Rottura:</b> {verdetto_storico}
                    </p>
                    <p style='margin-bottom: 0;'>
                        <b>3. Piano Operativo (ATR 14 = {atr_c:.{dec_c}f}):</b> Trigger su chiusura sopra <b>{res_strutturale_c:.{dec_c}f}</b> (Marubozu / Engulfing) | <span style='color:#f59e0b;'><b>Stop Loss: {sl_op_c:.{dec_c}f}</b></span> | <span style='color:#22c55e;'><b>Take Profit (1:2): {tp_op_c:.{dec_c}f}</b></span>.
                    </p>
                </div>
                """, unsafe_allow_html=True)
               
                # 2. FORMATO TELEGRAM (INVIATO SU CLIC O IN AUTOMATICO SU SEMAFORO VERDE)
                msg_telegram_scheda = (
                    f"🎯 <b>RADAR RIMBALZI POC & AUDIT AI: #{tk_conf_sel}</b>\n"
                    f"<i>{nome_esteso_sel}</i>\n"
                    f"🚦 <b>Score Audit:</b> <code>{score_dec}/100</code> | 🤖 <b>Prob. AI:</b> <code>{prob_ai_c}%</code>\n\n"
                    f"📊 <b>LIVELLI VOLUMETRICI & DRAWDOWN</b>\n"
                    f"• Prezzo Attuale: <code>{p_now_c:.{dec_c}f}</code>\n"
                    f"• POC Storico: <code>{poc_st_c:.{dec_c}f}</code> ({dist_poc_c:+.2f}%)\n"
                    f"• DD dall'ATH: <code>{dd_ath_c:.2f}%</code> (Media {idx_st['ticker']}: <code>{idx_st['dd_medio']:.2f}%</code>)\n\n"
                    f"🕰️ <b>MEMORIA STORICA</b>\n"
                    f"{verdetto_tg}\n\n"
                    f"⚡ <b>PIANO OPERATIVO (ATR: {atr_c:.{dec_c}f})</b>\n"
                    f"• Trigger: Chiusura &gt; <code>{res_strutturale_c:.{dec_c}f}</code> ({nome_pattern_c})\n"
                    f"• 🛑 Stop Loss: <code>{sl_op_c:.{dec_c}f}</code>\n"
                    f"• 🎯 Take Profit: <code>{tp_op_c:.{dec_c}f}</code>"
                )

                # Invio automatico su Telegram se scatta Semaforo Verde e la spunta Telegram è attiva
                chiave_tg_auto = f"tg_auto_sent_{tk_conf_sel}_{pd.Timestamp.now().strftime('%Y-%m-%d')}"
                if auto_alert_telegram and gg_earn_c > 12 and score_dec >= 70 and trigger_acquisto_valido:
                    if not st.session_state.get(chiave_tg_auto, False):
                        if invia_messaggio_telegram_sbloccato(T_ID, msg_telegram_scheda):
                            st.session_state[chiave_tg_auto] = True
                            st.toast(f"🚨 Semaforo Verde su {tk_conf_sel}: scheda operativa inviata su Telegram!", icon="🟢")
                      
                st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)
                col_act_r1, col_act_r2 = st.columns(2)
                with col_act_r1:
                    if st.button(f"📲 Invia Scheda {tk_conf_sel} su Telegram", use_container_width=True, key=f"btn_send_rep_{tk_conf_sel}"):
                        if invia_messaggio_telegram_sbloccato(T_ID, msg_telegram_scheda):
                            st.toast(f"Scheda operativa di {tk_conf_sel} inviata su Telegram!", icon="✅")
                        else:
                            st.error("❌ Invio fallito: verifica che TELEGRAM_TOKEN sia configurato.")
                with col_act_r2:
                    qty_radar_default = round((10000.0 * 0.01) / max(0.01, p_now_c - sl_op_c), 2)
                    st.button(
                        f"🇮🇹 Precompila Ticket FinecoX ({tk_conf_sel})",
                        type="primary",
                        use_container_width=True,
                        key=f"radar_oms_{tk_conf_sel}",
                        on_click=lambda: invia_a_oms_finecox(tk_conf_sel, p_now_c, sl_op_c, tp_op_c, qty_radar_default, "BUY (Long)")
                    )

        else:
            st.warning(f"⚠️ Nessun titolo del paniere si trova attualmente entro ±{tolleranza_poc}% dal proprio POC Storico.")
# ==============================================================================
# TAB 07: VERDETTO QUANTITATIVO UNIFICATO (COMPRARE O NO) - PARTE 1/3
# ==============================================================================
if scelta_modulo == "🚦 Verdetto Quantitativo (Compra/Scarta)":

    st.subheader("🚦 Verdetto Quantitativo Unificato — Comprare o Non Comprare?")

    if "verdetto_jump_tk" in st.session_state and st.session_state["verdetto_jump_tk"]:
        st.session_state["v_tk_in"] = st.session_state.pop("verdetto_jump_tk")

    vc1, vc2, vc3 = st.columns(3)
    with vc1:
        v_ticker = st.text_input("Inserisci Ticker da Giudicare:", value="NVDA", key="v_tk_in").strip().upper()
    with vc2:
        v_capitale = st.number_input("Capitale Operativo ($):", min_value=500, value=10000, step=500, key="v_cap_in")
    with vc3:
        v_rischio_pct = st.slider("Rischio Massimo per Trade (%):", min_value=0.5, max_value=3.0, value=1.0, step=0.25, key="v_risk_sl")

    if st.button("🚦 Analizza i 7 Studi & Dammi il Verdetto Finale", type="primary", use_container_width=True, key="v_btn_run"):
        with st.spinner(f"Esecuzione simultanea dei 7 studi quantitativi + controllo Macro & Earnings su {v_ticker}..."):
            df_v = yf.download(tickers=v_ticker, period="5y", interval="1d", auto_adjust=False, multi_level_index=False, progress=False)
            df_mac = yf.download(tickers=["^GSPC", "^VIX"], period="1y", interval="1d", auto_adjust=True, progress=False)

        if df_v is None or df_v.empty or len(df_v) < 260:
            st.error("❌ Dati storici insufficienti (servono almeno 260 sedute di borsa) o ticker non valido.")
        else:
            df_v.columns = [str(c).strip() for c in df_v.columns]
            close_s = df_v["Close"].astype(float).dropna()
            high_s = df_v["High"].astype(float).dropna()
            low_s = df_v["Low"].astype(float).dropna()
            open_s = df_v["Open"].astype(float).dropna()

            p_att = float(close_s.iloc[-1])
            p_prev = float(close_s.iloc[-2])
            p_start = float(close_s.iloc[0])
            log_ret = np.log(close_s / close_s.shift(1)).dropna()
            ret_vals = log_ret.values
            n_days = len(ret_vals)

            # STUDIO 1: Shuffle & Drift (CAGR + Permutazioni)
            cagr_ann = ((p_att / p_start) ** (252.0 / n_days) - 1.0) * 100.0
            _, pval_drift = stats.ttest_1samp(ret_vals, 0.0)
            rng = np.random.default_rng(seed=42)
            mat_sh = rng.permuted(np.tile(ret_vals, (300, 1)), axis=1)
            cum_sh = np.cumsum(mat_sh, axis=1)
            wr_1y_sh = float(np.mean((np.exp(cum_sh[:, 252:] - cum_sh[:, :-252]) - 1.0) > 0) * 100.0)

            # STUDIO 2: Ergodicità & Half-Kelly
            mu_ann = float(np.mean(ret_vals)) * 252.0
            var_ann = (float(np.std(ret_vals)) ** 2) * 252.0
            g_erg = (mu_ann - 0.5 * var_ann) * 100.0
            idx_erg = (g_erg / (mu_ann * 100.0)) if mu_ann > 0 else 0.0
            half_kelly = max(0.0, (mu_ann / var_ann) * 0.5) if var_ann > 0 else 0.0

            # STUDIO 3: Esponente di Hurst (126g)
            lp_126 = np.log(close_s.tail(126).values)
            lags_h = range(10, 40)
            tau_h = [max(1e-8, float(np.std(lp_126[lg:] - lp_126[:-lg]))) for lg in lags_h]
            hurst_val = float(np.clip(np.polyfit(np.log(list(lags_h)), np.log(tau_h), 1)[0] * 2.0, 0.05, 0.95))

            # STUDIO 4: Triple-POC, EMA 200 & ATR(14)
            ema200 = float(close_s.ewm(span=200, adjust=False).mean().iloc[-1])
            poc_stor, _, _, _, _ = calc_vp(df_v, div=100)
            poc_90d, _, _, _, _ = calc_vp(df_v.tail(90), div=80)
            tr = pd.concat([high_s - low_s, (high_s - close_s.shift(1)).abs(), (low_s - close_s.shift(1)).abs()], axis=1).max(axis=1)
            atr_val = float(tr.rolling(14).mean().bfill().iloc[-1])

            # STUDIO 5: Poisson Bottom, Z-Score & RSI(14)
            soglia_crash = float(np.mean(ret_vals)) - 2.0 * float(np.std(ret_vals))
            is_crash = (ret_vals <= soglia_crash).astype(int)
            lam_p = float(np.mean(is_crash)) * 20
            k_crash_20 = int(np.sum(is_crash[-20:]))
            pval_poisson = float(1.0 - stats.poisson.cdf(k_crash_20 - 1, mu=max(1e-6, lam_p))) if k_crash_20 > 0 else 1.0

            xz = np.arange(50)
            yz = close_s.tail(50).values
            mz, qz = np.polyfit(xz, yz, 1)
            z_score_val = float((yz[-1] - (mz * 50 + qz)) / max(1e-5, np.std(yz - (mz * xz + qz))))

            delta_c = close_s.diff()
            rsi_val = float((100 - (100 / (1 + delta_c.where(delta_c > 0, 0).rolling(14).mean() / (-delta_c.where(delta_c < 0, 0)).rolling(14).mean().replace(0, 1e-5)))).iloc[-1])

            # STUDIO 6: Monte Carlo Bootstrap (20g) & VaR 95%
            sim_20 = rng.choice(ret_vals, size=(20, 1200), replace=True)
            p_end_20 = p_att * np.exp(np.sum(sim_20, axis=0))
            prob_up_20 = float(np.mean(p_end_20 > p_att) * 100.0)
            var95_20_pct = float(np.percentile(((p_end_20 - p_att) / p_att) * 100.0, 5))

            # STUDIO 7: Macro S&P 500 + Calendario Earnings Anti-Gap
            macro_bull = True
            vix_now = 18.0
            if df_mac is not None and not df_mac.empty and isinstance(df_mac.columns, pd.MultiIndex):
                cm = df_mac["Close"].dropna()
                if "^GSPC" in cm.columns and len(cm["^GSPC"]) >= 200:
                    macro_bull = float(cm["^GSPC"].iloc[-1]) >= float(cm["^GSPC"].rolling(200).mean().iloc[-1])
                if "^VIX" in cm.columns and len(cm["^VIX"]) > 0:
                    vix_now = float(cm["^VIX"].iloc[-1])

            gg_earn = 999
            earn_str = "⚪ N/A"
            if not any(x in v_ticker for x in ["-USD", "=F", "=X", "^"]):
                try:
                    ed = yf.Ticker(v_ticker).get_earnings_dates(limit=6)
                    if ed is not None and not ed.empty:
                        ed_i = pd.to_datetime(ed.index).tz_localize(None)
                        fut_e = ed_i[ed_i >= pd.Timestamp.now().tz_localize(None)]
                        if len(fut_e) > 0:
                            gg_earn = int((fut_e.min() - pd.Timestamp.now().tz_localize(None)).days)
                            earn_str = f"🚨 TRA {gg_earn}g" if gg_earn <= 12 else f"✅ Tra {gg_earn}g"
                except Exception:
                    earn_str = "⚪ N/D"
            # ==================================================================
            # TAB 07: VERDETTO QUANTITATIVO UNIFICATO - PARTE 2/3 (SCORING)
            # ==================================================================
            score = 0
            righe_audit = []

            # 1. Drift & Shuffle (max 20 pt)
            pt1 = 20 if (cagr_ann > 0 and pval_drift < 0.05 and wr_1y_sh >= 62.0) else (12 if (cagr_ann > 0 and wr_1y_sh >= 55.0) else 0)
            score += pt1
            righe_audit.append({"Studio Integrato": "1. Shuffle & Drift (CAGR)", "Dato Rilevato": f"CAGR: {cagr_ann:+.1f}% | WR 1Y Shuffle: {wr_1y_sh:.0f}%", "Punti": f"{pt1}/20", "Giudizio": "✅ Motore rialzista reale" if pt1 == 20 else ("⚠️ Positivo ma rumoroso" if pt1 > 0 else "❌ Drift debole/negativo")})

            # 2. Ergodicità (max 15 pt)
            pt2 = 15 if (idx_erg >= 0.55 and g_erg > 0) else (8 if (idx_erg >= 0.30 and g_erg > 0) else 0)
            score += pt2
            righe_audit.append({"Studio Integrato": "2. Indice di Ergodicità", "Dato Rilevato": f"Indice: {idx_erg:.2f} | Half-Kelly: {half_kelly:.2f}x", "Punti": f"{pt2}/15", "Giudizio": "✅ Basso attrito da volatilità" if pt2 == 15 else ("⚠️ Attrito moderato" if pt2 > 0 else "❌ Alta erosione")})

            # 3. Regime Hurst (max 15 pt)
            if hurst_val > 0.55:
                pt3, stile_op = 15, "🚀 TREND-FOLLOWING (Compra rottura massimi)"
            elif hurst_val < 0.45:
                pt3, stile_op = 13, "🔄 MEAN-REVERSION (Compra solo ritracciamenti/supporti)"
            else:
                pt3, stile_op = 5, "🎲 RANDOM WALK (Riduci taglia / Attendi direzione)"
            score += pt3
            righe_audit.append({"Studio Integrato": "3. Esponente di Hurst (126g)", "Dato Rilevato": f"H = {hurst_val:.2f}", "Punti": f"{pt3}/15", "Giudizio": stile_op})

            # 4. Struttura Triple-POC & EMA 200 (max 20 pt)
            sopra_ema = p_att > ema200
            sopra_p90 = (poc_90d is not None) and (p_att >= poc_90d)
            sopra_pst = (poc_stor is not None) and (p_att >= poc_stor)
            pt4 = 20 if (sopra_ema and sopra_p90 and sopra_pst) else (12 if (sopra_ema and (sopra_p90 or sopra_pst)) else 0)
            score += pt4
            righe_audit.append({"Studio Integrato": "4. Triple-POC & EMA 200", "Dato Rilevato": f"POC 90g: {poc_90d:.2f}$ | POC Stor: {poc_stor:.2f}$ | EMA200: {ema200:.2f}$", "Punti": f"{pt4}/20", "Giudizio": "✅ Sotto i prezzi c'è accumulo" if pt4 == 20 else ("⚠️ Vicino a resistenze" if pt4 > 0 else "❌ Sotto trend e sotto i POC")})

            # 5. Poisson, Z-Score & RSI (max 15 pt)
            if pval_poisson < 0.05 and p_att > p_prev:
                pt5, g5 = 15, "✅ Bottom di Poisson in rimbalzo"
            elif rsi_val < 72 and z_score_val > -1.5:
                pt5, g5 = 10, "✅ Momentum equilibrato (no eccessi)"
            else:
                pt5, g5 = 3, "⚠️ Ipercomprato estremo o panico aperto"
            score += pt5
            righe_audit.append({"Studio Integrato": "5. Poisson, Z-Score & RSI", "Dato Rilevato": f"RSI: {rsi_val:.1f} | Z: {z_score_val:+.2f} | Pois p={pval_poisson:.2f}", "Punti": f"{pt5}/15", "Giudizio": g5})

            # 6. Monte Carlo & VaR 95% (max 15 pt)
            sl_sug = p_att - (1.5 * atr_val)
            tp_sug = p_att + (3.0 * atr_val)
            dist_sl_pct = ((p_att - sl_sug) / p_att) * 100.0
            pt6 = 15 if (prob_up_20 >= 53.0 and abs(var95_20_pct) <= dist_sl_pct * 2.3) else (8 if prob_up_20 >= 50.0 else 0)
            score += pt6
            righe_audit.append({"Studio Integrato": "6. Monte Carlo 20g (VaR 95%)", "Dato Rilevato": f"Prob. Rialzo: {prob_up_20:.0f}% | VaR 95%: {var95_20_pct:.1f}%", "Punti": f"{pt6}/15", "Giudizio": "✅ Rischio coda protetto" if pt6 == 15 else "⚠️ Rischio coda elevato"})

            # 7. Filtro Macro & Anti-Gap Earnings (Bonus/Malus)
            penalita = 0
            if not macro_bull or vix_now > 28.0:
                penalita -= 10
            if gg_earn <= 12:
                penalita -= 30
            score = max(0, min(100, score + penalita))
            righe_audit.append({"Studio Integrato": "7. Filtro Macro & Earnings", "Dato Rilevato": f"S&P500: {'Bull' if macro_bull else 'Bear'} | VIX: {vix_now:.1f} | Earnings: {earn_str}", "Punti": f"{penalita:+d} pt", "Giudizio": "🚨 Blocco Gap Trimestrale" if gg_earn <= 12 else ("✅ Contesto favorevole" if penalita == 0 else "⚠️ Mercato difensivo")})
            # ==================================================================
            # TAB 07: VERDETTO QUANTITATIVO UNIFICATO - PARTE 3/3 (OUTPUT UI)
            # ==================================================================
            rischio_usd = float(v_capitale) * (float(v_rischio_pct) / 100.0)
            pezzi_cons = rischio_usd / max(0.01, p_att - sl_sug)
            nozionale_usd = pezzi_cons * p_att

            if gg_earn <= 12:
                st.error(f"## 🔴 NON COMPRARE ORA — TRIMESTRALE TRA {gg_earn} GIORNI ({v_ticker} | Score: {score}/100)")
            elif score >= 75:
                st.success(f"## 🟢 SÌ, COMPRA ({v_ticker} | Score Quantitativo: {score}/100)")
            elif score >= 55:
                st.warning(f"## 🟡 ATTENDI CONFERMA ({v_ticker} | Score Quantitativo: {score}/100)")
            else:
                st.error(f"## 🔴 NO, NON COMPRARE ({v_ticker} | Score Quantitativo: {score}/100)")

            st.info(f"**Strategia Consigliata dall'Algoritmo:** {stile_op}")

            m1, m2, m3, m4 = st.columns(4)
            with m1:
                st.metric("Score Finale", f"{score} / 100", "Soglia acquisto: ≥ 75")
            with m2:
                st.metric("Prezzo Entry & Taglia", f"$ {p_att:.2f}", f"{pezzi_cons:.2f} Pz (${nozionale_usd:,.0f})")
            with m3:
                st.metric("Stop Loss (1.5x ATR)", f"$ {sl_sug:.2f}", f"-{dist_sl_pct:.2f}% (Rischio: ${rischio_usd:.0f})")
            with m4:
                st.metric("Take Profit (3.0x ATR)", f"$ {tp_sug:.2f}", f"+{((tp_sug - p_att)/p_att)*100:.2f}% (R:R 1:2)")

            col_rad, col_tab = st.columns([1.0, 1.45])
            with col_rad:
                cats = ["Shuffle Drift", "Ergodicità", "Hurst", "Triple-POC", "Poisson/RSI", "Monte Carlo"]
                vals_r = [round(pt1/20*100, 1), round(pt2/15*100, 1), round(pt3/15*100, 1), round(pt4/20*100, 1), round(pt5/15*100, 1), round(pt6/15*100, 1)]
                fig_r = grp.Figure(data=grp.Scatterpolar(
                    r=vals_r + [vals_r[0]],
                    theta=cats + [cats[0]],
                    fill="toself",
                    fillcolor="rgba(34, 197, 94, 0.25)" if score >= 75 else "rgba(56, 189, 248, 0.25)",
                    line=dict(color="#22c55e" if score >= 75 else "#38bdf8", width=2.5)
                ))
                fig_r.update_layout(template="plotly_dark", height=360, polar=dict(radialaxis=dict(visible=True, range=[0, 100])), margin=dict(l=35, r=35, t=20, b=20), showlegend=False)
                st.plotly_chart(fig_r, use_container_width=True, key="v_radar_chart")

            with col_tab:
                st.dataframe(pd.DataFrame(righe_audit), use_container_width=True, hide_index=True, height=360)

            def _apri_v_tv(s_tk=v_ticker):
                st.session_state["tv_test_tk"] = s_tk
                st.session_state["menu_navigazione_moduli"] = "🧪 TradingView Pro"
                st.session_state["jump_to_modulo"] = "🧪 TradingView Pro"

            btn_v1, btn_v2 = st.columns(2)
            with btn_v1:
                def _apri_v_tv(s_tk=v_ticker):
                    st.session_state["tv_test_tk"] = s_tk
                    st.session_state["menu_navigazione_moduli"] = "🧪 TradingView Pro"
                    st.session_state["jump_to_modulo"] = "🧪 TradingView Pro"
                st.button(f"🧪 Apri {v_ticker} su TradingView Pro", use_container_width=True, on_click=_apri_v_tv, key=f"v_tv_{v_ticker}")
            with btn_v2:
                st.button(
                    f"🇮🇹 Precompila Ticket FinecoX ({v_ticker})",
                    type="primary",
                    use_container_width=True,
                    key=f"v_oms_{v_ticker}",
                    on_click=lambda: invia_a_oms_finecox(v_ticker, p_att, sl_sug, tp_sug, pezzi_cons, "BUY (Long)")
                )

    # ==========================================================================
    # TAB 07: VERDETTO QUANTITATIVO UNIFICATO - PARTE 4A (UI & MACRO SCANNER)
    # ==========================================================================
    st.markdown("---")
    st.markdown("### 📡 Scanner Multi-Asset: Trova i Migliori Titoli del Paniere (Score 0–100)")
    st.caption("Esegue i 7 studi quantitativi su tutto il listino selezionato per isolare solo i titoli con **Verdetto COMPRA (Score ≥ 75)**.")

    sc_v1, sc_v2, sc_v3 = st.columns(3)
    with sc_v1:
        v_macro_sc = st.selectbox("1️⃣ Macro Mercato:", list(GERARCHIA_MERCATI.keys()), key="v_sc_macro")
    with sc_v2:
        v_borse_sc = list(GERARCHIA_MERCATI[v_macro_sc].keys())
        v_borsa_sc = st.selectbox("2️⃣ Borsa / Indice:", v_borse_sc, key=f"v_sc_borsa_{v_macro_sc}")
    with sc_v3:
        v_caps_sc = GERARCHIA_MERCATI[v_macro_sc][v_borsa_sc]
        v_cap_sc = st.selectbox("3️⃣ Categoria / Cap:", v_caps_sc, key=f"v_sc_cap_{v_macro_sc}_{v_borsa_sc}")

    sc_f1, sc_f2 = st.columns([1.3, 1.7])
    with sc_f1:
        v_max_titoli = st.slider("Max Titoli da Scansionare:", min_value=10, max_value=250, value=40, step=10, key="v_sc_max_tk")
    with sc_f2:
        st.markdown("<div style='padding-top:28px;'></div>", unsafe_allow_html=True)
        v_solo_compra = st.checkbox("🟢 Mostra solo Verdetto COMPRA (Score ≥ 75)", value=False, key="v_sc_solo_buy")

    tickers_sc_str, fonte_sc_lbl = scarica_paniere_universale(v_macro_sc, v_borsa_sc, v_cap_sc)
    st.caption(f"📌 **{v_macro_sc} — {v_borsa_sc}** | {fonte_sc_lbl}")

    if st.button("🚀 Avvia Scansione Verdetto su Tutto il Paniere", type="primary", use_container_width=True, key="v_btn_scan_all"):
        lista_tk_sc = [t.strip().upper() for t in tickers_sc_str.split(",") if t.strip()][:v_max_titoli]

        if not lista_tk_sc:
            st.error("❌ Nessun ticker trovato nel paniere selezionato.")
        else:
            barra_v = st.progress(0.0, text="Inizializzazione motore macro e scansione...")
            risultati_v_sc = []
            rng_v = np.random.default_rng(seed=42)
            rischio_usd_sc = float(v_capitale) * (float(v_rischio_pct) / 100.0)

            macro_bull_sc = True
            vix_sc = 18.0
            try:
                df_mac_sc = yf.download(tickers=["^GSPC", "^VIX"], period="1y", interval="1d", auto_adjust=True, progress=False)
                if df_mac_sc is not None and not df_mac_sc.empty and isinstance(df_mac_sc.columns, pd.MultiIndex):
                    cm_sc = df_mac_sc["Close"].dropna()
                    if "^GSPC" in cm_sc.columns and len(cm_sc["^GSPC"]) >= 200:
                        macro_bull_sc = float(cm_sc["^GSPC"].iloc[-1]) >= float(cm_sc["^GSPC"].rolling(200).mean().iloc[-1])
                    if "^VIX" in cm_sc.columns and len(cm_sc["^VIX"]) > 0:
                        vix_sc = float(cm_sc["^VIX"].iloc[-1])
            except Exception:
                pass
            # ==================================================================
            # TAB 07: VERDETTO QUANTITATIVO UNIFICATO - PARTE 4B (BATCH 25 TICKER)
            # ==================================================================
            def _estrai_df_verdetto(df_raw, simbolo):
                if df_raw is None or df_raw.empty:
                    return pd.DataFrame()
                if isinstance(df_raw.columns, pd.MultiIndex):
                    if simbolo not in df_raw.columns.get_level_values(0):
                        return pd.DataFrame()
                    return df_raw[simbolo].dropna(subset=["Close", "High", "Low"])
                return df_raw.dropna(subset=["Close", "High", "Low"])

            batch_size_v = 25
            tot_titoli_v = len(lista_tk_sc)

            for b_start in range(0, tot_titoli_v, batch_size_v):
                blocco_v = lista_tk_sc[b_start : b_start + batch_size_v]
                b_end = min(b_start + len(blocco_v), tot_titoli_v)
                barra_v.progress(
                    b_end / tot_titoli_v,
                    text=f"Download batch e Audit 7 Studi ({b_start + 1}–{b_end} di {tot_titoli_v} titoli)..."
                )

                try:
                    df_batch_v = yf.download(
                        tickers=blocco_v,
                        period="5y",
                        interval="1d",
                        group_by="ticker",
                        auto_adjust=False,
                        threads=False,
                        progress=False
                    )
                except Exception:
                    continue

                for tk_s in blocco_v:
                    try:
                        df_item = _estrai_df_verdetto(df_batch_v, tk_s)
                        if df_item.empty or len(df_item) < 260:
                            continue

                        df_item.columns = [str(c).strip() for c in df_item.columns]
                        c_i = df_item["Close"].astype(float).dropna()
                        h_i = df_item["High"].astype(float).reindex(c_i.index).ffill()
                        l_i = df_item["Low"].astype(float).reindex(c_i.index).ffill()

                        if len(c_i) < 260:
                            continue

                        p_now = float(c_i.iloc[-1])
                        p_prev = float(c_i.iloc[-2])
                        p_ini = float(c_i.iloc[0])
                        lr_i = np.log(c_i / c_i.shift(1)).dropna().values
                        nd_i = len(lr_i)

                        # 1. Shuffle & Drift
                        cagr_i = ((p_now / p_ini) ** (252.0 / nd_i) - 1.0) * 100.0
                        _, pvd_i = stats.ttest_1samp(lr_i, 0.0)
                        mat_i = rng_v.permuted(np.tile(lr_i, (150, 1)), axis=1)
                        cum_i = np.cumsum(mat_i, axis=1)
                        wr1y_i = float(np.mean((np.exp(cum_i[:, 252:] - cum_i[:, :-252]) - 1.0) > 0) * 100.0)
                        pt1_i = 20 if (cagr_i > 0 and pvd_i < 0.05 and wr1y_i >= 62.0) else (12 if (cagr_i > 0 and wr1y_i >= 55.0) else 0)

                        # 2. Ergodicità
                        mu_i = float(np.mean(lr_i)) * 252.0
                        var_i = (float(np.std(lr_i)) ** 2) * 252.0
                        g_i = (mu_i - 0.5 * var_i) * 100.0
                        erg_i = (g_i / (mu_i * 100.0)) if mu_i > 0 else 0.0
                        pt2_i = 15 if (erg_i >= 0.55 and g_i > 0) else (8 if (erg_i >= 0.30 and g_i > 0) else 0)

                        # 3. Hurst (126g)
                        lp_i = np.log(c_i.tail(126).values)
                        lgs_i = range(10, 40)
                        tau_i = [max(1e-8, float(np.std(lp_i[lg:] - lp_i[:-lg]))) for lg in lgs_i]
                        h_i_val = float(np.clip(np.polyfit(np.log(list(lgs_i)), np.log(tau_i), 1)[0] * 2.0, 0.05, 0.95))
                        if h_i_val > 0.55:
                            pt3_i, reg_i_lbl = 15, "🚀 Trend-Following"
                        elif h_i_val < 0.45:
                            pt3_i, reg_i_lbl = 13, "🔄 Mean-Reversion"
                        else:
                            pt3_i, reg_i_lbl = 5, "🎲 Random Walk"

                        # 4. Triple-POC & EMA 200
                        ema200_i = float(c_i.ewm(span=200, adjust=False).mean().iloc[-1])
                        poc_st_i, _, _, _, _ = calc_vp(df_item, div=80)
                        poc_90_i, _, _, _, _ = calc_vp(df_item.tail(90), div=60)
                        s_ema = p_now > ema200_i
                        s_p90 = (poc_90_i is not None) and (p_now >= poc_90_i)
                        s_pst = (poc_st_i is not None) and (p_now >= poc_st_i)
                        pt4_i = 20 if (s_ema and s_p90 and s_pst) else (12 if (s_ema and (s_p90 or s_pst)) else 0)

                        # 5. Poisson, Z-Score & RSI
                        sog_c_i = float(np.mean(lr_i)) - 2.0 * float(np.std(lr_i))
                        isc_i = (lr_i <= sog_c_i).astype(int)
                        lam_i = float(np.mean(isc_i)) * 20
                        kc_i = int(np.sum(isc_i[-20:]))
                        pvp_i = float(1.0 - stats.poisson.cdf(kc_i - 1, mu=max(1e-6, lam_i))) if kc_i > 0 else 1.0

                        xz_i = np.arange(50)
                        yz_i = c_i.tail(50).values
                        mz_i, qz_i = np.polyfit(xz_i, yz_i, 1)
                        z_i_val = float((yz_i[-1] - (mz_i * 50 + qz_i)) / max(1e-5, np.std(yz_i - (mz_i * xz_i + qz_i))))

                        dc_i = c_i.diff()
                        rsi_i = float((100 - (100 / (1 + dc_i.where(dc_i > 0, 0).rolling(14).mean() / (-dc_i.where(dc_i < 0, 0)).rolling(14).mean().replace(0, 1e-5)))).iloc[-1])
                        pt5_i = 15 if (pvp_i < 0.05 and p_now > p_prev) else (10 if (rsi_i < 72 and z_i_val > -1.5) else 3)

                        # 6. Monte Carlo 20g & ATR SL/TP
                        tr_i = pd.concat([h_i - l_i, (h_i - c_i.shift(1)).abs(), (l_i - c_i.shift(1)).abs()], axis=1).max(axis=1)
                        atr_i = float(tr_i.rolling(14).mean().bfill().iloc[-1])
                        sl_i = p_now - (1.5 * atr_i)
                        tp_i = p_now + (3.0 * atr_i)
                        dist_sl_i = ((p_now - sl_i) / p_now) * 100.0

                        sim_i = rng_v.choice(lr_i, size=(20, 600), replace=True)
                        pend_i = p_now * np.exp(np.sum(sim_i, axis=0))
                        pup_i = float(np.mean(pend_i > p_now) * 100.0)
                        var95_i = float(np.percentile(((pend_i - p_now) / p_now) * 100.0, 5))
                        pt6_i = 15 if (pup_i >= 53.0 and abs(var95_i) <= dist_sl_i * 2.3) else (8 if pup_i >= 50.0 else 0)

                        # 7. Macro Penalty
                        pen_i = -10 if (not macro_bull_sc or vix_sc > 28.0) else 0
                        tot_sc_i = max(0, min(100, pt1_i + pt2_i + pt3_i + pt4_i + pt5_i + pt6_i + pen_i))

                        verdetto_i = "🟢 COMPRA" if tot_sc_i >= 75 else ("🟡 ATTENDI" if tot_sc_i >= 55 else "🔴 SCARTA")
                        pz_i = rischio_usd_sc / max(0.01, p_now - sl_i)
                        dec_i = 4 if "-USD" in tk_s or "=X" in tk_s else 2

                        risultati_v_sc.append({
                            "Ticker": tk_s,
                            "Verdetto": verdetto_i,
                            "Score": int(tot_sc_i),
                            "Regime (Hurst)": reg_i_lbl,
                            "Prezzo ($)": round(p_now, dec_i),
                            "Stop Loss ($)": round(sl_i, dec_i),
                            "Take Profit ($)": round(tp_i, dec_i),
                            "Taglia (Pz)": round(pz_i, 2),
                            "CAGR (%)": round(cagr_i, 1),
                            "Ergodicità": round(erg_i, 2),
                            "Hurst": round(h_i_val, 2),
                            "Prob. MC 20g": f"{pup_i:.0f}%"
                        })
                    except Exception:
                        continue

            barra_v.empty()
            if risultati_v_sc:
                st.session_state["v_scan_cache_df"] = pd.DataFrame(risultati_v_sc).sort_values(by="Score", ascending=False).reset_index(drop=True)
                st.session_state["v_scan_cache_nome"] = f"{v_macro_sc} — {v_borsa_sc}"   
        
    # ==========================================================================
    # TAB 07: VERDETTO QUANTITATIVO UNIFICATO - PARTE 4C (CLASSIFICA & TELEGRAM)
    # ==========================================================================
    if "v_scan_cache_df" in st.session_state and not st.session_state["v_scan_cache_df"].empty:
        df_v_view = st.session_state["v_scan_cache_df"].copy()
        nome_pan_v = st.session_state.get("v_scan_cache_nome", "")

        if v_solo_compra:
            df_v_view = df_v_view[df_v_view["Score"] >= 75].reset_index(drop=True)

        st.success(f"📊 **Classifica Verdetto Quantitativo — {nome_pan_v}:** `{len(df_v_view)}` titoli visualizzati. Clicca su una riga per aprire il grafico su **TradingView Pro**.")

        if not df_v_view.empty:
            ev_v_sc = st.dataframe(
                df_v_view,
                use_container_width=True,
                hide_index=True,
                on_select="rerun",
                selection_mode="single-row",
                key="v_df_scan_interattivo"
            )

            sel_v_rows = ev_v_sc.get("selection", {}).get("rows", []) if isinstance(ev_v_sc, dict) else getattr(ev_v_sc.selection, "rows", [])
            if len(sel_v_rows) > 0 and sel_v_rows[0] < len(df_v_view):
                tk_jump_v = str(df_v_view.iloc[sel_v_rows[0]]["Ticker"])
                st.session_state["tv_test_tk"] = tk_jump_v
                st.session_state["menu_navigazione_moduli"] = "🧪 TradingView Pro"
                st.session_state["jump_to_modulo"] = "🧪 TradingView Pro"
                st.rerun()

            b_v1, b_v2 = st.columns(2)
            with b_v1:
                csv_v_out = df_v_view.to_csv(index=False).encode("utf-8")
                st.download_button(
                    label="📥 Esporta Classifica Verdetto (CSV)",
                    data=csv_v_out,
                    file_name=f"verdetto_quantitativo_{nome_pan_v.replace(' ', '_')}.csv",
                    mime="text/csv",
                    use_container_width=True
                )
            with b_v2:
                df_top_tg = st.session_state["v_scan_cache_df"]
                df_top_tg = df_top_tg[df_top_tg["Score"] >= 75].head(8)
                if st.button("📲 Invia Top Verdetti COMPRA su Telegram", use_container_width=True, key="v_btn_tg_scan"):
                    if df_top_tg.empty:
                        st.warning("⚠️ Nessun titolo con Score ≥ 75 da inviare su Telegram.")
                    else:
                        righe_tg_v = [f"🚦 <b>VERDETTO QUANTITATIVO ({nome_pan_v})</b>\n"]
                        for _, r_tvg in df_top_tg.iterrows():
                            tk_c_v = str(r_tvg["Ticker"]).replace(".MI", "").replace("-USD", "")
                            righe_tg_v.append(
                                f"🟢 <b>#{tk_c_v}</b> — Score: <b>{int(r_tvg['Score'])}/100</b> ({r_tvg['Regime (Hurst)']})\n"
                                f"   ▪️ Entry: <code>{r_tvg['Prezzo ($)']}$</code> | SL: <code>{r_tvg['Stop Loss ($)']}$</code> | TP: <code>{r_tvg['Take Profit ($)']}$</code>\n"
                                f"   ▪️ Taglia: <b>{r_tvg['Taglia (Pz)']} Pz</b> | CAGR: {r_tvg['CAGR (%)']}% | Prob. MC: {r_tvg['Prob. MC 20g']}\n"
                            )
                        if invia_messaggio_telegram_sbloccato(T_ID, "\n".join(righe_tg_v)):
                            st.success(f"✅ Inviati {len(df_top_tg)} segnali COMPRA su Telegram!")
                        else:
                            st.error("❌ Invio fallito: verifica TELEGRAM_TOKEN.")
        else:
            st.info("Nessun titolo ha raggiunto il Verdetto COMPRA (Score ≥ 75). Deseleziona la spunta per vedere tutti i titoli scansionati.")
# ==============================================================================
# TAB 08: DASHBOARD DRAWDOWN, RECOVERY RATE % & COMPARAZIONE MERCATI (PARTE 1/3)
# ==============================================================================
if scelta_modulo == "📊 Dashboard Drawdown & Recovery":

    st.subheader("📊 Dashboard Drawdown, Recovery Rate % & Comparazione Mercati")

    with st.expander("📖 Guida Operativa: Come Leggere il Recovery Rate % e Confrontare i Mercati", expanded=False):
        st.markdown("""
        * **Analisi Integrale Automatica:** Elabora **tutto lo storico disponibile (`MAX`)** su **tutti i titoli** di ciascun mercato selezionato.
        * **Recovery Rate % per Fascia Drawdown (`-10%` → `-80%`):** Misura quante volte un titolo, dopo aver toccato almeno quella soglia di perdita dai massimi, è riuscito a segnare un **nuovo massimo storico (ATH)** (barre verdi) rispetto agli episodi mai recuperati (barre rosse).
        * **Mappa Efficienza & Classifica Titoli:** Individua quali aziende hanno combinato il miglior rendimento composto (**CAGR %**) con il minor drawdown e la massima velocità di recupero.
        """)

    MERCATI_DISPONIBILI_DD = {
        "🇺🇸 USA — S&P 500": ("🇺🇸 USA", "S&P 500", "Tutte (500 titoli)"),
        "🇺🇸 USA — NASDAQ 100": ("🇺🇸 USA", "NASDAQ 100", "Large Cap (>10B)"),
        "🇺🇸 USA — NASDAQ Completo": ("🇺🇸 USA", "NASDAQ (Tutti / Tech)", "Large Cap (>10B)"),
        "🇺🇸 USA — NYSE": ("🇺🇸 USA", "NYSE (New York Stock Exchange)", "Large Cap (>10B)"),
        "🇮🇹 Italia — FTSE MIB": ("🇮🇹 Italia (Borsa Italiana)", "FTSE MIB", "Large Cap (>10B)"),
        "🇮🇹 Italia — Mid Cap": ("🇮🇹 Italia (Borsa Italiana)", "FTSE Italia Mid Cap", "Mid Cap (2B–10B)"),
        "🇮🇹 Italia — Tutte (.MI Completo)": ("🇮🇹 Italia (Borsa Italiana)", "Tutte (.MI Completo)", "Tutte le Cap"),
        "🇪🇺 Europa — EURO STOXX 50": ("🇪🇺 Europa", "EURO STOXX 50", "Large Cap (>10B)"),
        "🇪🇺 Europa — DAX 40": ("🇪🇺 Europa", "DAX 40 (Germania .DE)", "Large Cap (>10B)"),
        "🪙 Crypto — Top 30 (TOTAL 1 & 2)": ("🪙 Crypto", "TOTAL 1 & 2 (Top 30)", "Large Cap (>10B)"),
    }

    mercati_scelti = st.multiselect(
        "🌍 Seleziona i Mercati da Comparare (calcolo automatico su tutti i titoli e storico massimo):",
        options=list(MERCATI_DISPONIBILI_DD.keys()),
        default=[
            "🇺🇸 USA — S&P 500",
            "🇺🇸 USA — NASDAQ 100",
            "🇺🇸 USA — NASDAQ Completo",
            "🇺🇸 USA — NYSE"
        ],
        max_selections=5,
        key="ddr_mercati_multi"
    )
    ddr_per_val = "max"
    ddr_per_lbl = "Storico Massimo (Completo)"

    # ==========================================================================
    # TAB 08: DASHBOARD DRAWDOWN & RECOVERY RATE % (PARTE 2/3 - CALCOLO BATCH)
    # ==========================================================================
    @st.cache_data(ttl=1800, show_spinner=False)
    def _elabora_recovery_mercato(lista_tickers, periodo_yf):
        soglie_dd = [-80, -70, -60, -50, -40, -30, -20, -10]
        stats_soglie = {
            s: {"totale": 0, "recuperati": 0, "non_recuperati": 0, "titoli": set(), "giorni_rec": []}
            for s in soglie_dd
        }
        righe_titoli = []

        for i in range(0, len(lista_tickers), 30):
            blocco = lista_tickers[i:i + 30]
            try:
                raw_b = yf.download(
                    tickers=blocco,
                    period=periodo_yf,
                    interval="1d",
                    group_by="ticker",
                    auto_adjust=True,
                    threads=False,
                    progress=False
                )
            except Exception:
                continue

            for tk in blocco:
                try:
                    if isinstance(raw_b.columns, pd.MultiIndex):
                        if tk not in raw_b.columns.get_level_values(0):
                            continue
                        s_close = raw_b[tk]["Close"].astype(float).dropna()
                    else:
                        s_close = raw_b["Close"].astype(float).dropna()

                    if len(s_close) < 120:
                        continue

                    vals = s_close.values
                    rets = s_close.pct_change().dropna()
                    anni_eff = len(rets) / 252.0
                    cagr = (((vals[-1] / vals[0]) ** (1.0 / max(0.2, anni_eff))) - 1.0) * 100.0
                    vol_ann = float(rets.std() * np.sqrt(252.0) * 100.0)
                    sharpe = float((rets.mean() / rets.std()) * np.sqrt(252.0)) if rets.std() > 0 else 0.0

                    running_max = float(vals[0])
                    peak_i = 0
                    min_dd_ciclo = 0.0
                    max_dd_assoluto = 0.0
                    durate_rec_tk = []

                    for idx_k in range(1, len(vals)):
                        p_c = float(vals[idx_k])
                        if p_c >= running_max:
                            if min_dd_ciclo <= -0.10:
                                gg_rec = idx_k - peak_i
                                durate_rec_tk.append(gg_rec)
                                for s in soglie_dd:
                                    if min_dd_ciclo <= (s / 100.0):
                                        stats_soglie[s]["totale"] += 1
                                        stats_soglie[s]["recuperati"] += 1
                                        stats_soglie[s]["titoli"].add(tk)
                                        stats_soglie[s]["giorni_rec"].append(gg_rec)
                            running_max = p_c
                            peak_i = idx_k
                            min_dd_ciclo = 0.0
                        else:
                            dd_c = (p_c - running_max) / running_max
                            if dd_c < min_dd_ciclo:
                                min_dd_ciclo = dd_c
                            if dd_c < max_dd_assoluto:
                                max_dd_assoluto = dd_c

                    dd_attuale = ((float(vals[-1]) - running_max) / running_max) * 100.0
                    if min_dd_ciclo <= -0.10:
                        for s in soglie_dd:
                            if min_dd_ciclo <= (s / 100.0):
                                stats_soglie[s]["totale"] += 1
                                stats_soglie[s]["non_recuperati"] += 1
                                stats_soglie[s]["titoli"].add(tk)

                    righe_titoli.append({
                        "Ticker": tk.replace("-USD", ""),
                        "Ticker_Full": tk,
                        "Descrizione": _ottieni_descrizione_ticker(tk),
                        "Prezzo": round(float(vals[-1]), 2),
                        "CAGR %": round(cagr, 2),
                        "Volatilità %": round(vol_ann, 2),
                        "Sharpe": round(sharpe, 2),
                        "DD Attuale %": round(dd_attuale, 2),
                        "Max DD Storico %": round(max_dd_assoluto * 100.0, 2),
                        "Recupero Mediano (gg)": int(np.median(durate_rec_tk)) if durate_rec_tk else 0
                    })
                except Exception:
                    continue

        righe_fasce = []
        for s in soglie_dd:
            tot = stats_soglie[s]["totale"]
            rec = stats_soglie[s]["recuperati"]
            non_rec = stats_soglie[s]["non_recuperati"]
            rate = (rec / tot * 100.0) if tot > 0 else 0.0
            med_gg = int(np.median(stats_soglie[s]["giorni_rec"])) if stats_soglie[s]["giorni_rec"] else 0
            righe_fasce.append({
                "Soglia": f"{s}%",
                "Soglia_Num": s,
                "Episodi Totali": tot,
                "Titoli Coinvolti": len(stats_soglie[s]["titoli"]),
                "Recuperati": rec,
                "NON Recuperati": non_rec,
                "Recovery Rate %": round(rate, 1),
                "Recupero Mediano (gg)": med_gg
            })

        return pd.DataFrame(righe_titoli), pd.DataFrame(righe_fasce)

    if st.button("📊 Avvia Comparazione Multi-Mercato & Recovery Rate", type="primary", use_container_width=True, key="btn_run_ddr_multi"):
        if not mercati_scelti:
            st.error("❌ Seleziona almeno un mercato da analizzare.")
        else:
            archivio_mercati = {}
            barra_ddr = st.progress(0.0, text="Analisi comparativa dei listini in corso...")
            for idx_m, m_lbl in enumerate(mercati_scelti):
                barra_ddr.progress((idx_m + 1) / len(mercati_scelti), text=f"Elaborazione {m_lbl}...")
                mac, bor, cap = MERCATI_DISPONIBILI_DD[m_lbl]
                tk_str, _ = scarica_paniere_universale(mac, bor, cap)
                lista_tk = [t.strip().upper() for t in tk_str.split(",") if t.strip()]
                df_tk_m, df_fs_m = _elabora_recovery_mercato(tuple(lista_tk), ddr_per_val)
                archivio_mercati[m_lbl] = {"titoli": df_tk_m, "fasce": df_fs_m}
            barra_ddr.empty()
            st.session_state["ddr_archivio_cache"] = archivio_mercati
            st.session_state["ddr_periodo_usato"] = ddr_per_lbl
    # ==========================================================================
    # TAB 08: DASHBOARD DRAWDOWN & RECOVERY RATE % (PARTE 3/3 - GRAFICI & TAB)
    # ==========================================================================
    if "ddr_archivio_cache" in st.session_state and st.session_state["ddr_archivio_cache"]:
        archivio = st.session_state["ddr_archivio_cache"]
        per_usato = st.session_state.get("ddr_periodo_usato", "")

        # 1. TABELLA COMPARATIVA TRA TUTTI I MERCATI SELEZIONATI
        st.markdown(f"##### 🌍 Tabella Comparativa Diretta tra Mercati ({per_usato})")
        righe_comp_mkt = []
        fig_comp_rates = grp.Figure()

        for m_nome, dati_m in archivio.items():
            df_t_m = dati_m["titoli"]
            df_f_m = dati_m["fasce"]
            if df_t_m.empty or df_f_m.empty:
                continue

            rec_20 = float(df_f_m[df_f_m["Soglia_Num"] == -20]["Recovery Rate %"].iloc[0])
            rec_50 = float(df_f_m[df_f_m["Soglia_Num"] == -50]["Recovery Rate %"].iloc[0])
            rec_70 = float(df_f_m[df_f_m["Soglia_Num"] == -70]["Recovery Rate %"].iloc[0])

            righe_comp_mkt.append({
                "Mercato / Indice": m_nome,
                "Titoli Analizzati": len(df_t_m),
                "CAGR Mediano %": round(float(df_t_m["CAGR %"].median()), 2),
                "Sharpe Mediano": round(float(df_t_m["Sharpe"].median()), 2),
                "Max DD Mediano %": round(float(df_t_m["Max DD Storico %"].median()), 2),
                "DD Attuale Mediano %": round(float(df_t_m["DD Attuale %"].median()), 2),
                "Recovery Rate DD ≤ -20%": f"{rec_20:.1f}%",
                "Recovery Rate DD ≤ -50%": f"{rec_50:.1f}%",
                "Recovery Rate DD ≤ -70%": f"{rec_70:.1f}%",
                "Recupero Mediano (gg)": int(df_t_m["Recupero Mediano (gg)"].median())
            })

            fig_comp_rates.add_trace(grp.Scatter(
                x=df_f_m["Soglia"],
                y=df_f_m["Recovery Rate %"],
                mode="lines+markers",
                name=m_nome,
                line=dict(width=2.6),
                marker=dict(size=8)
            ))

        if righe_comp_mkt:
            st.dataframe(pd.DataFrame(righe_comp_mkt), use_container_width=True, hide_index=True)

            fig_comp_rates.update_layout(
                template="plotly_dark",
                title="Curva Comparativa Recovery Rate % per Fascia di Drawdown (-80% → -10%)",
                xaxis_title="Soglia Drawdown dal Massimo",
                yaxis_title="% Episodi Recuperati con Nuovo Massimo",
                yaxis=dict(range=[0, 105]),
                height=380,
                margin=dict(l=20, r=20, t=40, b=20),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
            )
            st.plotly_chart(fig_comp_rates, use_container_width=True, key="ddr_chart_comp_curves")

        st.markdown("---")

        # 2. SCHEDE DETTAGLIATE CON TAB DEDICATO PER CIASCUN MERCATO
        tabs_mkt = st.tabs(list(archivio.keys()))
        for m_nome, tab_m in zip(archivio.keys(), tabs_mkt):
            with tab_m:
                df_t_sub = archivio[m_nome]["titoli"]
                df_f_sub = archivio[m_nome]["fasce"]

                if df_t_sub.empty:
                    st.warning("Dati non disponibili per questo mercato.")
                    continue

                g_left, g_right = st.columns([1.15, 1.0])

                # Grafico A: Barre Impilate Recuperati / Non Recuperati + % Recovery Rate
                with g_left:
                    fig_rec_bar = make_subplots(specs=[[{"secondary_y": True}]])
                    fig_rec_bar.add_trace(
                        grp.Bar(
                            x=df_f_sub["Soglia"],
                            y=df_f_sub["Recuperati"],
                            name="✅ Recuperati (Nuovo ATH)",
                            marker_color="#22c55e",
                            text=df_f_sub["Recuperati"],
                            textposition="inside"
                        ),
                        secondary_y=False
                    )
                    fig_rec_bar.add_trace(
                        grp.Bar(
                            x=df_f_sub["Soglia"],
                            y=df_f_sub["NON Recuperati"],
                            name="❌ NON Recuperati",
                            marker_color="#ef4444",
                            text=df_f_sub["NON Recuperati"],
                            textposition="inside"
                        ),
                        secondary_y=False
                    )
                    fig_rec_bar.add_trace(
                        grp.Scatter(
                            x=df_f_sub["Soglia"],
                            y=df_f_sub["Recovery Rate %"],
                            mode="lines+markers+text",
                            name="% Recovery Rate",
                            line=dict(color="#f59e0b", width=3),
                            text=[f"{int(round(v))}%" for v in df_f_sub["Recovery Rate %"]],
                            textposition="top center",
                            textfont=dict(color="#fbbf24", size=11, weight="bold")
                        ),
                        secondary_y=True
                    )
                    fig_rec_bar.update_layout(
                        template="plotly_dark",
                        barmode="stack",
                        title=f"Recovery Storico per Fascia Drawdown — {m_nome}",
                        height=440,
                        margin=dict(l=15, r=15, t=40, b=20),
                        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0)
                    )
                    fig_rec_bar.update_yaxes(title_text="Numero Episodi", secondary_y=False)
                    fig_rec_bar.update_yaxes(title_text="% Recovery Rate", range=[0, 110], secondary_y=True, showgrid=False)
                    st.plotly_chart(fig_rec_bar, use_container_width=True, key=f"ddr_bar_{m_nome}")

                # Grafico B: Mappa Efficienza CAGR vs Max Drawdown dei Singoli Titoli
                with g_right:
                    fig_scat_m = grp.Figure()
                    fig_scat_m.add_trace(grp.Scatter(
                        x=df_t_sub["Max DD Storico %"].abs(),
                        y=df_t_sub["CAGR %"],
                        mode="markers+text",
                        text=df_t_sub["Ticker"],
                        textposition="top center",
                        textfont=dict(size=9, color="#cbd5e1"),
                        marker=dict(
                            size=10,
                            color=df_t_sub["Sharpe"],
                            colorscale="Viridis",
                            showscale=True,
                            colorbar=dict(title="Sharpe")
                        ),
                        hovertemplate="<b>%{text}</b><br>Max DD: -%{x:.1f}%<br>CAGR: %{y:.1f}%<extra></extra>"
                    ))
                    fig_scat_m.update_layout(
                        template="plotly_dark",
                        title=f"Resilienza Titoli: Max Drawdown % vs CAGR % — {m_nome}",
                        xaxis_title="Profondità Max Drawdown Assoluto (%)",
                        yaxis_title="Rendimento Annuo Composto CAGR (%)",
                        height=440,
                        margin=dict(l=15, r=15, t=40, b=20)
                    )
                    st.plotly_chart(fig_scat_m, use_container_width=True, key=f"ddr_scat_{m_nome}")

                # Tabella Dettaglio Fasce + Classifica Titoli
                st.markdown("##### 📋 Tabella Recovery Rate % per Soglia Drawdown")
                st.dataframe(df_f_sub.drop(columns=["Soglia_Num"]), use_container_width=True, hide_index=True)

                st.markdown(f"##### 🏆 Classifica Titoli {m_nome} (Clicca su una riga per aprire il grafico su TradingView Pro)")
                df_t_sorted = df_t_sub.sort_values(by="Sharpe", ascending=False).reset_index(drop=True)
                ev_m_tab = st.dataframe(
                    df_t_sorted.drop(columns=["Ticker_Full"]),
                    use_container_width=True,
                    hide_index=True,
                    on_select="rerun",
                    selection_mode="single-row",
                    key=f"ddr_df_tk_{m_nome}"
                )

                sel_m_r = ev_m_tab.get("selection", {}).get("rows", []) if isinstance(ev_m_tab, dict) else getattr(ev_m_tab.selection, "rows", [])
                if len(sel_m_r) > 0 and sel_m_r[0] < len(df_t_sorted):
                    tk_jump_m = str(df_t_sorted.iloc[sel_m_r[0]]["Ticker_Full"])
                    st.session_state["tv_test_tk"] = tk_jump_m
                    st.session_state["menu_navigazione_moduli"] = "🧪 TradingView Pro"
                    st.session_state["jump_to_modulo"] = "🧪 TradingView Pro"
                    st.rerun()
# ==============================================================================
# MODULO: SCANNER QUANTITATIVO 8-PILASTRI — BLOCCO 2/9 (GUIDA OPERATIVA)
# ==============================================================================
if scelta_modulo == "🧭 Scanner Quantitativo 8-Pilastri":

    st.subheader("🧭 Scanner Quantitativo 8-Pilastri — Verdetto Unificato & Radiografia Completa")

    with st.expander("📖 Guida Operativa: Come Funzionano gli 8 Pilastri (Score 0–100) & Gestione Trade", expanded=True):
        st.markdown("""
        ### 🎯 Obiettivo del Motore Unificato
        Fonde i **5 studi di forza strutturale** con i **test statistici e volumetrici del Semaforo Quantitativo** su tutti i panieri (Azioni, Indici, Futures e Crypto). Cliccando su **qualsiasi riga della tabella** (promossa o scartata), si apre in basso lo **studio completo con tutti i grafici**.

        ---

        ### 🧠 I 3 Macro-Gruppi e gli 8 Pilastri (Totale 100 Punti)
        * **A. FORZA & LEADERSHIP (35 pt):**
          1. **🏔️ Nuovi Massimi (ATH) & Forza Relativa 3M (15 pt):** Conta i nuovi massimi dell'ultimo anno e la sovraperformance rispetto al benchmark (`SPY`, `FTSEMIB.MI` o `BTC-USD`).
          2. **🔺 Triangolo PAC 36 Mesi (10 pt):** Calcola l'IRR annuo di un Piano di Accumulo mensile negli ultimi 3 anni per certificare la tenuta nel tempo.
          3. **📏 Distanza % dalla SMA 200 (10 pt):** Valuta l'estensione dalla media a 200 giorni (trend ordinato `0% / +35%` oppure ipervenduto `-5% / -35%` in base all'approccio).
        * **B. VOLUMI & MICROSTRUTTURA (30 pt):**
          4. **📊 Triple-POC (Storico 5Y & Recente 90g) (15 pt):** Verifica che il prezzo sia sopra i principali nodi volumetrici istituzionali (supporto sotto i prezzi).
          5. **🔬 Esponente di Hurst (126g) (15 pt):** Distingue **Trend Stabile** (`H > 0.55`, `15 pt`), **Mean-Reversion** (`H < 0.45`, `12 pt`) o **Rumore** (`5 pt`).
        * **C. RISCHIO & STATISTICA (35 pt):**
          6. **🔀 Shuffle Test & Ergodicità / Kelly (15 pt):** Mescola i rendimenti storici (permutazione Monte Carlo) e calcola l'Indice di Ergodicità per verificare che la crescita non sia casuale né erosa dalla volatilità.
          7. **⚡ Volatilità 30g, Drawdown & Poisson (10 pt):** Controlla che il calo dall'ATH sia gestibile e che la volatilità sia ordinata o in rientro da un cluster di panico.
          8. **🎲 Monte Carlo VaR 95% vs Stop Loss (10 pt):** Simula 400 scenari a 20 giorni per verificare che la probabilità rialzista sia favorevole e il VaR 95% sia coerente con lo Stop Loss (`1.5x ATR`).

        ---

        ### 🚦 Verdetto & Livelli Automatici
        * **🟢 ENTRA A MERCATO (Score ≥ 75/100):** Titolo forte, sopra i volumi istituzionali e statisticamente robusto.
        * **🟡 ATTENDI CONFERMA (Score 55–74/100):** Buona struttura ma manca ancora 1–2 conferme (es. volumi o volatilità).
        * **🔴 NON ENTRARE (Score < 55/100):** Asset debole, rumoroso o ad alto rischio coda.
        """)
    # ==========================================================================
    # MODULO: SCANNER QUANTITATIVO 8-PILASTRI — BLOCCO 3/9 (CONTROLLI & HELPER)
    # ==========================================================================
    s8_c1, s8_c2, s8_c3 = st.columns(3)
    with s8_c1:
        s8_macro = st.selectbox("1️⃣ Macro Mercato:", list(GERARCHIA_MERCATI.keys()), key="s8_macro_sel")
    with s8_c2:
        s8_borse = list(GERARCHIA_MERCATI[s8_macro].keys())
        s8_borsa = st.selectbox("2️⃣ Borsa / Indice / Crypto:", s8_borse, key=f"s8_borsa_{s8_macro}")
    with s8_c3:
        s8_caps = GERARCHIA_MERCATI[s8_macro][s8_borsa]
        s8_cap = st.selectbox("3️⃣ Categoria / Cap:", s8_caps, key=f"s8_cap_{s8_macro}_{s8_borsa}")

    s8_tickers_str, s8_fonte = scarica_paniere_universale(s8_macro, s8_borsa, s8_cap)
    st.caption(f"📌 **{s8_macro} — {s8_borsa} ({s8_cap})** | {s8_fonte}")

    p8_c1, p8_c2, p8_c3, p8_c4 = st.columns(4)
    with p8_c1:
        s8_approccio = st.selectbox("Approccio Operativo:", ["🔄 Bilanciato (Trend + Dip)", "🚀 Solo Forza & Nuovi Massimi (ATH)", "📉 Solo Ritracciamenti (Sotto SMA200)"], index=0, key="s8_approccio_sel")
    with p8_c2:
        s8_max_tk = st.slider("Max Titoli da Scansionare:", min_value=10, max_value=200, value=35, step=5, key="s8_max_tk_sl")
    with p8_c3:
        s8_capitale = st.number_input("Capitale Operativo ($/€):", min_value=500, value=10000, step=500, key="s8_cap_in")
    with p8_c4:
        s8_rischio_pct = st.slider("Rischio per Trade (%):", min_value=0.5, max_value=3.0, value=1.0, step=0.25, key="s8_risk_sl")

    s8_custom_tk = st.text_input("Ticker specifici opzionali (vuoto = tutto il paniere):", value="", placeholder="Es: NVDA, AAPL, ENEL.MI, BTC-USD, ETH-USD", key="s8_custom_tk_in").strip().upper()
    s8_anti_gap = st.checkbox(
        "🛡️ Controllo Anti-Gap Earnings (Penalizza e blocca ingresso se trimestrale < 12 giorni)",
        value=True,
        key="s8_chk_antigap"
    )

    @st.cache_data(ttl=21600, show_spinner=False)
    def _check_earnings_s8(tk_sym):
        if any(x in tk_sym for x in ["-USD", "=F", "=X", "^"]):
            return 999, "⚪ N/A"
        try:
            ed = yf.Ticker(tk_sym).get_earnings_dates(limit=6)
            if ed is None or ed.empty:
                return 999, "⚪ N/D"
            ed_idx = pd.to_datetime(ed.index).tz_localize(None)
            oggi = pd.Timestamp.now().tz_localize(None)
            fut = ed_idx[ed_idx >= oggi]
            if len(fut) > 0:
                gg = int((fut.min() - oggi).days)
                if gg <= 12:
                    return gg, f"🚨 TRA {gg}g ({fut.min().strftime('%d/%m')})"
                return gg, f"✅ Tra {gg}g ({fut.min().strftime('%d/%m')})"
        except Exception:
            pass
        return 999, "⚪ N/D"

    def _irr_pac_s8(prezzi_mensili, rata=500.0):
        if len(prezzi_mensili) < 6 or prezzi_mensili[-1] <= 0:
            return 0.0
        flussi = [-rata] * len(prezzi_mensili) + [float(np.sum(rata / prezzi_mensili)) * float(prezzi_mensili[-1])]
        basso, alto, medio = -0.08, 0.25, 0.0
        for _ in range(50):
            medio = (basso + alto) / 2.0
            npv = sum(cf / ((1.0 + medio) ** t) for t, cf in enumerate(flussi))
            if abs(npv) < 1e-4:
                break
            basso, alto = (medio, alto) if npv > 0 else (basso, medio)
        return float(np.clip(((1.0 + medio) ** 12 - 1.0) * 100.0, -99.0, 250.0))

    def _hurst_veloce_s8(log_p):
        if len(log_p) < 40:
            return 0.50
        lags = range(10, min(35, len(log_p) // 2))
        tau = [max(1e-8, float(np.std(log_p[lg:] - log_p[:-lg]))) for lg in lags]
        return float(np.clip(np.polyfit(np.log(list(lags)), np.log(tau), 1)[0] * 2.0, 0.05, 0.95)) if len(tau) >= 5 else 0.50
    # ==========================================================================
    # MODULO: SCANNER QUANTITATIVO 8-PILASTRI — BLOCCO 4/9 (PILASTRI 1, 2, 3)
    # ==========================================================================
    if st.button("🧭 Avvia Scansione Unificata 8-Pilastri", type="primary", use_container_width=True, key="s8_btn_run"):
        lista_target_s8 = [t.strip().upper() for t in s8_custom_tk.split(",") if t.strip()] if s8_custom_tk else [t.strip().upper() for t in s8_tickers_str.split(",") if t.strip()][:s8_max_tk]
        if not lista_target_s8:
            st.error("❌ Nessun ticker valido da analizzare.")
            st.stop()

        bench_s8 = "BTC-USD" if "Crypto" in s8_macro else ("FTSEMIB.MI" if "Italia" in s8_macro else "SPY")
        rischio_usd_s8 = float(s8_capitale) * (float(s8_rischio_pct) / 100.0)
        rng_s8 = np.random.default_rng(seed=42)
        risultati_s8 = []

        with st.spinner(f"Elaborazione degli 8 studi quantitativi su {len(lista_target_s8)} asset (Benchmark: {bench_s8})..."):
            df_bm_s8 = yf.download(tickers=bench_s8, period="3y", interval="1d", auto_adjust=True, multi_level_index=False, progress=False)
            bm_close_s8 = df_bm_s8["Close"].astype(float).dropna() if (df_bm_s8 is not None and not df_bm_s8.empty) else pd.Series(dtype=float)

            barra_s8 = st.progress(0.0)
            for i in range(0, len(lista_target_s8), 25):
                blocco = lista_target_s8[i:i + 25]
                barra_s8.progress(min(1.0, (i + len(blocco)) / len(lista_target_s8)))
                try:
                    df_batch_s8 = yf.download(tickers=blocco, period="5y", interval="1d", group_by="ticker", auto_adjust=False, threads=False, progress=False)
                except Exception:
                    continue

                for tk in blocco:
                    try:
                        df_t = df_batch_s8[tk].dropna(subset=["Close", "High", "Low", "Volume"]) if isinstance(df_batch_s8.columns, pd.MultiIndex) else df_batch_s8.dropna(subset=["Close", "High", "Low", "Volume"])
                        if len(df_t) < 260:
                            continue

                        c_s, h_s, l_s = df_t["Close"].astype(float), df_t["High"].astype(float), df_t["Low"].astype(float)
                        p_now = float(c_s.iloc[-1])
                        dec = 4 if ("-USD" in tk or "=X" in tk) else 2

                        # PILASTRO 1: Nuovi Massimi ATH (1Y) & Forza Relativa 3M (Max 15 pt)
                        c_1y = c_s.tail(252)
                        nuovi_max_1y = int(((c_1y >= c_1y.cummax()) & (c_1y > c_1y.shift(1).fillna(0))).sum())
                        rs_3m = 0.0
                        if not bm_close_s8.empty and tk != bench_s8:
                            bm_al = bm_close_s8.reindex(c_s.index).ffill().bfill()
                            if len(bm_al) >= 64 and float(bm_al.iloc[-64]) > 0:
                                rs_3m = round(float(((c_s.iloc[-1] / c_s.iloc[-64] - 1.0) - (bm_al.iloc[-1] / bm_al.iloc[-64] - 1.0)) * 100.0), 2)
                        pt_1_ath = (9 if nuovi_max_1y >= 15 else (5 if nuovi_max_1y >= 5 else 0)) + (6 if rs_3m > 0 else 0)

                        # PILASTRO 2: Triangolo PAC 36 Mesi (Max 10 pt)
                        irr_pac_3y = _irr_pac_s8(c_s.resample("ME").last().dropna().tail(36).values, rata=500.0)
                        pt_2_pac = 10 if irr_pac_3y >= 10.0 else (6 if irr_pac_3y > 0.0 else 0)

                        # PILASTRO 3: Distanza % dalla SMA 200 (Max 10 pt)
                        sma200 = float(c_s.rolling(200).mean().iloc[-1])
                        dist_sma200 = ((p_now - sma200) / sma200) * 100.0 if sma200 > 0 else 0.0
                        if "Ritracciamenti" in s8_approccio:
                            pt_3_sma = 10 if -35.0 <= dist_sma200 <= -5.0 else (5 if dist_sma200 < 0 else 0)
                        elif "Massimi" in s8_approccio:
                            pt_3_sma = 10 if 0.0 <= dist_sma200 <= 35.0 else (5 if dist_sma200 > 35.0 else 0)
                        else:
                            pt_3_sma = 10 if ((0.0 <= dist_sma200 <= 30.0) or (-25.0 <= dist_sma200 <= -5.0)) else (5 if dist_sma200 > -35.0 else 0)
                        # ======================================================
                        # MODULO: SCANNER QUANTITATIVO 8-PILASTRI — BLOCCO 5/9
                        # ======================================================
                        # PILASTRO 4: Triple-POC Storico & Recente 90g (Max 15 pt)
                        poc_st, _, _, _, _ = calc_vp(df_t, div=70)
                        poc_90, _, _, _, _ = calc_vp(df_t.tail(90), div=50)
                        sopra_st = (poc_st is not None) and (p_now >= poc_st)
                        sopra_90 = (poc_90 is not None) and (p_now >= poc_90)
                        pt_4_poc = 15 if (sopra_st and sopra_90) else (8 if (sopra_st or sopra_90) else 0)
                        lbl_poc = "🟢 Sopra Entrambi" if (sopra_st and sopra_90) else ("🟡 Sopra 1 POC" if (sopra_st or sopra_90) else "🔴 Sotto i POC")

                        # PILASTRO 5: Microstruttura — Esponente di Hurst 126g (Max 15 pt)
                        hurst_v = _hurst_veloce_s8(np.log(c_s.tail(126).values))
                        pt_5_hurst = 15 if hurst_v > 0.55 else (12 if hurst_v < 0.45 else 5)
                        lbl_micro = f"🚀 Trend (H={hurst_v:.2f})" if hurst_v > 0.55 else (f"🔄 MeanRev (H={hurst_v:.2f})" if hurst_v < 0.45 else f"🎲 Nervoso (H={hurst_v:.2f})")

                        # PILASTRO 6: Shuffle Drift & Indice di Ergodicità / Kelly (Max 15 pt)
                        lr_arr = np.log(c_s / c_s.shift(1)).dropna().values
                        cagr_ann = ((p_now / float(c_s.iloc[0])) ** (252.0 / len(lr_arr)) - 1.0) * 100.0
                        _, pv_drift = stats.ttest_1samp(lr_arr, 0.0)
                        mu_a, var_a = float(np.mean(lr_arr)) * 252.0, (float(np.std(lr_arr)) ** 2) * 252.0
                        g_erg = (mu_a - 0.5 * var_a) * 100.0
                        erg_idx = (g_erg / (mu_a * 100.0)) if mu_a > 0 else 0.0
                        half_kelly = max(0.0, (mu_a / var_a) * 0.5) if var_a > 0 else 0.0
                        pt_6_erg = (8 if (cagr_ann > 0 and pv_drift < 0.05) else (4 if cagr_ann > 0 else 0)) + (7 if (erg_idx >= 0.50 and g_erg > 0) else (3 if g_erg > 0 else 0))

                        # PILASTRO 7: Volatilità 30g, Drawdown & Cluster Poisson (Max 10 pt)
                        vol_30d = pd.Series(lr_arr).rolling(30).std() * np.sqrt(252) * 100.0
                        vol_now = float(vol_30d.iloc[-1])
                        dd_ath = ((p_now - float(h_s.max())) / float(h_s.max())) * 100.0
                        sog_c = float(np.mean(lr_arr)) - 2.0 * float(np.std(lr_arr))
                        isc = (lr_arr <= sog_c).astype(int)
                        kc = int(np.sum(isc[-20:]))
                        pvp = float(1.0 - stats.poisson.cdf(kc - 1, mu=max(1e-6, float(np.mean(isc)) * 20))) if kc > 0 else 1.0
                        pt_7_vol = (5 if dd_ath >= -50.0 else 0) + (5 if (float(vol_30d.diff(7).iloc[-1]) < 0 or vol_now < 45.0 or (pvp < 0.05 and p_now > float(c_s.iloc[-2]))) else 0)

                        # PILASTRO 8: Monte Carlo VaR 95% vs Stop Loss ATR (Max 10 pt)
                        tr = pd.concat([h_s - l_s, (h_s - c_s.shift(1)).abs(), (l_s - c_s.shift(1)).abs()], axis=1).max(axis=1)
                        atr_14 = float(tr.rolling(14).mean().bfill().iloc[-1])
                        sl_p = max(0.0001, p_now - 1.5 * atr_14)
                        tp_p = p_now + 3.0 * atr_14
                        dist_sl_pct = ((p_now - sl_p) / p_now) * 100.0

                        sim_20 = rng_s8.choice(lr_arr, size=(20, 400), replace=True)
                        pend_20 = p_now * np.exp(np.sum(sim_20, axis=0))
                        pup_20 = float(np.mean(pend_20 > p_now) * 100.0)
                        var95_20 = float(np.percentile(((pend_20 - p_now) / p_now) * 100.0, 5))
                        pt_8_mc = 10 if (pup_20 >= 53.0 and abs(var95_20) <= dist_sl_pct * 2.3) else (5 if pup_20 >= 50.0 else 0)

                        # Controllo Anti-Gap Earnings (< 12 giorni)
                        gg_earn_s8, lbl_earn_s8 = _check_earnings_s8(tk)
                        penalita_gap = -20 if (s8_anti_gap and gg_earn_s8 <= 12) else 0

                        score_tot = max(0, pt_1_ath + pt_2_pac + pt_3_sma + pt_4_poc + pt_5_hurst + pt_6_erg + pt_7_vol + pt_8_mc + penalita_gap)
                        if ("Massimi" in s8_approccio and nuovi_max_1y < 5) or ("Ritracciamenti" in s8_approccio and dist_sma200 > 0):
                            score_tot = min(score_tot, 55)

                        pezzi = rischio_usd_s8 / max(0.0001, p_now - sl_p)
                        if s8_anti_gap and gg_earn_s8 <= 12:
                            verdetto = "🚨 RISCHIO EARNINGS"
                        elif score_tot >= 75:
                            verdetto = "🟢 ENTRA A MERCATO"
                        elif score_tot >= 55:
                            verdetto = "🟡 ATTENDI CONFERMA"
                        else:
                            verdetto = "🔴 NON ENTRARE"

                        risultati_s8.append({
                            "Ticker": tk, "Verdetto": verdetto, "Score": score_tot,
                            "Prossimi Earnings": lbl_earn_s8,
                            "Prezzo": round(p_now, dec), "Stop Loss": round(sl_p, dec),
                            "Take Profit": round(tp_p, dec), "Taglia (Pz)": round(pezzi, 2),
                            "1. ATH 1Y / RS 3M": f"{nuovi_max_1y} ATH | {rs_3m:+.1f}%",
                            "2. PAC 3Y %": round(irr_pac_3y, 1),
                            "3. Dist SMA200 %": round(dist_sma200, 1),
                            "4. Triple-POC": lbl_poc,
                            "5. Microstruttura": lbl_micro,
                            "6. Ergodicità / Kelly": f"{erg_idx:.2f} | {half_kelly:.2f}x",
                            "7. Vol 30g / DD": f"{vol_now:.1f}% / {dd_ath:.1f}%",
                            "8. MC ProbUp / VaR95": f"{pup_20:.0f}% | {var95_20:.1f}%",
                            "_scores": [pt_1_ath, pt_2_pac, pt_3_sma, pt_4_poc, pt_5_hurst, pt_6_erg, pt_7_vol, pt_8_mc]
                        })

                    except Exception:
                        continue
            barra_s8.empty()

        if risultati_s8:
            st.session_state["df_scanner_8p_cache"] = pd.DataFrame(risultati_s8).sort_values(by="Score", ascending=False).reset_index(drop=True)
            st.session_state["s8_paniere_lbl"] = f"{s8_macro} — {s8_borsa}"
        else:
            st.warning("⚠️ Nessun titolo elaborato con storico sufficiente.")
    # ==========================================================================
    # MODULO: SCANNER QUANTITATIVO 8-PILASTRI — BLOCCO 6/9 (TABELLA & AZIONI)
    # ==========================================================================
    if "df_scanner_8p_cache" in st.session_state and not st.session_state["df_scanner_8p_cache"].empty:
        df_full_8 = st.session_state["df_scanner_8p_cache"].copy()

        f_v1, f_v2 = st.columns([1.4, 2.6])
        with f_v1:
            solo_entra_s8 = st.checkbox("🟢 Mostra solo 'ENTRA A MERCATO' (Score ≥ 75)", value=False, key="s8_chk_solo_entra")
        with f_v2:
            n_entra_s8 = int((df_full_8["Score"] >= 75).sum())
            n_attendi_s8 = int(((df_full_8["Score"] >= 55) & (df_full_8["Score"] < 75)).sum())
            st.info(f"📊 **{st.session_state.get('s8_paniere_lbl', '')}:** 🟢 **{n_entra_s8}** Entra | 🟡 **{n_attendi_s8}** Attendi | 🔴 **{len(df_full_8) - n_entra_s8 - n_attendi_s8}** Non Entrare")

        if solo_entra_s8:
            df_full_8 = df_full_8[df_full_8["Score"] >= 75].reset_index(drop=True)

        cols_show_8 = [c for c in df_full_8.columns if c != "_scores"]
        st.caption("💡 Clicca su **qualsiasi riga della tabella** (buona o scartata) per aprire qui sotto la **Radiografia Completa degli 8 Pilastri**.")
        ev_s8 = st.dataframe(df_full_8[cols_show_8], use_container_width=True, hide_index=True, on_select="rerun", selection_mode="single-row", key="scanner_8p_tabella_interattiva")
        sel_s8 = ev_s8.get("selection", {}).get("rows", []) if isinstance(ev_s8, dict) else getattr(ev_s8.selection, "rows", [])

        act_s8_1, act_s8_2, act_s8_3 = st.columns(3)
        with act_s8_1:
            st.download_button("📥 Esporta Classifica 8-Pilastri (CSV)", data=df_full_8[cols_show_8].to_csv(index=False).encode("utf-8"), file_name="scanner_8_pilastri.csv", mime="text/csv", use_container_width=True)
        with act_s8_2:
            if len(sel_s8) > 0 and sel_s8[0] < len(df_full_8):
                tk_jump_s8 = str(df_full_8.iloc[sel_s8[0]]["Ticker"])
                def _apri_s8_tv(sim_s8=tk_jump_s8):
                    st.session_state["tv_test_tk"] = sim_s8
                    st.session_state["menu_navigazione_moduli"] = "🧪 TradingView Pro"
                    st.session_state["jump_to_modulo"] = "🧪 TradingView Pro"
                st.button(f"🧪 Apri {tk_jump_s8} su TradingView Pro", type="primary", use_container_width=True, on_click=_apri_s8_tv)
            else:
                st.button("🧪 Clicca una riga per TradingView Pro", disabled=True, use_container_width=True)
        with act_s8_3:
            df_top_entra_s8 = st.session_state["df_scanner_8p_cache"][st.session_state["df_scanner_8p_cache"]["Score"] >= 75].head(10)
            if st.button("📲 Invia Segnali 'ENTRA' su Telegram", use_container_width=True, key="s8_btn_tg"):
                if not df_top_entra_s8.empty:
                    righe_tg_s8 = [f"🧭 <b>SCANNER 8-PILASTRI ({st.session_state.get('s8_paniere_lbl', '')})</b>\n"]
                    for _, r_s8 in df_top_entra_s8.iterrows():
                        righe_tg_s8.append(f"🟢 <b>#{str(r_s8['Ticker']).replace('.MI','').replace('-USD','')}</b> ({int(r_s8['Score'])}/100) | Entry: <code>{r_s8['Prezzo']}</code> | SL: <code>{r_s8['Stop Loss']}</code> | TP: <code>{r_s8['Take Profit']}</code>")
                    if invia_messaggio_telegram_sbloccato(T_ID, "\n".join(righe_tg_s8)):
                        st.success(f"✅ Inviati {len(df_top_entra_s8)} segnali su Telegram!")
        # ======================================================================
        # MODULO: SCANNER QUANTITATIVO 8-PILASTRI — BLOCCO 7/9 (DIAGNOSI TITOLO)
        # ======================================================================
        if not df_full_8.empty:
            idx_focus_s8 = sel_s8[0] if (len(sel_s8) > 0 and sel_s8[0] < len(df_full_8)) else 0
            riga_s8 = df_full_8.iloc[idx_focus_s8]
            tk_det = str(riga_s8["Ticker"])
            dec_det = 4 if ("-USD" in tk_det or "=X" in tk_det) else 2
            bench_det = "BTC-USD" if "-USD" in tk_det else ("FTSEMIB.MI" if ".MI" in tk_det else "SPY")

            st.markdown("---")
            st.markdown(f"### 🔍 Radiografia Completa degli 8 Pilastri: **{tk_det}** ({riga_s8['Verdetto']} — Score: **{riga_s8['Score']}/100**)")
            if "🚨" in str(riga_s8.get("Prossimi Earnings", "")):
                st.error(f"🚨 **ALLARME ANTI-GAP TRIMESTRALE ({tk_det}):** Prossimi Earnings **{riga_s8['Prossimi Earnings']}**. Ingresso swing bloccato per evitare rischio gap overnight!")

            with st.spinner(f"Elaborazione completa degli 8 studi per {tk_det} (Benchmark: {bench_det})..."):
                df_det_s8 = yf.download(tickers=tk_det, period="5y", interval="1d", auto_adjust=False, multi_level_index=False, progress=False)
                df_bm_det = yf.download(tickers=bench_det, period="3y", interval="1d", auto_adjust=True, multi_level_index=False, progress=False)

            if df_det_s8 is not None and len(df_det_s8) >= 210:
                df_det_s8.columns = [str(c).strip() for c in df_det_s8.columns]
                c_d = df_det_s8["Close"].astype(float).dropna()
                h_d = df_det_s8["High"].astype(float).reindex(c_d.index).ffill()
                c_plot_d = c_d.tail(504)

                poc_st_d, _, _, _, _ = calc_vp(df_det_s8, div=90)
                poc_90_d, _, _, _, _ = calc_vp(df_det_s8.tail(90), div=60)
                log_r_d = np.log(c_d / c_d.shift(1)).dropna()
                vol30_d = (log_r_d.rolling(30).std() * np.sqrt(252) * 100.0).reindex(c_plot_d.index)
                dd_series_d = (((c_d - h_d.cummax()) / h_d.cummax()) * 100.0).reindex(c_plot_d.index)
                sma200_d = c_d.rolling(200).mean()
                dist_sma_d = (((c_d - sma200_d) / sma200_d) * 100.0).reindex(c_plot_d.index)

                lp_arr = np.log(c_d.tail(630).values)
                s_hurst_d = pd.Series([_hurst_veloce_s8(lp_arr[k_h : k_h + 126]) if len(lp_arr[k_h : k_h + 126]) >= 60 else 0.50 for k_h in range(len(c_plot_d))], index=c_plot_d.index)

                c_m_36 = c_d.resample("ME").last().dropna().tail(36)
                valore_pac_s = pd.Series(np.cumsum(500.0 / c_m_36.values) * c_m_36.values, index=c_m_36.index)
                versato_pac_s = pd.Series(np.arange(1, len(c_m_36) + 1) * 500.0, index=c_m_36.index)

                is_ath_d = ((c_d >= c_d.cummax()) & (c_d > c_d.shift(1).fillna(0))).reindex(c_plot_d.index).fillna(False)
                rs_line_d = pd.Series(100.0, index=c_plot_d.index)
                if df_bm_det is not None and not df_bm_det.empty and tk_det != bench_det:
                    df_bm_det.columns = [str(c).strip() for c in df_bm_det.columns]
                    bm_al_d = df_bm_det["Close"].astype(float).reindex(c_plot_d.index).ffill().bfill()
                    if len(bm_al_d) > 0 and float(bm_al_d.iloc[0]) > 0:
                        rs_raw = c_plot_d / bm_al_d.replace(0, np.nan)
                        rs_line_d = (rs_raw / float(rs_raw.iloc[0])) * 100.0

                col_spieg, col_radar = st.columns([1.45, 1.0])
                with col_spieg:
                    st.markdown("##### 📋 Diagnosi Completa degli 8 Pilastri:")
                    st.markdown(f"""
                    * **1️⃣ ATH & Forza Relativa (`{riga_s8['1. ATH 1Y / RS 3M']}`):** Leadership contro `{bench_det}`.
                    * **2️⃣ PAC 36 Mesi (`IRR: {riga_s8['2. PAC 3Y %']:+.1f}%`):** Valore `{float(valore_pac_s.iloc[-1]):,.0f}$` su `{float(versato_pac_s.iloc[-1]):,.0f}$` versati.
                    * **3️⃣ Distanza SMA 200 (`{riga_s8['3. Dist SMA200 %']:+.1f}%`):** Prezzo `{riga_s8['Prezzo']}` vs SMA 200 `{float(sma200_d.iloc[-1]):.{dec_det}f}`.
                    * **4️⃣ Triple-POC (`{riga_s8['4. Triple-POC']}`):** POC 5Y: `{poc_st_d:.{dec_det}f}` | POC 90g: `{poc_90_d:.{dec_det}f}`.
                    * **5️⃣ Microstruttura (`{riga_s8['5. Microstruttura']}`):** Hurst `> 0.55` trend, `< 0.45` mean-reversion.
                    * **6️⃣ Ergodicità / Kelly (`{riga_s8['6. Ergodicità / Kelly']}`):** Qualità crescita composta e leva ottimale.
                    * **7️⃣ Volatilità 30g & Drawdown (`{riga_s8['7. Vol 30g / DD']}`):** Controllo stress e panico.
                    * **8️⃣ Monte Carlo 20g (`{riga_s8['8. MC ProbUp / VaR95']}`):** Probabilità rialzo e VaR 95%.
                    """)
                    if "ENTRA" in str(riga_s8["Verdetto"]):
                        st.success(f"✅ **PERCHÉ ENTRARE:** Entry: **{riga_s8['Prezzo']}** | 🛑 SL: **{riga_s8['Stop Loss']}** | 🏁 TP: **{riga_s8['Take Profit']}** | Taglia: **{riga_s8['Taglia (Pz)']} Pz**")
                    elif "ATTENDI" in str(riga_s8["Verdetto"]):
                        st.warning(f"⏳ **PERCHÉ ATTENDERE:** Struttura valida ma manca qualche conferma. Entry: **{riga_s8['Prezzo']}** | SL: **{riga_s8['Stop Loss']}** | TP: **{riga_s8['Take Profit']}**")
                    else:
                        st.error(f"🛑 **PERCHÉ NON ENTRARE:** Score insufficiente ({riga_s8['Score']}/100) su volumi, trend o rischio statistico.")
               
                    st.button(
                        f"🇮🇹 Precompila Ticket FinecoX ({tk_det} — {riga_s8['Taglia (Pz)']} Pz)",
                        type="primary",
                        use_container_width=True,
                        key=f"s8_oms_{tk_det}",
                        on_click=lambda s=riga_s8: invia_a_oms_finecox(
                            s["Ticker"], s["Prezzo"], s["Stop Loss"], s["Take Profit"], s["Taglia (Pz)"], "BUY (Long)"
                        )
                    )
                        
                # ==============================================================
                # MODULO: SCANNER QUANTITATIVO 8-PILASTRI — BLOCCO 8/9 (GRAFICI 1)
                # ==============================================================
                with col_radar:
                    sc_raw = riga_s8["_scores"]
                    max_p = [15, 10, 10, 15, 15, 15, 10, 10]
                    vals_8 = [round((v / m) * 100, 1) for v, m in zip(sc_raw, max_p)]
                    cats_8 = ["1. ATH/RS", "2. PAC 36M", "3. SMA 200", "4. Triple-POC", "5. Hurst", "6. Ergodicità", "7. Vol/DD", "8. MonteCarlo"]

                    fig_rad_s8 = grp.Figure(data=grp.Scatterpolar(r=vals_8 + [vals_8[0]], theta=cats_8 + [cats_8[0]], fill="toself", fillcolor="rgba(56, 189, 248, 0.25)", line=dict(color="#38bdf8", width=2.2)))
                    fig_rad_s8.update_layout(template="plotly_dark", height=330, polar=dict(radialaxis=dict(visible=True, range=[0, 100])), margin=dict(l=40, r=40, t=25, b=25), showlegend=False)
                    st.plotly_chart(fig_rad_s8, use_container_width=True, key=f"radar_s8_{tk_det}")

                fig_s8d = make_subplots(
                    rows=4, cols=1, shared_xaxes=True, vertical_spacing=0.05, row_heights=[0.40, 0.20, 0.20, 0.20],
                    subplot_titles=(f"1. Prezzo {tk_det}, SMA 200, POC 90g (Viola), ATH (Verde) & SL/TP", "2. Distanza % dalla SMA 200", "3. Volatilità 30g (%) & Drawdown (%)", "4. Microstruttura — Esponente di Hurst Rolling (126g)")
                )
                fig_s8d.add_trace(grp.Scatter(x=c_plot_d.index, y=c_plot_d, mode="lines", line=dict(color="#38bdf8", width=2.0)), row=1, col=1)
                fig_s8d.add_trace(grp.Scatter(x=c_plot_d.index, y=sma200_d.reindex(c_plot_d.index), mode="lines", line=dict(color="#f59e0b", width=1.6)), row=1, col=1)
                if poc_90_d:
                    fig_s8d.add_hline(y=float(poc_90_d), line_dash="dot", line_color="#a855f7", annotation_text=f"POC 90g: {poc_90_d:.{dec_det}f}", row=1, col=1)
                if not c_plot_d[is_ath_d].empty:
                    fig_s8d.add_trace(grp.Scatter(x=c_plot_d[is_ath_d].index, y=c_plot_d[is_ath_d], mode="markers", marker=dict(color="#22c55e", size=7)), row=1, col=1)
                fig_s8d.add_hline(y=float(riga_s8["Take Profit"]), line_dash="dash", line_color="#22c55e", annotation_text=f"TP: {riga_s8['Take Profit']}", row=1, col=1)
                fig_s8d.add_hline(y=float(riga_s8["Stop Loss"]), line_dash="dash", line_color="#ef4444", annotation_text=f"SL: {riga_s8['Stop Loss']}", row=1, col=1)

                fig_s8d.add_trace(grp.Scatter(x=dist_sma_d.index, y=dist_sma_d, mode="lines", line=dict(color="#a855f7", width=1.6), fill="tozeroy", fillcolor="rgba(168,85,247,0.12)"), row=2, col=1)
                fig_s8d.add_hline(y=0, line_dash="dot", line_color="rgba(255,255,255,0.35)", row=2, col=1)
                fig_s8d.add_trace(grp.Scatter(x=vol30_d.index, y=vol30_d, mode="lines", line=dict(color="#f43f5e", width=1.6)), row=3, col=1)
                fig_s8d.add_trace(grp.Scatter(x=dd_series_d.index, y=dd_series_d, mode="lines", line=dict(color="#94a3b8", width=1.2, dash="dot")), row=3, col=1)
                fig_s8d.add_trace(grp.Scatter(x=s_hurst_d.index, y=s_hurst_d, mode="lines", line=dict(color="#10b981", width=1.8)), row=4, col=1)
                fig_s8d.add_hline(y=0.55, line_dash="dash", line_color="#22c55e", row=4, col=1)
                fig_s8d.add_hline(y=0.45, line_dash="dash", line_color="#f59e0b", row=4, col=1)

                fig_s8d.update_layout(template="plotly_dark", height=760, margin=dict(l=20, r=20, t=30, b=20), dragmode="pan", showlegend=False)
                applica_crosshair_tv(fig_s8d, hovermode="x", sync_all_x=True)
                st.plotly_chart(fig_s8d, use_container_width=True, key=f"chart_detail_s8_{tk_det}", config={"scrollZoom": True})

                # ==============================================================
                # MODULO: SCANNER QUANTITATIVO 8-PILASTRI — BLOCCO 9/9 (GRAFICI 2)
                # ==============================================================
                g_bot1, g_bot2 = st.columns(2)
                with g_bot1:
                    fig_pac_s8 = grp.Figure()
                    fig_pac_s8.add_trace(grp.Scatter(x=valore_pac_s.index, y=valore_pac_s, mode="lines", name="Valore PAC ($)", line=dict(color="#22c55e", width=2.4), fill="tozeroy", fillcolor="rgba(34,197,94,0.12)"))
                    fig_pac_s8.add_trace(grp.Scatter(x=versato_pac_s.index, y=versato_pac_s, mode="lines", name="Versato ($)", line=dict(color="#94a3b8", width=1.8, dash="dash")))
                    fig_pac_s8.update_layout(template="plotly_dark", height=320, title=f"Studio PAC 36 Mesi (IRR: {riga_s8['2. PAC 3Y %']:+.1f}%)", margin=dict(l=15, r=15, t=35, b=15), legend=dict(orientation="h", y=1.02, x=1, xanchor="right"))
                    st.plotly_chart(fig_pac_s8, use_container_width=True, key=f"pac_s8_{tk_det}")

                with g_bot2:
                    fig_rs_s8 = grp.Figure()
                    fig_rs_s8.add_trace(grp.Scatter(x=rs_line_d.index, y=rs_line_d, mode="lines", line=dict(color="#38bdf8", width=2.2)))
                    fig_rs_s8.add_hline(y=100.0, line_dash="dot", line_color="rgba(255,255,255,0.35)")
                    fig_rs_s8.update_layout(template="plotly_dark", height=320, title=f"Forza Relativa (RS) vs {bench_det} (Base 100)", margin=dict(l=15, r=15, t=35, b=15), showlegend=False)
                    st.plotly_chart(fig_rs_s8, use_container_width=True, key=f"rs_s8_{tk_det}")

# ==============================================================================
# MODULO: FRONTIERA EFFICIENTE DI MARKOWITZ + VIX HEDGING (PARTE 1/3)
# ==============================================================================
if scelta_modulo == "📈 Frontiera Efficiente Markowitz":
    from scipy.optimize import minimize

    st.subheader("📈 Ottimizzatore di Portafoglio: Frontiera Efficiente & Copertura VIX")

    with st.expander("📖 Guida Dettagliata all'Utilizzo: Frontiera Efficiente, Copertura VIX & Rollover", expanded=False):
        st.markdown("""
        ### 🎯 Cosa fa questo modulo?
        Applica la **Modern Portfolio Theory (MPT)** di Harry Markowitz per trovare l'allocazione ottimale tra più asset, integrando il **Simulatore di Copertura VIX (`^VIX`)**:
        * **⭐ Stella Verde (Max Sharpe Ratio):** Il portafoglio con il miglior rapporto rendimento/rischio.
        * **🛡️ Rombo Azzurro (Minima Volatilità):** La combinazione più difensiva che riduce al minimo le oscillazioni.
        * **⚖️ Triangolo Viola (Risk-Parity):** Pesa i titoli sull'inverso della loro volatilità ($1 / \\sigma$).
        * **🛡️ Copertura VIX & Costo Rollover:** Simula l'inserimento di una quota di volatilità (`10%–20%`) deducendo il **costo annuo di rollover (*contango drag*)** dei Mini VIX Futures (`VXM`). In modalità **Dinamica**, la copertura si attiva solo quando il VIX è in compressione (`< 13`) e incassa sugli spike (`> 25`).
        """)

    mk_col1, mk_col2, mk_col3 = st.columns(3)
    with mk_col1:
        st.markdown("#### 🗂️ 1. Paniere Asset")
        mk_tickers_in = st.text_input(
            "Tickers (minimo 3, separati da virgola):",
            value="AAPL, MSFT, NVDA, GLD, TLT",
            key="mk_tk_in"
        )
        mk_capitale = st.number_input(
            "Capitale Totale da Investire ($/€):",
            min_value=500, value=25000, step=1000, key="mk_cap_in"
        )

    with mk_col2:
        st.markdown("#### 📅 2. Storico & Tasso Risk-Free")
        mk_periodo = st.selectbox(
            "Orizzonte Storico Dati:",
            ["1 Anno", "3 Anni", "5 Anni", "10 Anni", "Storico Massimo (Max)"],
            index=2, key="mk_per_sel"
        )
        mappa_per_mk = {"1 Anno": "1y", "3 Anni": "3y", "5 Anni": "5y", "10 Anni": "10y", "Storico Massimo (Max)": "max"}

        mk_rf = st.number_input(
            "Tasso Risk-Free Annuo (%):",
            min_value=0.0, max_value=15.0, value=3.50, step=0.25, key="mk_rf_in"
        ) / 100.0

    with mk_col3:
        st.markdown("#### 🎲 3. Parametri Simulazione")
        mk_num_sim = st.slider(
            "Numero Portafogli Monte Carlo:",
            min_value=1000, max_value=15000, value=5000, step=1000, key="mk_sim_sl"
        )
        mk_max_peso = st.slider(
            "Peso Massimo per Singolo Asset (%):",
            min_value=20, max_value=100, value=100, step=5,
            help="Imposta un tetto massimo (es. 40%) per evitare che l'algoritmo concentri tutto su un solo titolo.",
            key="mk_maxw_sl"
        ) / 100.0

    # --- SEZIONE COPERTURA VIX & CONTANGO DRAG ---
    with st.container(border=True):
        st.markdown("##### 🛡️ Simulatore Copertura VIX (`^VIX`) — Abbattimento Drawdown & Costo Rollover")
        vx_c1, vx_c2, vx_c3 = st.columns(3)
        with vx_c1:
            mk_vix_peso = st.slider(
                "Quota Copertura VIX in Portafoglio (%):",
                min_value=0, max_value=25, value=0, step=1,
                help="Imposta es. 14% per simulare l'effetto copertura VIX sul portafoglio Max Sharpe.",
                key="mk_vix_w_sl"
            ) / 100.0
        with vx_c2:
            mk_vix_roll_cost = st.slider(
                "Costo Annuo Rollover / Contango (%):",
                min_value=0.0, max_value=15.0, value=1.5, step=0.5,
                help="Costo annuo stimato per il rinnovo mensile dei Mini VIX Futures (es. ~1.200$/anno su 100k = 1.2%–1.5%).",
                key="mk_vix_cost_sl"
            ) / 100.0
        with vx_c3:
            mk_vix_mode = st.selectbox(
                "Modalità Gestione VIX:",
                [
                    "Sempre Attiva (Buy & Hold VIX)",
                    "Dinamica (Attiva solo se VIX < 13, Take Profit > 25)"
                ],
                index=0,
                key="mk_vix_mode_sel"
            )

    st.markdown("---")

    if st.button("🚀 Calcola Frontiera Efficiente & Ottimizza Pesi", type="primary", use_container_width=True, key="btn_run_markowitz"):
        lista_mk = [t.strip().upper() for t in mk_tickers_in.split(",") if t.strip() and t.strip().upper() != "^VIX"]

        if len(lista_mk) < 3:
            st.error("❌ Inserisci almeno 3 ticker validi (escluso ^VIX) per tracciare la Frontiera Efficiente.")
            st.stop()

        if mk_max_peso * len(lista_mk) < 1.0:
            st.error(f"❌ Vincolo impossibile: con {len(lista_mk)} titoli il peso massimo per singolo asset deve essere almeno {int(np.ceil(100 / len(lista_mk)))}%.")
            st.stop()

        with st.spinner("Scaricamento dati storici, ottimizzazione Markowitz e simulazione VIX..."):
            tickers_dl_mk = lista_mk + (["^VIX"] if mk_vix_peso > 0 else [])
            raw_mk = yf.download(
                tickers=tickers_dl_mk, period=mappa_per_mk[mk_periodo], interval="1d",
                auto_adjust=False, progress=False
            )["Close"]

            if isinstance(raw_mk, pd.Series) or raw_mk.empty:
                st.error("❌ Dati storici insufficienti per uno o più ticker inseriti.")
                st.stop()

            lista_mk_validi = [c for c in lista_mk if c in raw_mk.columns and raw_mk[c].dropna().shape[0] >= 50]
            if len(lista_mk_validi) < 3:
                st.error("❌ Servono almeno 3 titoli con storico valido di almeno 50 sedute.")
                st.stop()

            dati_mk = raw_mk[lista_mk_validi].dropna()
            num_assets = len(lista_mk_validi)

            vix_close_s = pd.Series(dtype=float)
            if mk_vix_peso > 0 and "^VIX" in raw_mk.columns:
                vix_close_s = raw_mk["^VIX"].reindex(dati_mk.index).ffill().bfill()

            log_ret = np.log(dati_mk / dati_mk.shift(1)).dropna()
            mean_ret_ann = log_ret.mean() * 252
            cov_matrix_ann = log_ret.cov() * 252

            def portfolio_stats(weights):
                weights = np.array(weights)
                ret = float(np.sum(mean_ret_ann * weights))
                vol = float(np.sqrt(np.dot(weights.T, np.dot(cov_matrix_ann, weights))))
                sharpe = (ret - mk_rf) / vol if vol > 0 else 0.0
                return ret, vol, sharpe

            np.random.seed(42)
            mc_rets = np.zeros(mk_num_sim)
            mc_vols = np.zeros(mk_num_sim)
            mc_sharpes = np.zeros(mk_num_sim)

            for i in range(mk_num_sim):
                w = np.random.random(num_assets)
                w /= np.sum(w)
                if np.max(w) > mk_max_peso:
                    w = np.clip(w, 0, mk_max_peso)
                    w /= np.sum(w)
                r, v, s = portfolio_stats(w)
                mc_rets[i], mc_vols[i], mc_sharpes[i] = r * 100, v * 100, s

            bounds = tuple((0.0, mk_max_peso) for _ in range(num_assets))
            constraints_sum = {"type": "eq", "fun": lambda x: np.sum(x) - 1.0}
            init_guess = np.array([1.0 / num_assets] * num_assets)

            opt_sharpe = minimize(lambda w: -portfolio_stats(w)[2], init_guess, method="SLSQP", bounds=bounds, constraints=constraints_sum)
            w_sharpe = opt_sharpe.x
            ret_sh, vol_sh, sh_sh = portfolio_stats(w_sharpe)

            opt_minvol = minimize(lambda w: portfolio_stats(w)[1], init_guess, method="SLSQP", bounds=bounds, constraints=constraints_sum)
            w_minvol = opt_minvol.x
            ret_mv, vol_mv, sh_mv = portfolio_stats(w_minvol)

            # 1. Equal Weight (1/N)
            w_eq = init_guess
            ret_eq, vol_eq, sh_eq = portfolio_stats(w_eq)

            # 2. Risk-Parity (Inverso della Volatilità — Anti-Outlier)
            vols_singole = np.sqrt(np.diag(cov_matrix_ann))
            inv_vol = 1.0 / np.where(vols_singole > 1e-6, vols_singole, 1e-6)
            w_rp = inv_vol / np.sum(inv_vol)
            if np.max(w_rp) > mk_max_peso:
                w_rp = np.clip(w_rp, 0, mk_max_peso)
                w_rp /= np.sum(w_rp)
            ret_rp, vol_rp, sh_rp = portfolio_stats(w_rp)

            # ==================================================================
            # MODULO: FRONTIERA EFFICIENTE DI MARKOWITZ (PARTE 2/3 - GRAFICI)
            # ==================================================================
            max_ret_possible = float(np.max(mean_ret_ann)) * 0.98
            target_returns = np.linspace(ret_mv, max(ret_mv + 0.01, max_ret_possible), 45)
            frontier_vols, frontier_rets = [], []
            for targ_r in target_returns:
                cons_ef = (constraints_sum, {"type": "eq", "fun": lambda w, tr=targ_r: portfolio_stats(w)[0] - tr})
                res_ef = minimize(lambda w: portfolio_stats(w)[1], init_guess, method="SLSQP", bounds=bounds, constraints=cons_ef)
                if res_ef.success:
                    frontier_vols.append(res_ef.fun * 100)
                    frontier_rets.append(targ_r * 100)

            rets_semplici = dati_mk.pct_change().dropna()
            def _calc_dd_portafoglio(pesi):
                r_p = rets_semplici.dot(pesi)
                eq_p = (1.0 + r_p).cumprod()
                dd_p = ((eq_p - eq_p.cummax()) / eq_p.cummax()) * 100.0
                return eq_p * 100.0, dd_p, float(dd_p.min()), r_p

            eq_sh_s, dd_sh_s, mdd_sh, r_sh_daily = _calc_dd_portafoglio(w_sharpe)
            eq_mv_s, dd_mv_s, mdd_mv, _ = _calc_dd_portafoglio(w_minvol)
            eq_rp_s, dd_rp_s, mdd_rp, _ = _calc_dd_portafoglio(w_rp)
            eq_eq_s, dd_eq_s, mdd_eq, _ = _calc_dd_portafoglio(w_eq)

            # Calcolo Portafoglio Max Sharpe + Copertura VIX (se attiva)
            has_vix_hedge = (mk_vix_peso > 0) and (not vix_close_s.empty)
            if has_vix_hedge:
                vix_aligned = vix_close_s.reindex(rets_semplici.index).ffill().bfill()
                vix_ret_daily = vix_aligned.pct_change().fillna(0.0).clip(-0.50, 1.50)
                daily_drag = mk_vix_roll_cost / 252.0

                if "Dinamica" in mk_vix_mode:
                    # Attiva copertura quando VIX < 13, chiude/incassa quando VIX > 25
                    attivo_arr = np.zeros(len(vix_aligned))
                    stato_v = 0.0
                    v_vals = vix_aligned.values
                    for k_v in range(len(v_vals)):
                        if stato_v == 0.0 and v_vals[k_v] < 13.0:
                            stato_v = 1.0
                        elif stato_v == 1.0 and v_vals[k_v] > 25.0:
                            stato_v = 0.0
                        attivo_arr[k_v] = stato_v
                    attivo_s = pd.Series(attivo_arr, index=rets_semplici.index).shift(1).fillna(0.0)
                    w_vix_eff = mk_vix_peso * attivo_s
                    r_vix_hedged = ((1.0 - w_vix_eff) * r_sh_daily) + (w_vix_eff * vix_ret_daily) - (attivo_s * daily_drag)
                else:
                    r_vix_hedged = ((1.0 - mk_vix_peso) * r_sh_daily) + (mk_vix_peso * vix_ret_daily) - daily_drag

                eq_vx_s = (1.0 + r_vix_hedged).cumprod() * 100.0
                dd_vx_s = ((eq_vx_s - eq_vx_s.cummax()) / eq_vx_s.cummax()) * 100.0
                mdd_vx = float(dd_vx_s.min())
                anni_vx = max(0.1, len(r_vix_hedged) / 252.0)
                ret_vx_ann = ((float(eq_vx_s.iloc[-1]) / 100.0) ** (1.0 / anni_vx)) - 1.0
                vol_vx_ann = float(r_vix_hedged.std() * np.sqrt(252.0))
                sh_vx = (ret_vx_ann - mk_rf) / vol_vx_ann if vol_vx_ann > 0 else 0.0

        k1, k2, k3, k4 = st.columns(4)
        with k1:
            st.metric("⭐ Max Sharpe Portfolio", f"Sharpe: {sh_sh:.2f} | MaxDD: {mdd_sh:.1f}%", f"Rend: {ret_sh*100:.1f}% | Vol: {vol_sh*100:.1f}%")
        with k2:
            st.metric("🛡️ Min Volatility Portfolio", f"Vol: {vol_mv*100:.1f}% | MaxDD: {mdd_mv:.1f}%", f"Rend: {ret_mv*100:.1f}% | Sharpe: {sh_mv:.2f}")
        with k3:
            st.metric("⚖️ Risk-Parity (Inverso Vol)", f"Sharpe: {sh_rp:.2f} | MaxDD: {mdd_rp:.1f}%", f"Rend: {ret_rp*100:.1f}% | Vol: {vol_rp*100:.1f}%")
        with k4:
            if has_vix_hedge:
                st.metric(
                    f"🔥 Max Sharpe + {int(mk_vix_peso*100)}% VIX",
                    f"Sharpe: {sh_vx:.2f} | MaxDD: {mdd_vx:.1f}%",
                    f"Rend: {ret_vx_ann*100:.1f}% | DD salvato: {mdd_vx - mdd_sh:+.1f}%",
                    delta_color="normal"
                )
            else:
                st.metric("⚪ Equal-Weight (1/N)", f"Sharpe: {sh_eq:.2f} | MaxDD: {mdd_eq:.1f}%", f"Rend: {ret_eq*100:.1f}% | Vol: {vol_eq*100:.1f}%")

        fig_mk = grp.Figure()
        fig_mk.add_trace(grp.Scatter(
            x=mc_vols, y=mc_rets, mode="markers",
            marker=dict(color=mc_sharpes, colorscale="Viridis", size=5, opacity=0.65, colorbar=dict(title="Sharpe")),
            name="Simulazioni Monte Carlo",
            hovertemplate="Volatilità: %{x:.2f}%<br>Rendimento: %{y:.2f}%<extra></extra>"
        ))
        if frontier_vols:
            fig_mk.add_trace(grp.Scatter(x=frontier_vols, y=frontier_rets, mode="lines", line=dict(color="#f59e0b", width=3), name="Frontiera Efficiente"))
        fig_mk.add_trace(grp.Scatter(x=[vol_sh * 100], y=[ret_sh * 100], mode="markers", marker=dict(color="#22c55e", size=18, symbol="star", line=dict(color="white", width=1.5)), name=f"⭐ Max Sharpe ({sh_sh:.2f})"))
        fig_mk.add_trace(grp.Scatter(x=[vol_mv * 100], y=[ret_mv * 100], mode="markers", marker=dict(color="#38bdf8", size=15, symbol="diamond", line=dict(color="white", width=1.5)), name=f"🛡️ Min Vol ({vol_mv*100:.1f}%)"))
        fig_mk.add_trace(grp.Scatter(x=[vol_rp * 100], y=[ret_rp * 100], mode="markers", marker=dict(color="#a855f7", size=15, symbol="triangle-up", line=dict(color="white", width=1.5)), name=f"⚖️ Risk-Parity ({sh_rp:.2f})"))
        if has_vix_hedge:
            fig_mk.add_trace(grp.Scatter(x=[vol_vx_ann * 100], y=[ret_vx_ann * 100], mode="markers", marker=dict(color="#f43f5e", size=18, symbol="hexagram", line=dict(color="white", width=1.5)), name=f"🔥 Max Sharpe + VIX ({sh_vx:.2f})"))
        fig_mk.add_trace(grp.Scatter(x=[vol_eq * 100], y=[ret_eq * 100], mode="markers", marker=dict(color="#ffffff", size=13, symbol="square", line=dict(color="#0f172a", width=1.5)), name="⚪ Equal Weight"))

        fig_mk.update_layout(
            template="plotly_dark",
            title="Frontiera Efficiente di Markowitz vs Risk-Parity & Copertura VIX",
            xaxis_title="Volatilità Annua (%)",
            yaxis_title="Rendimento Annuo (%)",
            height=520,
            margin=dict(l=20, r=20, t=50, b=20),
            dragmode="pan",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        fig_mk.update_xaxes(fixedrange=False)
        fig_mk.update_yaxes(fixedrange=False)
        applica_crosshair_tv(fig_mk, hovermode="closest", sync_all_x=False)
        st.plotly_chart(fig_mk, use_container_width=True, key="chart_markowitz_ef", config={"scrollZoom": True})

        st.markdown("### 📉 Stress Test Storico: Equity & Drawdown Reali")
        fig_mk_dd = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.07, row_heights=[0.55, 0.45], subplot_titles=("Crescita Storica Base 100", "Curva Drawdown % nei Crolli Reali"))
        serie_portafogli = [
            ("⭐ Max Sharpe", eq_sh_s, dd_sh_s, "#22c55e"),
            ("🛡️ Min Volatility", eq_mv_s, dd_mv_s, "#38bdf8"),
            ("⚖️ Risk-Parity", eq_rp_s, dd_rp_s, "#a855f7"),
            ("⚪ Equal Weight", eq_eq_s, dd_eq_s, "#94a3b8"),
        ]
        if has_vix_hedge:
            serie_portafogli.insert(0, (f"🔥 Max Sharpe + {int(mk_vix_peso*100)}% VIX", eq_vx_s, dd_vx_s, "#f43f5e"))

        for nome_p, eq_s, dd_s, col_p in serie_portafogli:
            fig_mk_dd.add_trace(grp.Scatter(x=eq_s.index, y=eq_s, mode="lines", name=nome_p, line=dict(color=col_p, width=2.2 if "VIX" in nome_p else 1.8)), row=1, col=1)
            fig_mk_dd.add_trace(grp.Scatter(x=dd_s.index, y=dd_s, mode="lines", name=f"DD {nome_p}", line=dict(color=col_p, width=1.8 if "VIX" in nome_p else 1.4), showlegend=False), row=2, col=1)

        fig_mk_dd.update_layout(template="plotly_dark", height=540, margin=dict(l=20, r=20, t=35, b=20), dragmode="pan", legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
        fig_mk_dd.update_yaxes(title_text="Base 100", row=1, col=1)
        fig_mk_dd.update_yaxes(title_text="Drawdown (%)", row=2, col=1)
        applica_crosshair_tv(fig_mk_dd, hovermode="x", sync_all_x=True)
        st.plotly_chart(fig_mk_dd, use_container_width=True, key="chart_markowitz_dd_comp", config={"scrollZoom": True})

        st.markdown("### 🎯 Allocazione Reale del Capitale (Position Sizing & Quote Intere)")
        prezzi_attuali_mk = dati_mk.iloc[-1]
        righe_alloc_mk = []
        tot_speso_sh_int = 0.0
        tot_speso_rp_int = 0.0
        scala_azionario = 1.0 - (mk_vix_peso if has_vix_hedge else 0.0)

        for i, tk in enumerate(lista_mk_validi):
            p_att = float(prezzi_attuali_mk[tk])
            peso_sh_eff = w_sharpe[i] * scala_azionario
            peso_rp_eff = w_rp[i] * scala_azionario

            cap_sh = peso_sh_eff * mk_capitale
            cap_rp = peso_rp_eff * mk_capitale
            q_sh_int = int(np.floor(cap_sh / p_att)) if p_att > 0 else 0
            q_rp_int = int(np.floor(cap_rp / p_att)) if p_att > 0 else 0

            tot_speso_sh_int += q_sh_int * p_att
            tot_speso_rp_int += q_rp_int * p_att

            righe_alloc_mk.append({
                "Ticker": tk,
                "Prezzo Live": round(p_att, 2),
                "Peso Max Sharpe (%)": f"{peso_sh_eff*100:.1f} %",
                "Quote Intere (Max Sharpe)": q_sh_int,
                "Controvalore Reale (Sh)": round(q_sh_int * p_att, 2),
                "Peso Risk-Parity (%)": f"{peso_rp_eff*100:.1f} %",
                "Quote Intere (Risk-Parity)": q_rp_int,
                "Controvalore Reale (RP)": round(q_rp_int * p_att, 2),
            })

        if has_vix_hedge:
            cap_vix_alloc = mk_vix_peso * mk_capitale
            vix_spot_now = float(vix_close_s.iloc[-1])
            n_contratti_vxm = int(round(cap_vix_alloc / (vix_spot_now * 100.0))) if vix_spot_now > 0 else 0
            righe_alloc_mk.append({
                "Ticker": "🛡️ ^VIX (Mini Future VXM)",
                "Prezzo Live": round(vix_spot_now, 2),
                "Peso Max Sharpe (%)": f"{mk_vix_peso*100:.1f} %",
                "Quote Intere (Max Sharpe)": n_contratti_vxm,
                "Controvalore Reale (Sh)": round(cap_vix_alloc, 2),
                "Peso Risk-Parity (%)": f"{mk_vix_peso*100:.1f} %",
                "Quote Intere (Risk-Parity)": n_contratti_vxm,
                "Controvalore Reale (RP)": round(cap_vix_alloc, 2),
            })
            tot_speso_sh_int += cap_vix_alloc
            tot_speso_rp_int += cap_vix_alloc

        st.dataframe(pd.DataFrame(righe_alloc_mk), use_container_width=True, hide_index=True)

        cash_res_sh = max(0.0, float(mk_capitale) - tot_speso_sh_int)
        cash_res_rp = max(0.0, float(mk_capitale) - tot_speso_rp_int)
        st.info(
            f"💵 **Liquidità Residua (Quote Intere):** Max Sharpe: **`{cash_res_sh:,.2f}`** su `{mk_capitale:,.0f}`  |  "
            f"Risk-Parity: **`{cash_res_rp:,.2f}`** su `{mk_capitale:,.0f}`"
        )

        st.session_state["mk_last_alloc"] = {
            "tickers": lista_mk_validi,
            "prezzi": {tk: float(prezzi_attuali_mk[tk]) for tk in lista_mk_validi},
            "w_sharpe": [float(w * scala_azionario) for w in w_sharpe],
            "w_rp": [float(w * scala_azionario) for w in w_rp],
            "capitale": float(mk_capitale)
        }

    # ==========================================================================
    # MODULO: FRONTIERA EFFICIENTE DI MARKOWITZ (PARTE 3/3 - INVIO A PORTAFOGLIO)
    # ==========================================================================
    if "mk_last_alloc" in st.session_state and st.session_state["mk_last_alloc"]:
        alloc_s = st.session_state["mk_last_alloc"]
        st.markdown("##### ⚖️ Esporta Allocazione Ottimale nel Portafoglio Live")
        mk_sovrascrivi = st.checkbox(
            "🔄 Sostituisci le posizioni attuali nel Portafoglio Live (deseleziona per aggiungerle a quelle esistenti)",
            value=False,
            key="mk_chk_overwrite_pf"
        )

        mk_btn1, mk_btn2 = st.columns(2)
        with mk_btn1:
            if st.button("⭐ Invia Allocazione MAX SHARPE al Portafoglio Live", type="primary", use_container_width=True, key="mk_btn_send_sh"):
                ordini_sh = []
                for idx_t, tk in enumerate(alloc_s["tickers"]):
                    peso = alloc_s["w_sharpe"][idx_t]
                    prz = alloc_s["prezzi"][tk]
                    if peso > 0.005 and prz > 0:
                        ordini_sh.append({
                            "ticker": tk,
                            "prezzo": prz,
                            "pezzi": (peso * alloc_s["capitale"]) / prz,
                            "strategia": "Markowitz Max Sharpe"
                        })
                n_ins, ok_g, msg_g = registra_allocazione_batch_portafoglio(ordini_sh, sovrascrivi=mk_sovrascrivi)
                if ok_g:
                    st.success(f"✅ **{n_ins} asset (Max Sharpe)** inviati al **Portafoglio Live** e sincronizzati su GitHub!")
                else:
                    st.warning(f"⚠️ **{n_ins} asset (Max Sharpe)** salvati in locale (Sync GitHub: {msg_g}).")

        with mk_btn2:
            if st.button("⚖️ Invia Allocazione RISK-PARITY al Portafoglio Live", type="secondary", use_container_width=True, key="mk_btn_send_rp"):
                ordini_rp = []
                for idx_t, tk in enumerate(alloc_s["tickers"]):
                    peso = alloc_s["w_rp"][idx_t]
                    prz = alloc_s["prezzi"][tk]
                    if peso > 0.005 and prz > 0:
                        ordini_rp.append({
                            "ticker": tk,
                            "prezzo": prz,
                            "pezzi": (peso * alloc_s["capitale"]) / prz,
                            "strategia": "Risk-Parity"
                        })
                n_ins, ok_g, msg_g = registra_allocazione_batch_portafoglio(ordini_rp, sovrascrivi=mk_sovrascrivi)
                if ok_g:
                    st.success(f"✅ **{n_ins} asset (Risk-Parity)** inviati al **Portafoglio Live** e sincronizzati su GitHub!")
                else:
                    st.warning(f"⚠️ **{n_ins} asset (Risk-Parity)** salvati in locale (Sync GitHub: {msg_g}).")
        
# ==============================================================================
# MODULO: SIMULATORE OBBLIGAZIONI & BTP (PARTE 1/2 - GUIDA, MOTORE & INPUT)
# ==============================================================================
if scelta_modulo == "🏛️ Simulatore Obbligazioni & BTP":

    st.subheader("🏛️ Calcolatore Rendimenti Obbligazionari (TIR / MIRR & Flussi di Cassa)")

    with st.expander("📖 Guida Dettagliata all'Utilizzo: Cosa fa il Modulo, Parametri e Lettura Risultati", expanded=False):
        st.markdown("""
        ### 🎯 Cosa fa questo modulo?
        Genera il piano cedolare completo fino a scadenza su **Titoli di Stato (BTP, BTP Valore, BOT)** e **Obbligazioni Corporate**, calcolando la redditività reale su **tre livelli progressivi**:
        1. **Lordo:** Flussi cedolari ed eventuale scarto di emissione/acquisto prima di tasse e costi.
        2. **Netto (Dopo Tasse):** Applica la ritenuta fiscale agevolata del **12,5%** (Titoli di Stato / White List) oppure ordinaria del **26%** (Corporate / Bancarie).
        3. **Nettissimo (Reale sul Conto):** Sottrae anche l'**imposta di bollo annuale del 0,20%** sul dossier titoli, addebitata sulla prima cedola di ciascun anno.

        ### 📊 Come leggere gli Indicatori
        * **TIR (Tasso Interno di Rendimento):** Rendimento annuo composto effettivo portando il titolo a scadenza (reinvestendo le cedole allo stesso tasso).
        * **MIRR (TIR Modificato):** Rendimento annuo effettivo ipotizzando che le cedole incassate vengano reinvestite al **tasso prudenziale scelto da te** (es. `2,5%`).
        """)

    def _calcola_tir_obbligazione(flussi, frequenza_annua):
        def npv(tasso_annuo):
            totale = 0.0
            for t, flusso in enumerate(flussi):
                anni = t / frequenza_annua
                totale += flusso / ((1.0 + tasso_annuo) ** anni)
            return totale

        basso, alto = -0.50, 2.00
        for _ in range(120):
            medio = (basso + alto) / 2.0
            valore = npv(medio)
            if abs(valore) < 1e-8:
                return medio
            if valore > 0:
                basso = medio
            else:
                alto = medio
        return (basso + alto) / 2.0

    def _calcola_mirr_obbligazione(flussi, frequenza_annua, tasso_reinv):
        n_periodi = len(flussi) - 1
        durata_anni = n_periodi / frequenza_annua
        esborso_iniziale = abs(flussi[0])
        montante_finale = 0.0
        for t in range(1, len(flussi)):
            if flussi[t] > 0:
                anni_residui = (n_periodi - t) / frequenza_annua
                montante_finale += flussi[t] * ((1.0 + tasso_reinv) ** anni_residui)
        if esborso_iniziale <= 0 or durata_anni <= 0:
            return 0.0
        return (montante_finale / esborso_iniziale) ** (1.0 / durata_anni) - 1.0

    PRESET_BOND = {
        "🏛️ BTP Valore Step-Up (5 Anni - Simulazione 3.7% / 4.1% / 4.7%)": {
            "prezzo": 100.0, "tassi": "3.70, 3.70, 4.10, 4.10, 4.70",
            "freq": "Trimestrale (4 cedole/anno)", "fisco": "12.5% (Titoli di Stato / White List)", "premio": 0.0
        },
        "🇮🇹 BTP Classico Tasso Fisso (7 Anni - Acquisto sotto la pari)": {
            "prezzo": 96.50, "tassi": "3.50, 3.50, 3.50, 3.50, 3.50, 3.50, 3.50",
            "freq": "Semestrale (2 cedole/anno)", "fisco": "12.5% (Titoli di Stato / White List)", "premio": 0.0
        },
        "⚡ BOT Zero Coupon (1 Anno - Sconto in emissione)": {
            "prezzo": 97.30, "tassi": "0.0",
            "freq": "Annuale (1 cedola/anno)", "fisco": "12.5% (Titoli di Stato / White List)", "premio": 0.0
        },
        "🏢 Obbligazione Corporate / Bancaria (4 Anni - Tasso Fisso)": {
            "prezzo": 99.20, "tassi": "4.50, 4.50, 4.50, 4.50",
            "freq": "Annuale (1 cedola/anno)", "fisco": "26.0% (Corporate / Bancarie)", "premio": 0.0
        }
    }

    preset_scelto = st.selectbox(
        "⚡ Carica Configurazione Rapida (oppure modifica liberamente i campi sotto):",
        options=list(PRESET_BOND.keys()),
        index=0,
        key="bond_preset_sel"
    )
    cfg_b = PRESET_BOND[preset_scelto]

    b_col1, b_col2, b_col3 = st.columns(3)

    with b_col1:
        st.markdown("#### 💰 1. Capitale & Prezzo")
        bond_nominale = st.number_input(
            "Capitale Nominale Sottoscritto (€):",
            min_value=1000, value=10000, step=1000, key="bond_nom"
        )
        bond_prezzo = st.number_input(
            "Prezzo di Acquisto (% su 100):",
            min_value=10.0, max_value=150.0, value=float(cfg_b["prezzo"]), step=0.10,
            key=f"bond_prz_{preset_scelto}"
        )
        bond_premio_pct = st.number_input(
            "Premio Fedeltà Finale Lordo (%):",
            min_value=0.0, max_value=5.0, value=float(cfg_b["premio"]), step=0.10,
            key=f"bond_premio_{preset_scelto}"
        )

    with b_col2:
        st.markdown("#### 📅 2. Struttura Cedolare")
        bond_tassi_str = st.text_input(
            "Tassi Annui Lordi per ciascun anno (% separati da virgola):",
            value=cfg_b["tassi"],
            key=f"bond_tassi_{preset_scelto}"
        )
        opzioni_freq = ["Trimestrale (4 cedole/anno)", "Semestrale (2 cedole/anno)", "Annuale (1 cedola/anno)"]
        bond_freq_label = st.selectbox(
            "Frequenza Stacco Cedola:",
            options=opzioni_freq,
            index=opzioni_freq.index(cfg_b["freq"]),
            key=f"bond_freq_{preset_scelto}"
        )
        freq_annua_num = {"Trimestrale (4 cedole/anno)": 4, "Semestrale (2 cedole/anno)": 2, "Annuale (1 cedola/anno)": 1}[bond_freq_label]

    with b_col3:
        st.markdown("#### 🧾 3. Fiscalità, Bollo & MIRR")
        opzioni_fisco = ["12.5% (Titoli di Stato / White List)", "26.0% (Corporate / Bancarie)"]
        bond_fisco_label = st.selectbox(
            "Aliquota Ritenuta Fiscale:",
            options=opzioni_fisco,
            index=opzioni_fisco.index(cfg_b["fisco"]),
            key=f"bond_fisco_{preset_scelto}"
        )
        aliquota_num = 0.125 if "12.5%" in bond_fisco_label else 0.26

        bond_bollo_pct = st.number_input(
            "Imposta di Bollo Annua (%):",
            min_value=0.0, max_value=1.0, value=0.20, step=0.05,
            key="bond_bollo"
        ) / 100.0

        bond_mirr_reinv = st.number_input(
            "Tasso Reinvestimento Cedole MIRR (% annuo):",
            min_value=0.0, max_value=15.0, value=2.50, step=0.25,
            key="bond_mirr"
        ) / 100.0

    st.markdown("---")
    # ==========================================================================
    # MODULO: SIMULATORE OBBLIGAZIONI & BTP (PARTE 2/2 - CALCOLO & GRAFICO)
    # ==========================================================================
    if st.button("🏛️ Calcola Rendimenti & Genera Piano Cedolare", type="primary", use_container_width=True, key="btn_run_bond"):
        try:
            lista_tassi_annui = [float(x.strip()) / 100.0 for x in bond_tassi_str.split(",") if x.strip() != ""]
        except ValueError:
            st.error("❌ Formato tassi non valido. Inserisci solo numeri separati da virgola (es. 3.70, 3.70, 4.10).")
            st.stop()

        if not lista_tassi_annui:
            st.error("❌ Inserisci almeno un tasso cedolare annuo (usa 0.0 per i BOT Zero Coupon).")
            st.stop()

        anni_durata = len(lista_tassi_annui)
        cedole_totali = anni_durata * freq_annua_num
        esborso_iniziale = -(bond_nominale * (bond_prezzo / 100.0))

        scarto_rimborso = bond_nominale - abs(esborso_iniziale)
        tassa_capital_gain = max(0.0, scarto_rimborso) * aliquota_num if scarto_rimborso > 0 else 0.0

        flussi_lordi = [esborso_iniziale]
        flussi_netti = [esborso_iniziale]
        flussi_nettissimi = [esborso_iniziale]

        righe_tabella = [{
            "Periodo": "0 (Acquisto)",
            "Anno": 0,
            "Tasso Cedolare Annuo": "-",
            "Flusso Lordo (€)": round(esborso_iniziale, 2),
            "Flusso Netto (€)": round(esborso_iniziale, 2),
            "Bollo Addebitato (€)": 0.0,
            "Flusso Nettissimo (€)": round(esborso_iniziale, 2),
            "Cumulato Nettissimo (€)": round(esborso_iniziale, 2)
        }]

        cumulato_nettissimo = esborso_iniziale

        for p in range(1, cedole_totali + 1):
            anno_idx = (p - 1) // freq_annua_num
            tasso_annuo_corrente = lista_tassi_annui[anno_idx]

            cedola_lorda = bond_nominale * (tasso_annuo_corrente / freq_annua_num)
            cedola_netta = cedola_lorda * (1.0 - aliquota_num)

            bollo_periodo = (bond_nominale * bond_bollo_pct) if (p - 1) % freq_annua_num == 0 else 0.0
            cedola_nettissima = cedola_netta - bollo_periodo

            extra_lordo = 0.0
            extra_netto = 0.0
            etichetta_p = f"Cedola {p}"

            if p == cedole_totali:
                premio_lordo = bond_nominale * (bond_premio_pct / 100.0)
                premio_netto = premio_lordo * (1.0 - aliquota_num)
                extra_lordo = bond_nominale + premio_lordo
                extra_netto = bond_nominale - tassa_capital_gain + premio_netto
                etichetta_p = f"Cedola {p} + Rimborso"

            f_lordo = cedola_lorda + extra_lordo
            f_netto = cedola_netta + extra_netto
            f_nettissimo = cedola_nettissima + extra_netto
            cumulato_nettissimo += f_nettissimo

            flussi_lordi.append(f_lordo)
            flussi_netti.append(f_netto)
            flussi_nettissimi.append(f_nettissimo)

            righe_tabella.append({
                "Periodo": etichetta_p,
                "Anno": anno_idx + 1,
                "Tasso Cedolare Annuo": f"{round(tasso_annuo_corrente * 100, 2)}%",
                "Flusso Lordo (€)": round(f_lordo, 2),
                "Flusso Netto (€)": round(f_netto, 2),
                "Bollo Addebitato (€)": round(-bollo_periodo, 2) if bollo_periodo > 0 else 0.0,
                "Flusso Nettissimo (€)": round(f_nettissimo, 2),
                "Cumulato Nettissimo (€)": round(cumulato_nettissimo, 2)
            })

        guadagno_lordo = sum(flussi_lordi)
        guadagno_netto = sum(flussi_netti)
        guadagno_nettissimo = sum(flussi_nettissimi)

        tir_lordo = _calcola_tir_obbligazione(flussi_lordi, freq_annua_num)
        tir_netto = _calcola_tir_obbligazione(flussi_netti, freq_annua_num)
        tir_nettissimo = _calcola_tir_obbligazione(flussi_nettissimi, freq_annua_num)
        mirr_nettissimo = _calcola_mirr_obbligazione(flussi_nettissimi, freq_annua_num, bond_mirr_reinv)

        capitale_investito_reale = abs(esborso_iniziale)

        st.markdown("### 🎯 Cruscotto Rendimenti a Scadenza")
        k1, k2, k3, k4 = st.columns(4)
        with k1:
            st.metric("TIR Lordo Annuo", f"{round(tir_lordo * 100, 2)} %", f"Guadagno Lordo: + {round(guadagno_lordo, 2)} €")
        with k2:
            st.metric("TIR Netto Annuo (Dopo Tasse)", f"{round(tir_netto * 100, 2)} %", f"Guadagno Netto: + {round(guadagno_netto, 2)} €")
        with k3:
            st.metric("TIR Nettissimo (Tasse + Bollo)", f"{round(tir_nettissimo * 100, 2)} %", f"Guadagno Reale: + {round(guadagno_nettissimo, 2)} €")
        with k4:
            st.metric(f"MIRR Nettissimo (Reinv. {round(bond_mirr_reinv * 100, 2)}%)", f"{round(mirr_nettissimo * 100, 2)} %", f"Rend. Totale Nettissimo: +{round((guadagno_nettissimo / capitale_investito_reale) * 100, 2)} %")

        st.markdown("##### 📊 Tabella Comparativa Lordo vs Netto vs Nettissimo")
        df_riepilogo_kpi = pd.DataFrame({
            "Indicatore Finanziario": [
                "TIR (Tasso Interno di Rendimento Annuo Composto)",
                "Guadagno Totale Monetario (€)",
                "Rendimento Complessivo sull'Intero Periodo (%)",
                "Rendimento Medio Annuo Semplice (%)",
                f"MIRR (TIR Modificato con reinvestimento al {round(bond_mirr_reinv * 100, 2)}%)"
            ],
            "Lordo": [
                f"{round(tir_lordo * 100, 2)} %",
                f"+ {round(guadagno_lordo, 2)} €",
                f"+ {round((guadagno_lordo / capitale_investito_reale) * 100, 2)} %",
                f"{round((guadagno_lordo / capitale_investito_reale / anni_durata) * 100, 2)} %",
                "—"
            ],
            "Netto (Dopo Ritenuta Fiscale)": [
                f"{round(tir_netto * 100, 2)} %",
                f"+ {round(guadagno_netto, 2)} €",
                f"+ {round((guadagno_netto / capitale_investito_reale) * 100, 2)} %",
                f"{round((guadagno_netto / capitale_investito_reale / anni_durata) * 100, 2)} %",
                "—"
            ],
            "Nettissimo (Dopo Tasse + Bollo 0,20%)": [
                f"{round(tir_nettissimo * 100, 2)} %",
                f"+ {round(guadagno_nettissimo, 2)} €",
                f"+ {round((guadagno_nettissimo / capitale_investito_reale) * 100, 2)} %",
                f"{round((guadagno_nettissimo / capitale_investito_reale / anni_durata) * 100, 2)} %",
                f"{round(mirr_nettissimo * 100, 2)} %"
            ]
        })
        st.dataframe(df_riepilogo_kpi, use_container_width=True, hide_index=True)

        st.markdown("##### 📈 Evoluzione Flussi Cedolari Periodici & Capitale Cumulato")
        df_piano = pd.DataFrame(righe_tabella)
        df_solo_cedole = df_piano.iloc[1:].copy()

        cedole_pure_nettissime = [
            f - (bond_nominale if i == len(flussi_nettissimi[1:]) - 1 else 0.0)
            for i, f in enumerate(flussi_nettissimi[1:])
        ]
        cedole_pure_lorde = [
            f - (bond_nominale if i == len(flussi_lordi[1:]) - 1 else 0.0)
            for i, f in enumerate(flussi_lordi[1:])
        ]

        fig_bond = make_subplots(specs=[[{"secondary_y": True}]])
        fig_bond.add_trace(
            grp.Bar(
                x=df_solo_cedole["Periodo"],
                y=cedole_pure_lorde,
                name="Flusso Cedolare Lordo (€)",
                marker_color="rgba(56, 189, 248, 0.35)"
            ),
            secondary_y=False
        )
        fig_bond.add_trace(
            grp.Bar(
                x=df_solo_cedole["Periodo"],
                y=cedole_pure_nettissime,
                name="Flusso Cedolare Nettissimo (€)",
                marker_color="#22c55e"
            ),
            secondary_y=False
        )
        fig_bond.add_trace(
            grp.Scatter(
                x=df_piano["Periodo"],
                y=df_piano["Cumulato Nettissimo (€)"],
                mode="lines+markers",
                name="Saldo Cumulato Nettissimo (€)",
                line=dict(color="#f59e0b", width=2.5)
            ),
            secondary_y=True
        )

        fig_bond.update_layout(
            template="plotly_dark",
            barmode="overlay",
            height=450,
            margin=dict(l=20, r=20, t=30, b=20),
            dragmode="pan",
            hovermode="x unified",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        fig_bond.update_yaxes(title_text="Incasso Singola Cedola (€)", secondary_y=False, fixedrange=False)
        fig_bond.update_yaxes(title_text="Saldo Cumulato Nettissimo (€)", secondary_y=True, showgrid=False, fixedrange=False)
        fig_bond.update_xaxes(fixedrange=False)

        st.plotly_chart(fig_bond, use_container_width=True, key="chart_bond_cashflow", config={"scrollZoom": True})

        st.markdown("##### 📋 Scadenzario Completo dei Flussi di Cassa")
        st.dataframe(df_piano, use_container_width=True, hide_index=True)

        csv_bond = df_piano.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="📥 Esporta Piano Cedolare in CSV (Excel)",
            data=csv_bond,
            file_name=f"simulazione_obbligazione_{anni_durata}Y.csv",
            mime="text/csv"
        )
# ==============================================================================
# MODULO: GESTIONE PORTAFOGLIO LIVE (PARTE 1/2 - MULTI-PORTAFOGLIO & POSIZIONI)
# ==============================================================================
if scelta_modulo == "⚖️ Gestione Portafoglio Live (Gross/Net & Corr)":

    st.subheader("⚖️ Gestione Portafoglio Live: Ribilanciamento, Gross/Net Exposure & Correlazione")

    with st.expander("📖 Guida Quantitativa: Esposizione Gross/Net, Ribilanciamento Risk-Parity & Correlazione", expanded=False):
        st.markdown("""
        ### 🎯 Cosa studia questo modulo?
        Monitora il **rischio aggregato del portafoglio nel suo insieme** anziché valutare i singoli trade in isolamento:
        1. **Multi-Portafoglio Indipendente:** Puoi separare i tuoi capitali (es. *Principale (Fineco)*, *ETF & PAC*, *Speculativo*) oppure analizzarli tutti insieme nella vista aggregata.
        2. **Gross & Net Exposure:** Misura la leva complessiva impiegata rispetto al NAV (`Gross`) e la reale direzionalità netta Long/Short (`Net`).
        3. **Simulatore Ribilanciamento Risk-Parity (con Commissioni Fineco):** Pesa ogni titolo sull'inverso della sua volatilità annua ($1 / \\sigma$), calcolando le quote da comprare/vendere, l'impatto delle commissioni Fineco (`19,00 €` / `9,99 €` / `0,00 € ETF`), il **Nuovo PMC** e il **Bilancio di Cassa**.
        4. **Matrice di Correlazione & Analisi Storica Multi-Asset:** Evidenzia se più posizioni aperte si muovono all'unisono e confronta i rendimenti storici e i tempi massimi di recupero (*Underwater*).
        """)

    FILE_POS_LIVE = "posizioni_z.json"
    db_live_pf = carica_json_cloud(FILE_POS_LIVE)

    # 1. SELETTORE MULTI-PORTAFOGLIO (CON CREAZIONE AL VOLO)
    portafogli_esistenti = sorted(list({
        str(v.get("Portafoglio", "Principale (Fineco)")).strip()
        for v in db_live_pf.values()
        if isinstance(v, dict) and v.get("Direzione") in ["LONG", "SHORT"]
    }))
    if "Principale (Fineco)" not in portafogli_esistenti:
        portafogli_esistenti.insert(0, "Principale (Fineco)")

    pf_sel_c1, pf_sel_c2 = st.columns([1.6, 1.4])
    with pf_sel_c1:
        opzioni_vista_pf = ["🌐 Tutti i Portafogli (Vista Aggregata)"] + portafogli_esistenti + ["➕ Crea Nuovo Portafoglio..."]
        scelta_pf_attivo = st.selectbox(
            "🗂️ Seleziona Portafoglio da Gestire / Analizzare:",
            options=opzioni_vista_pf,
            index=1,
            key="t39_sel_nome_pf"
        )
    with pf_sel_c2:
        if scelta_pf_attivo == "➕ Crea Nuovo Portafoglio...":
            nome_pf_corrente = st.text_input("Nome Nuovo Portafoglio:", value="ETF & PAC", key="t39_nuovo_nome_pf").strip()
            if not nome_pf_corrente:
                nome_pf_corrente = "Principale (Fineco)"
        elif "Tutti i Portafogli" in scelta_pf_attivo:
            nome_pf_corrente = "Principale (Fineco)"
        else:
            nome_pf_corrente = scelta_pf_attivo
        st.markdown("<div style='padding-top: 28px;'></div>", unsafe_allow_html=True)
        st.caption(f"📌 Portafoglio destinazione per nuovi ordini: **{nome_pf_corrente}**")

    if st.session_state.get("pf_ultimo_selezionato") != scelta_pf_attivo:
        st.session_state["pf_ultimo_selezionato"] = scelta_pf_attivo
        if "pf_live_cache" in st.session_state:
            del st.session_state["pf_live_cache"]
    # 2. PANNELLO GESTIONE POSIZIONI REALI (AGGIUNGI / MODIFICA / CHIUDI + SYNC GITHUB)
    with st.expander("➕ Aggiungi / Modifica / Chiudi Posizione Reale (Sync Cloud GitHub)", expanded=True):
        tab_add_p, tab_del_p = st.tabs(["➕ Nuova Posizione Reale", "✏️ Modifica / Chiudi Posizioni Aperte"])

        with tab_add_p:
            ap1, ap2, ap3, ap4, ap5, ap6 = st.columns([1.0, 0.9, 0.9, 1.0, 1.1, 1.1])
            with ap1:
                add_pf_tk = st.text_input("Ticker:", value="NVDA", key="pf_add_tk").strip().upper()
            with ap2:
                add_pf_dir = st.selectbox("Direzione:", ["LONG", "SHORT"], key="pf_add_dir")
            with ap3:
                add_pf_pz = st.number_input("Quantità (Pz):", min_value=0.01, value=10.0, step=1.0, key="pf_add_pz")
            with ap4:
                add_pf_prz = st.number_input("Prezzo Carico:", min_value=0.0001, value=135.0, step=0.5, key="pf_add_prz")
            with ap5:
                add_pf_strat = st.selectbox("Strategia:", ["FinecoX Manuale", "Breakout Swing", "Triple-POC", "Scanner 8-Pilastri", "Pairs / Hedge"], key="pf_add_strat")
            with ap6:
                add_pf_dest = st.text_input("Portafoglio:", value=nome_pf_corrente, key="pf_add_dest").strip() or "Principale (Fineco)"

            if st.button("💾 Salva Posizione Reale & Sincronizza su GitHub", type="primary", use_container_width=True, key="btn_save_pos_live"):
                if add_pf_tk:
                    ok_s, msg_s = registra_posizione_in_portafoglio(add_pf_tk, add_pf_dir, add_pf_pz, add_pf_prz, strategia=add_pf_strat)
                    db_tmp_pf = carica_json_cloud(FILE_POS_LIVE)
                    if db_tmp_pf:
                        ultima_k = list(db_tmp_pf.keys())[-1]
                        db_tmp_pf[ultima_k]["Portafoglio"] = add_pf_dest
                        ok_s, msg_s = salva_json_cloud(FILE_POS_LIVE, db_tmp_pf, f"Aggiunto {add_pf_tk} in {add_pf_dest}")
                    if "pf_live_cache" in st.session_state:
                        del st.session_state["pf_live_cache"]
                    if ok_s:
                        st.success(f"✅ Posizione **{add_pf_dir} {add_pf_tk}** salvata in **{add_pf_dest}** e sincronizzata su GitHub!")
                    else:
                        st.warning(f"⚠️ Salvata in locale, ma sync GitHub non riuscito ({msg_s}).")
                    st.rerun()

        with tab_del_p:
            chiavi_valide_pf = [
                k for k, v in db_live_pf.items()
                if isinstance(v, dict)
                and v.get("Direzione") in ["LONG", "SHORT"]
                and ("Tutti i Portafogli" in scelta_pf_attivo or str(v.get("Portafoglio", "Principale (Fineco)")).strip() == nome_pf_corrente)
            ]
            if chiavi_valide_pf:
                id_pos_sel = st.selectbox(
                    "Seleziona posizione da modificare o chiudere:",
                    options=chiavi_valide_pf,
                    format_func=lambda k: f"[{db_live_pf[k].get('Portafoglio', 'Principale (Fineco)')}] {db_live_pf[k].get('Direzione')} {db_live_pf[k].get('Ticker_Puro', k)} — {db_live_pf[k].get('Taglia_Pz')} pz @ {db_live_pf[k].get('Prezzo_Ingresso')}",
                    key="pf_sel_manage_pos"
                )

                pos_curr = db_live_pf[id_pos_sel]
                st.markdown("##### ✏️ Modifica Dati Posizione Selezionata")
                ed1, ed2, ed3, ed4, ed5, ed6 = st.columns([1.0, 0.9, 0.9, 1.0, 1.1, 1.1])
                with ed1:
                    edit_tk = st.text_input("Ticker:", value=str(pos_curr.get("Ticker_Puro", "")), key=f"ed_tk_{id_pos_sel}").strip().upper()
                with ed2:
                    dir_att = str(pos_curr.get("Direzione", "LONG"))
                    edit_dir = st.selectbox("Direzione:", ["LONG", "SHORT"], index=0 if dir_att == "LONG" else 1, key=f"ed_dir_{id_pos_sel}")
                with ed3:
                    edit_pz = st.number_input("Quantità (Pz):", min_value=0.01, value=float(pos_curr.get("Taglia_Pz", 1.0)), step=1.0, key=f"ed_pz_{id_pos_sel}")
                with ed4:
                    edit_prz = st.number_input("Prezzo Carico:", min_value=0.0001, value=float(pos_curr.get("Prezzo_Ingresso", 1.0)), step=0.1, key=f"ed_prz_{id_pos_sel}")
                with ed5:
                    opz_strat = ["FinecoX Manuale", "Breakout Swing", "Triple-POC", "Scanner 8-Pilastri", "Pairs / Hedge", "Portafoglio Reale"]
                    strat_att = str(pos_curr.get("Strategia", "FinecoX Manuale"))
                    if strat_att not in opz_strat:
                        opz_strat.append(strat_att)
                    edit_strat = st.selectbox("Strategia:", opz_strat, index=opz_strat.index(strat_att), key=f"ed_st_{id_pos_sel}")
                with ed6:
                    edit_pf_dest = st.text_input("Portafoglio:", value=str(pos_curr.get("Portafoglio", "Principale (Fineco)")), key=f"ed_pf_{id_pos_sel}").strip() or "Principale (Fineco)"

                b_ed1, b_ed2 = st.columns(2)
                with b_ed1:
                    if st.button("💾 Salva Modifica & Aggiorna Cloud", type="primary", use_container_width=True, key=f"btn_save_edit_{id_pos_sel}"):
                        if edit_tk:
                            db_live_pf[id_pos_sel]["Ticker_Puro"] = edit_tk
                            db_live_pf[id_pos_sel]["Direzione"] = edit_dir
                            db_live_pf[id_pos_sel]["Taglia_Pz"] = round(float(edit_pz), 4)
                            db_live_pf[id_pos_sel]["Prezzo_Ingresso"] = round(float(edit_prz), 4)
                            db_live_pf[id_pos_sel]["Strategia"] = edit_strat
                            db_live_pf[id_pos_sel]["Portafoglio"] = edit_pf_dest
                            ok_ed, msg_ed = salva_json_cloud(FILE_POS_LIVE, db_live_pf, f"Modificata posizione {edit_tk}")
                            if "pf_live_cache" in st.session_state:
                                del st.session_state["pf_live_cache"]
                            if ok_ed:
                                st.toast(f"Posizione {edit_tk} aggiornata e sincronizzata su GitHub!", icon="✅")
                            else:
                                st.warning(f"⚠️ Salvata in locale, ma sync GitHub non riuscito ({msg_ed}).")
                            st.rerun()
                with b_ed2:
                    if st.button("🗑️ Chiudi Posizione & Rimuovi", use_container_width=True, key=f"btn_close_pos_{id_pos_sel}"):
                        nome_chiusa = db_live_pf[id_pos_sel].get("Ticker_Puro", id_pos_sel)
                        del db_live_pf[id_pos_sel]
                        salva_json_cloud(FILE_POS_LIVE, db_live_pf, f"Chiusa posizione {nome_chiusa}")
                        if "pf_live_cache" in st.session_state:
                            del st.session_state["pf_live_cache"]
                        st.toast(f"Posizione {nome_chiusa} chiusa e rimossa dal portafoglio!", icon="🗑️")
                        st.rerun()
            else:
                st.info(f"📭 Nessuna posizione aperta nel portafoglio **{scelta_pf_attivo}**. Aggiungine una nella scheda accanto.")
    # 3. PARAMETRI NAV, LEVA & FILTRO POSIZIONI ATTIVE DEL PORTAFOGLIO SCELTO
    pf_c1, pf_c2, pf_c3 = st.columns(3)
    with pf_c1:
        pf_nav = st.number_input("NAV / Capitale Portafoglio Selezionato ($/€):", min_value=500, value=12000, step=500, key="t39_pf_nav_in")
    with pf_c2:
        pf_max_gross = st.slider("Limite Max Gross Exposure (%):", min_value=50, max_value=300, value=150, step=10, key="t39_pf_gross_lim")
    with pf_c3:
        pf_corr_alert = st.slider("Soglia Allarme Correlazione Live:", min_value=0.50, max_value=0.95, value=0.75, step=0.05, key="t39_pf_corr_lim")

    posizioni_attive_pf = []
    for k_pf, v_pf in db_live_pf.items():
        if isinstance(v_pf, dict) and v_pf.get("Direzione") in ["LONG", "SHORT"]:
            pf_item_nome = str(v_pf.get("Portafoglio", "Principale (Fineco)")).strip()
            if "Tutti i Portafogli" not in scelta_pf_attivo and pf_item_nome != nome_pf_corrente:
                continue
            tk_clean_pf = str(v_pf.get("Ticker_Puro", str(k_pf).split("_")[0])).upper()
            posizioni_attive_pf.append({
                "Ticker": tk_clean_pf,
                "Portafoglio": pf_item_nome,
                "Direzione": v_pf.get("Direzione"),
                "Pezzi": float(v_pf.get("Taglia_Pz", 0.0)),
                "Prezzo_Ingresso": float(v_pf.get("Prezzo_Ingresso", 0.0)),
                "Strategia": v_pf.get("Strategia", "Portafoglio Reale")
            })

    if not posizioni_attive_pf:
        st.info(f"ℹ️ Nessuna posizione reale in **{scelta_pf_attivo}**. Caricata simulazione di esempio (aggiungi una posizione reale sopra per sostituirla):")
        posizioni_attive_pf = [
            {"Ticker": "NVDA", "Portafoglio": nome_pf_corrente, "Direzione": "LONG", "Pezzi": 80.0, "Prezzo_Ingresso": 135.0, "Strategia": "Simulazione"},
            {"Ticker": "MSFT", "Portafoglio": nome_pf_corrente, "Direzione": "LONG", "Pezzi": 25.0, "Prezzo_Ingresso": 420.0, "Strategia": "Simulazione"},
            {"Ticker": "GLD", "Portafoglio": nome_pf_corrente, "Direzione": "LONG", "Pezzi": 40.0, "Prezzo_Ingresso": 240.0, "Strategia": "Simulazione"}
        ]
    # ==========================================================================
    # MODULO: GESTIONE PORTAFOGLIO LIVE (PARTE 2/2 - ESPOSIZIONI, RIBILANCIO & STORICO)
    # ==========================================================================
    if st.button("⚖️ Calcola Esposizione Live & Correlazione Portafoglio", type="primary", use_container_width=True, key="t39_btn_pf_live"):
        tickers_pf = list(dict.fromkeys([p["Ticker"] for p in posizioni_attive_pf]))
        with st.spinner("Scaricamento quotazioni live e calcolo matrice di correlazione..."):
            raw_dl_pf = yf.download(tickers=tickers_pf, period="6mo", interval="1d", auto_adjust=True, progress=False)
            if isinstance(raw_dl_pf.columns, pd.MultiIndex):
                dl_pf = raw_dl_pf["Close"].copy()
            elif "Close" in raw_dl_pf.columns:
                dl_pf = raw_dl_pf[["Close"]].rename(columns={"Close": tickers_pf[0]})
            else:
                dl_pf = raw_dl_pf.copy()

            if isinstance(dl_pf, pd.Series):
                dl_pf = dl_pf.to_frame(name=tickers_pf[0])

            dl_pf = dl_pf.ffill().dropna(how="all")

        long_usd, short_usd = 0.0, 0.0
        righe_pf_tab = []
        vols_dict = {}

        for p_item in posizioni_attive_pf:
            tk = p_item["Ticker"]
            nome_esteso = _ottieni_descrizione_ticker(tk)
            p_live = float(dl_pf[tk].dropna().iloc[-1]) if tk in dl_pf.columns and not dl_pf[tk].dropna().empty else p_item["Prezzo_Ingresso"]
            nozionale = p_item["Pezzi"] * p_live
            costo_iniziale = p_item["Pezzi"] * p_item["Prezzo_Ingresso"]
            pnl_open = ((p_live - p_item["Prezzo_Ingresso"]) * p_item["Pezzi"]) if p_item["Direzione"] == "LONG" else ((p_item["Prezzo_Ingresso"] - p_live) * p_item["Pezzi"])
            pnl_pct = (pnl_open / costo_iniziale * 100.0) if costo_iniziale > 0 else 0.0

            if p_item["Direzione"] == "LONG":
                long_usd += nozionale
            else:
                short_usd += nozionale

            vol_tk = float(dl_pf[tk].dropna().pct_change().dropna().std() * np.sqrt(252)) if tk in dl_pf.columns else 0.25
            vols_dict[tk] = max(0.05, vol_tk if not np.isnan(vol_tk) else 0.25)

            righe_pf_tab.append({
                "Portafoglio": p_item.get("Portafoglio", "Principale (Fineco)"),
                "Ticker": tk,
                "Nome Titolo": nome_esteso,
                "Direzione": f"🟢 {p_item['Direzione']}" if p_item["Direzione"] == "LONG" else f"🔴 {p_item['Direzione']}",
                "Direzione_Raw": p_item["Direzione"],
                "Pezzi": round(p_item["Pezzi"], 2),
                "PMC": round(p_item["Prezzo_Ingresso"], 2),
                "Prezzo Live": round(p_live, 2),
                "Controvalore": round(nozionale, 2),
                "Peso % NAV": round((nozionale / pf_nav) * 100.0, 1),
                "PnL Aperto": round(pnl_open, 2),
                "PnL %": round(pnl_pct, 2)
            })

        st.session_state["pf_live_cache"] = {
            "righe_pf_tab": righe_pf_tab,
            "vols_dict": vols_dict,
            "long_usd": long_usd,
            "short_usd": short_usd,
            "gross_usd": long_usd + short_usd,
            "net_usd": long_usd - short_usd,
            "dl_pf": dl_pf,
            "tickers_pf": tickers_pf
        }

    if "pf_live_cache" in st.session_state and st.session_state["pf_live_cache"]:
        pf_data = st.session_state["pf_live_cache"]
        righe_pf_tab = pf_data["righe_pf_tab"]
        vols_dict = pf_data["vols_dict"]
        long_usd = pf_data["long_usd"]
        short_usd = pf_data["short_usd"]
        gross_usd = pf_data["gross_usd"]
        net_usd = pf_data["net_usd"]
        dl_pf = pf_data["dl_pf"]
        tickers_pf = pf_data["tickers_pf"]

        gross_pct = (gross_usd / pf_nav) * 100.0
        net_pct = (net_usd / pf_nav) * 100.0
        pnl_totale_pf = sum(float(r["PnL Aperto"]) for r in righe_pf_tab)

        k1, k2, k3, k4 = st.columns(4)
        with k1:
            st.metric("Gross Exposure (Lorda)", f"{gross_usd:,.2f}", f"{gross_pct:.1f}% del NAV (Lim: {pf_max_gross}%)")
        with k2:
            st.metric("Net Exposure (Netta)", f"{net_usd:,.2f}", f"{net_pct:+.1f}% Direzionalità")
        with k3:
            st.metric("PnL Aperto Complessivo", f"{pnl_totale_pf:+,.2f}", f"Long: {long_usd:,.0f} | Short: {short_usd:,.0f}", delta_color="normal")
        with k4:
            stato_risk = "🚨 FUORI LIMITE GROSS" if gross_pct > pf_max_gross else "✅ ESPOSIZIONE BILANCIATA"
            st.metric("Stato Rischio Live", stato_risk, f"{len(righe_pf_tab)} posizioni ({scelta_pf_attivo})")

        # 1. TABELLA PORTAFOGLIO PURO (SOLO CAMPI ESSENZIALI CON SCALA CROMATICA P/L)
        st.markdown(f"##### 📋 Portafoglio Attivo — **{scelta_pf_attivo}**")
        df_pf_puro = pd.DataFrame(righe_pf_tab)
        prefisso_col_pf = ["Portafoglio"] if "Tutti i Portafogli" in scelta_pf_attivo else []
        cols_pure = prefisso_col_pf + ["Ticker", "Nome Titolo", "Direzione", "Pezzi", "PMC", "Prezzo Live", "Controvalore", "Peso % NAV", "PnL Aperto", "PnL %"]

        if not all(c in df_pf_puro.columns for c in cols_pure):
            del st.session_state["pf_live_cache"]
            st.info("🔄 Aggiornamento struttura tabella: clicca di nuovo su **⚖️ Calcola Esposizione Live & Correlazione Portafoglio**.")
            st.stop()

        def _stile_pnl_pf(val):
            try:
                v = float(val)
                if v > 0:
                    return "color: #22c55e; background-color: rgba(34, 197, 94, 0.16); font-weight: 700;"
                elif v < 0:
                    return "color: #ef4444; background-color: rgba(239, 68, 68, 0.16); font-weight: 700;"
            except Exception:
                pass
            return "color: #94a3b8;"

        styler_pf = df_pf_puro[cols_pure].style
        if hasattr(styler_pf, "map"):
            styler_pf = styler_pf.map(_stile_pnl_pf, subset=["PnL Aperto", "PnL %"])
        else:
            styler_pf = styler_pf.applymap(_stile_pnl_pf, subset=["PnL Aperto", "PnL %"])

        df_pf_styled = styler_pf.format({
            "Pezzi": "{:.2f}",
            "PMC": "{:.2f}",
            "Prezzo Live": "{:.2f}",
            "Controvalore": "{:,.2f}",
            "Peso % NAV": "{:.1f}%",
            "PnL Aperto": "{:+,.2f}",
            "PnL %": "{:+.2f}%"
        })
        st.dataframe(df_pf_styled, use_container_width=True, hide_index=True)
        # 2. POPUP INTERATTIVO PER DECIDERE IL RIBILANCIAMENTO (CON COMMISSIONI FINECO & MULTI-PORTAFOGLIO)
        @st.dialog(f"⚖️ Simulatore Ribilanciamento — {scelta_pf_attivo}", width="large")
        def _apri_simulatore_rib():
            cfg_d1, cfg_d2 = st.columns([1.3, 1.2])
            with cfg_d1:
                base_rib = st.radio(
                    "Base di calcolo per il ribilanciamento:",
                    ["Capitale Attualmente Investito (Gross Exposure)", "Intero NAV / Capitale Totale"],
                    horizontal=False,
                    key="t39_base_rib_dialog"
                )
            with cfg_d2:
                piano_fee_rib = st.selectbox(
                    "Profilo Commissionale Fineco (Apertura / Chiusura):",
                    [
                        "Conto Standard — 19,00 € (Nessun eseguito nel mese / Base)",
                        "Conto Standard — 9,99 € (Fascia commissionale intermedia)",
                        "ETF Zero Commissioni — 0,00 € (ETF Fineco / Replay / Promo)"
                    ],
                    index=0,
                    key="t39_fee_rib_dialog"
                )

            def _calc_comm_fineco_rib(controvalore):
                if controvalore <= 0:
                    return 0.0
                if "19,00" in piano_fee_rib:
                    return 19.00
                elif "9,99" in piano_fee_rib:
                    return 9.99
                return 0.0

            capitale_rif_rib = gross_usd if "Investito" in base_rib else float(pf_nav)
            inv_vols = {k: 1.0 / v for k, v in vols_dict.items()}
            tot_inv = sum(inv_vols.values())
            vol_media_pf = float(np.mean(list(vols_dict.values()))) * 100.0

            righe_rib = []
            tot_incasso_vendite_netto = 0.0
            tot_spesa_acquisti_lorda = 0.0
            tot_commissioni_rib = 0.0
            tot_pnl_realizzato_netto = 0.0
            tot_pnl_aperto_post = 0.0

            for _, r in df_pf_puro.iterrows():
                tk_r = r["Ticker"]
                pf_r = r["Portafoglio"]
                pz_att_r = float(r["Pezzi"])
                p_carico_r = float(r["PMC"])
                p_live_r = float(r["Prezzo Live"])
                noz_att_r = float(r["Controvalore"])
                dir_raw = r["Direzione_Raw"]
                vol_ann_r = vols_dict[tk_r] * 100.0

                peso_att_base = (noz_att_r / capitale_rif_rib) * 100.0 if capitale_rif_rib > 0 else 0.0
                target_pct = (inv_vols[tk_r] / tot_inv) * 100.0
                noz_target = capitale_rif_rib * (target_pct / 100.0)
                diff_noz = noz_target - noz_att_r
                diff_pz = int(round(diff_noz / p_live_r)) if p_live_r > 0 else 0
                nuove_pz = max(0.0, pz_att_r + diff_pz)

                if diff_pz > 0:
                    val_operazione = diff_pz * p_live_r
                    comm_op = _calc_comm_fineco_rib(val_operazione)
                    tot_commissioni_rib += comm_op
                    tot_spesa_acquisti_lorda += (val_operazione + comm_op)

                    nuovo_pmc = ((pz_att_r * p_carico_r) + val_operazione + comm_op) / nuove_pz if nuove_pz > 0 else p_live_r
                    azione_str = f"🟢 COMPRA +{diff_pz} pz"
                    pnl_real_str = "0.00 (Acquisto)"
                    if vol_ann_r < vol_media_pf:
                        motivo_str = f"Difensivo (Vol. {vol_ann_r:.0f}% < {vol_media_pf:.0f}%): peso {peso_att_base:.1f}% → {target_pct:.1f}%"
                    else:
                        motivo_str = f"Sottopesato ({peso_att_base:.1f}% → {target_pct:.1f}%): allinea al rischio"

                elif diff_pz < 0:
                    pz_vendute = min(pz_att_r, abs(diff_pz))
                    val_operazione = pz_vendute * p_live_r
                    comm_op = _calc_comm_fineco_rib(val_operazione)
                    tot_commissioni_rib += comm_op
                    tot_incasso_vendite_netto += (val_operazione - comm_op)

                    nuovo_pmc = p_carico_r if nuove_pz > 0 else 0.0
                    pnl_lordo = ((p_live_r - p_carico_r) * pz_vendute) if dir_raw == "LONG" else ((p_carico_r - p_live_r) * pz_vendute)
                    pnl_netto = pnl_lordo - comm_op
                    tot_pnl_realizzato_netto += pnl_netto

                    azione_str = f"🔴 VENDI -{int(pz_vendute)} pz"
                    pnl_real_str = f"{'🟢' if pnl_netto >= 0 else '🔴'} {pnl_netto:+,.2f}"
                    if vol_ann_r > vol_media_pf * 1.15 and peso_att_base > target_pct + 2:
                        motivo_str = f"Alta vol. ({vol_ann_r:.0f}%) + peso eccessivo ({peso_att_base:.1f}% → {target_pct:.1f}%)"
                    elif vol_ann_r > vol_media_pf * 1.15:
                        motivo_str = f"Volatilità elevata ({vol_ann_r:.0f}% vs media {vol_media_pf:.0f}%)"
                    else:
                        motivo_str = f"Concentrazione eccessiva ({peso_att_base:.1f}% vs target {target_pct:.1f}%)"

                else:
                    comm_op = 0.0
                    nuovo_pmc = p_carico_r
                    azione_str = "✅ In Target"
                    pnl_real_str = "0.00"
                    motivo_str = f"Peso già allineato ({peso_att_base:.1f}% | Vol. {vol_ann_r:.0f}%)"

                nuovo_pnl_aperto = ((p_live_r - nuovo_pmc) * nuove_pz) if dir_raw == "LONG" else ((nuovo_pmc - p_live_r) * nuove_pz)
                tot_pnl_aperto_post += nuovo_pnl_aperto

                righe_rib.append({
                    "Portafoglio": pf_r,
                    "Ticker": tk_r,
                    "Delta_Pz": diff_pz,
                    "Azione": azione_str,
                    "Comm. Fineco": round(comm_op, 2),
                    "Pz Post": round(nuove_pz, 2),
                    "PMC Attuale": round(p_carico_r, 2),
                    "Nuovo PMC": round(nuovo_pmc, 2),
                    "Nuovo PnL Aperto": round(nuovo_pnl_aperto, 2),
                    "PnL Realizzato Netto": pnl_real_str,
                    "Motivo": motivo_str
                })

            df_rib_dialog = pd.DataFrame(righe_rib).sort_values(by="Delta_Pz", ascending=False).reset_index(drop=True)
            saldo_cassa_netto = tot_incasso_vendite_netto - tot_spesa_acquisti_lorda

            c1, c2, c3, c4, c5 = st.columns(5)
            with c1:
                st.metric("🔴 Incasso Netto Vendite", f"+ {tot_incasso_vendite_netto:,.2f}", "Già dedotte comm. vendita", delta_color="off")
            with c2:
                st.metric("🟢 Esborso Totale Acquisti", f"- {tot_spesa_acquisti_lorda:,.2f}", "Comprese comm. acquisto", delta_color="off")
            with c3:
                st.metric("🧾 Totale Comm. Fineco", f"- {tot_commissioni_rib:,.2f}", f"Su {int((df_rib_dialog['Delta_Pz'] != 0).sum())} ordini", delta_color="off")
            with c4:
                st.metric("⚖️ Saldo Netto Cassa", f"{saldo_cassa_netto:+,.2f}", "Liberata" if saldo_cassa_netto >= 0 else "Extra richiesta")
            with c5:
                st.metric("💰 PnL Realizzato Netto", f"{tot_pnl_realizzato_netto:+,.2f}", f"PnL Aperto Post: {tot_pnl_aperto_post:+,.2f}")

            cols_rib_show = [c for c in df_rib_dialog.columns if c not in ["Delta_Pz"] + ([] if "Tutti i Portafogli" in scelta_pf_attivo else ["Portafoglio"])]
            st.dataframe(df_rib_dialog[cols_rib_show], use_container_width=True, hide_index=True)

            if st.button("✅ Ho eseguito gli ordini: Aggiorna Quantità & Nuovi PMC (incl. Comm.) su GitHub", type="primary", use_container_width=True, key="btn_apply_rib_cloud"):
                db_agg = carica_json_cloud(FILE_POS_LIVE)
                mappa_nuovi = {(row["Portafoglio"], row["Ticker"]): (row["Pz Post"], row["Nuovo PMC"]) for _, row in df_rib_dialog.iterrows()}
                for k_p, v_p in list(db_agg.items()):
                    if isinstance(v_p, dict):
                        tk_p = str(v_p.get("Ticker_Puro", "")).upper()
                        pf_p = str(v_p.get("Portafoglio", "Principale (Fineco)")).strip()
                        if (pf_p, tk_p) in mappa_nuovi:
                            pz_n, pmc_n = mappa_nuovi[(pf_p, tk_p)]
                            if pz_n <= 0:
                                del db_agg[k_p]
                            else:
                                db_agg[k_p]["Taglia_Pz"] = round(float(pz_n), 4)
                                db_agg[k_p]["Prezzo_Ingresso"] = round(float(pmc_n), 4)
                salva_json_cloud(FILE_POS_LIVE, db_agg, f"Ribilanciamento Risk-Parity ({scelta_pf_attivo})")
                del st.session_state["pf_live_cache"]
                st.rerun()

        if st.button("⚖️ Simula Ribilanciamento, Nuovo PMC & Motivi (Apri Finestra Decisionale)", type="secondary", use_container_width=True, key="btn_open_rib_dialog"):
            _apri_simulatore_rib()
        if len(tickers_pf) >= 2:
            st.markdown("##### 🔥 Matrice di Correlazione Live tra le Posizioni già Aperte")
            rets_live = dl_pf.pct_change().dropna(how="all")
            corr_live = rets_live.corr(min_periods=10).fillna(0.0)

            z_vals = corr_live.values.astype(float)
            text_vals = np.round(z_vals, 2).astype(str)

            fig_cp = grp.Figure(data=grp.Heatmap(
                z=z_vals,
                x=list(corr_live.columns),
                y=list(corr_live.index),
                colorscale="RdBu",
                zmin=-1.0,
                zmax=1.0,
                text=text_vals,
                texttemplate="%{text}",
                textfont=dict(size=12, color="white"),
                showscale=True
            ))
            fig_cp.update_layout(
                template="plotly_dark",
                height=420,
                margin=dict(l=20, r=20, t=20, b=20),
                yaxis=dict(autorange="reversed")
            )
            st.plotly_chart(fig_cp, use_container_width=True, key="t39_chart_pf_live_corr", config={"scrollZoom": True})

            cols_c = list(corr_live.columns)
            for i_c in range(len(cols_c)):
                for j_c in range(i_c + 1, len(cols_c)):
                    val_c = float(corr_live.iloc[i_c, j_c])
                    if abs(val_c) >= pf_corr_alert:
                        st.warning(f"⚠️ **Concentrazione Rischio Rilevata:** `{cols_c[i_c]}` e `{cols_c[j_c]}` hanno correlazione live pari a **{val_c:.2f}** (sopra soglia {pf_corr_alert}).")
        st.markdown("---")
        with st.expander("📊 Analisi Storica Multi-Asset (Rolling Returns, Underwater & Rendimenti Periodici)", expanded=True):
            with st.expander("📖 Guida Dettagliata: Cosa Analizza Questo Studio e Come Leggere i 5 Grafici", expanded=False):
                st.markdown("""
                ### 🎯 A cosa serve questo studio nel tuo portafoglio?
                Valuta la **qualità strutturale di lungo periodo** dei titoli in portafoglio per capire quali asset generano crescita costante e quali invece restano bloccati a lungo in perdita.

                * **📈 1. Price Comparison (Base 100 - Scala Log):** Confronta le pendenze percentuali reali partendo da 100.
                * **🔄 2. Rolling Returns Annui (1Y / 3Y / 5Y):** Finché la linea resta sopra lo `0%`, ogni finestra temporale di quella durata ha chiuso in profitto.
                * **📊 3. Distribuzione Rendimenti:** Una campana stretta e spostata a destra indica stabilità; code lunghe a sinistra indicano forte volatilità.
                * **🌊 4. Drawdown Storico (Curva Underwater %):** Mostra l'entità reale dei cali dai massimi storici.
                * **⏱️ 5. Tabella Rendimenti Periodici & Max Underwater (gg):** Indica il numero massimo di giorni consecutivi passati in perdita prima di tornare in pari.
                """)

            st.caption("Confronto multi-orizzonte su tutti i titoli attualmente presenti nel portafoglio selezionato.")
            c_st1, c_st2 = st.columns([1.2, 1.8])
            with c_st1:
                per_st_pf = st.selectbox("Orizzonte Storico Analisi:", ["2 Anni", "5 Anni", "10 Anni", "Massimo"], index=1, key="t39_st_per_sel")
                mappa_st_pf = {"2 Anni": "2y", "5 Anni": "5y", "10 Anni": "10y", "Massimo": "max"}
            with c_st2:
                roll_anni = st.radio("Finestra Rolling Returns:", ["1 Anno (252g)", "3 Anni (756g)", "5 Anni (1260g)"], horizontal=True, key="t39_st_roll_sel")
                win_roll_gg = {"1 Anno (252g)": 252, "3 Anni (756g)": 756, "5 Anni (1260g)": 1260}[roll_anni]

            with st.spinner("Scaricamento serie storiche estese e calcolo metriche underwater..."):
                raw_st = yf.download(tickers=tickers_pf, period=mappa_st_pf[per_st_pf], interval="1d", auto_adjust=True, progress=False)
                df_st = raw_st["Close"].copy() if isinstance(raw_st.columns, pd.MultiIndex) else raw_st[["Close"]].rename(columns={"Close": tickers_pf[0]})
                if isinstance(df_st, pd.Series):
                    df_st = df_st.to_frame(name=tickers_pf[0])
                df_st = df_st.ffill().dropna(how="all")

            # 1. Price Comparison (Log Scale Base 100)
            fig_log = grp.Figure()
            for tk_s in df_st.columns:
                s_val = df_st[tk_s].dropna()
                if len(s_val) > 5:
                    fig_log.add_trace(grp.Scatter(x=s_val.index, y=(s_val / float(s_val.iloc[0])) * 100.0, mode="lines", name=tk_s))
            fig_log.update_layout(template="plotly_dark", title="1. Price Comparison (Base 100 - Scala Logaritmica)", yaxis_type="log", height=380, margin=dict(l=15, r=15, t=40, b=15))
            applica_crosshair_tv(fig_log, hovermode="x", sync_all_x=False)
            st.plotly_chart(fig_log, use_container_width=True, key="t39_exp_log_px", config={"scrollZoom": True})

            # 2. Rolling Returns & Distribuzione
            col_g1, col_g2 = st.columns([1.4, 1.0])
            fig_roll = grp.Figure()
            fig_hist = grp.Figure()
            for tk_s in df_st.columns:
                s_val = df_st[tk_s].dropna()
                if len(s_val) > win_roll_gg:
                    anni_f = win_roll_gg / 252.0
                    r_roll = (((s_val / s_val.shift(win_roll_gg)) ** (1.0 / anni_f)) - 1.0) * 100.0
                    r_roll = r_roll.dropna()
                    fig_roll.add_trace(grp.Scatter(x=r_roll.index, y=r_roll, mode="lines", name=tk_s))
                    fig_hist.add_trace(grp.Histogram(x=r_roll, name=tk_s, opacity=0.55, nbinsx=30))

            with col_g1:
                fig_roll.add_hline(y=0, line_dash="dash", line_color="rgba(255,255,255,0.4)")
                fig_roll.update_layout(template="plotly_dark", title=f"2. Rolling Returns Annui ({roll_anni})", yaxis_title="CAGR Mobile %", height=350, margin=dict(l=15, r=15, t=40, b=15))
                applica_crosshair_tv(fig_roll, hovermode="x", sync_all_x=False)
                st.plotly_chart(fig_roll, use_container_width=True, key="t39_exp_roll", config={"scrollZoom": True})
            with col_g2:
                fig_hist.update_layout(template="plotly_dark", barmode="overlay", title="3. Distribuzione Rendimenti", xaxis_title="Rendimento %", height=350, margin=dict(l=15, r=15, t=40, b=15))
                st.plotly_chart(fig_hist, use_container_width=True, key="t39_exp_hist", config={"scrollZoom": True})
            # 4. Drawdown Storico (Underwater) & Massimo Periodo Underwater (Giorni)
            fig_uw_pf = grp.Figure()
            righe_periodici = []

            for tk_s in df_st.columns:
                s_val = df_st[tk_s].dropna()
                if len(s_val) < 20:
                    continue
                picco = s_val.cummax()
                dd_s = ((s_val - picco) / picco) * 100.0
                fig_uw_pf.add_trace(grp.Scatter(x=dd_s.index, y=dd_s, mode="lines", name=tk_s))

                sotto_picco = (s_val < picco).values
                max_gg_uw, curr_gg = 0, 0
                for flag in sotto_picco:
                    if flag:
                        curr_gg += 1
                        if curr_gg > max_gg_uw:
                            max_gg_uw = curr_gg
                    else:
                        curr_gg = 0

                def _ret_orizzonte(gg):
                    if len(s_val) > gg:
                        return f"{((float(s_val.iloc[-1]) / float(s_val.iloc[-gg - 1])) - 1.0) * 100.0:+.1f}%"
                    return "N/D"

                righe_periodici.append({
                    "Ticker": tk_s,
                    "1 Anno": _ret_orizzonte(252),
                    "2 Anni": _ret_orizzonte(504),
                    "3 Anni": _ret_orizzonte(756),
                    "5 Anni": _ret_orizzonte(1260),
                    "Max Drawdown": f"{float(dd_s.min()):.1f}%",
                    "Max Underwater (gg)": f"{max_gg_uw} gg"
                })

            fig_uw_pf.update_layout(template="plotly_dark", title="4. Drawdown Storico (Curva Underwater %)", yaxis_title="Drawdown %", height=340, margin=dict(l=15, r=15, t=40, b=15))
            applica_crosshair_tv(fig_uw_pf, hovermode="x", sync_all_x=False)
            st.plotly_chart(fig_uw_pf, use_container_width=True, key="t39_exp_uw", config={"scrollZoom": True})

            st.markdown("##### 5. Tabella Rendimenti Periodici & Tempi Massimi di Recupero (Underwater)")
            st.dataframe(pd.DataFrame(righe_periodici), use_container_width=True, hide_index=True)

# ==============================================================================
# MODULO: REGIME HURST & TEST ADF
# ==============================================================================
if scelta_modulo == "🧭 Regime Hurst & Test ADF":

    st.subheader("🧭 Identificazione Regime di Mercato: Esponente di Hurst & Test ADF")

    with st.expander("📖 Guida Dettagliata all'Utilizzo: Come Scegliere la Strategia Giusta", expanded=False):
        st.markdown("""
        * **🚀 $H > 0.55$ — Regime Persistente (Trend-Following):** I movimenti tendono a continuare nella stessa direzione (ideale per **Breakout Swing & Higher Low**).
        * **🔄 $H < 0.45$ — Regime Anti-Persistente (Mean-Reverting):** Dopo uno strappo, il prezzo tende a tornare indietro verso la media (ideale per **Radar POC & Audit AI**).
        * **🎲 $0.45 \\le H \\le 0.55$ — Moto Browniano (Random Walk):** Rumore casuale; i falsi segnali sono frequenti.
        * **Test ADF:** Un **P-Value < 0.05** conferma che la serie oscilla attorno a un equilibrio stazionario.
        """)

    h_col1, h_col2, h_col3 = st.columns(3)
    with h_col1:
        if "hurst_jump_tk" in st.session_state and st.session_state["hurst_jump_tk"]:
            st.session_state["hurst_tk_in"] = st.session_state.pop("hurst_jump_tk")
        hurst_ticker = st.text_input("Inserisci Ticker:", value="AAPL", key="hurst_tk_in").strip().upper()
    with h_col2:
        hurst_periodo = st.selectbox("Storico Dati:", ["1 Anno", "2 Anni", "3 Anni", "5 Anni", "10 Anni"], index=2, key="hurst_per_sel")
        mappa_per_hurst = {"1 Anno": "1y", "2 Anni": "2y", "3 Anni": "3y", "5 Anni": "5y", "10 Anni": "10y"}
    with h_col3:
        hurst_win = st.slider("Finestra Mobile Hurst (Giorni):", min_value=60, max_value=252, value=126, step=21, key="hurst_win_sl")

    def _calcola_hurst_rs(serie_prezzi):
        ts = np.asarray(serie_prezzi, dtype=float)
        if len(ts) < 40:
            return 0.5
        lags = range(10, min(40, len(ts) // 3))
        tau = [max(1e-8, float(np.std(ts[lag:] - ts[:-lag]))) for lag in lags]
        if len(tau) < 5:
            return 0.5
        poly = np.polyfit(np.log(list(lags)), np.log(tau), 1)
        return float(np.clip(poly[0] * 2.0, 0.05, 0.95))

    def _calcola_adf_semplice(serie_prezzi):
        y = np.asarray(serie_prezzi, dtype=float)
        dy = np.diff(y)
        y_lag = y[:-1]
        X = np.column_stack([np.ones(len(y_lag)), y_lag])
        beta, _, _, _ = np.linalg.lstsq(X, dy, rcond=None)
        resid = dy - X @ beta
        s2 = np.sum(resid**2) / max(1, len(dy) - 2)
        cov_beta = s2 * np.linalg.inv(X.T @ X)
        se_gamma = np.sqrt(np.diag(cov_beta))
        t_stat = beta[1] / se_gamma[1] if se_gamma[1] > 0 else 0.0
        p_approx = 0.01 if t_stat < -3.43 else (0.04 if t_stat < -2.86 else (0.09 if t_stat < -2.57 else (0.30 if t_stat < -1.94 else 0.75)))
        return float(t_stat), float(p_approx)

    if st.button("🧭 Analizza Regime Hurst & Test ADF", type="primary", use_container_width=True, key="btn_run_hurst"):
        with st.spinner(f"Calcolo Esponente di Hurst rolling per {hurst_ticker}..."):
            df_h = yf.download(tickers=hurst_ticker, period=mappa_per_hurst[hurst_periodo], interval="1d", auto_adjust=False, multi_level_index=False, progress=False)
            if df_h is None or df_h.empty or len(df_h) <= hurst_win + 10:
                st.error("❌ Dati storici insufficienti.")
                st.stop()

            df_h.columns = [str(c).strip() for c in df_h.columns]
            close_h = df_h["Close"].astype(float).dropna()
            log_prices = np.log(close_h.values)

            hurst_globale = _calcola_hurst_rs(log_prices)
            hurst_roll_vals = [np.nan] * len(close_h)
            for i in range(hurst_win, len(close_h)):
                hurst_roll_vals[i] = _calcola_hurst_rs(log_prices[i - hurst_win : i])
            df_h["Hurst_Rolling"] = hurst_roll_vals

            adf_stat_p, adf_pval_p = _calcola_adf_semplice(log_prices)
            autocorr_1 = float(close_h.pct_change().dropna().autocorr(lag=1))
            hurst_attuale = float(df_h["Hurst_Rolling"].dropna().iloc[-1])

            if hurst_attuale > 0.55:
                verdetto_regime, consiglio_tab = "🚀 TREND-FOLLOWING", "Usa Breakout Swing & Triple-POC"
            elif hurst_attuale < 0.45:
                verdetto_regime, consiglio_tab = "🔄 MEAN-REVERTING", "Usa Radar POC & Audit AI"
            else:
                verdetto_regime, consiglio_tab = "🎲 RANDOM WALK", "Attendi direzione / Riduci size"

            k1, k2, k3, k4 = st.columns(4)
            with k1:
                st.metric(f"Hurst Attuale ({hurst_win}g)", f"{round(hurst_attuale, 3)}", f"Globale: {round(hurst_globale, 3)}")
            with k2:
                st.metric("Strategia Consigliata", verdetto_regime, consiglio_tab)
            with k3:
                st.metric("Test ADF (Prezzi Log)", f"t-stat: {round(adf_stat_p, 2)}", f"Stazionario: {'✅ SI' if adf_pval_p < 0.05 else '❌ NO (Trend)'}")
            with k4:
                st.metric("Autocorrelazione Lag-1", f"{round(autocorr_1, 3)}", "Positiva = Inerzia | Negativa = Rimbalzo")

            fig_h = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08, row_heights=[0.55, 0.45], subplot_titles=(f"Prezzo Chiusura {hurst_ticker}", f"Esponente di Hurst Rolling ({hurst_win}g)"))
            fig_h.add_trace(grp.Scatter(x=df_h.index, y=close_h, mode="lines", name=f"Prezzo {hurst_ticker}", line=dict(color="#38bdf8", width=2)), row=1, col=1)
            fig_h.add_trace(grp.Scatter(x=df_h.index, y=df_h["Hurst_Rolling"], mode="lines", name="Hurst (H)", line=dict(color="#f59e0b", width=2)), row=2, col=1)
            fig_h.add_hrect(y0=0.55, y1=1.0, fillcolor="rgba(34, 197, 94, 0.10)", line_width=0, row=2, col=1)
            fig_h.add_hrect(y0=0.0, y1=0.45, fillcolor="rgba(168, 85, 247, 0.10)", line_width=0, row=2, col=1)
            fig_h.add_hline(y=0.55, line_dash="dash", line_color="#22c55e", annotation_text="Soglia Trend (0.55)", row=2, col=1)
            fig_h.add_hline(y=0.45, line_dash="dash", line_color="#a855f7", annotation_text="Soglia Mean-Reversion (0.45)", row=2, col=1)
            fig_h.update_layout(template="plotly_dark", height=600, margin=dict(l=20, r=20, t=40, b=20), dragmode="pan", showlegend=False)
            fig_h.update_yaxes(range=[0.15, 0.85], row=2, col=1)
            applica_crosshair_tv(fig_h, hovermode="x", sync_all_x=True)
            st.plotly_chart(fig_h, use_container_width=True, key="chart_hurst_regime", config={"scrollZoom": True})

            serie_h_valida = df_h["Hurst_Rolling"].dropna()
            df_reg_h = pd.DataFrame({
                "Regime Statistico": ["🚀 Trend-Following (H > 0.55)", "🎲 Random Walk (0.45 ≤ H ≤ 0.55)", "🔄 Mean-Reverting (H < 0.45)"],
                "% Tempo nel Regime": [
                    f"{round((serie_h_valida > 0.55).mean() * 100, 1)} %",
                    f"{round(((serie_h_valida >= 0.45) & (serie_h_valida <= 0.55)).mean() * 100, 1)} %",
                    f"{round((serie_h_valida < 0.45).mean() * 100, 1)} %"
                ]
            })
            st.dataframe(df_reg_h, use_container_width=True, hide_index=True)
            
# ==============================================================================
# MODULO: SCANNER STAGIONALITÀ, NUVOLA PERCENTILI YTD & T-TEST
# ==============================================================================
if scelta_modulo == "📅 Scanner Stagionalità & T-Test":

    st.subheader("📅 Laboratorio Stagionalità, Nuvola Percentili YTD & Anomalie (T-Test)")
    with st.expander("📖 Guida Dettagliata all'Utilizzo: Nuvola Percentili YTD, Fuori Statistica & Heatmap", expanded=False):
        st.markdown("""
        ### 🎯 Cosa fa questo modulo e a cosa serve?
        1. **Nuvola Storica a Percentili YTD (1–252 sedute):** Confronta la performance dell'anno in corso (linea azzurra) con la distribuzione storica di tutti gli anni passati:
           * **Fascia 25°–75° Percentile:** Comportamento normale / nella media dell'asset.
           * **Fascia 10°–90° Percentile:** Limiti estremi; se la linea azzurra esce sopra il **90° percentile** o sotto il **10° percentile**, scatta il **Badge "Fuori Statistica"** (utile per valutare ribilanciamenti o eccessi).
           * **Correlazione di Pearson Annuale:** Individua i 3 anni storici che si sono mossi in modo più simile all'anno corrente.
        2. **Heatmap Anno x Mese & Test T di Student:** Isola i mesi e i giorni della settimana statisticamente significativi (`P-Value < 0.05`).
        """)

    st_col1, st_col2, st_col3 = st.columns(3)
    with st_col1:
        seas_ticker = st.text_input("Inserisci Ticker (es. AAPL, ^GSPC, ^GDAXI, BTC-USD):", value="^GSPC", key="seas_tk_in").strip().upper()
    with st_col2:
        seas_periodo = st.selectbox("Anni di storico:", ["5 Anni", "10 Anni", "15 Anni", "20 Anni", "Storico Massimo (Max)"], index=3, key="seas_per_sel")
        mappa_per_seas = {"5 Anni": "5y", "10 Anni": "10y", "15 Anni": "15y", "20 Anni": "20y", "Storico Massimo (Max)": "max"}
    with st_col3:
        seas_alpha = st.selectbox("Soglia Significatività (P-Value):", [0.05, 0.10, 0.01], index=0, key="seas_alpha_sel")

    if st.button("📅 Elabora Stagionalità, Nuvola Percentili YTD & Test T", type="primary", use_container_width=True, key="btn_run_seasonality"):
        with st.spinner(f"Elaborazione Nuvola Percentili YTD e T-Test stagionali per {seas_ticker}..."):
            df_seas = yf.download(tickers=seas_ticker, period=mappa_per_seas[seas_periodo], interval="1d", auto_adjust=False, multi_level_index=False, progress=False)
            if df_seas is None or df_seas.empty or len(df_seas) < 100:
                st.error("❌ Dati storici insufficienti.")
                st.stop()

            df_seas.columns = [str(c).strip() for c in df_seas.columns]
            close_s = df_seas["Close"].astype(float).dropna()
            ret_daily = close_s.pct_change().dropna() * 100.0
            monthly_ret = close_s.resample("ME").last().pct_change().dropna() * 100.0

            if len(monthly_ret) < 12:
                st.error("❌ Servono almeno 12 mesi completi di storico.")
                st.stop()

            # ==================================================================
            # 1. NUVOLA STORICA A PERCENTILI YTD & BADGE "FUORI STATISTICA"
            # ==================================================================
            anno_corrente = int(close_s.index.max().year)
            anno_prec = anno_corrente - 1
            anni_tutti = sorted(list(set(close_s.index.year)))

            matrice_ytd = {}
            for yr in anni_tutti:
                sub_y = close_s[close_s.index.year == yr]
                if len(sub_y) >= 15:
                    p0_y = float(sub_y.iloc[0])
                    if p0_y > 0:
                        perf_y = ((sub_y.values / p0_y) - 1.0) * 100.0
                        matrice_ytd[int(yr)] = pd.Series(perf_y, index=range(1, len(perf_y) + 1))

            df_ytd = pd.DataFrame(matrice_ytd)
            anni_storici_only = [y for y in df_ytd.columns if y < anno_corrente]

            if len(anni_storici_only) >= 4 and anno_corrente in df_ytd.columns:
                df_hist_ytd = df_ytd[anni_storici_only]
                p10_s = df_hist_ytd.quantile(0.10, axis=1)
                p25_s = df_hist_ytd.quantile(0.25, axis=1)
                p50_s = df_hist_ytd.quantile(0.50, axis=1)
                p75_s = df_hist_ytd.quantile(0.75, axis=1)
                p90_s = df_hist_ytd.quantile(0.90, axis=1)

                curva_oggi = df_ytd[anno_corrente].dropna()
                giorno_oggi_idx = int(curva_oggi.index[-1])
                perf_oggi_ytd = float(curva_oggi.iloc[-1])

                val_p90 = float(p90_s.loc[giorno_oggi_idx]) if giorno_oggi_idx in p90_s.index else perf_oggi_ytd
                val_p75 = float(p75_s.loc[giorno_oggi_idx]) if giorno_oggi_idx in p75_s.index else perf_oggi_ytd
                val_p25 = float(p25_s.loc[giorno_oggi_idx]) if giorno_oggi_idx in p25_s.index else perf_oggi_ytd
                val_p10 = float(p10_s.loc[giorno_oggi_idx]) if giorno_oggi_idx in p10_s.index else perf_oggi_ytd

                # Calcolo 3 anni storici più correlati (Correlazione di Pearson sulla finestra attuale)
                correlazioni_anni = []
                if len(curva_oggi) >= 15:
                    for yr_h in anni_storici_only:
                        s_h = df_hist_ytd[yr_h].reindex(curva_oggi.index).dropna()
                        if len(s_h) == len(curva_oggi) and s_h.std() > 0 and curva_oggi.std() > 0:
                            r_p = float(np.corrcoef(curva_oggi.values, s_h.values)[0, 1])
                            fine_yr = float(df_hist_ytd[yr_h].dropna().iloc[-1])
                            correlazioni_anni.append((yr_h, r_p, fine_yr))
                correlazioni_anni.sort(key=lambda x: x[1], reverse=True)
                top3_corr_str = ", ".join([f"{y} (r={r:.2f} → {f:+.1f}%)" for y, r, f in correlazioni_anni[:3]]) if correlazioni_anni else "N/D"

                # Badge di Allerta "Fuori Statistica"
                if perf_oggi_ytd > val_p90:
                    st.error(
                        f"🚨 **BADGE FUORI STATISTICA — ECCESSO RIALZISTA (> 90° Percentile):** "
                        f"`{seas_ticker}` segna **{perf_oggi_ytd:+.2f}% YTD** (soglia 90° pct: `{val_p90:+.2f}%`). "
                        f"Fase di estensione estrema: valuta prese di profitto o ribilanciamento."
                    )
                elif perf_oggi_ytd < val_p10:
                    st.warning(
                        f"⚠️ **BADGE FUORI STATISTICA — ECCESSO RIBASSISTA (< 10° Percentile):** "
                        f"`{seas_ticker}` segna **{perf_oggi_ytd:+.2f}% YTD** (soglia 10° pct: `{val_p10:+.2f}%`). "
                        f"Anomalia negativa rispetto allo storico."
                    )
                elif perf_oggi_ytd > val_p75:
                    st.info(f"🟢 **FASCIA ALTA (75°–90° Percentile):** `{seas_ticker}` a **{perf_oggi_ytd:+.2f}% YTD** (sopra la media storica, ma ancora entro il 90° pct).")
                elif perf_oggi_ytd < val_p25:
                    st.info(f"🟡 **FASCIA BASSA (10°–25° Percentile):** `{seas_ticker}` a **{perf_oggi_ytd:+.2f}% YTD** (sotto la media storica).")
                else:
                    st.success(f"✅ **NELLA MEDIA STORICA (25°–75° Percentile):** `{seas_ticker}` a **{perf_oggi_ytd:+.2f}% YTD**, perfettamente allineato al suo comportamento tipico.")

                st.caption(f"🔗 **Anni Storici più Correlati (Pearson):** {top3_corr_str}")
                fig_nuvola = grp.Figure()
                # Fascia 10° - 90° percentile
                fig_nuvola.add_trace(grp.Scatter(x=p90_s.index, y=p90_s, mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"))
                fig_nuvola.add_trace(grp.Scatter(x=p10_s.index, y=p10_s, mode="lines", line=dict(width=0), fill="tonexty", fillcolor="rgba(148, 163, 184, 0.14)", name="Fascia 10°–90° Pct"))

                # Fascia 25° - 75° percentile
                fig_nuvola.add_trace(grp.Scatter(x=p75_s.index, y=p75_s, mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"))
                fig_nuvola.add_trace(grp.Scatter(x=p25_s.index, y=p25_s, mode="lines", line=dict(width=0), fill="tonexty", fillcolor="rgba(56, 189, 248, 0.22)", name="Fascia Media 25°–75° Pct"))

                # Mediana storica
                fig_nuvola.add_trace(grp.Scatter(x=p50_s.index, y=p50_s, mode="lines", line=dict(color="rgba(255,255,255,0.45)", width=1.3, dash="dot"), name="Mediana Storica"))

                # Anno Precedente
                if anno_prec in df_ytd.columns:
                    c_prec = df_ytd[anno_prec].dropna()
                    fig_nuvola.add_trace(grp.Scatter(x=c_prec.index, y=c_prec, mode="lines", line=dict(color="#f59e0b", width=1.8), name=f"Anno {anno_prec}"))

                # Anno Corrente
                fig_nuvola.add_trace(grp.Scatter(x=curva_oggi.index, y=curva_oggi, mode="lines", line=dict(color="#38bdf8", width=3.0), name=f"Anno {anno_corrente} (Attuale)"))
                fig_nuvola.add_hline(y=0, line_dash="dash", line_color="rgba(255,255,255,0.25)")

                fig_nuvola.update_layout(
                    template="plotly_dark",
                    title=f"Nuvola Storica a Percentili YTD — {seas_ticker} (Giorni di Borsa 1–252)",
                    xaxis_title="Giorno di Borsa dell'Anno",
                    yaxis_title="Rendimento YTD (%)",
                    height=430,
                    margin=dict(l=20, r=20, t=40, b=20),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
                )
                applica_crosshair_tv(fig_nuvola, hovermode="x", sync_all_x=False)
                st.plotly_chart(fig_nuvola, use_container_width=True, key="chart_seas_nuvola_ytd", config={"scrollZoom": True})

            # ==================================================================
            # 2. HEATMAP ANNO X MESE & T-TEST STAGIONALE
            # ==================================================================
            df_m = pd.DataFrame({"Anno": monthly_ret.index.year, "Mese_Num": monthly_ret.index.month, "Rendimento": monthly_ret.values})
            nomi_mesi = ["Gen", "Feb", "Mar", "Apr", "Mag", "Giu", "Lug", "Ago", "Set", "Ott", "Nov", "Dic"]
            pivot_mesi = df_m.pivot(index="Anno", columns="Mese_Num", values="Rendimento").reindex(columns=range(1, 13))
            pivot_mesi.columns = nomi_mesi

            righe_stats_mesi = []
            for idx_m, nome_m in enumerate(nomi_mesi, start=1):
                serie_m = df_m[df_m["Mese_Num"] == idx_m]["Rendimento"].dropna()
                if len(serie_m) >= 3:
                    t_stat, p_val = stats.ttest_1samp(serie_m, 0.0)
                    righe_stats_mesi.append({
                        "Mese": nome_m,
                        "Anni": len(serie_m),
                        "Rendimento Medio (%)": round(float(serie_m.mean()), 2),
                        "Mediana (%)": round(float(serie_m.median()), 2),
                        "Win Rate (%)": round(float((serie_m > 0).mean() * 100.0), 1),
                        "P-Value": round(float(p_val), 4),
                        f"Significativo (p<{seas_alpha})": "✅ SI" if p_val < seas_alpha else "⚪ NO"
                    })

            df_stats_mesi = pd.DataFrame(righe_stats_mesi)
            miglior_mese = df_stats_mesi.loc[df_stats_mesi["Rendimento Medio (%)"].idxmax()]
            peggior_mese = df_stats_mesi.loc[df_stats_mesi["Rendimento Medio (%)"].idxmin()]
            mese_wr = df_stats_mesi.loc[df_stats_mesi["Win Rate (%)"].idxmax()]

            k1, k2, k3 = st.columns(3)
            with k1:
                st.metric("🟢 Mese Migliore", f"{miglior_mese['Mese']} ({miglior_mese['Rendimento Medio (%)']}%)", f"Win Rate: {miglior_mese['Win Rate (%)']}% | p={miglior_mese['P-Value']}")
            with k2:
                st.metric("🔴 Mese Peggiore", f"{peggior_mese['Mese']} ({peggior_mese['Rendimento Medio (%)']}%)", f"Win Rate: {peggior_mese['Win Rate (%)']}% | p={peggior_mese['P-Value']}")
            with k3:
                st.metric("🎯 Massima Costanza", f"{mese_wr['Mese']} ({mese_wr['Win Rate (%)']}%)", f"Media: {mese_wr['Rendimento Medio (%)']}%")

            z_vals = pivot_mesi.values
            text_vals = np.where(np.isnan(z_vals), "", np.round(z_vals, 1).astype(str) + "%")
            fig_heat_s = grp.Figure(data=grp.Heatmap(z=z_vals, x=pivot_mesi.columns, y=pivot_mesi.index, colorscale=[[0.0, "#ef4444"], [0.5, "#1e293b"], [1.0, "#22c55e"]], zmid=0.0, text=text_vals, texttemplate="%{text}"))
            fig_heat_s.update_layout(template="plotly_dark", height=max(420, len(pivot_mesi) * 26), margin=dict(l=20, r=20, t=20, b=20), yaxis=dict(autorange="reversed", dtick=1))
            st.plotly_chart(fig_heat_s, use_container_width=True, key="chart_seas_heatmap")

            fig_bar_s = make_subplots(specs=[[{"secondary_y": True}]])
            fig_bar_s.add_trace(grp.Bar(x=df_stats_mesi["Mese"], y=df_stats_mesi["Rendimento Medio (%)"], name="Rendimento Medio (%)", marker_color=["#22c55e" if v > 0 else "#ef4444" for v in df_stats_mesi["Rendimento Medio (%)"]]), secondary_y=False)
            fig_bar_s.add_trace(grp.Scatter(x=df_stats_mesi["Mese"], y=df_stats_mesi["Win Rate (%)"], mode="lines+markers", name="Win Rate (%)", line=dict(color="#38bdf8", width=2.5)), secondary_y=True)
            fig_bar_s.update_layout(template="plotly_dark", height=400, margin=dict(l=20, r=20, t=20, b=20))
            fig_bar_s.update_yaxes(title_text="Rendimento Medio (%)", secondary_y=False)
            fig_bar_s.update_yaxes(title_text="Win Rate (%)", range=[0, 105], secondary_y=True, showgrid=False)
            st.plotly_chart(fig_bar_s, use_container_width=True, key="chart_seas_bars")

            st.dataframe(df_stats_mesi, use_container_width=True, hide_index=True)

            df_dow = pd.DataFrame({"Dow": ret_daily.index.dayofweek, "Ret": ret_daily.values})
            nomi_giorni = {0: "Lunedì", 1: "Martedì", 2: "Mercoledì", 3: "Giovedì", 4: "Venerdì", 5: "Sabato", 6: "Domenica"}
            righe_dow = []
            for d_idx in sorted(df_dow["Dow"].unique()):
                s_d = df_dow[df_dow["Dow"] == d_idx]["Ret"].dropna()
                if len(s_d) >= 10:
                    _, p_d = stats.ttest_1samp(s_d, 0.0)
                    righe_dow.append({"Giorno": nomi_giorni[d_idx], "Sedute": len(s_d), "Rendimento Medio (%)": round(float(s_d.mean()), 3), "Win Rate (%)": round(float((s_d > 0).mean() * 100.0), 1), "P-Value": round(float(p_d), 4)})
            st.markdown("##### 📆 Effetto Giorno della Settimana")
            st.dataframe(pd.DataFrame(righe_dow), use_container_width=True, hide_index=True)

# ==============================================================================
# MODULO: TEST DI SHUFFLE & DRIFT
# ==============================================================================
if scelta_modulo == "🔀 Test di Shuffle & Drift":

    st.subheader("🔀 Test di Shuffle (Permutazione Monte Carlo & Analisi del Drift)")
    with st.expander("📖 Guida Quantitativa: Perché mescolare i rendimenti valida il Trend", expanded=False):
        st.markdown("""
        ### 🎯 Cosa fa questo modulo e a cosa serve?
        Molti titoli salgono per pura fortuna (un singolo rally isolato) mentre per il resto della loro storia perdono denaro. Il **Test di Shuffle** prende tutti i rendimenti giornalieri storici dell'asset e ne mescola l'ordine **1.000+ volte** senza alterarne i valori.

        * **Distrugge il Timing e l'Autocorrelazione:** Elimina le serie positive/negative consecutive e i trend storici, testando l'asset in migliaia di "universi paralleli" dove gli stessi giorni di borsa accadono in ordine casuale.
        * **Verifica la Robustezza del Drift ($\\mu$):** Se il **T-Stat del Drift è > 2.0** (`p < 0.05`) e oltre il **65% delle finestre mobili a 1 anno** chiude in positivo anche dopo lo shuffle, il titolo possiede un **motore di crescita intrinseco**.
        * **Confronto Path-Dependency (Drawdown):** Confrontando il **Max Drawdown Reale** con quello delle **1.000 curve mescolate**, capisci se la storia reale del titolo è stata più fortunata o più sfortunata della media statistica.
        """)

    sh_c1, sh_c2, sh_c3 = st.columns(3)
    with sh_c1:
        sh_ticker = st.text_input("Ticker da sottoporre a Shuffle Test:", value="NVDA", key="t24_sh_tk_in").strip().upper()
    with sh_c2:
        sh_periodo_lbl = st.selectbox("Orizzonte Storico:", ["3 Anni", "5 Anni", "10 Anni", "Storico Massimo (Max)"], index=2, key="t24_sh_per_sel")
        mappa_per_sh = {"3 Anni": "3y", "5 Anni": "5y", "10 Anni": "10y", "Storico Massimo (Max)": "max"}
    with sh_c3:
        sh_n_perm = st.slider("Numero Permutazioni (Shuffle):", min_value=200, max_value=3000, value=1000, step=200, key="t24_sh_n_sl")

    if st.button("🔀 Avvia Permutazione Monte Carlo (Shuffle Test)", type="primary", use_container_width=True, key="t24_btn_run_shuffle"):
        with st.spinner(f"Esecuzione di {sh_n_perm} permutazioni casuali per {sh_ticker}..."):
            df_sh = yf.download(tickers=sh_ticker, period=mappa_per_sh[sh_periodo_lbl], interval="1d", auto_adjust=True, multi_level_index=False, progress=False)
            if df_sh is None or df_sh.empty or len(df_sh) < 260:
                st.error("❌ Dati storici insufficienti.")
                st.stop()

            df_sh.columns = [str(c).strip() for c in df_sh.columns]
            close_sh = df_sh["Close"].astype(float).dropna()
            prezzo_iniziale, prezzo_finale = float(close_sh.iloc[0]), float(close_sh.iloc[-1])
            log_ret = np.log(close_sh / close_sh.shift(1)).dropna().values
            n_giorni = len(log_ret)

            cagr_reale = ((prezzo_finale / prezzo_iniziale) ** (252.0 / n_giorni) - 1.0) * 100.0
            curva_reale = prezzo_iniziale * np.exp(np.insert(np.cumsum(log_ret), 0, 0.0))
            picco_reale = np.maximum.accumulate(curva_reale)
            max_dd_reale = float(np.min((curva_reale - picco_reale) / picco_reale) * 100.0)
            t_stat_drift, p_val_drift = stats.ttest_1samp(log_ret, 0.0)

            rng = np.random.default_rng(seed=42)
            matrice_shuffle = rng.permuted(np.tile(log_ret, (sh_n_perm, 1)), axis=1)
            cum_shuffle = np.cumsum(matrice_shuffle, axis=1)
            curve_shuffle = prezzo_iniziale * np.hstack([np.ones((sh_n_perm, 1)), np.exp(cum_shuffle)])
            picchi_shuffle = np.maximum.accumulate(curve_shuffle, axis=1)
            max_dd_per_sim = np.min((curve_shuffle - picchi_shuffle) / picchi_shuffle, axis=1) * 100.0

            dd_mediano_shuffle = float(np.median(max_dd_per_sim))
            dd_peggiore_95 = float(np.percentile(max_dd_per_sim, 5))
            win_rate_1y_shuffle = float(np.mean((np.exp(cum_shuffle[:, 252:] - cum_shuffle[:, :-252]) - 1.0) > 0) * 100.0) if n_giorni > 252 else (100.0 if cagr_reale > 0 else 0.0)

            if cagr_reale > 0 and p_val_drift < 0.05 and win_rate_1y_shuffle >= 65.0:
                st.success(f"🟢 **TEST SUPERATO — DRIFT STRUTTURALMENTE POSITIVO ({sh_ticker}):** CAGR {cagr_reale:+.2f}% annuo (p={p_val_drift:.4f}).")
            elif cagr_reale > 0:
                st.warning(f"🟡 **DRIFT POSITIVO MA RUMOROSO ({sh_ticker}):** CAGR {cagr_reale:+.2f}% (p={p_val_drift:.4f}, WR 1Y: {win_rate_1y_shuffle:.1f}%).")
            else:
                st.error(f"🔴 **TEST FALLITO — DRIFT NEGATIVO ({sh_ticker}):** {cagr_reale:+.2f}% annuo.")

            k1, k2, k3, k4 = st.columns(4)
            with k1:
                st.metric("CAGR Invariante (Drift)", f"{cagr_reale:+.2f} %", f"T-Stat: {t_stat_drift:.2f} | p={p_val_drift:.4f}")
            with k2:
                st.metric("Win Rate 1Y (Post-Shuffle)", f"{win_rate_1y_shuffle:.1f} %", "Finestre 252g in profitto")
            with k3:
                st.metric("Max Drawdown Reale", f"{max_dd_reale:.2f} %", f"Mediana Shuffle: {dd_mediano_shuffle:.2f}%")
            with k4:
                st.metric("Max DD Worst-Case (95%)", f"{dd_peggiore_95:.2f} %", "Rischio coda ordine avverso")

            fig_sh = grp.Figure()
            for idx_s in range(min(80, sh_n_perm)):
                fig_sh.add_trace(grp.Scatter(x=close_sh.index, y=curve_shuffle[idx_s], mode="lines", line=dict(color="rgba(148, 163, 184, 0.12)", width=1), showlegend=False, hoverinfo="skip"))
            fig_sh.add_trace(grp.Scatter(x=close_sh.index, y=np.percentile(curve_shuffle, 95, axis=0), mode="lines", line=dict(color="#22c55e", width=1.4, dash="dot"), name="95° Percentile"))
            fig_sh.add_trace(grp.Scatter(x=close_sh.index, y=np.percentile(curve_shuffle, 5, axis=0), mode="lines", line=dict(color="#ef4444", width=1.4, dash="dot"), fill="tonexty", fillcolor="rgba(56, 189, 248, 0.08)", name="5° Percentile"))
            fig_sh.add_trace(grp.Scatter(x=close_sh.index, y=np.percentile(curve_shuffle, 50, axis=0), mode="lines", line=dict(color="#f59e0b", width=2.2, dash="dash"), name="Mediana Shuffle"))
            fig_sh.add_trace(grp.Scatter(x=close_sh.index, y=curva_reale, mode="lines", line=dict(color="#38bdf8", width=2.8), name=f"Storia Reale ({sh_ticker})"))
            fig_sh.update_layout(template="plotly_dark", height=500, yaxis_type="log", yaxis_title="Capitale (Scala Log)", margin=dict(l=20, r=20, t=20, b=20), dragmode="pan", legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
            applica_crosshair_tv(fig_sh, hovermode="x", sync_all_x=False)
            st.plotly_chart(fig_sh, use_container_width=True, key="t24_chart_shuffle_paths", config={"scrollZoom": True})
# ==============================================================================
# MODULO: PAIRS TRADING & COINTEGRAZIONE (PARTE 1/3 - INPUT & HELPER)
# ==============================================================================
if scelta_modulo == "⚖️ Pairs Trading & Cointegrazione":

    st.subheader("⚖️ Arbitraggio Statistico: Pairs Trading & Cointegrazione (Engle-Granger)")
    with st.expander("📖 Guida Quantitativa: Come Funziona la Strategia Market Neutral", expanded=False):
        st.markdown("""
        ### 🎯 Cosa fa questo modulo e a cosa serve?
        A differenza del trading direzionale, il **Pairs Trading** è una strategia **Market Neutral**: guadagna dal **ritorno all'equilibrio** dello spread tra due titoli dello stesso settore, indipendentemente dal fatto che la borsa salga o crolli.

        * **Correlazione vs Cointegrazione:** La **Cointegrazione (Engle-Granger)** dimostra matematicamente che la combinazione lineare ($Y - \\beta X$) resta ancorata a una media stabile (**Test ADF p-value < 0.05**).
        * **Half-Life (Tempo di Dimezzamento):** Misura quanti giorni di borsa impiega mediamente lo spread per riassorbire metà della sua deviazione (ideale tra **5 e 35 giorni**).
        * **Esecuzione Bilanciata:** Quando lo Z-Score dello spread tocca **+2.0**, vendi allo scoperto ($1$) il Titolo Y e compri ($\\beta$) il Titolo X. Quando tocca **-2.0**, compri il Titolo Y e vendi allo scoperto il Titolo X. Chiudi entrambi quando lo Z-Score torna a **0.0**.
        """)

    COPPIE_PRESET_33 = {
        "🥤 Beverage: Coca-Cola vs Pepsi (KO / PEP)": ("KO", "PEP"),
        "💳 Pagamenti: Visa vs Mastercard (V / MA)": ("V", "MA"),
        "🛢️ Energia: Exxon vs Chevron (XOM / CVX)": ("XOM", "CVX"),
        "🏦 Banche USA: JPMorgan vs Bank of America (JPM / BAC)": ("JPM", "BAC"),
        "💻 Semiconduttori: AMD vs Intel (AMD / INTC)": ("AMD", "INTC"),
        "🥇 Oro vs Argento ETF (GLD / SLV)": ("GLD", "SLV"),
        "🇮🇹 Banche Italia: Intesa vs UniCredit (ISP.MI / UCG.MI)": ("ISP.MI", "UCG.MI"),
        "✏️ Personalizzata (Inserisci manualmente)": ("", "")
    }

    preset_33 = st.selectbox("⚡ Scegli una Coppia Istituzionale Preconfigurata:", options=list(COPPIE_PRESET_33.keys()), index=0, key="t33_preset_sel")
    def_y, def_x = COPPIE_PRESET_33[preset_33]

    pt_c1, pt_c2, pt_c3, pt_c4 = st.columns(4)
    with pt_c1:
        pt_tk_y = st.text_input("Titolo Y (Dipendente):", value=def_y if def_y else "KO", key=f"t33_tky_{preset_33}").strip().upper()
    with pt_c2:
        pt_tk_x = st.text_input("Titolo X (Copertura / Hedge):", value=def_x if def_x else "PEP", key=f"t33_tkx_{preset_33}").strip().upper()
    with pt_c3:
        pt_per_lbl = st.selectbox("Orizzonte Storico:", ["1 Anno", "2 Anni", "3 Anni", "5 Anni"], index=2, key="t33_per_sel")
        mappa_per_33 = {"1 Anno": "1y", "2 Anni": "2y", "3 Anni": "3y", "5 Anni": "5y"}
    with pt_c4:
        pt_win_z = st.slider("Finestra Rolling Z-Score (Giorni):", min_value=20, max_value=90, value=40, step=5, key="t33_win_sl")

    pt_r1, pt_r2, pt_r3, pt_r4, pt_r5 = st.columns(5)
    with pt_r1:
        pt_z_entry = st.slider("Soglia Ingresso |Z-Score|:", min_value=1.5, max_value=3.0, value=2.0, step=0.1, key="t33_zent_sl")
    with pt_r2:
        pt_z_stop = st.slider("Stop Loss Emergenza |Z-Score|:", min_value=2.5, max_value=5.0, value=3.5, step=0.25, key="t33_zstp_sl")
    with pt_r3:
        pt_capitale = st.number_input("Capitale Coppia (€/$):", min_value=1000, value=10000, step=1000, key="t33_cap_in")
    with pt_r4:
        pt_comm_pct = st.number_input("Commissioni + Slippage (% per lato):", min_value=0.0, max_value=1.0, value=0.10, step=0.02, key="t33_comm_in") / 100.0
    with pt_r5:
        pt_borrow_ann = st.number_input("Costo Prestito Short (% annuo):", min_value=0.0, max_value=15.0, value=1.50, step=0.25, key="t33_borr_in") / 100.0

    def _rileva_valuta_ticker(tk_sym):
        t = tk_sym.upper()
        if any(t.endswith(s) for s in (".MI", ".DE", ".PA", ".MC", ".AS", ".BR", ".HE")):
            return "EUR"
        if t.endswith(".L"):
            return "GBP"
        if t.endswith(".SW"):
            return "CHF"
        return "USD"

    def _adf_coint_test(spread_arr):
        y = np.asarray(spread_arr, dtype=float)
        dy = np.diff(y)
        y_lag = y[:-1]
        X = np.column_stack([np.ones(len(y_lag)), y_lag])
        beta, _, _, _ = np.linalg.lstsq(X, dy, rcond=None)
        resid = dy - X @ beta
        s2 = np.sum(resid ** 2) / max(1, len(dy) - 2)
        cov_b = s2 * np.linalg.inv(X.T @ X)
        se_g = float(np.sqrt(np.diag(cov_b)[1]))
        gamma_v = float(beta[1])
        t_st = gamma_v / se_g if se_g > 0 else 0.0
        p_eg = 0.01 if t_st < -3.90 else (0.04 if t_st < -3.34 else (0.09 if t_st < -3.04 else (0.25 if t_st < -2.50 else 0.65)))
        if -1.0 < gamma_v < -1e-5:
            half_life = -np.log(2.0) / np.log(1.0 + gamma_v)
        else:
            half_life = 999.0
        return float(t_st), float(p_eg), float(np.clip(half_life, 0.5, 999.0))
    # ==========================================================================
    # MODULO: PAIRS TRADING & COINTEGRAZIONE (PARTE 2/3 - MOTORE BACKTEST)
    # ==========================================================================
    if st.button("⚖️ Analizza Cointegrazione & Esegui Backtest Market Neutral", type="primary", use_container_width=True, key="t33_btn_run"):
        if not pt_tk_y or not pt_tk_x or pt_tk_y == pt_tk_x:
            st.error("❌ Inserisci due ticker diversi e validi.")
            st.stop()

        val_y, val_x = _rileva_valuta_ticker(pt_tk_y), _rileva_valuta_ticker(pt_tk_x)
        fx_ticker = f"{val_x}{val_y}=X" if val_y != val_x else None
        tickers_dl_33 = [pt_tk_y, pt_tk_x] + ([fx_ticker] if fx_ticker else [])

        with st.spinner(f"Test di cointegrazione Engle-Granger su {pt_tk_y} ({val_y}) / {pt_tk_x} ({val_x})..."):
            raw_33 = yf.download(tickers=tickers_dl_33, period=mappa_per_33[pt_per_lbl], interval="1d", auto_adjust=True, progress=False)
            closes_33 = raw_33["Close"].dropna() if isinstance(raw_33.columns, pd.MultiIndex) else raw_33.dropna()
            if pt_tk_y not in closes_33.columns or pt_tk_x not in closes_33.columns or len(closes_33) < pt_win_z + 30:
                st.error("❌ Dati storici insufficienti per la coppia selezionata.")
                st.stop()

            sy = closes_33[pt_tk_y].astype(float)
            sx_raw = closes_33[pt_tk_x].astype(float)
            if fx_ticker and fx_ticker in closes_33.columns:
                sx = sx_raw * closes_33[fx_ticker].astype(float)
                st.info(f"💱 **Conversione Valutaria Automatica Attiva:** `{pt_tk_x}` ({val_x}) convertito in **{val_y}** tramite `{fx_ticker}` (tasso attuale: `{float(closes_33[fx_ticker].iloc[-1]):.4f}`).")
            else:
                sx = sx_raw

            log_y, log_x = np.log(sy.values), np.log(sx.values)
            poly_ols = np.polyfit(log_x, log_y, 1)
            hedge_beta, intercept_a = float(poly_ols[0]), float(poly_ols[1])

            if hedge_beta <= 0:
                st.warning(f"⚠️ Hedge Beta negativo ({hedge_beta:.2f}): i titoli sono inversamente correlati, il Pairs Trading classico Long/Short non è applicabile.")
                st.stop()

            spread_series = pd.Series(log_y - (hedge_beta * log_x + intercept_a), index=closes_33.index)
            t_eg, p_eg, half_life_days = _adf_coint_test(spread_series.values)

            roll_mean = spread_series.rolling(window=pt_win_z).mean()
            roll_std = spread_series.rolling(window=pt_win_z).std().replace(0, 1e-6)
            z_spread = ((spread_series - roll_mean) / roll_std).fillna(0.0)

            cap_bt, pos_state = float(pt_capitale), 0
            entry_py = entry_px = qty_y = qty_x = noz_short_in = 0.0
            idx_in = 0
            dt_in = ""
            tot_costi_33 = 0.0
            trades_33 = []
            equity_curve_33 = [cap_bt] * pt_win_z

            for i in range(pt_win_z, len(closes_33)):
                dt_curr = closes_33.index[i]
                py, px, zv = float(sy.iloc[i]), float(sx.iloc[i]), float(z_spread.iloc[i])
                pnl_netto_aperto = 0.0

                if pos_state == 0:
                    if zv <= -pt_z_entry or zv >= pt_z_entry:
                        pos_state = 1 if zv <= -pt_z_entry else -1
                        entry_py, entry_px = py, px
                        alloc_y = cap_bt / (1.0 + abs(hedge_beta))
                        alloc_x = cap_bt - alloc_y
                        qty_y, qty_x = alloc_y / py, alloc_x / px
                        noz_short_in = alloc_x if pos_state == 1 else alloc_y
                        idx_in = i
                        dt_in = dt_curr.strftime("%Y-%m-%d")
                else:
                    giorni_aperto = max(1, i - idx_in)
                    noz_tot_in = (entry_py * qty_y) + (entry_px * qty_x)
                    noz_tot_curr = (py * qty_y) + (px * qty_x)
                    comm_stimata = (noz_tot_in + noz_tot_curr) * pt_comm_pct
                    costo_borrow = noz_short_in * pt_borrow_ann * (giorni_aperto / 360.0)

                    if pos_state == 1:
                        pnl_lordo = (py - entry_py) * qty_y - (px - entry_px) * qty_x
                    else:
                        pnl_lordo = (entry_py - py) * qty_y + (px - entry_px) * qty_x

                    pnl_netto_aperto = pnl_lordo - comm_stimata - costo_borrow

                    chiudi_tp = (pos_state == 1 and zv >= 0.0) or (pos_state == -1 and zv <= 0.0)
                    chiudi_sl = (pos_state == 1 and zv <= -pt_z_stop) or (pos_state == -1 and zv >= pt_z_stop)

                    if chiudi_tp or chiudi_sl:
                        cap_bt += pnl_netto_aperto
                        tot_costi_33 += (comm_stimata + costo_borrow)
                        trades_33.append({
                            "Data Ingresso": dt_in,
                            "Data Uscita": dt_curr.strftime("%Y-%m-%d"),
                            "Giorni": giorni_aperto,
                            "Operazione": f"LONG {pt_tk_y} / SHORT {pt_tk_x}" if pos_state == 1 else f"SHORT {pt_tk_y} / LONG {pt_tk_x}",
                            "Esito": "🎯 Mean Reversion (Z=0)" if chiudi_tp else "🛑 Stop Loss Z-Score",
                            "Comm. + Short": round(-(comm_stimata + costo_borrow), 2),
                            "PnL Netto": round(pnl_netto_aperto, 2),
                            "Capitale": round(cap_bt, 2)
                        })
                        pos_state = 0
                        pnl_netto_aperto = 0.0

                equity_curve_33.append(cap_bt + pnl_netto_aperto)
            # ==================================================================
            # MODULO: PAIRS TRADING & COINTEGRAZIONE (PARTE 3/3 - OUTPUT & GRAFICO)
            # ==================================================================
            if p_eg < 0.05 and half_life_days <= 45:
                st.success(f"🟢 **COPPIA COINTEGRATA E OPERABILE (p = {p_eg:.2f} | Half-Life = {half_life_days:.1f} gg):** Spread statisticamente stazionario.")
            elif p_eg < 0.10:
                st.warning(f"🟡 **COINTEGRAZIONE DEBOLE (p = {p_eg:.2f} | Half-Life = {half_life_days:.1f} gg):** Usa size ridotte.")
            else:
                st.error(f"🔴 **NON COINTEGRATA (p = {p_eg:.2f}):** I titoli divergono senza garanzia di ritorno alla media.")

            z_now = float(z_spread.iloc[-1])
            py_now, px_now = float(sy.iloc[-1]), float(sx.iloc[-1])
            alloc_y_now = pt_capitale / (1.0 + abs(hedge_beta))
            alloc_x_now = pt_capitale - alloc_y_now

            if z_now >= pt_z_entry:
                st.error(f"⚡ **SEGNALE LIVE (Z = {z_now:+.2f}):** **SHORT {pt_tk_y}** ({alloc_y_now/py_now:.2f} pz) + **LONG {pt_tk_x}** ({alloc_x_now/px_now:.2f} pz) — Target Z = 0.0")
            elif z_now <= -pt_z_entry:
                st.success(f"⚡ **SEGNALE LIVE (Z = {z_now:+.2f}):** **LONG {pt_tk_y}** ({alloc_y_now/py_now:.2f} pz) + **SHORT {pt_tk_x}** ({alloc_x_now/px_now:.2f} pz) — Target Z = 0.0")
            else:
                st.info(f"⚪ **NESSUN INGRESSO LIVE (Z = {z_now:+.2f}):** Attendi ±{pt_z_entry:.1f}.")

            wr_33 = (sum(1 for t in trades_33 if t["PnL Netto"] > 0) / len(trades_33) * 100.0) if trades_33 else 0.0
            ret_tot_33 = ((cap_bt - pt_capitale) / pt_capitale) * 100.0

            k1, k2, k3, k4 = st.columns(4)
            with k1:
                st.metric("Hedge Ratio (Beta)", f"{hedge_beta:.3f}", f"1 {pt_tk_y} vs {hedge_beta:.2f} {pt_tk_x}")
            with k2:
                st.metric("Half-Life Ritorno Media", f"{half_life_days:.1f} gg", f"ADF t-stat: {t_eg:.2f}")
            with k3:
                st.metric("Win Rate Storico", f"{wr_33:.1f} %", f"Su {len(trades_33)} arbitraggi")
            with k4:
                st.metric("Rendimento Netto Backtest", f"{ret_tot_33:+.2f} %", f"Finale: {cap_bt:,.2f} | Costi: -{tot_costi_33:.2f}")

            fig_33 = make_subplots(
                rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.06, row_heights=[0.35, 0.35, 0.30],
                subplot_titles=(f"Normalizzato Base 100: {pt_tk_y} vs {pt_tk_x} ({val_y})", f"Z-Score Spread (±{pt_z_entry})", "Equity Market Neutral (Netta)")
            )
            fig_33.add_trace(grp.Scatter(x=closes_33.index, y=(sy / float(sy.iloc[0])) * 100.0, mode="lines", name=pt_tk_y, line=dict(color="#38bdf8", width=1.8)), row=1, col=1)
            fig_33.add_trace(grp.Scatter(x=closes_33.index, y=(sx / float(sx.iloc[0])) * 100.0, mode="lines", name=pt_tk_x, line=dict(color="#f59e0b", width=1.8)), row=1, col=1)
            fig_33.add_trace(grp.Scatter(x=closes_33.index, y=z_spread, mode="lines", name="Z-Score", line=dict(color="#a855f7", width=1.6)), row=2, col=1)
            fig_33.add_hline(y=pt_z_entry, line_dash="dash", line_color="#ef4444", row=2, col=1)
            fig_33.add_hline(y=0.0, line_dash="solid", line_color="rgba(255,255,255,0.35)", row=2, col=1)
            fig_33.add_hline(y=-pt_z_entry, line_dash="dash", line_color="#22c55e", row=2, col=1)
            fig_33.add_trace(grp.Scatter(x=closes_33.index, y=equity_curve_33, mode="lines", name="Equity", line=dict(color="#22c55e", width=2.2), fill="tozeroy", fillcolor="rgba(34,197,94,0.12)"), row=3, col=1)

            fig_33.update_layout(
                template="plotly_dark", height=700, margin=dict(l=20, r=20, t=35, b=20), dragmode="pan",
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
            )
            applica_crosshair_tv(fig_33, hovermode="x", sync_all_x=True)
            st.plotly_chart(fig_33, use_container_width=True, key="t33_chart_pairs", config={"scrollZoom": True})

            if trades_33:
                st.dataframe(pd.DataFrame(trades_33), use_container_width=True, hide_index=True)
                
# ==============================================================================
# MODULO: EVENT STUDY TRIMESTRALI (PEAD)
# ==============================================================================
if scelta_modulo == "📊 Event Study Trimestrali (PEAD)":

    st.subheader("📊 Event Study Trimestrali: Post-Earnings Announcement Drift (PEAD)")
    with st.expander("📖 Guida Quantitativa Completa: Come Sfruttare il Drift Post-Trimestrale ed Evitare i Gap", expanded=False):
        st.markdown("""
        ### 🎯 Cosa fa questo modulo e a cosa serve?
        Studia l'anomalia **PEAD (Post-Earnings Announcement Drift)**: quando un'azienda pubblica utili superiori alle attese degli analisti (**Positive Earnings Surprise**), il prezzo non sconta tutta la notizia il primo giorno, ma **continua a salire (derivare) per i 20–60 giorni successivi**, perché i fondi istituzionali impiegano settimane per accumulare senza muovere il book.

        ### 🚦 Regole Operative (Semaforo Earnings & Timing)
        * **🛑 Regola Anti-Gap (Prima degli Earnings):** Se mancano meno di **14 giorni** alla prossima trimestrale, evita di aprire nuove posizioni swing direzionali (rischio gap overnight).
        * **🟢 Regola di Ingresso PEAD (Dopo gli Earnings):** Se il titolo ha appena battuto le stime e mostra un **Win Rate vs Benchmark > 60%** a +20/+60 giorni con `p-value < 0.05`, entra sui primi ritracciamenti post-trimestrale.
        """)

    pead_c1, pead_c2, pead_c3, pead_c4 = st.columns(4)
    with pead_c1:
        pead_ticker = st.text_input("Ticker Azionario:", value="NVDA", key="t35_pead_tk").strip().upper()
    with pead_c2:
        pead_min_surp = st.slider("Filtro Sorpresa EPS Minima (%):", min_value=-20.0, max_value=30.0, value=0.0, step=1.0, key="t35_pead_surp")
    with pead_c3:
        pead_bench = st.selectbox("Benchmark:", ["SPY", "QQQ", "IWM", "DIA"], index=1, key="t35_pead_bench")
    with pead_c4:
        pead_n_quarters = st.slider("Trimestrali Storiche:", min_value=8, max_value=40, value=24, step=4, key="t35_pead_nq")

    if st.button("📊 Analizza Trimestrali (PEAD) & Controlla Prossimo Gap", type="primary", use_container_width=True, key="t35_btn_run"):
        with st.spinner(f"Acquisizione calendario trimestrali per {pead_ticker}..."):
            try:
                df_earn_raw = yf.Ticker(pead_ticker).get_earnings_dates(limit=max(40, pead_n_quarters + 8))
            except Exception:
                df_earn_raw = None

            if df_earn_raw is None or df_earn_raw.empty:
                st.error(f"❌ Impossibile recuperare le trimestrali per {pead_ticker}.")
                st.stop()

            df_earn = df_earn_raw.copy()
            df_earn.index = pd.to_datetime(df_earn.index).tz_localize(None)
            df_earn = df_earn.sort_index()
            oggi_ts = pd.Timestamp.now().tz_localize(None)

            df_future_earn = df_earn[df_earn.index >= oggi_ts]
            df_past_earn = df_earn[df_earn.index < oggi_ts].dropna(subset=["Reported EPS", "EPS Estimate"], how="any")

            if not df_future_earn.empty:
                next_dt = df_future_earn.index.min()
                giorni_mancanti = int((next_dt - oggi_ts).days)
                if giorni_mancanti <= 14:
                    st.error(f"🚨 **ALLARME RISCHIO GAP TRIMESTRALE ({pead_ticker}):** Prossima pubblicazione il **{next_dt.strftime('%d/%m/%Y')}** (tra **{giorni_mancanti} giorni**).")
                else:
                    st.info(f"📅 **Calendario Trimestrale ({pead_ticker}):** Prossima pubblicazione il **{next_dt.strftime('%d/%m/%Y')}** (tra **{giorni_mancanti} giorni**).")

            if df_past_earn.empty:
                st.warning("⚠️ Nessun dato storico completo (EPS Actual vs Estimate).")
                st.stop()

            df_past_earn = df_past_earn.tail(pead_n_quarters).copy()
            est_vals = df_past_earn["EPS Estimate"].astype(float)
            rep_vals = df_past_earn["Reported EPS"].astype(float)
            df_past_earn["Surprise_Pct"] = np.where(est_vals.abs() > 1e-4, ((rep_vals - est_vals) / est_vals.abs()) * 100.0, 0.0)
            df_filtrato_e = df_past_earn[df_past_earn["Surprise_Pct"] >= float(pead_min_surp)].copy()

            if df_filtrato_e.empty:
                st.warning("⚠️ Nessuna trimestrale supera la soglia selezionata.")
                st.stop()

            start_dl = (df_filtrato_e.index.min() - pd.Timedelta(days=15)).strftime("%Y-%m-%d")
            raw_px_35 = yf.download(tickers=[pead_ticker, pead_bench], start=start_dl, interval="1d", auto_adjust=True, progress=False)
            closes_35 = raw_px_35["Close"].dropna() if isinstance(raw_px_35.columns, pd.MultiIndex) else raw_px_35.dropna()
            closes_35.index = pd.to_datetime(closes_35.index).tz_localize(None)

            orizzonti_35 = [1, 5, 20, 60]
            tdays_35 = closes_35.index
            risultati_35 = []

            for dt_ev, row_e in df_filtrato_e.iterrows():
                idx_p = int(tdays_35.searchsorted(dt_ev))
                if idx_p < 1 or idx_p >= len(tdays_35) - max(orizzonti_35):
                    continue
                p_pre, b_pre = float(closes_35[pead_ticker].iloc[idx_p - 1]), float(closes_35[pead_bench].iloc[idx_p - 1])
                p_day1 = float(closes_35[pead_ticker].iloc[idx_p])
                rec_35 = {
                    "Data Trimestrale": dt_ev.strftime("%Y-%m-%d"),
                    "EPS Stimato": round(float(row_e["EPS Estimate"]), 2),
                    "EPS Reale": round(float(row_e["Reported EPS"]), 2),
                    "Surprise (%)": round(float(row_e["Surprise_Pct"]), 2),
                    "Reazione Giorno 1 (%)": round(((p_day1 / p_pre) - 1.0) * 100.0, 2)
                }
                valido_35 = True
                for h in orizzonti_35:
                    ph, bh = float(closes_35[pead_ticker].iloc[idx_p + h]), float(closes_35[pead_bench].iloc[idx_p + h])
                    if np.isnan(ph) or np.isnan(bh):
                        valido_35 = False
                        break
                    r_tit, r_bnc = ((ph / p_pre) - 1.0) * 100.0, ((bh / b_pre) - 1.0) * 100.0
                    rec_35[f"Ret_{h}g"], rec_35[f"Alpha_{h}g"] = r_tit, r_tit - r_bnc
                if valido_35:
                    risultati_35.append(rec_35)

            if not risultati_35:
                st.warning("⚠️ Nessun evento allineato con i prezzi storici.")
                st.stop()

            df_res_35 = pd.DataFrame(risultati_35)
            _, pval_pead_20 = stats.ttest_1samp(df_res_35["Alpha_20g"], 0.0) if len(df_res_35) > 1 else (0.0, 1.0)

            k1, k2, k3, k4 = st.columns(4)
            with k1:
                st.metric("Trimestrali Analizzate", f"{len(df_res_35)} eventi", f"Surprise Media: {df_res_35['Surprise (%)'].mean():+.1f}%")
            with k2:
                st.metric(f"Win Rate vs {pead_bench} (+20g)", f"{(df_res_35['Alpha_20g'] > 0).mean() * 100:.1f} %", f"Rend. Medio: {df_res_35['Ret_20g'].mean():+.2f}%")
            with k3:
                st.metric("Alpha Medio PEAD (+20g)", f"{df_res_35['Alpha_20g'].mean():+.2f} %", "Extra-rendimento post-utili")
            with k4:
                st.metric("Significatività (p-value)", f"{pval_pead_20:.4f}", "✅ EDGE REALE" if pval_pead_20 < 0.05 else "⚪ Rumoroso")

            righe_mat_35 = []
            for h in orizzonti_35:
                s_ret, s_alp = df_res_35[f"Ret_{h}g"], df_res_35[f"Alpha_{h}g"]
                _, pv_h = stats.ttest_1samp(s_alp, 0.0) if len(s_alp) > 1 else (0.0, 1.0)
                righe_mat_35.append({
                    "Orizzonte": f"+{h} Giorni", "Win Rate Assoluto": f"{(s_ret > 0).mean() * 100:.1f}%",
                    f"Win Rate vs {pead_bench}": f"{(s_alp > 0).mean() * 100:.1f}%", "Rend. Medio": f"{s_ret.mean():+.2f}%",
                    "Alpha Medio": f"{s_alp.mean():+.2f}%", "p-value": f"{pv_h:.4f}", "Affidabilità": "✅ SÌ" if pv_h < 0.05 else "⚪ NO"
                })
            st.dataframe(pd.DataFrame(righe_mat_35), use_container_width=True, hide_index=True)

            fig_35 = grp.Figure()
            x_35 = [f"+{h}g" for h in orizzonti_35]
            fig_35.add_trace(grp.Bar(x=x_35, y=[float(df_res_35[f"Ret_{h}g"].mean()) for h in orizzonti_35], name=f"Rendimento {pead_ticker} (%)", marker_color="#38bdf8"))
            fig_35.add_trace(grp.Bar(x=x_35, y=[float(df_res_35[f"Alpha_{h}g"].mean()) for h in orizzonti_35], name=f"Alpha vs {pead_bench} (%)", marker_color="#22c55e"))
            fig_35.update_layout(template="plotly_dark", barmode="group", height=360, margin=dict(l=20, r=20, t=30, b=20), legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
            st.plotly_chart(fig_35, use_container_width=True, key="t35_chart_pead")

            df_show_35 = df_res_35.copy()
            for h in orizzonti_35:
                df_show_35[f"Alpha_{h}g"] = df_show_35[f"Alpha_{h}g"].round(2)
            st.dataframe(df_show_35[["Data Trimestrale", "EPS Stimato", "EPS Reale", "Surprise (%)", "Reazione Giorno 1 (%)", "Alpha_1g", "Alpha_5g", "Alpha_20g", "Alpha_60g"]].iloc[::-1], use_container_width=True, hide_index=True)

# ==============================================================================
# MODULO: EDGE STATISTICO BUYBACK
# ==============================================================================
if scelta_modulo == "💎 Edge Statistico Buyback":
    import sqlite3

    st.subheader("💎 Laboratorio Quantitativo: Database Buyback & Edge Statistico")
    with st.expander("📖 Guida Operativa Completa: Come Usare l'Edge Buyback & Collegamenti Strategici", expanded=False):
        st.markdown("""
        ### 🎯 Cosa fa questo modulo e a cosa serve?
        Identifica le società che riacquistano attivamente le proprie azioni dai rendiconti finanziari ufficiali (10-Q / 10-K), creando una **domanda strutturale garantita** che sostiene il titolo e riduce il flottante.

        ### 🚦 Come interpretare e usare i dati
        1. **Significatività Statistica (`p-value`):** Verifica nella matrice che l'orizzonte **+20g** o **+60g** abbia **`p-value < 0.05`** e **Win Rate vs Benchmark > 55%**.
        2. **Selezione Watchlist:** Dalla classifica finale isola i titoli con **Eventi $\ge 4$**, **Win Rate vs Benchmark $\ge 60\%$** ed **Alpha Medio +20g > +1.5%**.
        3. **⚠️ Regola Blackout Period:** Negli USA le aziende **sospendono i buyback** nelle 2–4 settimane prima degli *earnings*. Evita ingressi basati sul buyback a ridosso della trimestrale.
        """)

    DB_BUYBACK = "buyback_reali.db"
    conn_bb = sqlite3.connect(DB_BUYBACK, timeout=15)
    conn_bb.execute("""
        CREATE TABLE IF NOT EXISTS buybacks_yf (
            ticker TEXT NOT NULL,
            company_name TEXT,
            form TEXT,
            filed_date TEXT,
            value_usd REAL,
            UNIQUE(ticker, form, filed_date)
        )
    """)
    conn_bb.commit()
    conn_bb.close()

    bb_c1, bb_c2, bb_c3 = st.columns(3)
    with bb_c1:
        bb_tickers_str = st.text_area(
            "Tickers USA da Analizzare (separati da virgola):",
            value="AAPL, MSFT, NVDA, META, GOOGL, AMZN, JPM, BAC, XOM, CVX, UNH, LLY",
            height=95,
            key="t20_bb_tk_custom"
        )
    with bb_c2:
        min_bb_mln = st.number_input("Importo Minimo Buyback (Mln $):", min_value=0, max_value=50000, value=50, step=50, key="t20_min_mln")
        bb_benchmark = st.selectbox("Benchmark di Confronto:", ["SPY", "QQQ", "IWM", "DIA"], index=0, key="t20_bb_bench_sel")
    with bb_c3:
        aggiorna_bb = st.checkbox("📥 Scarica / Aggiorna bilanci prima del calcolo", value=True, key="t20_bb_chk_dl")
        bb_anno_start = st.selectbox("Anno Inizio Studio:", list(range(2018, 2027)), index=2, key="t20_bb_yr_sel")

    if st.button("💎 Calcola Edge Statistico Post-Buyback", type="primary", use_container_width=True, key="t20_btn_run_buyback_edge"):
        lista_tk_bb = [t.strip().upper().replace(".", "-") for t in bb_tickers_str.split(",") if t.strip()]
        if not lista_tk_bb:
            st.error("❌ Inserisci almeno un ticker valido.")
            st.stop()

        if aggiorna_bb:
            barra_bb = st.progress(0.0, text="Acquisizione rendiconti finanziari buyback...")
            conn = sqlite3.connect(DB_BUYBACK, timeout=20)
            cur = conn.cursor()
            for idx_b, tk in enumerate(lista_tk_bb):
                barra_bb.progress((idx_b + 1) / len(lista_tk_bb), text=f"Bilanci buyback: {tk} ({idx_b + 1}/{len(lista_tk_bb)})")
                try:
                    t_obj = yf.Ticker(tk)
                    comp_name = t_obj.info.get("shortName", tk) if isinstance(t_obj.info, dict) else tk
                    for form_lbl, cf_df in [("10-Q", t_obj.quarterly_cashflow), ("10-K", t_obj.cashflow)]:
                        if cf_df is None or cf_df.empty:
                            continue
                        target_rows = [r for r in cf_df.index if "Repurchase Of Capital Stock" in str(r) or "Common Stock Payments" in str(r)]
                        if not target_rows:
                            continue
                        serie_bb = cf_df.loc[target_rows[0]].dropna()
                        for dt_col, val in serie_bb.items():
                            if float(val) < 0:
                                dt_p = pd.to_datetime(dt_col)
                                filed_est = (dt_p + pd.Timedelta(days=35 if form_lbl == "10-Q" else 55)).strftime("%Y-%m-%d")
                                cur.execute("INSERT OR IGNORE INTO buybacks_yf VALUES (?, ?, ?, ?, ?)", (tk, str(comp_name), form_lbl, filed_est, abs(float(val))))
                except Exception:
                    continue
            conn.commit()
            conn.close()
            barra_bb.empty()

        conn = sqlite3.connect(DB_BUYBACK, timeout=15)
        ph = ",".join(["?"] * len(lista_tk_bb))
        df_ev = pd.read_sql_query(
            f"SELECT ticker, company_name, form, filed_date, MAX(value_usd) as buyback_usd FROM buybacks_yf WHERE ticker IN ({ph}) AND value_usd >= ? AND filed_date >= ? GROUP BY ticker, filed_date ORDER BY filed_date ASC",
            conn, params=lista_tk_bb + [float(min_bb_mln) * 1e6, f"{bb_anno_start}-01-01"]
        )
        conn.close()

        if df_ev.empty:
            st.warning("⚠️ Nessun evento buyback trovato con i filtri impostati.")
            st.stop()

        df_ev["filed_date"] = pd.to_datetime(df_ev["filed_date"]).dt.tz_localize(None)
        simboli_yf = list(set(df_ev["ticker"].tolist() + [bb_benchmark]))

        with st.spinner(f"Calcolo Event Study su {len(df_ev)} eventi buyback..."):
            raw_px = yf.download(tickers=simboli_yf, start=f"{bb_anno_start - 1}-12-01", auto_adjust=True, progress=False)
            closes_px = raw_px["Close"].copy() if isinstance(raw_px.columns, pd.MultiIndex) else raw_px.copy()
            closes_px.index = pd.to_datetime(closes_px.index).tz_localize(None)
            closes_px = closes_px.sort_index().ffill()

        orizzonti = [1, 5, 20, 60]
        tdays = closes_px.index
        risultati_edge = []

        for _, row in df_ev.iterrows():
            tk_y, ev_dt = row["ticker"], row["filed_date"]
            if tk_y not in closes_px.columns or bb_benchmark not in closes_px.columns:
                continue
            idx_pos = int(tdays.searchsorted(ev_dt))
            if idx_pos >= len(tdays) - max(orizzonti):
                continue
            p0_s, p0_b = float(closes_px.iloc[idx_pos][tk_y]), float(closes_px.iloc[idx_pos][bb_benchmark])
            if np.isnan(p0_s) or np.isnan(p0_b) or p0_s <= 0 or p0_b <= 0:
                continue
            rec_ev = {"Ticker": tk_y, "Azienda": row["company_name"], "Data_Filing": ev_dt.strftime("%Y-%m-%d"), "Buyback_Mln": round(float(row["buyback_usd"]) / 1e6, 1)}
            valido = True
            for h in orizzonti:
                ph_s, ph_b = float(closes_px.iloc[idx_pos + h][tk_y]), float(closes_px.iloc[idx_pos + h][bb_benchmark])
                if np.isnan(ph_s) or np.isnan(ph_b):
                    valido = False
                    break
                r_s, r_b = (ph_s / p0_s) - 1.0, (ph_b / p0_b) - 1.0
                rec_ev[f"ret_{h}d"], rec_ev[f"alpha_{h}d"] = r_s, r_s - r_b
            if valido:
                risultati_edge.append(rec_ev)

        if not risultati_edge:
            st.warning("⚠️ Nessun evento allineato con i prezzi storici.")
            st.stop()

        df_edge = pd.DataFrame(risultati_edge)
        _, pval_20 = stats.ttest_1samp(df_edge["alpha_20d"], 0.0) if len(df_edge) > 1 else (0.0, 1.0)

        k1, k2, k3, k4 = st.columns(4)
        with k1:
            st.metric("Eventi Buyback", f"{len(df_edge):,}", f"Su {df_edge['Ticker'].nunique()} aziende")
        with k2:
            st.metric(f"Win Rate vs {bb_benchmark} (+20g)", f"{(df_edge['alpha_20d'] > 0).mean() * 100:.1f} %", f"Rend. Medio: {df_edge['ret_20d'].mean() * 100:+.2f}%")
        with k3:
            st.metric("Alpha Medio (+20g)", f"{df_edge['alpha_20d'].mean() * 100:+.2f} %", f"Vs {bb_benchmark}")
        with k4:
            st.metric("Significatività (p-value)", f"{pval_20:.4f}", "✅ SIGNIFICATIVO" if pval_20 < 0.05 else "⚪ Rumoroso")

        fig_ev = grp.Figure()
        x_lbl = [f"+{h}g" for h in orizzonti]
        fig_ev.add_trace(grp.Bar(x=x_lbl, y=[df_edge[f"ret_{h}d"].mean() * 100 for h in orizzonti], name="Rendimento Titolo (%)", marker_color="#38bdf8"))
        fig_ev.add_trace(grp.Bar(x=x_lbl, y=[df_edge[f"alpha_{h}d"].mean() * 100 for h in orizzonti], name=f"Alpha vs {bb_benchmark} (%)", marker_color="#22c55e"))
        fig_ev.update_layout(template="plotly_dark", barmode="group", height=350, margin=dict(l=20, r=20, t=20, b=20), legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
        st.plotly_chart(fig_ev, use_container_width=True, key="t20_chart_bb_horizons")

        tk_rank = df_edge.groupby(["Ticker", "Azienda"]).agg(
            Eventi=("alpha_20d", "count"),
            Tot_Buyback_Mld=("Buyback_Mln", lambda x: round(x.sum() / 1000.0, 2)),
            Win_Rate_Bench=("alpha_20d", lambda x: round((x > 0).mean() * 100, 1)),
            Alpha_Medio_20g=("alpha_20d", lambda x: round(x.mean() * 100, 2)),
            Rend_Medio_20g=("ret_20d", lambda x: round(x.mean() * 100, 2))
        ).reset_index().sort_values(by="Alpha_Medio_20g", ascending=False).reset_index(drop=True)
        st.dataframe(tk_rank, use_container_width=True, hide_index=True)
# ==============================================================================
# MODULO: MONTE CARLO & VALUE AT RISK (VAR)
# ==============================================================================
if scelta_modulo == "🎲 Monte Carlo & Value at Risk":

    st.subheader("🎲 Stress Test Previsionale: Simulazione Monte Carlo & Value at Risk (VaR)")

    with st.expander("📖 Guida Dettagliata all'Utilizzo: Cosa fa, Modelli e Lettura VaR / CVaR", expanded=False):
        st.markdown("""
        ### 🎯 Cosa fa questo modulo e a cosa serve?
        Invece di guardare solo al passato, proietta nel futuro **migliaia di possibili scenari di prezzo** partendo dal rendimento medio e dalla volatilità storica dell'asset, permettendoti di misurare il rischio massimo prima di aprire una posizione.

        ### ⚙️ Modelli di Simulazione disponibili
        * **Bootstrap Storico (Consigliato per Cigni Neri):** Estrae casualmente i veri rendimenti giornalieri del passato (incluse giornate di panico estremo o rally improvvisi), catturando le **code grasse (*Fat Tails*)** dei mercati reali.
        * **Moto Browniano Geometrico (GBM):** Modello quantitativo standard (lo stesso usato nella formula di Black-Scholes) che assume rendimenti logaritmici normalmente distribuiti.

        ### 📊 Come leggere gli indicatori di rischio
        * **VaR 95% (Value at Risk):** La perdita massima attesa nell'orizzonte scelto con il 95% di probabilità (nel restante 5% degli scenari peggiori la perdita può superare questa soglia).
        * **CVaR / Expected Shortfall (95%):** La perdita media calcolata esclusivamente dentro quel 5% di scenari catastrofici (misura l'impatto medio di un crollo severo).
        """)

    mc_col1, mc_col2, mc_col3 = st.columns(3)
    with mc_col1:
        if "mc_jump_tk" in st.session_state and st.session_state["mc_jump_tk"]:
            st.session_state["mc_tk_in"] = st.session_state.pop("mc_jump_tk")
        mc_ticker = st.text_input("Inserisci Ticker:", value="NVDA", key="mc_tk_in").strip().upper()
        mc_capitale = st.number_input("Capitale Allocato ($/€):", min_value=100, value=10000, step=500, key="mc_cap_in")
    with mc_col2:
        mc_giorni_futuri = st.slider("Giorni di Borsa Futuri:", min_value=10, max_value=252, value=63, step=5, key="mc_days_sl")
        mc_num_paths = st.slider("Numero Traiettorie:", min_value=500, max_value=10000, value=2500, step=500, key="mc_paths_sl")
    with mc_col3:
        mc_metodo = st.selectbox("Metodo Simulazione:", ["Bootstrap Storico (Fat Tails)", "Moto Browniano Geometrico (GBM)"], index=0, key="mc_method_sel")
        mc_storico = st.selectbox("Storico Calibrazione:", ["1 Anno", "3 Anni", "5 Anni", "10 Anni"], index=1, key="mc_hist_sel")
        mappa_per_mc = {"1 Anno": "1y", "3 Anni": "3y", "5 Anni": "5y", "10 Anni": "10y"}

    if st.button("🎲 Avvia Simulazione Monte Carlo & Calcola VaR", type="primary", use_container_width=True, key="btn_run_mc"):
        with st.spinner(f"Generazione di {mc_num_paths} scenari futuri a {mc_giorni_futuri} giorni per {mc_ticker}..."):
            df_mc = yf.download(tickers=mc_ticker, period=mappa_per_mc[mc_storico], interval="1d", auto_adjust=False, multi_level_index=False, progress=False)
            if df_mc is None or df_mc.empty or len(df_mc) < 60:
                st.error("❌ Dati storici insufficienti per calibrare il simulatore.")
                st.stop()

            df_mc.columns = [str(c).strip() for c in df_mc.columns]
            close_mc = df_mc["Close"].astype(float).dropna()
            prezzo_start = float(close_mc.iloc[-1])

            log_rets = np.log(close_mc / close_mc.shift(1)).dropna().values
            mu, sigma = float(np.mean(log_rets)), float(np.std(log_rets))

            rng_mc = np.random.default_rng(seed=42)
            if "GBM" in mc_metodo:
                drift = mu - 0.5 * (sigma ** 2)
                daily_log_sim = drift + sigma * rng_mc.normal(0.0, 1.0, size=(mc_giorni_futuri, mc_num_paths))
            else:
                daily_log_sim = rng_mc.choice(log_rets, size=(mc_giorni_futuri, mc_num_paths), replace=True)

            cum_log_returns = np.vstack([np.zeros((1, mc_num_paths)), np.cumsum(daily_log_sim, axis=0)])
            price_paths = prezzo_start * np.exp(cum_log_returns)

            prezzi_finali = price_paths[-1, :]
            rendimenti_finali_pct = ((prezzi_finali - prezzo_start) / prezzo_start) * 100.0
            pnl_finali_usd = mc_capitale * (rendimenti_finali_pct / 100.0)

            p05, p25, p50, p75, p95 = [np.percentile(price_paths, q, axis=1) for q in (5, 25, 50, 75, 95)]
            var_95_pct = float(np.percentile(rendimenti_finali_pct, 5))
            cvar_95_pct = float(np.mean(rendimenti_finali_pct[rendimenti_finali_pct <= var_95_pct]))

            k1, k2, k3, k4 = st.columns(4)
            with k1:
                st.metric(f"🎯 Target Mediano ({mc_giorni_futuri}g)", f"{round(float(np.median(prezzi_finali)), 2)}", f"Da {round(prezzo_start, 2)} ({round(float(np.median(rendimenti_finali_pct)), 1)}%)")
            with k2:
                st.metric("🟢 Probabilità Profitto", f"{round(float(np.mean(prezzi_finali > prezzo_start) * 100.0), 1)} %", f"Su {mc_num_paths} scenari")
            with k3:
                st.metric("⚠️ VaR 95% (Rischio Limite)", f"{round(var_95_pct, 2)} %", f"Perdita Max: {round(mc_capitale * (var_95_pct / 100.0), 2)}")
            with k4:
                st.metric("🚨 CVaR 95% (Cigno Nero)", f"{round(cvar_95_pct, 2)} %", f"Perdita Media Coda: {round(mc_capitale * (cvar_95_pct / 100.0), 2)}")

            asse_giorni = list(range(0, mc_giorni_futuri + 1))
            fig_mc = grp.Figure()
            for s_idx in range(min(60, mc_num_paths)):
                fig_mc.add_trace(grp.Scatter(x=asse_giorni, y=price_paths[:, s_idx], mode="lines", line=dict(color="rgba(148, 163, 184, 0.12)", width=1), showlegend=False, hoverinfo="skip"))
            fig_mc.add_trace(grp.Scatter(x=asse_giorni, y=p95, mode="lines", line=dict(color="#22c55e", width=1.5, dash="dot"), name="95° Percentile"))
            fig_mc.add_trace(grp.Scatter(x=asse_giorni, y=p05, mode="lines", line=dict(color="#ef4444", width=1.5, dash="dot"), fill="tonexty", fillcolor="rgba(56, 189, 248, 0.08)", name="5° Percentile (VaR 95%)"))
            fig_mc.add_trace(grp.Scatter(x=asse_giorni, y=p75, mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"))
            fig_mc.add_trace(grp.Scatter(x=asse_giorni, y=p25, mode="lines", line=dict(width=0), fill="tonexty", fillcolor="rgba(56, 189, 248, 0.22)", name="Fascia 25°–75° Pct"))
            fig_mc.add_trace(grp.Scatter(x=asse_giorni, y=p50, mode="lines", line=dict(color="#f59e0b", width=3), name="Mediana (50° Pct)"))
            fig_mc.add_hline(y=prezzo_start, line_dash="dash", line_color="rgba(255,255,255,0.4)")
            fig_mc.update_layout(template="plotly_dark", xaxis_title="Giorni di Borsa Futuri", yaxis_title=f"Prezzo {mc_ticker}", height=480, margin=dict(l=20, r=20, t=20, b=20), dragmode="pan", legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
            applica_crosshair_tv(fig_mc, hovermode="x", sync_all_x=False)
            st.plotly_chart(fig_mc, use_container_width=True, key="chart_mc_fanchart", config={"scrollZoom": True})

            righe_mc_tab = []
            for pct_v, label_s in [(1, "🚨 Cigno Nero (1° Pct)"), (5, "⚠️ VaR 95% (5° Pct)"), (25, "🟡 Sotto Media (25° Pct)"), (50, "🎯 Mediano (50° Pct)"), (75, "🟢 Sopra Media (75° Pct)"), (95, "🌟 Euforia (95° Pct)")]:
                pnl_s = float(np.percentile(pnl_finali_usd, pct_v))
                righe_mc_tab.append({
                    "Scenario Statistico": label_s,
                    "Prezzo Stimato": round(float(np.percentile(prezzi_finali, pct_v)), 2),
                    "Variazione (%)": f"{round(float(np.percentile(rendimenti_finali_pct, pct_v)), 2)} %",
                    "Profitto / Perdita": f"{round(pnl_s, 2)}",
                    "Capitale Finale": f"{round(mc_capitale + pnl_s, 2)}"
                })
            st.dataframe(pd.DataFrame(righe_mc_tab), use_container_width=True, hide_index=True)
# ==============================================================================
#  MODULO: META-LABELING AI (RANDOM FOREST CLASSIFIER)
# ==============================================================================
if scelta_modulo == "🤖 Meta-Labeling AI (Random Forest)":
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.metrics import roc_auc_score

    st.subheader("🤖 Meta-Labeling AI — Filtro Probabilistico sui Setup (Random Forest)")

    with st.expander("📖 Guida Quantitativa Completa: Cosa fa l'AI e Come Filtra i Falsi Segnali", expanded=False):
        st.markdown("""
        ### 🎯 Cosa fa questo modulo e a cosa serve?
        Applica il **Meta-Labeling** (Marcos López de Prado) per separare la generazione del segnale tecnico dalla decisione di entrare a mercato:
        1. **Modello Primario:** Genera i segnali grezzi (Breakout Massimi 20g oppure Mean-Reversion Z-Score ≤ -1.5).
        2. **Triple-Barrier Labeling:** Verifica storicamente se ogni segnale ha toccato prima il **Take Profit (`+K * ATR`)** o lo **Stop Loss (`-1.5 * ATR`)** entro 20 sedute.
        3. **Random Forest Classifier:** Addestra una foresta di alberi decisionali su **8 feature quantitative** (**Hurst, Z-Score, Distanza SMA 200, RSI, Volatilità 30g, ATR%, RVOL, Macro S&P 500**) sul primo 70% dello storico e testa al buio sull'ultimo 30% **Out-of-Sample**, scartando i setup con probabilità inferiore alla soglia scelta.
        """)

    ai_c1, ai_c2, ai_c3, ai_c4 = st.columns(4)
    with ai_c1:
        ai_ticker = st.text_input("Ticker da Analizzare:", value="NVDA", key="t36_ai_tk").strip().upper()
    with ai_c2:
        ai_strat_primaria = st.selectbox("Strategia Primaria:", ["Breakout Massimi 20g (Trend-Following)", "Ritorno alla Media Z-Score ≤ -1.5 (Mean-Reversion)"], index=0, key="t36_ai_strat")
    with ai_c3:
        ai_per_lbl = st.selectbox("Storico Training + Test:", ["5 Anni", "10 Anni", "15 Anni", "Storico Massimo (Max)"], index=2, key="t36_ai_per")
        mappa_per_36 = {"5 Anni": "5y", "10 Anni": "10y", "15 Anni": "15y", "Storico Massimo (Max)": "max"}
    with ai_c4:
        ai_prob_thresh = st.slider("Soglia Minima Probabilità AI (%):", min_value=50, max_value=80, value=60, step=2, key="t36_ai_prob") / 100.0

    ai_r1, ai_r2, ai_r3 = st.columns(3)
    with ai_r1:
        ai_tp_mult = st.selectbox("Take Profit (Multiplo ATR):", [2.0, 2.5, 3.0, 4.0], index=1, key="t36_ai_tp")
    with ai_r2:
        ai_sl_mult = st.selectbox("Stop Loss (Multiplo ATR):", [1.0, 1.5, 2.0], index=1, key="t36_ai_sl")
    with ai_r3:
        ai_capitale = st.number_input("Capitale Operativo ($/€):", min_value=1000, value=10000, step=500, key="t36_ai_cap")

    def _hurst_fast_36(arr_log):
        if len(arr_log) < 40:
            return 0.5
        lags = range(10, min(35, len(arr_log) // 2))
        tau = [max(1e-8, float(np.std(arr_log[lg:] - arr_log[:-lg]))) for lg in lags]
        if len(tau) < 5:
            return 0.5
        poly = np.polyfit(np.log(list(lags)), np.log(tau), 1)
        return float(np.clip(poly[0] * 2.0, 0.05, 0.95))

    if st.button("🤖 Addestra Meta-Labeling AI & Valuta Setup Live", type="primary", use_container_width=True, key="t36_btn_run"):
        with st.spinner(f"Training Random Forest e validazione Out-of-Sample su {ai_ticker}..."):
            raw_36 = yf.download(tickers=[ai_ticker, "^GSPC"], period=mappa_per_36[ai_per_lbl], interval="1d", auto_adjust=True, progress=False)
            if raw_36 is None or raw_36.empty:
                st.error("❌ Errore durante il download dei dati storici.")
                st.stop()

            if isinstance(raw_36.columns, pd.MultiIndex):
                c_tk = raw_36["Close"][ai_ticker].astype(float).dropna()
                h_tk = raw_36["High"][ai_ticker].astype(float).reindex(c_tk.index).ffill()
                l_tk = raw_36["Low"][ai_ticker].astype(float).reindex(c_tk.index).ffill()
                v_tk = raw_36["Volume"][ai_ticker].astype(float).reindex(c_tk.index).fillna(0)
                c_spx = raw_36["Close"]["^GSPC"].astype(float).reindex(c_tk.index).ffill() if "^GSPC" in raw_36["Close"].columns else c_tk
            else:
                c_tk, h_tk, l_tk, v_tk = raw_36["Close"].astype(float).dropna(), raw_36["High"].astype(float), raw_36["Low"].astype(float), raw_36["Volume"].astype(float).fillna(0)
                c_spx = c_tk

            if len(c_tk) < 400:
                st.error("❌ Storico insufficiente (servono almeno 400 sedute).")
                st.stop()

            df_f = pd.DataFrame(index=c_tk.index)
            tr = pd.concat([h_tk - l_tk, (h_tk - c_tk.shift(1)).abs(), (l_tk - c_tk.shift(1)).abs()], axis=1).max(axis=1)
            df_f["ATR"] = tr.rolling(14).mean()
            df_f["ATR_Pct"] = (df_f["ATR"] / c_tk) * 100.0
            sma200 = c_tk.rolling(200).mean()
            df_f["Dist_SMA200"] = ((c_tk - sma200) / sma200) * 100.0
            ma50, sd50 = c_tk.rolling(50).mean(), c_tk.rolling(50).std().replace(0, 1e-6)
            df_f["Z_Score"] = (c_tk - ma50) / sd50
            delta_c = c_tk.diff()
            df_f["RSI"] = 100.0 - (100.0 / (1.0 + delta_c.where(delta_c > 0, 0).rolling(14).mean() / (-delta_c.where(delta_c < 0, 0)).rolling(14).mean().replace(0, 1e-5)))
            df_f["Vol_30d"] = np.log(c_tk / c_tk.shift(1)).rolling(30).std() * np.sqrt(252) * 100.0
            df_f["RVOL"] = np.where(v_tk > 0, v_tk / v_tk.rolling(20).mean().replace(0, 1.0), 1.0)
            spx_sma200 = c_spx.rolling(200).mean()
            df_f["Macro_Trend"] = ((c_spx - spx_sma200) / spx_sma200) * 100.0

            if "Breakout" in ai_strat_primaria:
                df_f["Primary_Signal"] = (c_tk > h_tk.rolling(20).max().shift(1)).astype(int)
            else:
                df_f["Primary_Signal"] = ((df_f["Z_Score"] <= -1.5) & (df_f["Z_Score"].shift(1) > -1.5)).astype(int)

            feature_cols = ["Dist_SMA200", "Z_Score", "RSI", "Vol_30d", "ATR_Pct", "RVOL", "Macro_Trend", "Hurst"]
            c_arr, h_arr, l_arr, atr_arr, sig_arr = c_tk.to_numpy(), h_tk.to_numpy(), l_tk.to_numpy(), df_f["ATR"].to_numpy(), df_f["Primary_Signal"].to_numpy()
            log_c_arr = np.log(c_arr)

            eventi_ml = []
            for i in range(210, len(df_f) - 20):
                if sig_arr[i] == 1:
                    entry_p, atr_i = float(c_arr[i]), float(atr_arr[i])
                    if np.isnan(atr_i) or atr_i <= 0:
                        continue
                    tp_lvl, sl_lvl = entry_p + float(ai_tp_mult) * atr_i, entry_p - float(ai_sl_mult) * atr_i
                    label_bin, ret_realizzato = 0, (float(c_arr[i + 20]) - entry_p) / entry_p
                    for f_step in range(1, 21):
                        if float(l_arr[i + f_step]) <= sl_lvl:
                            label_bin, ret_realizzato = 0, (sl_lvl - entry_p) / entry_p
                            break
                        if float(h_arr[i + f_step]) >= tp_lvl:
                            label_bin, ret_realizzato = 1, (tp_lvl - entry_p) / entry_p
                            break
                    row_feat = df_f.iloc[i]
                    eventi_ml.append({
                        "Data": df_f.index[i], "Dist_SMA200": float(row_feat["Dist_SMA200"]), "Z_Score": float(row_feat["Z_Score"]),
                        "RSI": float(row_feat["RSI"]), "Vol_30d": float(row_feat["Vol_30d"]), "ATR_Pct": float(row_feat["ATR_Pct"]),
                        "RVOL": float(row_feat["RVOL"]), "Macro_Trend": float(row_feat["Macro_Trend"]),
                        "Hurst": _hurst_fast_36(log_c_arr[i - 120 : i + 1]), "Label": label_bin, "Ret_Trade": ret_realizzato
                    })
            if len(eventi_ml) < 40:
                st.warning(f"⚠️ Trovati solo {len(eventi_ml)} segnali storici (servono almeno 40 eventi).")
                st.stop()

            df_ml = pd.DataFrame(eventi_ml).dropna()
            split_idx = int(len(df_ml) * 0.70)
            df_train, df_test = df_ml.iloc[:split_idx], df_ml.iloc[split_idx:].copy()

            rf_model = RandomForestClassifier(n_estimators=250, max_depth=4, min_samples_leaf=5, random_state=42, class_weight="balanced")
            rf_model.fit(df_train[feature_cols], df_train["Label"])

            probs_oos = rf_model.predict_proba(df_test[feature_cols])[:, 1]
            df_test["Prob_AI"] = probs_oos
            df_test["Accettato_AI"] = (probs_oos >= ai_prob_thresh).astype(int)

            df_acc = df_test[df_test["Accettato_AI"] == 1]
            wr_base_oos = float(df_test["Label"].mean() * 100.0)
            wr_ai_oos = float(df_acc["Label"].mean() * 100.0) if len(df_acc) > 0 else 0.0
            auc_score = float(roc_auc_score(df_test["Label"], probs_oos)) if len(set(df_test["Label"])) > 1 else 0.50

            last_r = df_f.iloc[-1]
            X_oggi = pd.DataFrame([{col: float(last_r[col]) for col in feature_cols if col != "Hurst"} | {"Hurst": _hurst_fast_36(log_c_arr[-121:])}])
            prob_oggi = float(rf_model.predict_proba(X_oggi[feature_cols])[0, 1])

            if int(last_r["Primary_Signal"]) == 1 and prob_oggi >= ai_prob_thresh:
                st.success(f"🟢 **SEGNALE PRIMARIO ATTIVO + APPROVATO DALL'AI ({ai_ticker}):** Probabilità TP stimata al **{prob_oggi*100:.1f}%**.")
            elif int(last_r["Primary_Signal"]) == 1:
                st.error(f"🔴 **SEGNALE BLOCCATO DALL'AI ({ai_ticker}):** Probabilità stimata solo al **{prob_oggi*100:.1f}%** (Sotto soglia {ai_prob_thresh*100:.0f}%).")
            else:
                st.info(f"⚪ **NESSUN TRIGGER OGGI ({ai_ticker}):** Probabilità AI alle condizioni attuali: **{prob_oggi*100:.1f}%**.")

            k1, k2, k3, k4 = st.columns(4)
            with k1:
                st.metric("Win Rate Base (Senza AI)", f"{wr_base_oos:.1f} %", f"Su {len(df_test)} trade OOS")
            with k2:
                st.metric("Win Rate Filtrato (Con AI)", f"{wr_ai_oos:.1f} %", f"Su {len(df_acc)} approvati ({wr_ai_oos - wr_base_oos:+.1f}%)")
            with k3:
                st.metric("Rend. Medio Trade AI", f"{(df_acc['Ret_Trade'].mean()*100 if len(df_acc)>0 else 0.0):+.2f} %", f"Vs {df_test['Ret_Trade'].mean()*100:+.2f}% base")
            with k4:
                st.metric("Qualità Modello (ROC-AUC)", f"{auc_score:.2f}", "0.50 = Caso | > 0.60 = Predittivo")

            g36_c1, g36_c2 = st.columns(2)
            with g36_c1:
                df_imp = pd.DataFrame({"Fattore": feature_cols, "Importanza (%)": rf_model.feature_importances_ * 100.0}).sort_values(by="Importanza (%)", ascending=True)
                fig_imp = grp.Figure(data=[grp.Bar(y=df_imp["Fattore"], x=df_imp["Importanza (%)"], orientation="h", marker_color="#38bdf8", text=[f"{v:.1f}%" for v in df_imp["Importanza (%)"]], textposition="outside")])
                fig_imp.update_layout(template="plotly_dark", height=360, title="Feature Importance (%)", margin=dict(l=20, r=40, t=35, b=20))
                st.plotly_chart(fig_imp, use_container_width=True, key="t36_chart_feat_imp")
            with g36_c2:
                eq_base = np.cumprod(1.0 + df_test["Ret_Trade"].to_numpy()) * ai_capitale
                eq_ai = np.cumprod(1.0 + np.where(df_test["Accettato_AI"] == 1, df_test["Ret_Trade"].to_numpy(), 0.0)) * ai_capitale
                fig_eq_ai = grp.Figure()
                fig_eq_ai.add_trace(grp.Scatter(x=df_test["Data"], y=eq_ai, mode="lines+markers", name="Con Filtro AI", line=dict(color="#22c55e", width=2.5)))
                fig_eq_ai.add_trace(grp.Scatter(x=df_test["Data"], y=eq_base, mode="lines", name="Senza Filtro AI", line=dict(color="#64748b", width=1.8, dash="dash")))
                fig_eq_ai.update_layout(template="plotly_dark", height=360, title="Equity Out-of-Sample", margin=dict(l=20, r=20, t=35, b=20), legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
                st.plotly_chart(fig_eq_ai, use_container_width=True, key="t36_chart_ai_eq")

# ==============================================================================
# MODULO: WALK-FORWARD & DEFLATED SHARPE RATIO
# ==============================================================================
if scelta_modulo == "🔬 Walk-Forward & Deflated Sharpe":

    st.subheader("🔬 Laboratorio Anti-Overfitting: Walk-Forward Matrix & Deflated Sharpe Ratio")

    with st.expander("📖 Guida Quantitativa Completa: Cosa fa e Come Validare una Strategia", expanded=False):
        st.markdown("""
        ### 🎯 Cosa fa questo modulo e a cosa serve?
        È il filtro anti-overfitting istituzionale per evitare di operare su parametri "perfetti sul passato" ma perdenti sul futuro:
        1. **Walk-Forward Optimization:** Allena la strategia su un blocco **In-Sample (IS)** e la testa **al buio** sul blocco successivo **Out-of-Sample (OOS)** facendo scorrere la finestra nel tempo. Una **Walk-Forward Efficiency (WFE) ≥ 50%** indica robustezza.
        2. **Deflated Sharpe Ratio (DSR — Bailey & López de Prado):** Corregge lo Sharpe Ratio penalizzandolo in base al numero di combinazioni testate e all'asimmetria/curtosi dei rendimenti. Un **DSR ≥ 85–95%** certifica che il vantaggio statistico non è frutto del caso.
        """)

    wf_c1, wf_c2, wf_c3, wf_c4 = st.columns(4)
    with wf_c1:
        wf_ticker = st.text_input("Ticker da Validare:", value="QQQ", key="t34_wf_tk").strip().upper()
    with wf_c2:
        wf_strategia = st.selectbox("Strategia da Testare:", ["Trend-Following (Breakout Canale)", "Mean-Reversion (Z-Score Bande)"], index=0, key="t34_wf_strat")
    with wf_c3:
        wf_per_lbl = st.selectbox("Profondità Storica:", ["5 Anni", "10 Anni", "15 Anni", "Storico Massimo (Max)"], index=1, key="t34_wf_per")
        mappa_per_34 = {"5 Anni": "5y", "10 Anni": "10y", "15 Anni": "15y", "Storico Massimo (Max)": "max"}
    with wf_c4:
        wf_n_folds = st.slider("Finestre Walk-Forward (Fold OOS):", min_value=4, max_value=10, value=6, step=1, key="t34_wf_folds")

    wf_r1, wf_r2 = st.columns(2)
    with wf_r1:
        wf_train_ratio = st.slider("Proporzione In-Sample (Addestramento %):", min_value=60, max_value=80, value=70, step=5, key="t34_wf_ratio") / 100.0
    with wf_r2:
        wf_fee_bps = st.number_input("Commissioni + Slippage per Trade (%):", min_value=0.0, max_value=1.0, value=0.10, step=0.05, key="t34_wf_fee") / 100.0

    def _simula_strategia_34(close_arr, strat_tipo, p1, p2, fee_pct):
        n = len(close_arr)
        rets_strat = np.zeros(n)
        pos = 0
        s_series = pd.Series(close_arr)
        if "Trend-Following" in strat_tipo:
            upper = s_series.rolling(int(p1)).max().shift(1).to_numpy()
            lower = s_series.rolling(int(p2)).min().shift(1).to_numpy()
            for i in range(max(int(p1), int(p2)) + 1, n):
                rets_strat[i] = pos * ((close_arr[i] / close_arr[i - 1]) - 1.0)
                if pos == 0 and close_arr[i] > upper[i]:
                    pos, rets_strat[i] = 1, rets_strat[i] - fee_pct
                elif pos == 1 and close_arr[i] < lower[i]:
                    pos, rets_strat[i] = 0, rets_strat[i] - fee_pct
        else:
            ma = s_series.rolling(int(p1)).mean().shift(1).to_numpy()
            sd = s_series.rolling(int(p1)).std().shift(1).replace(0, 1e-6).to_numpy()
            z_arr = (close_arr - ma) / sd
            for i in range(int(p1) + 1, n):
                rets_strat[i] = pos * ((close_arr[i] / close_arr[i - 1]) - 1.0)
                if pos == 0 and z_arr[i] <= -float(p2):
                    pos, rets_strat[i] = 1, rets_strat[i] - fee_pct
                elif pos == 1 and z_arr[i] >= 0.0:
                    pos, rets_strat[i] = 0, rets_strat[i] - fee_pct
        std_s = float(np.std(rets_strat))
        sharpe = float((np.mean(rets_strat) / std_s) * np.sqrt(252.0)) if std_s > 1e-8 else 0.0
        cagr = float((np.prod(1.0 + rets_strat) ** (252.0 / max(1, n)) - 1.0) * 100.0)
        return rets_strat, sharpe, cagr

    def _calcola_deflated_sharpe(rets_oos, sr_osservato, n_trials):
        t_len = len(rets_oos)
        if t_len < 30 or n_trials < 2:
            return 0.0, 0.0
        skew = float(stats.skew(rets_oos))
        kurt = float(stats.kurtosis(rets_oos, fisher=False))
        sr_d = sr_osservato / np.sqrt(252.0)
        euler_gamma = 0.5772156649
        z1, z2 = stats.norm.ppf(1.0 - 1.0 / n_trials), stats.norm.ppf(1.0 - 1.0 / (n_trials * np.e))
        sr_star_d = np.sqrt(1.0 / max(1, t_len)) * ((1.0 - euler_gamma) * z1 + euler_gamma * z2)
        denom = np.sqrt(max(1e-6, (1.0 - skew * sr_d + ((kurt - 1.0) / 4.0) * (sr_d ** 2)) / max(1, t_len - 1)))
        return float(sr_star_d * np.sqrt(252.0)), float(stats.norm.cdf((sr_d - sr_star_d) / denom) * 100.0)

    if st.button("🔬 Avvia Walk-Forward Validation & Calcola DSR", type="primary", use_container_width=True, key="t34_btn_run"):
        with st.spinner(f"Validazione Out-of-Sample su {wf_ticker}..."):
            df_34 = yf.download(tickers=wf_ticker, period=mappa_per_34[wf_per_lbl], interval="1d", auto_adjust=True, multi_level_index=False, progress=False)
            if df_34 is None or df_34.empty or len(df_34) < 500:
                st.error("❌ Dati storici insufficienti (servono almeno 500 sedute).")
                st.stop()

            df_34.columns = [str(c).strip() for c in df_34.columns]
            close_34 = df_34["Close"].astype(float).dropna()
            prices_arr, dates_arr, tot_len = close_34.to_numpy(), close_34.index, len(close_34)

            griglia_parametri = [(p1, p2) for p1 in (20, 40, 60, 90) for p2 in (10, 20, 30, 45) if p2 < p1] if "Trend-Following" in wf_strategia else [(p1, p2) for p1 in (20, 30, 50, 80) for p2 in (1.5, 2.0, 2.5)]
            step_size = tot_len // (wf_n_folds + 1)
            train_len = max(180, min(int(step_size * (wf_train_ratio / (1.0 - wf_train_ratio))), tot_len // 2))

            oos_returns_all, oos_dates_all, bh_returns_all, righe_folds = [], [], [], []
            idx_cursor, fold_num = train_len, 1

            while idx_cursor + 40 < tot_len:
                end_oos = min(tot_len, idx_cursor + step_size)
                slice_is, slice_oos = prices_arr[idx_cursor - train_len : idx_cursor], prices_arr[idx_cursor - 95 : end_oos]
                best_sr_is, best_cagr_is, best_pair = -999.0, 0.0, griglia_parametri[0]
                for p1, p2 in griglia_parametri:
                    _, sr_i, cagr_i = _simula_strategia_34(slice_is, wf_strategia, p1, p2, wf_fee_bps)
                    if sr_i > best_sr_is:
                        best_sr_is, best_cagr_is, best_pair = sr_i, cagr_i, (p1, p2)

                rets_oos_full, _, _ = _simula_strategia_34(slice_oos, wf_strategia, best_pair[0], best_pair[1], wf_fee_bps)
                rets_oos_clean = rets_oos_full[95:]
                dates_oos_clean = dates_arr[idx_cursor : end_oos]
                bh_oos_clean = (prices_arr[idx_cursor : end_oos] / prices_arr[idx_cursor - 1 : end_oos - 1]) - 1.0

                sr_oos_fold = float((np.mean(rets_oos_clean) / max(1e-8, np.std(rets_oos_clean))) * np.sqrt(252.0))
                cagr_oos_fold = float((np.prod(1.0 + rets_oos_clean) ** (252.0 / max(1, len(rets_oos_clean))) - 1.0) * 100.0)
                wfe_fold = (cagr_oos_fold / best_cagr_is * 100.0) if best_cagr_is > 1.0 else 0.0

                righe_folds.append({
                    "Fold #": f"Fold {fold_num}",
                    "Periodo OOS": f"{dates_oos_clean[0].strftime('%Y-%m-%d')} → {dates_oos_clean[-1].strftime('%Y-%m-%d')}",
                    "Parametri IS": f"({best_pair[0]}, {best_pair[1]})",
                    "Sharpe IS": round(best_sr_is, 2), "Sharpe OOS": round(sr_oos_fold, 2),
                    "CAGR IS (%)": round(best_cagr_is, 1), "CAGR OOS (%)": round(cagr_oos_fold, 1), "WFE (%)": round(wfe_fold, 1)
                })
                oos_returns_all.extend(rets_oos_clean.tolist())
                oos_dates_all.extend(dates_oos_clean.tolist())
                bh_returns_all.extend(bh_oos_clean.tolist())
                idx_cursor = end_oos
                fold_num += 1
            arr_oos, arr_bh = np.array(oos_returns_all), np.array(bh_returns_all)
            sr_oos_glob = float((np.mean(arr_oos) / max(1e-8, np.std(arr_oos))) * np.sqrt(252.0))
            cagr_oos_glob = float((np.prod(1.0 + arr_oos) ** (252.0 / max(1, len(arr_oos))) - 1.0) * 100.0)
            df_folds = pd.DataFrame(righe_folds)
            wfe_media = float(df_folds["WFE (%)"].median()) if not df_folds.empty else 0.0
            sr_soglia_caso, dsr_prob = _calcola_deflated_sharpe(arr_oos, sr_oos_glob, len(griglia_parametri))

            k1, k2, k3, k4 = st.columns(4)
            with k1:
                st.metric("Sharpe Out-of-Sample", f"{sr_oos_glob:.2f}", f"Soglia anti-caso: {sr_soglia_caso:.2f}")
            with k2:
                st.metric("Deflated Sharpe (DSR)", f"{dsr_prob:.1f} %", "Probabilità edge reale")
            with k3:
                st.metric("Walk-Forward Efficiency", f"{wfe_media:.1f} %", "Target: ≥ 50%")
            with k4:
                st.metric("CAGR Out-of-Sample", f"{cagr_oos_glob:+.2f} %", f"Su {len(df_folds)} fold al buio")

            fig_34 = grp.Figure()
            fig_34.add_trace(grp.Scatter(x=oos_dates_all, y=np.cumprod(1.0 + arr_oos) * 100.0, mode="lines", name="Walk-Forward OOS", line=dict(color="#22c55e", width=2.5)))
            fig_34.add_trace(grp.Scatter(x=oos_dates_all, y=np.cumprod(1.0 + arr_bh) * 100.0, mode="lines", name=f"Buy & Hold ({wf_ticker})", line=dict(color="#64748b", width=1.8, dash="dash")))
            fig_34.update_layout(template="plotly_dark", height=440, yaxis_title="Base 100", margin=dict(l=20, r=20, t=30, b=20), dragmode="pan", legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
            applica_crosshair_tv(fig_34, hovermode="x", sync_all_x=False)
            st.plotly_chart(fig_34, use_container_width=True, key="t34_chart_wf_equity", config={"scrollZoom": True})
            st.dataframe(df_folds, use_container_width=True, hide_index=True)

# ==============================================================================
# MODULO: SCREENER INDICI & VIX (PARTE 1/2 - GUIDA & CORRELAZIONE ROLLING)
# ==============================================================================
if scelta_modulo == "🛡️ Screener Indici & VIX":

    st.subheader("🛡️ Laboratorio Correlazione Rolling (2–8 Asset) & Screener Indici/VIX")

    with st.expander("📖 Guida Dettagliata all'Utilizzo: Cosa fa, Correlazione Rolling e Segnali Fineco", expanded=False):
        st.markdown("""
        ### 🎯 Cosa fa questo modulo e a cosa serve?
        1. **Analisi Correlazione Rolling (2–8 Asset):** Mostra quanto due o più mercati si muovono insieme e come questo legame cambia nel tempo, verificando la significatività statistica (**p-value < 0.05**) e le bande di confidenza al 95% (**Fisher Z**).
        2. **Screener Serale Swing Trading & ETF Fineco:** Incrocia la correlazione a 20 giorni tra Indice e Volatilità implicita (**VIX / VXN**) con l'**RSI(14)**:
           * **🟢 LONG (Panico Sincronizzato):** Correlazione `< -0,80` (`p < 0.05`) + `RSI(14) < 35` → eccesso di paura seguito spesso da rimbalzo (ETF `CSSPX`, `CNDX`, `EXS1`, `ETFMIB`).
           * **🔴 SHORT / COPERTURA (Divergenza Anomala):** `RSI(14) > 65` ma correlazione risale sopra `-0,45` → istituzionali comprano protezione mentre i prezzi salgono (ETF inversi `XSPS`, `LQQS`, `DXSN`, `BERMIB`).
        """)

    st.markdown("### 🔬 1. Analisi Correlazione Rolling & Regimi (2–8 Asset)")
    SCORCIATOIE_PANIERI = {
        "🌐 Macro Cross-Asset (Azioni, VIX, Oro, Tech)": "^GSPC, ^VIX, GLD, ^NDX",
        "🇺🇸 Indici USA & Volatilità": "^GSPC, ^NDX, ^DJI, ^RUT, ^VIX",
        "🇪🇺 Indici Europa vs Wall Street": "^GSPC, ^GDAXI, FTSEMIB.MI, ^FCHI, ^STOXX50E",
        "💻 Big Tech & Semiconduttori": "AAPL, MSFT, NVDA, GOOGL, AMZN, META, TSLA",
        "🪙 Asset Rifugio, Valute & Crypto": "GLD, SLV, EURUSD=X, TLT, BTC-USD, ETH-USD",
        "🛢️ Materie Prime & Energia": "CL=F, GC=F, SI=F, NG=F, HG=F"
    }

    scorciatoia_scelta = st.selectbox("⚡ Scorciatoie Panieri Rapidi:", options=list(SCORCIATOIE_PANIERI.keys()), index=0, key="vix_preset_paniere")
    c_corr1, c_corr2, c_corr3 = st.columns(3)
    with c_corr1:
        raw_assets = st.text_input("Ticker da comparare (2–8):", value=SCORCIATOIE_PANIERI[scorciatoia_scelta], key=f"vix_multi_assets_{scorciatoia_scelta}")
    with c_corr2:
        finestra_label = st.selectbox("Finestra Rolling:", ["20 Giorni (Breve)", "1 Anno (252g)", "10 Anni (2520g)"], index=1, key="vix_roll_win")
        win_days = {"20 Giorni (Breve)": 20, "1 Anno (252g)": 252, "10 Anni (2520g)": 2520}[finestra_label]
    with c_corr3:
        storico_download = st.selectbox("Storico Dati:", ["5 Anni", "10 Anni", "20 Anni", "Storico Massimo (Max)"], index=3, key="vix_dl_per")
        mappa_dl = {"5 Anni": "5y", "10 Anni": "10y", "20 Anni": "20y", "Storico Massimo (Max)": "max"}

    if st.button("▶ Esegui Analisi Correlazione Rolling", type="primary", use_container_width=True, key="btn_run_rolling_corr"):
        lista_assets = [t.strip().upper() for t in raw_assets.split(",") if t.strip()]
        if len(lista_assets) < 2 or len(lista_assets) > 8:
            st.error("⚠️ Inserisci un numero di asset compreso tra 2 e 8.")
        else:
            with st.spinner("Download serie storiche e calcolo matrici di correlazione..."):
                dl_data = yf.download(lista_assets, period=mappa_dl[storico_download], auto_adjust=False, progress=False)["Close"]
                if isinstance(dl_data, pd.Series):
                    dl_data = dl_data.to_frame(name=lista_assets[0])
                returns_df = dl_data.dropna().pct_change().dropna()

                if len(returns_df) <= win_days:
                    st.error(f"⚠️ Dati storici comuni insufficienti ({len(returns_df)}g) per finestra {win_days}g.")
                else:
                    if len(lista_assets) >= 3:
                        corr_matrix = returns_df.tail(win_days).corr()
                        fig_mat = grp.Figure(data=grp.Heatmap(z=corr_matrix.values, x=corr_matrix.columns, y=corr_matrix.index, colorscale=[[0.0, "#ef4444"], [0.5, "#1e293b"], [1.0, "#22c55e"]], zmin=-1.0, zmax=1.0, text=np.round(corr_matrix.values, 3), texttemplate="%{text}"))
                        fig_mat.update_layout(template="plotly_dark", height=400, margin=dict(l=20, r=20, t=20, b=20))
                        st.plotly_chart(fig_mat, use_container_width=True, key="vix_corr_matrix_chart")

                    import itertools
                    coppie = list(itertools.combinations(lista_assets, 2))
                    tabs_coppie = st.tabs([f"{a1} / {a2}" for a1, a2 in coppie])
                    for (asset1, asset2), tab_c in zip(coppie, tabs_coppie):
                        with tab_c:
                            r_series = returns_df[asset1].rolling(window=win_days).corr(returns_df[asset2]).dropna()
                            r_clip = np.clip(r_series, -0.99999, 0.99999)
                            t_stat = r_clip * np.sqrt((win_days - 2) / (1 - r_clip**2))
                            p_vals = 2 * (1 - stats.t.cdf(np.abs(t_stat), df=win_days - 2))
                            z_val = np.arctanh(r_clip)
                            se = 1.0 / np.sqrt(max(1, win_days - 3))
                            ci_low, ci_high = np.tanh(z_val - 1.96 * se), np.tanh(z_val + 1.96 * se)

                            fig_pair = grp.Figure()
                            fig_pair.add_trace(grp.Scatter(x=r_series.index, y=ci_high, mode="lines", line=dict(width=0), showlegend=False))
                            fig_pair.add_trace(grp.Scatter(x=r_series.index, y=ci_low, mode="lines", line=dict(width=0), fill="tonexty", fillcolor="rgba(148, 163, 184, 0.22)", name="CI 95% (Fisher Z)"))
                            fig_pair.add_trace(grp.Scatter(x=r_series.index, y=r_series, mode="lines", line=dict(color="#eab308", width=2), name=f"Corr. ({finestra_label})"))
                            fig_pair.add_hline(y=0.7, line_dash="dot", line_color="#22c55e")
                            fig_pair.add_hline(y=-0.7, line_dash="dot", line_color="#ef4444")
                            fig_pair.update_layout(template="plotly_dark", yaxis=dict(range=[-1.05, 1.05]), height=400, margin=dict(l=20, r=20, t=25, b=20))
                            applica_crosshair_tv(fig_pair, hovermode="x", sync_all_x=False)
                            st.plotly_chart(fig_pair, use_container_width=True, key=f"pair_chart_{asset1}_{asset2}")

    # ==========================================================================
    # MODULO: SCREENER INDICI & VIX (PARTE 2/2 - VVIX 2° LIVELLO & FINECO)
    # ==========================================================================
    st.markdown("---")
    st.markdown("### ⚡ 2. Monitor Volatilità di 2° Livello (`VIX` vs `VVIX` — Bande Bollinger 3 Mesi)")
    st.caption("Studio Sartorelli/Rea (Ep. 15): intercetta le coperture istituzionali nascoste confrontando il VIX con il VVIX (volatilità delle opzioni sul VIX) sulle Bande di Bollinger a 63 sedute (3 mesi).")

    if st.button("📡 Analizza Regime VIX vs VVIX (Bande 3 Mesi)", type="primary", use_container_width=True, key="btn_run_vvix_monitor"):
        with st.spinner("Scaricamento serie storiche ^VIX e ^VVIX e calcolo Bande di Bollinger a 63 giorni..."):
            raw_vv = yf.download(["^VIX", "^VVIX"], period="2y", interval="1d", auto_adjust=False, progress=False)
            if raw_vv is None or raw_vv.empty or not isinstance(raw_vv.columns, pd.MultiIndex):
                st.error("❌ Dati ^VIX / ^VVIX non disponibili al momento.")
            else:
                df_vv = raw_vv["Close"][["^VIX", "^VVIX"]].dropna().copy()
                if len(df_vv) < 70:
                    st.warning("⚠️ Storico insufficiente per calcolare le Bande di Bollinger a 3 mesi (63g).")
                else:
                    win_bb3m = 63
                    for col_v in ["^VIX", "^VVIX"]:
                        ma_v = df_vv[col_v].rolling(win_bb3m).mean()
                        sd_v = df_vv[col_v].rolling(win_bb3m).std()
                        df_vv[f"{col_v}_MA"] = ma_v
                        df_vv[f"{col_v}_UP"] = ma_v + 2.0 * sd_v
                        df_vv[f"{col_v}_LO"] = ma_v - 2.0 * sd_v
                        df_vv[f"{col_v}_PCT"] = df_vv[col_v].rolling(win_bb3m).rank(pct=True) * 100.0

                    df_vv_plot = df_vv.tail(252).copy()
                    last_vv = df_vv_plot.iloc[-1]

                    vix_now = float(last_vv["^VIX"])
                    vix_pct = float(last_vv["^VIX_PCT"])
                    vvix_now = float(last_vv["^VVIX"])
                    vvix_pct = float(last_vv["^VVIX_PCT"])
                    vvix_up = float(last_vv["^VVIX_UP"])
                    vvix_ma = float(last_vv["^VVIX_MA"])

                    # Logica Divergenza Istituzionale (VIX calmo in basso, VVIX alto o sopra banda 3M)
                    if vvix_now >= vvix_up and vix_pct < 50.0:
                        st.error(
                            f"🚨 **ALLERTA DIVERGENZA ISTITUZIONALE (`VIX` calmo vs `VVIX` in breakout):** "
                            f"Il VIX è basso (`{vix_now:.2f}`, {vix_pct:.0f}° pct), ma il **VVIX (`{vvix_now:.2f}`) ha sfondato la banda superiore a 3 mesi (`{vvix_up:.2f}`)**! "
                            f"Gli operatori professionali stanno comprando protezione."
                        )
                    elif vvix_now > vvix_ma and vix_pct < 35.0:
                        st.warning(
                            f"⚠️ **TENSIONE LATENTE SULLE OPZIONI (`VVIX` sopra media 3M):** "
                            f"VIX schiacciato in basso (`{vix_now:.2f}`, {vix_pct:.0f}° pct) ma VVIX sopra la media 3M (`{vvix_now:.2f}` vs `{vvix_ma:.2f}`). Monitora eventuali strappi."
                        )
                    elif vvix_now >= vvix_up:
                        st.error(f"🔥 **PICCO DI VOLATILITÀ DI 2° LIVELLO:** Sia VIX (`{vix_now:.2f}`) che VVIX (`{vvix_now:.2f}`) sono in tensione estrema.")
                    else:
                        st.success(
                            f"🟢 **REGIME VOLATILITÀ ORDINATO:** VIX a `{vix_now:.2f}` ({vix_pct:.0f}° pct 3M) e VVIX a `{vvix_now:.2f}` ({vvix_pct:.0f}° pct 3M) entro le bande."
                        )

                    kv1, kv2, kv3, kv4 = st.columns(4)
                    with kv1:
                        st.metric("⚡ VIX Spot (1° Livello)", f"{vix_now:.2f}", f"Percentile 3M: {vix_pct:.0f}° pct")
                    with kv2:
                        st.metric("🎯 VVIX Spot (2° Livello)", f"{vvix_now:.2f}", f"Percentile 3M: {vvix_pct:.0f}° pct")
                    with kv3:
                        st.metric("📏 Banda Sup. VVIX (3M)", f"{vvix_up:.2f}", f"Distanza: {((vvix_now - vvix_up)/vvix_up)*100:+.1f}%")
                    with kv4:
                        st.metric("📊 Rapporto VVIX / VIX", f"{(vvix_now / max(1.0, vix_now)):.2f}x", "Alto = Coperture code attive")

                    fig_vv = make_subplots(
                        rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.07, row_heights=[0.52, 0.48],
                        subplot_titles=(
                            "1. VVIX (Volatilità delle Opzioni sul VIX) + Bande di Bollinger 3 Mesi (63g)",
                            "2. VIX (Volatilità S&P 500) + Bande di Bollinger 3 Mesi (63g)"
                        )
                    )

                    # Pannello 1: VVIX + BB 63g
                    fig_vv.add_trace(grp.Scatter(x=df_vv_plot.index, y=df_vv_plot["^VVIX_UP"], mode="lines", line=dict(color="rgba(239,68,68,0.45)", width=1.2, dash="dash"), name="Banda Sup. 3M"), row=1, col=1)
                    fig_vv.add_trace(grp.Scatter(x=df_vv_plot.index, y=df_vv_plot["^VVIX_LO"], mode="lines", line=dict(color="rgba(34,197,94,0.45)", width=1.2, dash="dash"), fill="tonexty", fillcolor="rgba(168,85,247,0.08)", name="Banda Inf. 3M"), row=1, col=1)
                    fig_vv.add_trace(grp.Scatter(x=df_vv_plot.index, y=df_vv_plot["^VVIX_MA"], mode="lines", line=dict(color="#f59e0b", width=1.3, dash="dot"), name="Media 3M"), row=1, col=1)
                    fig_vv.add_trace(grp.Scatter(x=df_vv_plot.index, y=df_vv_plot["^VVIX"], mode="lines", line=dict(color="#c084fc", width=2.2), name="VVIX"), row=1, col=1)

                    # Pannello 2: VIX + BB 63g
                    fig_vv.add_trace(grp.Scatter(x=df_vv_plot.index, y=df_vv_plot["^VIX_UP"], mode="lines", line=dict(color="rgba(239,68,68,0.45)", width=1.2, dash="dash"), showlegend=False), row=2, col=1)
                    fig_vv.add_trace(grp.Scatter(x=df_vv_plot.index, y=df_vv_plot["^VIX_LO"], mode="lines", line=dict(color="rgba(34,197,94,0.45)", width=1.2, dash="dash"), fill="tonexty", fillcolor="rgba(56,189,248,0.08)", showlegend=False), row=2, col=1)
                    fig_vv.add_trace(grp.Scatter(x=df_vv_plot.index, y=df_vv_plot["^VIX_MA"], mode="lines", line=dict(color="#f59e0b", width=1.3, dash="dot"), showlegend=False), row=2, col=1)
                    fig_vv.add_trace(grp.Scatter(x=df_vv_plot.index, y=df_vv_plot["^VIX"], mode="lines", line=dict(color="#38bdf8", width=2.2), name="VIX"), row=2, col=1)

                    fig_vv.update_layout(
                        template="plotly_dark", height=540, margin=dict(l=20, r=20, t=35, b=20), dragmode="pan",
                        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
                    )
                    applica_crosshair_tv(fig_vv, hovermode="x", sync_all_x=True)
                    st.plotly_chart(fig_vv, use_container_width=True, key="chart_vvix_bb3m", config={"scrollZoom": True})

    st.markdown("---")
    st.markdown("### 🎯 3. Screener Serale Swing Trading & Backtest Fineco")

    vix_col1, vix_col2, vix_col3 = st.columns(3)
    with vix_col1:
        vix_hold_days = st.slider("Holding Period Backtest (Giorni):", min_value=2, max_value=15, value=5, step=1, key="vix_hold")
    with vix_col2:
        vix_fee_pct = st.number_input("Commissioni/Spread A/R (%):", min_value=0.0, max_value=2.0, value=0.20, step=0.05, key="vix_fee") / 100.0
    with vix_col3:
        vix_periodo = st.selectbox("Orizzonte Backtest:", ["2y", "5y", "10y"], index=1, key="vix_per")

    MARKETS_VIX = {
        "S&P 500": {"index": "^GSPC", "vol": "^VIX", "fineco_long": "CSSPX", "fineco_short": "XSPS"},
        "Nasdaq 100": {"index": "^NDX", "vol": "^VXN", "fineco_long": "CNDX", "fineco_short": "LQQS"},
        "DAX 40": {"index": "^GDAXI", "vol": "^VIX", "fineco_long": "EXS1", "fineco_short": "DXSN"},
        "FTSE MIB": {"index": "FTSEMIB.MI", "vol": "^VIX", "fineco_long": "ETFMIB", "fineco_short": "BERMIB"}
    }

    if st.button("🚀 Esegui Screener Indici & Backtest Fineco", type="secondary", use_container_width=True, key="btn_run_vix"):
        results_vix = []
        for m_name, m_cfg in MARKETS_VIX.items():
            try:
                raw_dl = yf.download([m_cfg["index"], m_cfg["vol"]], period=vix_periodo, auto_adjust=False, progress=False)
                df = raw_dl["Close"].rename(columns={m_cfg["index"]: "IDX", m_cfg["vol"]: "VOL"}).dropna()
                if len(df) < 50:
                    continue
                df["corr_20"] = df["IDX"].pct_change().rolling(20).corr(df["VOL"].pct_change())
                corr_c = np.clip(df["corr_20"], -0.9999, 0.9999)
                t_st = corr_c * np.sqrt(18 / (1 - corr_c**2))
                df["p_val"] = 2 * (1 - stats.t.cdf(np.abs(t_st), df=18))
                delta = df["IDX"].diff()
                df["rsi"] = 100 - (100 / (1 + delta.where(delta > 0, 0).rolling(14).mean() / (-delta.where(delta < 0, 0)).rolling(14).mean().replace(0, 1e-5)))
                df = df.dropna(subset=["corr_20", "p_val", "rsi"])

                df["signal"] = 0
                df.loc[(df["corr_20"] < -0.80) & (df["rsi"] < 35) & (df["p_val"] < 0.05), "signal"] = 1
                df.loc[(df["corr_20"] > -0.45) & (df["rsi"] > 65), "signal"] = -1

                trades, in_trade_until = [], -1
                for i in range(len(df) - vix_hold_days):
                    if i <= in_trade_until:
                        continue
                    sig = df["signal"].iloc[i]
                    if sig != 0:
                        ep, xp = float(df["IDX"].iloc[i + 1]), float(df["IDX"].iloc[i + vix_hold_days])
                        raw_ret = (xp - ep) / ep if sig == 1 else (ep - xp) / ep
                        trades.append(raw_ret - vix_fee_pct)
                        in_trade_until = i + vix_hold_days

                trades = np.array(trades)
                last = df.iloc[-1]
                action = f"🟢 LONG ({m_cfg['fineco_long']})" if last["signal"] == 1 else (f"🔴 SHORT ({m_cfg['fineco_short']})" if last["signal"] == -1 else "⚪ NEUTRALE")
                results_vix.append({
                    "Mercato": m_name, "Corr 20g": round(float(last["corr_20"]), 3), "P-Value": round(float(last["p_val"]), 4),
                    "RSI(14)": round(float(last["rsi"]), 1), "Segnale Oggi": action, "Operazioni": len(trades),
                    "Win Rate %": round((trades > 0).mean() * 100, 1) if len(trades) > 0 else 0.0,
                    "Rend. Netto %": round((np.prod(1 + trades) - 1) * 100, 1) if len(trades) > 0 else 0.0
                })
            except Exception:
                continue
        if results_vix:
            st.dataframe(pd.DataFrame(results_vix), use_container_width=True, hide_index=True)

# ==============================================================================
# MODULO: DROP GIORNALIERO CUMULATO (MARKET BREADTH & STRESS)
# ==============================================================================
if scelta_modulo == "📉 Drop Giornaliero Cumulato":

    st.subheader("📉 Drop Giornaliero Cumulato — Monitoraggio Stress di Mercato")

    with st.expander("📖 Guida Dettagliata all'Utilizzo: Cosa fa, Parametri e Interpretazione", expanded=False):
        st.markdown("""
        ### 🎯 Cosa fa questo modulo e a cosa serve?
        È un indicatore di **ampiezza di mercato (*Market Breadth*)** che conta quanti componenti di un indice (**NASDAQ 100** o **S&P 500**) subiscono un forte calo giornaliero (es. `≤ -7%`) e li somma su una finestra mobile (*rolling*, es. `5 giorni`):
        * **🚨 Picchi del conteggio:** Segnalano capitolazione e vendite forzate diffuse (aree storiche di rimbalzo).
        * **🟢 Conteggio basso con indice in salita:** Trend sano e ordinato.
        * **⚠️ Divergenza di Deterioramento:** L'indice resta sui massimi ma i crolli interni aumentano (*rotazione difensiva*).
        """)

    d_col1, d_col2, d_col3, d_col4 = st.columns(4)
    with d_col1:
        indice_drop = st.radio("Seleziona Indice:", options=["NASDAQ 100", "S&P 500"], horizontal=True, key="drop_indice_sel")
    with d_col2:
        soglia_drop_pct = st.number_input("Soglia drop (%):", min_value=1.0, max_value=25.0, value=7.0, step=0.5, key="drop_soglia_in")
    with d_col3:
        rolling_giorni_drop = st.number_input("Rolling (giorni):", min_value=1, max_value=60, value=5, step=1, key="drop_rolling_in")
    with d_col4:
        periodo_drop_label = st.selectbox("Orizzonte Storico:", ["1 Anno", "2 Anni", "3 Anni", "5 Anni"], index=1, key="drop_per_sel")
        mappa_per_drop = {"1 Anno": "1y", "2 Anni": "2y", "3 Anni": "3y", "5 Anni": "5y"}

    if st.button("▶ Esegui Analisi Drop Cumulato", type="primary", use_container_width=True, key="btn_run_drop_cumulato"):
        tk_str_drop, _ = scarica_paniere_universale("🇺🇸 USA", indice_drop, "Large Cap (>10B)")
        lista_tk_drop = [t.strip() for t in tk_str_drop.split(",") if t.strip()][:120]
        ticker_idx_yf = "^NDX" if indice_drop == "NASDAQ 100" else "^GSPC"

        with st.spinner(f"Analisi vettoriale su {len(lista_tk_drop)} componenti di {indice_drop}..."):
            per_dl = mappa_per_drop[periodo_drop_label]
            dati_comp = yf.download(tickers=lista_tk_drop, period=per_dl, interval="1d", auto_adjust=False, progress=False)["Close"]
            dati_idx = yf.download(tickers=ticker_idx_yf, period=per_dl, interval="1d", auto_adjust=False, multi_level_index=False, progress=False)["Close"]
            if isinstance(dati_idx, pd.DataFrame):
                dati_idx = dati_idx.squeeze()

        if dati_comp.empty or dati_idx.empty:
            st.error("❌ Impossibile scaricare i dati storici.")
            st.stop()

        ret_giornalieri = dati_comp.pct_change() * 100.0
        conteggio_day = (ret_giornalieri <= -abs(float(soglia_drop_pct))).sum(axis=1)
        conteggio_rolling = conteggio_day.rolling(window=int(rolling_giorni_drop)).sum()

        df_drop_res = pd.DataFrame({"Indice": dati_idx, "Conteggio_Rolling": conteggio_rolling, "Conteggio_Giorno": conteggio_day}).dropna()
        val_att_roll = int(df_drop_res["Conteggio_Rolling"].iloc[-1])
        media_roll = round(float(df_drop_res["Conteggio_Rolling"].mean()), 1)

        k1, k2, k3, k4 = st.columns(4)
        with k1:
            st.metric(f"Drop Cumulato ({rolling_giorni_drop}gg)", f"{val_att_roll} eventi", f"Ultima seduta: {int(df_drop_res['Conteggio_Giorno'].iloc[-1])} titoli")
        with k2:
            st.metric("Media Storica Rolling", f"{media_roll} eventi", "Baseline normale")
        with k3:
            st.metric("Picco Massimo Stress", f"{int(df_drop_res['Conteggio_Rolling'].max())} eventi", f"Il {df_drop_res['Conteggio_Rolling'].idxmax().strftime('%d/%m/%Y')}")
        with k4:
            stato_stress = "🚨 STRESS ELEVATO" if val_att_roll > media_roll * 2.5 else ("⚠️ TENSIONE" if val_att_roll > media_roll * 1.2 else "🟢 FASE TRANQUILLA")
            st.metric("Regime Attuale", stato_stress, f"Soglia <= -{soglia_drop_pct}%")

        fig_drop = make_subplots(specs=[[{"secondary_y": True}]])
        fig_drop.add_trace(grp.Scatter(x=df_drop_res.index, y=df_drop_res["Indice"], mode="lines", name=f"{indice_drop} (Log)", line=dict(color="#38bdf8", width=2.2)), secondary_y=False)
        fig_drop.add_trace(grp.Scatter(x=df_drop_res.index, y=df_drop_res["Conteggio_Rolling"], mode="lines", name=f"Drop <= -{soglia_drop_pct}% ({rolling_giorni_drop}gg)", line=dict(color="#ef4444", width=1.8), fill="tozeroy", fillcolor="rgba(239, 68, 68, 0.18)"), secondary_y=True)
        fig_drop.update_layout(template="plotly_dark", height=520, margin=dict(l=20, r=20, t=30, b=20), dragmode="pan", legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
        fig_drop.update_yaxes(title_text=f"{indice_drop} (Log)", type="log", secondary_y=False)
        fig_drop.update_yaxes(title_text="Conteggio Crolli", secondary_y=True, showgrid=False)
        applica_crosshair_tv(fig_drop, hovermode="x", sync_all_x=False)
        st.plotly_chart(fig_drop, use_container_width=True, key="chart_drop_cumulato", config={"scrollZoom": True})

        ultimi_ret = ret_giornalieri.iloc[-1].dropna()
        titoli_crollati_oggi = ultimi_ret[ultimi_ret <= -abs(float(soglia_drop_pct))].sort_values()
        if not titoli_crollati_oggi.empty:
            st.dataframe(pd.DataFrame({"Ticker": titoli_crollati_oggi.index, "Variazione (%)": np.round(titoli_crollati_oggi.values, 2)}), use_container_width=True, hide_index=True)
# ==============================================================================
# MODULO: ESECUZIONE OMS / EMS (PARTE 1/2 - CONTROLLI & COMMISSIONI FINECO)
# ==============================================================================
if scelta_modulo == "🤖 Esecuzione OMS / EMS (Bracket API)":

    st.subheader("🤖 Order & Execution Management System (FinecoX + Broker API)")

    with st.expander("📖 Guida Dettagliata all'Utilizzo: Come Generare Ticket FinecoX & Basket CSV", expanded=False):
        st.markdown("""
        ### 🎯 Cosa fa questo modulo e a cosa serve?
        Trasforma i livelli calcolati dalla dashboard in **ticket operativi completi (Entry + Stop Loss + Take Profit)** calibrati sulle commissioni reali di **Fineco**:
        1. **Calcolo Commissionale Fineco:** Calcola l'impatto esatto della tua tariffa (Standard `0,19%` min `2,95€` / max `19€`, USA/Under 30 `3,95 $/€`, Trading Attivo `6,95 €`, o ETF Zero Commissioni `0 €`) sul **Rapporto Rischio/Rendimento Netto**.
        2. **Ticket Guidato FinecoX:** Mostra i valori esatti da inserire nella maschera *"Ordine + Aggiungi Protezione"* di FinecoX.
        3. **Invio Diretto al Portafoglio Live:** Registra l'ordine eseguito in `posizioni_z.json` sincronizzandolo su GitHub.
        """)

    if "oms_order_log" not in st.session_state:
        st.session_state["oms_order_log"] = []
    if "oms_kill_switch" not in st.session_state:
        st.session_state["oms_kill_switch"] = False
    if "t40_oms_tk_in" not in st.session_state:
        st.session_state["t40_oms_tk_in"] = "NVDA"
    if "t40_oms_qty_in" not in st.session_state:
        st.session_state["t40_oms_qty_in"] = 15.0
    if "t40_oms_ent_in" not in st.session_state:
        st.session_state["t40_oms_ent_in"] = 135.00
    if "t40_oms_sl_in" not in st.session_state:
        st.session_state["t40_oms_sl_in"] = 129.50
    if "t40_oms_tp_in" not in st.session_state:
        st.session_state["t40_oms_tp_in"] = 146.00

    oms_c1, oms_c2, oms_c3 = st.columns(3)
    with oms_c1:
        oms_broker = st.selectbox("Piattaforma di Esecuzione:", ["🇮🇹 FinecoX / PowerDesk (Ticket Protezioni + Basket CSV)", "Alpaca Markets (REST API)", "Interactive Brokers (ib_insync)"], index=0, key="t40_oms_broker_sel")
    with oms_c2:
        oms_piano_fineco = st.selectbox("Profilo Commissionale Fineco:", ["Standard 0,19% (Min 2,95€ - Max 19€)", "USA / Under 30 / Fisso (3,95 $/€)", "Trading Attivo (6,95 €)", "ETF / Certificati Zero Commissioni (0 €)"], index=0, key="t40_fineco_fee_sel")
    with oms_c3:
        st.markdown("<div style='padding-top:24px;'></div>", unsafe_allow_html=True)
        if st.button("🚨 KILL-SWITCH EMERGENZA", type="secondary", use_container_width=True, key="t40_oms_btn_kill"):
            st.session_state["oms_kill_switch"] = not st.session_state["oms_kill_switch"]

    if st.session_state["oms_kill_switch"]:
        st.error("🛑 **KILL-SWITCH ATTIVO:** Generazione ordini bloccata.")

    b_c1, b_c2, b_c3, b_c4, b_c5 = st.columns(5)
    with b_c1:
        oms_tk = st.text_input("Ticker / Simbolo:", key="t40_oms_tk_in").strip().upper()
    with b_c2:
        oms_side = st.selectbox("Direzione:", ["BUY (Long)", "SELL (Short - Marginazione)"], key="t40_oms_side_sel")
    with b_c3:
        oms_qty = st.number_input("Quantità (Pz):", min_value=0.01, step=1.0, key="t40_oms_qty_in")
    with b_c4:
        oms_entry = st.number_input("Prezzo Entry ($/€):", min_value=0.01, step=0.50, key="t40_oms_ent_in")
    with b_c5:
        oms_order_type = st.selectbox("Tipo Ordine Madre:", ["LIMIT (A Limite)", "STOP (Condizionato)", "MARKET (A Mercato)"], key="t40_oms_type_sel")

    sl_c1, sl_c2, sl_c3 = st.columns(3)
    with sl_c1:
        oms_sl = st.number_input("🛑 Stop Loss ($/€):", min_value=0.01, step=0.50, key="t40_oms_sl_in")
    with sl_c2:
        oms_tp = st.number_input("🎯 Take Profit ($/€):", min_value=0.01, step=0.50, key="t40_oms_tp_in")
    with sl_c3:
        controvalore_oms = float(oms_entry) * float(oms_qty)
        fee_singola = min(19.0, max(2.95, controvalore_oms * 0.0019)) if "0,19%" in oms_piano_fineco else (3.95 if "3,95" in oms_piano_fineco else (6.95 if "6,95" in oms_piano_fineco else 0.0))
        fee_ar = fee_singola * 2.0
        rischio_netto_tot = (abs(float(oms_entry) - float(oms_sl)) * float(oms_qty)) + fee_ar
        profitto_netto_tot = max(0.0, (abs(float(oms_tp) - float(oms_entry)) * float(oms_qty)) - fee_ar)
        rr_oms = profitto_netto_tot / rischio_netto_tot if rischio_netto_tot > 0 else 0.0
        st.metric(f"Rischio Netto (incl. {fee_ar:.2f} comm.)", f"{rischio_netto_tot:,.2f}", f"R:R Netto = 1 : {rr_oms:.2f} | Noz: {controvalore_oms:,.0f}")
    # ==========================================================================
    # MODULO: ESECUZIONE OMS / EMS (PARTE 2/2 - TICKET, PORTAFOGLIO & CSV)
    # ==========================================================================
    oms_btn1, oms_btn2 = st.columns(2)
    with oms_btn1:
        gen_ticket_clic = st.button(
            "🇮🇹 Genera Ticket FinecoX & Aggiungi a Coda Ordini",
            type="primary",
            use_container_width=True,
            disabled=st.session_state["oms_kill_switch"],
            key="t40_btn_oms_send"
        )
    with oms_btn2:
        if st.button(
            f"⚖️ Ordine Eseguito → Invia {oms_tk} al Portafoglio Live",
            type="secondary",
            use_container_width=True,
            disabled=st.session_state["oms_kill_switch"],
            key="t40_btn_send_to_pf"
        ):
            ok_pf, msg_pf = registra_posizione_in_portafoglio(
                ticker=oms_tk,
                direzione=oms_side,
                pezzi=oms_qty,
                prezzo_ingresso=oms_entry,
                stop_loss=oms_sl,
                take_profit=oms_tp,
                strategia="FinecoX OMS"
            )
            if ok_pf:
                st.success(f"✅ **{oms_tk}** aggiunto al **Portafoglio Live** e sincronizzato su GitHub!")
            else:
                st.warning(f"⚠️ **{oms_tk}** aggiunto al Portafoglio Live locale (Sync GitHub: {msg_pf}).")

    if gen_ticket_clic:
        tipo_clean = str(oms_order_type).split(" ")[0]
        sl_dist_pct = ((float(oms_sl) - float(oms_entry)) / float(oms_entry)) * 100.0
        tp_dist_pct = ((float(oms_tp) - float(oms_entry)) / float(oms_entry)) * 100.0
        azione_fineco = "ACQUISTO (Buy)" if "BUY" in oms_side else "VENDITA SHORT (Marginazione)"

        st.markdown(f"""
        <div style='background: rgba(15, 23, 42, 0.90); padding: 18px; border-radius: 14px; border: 1px solid rgba(56, 189, 248, 0.50); margin: 12px 0;'>
            <h4 style='margin-top:0; color:#38bdf8;'>🇮🇹 Ticket Operativo FinecoX — Maschera "Ordine + Aggiungi Protezione"</h4>
            <p style='margin-bottom:6px; font-size:15px;'>1️⃣ <b>Titolo & Operazione:</b> <code>{oms_tk}</code> &nbsp;|&nbsp; <b>Azione:</b> <b>{azione_fineco}</b> &nbsp;|&nbsp; <b>Quantità:</b> <code>{oms_qty:g}</code> (Controvalore: <b>{controvalore_oms:,.2f}</b>)</p>
            <p style='margin-bottom:6px; font-size:15px;'>2️⃣ <b>Ordine Madre:</b> <code>{tipo_clean}</code> al prezzo di <b>{oms_entry:.2f}</b></p>
            <p style='margin-bottom:6px; font-size:15px;'>3️⃣ <b>Protezione Stop Loss:</b> <span style='color:#ef4444; font-weight:bold;'>{oms_sl:.2f}</span> (<code>{sl_dist_pct:+.2f}%</code>)</p>
            <p style='margin-bottom:0; font-size:15px;'>4️⃣ <b>Protezione Take Profit:</b> <span style='color:#22c55e; font-weight:bold;'>{oms_tp:.2f}</span> (<code>{tp_dist_pct:+.2f}%</code>) &nbsp;|&nbsp; R:R Netto: <b>1 : {rr_oms:.2f}</b></p>
        </div>
        """, unsafe_allow_html=True)

        st.session_state["oms_order_log"].insert(0, {
            "Timestamp": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
            "Ticker": oms_tk, "Direzione": oms_side, "Tipo": tipo_clean,
            "Quantita": round(float(oms_qty), 2), "Entry": round(float(oms_entry), 2),
            "Stop_Loss": round(float(oms_sl), 2), "Take_Profit": round(float(oms_tp), 2),
            "Comm_AR": round(fee_ar, 2), "R_R_Netto": round(rr_oms, 2)
        })

    if st.session_state["oms_order_log"]:
        df_oms_log = pd.DataFrame(st.session_state["oms_order_log"])
        st.dataframe(df_oms_log, use_container_width=True, hide_index=True)
        c_exp1, c_exp2 = st.columns(2)
        with c_exp1:
            st.download_button("📥 Esporta Basket CSV (Excel & FinecoX)", data=df_oms_log.to_csv(index=False, sep=";").encode("utf-8"), file_name="basket_ordini_finecox.csv", mime="text/csv", use_container_width=True)
        with c_exp2:
            if st.button("🗑️ Svuota Coda Ordini", use_container_width=True, key="t40_btn_clear_log"):
                st.session_state["oms_order_log"] = []
                st.rerun()        

# ==============================================================================
# MODULO AUTONOMO: COMPARAZIONE ASSET MULTI-ORIZZONTE (PARTE 1/3)
# ==============================================================================
if scelta_modulo == "📊 Comparazione Asset":

    st.subheader("📊 Comparazione Asset — Analisi Storica Multi-Orizzonte & Correlazione")

    with st.expander("📖 Guida Rapida: Come Funziona e Come Leggere i 6 Output", expanded=False):
        st.markdown("""
        * **Scorciatoie & Watchlist Dinamica:** Usa i pulsanti rapidi (`SPX`, `NDX`, `Oro`, `BTC`, ecc.) oppure aggiungi/rimuovi singoli ticker e salva la tua lista in CSV.
        * **Data di Inizio (default 01/01/1950):** Allinea automaticamente il confronto alla data scelta (o alla prima quotazione disponibile per gli asset più recenti).
        * **1. Price Comparison (Log Scale):** Confronta la crescita percentuale partendo da Base 100 senza distorsioni tra prezzi bassi e alti.
        * **2. Rolling Returns (1–20 anni) & Distribuzione:** Mostra la costanza dei rendimenti annualizzati su finestre mobili e la loro dispersione statistica.
        * **3. Drawdown Storico (Underwater) & Max Underwater (gg):** Misura la profondità dei crolli e il numero massimo di giorni passati sotto il picco precedente.
        * **4. Heatmap di Correlazione:** Evidenzia quali strumenti si muovono insieme (`+1`) e quali fungono da copertura (`-1`).
        """)

    if "comp_asset_watchlist" not in st.session_state:
        st.session_state["comp_asset_watchlist"] = ["^GSPC", "^NDX", "GC=F", "TLT", "BTC-USD"]

    SCORCIATOIE_COMP = {
        "🏆 Compounder Quality USA (SO, HEI, WTW, FAST, CPRT, LIN, AME, APD, DCI, ORLY, APH)": [
            "SO", "HEI", "WTW", "FAST", "CPRT", "LIN", "AME", "APD", "DCI", "ORLY", "APH"
        ],
        "🌐 Macro Cross-Asset (S&P 500, Nasdaq, Oro, Bond, BTC)": ["^GSPC", "^NDX", "GC=F", "TLT", "BTC-USD"],
        "🇺🇸 Indici USA Storici (S&P 500, Dow Jones, Nasdaq, Russell)": ["^GSPC", "^DJI", "^IXIC", "^RUT"],
        "🇪🇺 Indici Europa vs USA (S&P 500, DAX, FTSE MIB, CAC 40)": ["^GSPC", "^GDAXI", "FTSEMIB.MI", "^FCHI"],
        "💻 Big Tech & Semiconduttori (AAPL, MSFT, NVDA, AMZN, GOOGL)": ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL"],
        "🛢️ Materie Prime & Valute (Oro, Argento, Petrolio WTI, EUR/USD)": ["GC=F", "SI=F", "CL=F", "EURUSD=X"],
    }


    sc_col1, sc_col2 = st.columns([2.2, 1.0])
    with sc_col1:
        preset_comp_sel = st.selectbox(
            "⚡ Scorciatoie Panieri Rapidi:",
            options=list(SCORCIATOIE_COMP.keys()),
            key="comp_preset_sel"
        )
    with sc_col2:
        st.markdown("<div style='padding-top: 28px;'></div>", unsafe_allow_html=True)
        if st.button("📥 Carica Paniere Selezionato", use_container_width=True, key="comp_btn_load_preset"):
            st.session_state["comp_asset_watchlist"] = list(SCORCIATOIE_COMP[preset_comp_sel])
            st.rerun()

    with st.container(border=True):
        st.markdown("##### 🗂️ Lista Asset Personalizzata & Gestione CSV")
        add_c1, add_c2, add_c3 = st.columns([1.4, 0.8, 1.8])
        with add_c1:
            nuovo_tk_comp = st.text_input(
                "Aggiungi Ticker (es. AAPL, ^GSPC, GC=F, ENEL.MI):",
                value="",
                placeholder="Scrivi simbolo e premi Aggiungi...",
                key="comp_add_tk_in"
            ).strip().upper()
        with add_c2:
            st.markdown("<div style='padding-top: 28px;'></div>", unsafe_allow_html=True)
            if st.button("➕ Aggiungi", use_container_width=True, key="comp_btn_add_tk"):
                if nuovo_tk_comp and nuovo_tk_comp not in st.session_state["comp_asset_watchlist"]:
                    st.session_state["comp_asset_watchlist"].append(nuovo_tk_comp)
                    st.rerun()
        with add_c3:
            st.markdown("<div style='padding-top: 28px;'></div>", unsafe_allow_html=True)
            if st.button("🗑️ Svuota Lista", use_container_width=True, key="comp_btn_clear_list"):
                st.session_state["comp_asset_watchlist"] = []
                st.rerun()

        asset_attivi_comp = st.multiselect(
            "✅ Checklist Asset Attivi nel Confronto (deseleziona per escludere temporaneamente):",
            options=st.session_state["comp_asset_watchlist"],
            default=st.session_state["comp_asset_watchlist"],
            key="comp_checklist_active"
        )

        csv_c1, csv_c2, csv_c3 = st.columns([1.1, 1.3, 1.6])
        with csv_c1:
            df_wl_export = pd.DataFrame({"Ticker": st.session_state["comp_asset_watchlist"]})
            st.download_button(
                "📤 Esporta Watchlist (CSV)",
                data=df_wl_export.to_csv(index=False).encode("utf-8"),
                file_name="watchlist_comparazione_asset.csv",
                mime="text/csv",
                use_container_width=True
            )
        with csv_c2:
            up_wl_csv = st.file_uploader("📥 Importa CSV Watchlist:", type=["csv"], label_visibility="collapsed", key="comp_up_csv")
            if up_wl_csv is not None:
                try:
                    df_imp = pd.read_csv(up_wl_csv)
                    col_t = "Ticker" if "Ticker" in df_imp.columns else df_imp.columns[0]
                    tks_imp = [str(x).strip().upper() for x in df_imp[col_t].dropna().tolist() if str(x).strip()]
                    if tks_imp:
                        st.session_state["comp_asset_watchlist"] = list(dict.fromkeys(tks_imp))
                        st.toast(f"Importati {len(tks_imp)} ticker dal CSV!", icon="✅")
                        st.rerun()
                except Exception as ex_c:
                    st.error(f"Errore lettura CSV: {ex_c}")
        with csv_c3:
            incolla_raw = st.text_input(
                "Oppure Copia & Incolla lista (separati da virgola):",
                value="",
                placeholder="Es: SPY, QQQ, GLD, TLT",
                label_visibility="collapsed",
                key="comp_paste_raw"
            )
            if incolla_raw.strip():
                tks_p = [t.strip().upper() for t in incolla_raw.split(",") if t.strip()]
                if tks_p and set(tks_p) != set(st.session_state["comp_asset_watchlist"]):
                    st.session_state["comp_asset_watchlist"] = list(dict.fromkeys(tks_p))
                    st.rerun()
    # ==========================================================================
    # MODULO AUTONOMO: COMPARAZIONE ASSET MULTI-ORIZZONTE (PARTE 2/3)
    # ==========================================================================
    p_c1, p_c2, p_c3 = st.columns([1.1, 1.3, 1.1])
    with p_c1:
        data_inizio_comp = st.date_input(
            "📅 Data di Inizio Analisi:",
            value=pd.to_datetime("1950-01-01"),
            min_value=pd.to_datetime("1920-01-01"),
            max_value=pd.Timestamp.now().date(),
            key="comp_start_date"
        )
    with p_c2:
        mappa_roll_comp = {
            "1 Anno (252g)": 252,
            "2 Anni (504g)": 504,
            "5 Anni (1260g)": 1260,
            "10 Anni (2520g)": 2520,
            "15 Anni (3780g)": 3780,
            "20 Anni (5040g)": 5040,
        }
        roll_scelta_comp = st.selectbox(
            "🔄 Finestra Rolling Returns:",
            options=list(mappa_roll_comp.keys()),
            index=2,
            key="comp_roll_sel"
        )
        win_roll_days = mappa_roll_comp[roll_scelta_comp]
    with p_c3:
        allineamento_comune = st.checkbox(
            "🔗 Allinea alla data comune più recente",
            value=False,
            help="Se attivo, taglia lo storico di tutti gli asset alla data di nascita del titolo più giovane.",
            key="comp_align_common"
        )

    @st.cache_data(ttl=3600, show_spinner=False)
    def _scarica_storico_comp(tickers_tuple, start_str):
        raw_d = yf.download(
            tickers=list(tickers_tuple),
            start=start_str,
            interval="1d",
            auto_adjust=True,
            progress=False
        )
        if raw_d is None or raw_d.empty:
            return pd.DataFrame()
        if isinstance(raw_d.columns, pd.MultiIndex):
            df_c = raw_d["Close"].copy()
        elif "Close" in raw_d.columns:
            df_c = raw_d[["Close"]].rename(columns={"Close": tickers_tuple[0]})
        else:
            df_c = raw_d.copy()
        if isinstance(df_c, pd.Series):
            df_c = df_c.to_frame(name=tickers_tuple[0])
        df_c.index = pd.to_datetime(df_c.index).tz_localize(None)
        return df_c.sort_index().ffill()

    if st.button("🚀 Avvia Comparazione Storica Multi-Asset", type="primary", use_container_width=True, key="comp_btn_run"):
        if not asset_attivi_comp:
            st.error("❌ Seleziona almeno un asset nella checklist per avviare l'analisi.")
            st.stop()

        with st.spinner(f"Download serie storiche dal {data_inizio_comp.strftime('%d/%m/%Y')} ed elaborazione metriche..."):
            df_comp = _scarica_storico_comp(tuple(asset_attivi_comp), data_inizio_comp.strftime("%Y-%m-%d"))

        if df_comp.empty:
            st.error("❌ Nessun dato trovato per i ticker selezionati.")
            st.stop()

        trovati = [c for c in asset_attivi_comp if c in df_comp.columns and df_comp[c].dropna().shape[0] > 10]
        mancanti = [c for c in asset_attivi_comp if c not in trovati]
        if mancanti:
            st.warning(f"⚠️ Ticker non disponibili o con storico insufficiente (esclusi): **{', '.join(mancanti)}**")
        if not trovati:
            st.stop()

        df_comp = df_comp[trovati].dropna(how="all")
        if allineamento_comune:
            df_comp = df_comp.dropna(how="any")

        st.markdown("##### 📈 1. Price Comparison (Base 100 — Scala Logaritmica)")
        fig_c_log = grp.Figure()
        for tk in trovati:
            s_v = df_comp[tk].dropna()
            if len(s_v) > 2:
                fig_c_log.add_trace(grp.Scatter(
                    x=s_v.index,
                    y=(s_v / float(s_v.iloc[0])) * 100.0,
                    mode="lines",
                    name=f"{tk} ({s_v.index[0].strftime('%Y')})"
                ))
        fig_c_log.update_layout(
            template="plotly_dark",
            yaxis_type="log",
            yaxis_title="Indice Base 100 (Log)",
            height=430,
            margin=dict(l=20, r=20, t=20, b=20),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        applica_crosshair_tv(fig_c_log, hovermode="x", sync_all_x=False)
        st.plotly_chart(fig_c_log, use_container_width=True, key="comp_chart_log", config={"scrollZoom": True})

        st.markdown(f"##### 🔄 2. Rolling Returns Annui ({roll_scelta_comp}) & Distribuzione")
        col_r1, col_r2 = st.columns([1.45, 1.0])
        fig_c_roll = grp.Figure()
        fig_c_hist = grp.Figure()
        anni_f = win_roll_days / 252.0

        for tk in trovati:
            s_v = df_comp[tk].dropna()
            if len(s_v) > win_roll_days:
                r_roll = (((s_v / s_v.shift(win_roll_days)) ** (1.0 / anni_f)) - 1.0) * 100.0
                r_roll = r_roll.dropna()
                fig_c_roll.add_trace(grp.Scatter(x=r_roll.index, y=r_roll, mode="lines", name=tk))
                fig_c_hist.add_trace(grp.Histogram(x=r_roll, name=tk, opacity=0.55, nbinsx=35))

        with col_r1:
            fig_c_roll.add_hline(y=0, line_dash="dash", line_color="rgba(255,255,255,0.35)")
            fig_c_roll.update_layout(
                template="plotly_dark",
                yaxis_title="CAGR Mobile (%)",
                height=370,
                margin=dict(l=15, r=15, t=20, b=15),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
            )
            applica_crosshair_tv(fig_c_roll, hovermode="x", sync_all_x=False)
            st.plotly_chart(fig_c_roll, use_container_width=True, key="comp_chart_roll", config={"scrollZoom": True})

        with col_r2:
            fig_c_hist.update_layout(
                template="plotly_dark",
                barmode="overlay",
                xaxis_title="Rendimento Annuo (%)",
                height=370,
                margin=dict(l=15, r=15, t=20, b=15),
                showlegend=False
            )
            st.plotly_chart(fig_c_hist, use_container_width=True, key="comp_chart_hist", config={"scrollZoom": True})
        # ======================================================================
        # MODULO AUTONOMO: COMPARAZIONE ASSET MULTI-ORIZZONTE (PARTE 3/3)
        # ======================================================================
        st.markdown("##### 🌊 3. Drawdown Storico (Curva Underwater %)")
        fig_c_uw = grp.Figure()
        righe_stat_comp = []

        for tk in trovati:
            s_v = df_comp[tk].dropna()
            if len(s_v) < 20:
                continue
            picco = s_v.cummax()
            dd_s = ((s_v - picco) / picco) * 100.0
            fig_c_uw.add_trace(grp.Scatter(x=dd_s.index, y=dd_s, mode="lines", name=tk))

            sotto_picco = (s_v < picco).values
            max_gg_uw, curr_gg = 0, 0
            for fl in sotto_picco:
                if fl:
                    curr_gg += 1
                    if curr_gg > max_gg_uw:
                        max_gg_uw = curr_gg
                else:
                    curr_gg = 0

            def _perf_finestra(gg):
                if len(s_v) > gg:
                    return f"{((float(s_v.iloc[-1]) / float(s_v.iloc[-gg - 1])) - 1.0) * 100.0:+.1f}%"
                return "N/D"

            anni_tot = max(0.1, len(s_v) / 252.0)
            cagr_tot = (((float(s_v.iloc[-1]) / float(s_v.iloc[0])) ** (1.0 / anni_tot)) - 1.0) * 100.0

            righe_stat_comp.append({
                "Ticker": tk,
                "Inizio Dati": s_v.index[0].strftime("%Y-%m-%d"),
                "CAGR Storico": f"{cagr_tot:+.2f}%",
                "1Y": _perf_finestra(252),
                "2Y": _perf_finestra(504),
                "5Y": _perf_finestra(1260),
                "10Y": _perf_finestra(2520),
                "15Y": _perf_finestra(3780),
                "20Y": _perf_finestra(5040),
                "Max Drawdown": f"{float(dd_s.min()):.1f}%",
                "Max Underwater (gg)": f"{max_gg_uw} gg"
            })

        fig_c_uw.update_layout(
            template="plotly_dark",
            yaxis_title="Drawdown (%)",
            height=360,
            margin=dict(l=20, r=20, t=20, b=20),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        applica_crosshair_tv(fig_c_uw, hovermode="x", sync_all_x=False)
        st.plotly_chart(fig_c_uw, use_container_width=True, key="comp_chart_uw", config={"scrollZoom": True})

        st.markdown("##### 📋 4. Rendimenti Periodici (1Y → 20Y) & Massimo Periodo Underwater")
        st.dataframe(pd.DataFrame(righe_stat_comp), use_container_width=True, hide_index=True)

        if len(trovati) >= 2:
            st.markdown("##### 🔥 5. Heatmap di Correlazione tra Asset (-1 a +1)")
            rets_c = df_comp[trovati].pct_change().dropna(how="all")
            corr_c = rets_c.corr(min_periods=20).fillna(0.0)
            z_c = corr_c.values.astype(float)

            fig_c_hm = grp.Figure(data=grp.Heatmap(
                z=z_c,
                x=list(corr_c.columns),
                y=list(corr_c.index),
                colorscale="RdBu",
                zmin=-1.0,
                zmax=1.0,
                text=np.round(z_c, 2).astype(str),
                texttemplate="%{text}",
                textfont=dict(size=12, color="white"),
                showscale=True
            ))
            fig_c_hm.update_layout(
                template="plotly_dark",
                height=420,
                margin=dict(l=20, r=20, t=20, b=20),
                yaxis=dict(autorange="reversed")
            )
            st.plotly_chart(fig_c_hm, use_container_width=True, key="comp_chart_heatmap", config={"scrollZoom": True})

# ==============================================================================
# MODULO: AZIENDE DA COMA — COMPOUNDER SECOLARI & STUDIO ECCESSI (PARTE 1/3)
# ==============================================================================
if scelta_modulo == "💤 Aziende da Coma":

    st.subheader("💤 Aziende da Coma — Screener Compounder ≥20Y, VP Momentum & Studio Eccessi")

    with st.expander("📖 Guida Operativa: I 4 Filtri di Selezione & Studio degli Eccessi", expanded=False):
        st.markdown("""
        * **1. Storico ≥ 20 Anni:** Scarta automaticamente i titoli giovani; accetta solo società che hanno superato almeno due decenni di cicli di mercato.
        * **2. Volume Profile su Cambi di Momentum & POC Inviolati:** Traccia un VP da ogni uscita dal "coma" (cambio momentum Z-Score) e verifica che i loro **POC non siano mai più stati perforati dal prezzo successivo**.
        * **3. Rolling Returns 5 Anni (1.260g) Positivi:** Calcola tutte le finestre mobili a 5 anni della storia del titolo e verifica che abbiano chiuso in positivo (default **100% delle finestre**).
        * **4. Studio degli Eccessi (Z-Score, RSI, SMA 200):** Misura se il titolo sta attraversando una fase di pausa/ritracciamento (**"in coma"** — Z-Score negativo o RSI scarico) per comprarlo a sconto, oppure se è in **eccesso euforico**.
        """)

    cm_c1, cm_c2, cm_c3 = st.columns(3)
    with cm_c1:
        coma_macro = st.selectbox("1️⃣ Macro Mercato:", list(GERARCHIA_MERCATI.keys()), key="coma_macro_sel")
    with cm_c2:
        coma_borse = list(GERARCHIA_MERCATI[coma_macro].keys())
        coma_borsa = st.selectbox("2️⃣ Borsa / Indice:", coma_borse, key=f"coma_borsa_{coma_macro}")
    with cm_c3:
        coma_caps = GERARCHIA_MERCATI[coma_macro][coma_borsa]
        coma_cap = st.selectbox("3️⃣ Capitalizzazione:", coma_caps, key=f"coma_cap_{coma_macro}_{coma_borsa}")

    coma_tickers_str, coma_fonte = scarica_paniere_universale(coma_macro, coma_borsa, coma_cap)
    st.caption(f"📌 **{coma_macro} — {coma_borsa} ({coma_cap})** | {coma_fonte}")

    f_cm1, f_cm2, f_cm3, f_cm4 = st.columns(4)
    with f_cm1:
        coma_min_anni = st.number_input("Storico Minimo (Anni):", min_value=10, max_value=40, value=20, step=1, key="coma_min_yrs")
    with f_cm2:
        coma_min_wr5y = st.slider("Rolling 5Y Positivi Min (%):", min_value=80, max_value=100, value=100, step=5, key="coma_wr5y_sl")
    with f_cm3:
        coma_max_tk = st.slider("Max Titoli da Scansionare:", min_value=20, max_value=500, value=100, step=20, key="coma_max_tk_sl")
    with f_cm4:
        st.markdown("<div style='padding-top: 28px;'></div>", unsafe_allow_html=True)
        coma_solo_promosse = st.checkbox("✅ Mostra solo Aziende Promosse", value=True, key="coma_chk_pass")

    coma_custom_tk = st.text_input(
        "Ticker specifici opzionali (lascia vuoto per scansionare il paniere selezionato):",
        value="",
        placeholder="Es: SO, HEI, WTW, FAST, CPRT, LIN, AME, APD, DCI, ORLY, APH",
        key="coma_custom_in"
    ).strip().upper()
    # ==========================================================================
    # MODULO: AZIENDE DA COMA — FUNZIONE VP MOMENTUM & PAGELLA (BLOCCO 2)
    # ==========================================================================
    def _analizza_vp_momentum_inviolati(df_in, z_win=50):
        c = df_in["Close"].astype(float)
        ma = c.rolling(z_win).mean()
        sd = c.rolling(z_win).std().replace(0, 1e-6)
        z = (c - ma) / sd
        z_ma9 = z.rolling(9).mean()

        cross_up = (z > z_ma9) & (z.shift(1) <= z_ma9.shift(1)) & (z.shift(1) <= -0.5)
        idx_eventi = [i for i, flag in enumerate(cross_up.values) if flag and i >= z_win and i < len(df_in) - 60]

        ancore = []
        ultimo_i = -999
        for i in idx_eventi:
            if i - ultimo_i >= 180:
                ancore.append(i)
                ultimo_i = i

        vp_list = []
        tutti_inviolati = True
        for idx_start in ancore:
            df_sub = df_in.iloc[idx_start:]
            poc_v, vah_v, val_v, pr_bins, vl_bins = calc_vp(df_sub, div=80)
            if poc_v is None:
                continue

            c_sub = df_sub["Close"].astype(float)
            sopra_idx = np.where(c_sub.values > poc_v)[0]
            if len(sopra_idx) == 0:
                inviolato = False
            else:
                primo_superamento = int(sopra_idx[0])
                prezzi_dopo = c_sub.iloc[primo_superamento + 1:]
                inviolato = bool((prezzi_dopo > poc_v).all()) if len(prezzi_dopo) > 0 else True

            if not inviolato:
                tutti_inviolati = False

            vp_list.append({
                "idx_start": idx_start,
                "data_start": df_in.index[idx_start],
                "poc": float(poc_v),
                "vah": float(vah_v),
                "val": float(val_v),
                "prices": pr_bins,
                "vols": vl_bins,
                "inviolato": inviolato
            })

        return vp_list, tutti_inviolati

    if st.button("💤 Avvia Screener 'Aziende da Coma' (≥20Y + VP Momentum + Rolling 5Y + Pagella)", type="primary", use_container_width=True, key="coma_btn_run"):
        lista_target_cm = [t.strip().upper() for t in coma_custom_tk.split(",") if t.strip()] if coma_custom_tk else [t.strip().upper() for t in coma_tickers_str.split(",") if t.strip()][:coma_max_tk]

        if not lista_target_cm:
            st.error("❌ Nessun ticker valido trovato.")
            st.stop()

        min_giorni_req = int(coma_min_anni * 252)
        win_5y = 1260
        risultati_coma = []
        barra_cm = st.progress(0.0, text="Download serie storiche secolari (MAX)...")

        for i in range(0, len(lista_target_cm), 25):
            blocco = lista_target_cm[i:i + 25]
            barra_cm.progress(min(1.0, (i + len(blocco)) / len(lista_target_cm)), text=f"Analisi batch {i + 1}–{min(i + len(blocco), len(lista_target_cm))} di {len(lista_target_cm)}...")
            try:
                raw_cm = yf.download(
                    tickers=blocco,
                    period="max",
                    interval="1d",
                    group_by="ticker",
                    auto_adjust=False,
                    threads=False,
                    progress=False
                )
            except Exception:
                continue

            for tk in blocco:
                try:
                    if isinstance(raw_cm.columns, pd.MultiIndex):
                        if tk not in raw_cm.columns.get_level_values(0):
                            continue
                        df_t = raw_cm[tk].dropna(subset=["Close", "High", "Low", "Volume"])
                    else:
                        df_t = raw_cm.dropna(subset=["Close", "High", "Low", "Volume"])

                    n_bars = len(df_t)
                    anni_storico = round(n_bars / 252.0, 1)
                    if n_bars < min_giorni_req:
                        continue

                    c_s = df_t["Close"].astype(float)
                    h_s = df_t["High"].astype(float)
                    p_now = float(c_s.iloc[-1])
                    ath_val = float(h_s.max())
                    dd_ath = ((p_now - ath_val) / ath_val) * 100.0 if ath_val > 0 else 0.0

                    # 1. Volume Profile su Cambi di Momentum & Verifica POC Inviolati
                    vp_mom_list, tutti_poc_inviolati = _analizza_vp_momentum_inviolati(df_t)
                    if not vp_mom_list:
                        continue

                    dist_min_poc = min(((p_now - item["poc"]) / item["poc"]) * 100.0 for item in vp_mom_list)

                    # 2. Rolling Returns 5 Anni (1260g)
                    roll_5y = (((c_s / c_s.shift(win_5y)) ** (1.0 / 5.0)) - 1.0) * 100.0
                    roll_5y = roll_5y.dropna()
                    if roll_5y.empty:
                        continue
                    pct_pos_5y = float((roll_5y > 0).mean() * 100.0)
                    min_roll_5y = float(roll_5y.min())
                    med_roll_5y = float(roll_5y.median())

                    # 3. Studio degli Eccessi (Z-Score 50g, RSI 14, Distanza SMA 200)
                    ma50 = c_s.rolling(50).mean()
                    sd50 = c_s.rolling(50).std().replace(0, 1e-6)
                    z_now = float(((c_s - ma50) / sd50).iloc[-1])

                    dc = c_s.diff()
                    rsi_now = float((100.0 - (100.0 / (1.0 + dc.where(dc > 0, 0).rolling(14).mean() / (-dc.where(dc < 0, 0)).rolling(14).mean().replace(0, 1e-5)))).iloc[-1])

                    sma200 = float(c_s.rolling(200).mean().iloc[-1])
                    dist_sma200 = ((p_now - sma200) / sma200) * 100.0 if sma200 > 0 else 0.0

                    # 4. Pagella Multi-Fattore (Ep. 14): % Giorni in Bear Market (<-20%) & Reattività
                    dd_full_s = ((c_s - c_s.cummax()) / c_s.cummax()) * 100.0
                    pct_gg_bear20 = float((dd_full_s < -20.0).mean() * 100.0)

                    ret_1d = c_s.pct_change().dropna()
                    n_ext = min(100, max(10, len(ret_1d) // 15))
                    idx_w = set(ret_1d.nsmallest(n_ext).index)
                    idx_b = set(ret_1d.nlargest(n_ext).index)
                    dts_r = list(ret_1d.index)
                    rimb_10 = sum(1 for pw, dw in enumerate(dts_r) if dw in idx_w and any(df_i in idx_b for df_i in dts_r[pw + 1 : min(len(dts_r), pw + 11)]))
                    prob_reatt = (rimb_10 / len(idx_w) * 100.0) if idx_w else 0.0

                    # Calcolo Voto Pagella (0-100)
                    voto_pagella = 0
                    voto_pagella += 30 if tutti_poc_inviolati else 10
                    voto_pagella += 30 if pct_pos_5y >= 98.0 else (20 if pct_pos_5y >= 90.0 else 5)
                    voto_pagella += 25 if pct_gg_bear20 <= 20.0 else (15 if pct_gg_bear20 <= 35.0 else 5)
                    voto_pagella += 15 if prob_reatt >= 50.0 else (8 if prob_reatt >= 35.0 else 0)

                    if voto_pagella >= 80:
                        profilo_razza = "🏆 VERA DA COMA (Buy-the-Dip)"
                    elif voto_pagella >= 60:
                        profilo_razza = "🟢 BUON COMPOUNDER"
                    else:
                        profilo_razza = "🟡 LENTA (Accumulo Spalmato)"

                    if z_now <= -1.2 or rsi_now <= 40.0:
                        stato_eccesso = "💤 IN COMA / SCARICO (Opportunità)"
                    elif z_now >= 1.8 or rsi_now >= 72.0:
                        stato_eccesso = "🔥 ECCESSO EUFORICO (Attendi ritraccio)"
                    else:
                        stato_eccesso = "🟢 EQUILIBRIO / TREND ORDINATO"

                    promossa = (len(vp_mom_list) >= 2) and tutti_poc_inviolati and (pct_pos_5y >= float(coma_min_wr5y))

                    risultati_coma.append({
                        "Ticker": tk,
                        "Descrizione": _ottieni_descrizione_ticker(tk),
                        "Esito Filtri": "✅ PROMOSSA" if promossa else "❌ SCARTATA",
                        "_promossa": promossa,
                        "Pagella (0-100)": int(voto_pagella),
                        "Razza Titolo": profilo_razza,
                        "Giorni in Bear (<-20%)": f"{pct_gg_bear20:.1f}%",
                        "Reattività 10g": f"{prob_reatt:.0f}%",
                        "Anni Storico": anni_storico,
                        "Prezzo": round(p_now, 2),
                        "VP Momentum (# / Stato)": f"{len(vp_mom_list)} VP ({'🟢 Mai Violati' if tutti_poc_inviolati else '🔴 Perforati'})",
                        "Margine POC Più Vicino %": round(dist_min_poc, 2),
                        "Roll 5Y Positivi %": round(pct_pos_5y, 1),
                        "Min Roll 5Y (CAGR %)": round(min_roll_5y, 2),
                        "Mediana Roll 5Y %": round(med_roll_5y, 2),
                        "Regime Eccesso": stato_eccesso,
                        "Z-Score (50)": round(z_now, 2),
                        "RSI (14)": round(rsi_now, 1),
                        "Dist. SMA200 %": round(dist_sma200, 1),
                        "DD ATH %": round(dd_ath, 2)
                    })
                except Exception:
                    continue

        barra_cm.empty()
        st.session_state["coma_df_cache"] = pd.DataFrame(risultati_coma) if risultati_coma else pd.DataFrame()
        st.session_state["coma_scan_lbl"] = f"{coma_macro} — {coma_borsa}"
    # ==========================================================================
    # MODULO: AZIENDE DA COMA — TABELLA & STUDIO GRAFICO ECCESSI (PARTE 3/3)
    # ==========================================================================

    if "coma_df_cache" in st.session_state:
        df_cm_all = st.session_state["coma_df_cache"].copy()
        if df_cm_all.empty:
            st.warning("⚠️ Nessun titolo nel paniere possiede lo storico minimo richiesto.")
        else:
            if "Pagella (0-100)" not in df_cm_all.columns:
                del st.session_state["coma_df_cache"]
                st.info("🔄 Aggiornamento struttura Pagella: clicca di nuovo su **Avvia Screener 'Aziende da Coma'**.")
                st.stop()

            df_cm_view = df_cm_all[df_cm_all["_promossa"]].copy() if coma_solo_promosse else df_cm_all.copy()
            df_cm_view = df_cm_view.sort_values(by=["_promossa", "Pagella (0-100)", "Z-Score (50)"], ascending=[False, False, True]).reset_index(drop=True)

            n_prom = int(df_cm_all["_promossa"].sum())
            st.success(f"📊 **{st.session_state.get('coma_scan_lbl', '')}:** Su **{len(df_cm_all)}** titoli con ≥{coma_min_anni} anni di storico, **{n_prom}** soddisfano tutti i criteri!")

            if not df_cm_view.empty:
                st.caption("💡 Clicca su una riga per aprire lo **Studio degli Eccessi, i Volume Profile, la Curva Rolling 5Y e le Barre Rosse in Bear Market (<-20%)**.")
                ev_cm = st.dataframe(
                    df_cm_view.drop(columns=["_promossa"]),
                    use_container_width=True,
                    hide_index=True,
                    on_select="rerun",
                    selection_mode="single-row",
                    key="coma_tabella_interattiva"
                )

                sel_cm = ev_cm.get("selection", {}).get("rows", []) if isinstance(ev_cm, dict) else getattr(ev_cm.selection, "rows", [])
                idx_cm_sel = sel_cm[0] if (len(sel_cm) > 0 and sel_cm[0] < len(df_cm_view)) else 0
                riga_cm = df_cm_view.iloc[idx_cm_sel]
                tk_cm_foc = str(riga_cm["Ticker"])

                st.markdown("---")
                hc_cm1, hc_cm2, hc_cm3 = st.columns([2.1, 1.0, 1.1])
                with hc_cm1:
                    st.markdown(f"#### 🔍 Radiografia Storica & Pagella ({riga_cm['Pagella (0-100)']}/100): **{tk_cm_foc}** — *{riga_cm['Descrizione']}*")
                with hc_cm2:
                    st.markdown("<div style='padding-top: 8px;'></div>", unsafe_allow_html=True)
                    scala_log_cm = st.checkbox("📐 Scala Logaritmica", value=False, key=f"chk_log_cm_{tk_cm_foc}")
                with hc_cm3:
                    def _go_tv_cm(s_tk=tk_cm_foc):
                        st.session_state["tv_test_tk"] = s_tk
                        st.session_state["menu_navigazione_moduli"] = "🧪 TradingView Pro"
                        st.session_state["jump_to_modulo"] = "🧪 TradingView Pro"
                    st.button(f"🧪 Apri {tk_cm_foc} su TradingView Pro", type="primary", use_container_width=True, on_click=_go_tv_cm, key=f"btn_cm_tv_{tk_cm_foc}")

                df_foc_cm = yf.download(tickers=tk_cm_foc, period="max", interval="1d", auto_adjust=False, multi_level_index=False, progress=False)
                if df_foc_cm is not None and len(df_foc_cm) > 1260:
                    df_foc_cm.columns = [str(c).strip() for c in df_foc_cm.columns]
                    df_foc_cm = df_foc_cm.dropna(subset=["Close", "High", "Low", "Volume"]).copy()
                    c_fc = df_foc_cm["Close"].astype(float)
                    c_fc = c_fc[c_fc > 0]
                    df_foc_cm = df_foc_cm.loc[c_fc.index]

                    vp_mom_foc, _ = _analizza_vp_momentum_inviolati(df_foc_cm)
                    tot_giorni_graf = max(1, (c_fc.index.max() - c_fc.index.min()).days)

                    roll_5y_f = ((((c_fc / c_fc.shift(1260)) ** (1.0 / 5.0)) - 1.0) * 100.0).reindex(c_fc.index)
                    ma50_f = c_fc.rolling(50).mean()
                    sd50_f = c_fc.rolling(50).std().replace(0, 1e-6)
                    z_fc = ((c_fc - ma50_f) / sd50_f).reindex(c_fc.index)

                    fig_cm = grp.Figure()
                    fig_cm.add_trace(grp.Scatter(
                        x=c_fc.index, y=c_fc, mode="lines",
                        name=f"Prezzo {tk_cm_foc}", line=dict(color="#38bdf8", width=1.8),
                        yaxis="y"
                    ))

                    for k_vp, item_vp in enumerate(vp_mom_foc):
                        d_ancora = item_vp["data_start"]
                        poc_lvl = item_vp["poc"]
                        col_poc = "#22c55e" if item_vp["inviolato"] else "#ef4444"

                        fig_cm.add_shape(
                            type="line", x0=d_ancora, x1=c_fc.index.max(),
                            y0=poc_lvl, y1=poc_lvl,
                            line=dict(color=col_poc, width=1.8, dash="solid" if item_vp["inviolato"] else "dot"),
                            xref="x", yref="y"
                        )
                        fig_cm.add_annotation(
                            x=c_fc.index.max(), y=poc_lvl,
                            text=f"POC #{k_vp+1} ({d_ancora.strftime('%Y')}): {poc_lvl:.2f} {'✅' if item_vp['inviolato'] else '❌'}",
                            showarrow=False, xanchor="right", yshift=9,
                            font=dict(color=col_poc, size=9, weight="bold"),
                            bgcolor="rgba(15,23,42,0.85)", xref="x", yref="y"
                        )

                        v_bins = item_vp["vols"]
                        p_bins = item_vp["prices"]
                        if v_bins and max(v_bins) > 0:
                            m_v = max(v_bins)
                            step_b = max(1, len(v_bins) // 35)
                            for b_i in range(0, len(v_bins), step_b):
                                idx_end_b = min(b_i + step_b, len(v_bins) - 1)
                                w_days = int(max(1, (float(v_bins[b_i]) / m_v) * (tot_giorni_graf * 0.08)))
                                in_va = item_vp["val"] <= p_bins[b_i] <= item_vp["vah"]
                                fig_cm.add_shape(
                                    type="rect",
                                    x0=d_ancora, x1=d_ancora + pd.Timedelta(days=w_days),
                                    y0=float(p_bins[b_i]), y1=float(p_bins[idx_end_b]),
                                    fillcolor="rgba(56, 189, 248, 0.25)" if in_va else "rgba(148, 163, 184, 0.10)",
                                    line=dict(width=0), xref="x", yref="y"
                                )

                    fig_cm.add_trace(grp.Scatter(
                        x=roll_5y_f.index, y=roll_5y_f, mode="lines",
                        name="Rolling 5Y (%)", line=dict(color="#22c55e", width=1.8),
                        fill="tozeroy", fillcolor="rgba(34,197,94,0.14)",
                        yaxis="y2"
                    ))
                    fig_cm.add_shape(
                        type="line", x0=c_fc.index.min(), x1=c_fc.index.max(),
                        y0=0.0, y1=0.0, line=dict(color="#ef4444", width=1.2, dash="dash"),
                        xref="x", yref="y2"
                    )

                    fig_cm.add_trace(grp.Scatter(
                        x=z_fc.index, y=z_fc, mode="lines",
                        name="Z-Score (50g)", line=dict(color="#a855f7", width=1.8),
                        yaxis="y3"
                    ))
                    for z_lvl, z_col, z_dash in [(2.0, "#ef4444", "dash"), (0.0, "rgba(255,255,255,0.3)", "solid"), (-1.5, "#22c55e", "dash")]:
                        fig_cm.add_shape(
                            type="line", x0=c_fc.index.min(), x1=c_fc.index.max(),
                            y0=z_lvl, y1=z_lvl, line=dict(color=z_col, width=1.2, dash=z_dash),
                            xref="x", yref="y3"
                        )

                    spike_cfg = dict(
                        showspikes=True, spikemode="across+toaxis", spikesnap="cursor",
                        spikedash="dash", spikecolor="rgba(148, 163, 184, 0.90)", spikethickness=1
                    )

                    fig_cm.update_layout(
                        template="plotly_dark",
                        height=780,
                        margin=dict(l=20, r=20, t=25, b=25),
                        dragmode="pan",
                        hovermode="x unified",
                        spikedistance=-1,
                        hoverdistance=-1,
                        showlegend=False,
                        xaxis=dict(fixedrange=False, **spike_cfg),
                        yaxis=dict(domain=[0.56, 1.0], title="Prezzo", type="log" if scala_log_cm else "linear", fixedrange=False, **spike_cfg),
                        yaxis2=dict(domain=[0.28, 0.52], title="Roll 5Y (%)", fixedrange=False, **spike_cfg),
                        yaxis3=dict(domain=[0.0, 0.24], title="Z-Score (50)", fixedrange=False, **spike_cfg),
                    )

                    st.plotly_chart(fig_cm, use_container_width=True, key=f"chart_coma_{tk_cm_foc}_{scala_log_cm}", config={"scrollZoom": True})

                    # Grafico Barre Rosse Annuali (Giorni nell'anno passati in Bear Market < -20%)
                    dd_fc_all = ((c_fc - c_fc.cummax()) / c_fc.cummax()) * 100.0
                    df_bear_yr = pd.DataFrame({"Anno": dd_fc_all.index.year, "In_Bear20": (dd_fc_all < -20.0).astype(int)})
                    bear_by_yr = df_bear_yr.groupby("Anno")["In_Bear20"].sum().reset_index()

                    st.markdown("##### 🟥 Barre Rosse Annuali: Giorni passati in Bear Market (<-20%) — Meno rosso = Comprata su ogni dip")
                    fig_bear_bars = grp.Figure(data=[grp.Bar(
                        x=bear_by_yr["Anno"].astype(str),
                        y=bear_by_yr["In_Bear20"],
                        marker_color=["#ef4444" if g > 0 else "#22c55e" for g in bear_by_yr["In_Bear20"]],
                        text=bear_by_yr["In_Bear20"],
                        textposition="outside"
                    )])
                    fig_bear_bars.update_layout(
                        template="plotly_dark",
                        height=280,
                        margin=dict(l=20, r=20, t=20, b=20),
                        yaxis_title="Giorni/Anno con DD < -20%",
                        xaxis_title="Anno Solare",
                        showlegend=False
                    )
                    st.plotly_chart(fig_bear_bars, use_container_width=True, key=f"bear_bars_{tk_cm_foc}")

                    if vp_mom_foc:
                        st.markdown("##### 📊 Dettaglio Volume Profile Ancorati ai Cambi di Momentum")
                        righe_vp_det = []
                        for idx_v, it in enumerate(vp_mom_foc):
                            righe_vp_det.append({
                                "VP #": f"VP #{idx_v + 1}",
                                "Data Cambio Momentum": it["data_start"].strftime("%Y-%m-%d"),
                                "Livello POC": round(it["poc"], 2),
                                "VAL / VAH": f"{it['val']:.2f} – {it['vah']:.2f}",
                                "Distanza Prezzo Attuale %": f"{((float(c_fc.iloc[-1]) - it['poc']) / it['poc']) * 100.0:+.1f}%",
                                "Integrità Storica POC": "✅ MAI VIOLATO DAL PREZZO" if it["inviolato"] else "❌ PERFORATO IN SEGUITO"
                            })
                        st.dataframe(pd.DataFrame(righe_vp_det), use_container_width=True, hide_index=True)
            else:
                st.info("Nessun titolo supera tutti i filtri contemporaneamente in questo paniere. Prova a deselezionare **✅ Mostra solo Aziende Promosse** per vedere i titoli più vicini ai criteri.")

# ==============================================================================
# MODULO: CHECKLIST SWING TRADING PRO — BLOCCO 2 (GUIDA & CONTROLLI UI)
# ==============================================================================
if scelta_modulo == "🎯 Checklist Swing Trading Pro":

    st.subheader("🎯 Checklist Operativa Swing Trading (2–8 Settimane) & Piano d'Azione")

    with st.expander("📖 Guida Dettagliata: Cosa Analizza Questo Studio & Come Usarlo", expanded=False):
        st.markdown("""
        ### 🎯 Cosa fa questo studio e a cosa serve?
        Trasforma la **Checklist Swing Trading a 4 Fasi** in un motore automatico che filtra i titoli sani e reattivi ed evita le trappole tipiche del trading di medio periodo (2–8 settimane):

        1. **🛡️ Fase 1 — Filtro Fondamentali (5 Minuti) & Anti-Gap Earnings:** Verifica crescita di **Fatturato e Utili**, **Free Cash Flow positivo**, **Debito Netto / EBITDA ≤ 3x** e blocca l'ingresso se la trimestrale dista meno di **15 giorni**.
        2. **🌍 Fase 2 — Contesto & Reattività Storica:** Controlla che l'indice **S&P 500** non sia in crollo, misura l'**Esponente di Hurst (126g)** e calcola la variazione media a 15 sedute dopo gli eccessi ribassisti (`RSI < 30`).
        3. **⚡ Fase 3 — Trigger Tecnico & Volumi (Il Grilletto):** Non compra mai mentre il prezzo cade. Verifica il recupero del **POC Recente (90g)**, i volumi relativi (**RVOL**) e la rottura del massimo a 10 giorni con candela impulsiva (**Marubozu / Engulfing**).
        4. **⚖️ Fase 4 — Gestione Rischio & Position Sizing:** Calcola **Stop Loss**, **Take Profit** e **numero esatto di azioni** direttamente sul **Prezzo di Ingresso reale** (attuale se il trigger è attivo, oppure livello di breakout).
        """)

    sw_c1, sw_c2, sw_c3 = st.columns(3)
    with sw_c1:
        sw_macro = st.selectbox("1️⃣ Macro Mercato:", list(GERARCHIA_MERCATI.keys()), key="sw_macro_sel")
    with sw_c2:
        sw_borse = list(GERARCHIA_MERCATI[sw_macro].keys())
        sw_borsa = st.selectbox("2️⃣ Borsa / Indice:", sw_borse, key=f"sw_borsa_{sw_macro}")
    with sw_c3:
        sw_caps = GERARCHIA_MERCATI[sw_macro][sw_borsa]
        sw_cap = st.selectbox("3️⃣ Capitalizzazione:", sw_caps, key=f"sw_cap_{sw_macro}_{sw_borsa}")

    sw_tickers_str, sw_fonte = scarica_paniere_universale(sw_macro, sw_borsa, sw_cap)
    st.caption(f"📌 **{sw_macro} — {sw_borsa} ({sw_cap})** | {sw_fonte}")

    p_sw1, p_sw2, p_sw3, p_sw4 = st.columns([1.2, 1.0, 1.0, 1.0])
    with p_sw1:
        sw_custom_tk = st.text_input(
            "Ticker specifico (vuoto = tutto il paniere):",
            value="",
            placeholder="Es: FFIV, NVDA, AAPL, ENEL.MI",
            key="sw_chk_tk"
        ).strip().upper()
    with p_sw2:
        sw_capitale = st.number_input("Capitale Conto (€/$):", min_value=500, value=10000, step=500, key="sw_chk_cap")
    with p_sw3:
        sw_rischio_pct = st.slider("Rischio Max Trade (%):", min_value=0.5, max_value=3.0, value=1.0, step=0.25, key="sw_chk_risk")
    with p_sw4:
        sw_rr_target = st.selectbox("Rapporto R:R Minimo:", [2.0, 2.5, 3.0], index=0, key="sw_chk_rr")

    f_sw1, f_sw2 = st.columns([1.2, 1.8])
    with f_sw1:
        sw_max_scan = st.slider("Max Titoli da Scansionare:", min_value=10, max_value=150, value=40, step=10, key="sw_max_scan_sl")
    with f_sw2:
        st.markdown("<div style='padding-top: 28px;'></div>", unsafe_allow_html=True)
        sw_solo_verdi = st.checkbox("🟢 Mostra solo titoli con Semaforo Verde (Score ≥ 70)", value=False, key="sw_chk_solo_verdi")
    # ==========================================================================
    # MODULO: CHECKLIST SWING TRADING PRO — BLOCCO 3A (FONDAMENTALI 5 MIN)
    # ==========================================================================
    @st.cache_data(ttl=14400, show_spinner=False)
    def _info_fondamentali_swing(tk_sym):
        default_res = {
            "gg_earn": 999, "earn_lbl": "⚪ N/A (Non Azione)", "fond_ok": True,
            "score_fond": 15, "eps_str": "N/D", "pe_str": "N/D",
            "rev_growth_str": "N/D", "earn_growth_str": "N/D",
            "fcf_str": "N/D", "fcf_positivo": True,
            "debito_ebitda_str": "N/D", "debito_ok": True,
            "margine_op_str": "N/D", "sintesi_fond": "Asset non azionario (ETF / Crypto / Future)."
        }
        if any(x in tk_sym for x in ["-USD", "=F", "=X", "^"]):
            return default_res

        res = default_res.copy()
        res["earn_lbl"] = "⚪ N/D"
        punti_f = 0

        try:
            tk_obj = yf.Ticker(tk_sym)

            # 1. Calendario Trimestrali (Anti-Gap)
            ed = tk_obj.get_earnings_dates(limit=6)
            if ed is not None and not ed.empty:
                ed_i = pd.to_datetime(ed.index).tz_localize(None)
                oggi_sw = pd.Timestamp.now().tz_localize(None)
                fut = ed_i[ed_i >= oggi_sw]
                if len(fut) > 0:
                    gg = int((fut.min() - oggi_sw).days)
                    res["gg_earn"] = gg
                    res["earn_lbl"] = (
                        f"🚨 TRA {gg}g ({fut.min().strftime('%d/%m')})"
                        if gg <= 15
                        else f"✅ Tra {gg}g ({fut.min().strftime('%d/%m')})"
                    )

            # 2. Dati di Bilancio & Multipli
            info = tk_obj.info if isinstance(tk_obj.info, dict) else {}

            eps_v = info.get("trailingEps")
            if eps_v is not None:
                res["eps_str"] = f"{float(eps_v):.2f}"
                if float(eps_v) > 0:
                    punti_f += 4

            pe_v = info.get("trailingPE")
            if pe_v is not None and float(pe_v) > 0:
                res["pe_str"] = f"{float(pe_v):.1f}x"

            rev_g = info.get("revenueGrowth")
            if rev_g is not None:
                rg_pct = float(rev_g) * 100.0
                res["rev_growth_str"] = f"{rg_pct:+.1f}%"
                if rg_pct > 0:
                    punti_f += 4

            earn_g = info.get("earningsGrowth")
            if earn_g is not None:
                eg_pct = float(earn_g) * 100.0
                res["earn_growth_str"] = f"{eg_pct:+.1f}%"
                if eg_pct > 0:
                    punti_f += 3

            op_m = info.get("operatingMargins")
            if op_m is not None:
                res["margine_op_str"] = f"{float(op_m) * 100.0:.1f}%"

            # 3. Free Cash Flow & Rapporto Debito Netto / EBITDA
            fcf_v = info.get("freeCashflow")
            mcap_v = info.get("marketCap")
            if fcf_v is not None:
                fcf_num = float(fcf_v)
                res["fcf_positivo"] = fcf_num > 0
                fcf_mln = fcf_num / 1e6
                fcf_yield = (fcf_num / float(mcap_v) * 100.0) if (mcap_v and float(mcap_v) > 0) else 0.0
                res["fcf_str"] = (
                    f"{fcf_mln:,.0f}M (Yield {fcf_yield:.1f}%)"
                    if abs(fcf_mln) < 1000
                    else f"{fcf_num/1e9:.2f}B (Yield {fcf_yield:.1f}%)"
                )
                if fcf_num > 0:
                    punti_f += 5

            tot_debt = float(info.get("totalDebt") or 0.0)
            tot_cash = float(info.get("totalCash") or 0.0)
            ebitda = float(info.get("ebitda") or 0.0)
            if ebitda > 0:
                net_debt_ebitda = (tot_debt - tot_cash) / ebitda
                res["debito_ebitda_str"] = f"{net_debt_ebitda:.2f}x"
                res["debito_ok"] = net_debt_ebitda <= 3.0
                if net_debt_ebitda <= 3.0:
                    punti_f += 4
            elif tot_debt == 0:
                res["debito_ebitda_str"] = "0.00x (Zero Debiti)"
                res["debito_ok"] = True
                punti_f += 4

            res["score_fond"] = min(20, punti_f)
            res["fond_ok"] = (res["score_fond"] >= 11) and res["fcf_positivo"] and res["debito_ok"]

            if res["fond_ok"]:
                res["sintesi_fond"] = "✅ Azienda sana e profittevole: cassa positiva e debito sotto controllo."
            else:
                res["sintesi_fond"] = "⚠️ Attenzione ai fondamentali: crescita debole, cassa negativa o debito elevato."

        except Exception:
            pass

        return res
    # ==========================================================================
    # MODULO: CHECKLIST SWING TRADING PRO — BLOCCO 3B (MOTORE ANALISI SINGOLA)
    # ==========================================================================
    def _analizza_swing_singolo(tk, df_raw, spx_bull, capitale, rischio_pct, rr_target):
        df_t = df_raw.dropna(subset=["Open", "High", "Low", "Close"]).copy()
        if len(df_t) < 120:
            return None

        c_s = df_t["Close"].astype(float)
        h_s = df_t["High"].astype(float)
        l_s = df_t["Low"].astype(float)
        o_s = df_t["Open"].astype(float)
        v_s = df_t["Volume"].astype(float) if "Volume" in df_t.columns else pd.Series(0.0, index=df_t.index)

        dec = 4 if ("=X" in tk or ("-USD" in tk and float(c_s.iloc[-1]) < 10)) else 2
        p_now, p_prev = float(c_s.iloc[-1]), float(c_s.iloc[-2])
        o_now, h_now, l_now, o_prev = float(o_s.iloc[-1]), float(h_s.iloc[-1]), float(l_s.iloc[-1]), float(o_s.iloc[-2])

        # Fase 1: Sicurezza & Fondamentali Completi (5 minuti)
        fond = _info_fondamentali_swing(tk)
        gg_earn = fond["gg_earn"]
        earn_lbl = fond["earn_lbl"]

        vol_med_20 = float(v_s.tail(20).mean())
        rvol = float(v_s.iloc[-1] / vol_med_20) if vol_med_20 > 0 else 1.0
        liq_ok = (vol_med_20 * p_now) >= 3_000_000 or any(x in tk for x in ["-USD", "=F", "=X"])

        # Fase 2: Contesto, Medie, Reattività & Hurst
        sma200_s = c_s.rolling(200).mean()
        ema20_s = c_s.ewm(span=20, adjust=False).mean()
        sma200_now = float(sma200_s.iloc[-1])
        ema20_now = float(ema20_s.iloc[-1])
        dist_sma200 = ((p_now - sma200_now) / sma200_now) * 100.0 if sma200_now > 0 else 0.0

        ath_val = float(h_s.max())
        dd_ath = ((p_now - ath_val) / ath_val) * 100.0 if ath_val > 0 else 0.0

        dc = c_s.diff()
        rsi_s = 100.0 - (
            100.0 / (1.0 + dc.where(dc > 0, 0).rolling(14).mean() / (-dc.where(dc < 0, 0)).rolling(14).mean().replace(0, 1e-5))
        )
        rsi_now = float(rsi_s.iloc[-1])

        ev_os = np.where((rsi_s < 30.0) & (rsi_s.shift(1) >= 30.0))[0]
        rimb_15g = [((float(c_s.iloc[idx + 15]) - float(c_s.iloc[idx])) / float(c_s.iloc[idx])) * 100.0 for idx in ev_os if idx + 15 < len(c_s)]
        reatt_15g = float(np.mean(rimb_15g)) if rimb_15g else 0.0

        lp = np.log(c_s.tail(126).values)
        lgs = range(10, min(35, len(lp) // 2))
        tau = [max(1e-8, float(np.std(lp[lg:] - lp[:-lg]))) for lg in lgs]
        hurst_v = float(np.clip(np.polyfit(np.log(list(lgs)), np.log(tau), 1)[0] * 2.0, 0.05, 0.95)) if len(tau) >= 5 else 0.50

        # Fase 3: Trigger Tecnico & Triple-POC
        poc_st, _, _, _, _ = calc_vp(df_t, div=90)
        d_ath = h_s.idxmax()
        poc_ath, _, _, _, _ = calc_vp(df_t.loc[d_ath:] if len(df_t.loc[d_ath:]) >= 10 else df_t.tail(15), div=70)
        poc_90, _, _, _, _ = calc_vp(df_t.tail(90), div=70)

        res_10g = float(h_s.iloc[-11:-1].max())
        rng_now = max(1e-6, h_now - l_now)
        body_pct = ((p_now - o_now) / rng_now) * 100.0
        is_maru = (p_now > o_now) and (body_pct >= 70.0)
        is_engulf = (p_prev < o_prev) and (p_now > o_now) and (o_now <= p_prev * 1.003) and (p_now >= o_prev)
        candela_ok = is_maru or is_engulf
        nome_candela = (
            f"🔥 Marubozu ({body_pct:.0f}%)"
            if is_maru
            else ("🕯️ Bullish Engulfing" if is_engulf else f"Candela Std ({max(0.0, body_pct):.0f}%)")
        )

        sopra_poc90 = (poc_90 is not None) and (p_now >= poc_90)
        trigger_ok = (p_now > res_10g) and candela_ok and sopra_poc90

        # Fase 4: Risk Management & Position Sizing (Calibrato su Entry Reale)
        tr = pd.concat([h_s - l_s, (h_s - c_s.shift(1)).abs(), (l_s - c_s.shift(1)).abs()], axis=1).max(axis=1)
        atr_14 = float(tr.rolling(14).mean().bfill().iloc[-1])

        entry_rif = p_now if trigger_ok else res_10g
        swing_low_10g = float(l_s.tail(10).min())
        sl_prezzo = max(entry_rif - (2.0 * atr_14), min(entry_rif - (1.5 * atr_14), swing_low_10g * 0.995))
        rischio_unit = max(0.01, entry_rif - sl_prezzo)
        tp_prezzo = entry_rif + (rischio_unit * float(rr_target))

        rischio_euro = float(capitale) * (float(rischio_pct) / 100.0)
        taglia_pz = rischio_euro / rischio_unit
        controvalore = taglia_pz * entry_rif

        # Score Oggettivo 0-100 (Include Fondamentali 5 min fino a 20 pt)
        score = 0
        score += 15 if gg_earn > 15 else -35
        score += fond["score_fond"] if liq_ok else max(0, fond["score_fond"] - 5)
        score += 15 if spx_bull else 0
        score += 15 if sopra_poc90 else 0
        score += 10 if p_now > ema20_now else 0
        score += 25 if trigger_ok else (10 if (candela_ok or p_now > res_10g) else 0)
        score = max(0, min(100, score))

        if gg_earn <= 15:
            stato_lbl = "🚨 BLOCCO EARNINGS"
        elif score >= 70 and trigger_ok:
            stato_lbl = "🟢 ENTRA ORA (Trigger OK)"
        elif score >= 55:
            stato_lbl = "🟡 WATCHLIST (Attendi Rottura)"
        else:
            stato_lbl = "🔴 NON PRONTO"

        return {
            "Ticker": tk,
            "Descrizione": _ottieni_descrizione_ticker(tk),
            "Verdetto Swing": stato_lbl,
            "Score": int(score),
            "Prezzo": round(p_now, dec),
            "Trigger (Max 10g)": round(res_10g, dec),
            "Stop Loss": round(sl_prezzo, dec),
            "Take Profit": round(tp_prezzo, dec),
            "Taglia (Pz)": round(taglia_pz, 2),
            "Fondamentali": "✅ Sani" if fond["fond_ok"] else "⚠️ Deboli",
            "POC Recente (90g)": round(float(poc_90), dec) if poc_90 else None,
            "POC ATH": round(float(poc_ath), dec) if poc_ath else None,
            "Dist. SMA200 %": round(dist_sma200, 1),
            "DD ATH %": round(dd_ath, 1),
            "RSI (14)": round(rsi_now, 1),
            "RVOL": f"{rvol:.2f}x",
            "Earnings": earn_lbl,
            "_dettagli": {
                "dec": dec, "gg_earn": gg_earn, "earn_lbl": earn_lbl,
                "fond": fond, "spx_bull": spx_bull,
                "sma200": sma200_now, "ema20": ema20_now, "dist_sma200": dist_sma200,
                "ath_val": ath_val, "dd_ath": dd_ath, "rsi_now": rsi_now,
                "reatt_15g": reatt_15g, "hurst_v": hurst_v, "poc_st": poc_st,
                "poc_ath": poc_ath, "poc_90": poc_90, "res_10g": res_10g,
                "entry_rif": entry_rif, "candela_ok": candela_ok, "nome_candela": nome_candela,
                "sopra_poc90": sopra_poc90, "trigger_ok": trigger_ok,
                "atr_14": atr_14, "sl_prezzo": sl_prezzo, "tp_prezzo": tp_prezzo,
                "rischio_euro": rischio_euro, "taglia_pz": taglia_pz,
                "controvalore": controvalore, "rvol": rvol, "vol_med_20": vol_med_20,
                "capitale": float(capitale), "rischio_pct": float(rischio_pct),
                "rr_target": float(rr_target)
            }
        }
    # ==========================================================================
    # MODULO: CHECKLIST SWING TRADING PRO — BLOCCO 3C (ESECUZIONE SCANNER BATCH)
    # ==========================================================================
    btn_lbl_sw = f"🎯 Analizza {sw_custom_tk} (Checklist Swing)" if sw_custom_tk else f"🎯 Scansiona Paniere Swing ({sw_borsa})"
    if st.button(btn_lbl_sw, type="primary", use_container_width=True, key="btn_run_sw_chk"):
        if sw_custom_tk:
            lista_sw = [t.strip().upper() for t in sw_custom_tk.split(",") if t.strip()]
        else:
            lista_sw = [t.strip().upper() for t in sw_tickers_str.split(",") if t.strip()][:sw_max_scan]

        if not lista_sw:
            st.error("❌ Nessun ticker valido da analizzare.")
            st.stop()

        risultati_sw = []
        with st.spinner(f"Esecuzione Checklist Swing 4 Fasi su {len(lista_sw)} titoli..."):
            df_spy_sw = yf.download(tickers="^GSPC", period="1y", interval="1d", auto_adjust=True, multi_level_index=False, progress=False)
            spx_bull = True
            if df_spy_sw is not None and len(df_spy_sw) >= 200:
                df_spy_sw.columns = [str(c).strip() for c in df_spy_sw.columns]
                c_spy = df_spy_sw["Close"].astype(float).dropna()
                spx_bull = float(c_spy.iloc[-1]) >= float(c_spy.rolling(200).mean().iloc[-1])

            barra_sw = st.progress(0.0)
            for i in range(0, len(lista_sw), 25):
                blocco = lista_sw[i:i + 25]
                barra_sw.progress(min(1.0, (i + len(blocco)) / len(lista_sw)))
                try:
                    raw_sw = yf.download(
                        tickers=blocco,
                        period="3y",
                        interval="1d",
                        group_by="ticker",
                        auto_adjust=False,
                        threads=False,
                        progress=False
                    )
                except Exception:
                    continue

                for tk_item in blocco:
                    try:
                        df_item = raw_sw[tk_item] if isinstance(raw_sw.columns, pd.MultiIndex) else raw_sw
                        res_item = _analizza_swing_singolo(tk_item, df_item, spx_bull, sw_capitale, sw_rischio_pct, sw_rr_target)
                        if res_item is not None:
                            risultati_sw.append(res_item)
                    except Exception:
                        continue
            barra_sw.empty()

        if risultati_sw:
            st.session_state["sw_chk_cache_df"] = pd.DataFrame(risultati_sw).sort_values(by="Score", ascending=False).reset_index(drop=True)
            st.session_state["sw_chk_cache_lbl"] = sw_custom_tk if sw_custom_tk else f"{sw_macro} — {sw_borsa}"
        else:
            st.warning("⚠️ Nessun titolo elaborato con storico sufficiente.")
    # ==========================================================================
    # MODULO: CHECKLIST SWING TRADING PRO — BLOCCO 4A-1 (TABELLA & TESTI)
    # ==========================================================================
    if "sw_chk_cache_df" in st.session_state and not st.session_state["sw_chk_cache_df"].empty:
        df_sw_all = st.session_state["sw_chk_cache_df"].copy()
        df_sw_view = df_sw_all[df_sw_all["Score"] >= 70].reset_index(drop=True) if sw_solo_verdi else df_sw_all

        st.success(f"✅ Analizzati **{len(df_sw_all)} titoli** ({st.session_state.get('sw_chk_cache_lbl', '')}). Clicca su una riga della tabella per leggere il **Piano Operativo Completo** su cosa fare.")

        cols_sw_show = [c for c in df_sw_view.columns if c != "_dettagli"]
        ev_sw_tab = st.dataframe(
            df_sw_view[cols_sw_show],
            use_container_width=True,
            hide_index=True,
            on_select="rerun",
            selection_mode="single-row",
            key="tabella_swing_interattiva"
        )

        if not df_sw_view.empty:
            sel_sw = ev_sw_tab.get("selection", {}).get("rows", []) if isinstance(ev_sw_tab, dict) else getattr(ev_sw_tab.selection, "rows", [])
            idx_sw_sel = sel_sw[0] if (len(sel_sw) > 0 and sel_sw[0] < len(df_sw_view)) else 0
            riga_sw = df_sw_view.iloc[idx_sw_sel]
            det = riga_sw["_dettagli"]
            fond = det["fond"]
            tk_foc = str(riga_sw["Ticker"])
            desc_foc = str(riga_sw["Descrizione"])
            dec = det["dec"]
            p_now = float(riga_sw["Prezzo"])
            entry_op = float(det["entry_rif"])

            st.markdown("---")

            trend_sma_txt = "sopra" if p_now >= det["sma200"] else "sotto"
            poc90_html = (
                f"sopra il <b>POC Recente (${det['poc_90']:.{dec}f})</b> che funge da supporto immediato"
                if det["sopra_poc90"]
                else f"ancora sotto il <b>POC Recente (${det['poc_90']:.{dec}f})</b> che agisce da prima resistenza"
            )

            if det["poc_ath"]:
                if p_now >= det["poc_ath"]:
                    poc_ath_html = f"mentre il <b>POC dall'ATH</b> si trova più in basso a <b>${det['poc_ath']:.{dec}f}</b> (forte supporto strutturale sottostante)."
                else:
                    poc_ath_html = f"mentre il <b>POC dall'ATH</b> si trova più in alto a <b>${det['poc_ath']:.{dec}f}</b> (resistenza strutturale superiore)."
            else:
                poc_ath_html = "."

            if det["reatt_15g"] > 0:
                reatt_html = f"ha reagito con un rimbalzo medio del <b>{det['reatt_15g']:+.1f}%</b> nelle 15 sedute successive"
            else:
                reatt_html = f"ha registrato una variazione media del <b>{det['reatt_15g']:+.1f}%</b> nelle 15 sedute successive (titolo che tende a consolidare con calma prima di ripartire)"

            if det["gg_earn"] <= 15:
                azione_html = f"🛑 <b>COSA FARE ORA — NON ENTRARE:</b> Mancano solo <b>{det['gg_earn']} giorni</b> alla pubblicazione degli utili ({det['earn_lbl']}). Aspetta che esca la trimestrale per evitare un gap improvviso contro posizione."
            elif det["trigger_ok"] and riga_sw["Score"] >= 70:
                azione_html = f"🟢 <b>COSA FARE ORA — ENTRA A MERCATO (LONG):</b> Il titolo ha già rotto la resistenza a <b>${det['res_10g']:.{dec}f}</b> con <b>{det['nome_candela']}</b> sopra il POC Recente. Puoi acquistare <b>{det['taglia_pz']:.2f} azioni</b> intorno a <b>${p_now:.{dec}f}</b>."
            else:
                azione_html = f"🟡 <b>COSA FARE ORA — NON ANTICIPARE, ATTENDI IL GRILLETTO:</b> Non comprare finché il prezzo non chiude una candela giornaliera decisa sopra <b>${det['res_10g']:.{dec}f}</b> (massimo ultimi 10 giorni) accompagnata da una candela impulsiva (<i>Marubozu</i> o <i>Bullish Engulfing</i>) e volumi sopra la media (<code>RVOL &gt; 1.2x</code>)."
            # ==================================================================
            # MODULO: CHECKLIST SWING TRADING PRO — BLOCCO 4A-2 (TASTO TELEGRAM)
            # ==================================================================
            hdr_sw_sx, hdr_sw_dx = st.columns([2.6, 1.0])
            with hdr_sw_sx:
                st.markdown(f"### 📋 Piano Operativo Completo — **{desc_foc} (`{tk_foc}`)** | {riga_sw['Verdetto Swing']} (Score: **{riga_sw['Score']}/100**)")
            with hdr_sw_dx:
                st.markdown("<div style='padding-top: 6px;'></div>", unsafe_allow_html=True)
                if st.button("📲 Invia tutto a Telegram", type="primary", use_container_width=True, key=f"btn_tg_box_{tk_foc}"):
                    tag_pulito = tk_foc.replace(".MI", "").replace("-USD", "")
                    msg_completo_tg = (
                        f"📋 <b>Piano Operativo Completo — {desc_foc} (#{tag_pulito}) | {riga_sw['Verdetto Swing']} (Score: {riga_sw['Score']}/100)</b>\n\n"
                        f"🧭 <b>Diagnosi &amp; Istruzioni Operative per {tk_foc}:</b>\n\n"
                        f"• <b>1. Analisi Fondamentale (5 Min) &amp; Trimestrali:</b> {fond['sintesi_fond']} "
                        f"Crescita Fatturato: <code>{fond['rev_growth_str']}</code> | Crescita Utili: <code>{fond['earn_growth_str']}</code> | "
                        f"Free Cash Flow: <code>{fond['fcf_str']}</code> | Debito Netto/EBITDA: <code>{fond['debito_ebitda_str']}</code> | "
                        f"Margine Op.: <code>{fond['margine_op_str']}</code> | EPS: <code>{fond['eps_str']}</code> (P/E <code>{fond['pe_str']}</code>) | "
                        f"Trimestrale: <b>{det['earn_lbl']}</b>.\n\n"
                        f"• <b>2. Prezzo, Trend &amp; Reattività:</b> <code>{tk_foc}</code> quota <b>${p_now:.{dec}f}</b>, scambiando <b>{trend_sma_txt} la SMA 200</b> (<code>${det['sma200']:.{dec}f}</code>, distanza <code>{det['dist_sma200']:+.1f}%</code>) e in drawdown del <code>{det['dd_ath']:.1f}%</code> rispetto al massimo storico (ATH <code>${det['ath_val']:.{dec}f}</code>). Storicamente, dopo un eccesso ribassista (RSI &lt; 30), il titolo {reatt_html} (Regime Hurst: <code>H = {det['hurst_v']:.2f}</code>).\n\n"
                        f"• <b>3. Nodi Volumetrici (Triple-POC):</b> Attualmente il prezzo si trova {poc90_html}, {poc_ath_html}\n\n"
                        f"• <b>4. Piano Operativo Swing (ATR 14 = ${det['atr_14']:.{dec}f} | Livelli calcolati su Entry ${entry_op:.{dec}f}):</b>\n"
                        f"  — {azione_html}\n"
                        f"  — 🛑 <b>Stop Loss Rigido:</b> Posizionalo a <b>${det['sl_prezzo']:.{dec}f}</b> (sotto i minimi di swing e max 2,0x ATR).\n"
                        f"  — 🏁 <b>Take Profit (R:R 1:{det['rr_target']}):</b> Primo obiettivo a <b>${det['tp_prezzo']:.{dec}f}</b> (valuta di chiudere metà posizione lì e spostare lo stop in pari).\n"
                        f"  — ⚖️ <b>Taglia Esatta (Position Sizing):</b> Con il tuo conto da <b>{det['capitale']:,.0f}</b> e rischio max <b>{det['rischio_pct']}% ({det['rischio_euro']:.0f})</b>, devi comprare esattamente <b>{det['taglia_pz']:.2f} azioni</b> (controvalore <b>{det['controvalore']:,.0f}</b>)."
                    )
                    if invia_messaggio_telegram_sbloccato(T_ID, msg_completo_tg):
                        st.toast(f"Piano operativo completo di {tk_foc} inviato su Telegram!", icon="✅")
                    else:
                        st.error("❌ Invio fallito: verifica che TELEGRAM_TOKEN sia configurato.")
            # ==================================================================
            # MODULO: CHECKLIST SWING TRADING PRO — BLOCCO 4A-3 (BOX & KPI)
            # ==================================================================
            st.markdown(f"""
            <div style='background: rgba(15, 23, 42, 0.85); border: 1px solid rgba(56, 189, 248, 0.35); border-radius: 14px; padding: 20px; line-height: 1.7; color: #e2e8f0; font-size: 14.5px; margin-bottom: 18px;'>
                <p style='margin-top:0; font-size: 16px; color: #38bdf8;'><b>🧭 Diagnosi & Istruzioni Operative per {tk_foc}:</b></p>
                <p>• <b>1. Analisi Fondamentale (5 Min) & Trimestrali:</b> {fond['sintesi_fond']} Crescita Fatturato: <code>{fond['rev_growth_str']}</code> | Crescita Utili: <code>{fond['earn_growth_str']}</code> | Free Cash Flow: <code>{fond['fcf_str']}</code> | Debito Netto/EBITDA: <code>{fond['debito_ebitda_str']}</code> | Margine Op.: <code>{fond['margine_op_str']}</code> | EPS: <code>{fond['eps_str']}</code> (P/E <code>{fond['pe_str']}</code>) | Trimestrale: <b>{det['earn_lbl']}</b>.</p>
                <p>• <b>2. Prezzo, Trend & Reattività:</b> <code>{tk_foc}</code> quota <b>${p_now:.{dec}f}</b>, scambiando <b>{trend_sma_txt} la SMA 200</b> (<code>${det['sma200']:.{dec}f}</code>, distanza <code>{det['dist_sma200']:+.1f}%</code>) e in drawdown del <code>{det['dd_ath']:.1f}%</code> rispetto al massimo storico (ATH <code>${det['ath_val']:.{dec}f}</code>). Storicamente, dopo un eccesso ribassista (RSI &lt; 30), il titolo {reatt_html} (Regime Hurst: <code>H = {det['hurst_v']:.2f}</code>).</p>
                <p>• <b>3. Nodi Volumetrici (Triple-POC):</b> Attualmente il prezzo si trova {poc90_html}, {poc_ath_html}</p>
                <p>• <b>4. Piano Operativo Swing (ATR 14 = ${det['atr_14']:.{dec}f} | Livelli calcolati su Entry ${entry_op:.{dec}f}):</b><br>
                   &nbsp;&nbsp;— {azione_html}<br>
                   &nbsp;&nbsp;— <b>🛑 Stop Loss Rigido:</b> Posizionalo a <b>${det['sl_prezzo']:.{dec}f}</b> (sotto i minimi di swing e max 2,0x ATR).<br>
                   &nbsp;&nbsp;— <b>🏁 Take Profit (R:R 1:{det['rr_target']}):</b> Primo obiettivo a <b>${det['tp_prezzo']:.{dec}f}</b> (valuta di chiudere metà posizione lì e spostare lo stop in pari).<br>
                   &nbsp;&nbsp;— <b>⚖️ Taglia Esatta (Position Sizing):</b> Con il tuo conto da <b>{det['capitale']:,.0f}</b> e rischio max <b>{det['rischio_pct']}% ({det['rischio_euro']:.0f})</b>, devi comprare esattamente <b>{det['taglia_pz']:.2f} azioni</b> (controvalore <b>{det['controvalore']:,.0f}</b>).</p>
            </div>
            """, unsafe_allow_html=True)

            k1, k2, k3, k4 = st.columns(4)
            with k1:
                st.metric("🎯 Entry / Trigger Breakout", f"${entry_op:.{dec}f}", f"Attuale: ${p_now:.{dec}f} | {det['nome_candela']}")
            with k2:
                st.metric("🛑 Stop Loss", f"${det['sl_prezzo']:.{dec}f}", f"-{((entry_op - det['sl_prezzo'])/entry_op)*100:.2f}% (Rischio: {det['rischio_euro']:.0f})")
            with k3:
                st.metric(f"🏁 Take Profit (1:{det['rr_target']})", f"${det['tp_prezzo']:.{dec}f}", f"+{((det['tp_prezzo'] - entry_op)/entry_op)*100:.2f}%")
            with k4:
                st.metric("⚖️ Taglia da Comprare", f"{det['taglia_pz']:.2f} Pz", f"Nozionale: {det['controvalore']:,.0f}")
            # ==================================================================
            # MODULO: CHECKLIST SWING TRADING PRO — BLOCCO 4B (GRAFICO & AZIONI)
            # ==================================================================
            df_p_sw = yf.download(tickers=tk_foc, period="1y", interval="1d", auto_adjust=False, multi_level_index=False, progress=False)
            if df_p_sw is not None and not df_p_sw.empty:
                df_p_sw.columns = [str(c).strip() for c in df_p_sw.columns]
                c_p = df_p_sw["Close"].astype(float)
                fig_sw = grp.Figure()
                fig_sw.add_trace(grp.Candlestick(
                    x=df_p_sw.index, open=df_p_sw["Open"].astype(float), high=df_p_sw["High"].astype(float),
                    low=df_p_sw["Low"].astype(float), close=c_p, name=tk_foc
                ))
                fig_sw.add_trace(grp.Scatter(x=df_p_sw.index, y=c_p.ewm(span=20, adjust=False).mean(), mode="lines", name="EMA 20", line=dict(color="#38bdf8", width=1.5)))
                fig_sw.add_trace(grp.Scatter(x=df_p_sw.index, y=c_p.rolling(200).mean(), mode="lines", name="SMA 200", line=dict(color="#f59e0b", width=1.8)))

                if det["poc_90"]:
                    fig_sw.add_hline(y=det["poc_90"], line_color="#a855f7", line_width=1.8, annotation_text=f"POC 90g: {det['poc_90']:.{dec}f}")
                if det["poc_ath"]:
                    fig_sw.add_hline(y=det["poc_ath"], line_color="#ef4444", line_dash="dash", line_width=1.8, annotation_text=f"POC ATH: {det['poc_ath']:.{dec}f}")

                fig_sw.add_hline(y=det["res_10g"], line_color="#facc15", line_dash="dot", line_width=1.6, annotation_text=f"Trigger: {det['res_10g']:.{dec}f}")
                fig_sw.add_hline(y=det["tp_prezzo"], line_color="#22c55e", line_dash="dash", line_width=2.0, annotation_text=f"TP: {det['tp_prezzo']:.{dec}f}")
                fig_sw.add_hline(y=det["sl_prezzo"], line_color="#f43f5e", line_dash="dash", line_width=2.0, annotation_text=f"SL: {det['sl_prezzo']:.{dec}f}")

                fig_sw.update_layout(template="plotly_dark", height=520, margin=dict(l=20, r=20, t=25, b=20), xaxis_rangeslider_visible=False, dragmode="pan")
                applica_crosshair_tv(fig_sw, hovermode="x", sync_all_x=False)
                st.plotly_chart(fig_sw, use_container_width=True, key=f"chart_sw_chk_{tk_foc}", config={"scrollZoom": True})

            b_sw1, b_sw2 = st.columns(2)
            with b_sw1:
                def _go_tv_sw(s_tk=tk_foc):
                    st.session_state["tv_test_tk"] = s_tk
                    naviga_a("🧪 TradingView Pro")
                st.button(f"🧪 Apri {tk_foc} su TradingView Pro", use_container_width=True, on_click=_go_tv_sw, key=f"sw_btn_tv_{tk_foc}")
            with b_sw2:
                st.button(
                    f"🇮🇹 Precompila Ticket FinecoX ({tk_foc} — {det['taglia_pz']:.2f} Pz)",
                    type="primary",
                    use_container_width=True,
                    key=f"sw_btn_oms_{tk_foc}",
                    on_click=lambda: invia_a_oms_finecox(tk_foc, entry_op, det["sl_prezzo"], det["tp_prezzo"], det["taglia_pz"], "BUY (Long)")
                )
# ==============================================================================
# MODULO: SCANNER GLOBALE INDICI & AMPIEZZA DI MERCATO (RSP / SPY) - PARTE 1/2
# ==============================================================================
if scelta_modulo == "🌍 Scanner Globale Indici & Ampiezza (RSP / SPY)":

    st.subheader("🌍 Scanner Globale Indici Mondiali & Rotazione Liquidità (RSP / SPY)")

    with st.expander("📖 Guida Operativa (Studio Ep. 16): Percentili YTD, Buy-the-Dip & Rotazione RSP/SPY", expanded=False):
        st.markdown("""
        ### 🎯 Cosa fa questo modulo e a cosa serve?
        1. **Tabella Comparativa Indici Mondiali:** Mette a confronto USA, Europa, Asia, Oro e Bitcoin su 4 metriche oggettive:
           * **Percentile YTD:** Indica dove si trova l'anno in corso rispetto alla nuvola storica (`> 90° pct` = eccesso rialzista / candidato al ribilanciamento).
           * **Stagionalità Mese Corrente:** Rendimento medio storico e Win Rate del mese attuale.
           * **Orizzonte Rolling 100% Positivo:** Quanti anni di detenzione sono serviti storicamente affinché il 100% delle finestre mobili chiudesse in profitto.
           * **Rendimento Buy-the-Dip (Anno Corrente):** Misura quanto ha reso comprare l'indice all'apertura del giorno successivo dopo ogni chiusura negativa.
        2. **Indicatore di Ampiezza & Rotazione (`RSP / SPY` Ratio):** Confronta l'**S&P 500 Equal Weighted (`RSP`)** con l'**S&P 500 Market-Cap (`SPY`)** insieme a **Dow Jones** e **Russell 2000**. Quando la linea `RSP / SPY` sale, la liquidità sta ruotando dalle poche mega-cap al resto del mercato.
        """)

    INDICI_GLOBALI_SCAN = {
        "🇺🇸 S&P 500": "^GSPC",
        "🇺🇸 Nasdaq 100": "^NDX",
        "🇺🇸 Dow Jones": "^DJI",
        "🇺🇸 Russell 2000": "^RUT",
        "🇩🇪 DAX 40 (Germania)": "^GDAXI",
        "🇮🇹 FTSE MIB (Italia)": "FTSEMIB.MI",
        "🇪🇺 EURO STOXX 50": "^STOXX50E",
        "🇯🇵 Nikkei 225 (Giappone)": "^N225",
        "🇭🇰 Hang Seng (Hong Kong)": "^HSI",
        "🥇 Oro (Gold Futures)": "GC=F",
        "🪙 Bitcoin (BTC-USD)": "BTC-USD",
    }

    mese_corrente_num = int(pd.Timestamp.now().month)
    nomi_mesi_it = {
        1: "Gennaio", 2: "Febbraio", 3: "Marzo", 4: "Aprile",
        5: "Maggio", 6: "Giugno", 7: "Luglio", 8: "Agosto",
        9: "Settembre", 10: "Ottobre", 11: "Novembre", 12: "Dicembre"
    }
    mese_corrente_lbl = nomi_mesi_it[mese_corrente_num]

    if st.button("🌍 Avvia Scansione Globale Indici & Analisi Rotazione RSP / SPY", type="primary", use_container_width=True, key="btn_run_global_scanner"):
        with st.spinner("Download storico massimo su tutti gli indici mondiali ed elaborazione metriche..."):
            simboli_glob = list(INDICI_GLOBALI_SCAN.values()) + ["RSP", "SPY"]
            raw_gl = yf.download(tickers=list(dict.fromkeys(simboli_glob)), period="max", interval="1d", auto_adjust=True, progress=False)

            if raw_gl is None or raw_gl.empty or not isinstance(raw_gl.columns, pd.MultiIndex):
                st.error("❌ Errore durante il download dei dati globali.")
                st.stop()

            closes_gl = raw_gl["Close"].copy()
            closes_gl.index = pd.to_datetime(closes_gl.index).tz_localize(None)
            anno_curr = int(closes_gl.index.max().year)

            righe_glob = []
            for nome_idx, tk_idx in INDICI_GLOBALI_SCAN.items():
                if tk_idx not in closes_gl.columns:
                    continue
                s_c = closes_gl[tk_idx].astype(float).dropna()
                if len(s_c) < 252:
                    continue

                # 1. Performance YTD & Percentile nella Nuvola Storica
                anni_unici = sorted(list(set(s_c.index.year)))
                mat_ytd = {}
                for yr in anni_unici:
                    sub_y = s_c[s_c.index.year == yr]
                    if len(sub_y) >= 15 and float(sub_y.iloc[0]) > 0:
                        perf_y = ((sub_y.values / float(sub_y.iloc[0])) - 1.0) * 100.0
                        mat_ytd[int(yr)] = pd.Series(perf_y, index=range(1, len(perf_y) + 1))

                df_y_gl = pd.DataFrame(mat_ytd)
                ytd_now = 0.0
                pct_ytd_rank = 50.0
                if anno_curr in df_y_gl.columns:
                    c_curr = df_y_gl[anno_curr].dropna()
                    if not c_curr.empty:
                        g_idx = int(c_curr.index[-1])
                        ytd_now = float(c_curr.iloc[-1])
                        hist_cols = [y for y in df_y_gl.columns if y < anno_curr]
                        if hist_cols and g_idx in df_y_gl.index:
                            valori_storici_giorno = df_y_gl.loc[g_idx, hist_cols].dropna()
                            if len(valori_storici_giorno) >= 5:
                                pct_ytd_rank = float((valori_storici_giorno <= ytd_now).mean() * 100.0)

                if pct_ytd_rank >= 90.0:
                    stato_nuvola = f"🚨 Eccesso Alto ({pct_ytd_rank:.0f}° pct)"
                elif pct_ytd_rank <= 10.0:
                    stato_nuvola = f"⚠️ Eccesso Basso ({pct_ytd_rank:.0f}° pct)"
                elif pct_ytd_rank >= 75.0:
                    stato_nuvola = f"🟢 Fascia Alta ({pct_ytd_rank:.0f}° pct)"
                else:
                    stato_nuvola = f"⚪ Nella Media ({pct_ytd_rank:.0f}° pct)"

                # 2. Stagionalità del Mese Corrente
                m_rets = s_c.resample("ME").last().pct_change().dropna() * 100.0
                m_curr_hist = m_rets[m_rets.index.month == mese_corrente_num]
                stag_mese_avg = float(m_curr_hist.mean()) if not m_curr_hist.empty else 0.0
                stag_mese_wr = float((m_curr_hist > 0).mean() * 100.0) if not m_curr_hist.empty else 0.0

                # 3. Orizzonte Rolling per 100% Positivo
                orizzonte_100_str = "> 20 Anni"
                for yrs_test in [3, 5, 10, 15, 20]:
                    w_days = yrs_test * 252
                    if len(s_c) > w_days + 50:
                        r_w = (s_c / s_c.shift(w_days) - 1.0).dropna()
                        if (r_w > 0).mean() >= 0.995:
                            orizzonte_100_str = f"{yrs_test} Anni (100%)"
                            break

                # 4. Punteggio Buy-the-Dip nell'Anno Corrente (compra giorno dopo chiusura rossa)
                sub_curr_yr = s_c[s_c.index.year == anno_curr]
                btd_ret_yr = 0.0
                if len(sub_curr_yr) >= 10:
                    r_1d_yr = sub_curr_yr.pct_change().fillna(0.0)
                    # Entra quando il giorno prima (shift(1)) ha chiuso negativo
                    segnale_btd = (r_1d_yr.shift(1) < 0).astype(float)
                    eq_btd = (1.0 + (r_1d_yr * segnale_btd)).cumprod()
                    btd_ret_yr = (float(eq_btd.iloc[-1]) - 1.0) * 100.0

                righe_glob.append({
                    "Indice / Asset": nome_idx,
                    "Ticker": tk_idx,
                    "YTD %": round(ytd_now, 2),
                    "Posizione Nuvola Storica": stato_nuvola,
                    f"Media {mese_corrente_lbl}": f"{stag_mese_avg:+.2f}% (WR {stag_mese_wr:.0f}%)",
                    "Orizzonte 100% Positivo": orizzonte_100_str,
                    f"Buy-the-Dip {anno_curr} %": round(btd_ret_yr, 2)
                })

            st.session_state["global_scanner_df"] = pd.DataFrame(righe_glob)
            st.session_state["global_closes_cache"] = closes_gl
    if "global_scanner_df" in st.session_state and not st.session_state["global_scanner_df"].empty:
        df_gl_view = st.session_state["global_scanner_df"].copy()
        closes_gl = st.session_state["global_closes_cache"]

        st.markdown("##### 📊 1. Tabella Comparativa Indici Mondiali")
        st.caption("💡 Clicca su una riga della tabella per aprire il grafico completo dell'indice su **TradingView Pro**.")
        ev_gl = st.dataframe(
            df_gl_view,
            use_container_width=True,
            hide_index=True,
            on_select="rerun",
            selection_mode="single-row",
            key="global_scanner_table"
        )

        sel_gl = ev_gl.get("selection", {}).get("rows", []) if isinstance(ev_gl, dict) else getattr(ev_gl.selection, "rows", [])
        if len(sel_gl) > 0 and sel_gl[0] < len(df_gl_view):
            tk_jump_gl = str(df_gl_view.iloc[sel_gl[0]]["Ticker"])
            st.session_state["tv_test_tk"] = tk_jump_gl
            naviga_a("🧪 TradingView Pro")
            st.rerun()

        st.markdown("---")
        st.markdown("##### 🔄 2. Indicatore di Ampiezza & Rotazione Liquidità: `RSP / SPY` (Equal-Weight vs Market-Cap)")

        if "RSP" in closes_gl.columns and "SPY" in closes_gl.columns:
            df_rot = closes_gl[["RSP", "SPY", "^DJI", "^RUT"]].dropna().tail(504).copy()
            if len(df_rot) > 30:
                ratio_rsp_spy = df_rot["RSP"] / df_rot["SPY"]
                ratio_ema20 = ratio_rsp_spy.ewm(span=20, adjust=False).mean()
                ratio_ema50 = ratio_rsp_spy.ewm(span=50, adjust=False).mean()

                rot_attiva = bool(ratio_rsp_spy.iloc[-1] > ratio_ema20.iloc[-1])
                chg_ratio_1m = ((float(ratio_rsp_spy.iloc[-1]) / float(ratio_rsp_spy.iloc[-22])) - 1.0) * 100.0 if len(ratio_rsp_spy) >= 22 else 0.0

                if rot_attiva and chg_ratio_1m > 0:
                    st.success(
                        f"🟢 **ROTAZIONE SUL RESTO DEL MERCATO ATTIVA (`RSP / SPY` sopra EMA 20 | {chg_ratio_1m:+.2f}% a 1M):** "
                        f"L'S&P 500 Equal Weighted sta sovraperformando le Mega-Cap: il rally ha ampiezza sana."
                    )
                else:
                    st.warning(
                        f"🟡 **CONCENTRAZIONE SULLE MEGA-CAP (`RSP / SPY` sotto EMA 20 | {chg_ratio_1m:+.2f}% a 1M):** "
                        f"Pochi titoli a grande capitalizzazione stanno trainando l'indice rispetto alla media delle 500 aziende."
                    )

                fig_rot = make_subplots(
                    rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.07, row_heights=[0.52, 0.48],
                    subplot_titles=(
                        "1. Rapporto RSP / SPY (Equal-Weight vs Cap-Weighted) + EMA 20 & EMA 50",
                        "2. Confronto Diretto Base 100 (Ultimi 2 Anni): RSP, SPY, Dow Jones e Russell 2000"
                    )
                )

                fig_rot.add_trace(grp.Scatter(x=df_rot.index, y=ratio_rsp_spy, mode="lines", name="Rapporto RSP / SPY", line=dict(color="#38bdf8", width=2.2)), row=1, col=1)
                fig_rot.add_trace(grp.Scatter(x=df_rot.index, y=ratio_ema20, mode="lines", name="EMA 20", line=dict(color="#22c55e", width=1.5, dash="dash")), row=1, col=1)
                fig_rot.add_trace(grp.Scatter(x=df_rot.index, y=ratio_ema50, mode="lines", name="EMA 50", line=dict(color="#f59e0b", width=1.5, dash="dot")), row=1, col=1)

                for col_r, lbl_r, c_hex in [
                    ("RSP", "S&P 500 Equal Weight (RSP)", "#22c55e"),
                    ("SPY", "S&P 500 Cap Weight (SPY)", "#38bdf8"),
                    ("^DJI", "Dow Jones (^DJI)", "#f59e0b"),
                    ("^RUT", "Russell 2000 (^RUT)", "#c084fc"),
                ]:
                    s_norm = (df_rot[col_r] / float(df_rot[col_r].iloc[0])) * 100.0
                    fig_rot.add_trace(grp.Scatter(x=df_rot.index, y=s_norm, mode="lines", name=lbl_r, line=dict(color=c_hex, width=1.8)), row=2, col=1)

                fig_rot.update_layout(
                    template="plotly_dark", height=580, margin=dict(l=20, r=20, t=35, b=20), dragmode="pan",
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
                )
                applica_crosshair_tv(fig_rot, hovermode="x", sync_all_x=True)
                st.plotly_chart(fig_rot, use_container_width=True, key="chart_rsp_spy_rotation", config={"scrollZoom": True})

# ==============================================================================
# MODULO: SWING-TO-SWING VOLUME PROFILE (ANALISI SINGOLA + SCANNER MULTI-PANIERE)
# ==============================================================================
if scelta_modulo == "📊 Swing-to-Swing Volume Profile":

    st.subheader("📊 Swing-to-Swing Volume Profile — Analisi 60 FPS & Scanner POC Vergini")

    with st.expander("📖 Guida Operativa Completa: Come Leggere il Grafico, i Box KPI, il Win Rate & lo Scanner", expanded=False):
        st.markdown("""
        ### 🎯 1. Cosa fa questo studio e come leggere il grafico HTML
        L'algoritmo suddivide il grafico in **singole gambe direzionali** (ogni rialzo dal minimo al massimo e ogni discesa dal massimo al minimo) e calcola il **Volume Profile** dentro ciascuna onda:
        * **Istogrammi Inside-Leg (Verde = Rally / Rosso = Drop):** Mostrano dove sono stati scambiati più contratti durante quella specifica onda.
        * **Segmento POC Solido:** Il livello di prezzo con il massimo volume scambiato (*Point of Control*) all'interno di quella singola gamba.
        * **Linea Tratteggiata verso Destra:** Proietta il POC nel futuro **finché una candela successiva non lo incontra** (`Low <= POC <= High`):
          * **🎯 Pallino sul grafico:** Segna la candela esatta del **primo tocco futuro**.
          * **🧲 Etichetta `POC #X Vergine` sull'asse destro:** Indica un POC che **non è ancora mai stato ritestato** e che funge da magnete di liquidità (supporto se sotto il prezzo, resistenza se sopra).

        ---

        ### 🧠 2. Categorie Volumetriche & Statistica Win Rate (5 Anni)
        * **🟢 `Accumulo Sano (Rally POC < 45%)`:** Durante la salita, i volumi sono rimasti nella **metà bassa** dell'onda. I compratori difendono il livello.
        * **🟠 `PISAC / Profitto (Rally POC > 55%)`:** Durante la salita, i volumi sono rimasti in cima (prese di profitto / distribuzione). Livello più debole.
        * **🟣 `Assorbimento (Drop POC < 45%)`:** Durante una discesa, i volumi esplodono sul fondo, segnalando che i compratori hanno assorbito le vendite.
        * **🔴 `Vendite Alte (Drop POC > 55%)`:** Durante una discesa, i volumi sono rimasti in cima, creando resistenza sopra il prezzo.
        """)

    def _estrai_gambe_con_tocco(df_in, order_sw=6):
        highs = df_in["High"].astype(float).values
        lows = df_in["Low"].astype(float).values
        closes = df_in["Close"].astype(float).values
        n = len(df_in)
        if n < order_sw * 3:
            return []

        sh_raw = argrelextrema(highs, np.greater_equal, order=order_sw)[0]
        sl_raw = argrelextrema(lows, np.less_equal, order=order_sw)[0]

        punti = [(int(i), "H", float(highs[i])) for i in sh_raw] + [(int(i), "L", float(lows[i])) for i in sl_raw]
        punti.sort(key=lambda x: x[0])

        alternati = []
        for idx_p, tipo_p, val_p in punti:
            if not alternati:
                alternati.append([idx_p, tipo_p, val_p])
            else:
                last_idx, last_tipo, last_val = alternati[-1]
                if tipo_p == last_tipo:
                    if (tipo_p == "H" and val_p >= last_val) or (tipo_p == "L" and val_p <= last_val):
                        alternati[-1] = [idx_p, tipo_p, val_p]
                elif (idx_p - last_idx) >= 2:
                    alternati.append([idx_p, tipo_p, val_p])

        if len(alternati) < 2:
            return []

        last_idx, last_tipo, _ = alternati[-1]
        if last_idx < n - 1:
            if last_tipo == "L":
                idx_top = last_idx + int(np.argmax(highs[last_idx:]))
                if idx_top > last_idx:
                    alternati.append([idx_top, "H", float(highs[idx_top])])
            else:
                idx_bot = last_idx + int(np.argmin(lows[last_idx:]))
                if idx_bot > last_idx:
                    alternati.append([idx_bot, "L", float(lows[idx_bot])])

        gambe = []
        for k in range(len(alternati) - 1):
            i0, t0, v0 = alternati[k]
            i1, t1, v1 = alternati[k + 1]
            df_leg = df_in.iloc[i0 : i1 + 1]
            if len(df_leg) < 2:
                continue

            poc_l, vah_l, val_l, pr_l, vl_l = calc_vp(df_leg, div=55)
            if poc_l is None:
                continue

            poc_val = float(poc_l)
            p_min_leg = float(df_leg["Low"].min())
            p_max_leg = float(df_leg["High"].max())
            escursione = max(1e-6, p_max_leg - p_min_leg)
            pos_rel_pct = ((poc_val - p_min_leg) / escursione) * 100.0
            is_rally = (t0 == "L" and t1 == "H")
            in_corso = (i1 == n - 1)

            idx_touch = None
            var_post_5g = None
            reazione_lbl = "🧲 Mai Toccato (Vergine)"
            if not in_corso:
                for j in range(i1 + 1, n):
                    if lows[j] <= poc_val <= highs[j]:
                        idx_touch = j
                        j_fut = min(n - 1, j + 5)
                        var_post_5g = float(((closes[j_fut] - poc_val) / poc_val) * 100.0)
                        dt_t = pd.to_datetime(df_in.index[j]).strftime("%d/%m/%y")
                        if var_post_5g >= 1.0:
                            reazione_lbl = f"🟢 Rimbalzo +{var_post_5g:.1f}% ({dt_t})"
                        elif var_post_5g <= -1.0:
                            reazione_lbl = f"🔴 Respinto / Rotto {var_post_5g:.1f}% ({dt_t})"
                        else:
                            reazione_lbl = f"🟡 Laterale {var_post_5g:+.1f}% ({dt_t})"
                        break
            else:
                reazione_lbl = "⚡ Gamba in Corso"

            virgin_poc = (idx_touch is None)
            idx_proj_end = idx_touch if idx_touch is not None else (n - 1)
            var_pct = ((v1 - v0) / v0) * 100.0 if v0 > 0 else 0.0

            if is_rally:
                if pos_rel_pct < 45.0:
                    cat_code = "ACCUMULO"
                    diagnosi = "🟢 Accumulo Sano (POC Basso)"
                    colore_poc = "#22c55e"
                elif pos_rel_pct > 55.0:
                    cat_code = "PISAC"
                    diagnosi = "🟠 Prese Profitto / PISAC (POC Alto)"
                    colore_poc = "#f59e0b"
                else:
                    cat_code = "RALLY_EQ"
                    diagnosi = "🔵 Rally Equilibrato (POC Centrale)"
                    colore_poc = "#38bdf8"
            else:
                if pos_rel_pct < 45.0:
                    cat_code = "ASSORBIMENTO"
                    diagnosi = "🟣 Capitolazione / Assorbimento (POC Basso)"
                    colore_poc = "#a855f7"
                elif pos_rel_pct > 55.0:
                    cat_code = "VENDITE_ALTE"
                    diagnosi = "🔴 Vendite Forti / Resistenza (POC Alto)"
                    colore_poc = "#ef4444"
                else:
                    cat_code = "DROP_EQ"
                    diagnosi = "⚪ Discesa Equilibrata (POC Centrale)"
                    colore_poc = "#94a3b8"

            vp_rows_js = []
            max_v_leg = max(vl_l) if vl_l else 0.0
            if max_v_leg > 0 and len(pr_l) > 1:
                step_b = max(1, len(pr_l) // 35)
                half_h = (pr_l[1] - pr_l[0]) * 0.5
                for b_i in range(0, len(pr_l), step_b):
                    idx_e = min(b_i + step_b - 1, len(pr_l) - 1)
                    v_sum = float(np.mean(vl_l[b_i : idx_e + 1]))
                    vp_rows_js.append({
                        "p0": round(float(pr_l[b_i]) - half_h, 5),
                        "p1": round(float(pr_l[idx_e]) + half_h, 5),
                        "v": v_sum
                    })

            gambe.append({
                "num": k + 1,
                "tipo": "🟢 RALLY" if is_rally else "🔴 DROP",
                "is_rally": is_rally,
                "cat_code": cat_code,
                "i0": i0, "i1": i1, "i_proj": idx_proj_end,
                "d0": pd.to_datetime(df_in.index[i0]).tz_localize(None),
                "d1": pd.to_datetime(df_in.index[i1]).tz_localize(None),
                "d_proj": pd.to_datetime(df_in.index[idx_proj_end]).tz_localize(None),
                "idx_touch": idx_touch,
                "var_post_5g": var_post_5g,
                "v0": v0, "v1": v1,
                "var_pct": round(var_pct, 2),
                "poc": poc_val,
                "vah": float(vah_l),
                "val": float(val_l),
                "pos_rel_pct": round(pos_rel_pct, 1),
                "diagnosi": diagnosi,
                "reazione": reazione_lbl,
                "colore_poc": colore_poc,
                "vp_rows": vp_rows_js,
                "max_vol": float(max_v_leg),
                "in_corso": in_corso,
                "virgin_poc": virgin_poc
            })

        return gambe

    tab_sv_singolo, tab_sv_scanner = st.tabs([
        "🔍 1. Analisi Singolo Ticker (Grafico 60 FPS & Piano Operativo)",
        "🌐 2. Scanner Multi-Paniere (Titoli su POC Vergine da Accumulo / Assorbimento)"
    ])

    # ==========================================================================
    # SCHEDA 1: ANALISI SINGOLO TICKER
    # ==========================================================================
    with tab_sv_singolo:
        sv_c1, sv_c2, sv_c3, sv_c4 = st.columns([1.2, 1.1, 1.1, 1.0])
        with sv_c1:
            sv_ticker = st.text_input("Ticker da Analizzare:", value="LDO.MI", key="sv_vp_tk_in").strip().upper()
        with sv_c2:
            sv_tf_lbl = st.selectbox("Timeframe:", ["Giornaliero (1D)", "Settimanale (1W)"], index=0, key="sv_vp_tf_sel")
            sv_tf = "1d" if "1D" in sv_tf_lbl else "1wk"
        with sv_c3:
            sv_per_lbl = st.selectbox("Finestra Iniziale Zoom:", ["6 Mesi", "1 Anno", "2 Anni", "3 Anni"], index=1, key="sv_vp_per_sel")
            sv_bars_map = {"6 Mesi": 126, "1 Anno": 252, "2 Anni": 504, "3 Anni": 756}
        with sv_c4:
            sv_order = st.slider("Sensibilità Swing (Candele):", min_value=3, max_value=15, value=6, step=1, key="sv_vp_ord_sl")

        sv_max_gambe = st.slider("Numero Massimo di Gambe Swing da Elaborare sul Grafico:", min_value=4, max_value=25, value=12, step=1, key="sv_vp_max_legs")

        if st.button("📊 Calcola Swing-to-Swing Volume Profile (Grafico TradingView HTML)", type="primary", use_container_width=True, key="btn_run_sw_vp") or st.session_state.pop("auto_run_sv_single", False):
            with st.spinner(f"Elaborazione gambe Swing, Volume Profile 60 FPS e Win Rate 5Y per {sv_ticker}..."):
                df_sv = yf.download(tickers=sv_ticker, period="5y", interval=sv_tf, auto_adjust=False, multi_level_index=False, progress=False)

            if df_sv is None or df_sv.empty or len(df_sv) < 40:
                st.error("❌ Dati storici insufficienti per questo ticker.")
                st.stop()

            df_sv.columns = [str(c).strip() for c in df_sv.columns]
            df_sv = df_sv.dropna(subset=["Open", "High", "Low", "Close", "Volume"]).copy()
            df_sv.index = pd.to_datetime(df_sv.index).tz_localize(None)

            gambe_all_5y = _estrai_gambe_con_tocco(df_sv, order_sw=sv_order)
            if not gambe_all_5y:
                st.warning("⚠️ Nessuna gamba Swing rilevata. Prova a ridurre la sensibilità Swing.")
                st.stop()

            # Filtra tutte le gambe che rientrano nella finestra temporale selezionata (6M, 1A, 2A, 3A o 5A)
            idx_inizio_vis = max(0, len(df_sv) - n_bars_zoom)
            gambe_vis = [g for g in gambe_all_5y if g["i1"] >= idx_inizio_vis]
            dec_sv = 4 if ("=X" in sv_ticker or ("-USD" in sv_ticker and float(df_sv["Close"].iloc[-1]) < 10)) else 2
            p_attuale_sv = float(df_sv["Close"].iloc[-1])

            g_att = gambe_vis[-1]
            poc_vergini_prec = [g for g in gambe_vis[:-1] if g["virgin_poc"]]
            n_toccati = sum(1 for g in gambe_vis[:-1] if g["idx_touch"] is not None)

            k1, k2, k3, k4 = st.columns(4)
            with k1:
                st.metric("Gamba Attuale", f"{g_att['tipo']} ({g_att['var_pct']:+.1f}%)", g_att["diagnosi"].split(" (")[0])
            with k2:
                st.metric("POC Gamba Attuale", f"{g_att['poc']:.{dec_sv}f}", f"Posizione: {g_att['pos_rel_pct']}%")
            with k3:
                st.metric("POC Ritestati sul Grafico", f"{n_toccati} su {max(0, len(gambe_vis)-1)}", "Fermati al primo tocco")
            with k4:
                st.metric("POC Ancora Vergini (Oggi)", f"{len(poc_vergini_prec)}", "Proiettati fino a oggi")

            times_sv = [pd.to_datetime(dt).strftime("%Y-%m-%d") for dt in df_sv.index]
            bars_sv_js = [
                [
                    times_sv[i],
                    round(float(df_sv["Open"].iloc[i]), dec_sv + 2),
                    round(float(df_sv["High"].iloc[i]), dec_sv + 2),
                    round(float(df_sv["Low"].iloc[i]), dec_sv + 2),
                    round(float(df_sv["Close"].iloc[i]), dec_sv + 2),
                    float(df_sv["Volume"].iloc[i])
                ]
                for i in range(len(df_sv))
            ]

            legs_sv_js = []
            for g in gambe_vis:
                legs_sv_js.append({
                    "num": g["num"],
                    "tipo": g["tipo"],
                    "isRally": g["is_rally"],
                    "i0": g["i0"], "i1": g["i1"], "iProj": g["i_proj"],
                    "t0": times_sv[g["i0"]], "t1": times_sv[g["i1"]], "tProj": times_sv[g["i_proj"]],
                    "v0": round(g["v0"], dec_sv), "v1": round(g["v1"], dec_sv),
                    "poc": round(g["poc"], dec_sv),
                    "color": g["colore_poc"],
                    "diagnosi": g["diagnosi"],
                    "reazione": g["reazione"],
                    "touched": (g["idx_touch"] is not None),
                    "virgin": g["virgin_poc"],
                    "inCorso": g["in_corso"],
                    "vpRows": g["vp_rows"],
                    "maxVol": g["max_vol"]
                })

            n_bars_zoom = sv_bars_map[sv_per_lbl] if sv_tf == "1d" else max(40, sv_bars_map[sv_per_lbl] // 5)
            sv_payload_json = json.dumps({
                "ticker": sv_ticker,
                "dp": dec_sv,
                "nBarsInit": n_bars_zoom,
                "bars": bars_sv_js,
                "legs": legs_sv_js
            })

            html_sv_tv = """<!DOCTYPE html>
<html lang="it">
<head>
  <meta charset="utf-8">
  <script src="https://cdn.jsdelivr.net/npm/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js"></script>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { background: #090b11; color: #e2e8f0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; font-size: 13px; }
    .tb-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; background: #111622; padding: 8px 12px; border: 1px solid #1e293b; border-radius: 10px; margin-bottom: 6px; }
    .tb-lbl { font-size: 11px; font-weight: 700; color: #38bdf8; text-transform: uppercase; letter-spacing: 0.4px; margin-right: 4px; }
    label.chk { display: inline-flex; align-items: center; gap: 5px; cursor: pointer; font-size: 12px; color: #cbd5e1; user-select: none; padding: 4px 8px; background: rgba(30, 41, 59, 0.65); border: 1px solid rgba(51, 65, 85, 0.7); border-radius: 6px; }
    label.chk:hover { border-color: #38bdf8; color: #fff; }
    .btn { background: #1e293b; color: #e2e8f0; border: 1px solid #334155; padding: 4px 10px; border-radius: 6px; cursor: pointer; font-size: 12px; font-weight: 600; }
    .btn:hover { border-color: #38bdf8; color: #fff; }
    #sv-leg { background: #0f172a; padding: 7px 12px; border-radius: 8px; border: 1px solid #1e293b; margin-bottom: 6px; font-size: 12.5px; line-height: 1.5; }
    #sv-wrap { position: relative; width: 100%; height: 540px; border: 1px solid #1e293b; border-radius: 10px; overflow: hidden; background: #131722; }
    #sv-cv { position: absolute; top: 0; left: 0; pointer-events: none; z-index: 4; }
  </style>
</head>
<body>
  <div class="tb-row">
    <span class="tb-lbl">📊 Swing VP Layers:</span>
    <label class="chk"><input type="checkbox" id="chk-hist" checked> 📊 Istogrammi Inside-Leg</label>
    <label class="chk"><input type="checkbox" id="chk-proj" checked> 🎯 Proietta POC fino al Tocco</label>
    <label class="chk"><input type="checkbox" id="chk-zig" checked> 📐 Zig-Zag Swing</label>
    <label class="chk"><input type="checkbox" id="chk-vol" checked> 📶 Volumi</label>
    <label class="chk"><input type="checkbox" id="chk-e20" checked> EMA 20</label>
    <label class="chk"><input type="checkbox" id="chk-e50"> EMA 50</label>
    <label class="chk"><input type="checkbox" id="chk-e200" checked> EMA 200</label>
    <button type="button" class="btn" id="btn-fit">🔄 Adatta Zoom</button>
  </div>
  <div id="sv-leg"></div>
  <div id="sv-wrap"><canvas id="sv-cv"></canvas></div>

<script>
const P = __SV_PAYLOAD__;
const $ = (id) => document.getElementById(id);
const fmt = (v, d = P.dp) => (v == null || !Number.isFinite(v) ? "—" : v.toFixed(d));

function ema(v, n) {
  const o = new Array(v.length).fill(NaN);
  if (v.length < n) return o;
  let s = 0; for (let i = 0; i < n; i++) s += v[i];
  let e = s / n; o[n - 1] = e; const k = 2 / (n + 1);
  for (let i = n; i < v.length; i++) { e = k * v[i] + (1 - k) * e; o[i] = e; }
  return o;
}

let chart = null, candle = null, rafId = 0;

function renderChart() {
  if (rafId) cancelAnimationFrame(rafId);
  const wrap = $("sv-wrap");
  wrap.querySelectorAll(".tv-lightweight-charts").forEach(el => el.remove());

  const bars = P.bars, N = bars.length;
  const times = bars.map(b => b[0]), close = bars.map(b => b[4]);
  const toL = (arr) => arr.map((v, i) => Number.isFinite(v) ? { time: times[i], value: v } : { time: times[i] });

  chart = LightweightCharts.createChart(wrap, {
    width: Math.max(wrap.clientWidth, 320),
    height: 540,
    layout: { attributionLogo: false, background: { type: "solid", color: "#131722" }, textColor: "#94a3b8" },
    grid: { vertLines: { color: "#1e222d" }, horzLines: { color: "#1e222d" } },
    rightPriceScale: { borderColor: "#2a2e39", minimumWidth: 78 },
    timeScale: { borderColor: "#2a2e39", rightOffset: 12 },
    crosshair: { mode: 0, vertLine: { color: "rgba(148, 163, 184, 0.7)", style: 2, width: 1 }, horzLine: { color: "rgba(148, 163, 184, 0.7)", style: 2, width: 1 } }
  });

  candle = chart.addCandlestickSeries({
    upColor: "#089981", downColor: "#f23645", wickUpColor: "#089981", wickDownColor: "#f23645",
    borderVisible: false, priceFormat: { type: "price", precision: P.dp, minMove: Math.pow(10, -P.dp) }
  });
  candle.setData(bars.map(b => ({ time: b[0], open: b[1], high: b[2], low: b[3], close: b[4] })));

  const showVol = $("chk-vol").checked;
  chart.priceScale("right").applyOptions({ scaleMargins: { top: 0.06, bottom: showVol ? 0.22 : 0.06 } });
  if (showVol) {
    const vs = chart.addHistogramSeries({ priceFormat: { type: "volume" }, priceScaleId: "vol", lastValueVisible: false, priceLineVisible: false });
    vs.setData(bars.map(b => ({ time: b[0], value: b[5], color: b[4] >= b[1] ? "rgba(8,153,129,.32)" : "rgba(242,54,69,.32)" })));
    chart.priceScale("vol").applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });
  }

  if ($("chk-e20").checked) chart.addLineSeries({ color: "#38bdf8", lineWidth: 1.5, title: "EMA 20", priceLineVisible: false, crosshairMarkerVisible: false }).setData(toL(ema(close, 20)));
  if ($("chk-e50").checked) chart.addLineSeries({ color: "#f59e0b", lineWidth: 1.5, title: "EMA 50", priceLineVisible: false, crosshairMarkerVisible: false }).setData(toL(ema(close, 50)));
  if ($("chk-e200").checked) chart.addLineSeries({ color: "#ef4444", lineWidth: 1.8, title: "EMA 200", priceLineVisible: false, crosshairMarkerVisible: false }).setData(toL(ema(close, 200)));

  if ($("chk-zig").checked && P.legs.length) {
    const zigPts = [{ time: P.legs[0].t0, value: P.legs[0].v0 }];
    P.legs.forEach(g => zigPts.push({ time: g.t1, value: g.v1 }));
    chart.addLineSeries({
      color: "rgba(255, 255, 255, 0.35)", lineWidth: 1.3, lineStyle: 2,
      lastValueVisible: false, priceLineVisible: false, crosshairMarkerVisible: false
    }).setData(zigPts);
  }

  const showProj = $("chk-proj").checked;
  const markers = [];

  P.legs.forEach((g) => {
    if (g.t0 !== g.t1) {
      chart.addLineSeries({
        color: g.color, lineWidth: 3, lineStyle: 0,
        lastValueVisible: false, priceLineVisible: false, crosshairMarkerVisible: false
      }).setData([{ time: g.t0, value: g.poc }, { time: g.t1, value: g.poc }]);
    }

    if (showProj && !g.inCorso && g.tProj > g.t1) {
      chart.addLineSeries({
        color: g.color, lineWidth: 1.8, lineStyle: 2,
        lastValueVisible: false, priceLineVisible: false, crosshairMarkerVisible: false
      }).setData([{ time: g.t1, value: g.poc }, { time: g.tProj, value: g.poc }]);
    }

    if (g.virgin && !g.inCorso && showProj) {
      candle.createPriceLine({
        price: g.poc, color: g.color, lineWidth: 1, lineStyle: 2,
        lineVisible: false, axisLabelVisible: true, title: `🧲 POC #${g.num}`
      });
    }

    if (g.touched && showProj) {
      markers.push({
        time: g.tProj,
        position: g.isRally ? "belowBar" : "aboveBar",
        color: g.color,
        shape: "circle",
        text: `🎯 #${g.num}`
      });
    }
  });

  markers.sort((a, b) => (a.time < b.time ? -1 : a.time > b.time ? 1 : 0));
  candle.setMarkers(markers);

  if (P.nBarsInit >= N) chart.timeScale().fitContent();
  else chart.timeScale().setVisibleLogicalRange({ from: N - P.nBarsInit, to: N + 12 });

  const updLeg = (i) => {
    const b = bars[i], pr = i > 0 ? bars[i - 1][4] : b[1], chg = pr ? ((b[4] - pr) / pr) * 100 : 0;
    const legAtt = P.legs.find(g => i >= g.i0 && i <= g.i1);
    const infoLeg = legAtt ? ` · <span style="color:${legAtt.color}"><b>Gamba #${legAtt.num} (${legAtt.tipo}):</b> POC ${fmt(legAtt.poc)} — ${legAtt.diagnosi}</span>` : "";
    $("sv-leg").innerHTML = `<b>${P.ticker}</b> · A ${fmt(b[1])} · Max ${fmt(b[2])} · Min ${fmt(b[3])} · C <b style="color:${b[4]>=pr?'#22c55e':'#ef4444'}">${fmt(b[4])} (${chg>=0?'+':''}${chg.toFixed(2)}%)</b>${infoLeg}`;
  };
  updLeg(N - 1);

  const tMap = new Map(times.map((t, i) => [t, i]));
  chart.subscribeCrosshairMove((param) => {
    const idx = param && param.time && tMap.has(param.time) ? tMap.get(param.time) : N - 1;
    updLeg(idx);
  });

  function drawInsideLegVP() {
    const cv = $("sv-cv");
    if (!cv || !chart || !candle) return;
    const w = wrap.clientWidth, h = wrap.clientHeight, dpr = window.devicePixelRatio || 1;
    if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) {
      cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr);
      cv.style.width = w + "px"; cv.style.height = h + "px";
    }
    const ctx = cv.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    if (!$("chk-hist").checked) return;

    const ts = chart.timeScale();
    const plotR = w - 78, plotB = h - 26;
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, 0, plotR, plotB);
    ctx.clip();

    P.legs.forEach((g) => {
      if (!g.vpRows || !g.vpRows.length || !(g.maxVol > 0)) return;
      const x0 = ts.logicalToCoordinate(g.i0);
      const x1 = ts.logicalToCoordinate(g.i1);
      if (x0 === null || x1 === null || x1 < 0 || x0 > plotR) return;

      const legW = Math.max(18, (x1 - x0) * 0.78);
      ctx.fillStyle = g.isRally ? "rgba(34, 197, 94, 0.24)" : "rgba(239, 68, 68, 0.24)";

      g.vpRows.forEach((r) => {
        const ya = candle.priceToCoordinate(r.p1);
        const yb = candle.priceToCoordinate(r.p0);
        if (ya === null || yb === null) return;
        const barW = (r.v / g.maxVol) * legW;
        ctx.fillRect(x0, ya, barW, Math.max(1.2, yb - ya - 0.5));
      });
    });
    ctx.restore();
  }

  let lastSig = "";
  function loopCanvas() {
    if (!chart || !candle) return;
    try {
      const ts = chart.timeScale();
      const sig = [ts.logicalToCoordinate(0), ts.logicalToCoordinate(N - 1), candle.priceToCoordinate(bars[0][4]), candle.priceToCoordinate(bars[N-1][4]), $("chk-hist").checked].join("|");
      if (sig !== lastSig) { lastSig = sig; drawInsideLegVP(); }
    } catch (e) {}
    rafId = requestAnimationFrame(loopCanvas);
  }
  loopCanvas();
}

["chk-hist", "chk-proj", "chk-zig", "chk-vol", "chk-e20", "chk-e50", "chk-e200"].forEach(id => {
  $(id).addEventListener("change", () => renderChart());
});
$("btn-fit").addEventListener("click", () => {
  if (chart) chart.timeScale().fitContent();
});
window.addEventListener("resize", () => renderChart());
window.addEventListener("DOMContentLoaded", () => renderChart());
</script>
</body>
</html>
""".replace("__SV_PAYLOAD__", sv_payload_json)

            components.html(html_sv_tv, height=645, scrolling=False)

            # --- STATISTICA WIN RATE (ACCUMULO SANO VS PISAC SU 5 ANNI) ---
            st.markdown("---")
            st.markdown(f"##### 📊 Statistica Storica 5 Anni — Win Rate Rimbalzo: **Accumulo Sano** vs **PISAC** (`{sv_ticker}`)")

            acc_toccati = [g for g in gambe_all_5y if g["cat_code"] == "ACCUMULO" and g["var_post_5g"] is not None]
            pisac_toccati = [g for g in gambe_all_5y if g["cat_code"] == "PISAC" and g["var_post_5g"] is not None]
            assorb_toccati = [g for g in gambe_all_5y if g["cat_code"] == "ASSORBIMENTO" and g["var_post_5g"] is not None]
            vend_toccati = [g for g in gambe_all_5y if g["cat_code"] == "VENDITE_ALTE" and g["var_post_5g"] is not None]

            def _stats_gruppo(lista_g):
                if not lista_g:
                    return 0, 0.0, 0.0, 0.0
                n_tot = len(lista_g)
                rets = np.array([g["var_post_5g"] for g in lista_g], dtype=float)
                return n_tot, float(np.mean(rets > 0.0) * 100.0), float(np.mean(rets >= 1.0) * 100.0), float(np.mean(rets))

            n_acc, wr_acc, wr_acc_f, ret_acc = _stats_gruppo(acc_toccati)
            n_pis, wr_pis, wr_pis_f, ret_pis = _stats_gruppo(pisac_toccati)
            n_ass, wr_ass, wr_ass_f, ret_ass = _stats_gruppo(assorb_toccati)
            n_vnd, wr_vnd, wr_vnd_f, ret_vnd = _stats_gruppo(vend_toccati)

            st_c1, st_c2, st_c3 = st.columns(3)
            with st_c1:
                st.metric("🟢 Win Rate Accumulo Sano (POC Basso)", f"{wr_acc:.1f}%" if n_acc > 0 else "N/D", f"Media +5g: {ret_acc:+.2f}% (su {n_acc} ritest)" if n_acc > 0 else "Nessun ritest nei 5Y", delta_color="normal")
            with st_c2:
                st.metric("🟠 Win Rate PISAC (POC Alto su Rally)", f"{wr_pis:.1f}%" if n_pis > 0 else "N/D", f"Media +5g: {ret_pis:+.2f}% (su {n_pis} ritest)" if n_pis > 0 else "Nessun ritest nei 5Y", delta_color="off")
            with st_c3:
                edge_diff = wr_acc - wr_pis
                st.metric("⚖️ Vantaggio Statistico (Accumulo − PISAC)", f"{edge_diff:+.1f}%" if (n_acc > 0 and n_pis > 0) else "N/D", "Differenza probabilità di rimbalzo", delta_color="normal" if edge_diff > 0 else "inverse")

            g_st1, g_st2 = st.columns([1.15, 1.35])
            with g_st1:
                fig_wr_vp = grp.Figure()
                categorie_bar = ["🟢 Accumulo Sano\n(Rally POC Basso)", "🟠 PISAC / Profitto\n(Rally POC Alto)", "🟣 Assorbimento\n(Drop POC Basso)", "🔴 Vendite Alte\n(Drop POC Alto)"]
                valori_wr_bar = [wr_acc, wr_pis, wr_ass, wr_vnd]
                colori_wr_bar = ["#22c55e", "#f59e0b", "#a855f7", "#ef4444"]
                testi_wr_bar = [f"{wr_acc:.0f}% ({n_acc})" if n_acc > 0 else "0", f"{wr_pis:.0f}% ({n_pis})" if n_pis > 0 else "0", f"{wr_ass:.0f}% ({n_ass})" if n_ass > 0 else "0", f"{wr_vnd:.0f}% ({n_vnd})" if n_vnd > 0 else "0"]
                fig_wr_vp.add_trace(grp.Bar(x=categorie_bar, y=valori_wr_bar, marker_color=colori_wr_bar, text=testi_wr_bar, textposition="outside"))
                fig_wr_vp.add_hline(y=50.0, line_dash="dash", line_color="rgba(255,255,255,0.35)")
                fig_wr_vp.update_layout(template="plotly_dark", title="Probabilità di Reazione Rialzista (+5g dopo il Tocco)", yaxis=dict(title="Win Rate Rimbalzo (%)", range=[0, 115]), height=340, margin=dict(l=15, r=15, t=40, b=15), showlegend=False)
                st.plotly_chart(fig_wr_vp, use_container_width=True, key=f"chart_wr_sv_{sv_ticker}_{sv_order}")

            with g_st2:
                df_stat_comp = pd.DataFrame([
                    {"Tipologia POC Gamba": "🟢 Accumulo Sano (Rally POC < 45%)", "Ritest 5Y": n_acc, "Win Rate Rimbalzo (>0%)": f"{wr_acc:.1f}%", "Rimbalzo Netto (≥+1%)": f"{wr_acc_f:.1f}%", "Rend. Medio +5g": f"{ret_acc:+.2f}%"},
                    {"Tipologia POC Gamba": "🟠 PISAC / Profitto (Rally POC > 55%)", "Ritest 5Y": n_pis, "Win Rate Rimbalzo (>0%)": f"{wr_pis:.1f}%", "Rimbalzo Netto (≥+1%)": f"{wr_pis_f:.1f}%", "Rend. Medio +5g": f"{ret_pis:+.2f}%"},
                    {"Tipologia POC Gamba": "🟣 Assorbimento (Drop POC < 45%)", "Ritest 5Y": n_ass, "Win Rate Rimbalzo (>0%)": f"{wr_ass:.1f}%", "Rimbalzo Netto (≥+1%)": f"{wr_ass_f:.1f}%", "Rend. Medio +5g": f"{ret_ass:+.2f}%"},
                    {"Tipologia POC Gamba": "🔴 Vendite Alte (Drop POC > 55%)", "Ritest 5Y": n_vnd, "Win Rate Rimbalzo (>0%)": f"{wr_vnd:.1f}%", "Rimbalzo Netto (≥+1%)": f"{wr_vnd_f:.1f}%", "Rend. Medio +5g": f"{ret_vnd:+.2f}%"}
                ])
                st.dataframe(df_stat_comp, use_container_width=True, hide_index=True, height=210)
                if n_acc > 0 and n_pis > 0:
                    if wr_acc > wr_pis:
                        st.success(f"✅ **Conferma Statistica:** Su `{sv_ticker}`, i ritest sui POC da **Accumulo Sano** rimbalzano nel **{wr_acc:.1f}%** dei casi contro il **{wr_pis:.1f}%** dei **PISAC** (Edge: **{wr_acc - wr_pis:+.1f}%**).")
                    else:
                        st.info(f"ℹ️ Su `{sv_ticker}` entrambi i livelli mostrano reazioni simili negli ultimi 5 anni (Accumulo: **{wr_acc:.1f}%** vs PISAC: **{wr_pis:.1f}%**).")

            st.markdown("##### 📋 Registro Gambe Visibili & Reazione al Primo Tocco Futuro")
            righe_sv = []
            for g in reversed(gambe_vis):
                dist_oggi_pct = ((p_attuale_sv - g["poc"]) / g["poc"]) * 100.0 if g["poc"] > 0 else 0.0
                righe_sv.append({
                    "Gamba #": f"#{g['num']}",
                    "Direzione": g["tipo"],
                    "Periodo Gamba": f"{g['d0'].strftime('%d/%m/%Y')} → {g['d1'].strftime('%d/%m/%Y')}",
                    "POC Gamba": round(g["poc"], dec_sv),
                    "Dist. Oggi %": f"{dist_oggi_pct:+.2f}%",
                    "Reazione al Tocco Futuro": g["reazione"],
                    "Posizione POC %": f"{g['pos_rel_pct']:.1f}%",
                    "Lettura Istituzionale": g["diagnosi"]
                })
            st.dataframe(pd.DataFrame(righe_sv), use_container_width=True, hide_index=True)

            # --- BOX RIASSUNTO OPERATIVO DINAMICO ---
            st.markdown("---")
            st.markdown(f"##### 🧭 Riassunto Operativo & Piano d'Azione — **{sv_ticker}**")

            candidati_stat = [
                ("🟢 Accumulo Sano (Rally POC Basso < 45%)", n_acc, wr_acc, ret_acc),
                ("🟣 Assorbimento (Drop POC Basso < 45%)", n_ass, wr_ass, ret_ass),
                ("🟠 PISAC / Profitto (Rally POC Alto > 55%)", n_pis, wr_pis, ret_pis),
                ("🔴 Vendite Alte (Drop POC Alto > 55%)", n_vnd, wr_vnd, ret_vnd),
            ]
            candidati_validi = [c for c in candidati_stat if c[1] >= 5]
            if candidati_validi:
                best_cat_nome, best_n, best_wr, best_ret = max(candidati_validi, key=lambda x: (x[2], x[3]))
                edge_txt = (
                    f"Il pattern volumetrico più affidabile su <b>{sv_ticker}</b> negli ultimi 5 anni è "
                    f"<b>{best_cat_nome}</b> con un <b>Win Rate del {best_wr:.1f}%</b> (rendimento medio a 5 giorni: <b>{best_ret:+.2f}%</b> su {best_n} ritest)."
                )
            else:
                edge_txt = f"Campione storico ridotto su <b>{sv_ticker}</b>: usa i POC vergini in confluenza con EMA 200 e candele impulsive."

            vergini_sotto = sorted([g for g in poc_vergini_prec if g["poc"] <= p_attuale_sv], key=lambda x: x["poc"], reverse=True)
            vergini_sopra = sorted([g for g in poc_vergini_prec if g["poc"] > p_attuale_sv], key=lambda x: x["poc"])

            if vergini_sotto:
                sup_v = vergini_sotto[0]
                dist_sup = ((p_attuale_sv - sup_v["poc"]) / p_attuale_sv) * 100.0
                livello_sotto_txt = f"<b>{sup_v['poc']:.{dec_sv}f}</b> (Gamba #{sup_v['num']} — {sup_v['diagnosi']}, a <code>-{dist_sup:.2f}%</code>)"
            else:
                livello_sotto_txt = f"<b>{g_att['poc']:.{dec_sv}f}</b> (POC della gamba attuale in corso)"

            if vergini_sopra:
                res_v = vergini_sopra[0]
                dist_res = ((res_v["poc"] - p_attuale_sv) / p_attuale_sv) * 100.0
                livello_sopra_txt = f"<b>{res_v['poc']:.{dec_sv}f}</b> (Gamba #{res_v['num']} — {res_v['diagnosi']}, a <code>+{dist_res:.2f}%</code>)"
            else:
                livello_sopra_txt = "nessun POC vergine sopra il prezzo attuale (via libera al rialzo)."

            if g_att["cat_code"] in ("ACCUMULO", "ASSORBIMENTO"):
                azione_pratica = (
                    f"✅ <b>COSA FARE ORA (Scenario Favorevole):</b> La gamba attuale mostra <b>{g_att['diagnosi']}</b> con POC a "
                    f"<b>{g_att['poc']:.{dec_sv}f}</b>. Non rincorrere il prezzo sui massimi: attendi un eventuale ritracciamento "
                    f"verso l'area di supporto <b>{g_att['poc']:.{dec_sv}f}</b> (oppure su {livello_sotto_txt}) ed entra Long solo alla "
                    f"comparsa di una candela di rimbalzo (<i>Hammer</i>, <i>Bullish Engulfing</i> o <i>Marubozu</i>), fissando lo Stop Loss "
                    f"sotto il minimo della gamba (<b>{g_att['v0']:.{dec_sv}f}</b>)."
                )
            elif g_att["cat_code"] == "PISAC":
                azione_pratica = (
                    f"⚠️ <b>COSA FARE ORA (Cautela — Rischio PISAC):</b> La salita attuale ha concentrato i volumi in cima "
                    f"(<b>{g_att['poc']:.{dec_sv}f}</b>, Win Rate storico solo <b>{wr_pis:.1f}%</b>). Evita nuovi acquisti qui: "
                    f"se sei già Long, valuta di incassare parzialmente o alzare lo stop in pari. Attendi che il prezzo scarichi "
                    f"sul supporto sottostante {livello_sotto_txt} prima di cercare un nuovo ingresso."
                )
            else:
                azione_pratica = (
                    f"⏳ <b>COSA FARE ORA (Attesa Livello Chiave):</b> Lascia che il prezzo raggiunga uno dei due magneti volumetrici: "
                    f"cerca segnali di acquisto su ritracciamento verso {livello_sotto_txt}, oppure valuta prese di profitto / "
                    f"resistenze in area {livello_sopra_txt}."
                )

            st.markdown(f"""
            <div style='background: rgba(15, 23, 42, 0.88); border: 1px solid rgba(56, 189, 248, 0.40); border-radius: 14px; padding: 18px; line-height: 1.68; color: #e2e8f0; font-size: 14px; margin-top: 10px;'>
                <div style='font-size: 16px; font-weight: 700; color: #38bdf8; margin-bottom: 10px;'>
                    🎯 Sintesi Decisionale Operativa — {sv_ticker} (Prezzo Live: {p_attuale_sv:.{dec_sv}f})
                </div>
                <p style='margin-bottom: 8px;'>• <b>1. Vantaggio Statistico del Titolo:</b> {edge_txt}</p>
                <p style='margin-bottom: 8px;'>• <b>2. Mappa Livelli Chiave Oggi:</b> Primo supporto volumetrico sotto il prezzo: {livello_sotto_txt} &nbsp;|&nbsp; Prima resistenza volumetrica sopra: {livello_sopra_txt}</p>
                <p style='margin-bottom: 0;'>• <b>3. Operatività Consigliata:</b> {azione_pratica}</p>
            </div>
            """, unsafe_allow_html=True)

    # ==========================================================================
    # SCHEDA 2: SCANNER MULTI-PANIERE (TITOLI SU POC VERGINE ACCUMULO / ASSORB.)
    # ==========================================================================
    with tab_sv_scanner:
        st.markdown("##### 🌐 Scansiona un intero listino per trovare i titoli vicini a un POC Vergine (Accumulo Sano / Assorbimento)")

        sc_m1, sc_m2, sc_m3 = st.columns(3)
        with sc_m1:
            sv_macro = st.selectbox("1️⃣ Macro Mercato:", list(GERARCHIA_MERCATI.keys()), key="sv_sc_macro")
        with sc_m2:
            sv_borsa = st.selectbox("2️⃣ Borsa / Indice:", list(GERARCHIA_MERCATI[sv_macro].keys()), key=f"sv_sc_borsa_{sv_macro}")
        with sc_m3:
            sv_cap = st.selectbox("3️⃣ Categoria / Cap:", GERARCHIA_MERCATI[sv_macro][sv_borsa], key=f"sv_sc_cap_{sv_macro}_{sv_borsa}")

        sc_p1, sc_p2, sc_p3, sc_p4 = st.columns([1.1, 1.0, 1.0, 1.3])
        with sc_p1:
            sv_sc_tol = st.slider("Distanza Max dal POC Vergine (±%):", min_value=0.5, max_value=8.0, value=3.0, step=0.5, key="sv_sc_tol_sl")
        with sc_p2:
            sv_sc_ord = st.slider("Sensibilità Swing:", min_value=3, max_value=12, value=6, step=1, key="sv_sc_ord_sl")
        with sc_p3:
            sv_sc_max = st.slider("Max Titoli da Scansionare:", min_value=15, max_value=150, value=50, step=15, key="sv_sc_max_sl")
        with sc_p4:
            st.markdown("<div style='padding-top: 28px;'></div>", unsafe_allow_html=True)
            sv_sc_solo_bull = st.checkbox("🟢 Solo Accumulo Sano & Assorbimento", value=True, key="sv_sc_chk_bull")

        sv_pan_str, sv_pan_lbl = scarica_paniere_universale(sv_macro, sv_borsa, sv_cap)
        st.caption(f"📌 **{sv_macro} — {sv_borsa}** | {sv_pan_lbl}")

        if st.button("🚀 Avvia Scansione POC Vergini sul Paniere", type="primary", use_container_width=True, key="btn_run_sv_scanner"):
            lista_sv_sc = [t.strip().upper() for t in sv_pan_str.split(",") if t.strip()][:sv_sc_max]
            if not lista_sv_sc:
                st.error("❌ Nessun ticker trovato.")
                st.stop()

            righe_sc_sv = []
            barra_sv = st.progress(0.0, text="Scansione gambe Swing-to-Swing e POC Vergini...")

            for i in range(0, len(lista_sv_sc), 25):
                blocco = lista_sv_sc[i : i + 25]
                barra_sv.progress(min(1.0, (i + len(blocco)) / len(lista_sv_sc)))
                try:
                    raw_b = yf.download(tickers=blocco, period="5y", interval="1d", group_by="ticker", auto_adjust=False, threads=False, progress=False)
                except Exception:
                    continue

                for tk_s in blocco:
                    try:
                        df_s = raw_b[tk_s].dropna(subset=["Open", "High", "Low", "Close", "Volume"]) if isinstance(raw_b.columns, pd.MultiIndex) else raw_b.dropna()
                        if len(df_s) < 60:
                            continue
                        df_s.index = pd.to_datetime(df_s.index).tz_localize(None)
                        gambe_s = _estrai_gambe_con_tocco(df_s, order_sw=sv_sc_ord)
                        if len(gambe_s) < 2:
                            continue

                        p_now_s = float(df_s["Close"].astype(float).iloc[-1])
                        dec_s = 4 if ("=X" in tk_s or ("-USD" in tk_s and p_now_s < 10)) else 2

                        # Calcola Win Rate 5Y sul singolo titolo per categoria
                        wr_map = {}
                        for cat_k in ("ACCUMULO", "ASSORBIMENTO", "PISAC", "VENDITE_ALTE"):
                            sub_c = [g["var_post_5g"] for g in gambe_s if g["cat_code"] == cat_k and g["var_post_5g"] is not None]
                            wr_map[cat_k] = (round(float(np.mean(np.array(sub_c) > 0.0) * 100.0), 1), len(sub_c)) if sub_c else (0.0, 0)

                        # Cerca i POC vergini delle ultime 15 gambe chiuse entro tolleranza
                        vergini_s = [g for g in gambe_s[-16:-1] if g["virgin_poc"]]
                        for gv in vergini_s:
                            dist_pct = ((p_now_s - gv["poc"]) / gv["poc"]) * 100.0
                            if abs(dist_pct) <= float(sv_sc_tol):
                                wr_v, n_v = wr_map.get(gv["cat_code"], (0.0, 0))
                                righe_sc_sv.append({
                                    "Ticker": tk_s,
                                    "Descrizione": _ottieni_descrizione_ticker(tk_s),
                                    "Prezzo Live": round(p_now_s, dec_s),
                                    "POC Vergine": round(gv["poc"], dec_s),
                                    "Distanza %": round(dist_pct, 2),
                                    "Cat_Code": gv["cat_code"],
                                    "Tipo POC Vergine": gv["diagnosi"],
                                    "Win Rate 5Y Cat.": f"{wr_v:.0f}% ({n_v} ritest)" if n_v > 0 else "N/D",
                                    "Data Gamba": gv["d1"].strftime("%d/%m/%Y")
                                })
                    except Exception:
                        continue

            barra_sv.empty()
            st.session_state["sv_scan_df_cache"] = pd.DataFrame(righe_sc_sv) if righe_sc_sv else pd.DataFrame()
            st.session_state["sv_scan_lbl_cache"] = f"{sv_macro} — {sv_borsa}"

        if "sv_scan_df_cache" in st.session_state:
            df_sv_sc = st.session_state["sv_scan_df_cache"].copy()
            if not df_sv_sc.empty:
                if sv_sc_solo_bull:
                    df_sv_sc = df_sv_sc[df_sv_sc["Cat_Code"].isin(["ACCUMULO", "ASSORBIMENTO"])].copy()

                df_sv_sc["_abs"] = df_sv_sc["Distanza %"].abs()
                df_sv_sc = df_sv_sc.sort_values(by="_abs", ascending=True).drop(columns=["_abs", "Cat_Code"]).reset_index(drop=True)

                st.success(f"✅ Trovati **{len(df_sv_sc)} POC Vergini** entro ±{sv_sc_tol}% ({st.session_state.get('sv_scan_lbl_cache', '')}). Clicca su una riga per aprire il grafico 60 FPS!")
                ev_sv_sc = st.dataframe(
                    df_sv_sc,
                    use_container_width=True,
                    hide_index=True,
                    on_select="rerun",
                    selection_mode="single-row",
                    key="sv_scanner_table_interattiva"
                )

                sel_sv_r = ev_sv_sc.get("selection", {}).get("rows", []) if isinstance(ev_sv_sc, dict) else getattr(ev_sv_sc.selection, "rows", [])
                if len(sel_sv_r) > 0 and sel_sv_r[0] < len(df_sv_sc):
                    tk_jump_sv = str(df_sv_sc.iloc[sel_sv_r[0]]["Ticker"])
                    st.markdown(f"**🎯 Titolo selezionato:** `{tk_jump_sv}`")
                    col_j1, col_j2 = st.columns(2)
                    with col_j1:
                        def _load_in_tab1(s_t=tk_jump_sv):
                            st.session_state["sv_vp_tk_in"] = s_t
                            st.session_state["auto_run_sv_single"] = True
                        st.button(f"📊 Apri {tk_jump_sv} nella Scheda 1 (Grafico 60 FPS & Piano)", type="primary", use_container_width=True, on_click=_load_in_tab1, key="btn_sv_load_t1")
                    with col_j2:
                        def _load_in_tvpro(s_t=tk_jump_sv):
                            st.session_state["tv_test_tk"] = s_t
                            naviga_a("🧪 TradingView Pro")
                        st.button(f"🧪 Apri {tk_jump_sv} su TradingView Pro", use_container_width=True, on_click=_load_in_tvpro, key="btn_sv_load_tv")
            else:
                st.info(f"Nessun POC Vergine trovato entro ±{sv_sc_tol}% in questo paniere. Prova ad allargare la tolleranza (es. 4.0%–5.0%).")

# ==============================================================================
# MODULO: AMPIEZZA DI MERCATO 52-WEEK HIGH-LOW (HIGN - LOWN)
# ==============================================================================
if scelta_modulo == "📶 Ampiezza 52W High-Low (HIGN-LOWN)":

    st.subheader("📶 Ampiezza di Mercato 52-Week High-Low (`HIGN - LOWN` & Divergenze)")

    with st.expander("📖 Guida Operativa Completa: A Cosa Serve HIGN-LOWN, Come Leggerlo e Come Usarlo nel Trading", expanded=True):
        st.markdown("""
        ### 🎯 A cosa serve questo studio nel tuo Arsenale Quantitativo?
        Gli indici principali (come **S&P 500**, **NASDAQ 100** o **FTSE MIB**) sono ponderati per capitalizzazione: spesso bastano 5 o 10 titoli giganteschi a far salire l'indice mentre centinaia di altre aziende stanno già scendendo.

        L'indicatore **52-Week High-Low (`HIGN - LOWN`)** funziona come una **radiografia interna del listino**: misura la **reale partecipazione** del mercato calcolando ogni giorno la differenza netta tra quante azioni hanno toccato un **nuovo massimo a 52 settimane (252 sedute)** e quante hanno segnato un **nuovo minimo a 52 settimane**:

        $$\\text{HIGN - LOWN} = \\text{Titoli a Nuovo Massimo (52W)} - \\text{Titoli a Nuovo Minimo (52W)}$$

        ---

        ### 📊 Come leggere il Grafico e i Valori
        * **🟢 Sopra la Linea dello Zero (`> 0`):** I titoli che segnano nuovi massimi superano quelli sui nuovi minimi. Il rialzo dell'indice è sano, diffuso e sostenuto dalla maggioranza delle azioni.
        * **🔴 Sotto la Linea dello Zero (`< 0`):** Prevalgono i titoli che aggiornano i minimi annuali. Indica debolezza strutturale interna, anche se l'indice generale sembra ancora reggere.
        * **🚨 Zone Estreme di Capitolazione (`≤ 5° Percentile Storico`):** Quando l'indicatore sprofonda su valori estremamente negativi (es. `-150` / `-300` sul NYSE o sotto la linea tratteggiata verde nel grafico), quasi tutto il listino è in ipervenduto. Storicamente queste aree coincidono con **fasi di capitolazione** ed esaurimento della spinta ribassista, utilizzate per cercare rimbalzi o accumuli.
        * **🔥 Espansione Estrema (`≥ 95° Percentile Storico`):** Partecipazione euforica su tutto il listino; conferma la forza del trend primario ma avvisa che il mercato è molto esteso nel breve periodo.

        ---

        ### 🧠 Come usarlo operativamente (3 Regole Pratiche)
        1. **Conferma del Trend (Filtro Long):** Se l'indice sale e la media mobile di `HIGN - LOWN` resta stabilmente sopra lo zero, hai il via libera per strategie **Trend-Following / Breakout** (es. *Breakout Swing & Higher Low* o *Scanner 8-Pilastri*).
        2. **Allarme Divergenza Ribassista (Difesa):** Se l'indice principale segna nuovi massimi ma `HIGN - LOWN` scende o diventa negativo, il rialzo è trainato solo da pochi titoli. In questa fase **riduci la leva**, stringi gli stop o cerca coperture.
        3. **Caccia ai Rimbalzi da Panico (Mean-Reversion):** Quando `HIGN - LOWN` entra nella **fascia verde di capitolazione (≤ 5° percentile)** e inizia a risalire (incrociando al rialzo la sua media mobile gialla), attiva gli scanner *Mean-Reversion* (es. *Radar POC & Audit AI*) per selezionare i titoli più forti dalla lista **Nuovi Minimi 52W**.
        """)

    hl_c1, hl_c2, hl_c3, hl_c4 = st.columns([1.2, 1.3, 1.0, 1.0])
    with hl_c1:
        hl_macro = st.selectbox("1️⃣ Macro Mercato:", list(GERARCHIA_MERCATI.keys()), index=0, key="hl_macro_sel")
    with hl_c2:
        hl_borse = list(GERARCHIA_MERCATI[hl_macro].keys())
        hl_borsa = st.selectbox("2️⃣ Borsa / Indice:", hl_borse, index=0, key=f"hl_borsa_{hl_macro}")
    with hl_c3:
        hl_caps = GERARCHIA_MERCATI[hl_macro][hl_borsa]
        hl_cap = st.selectbox("3️⃣ Capitalizzazione:", hl_caps, index=0, key=f"hl_cap_{hl_macro}_{hl_borsa}")
    with hl_c4:
        hl_per_map = {"1 Anno": "2y", "3 Anni": "4y", "5 Anni": "6y", "10 Anni": "11y"}
        hl_per_lbl = st.selectbox("4️⃣ Orizzonte Grafico:", list(hl_per_map.keys()), index=1, key="hl_per_sel")

    p_hl1, p_hl2, p_hl3 = st.columns([1.1, 1.1, 1.2])
    with p_hl1:
        hl_win_52w = st.number_input("Finestra Massimi/Minimi (Sedute):", min_value=50, max_value=300, value=252, step=10, key="hl_win_in")
    with p_hl2:
        hl_smooth = st.slider("Media Mobile Segnale (Giorni):", min_value=1, max_value=30, value=10, step=1, key="hl_ema_sl")
    with p_hl3:
        hl_max_tk = st.slider("Max Titoli Paniere:", min_value=30, max_value=500, value=150, step=20, key="hl_max_tk_sl")

    hl_tickers_str, hl_fonte = scarica_paniere_universale(hl_macro, hl_borsa, hl_cap)
    bench_hl = "BTC-USD" if "Crypto" in hl_macro else ("FTSEMIB.MI" if "Italia" in hl_macro else ("^STOXX50E" if "Europa" in hl_macro else "^GSPC"))
    st.caption(f"📌 **{hl_macro} — {hl_borsa}** | Benchmark: `{bench_hl}` | {hl_fonte}")

    @st.cache_data(ttl=1800, show_spinner=False)
    def _calcola_breadth_52w(tickers_tuple, bench_sym, per_dl, win_52w):
        lista_t = list(tickers_tuple)
        all_syms = list(dict.fromkeys(lista_t + [bench_sym]))
        raw_hl = yf.download(tickers=all_syms, period=per_dl, interval="1d", auto_adjust=False, progress=False)
        if raw_hl is None or raw_hl.empty or not isinstance(raw_hl.columns, pd.MultiIndex):
            return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

        highs_df = raw_hl["High"].copy()
        lows_df = raw_hl["Low"].copy()
        closes_df = raw_hl["Close"].copy()

        valid_cols = [c for c in lista_t if c in highs_df.columns and highs_df[c].dropna().shape[0] > win_52w + 20]
        if len(valid_cols) < 10:
            return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

        H = highs_df[valid_cols].ffill()
        L = lows_df[valid_cols].ffill()
        C = closes_df[valid_cols].ffill()

        # Nuovo massimo / minimo a 52 settimane (rispetto alle precedenti win_52w sedute)
        prev_52w_high = H.shift(1).rolling(win_52w, min_periods=max(50, win_52w // 2)).max()
        prev_52w_low = L.shift(1).rolling(win_52w, min_periods=max(50, win_52w // 2)).min()

        is_nh = (H >= prev_52w_high) & prev_52w_high.notna()
        is_nl = (L <= prev_52w_low) & prev_52w_low.notna()
        attivi = prev_52w_high.notna().sum(axis=1).replace(0, np.nan)

        nh_count = is_nh.sum(axis=1)
        nl_count = is_nl.sum(axis=1)
        net_hl = nh_count - nl_count
        net_hl_pct = ((nh_count - nl_count) / attivi) * 100.0

        bench_s = closes_df[bench_sym].reindex(net_hl.index).ffill() if bench_sym in closes_df.columns else pd.Series(np.nan, index=net_hl.index)

        df_serie = pd.DataFrame({
            "Bench": bench_s,
            "New_Highs": nh_count,
            "New_Lows": nl_count,
            "HIGN_LOWN": net_hl,
            "HIGN_LOWN_Pct": net_hl_pct,
            "Titoli_Attivi": attivi
        }).dropna(subset=["Titoli_Attivi"])

        # Taglia il periodo di warm-up iniziale
        df_serie = df_serie.iloc[win_52w:].copy()

        # Lista titoli che oggi hanno toccato un nuovo massimo o minimo a 52 settimane
        last_dt = df_serie.index[-1]
        nh_oggi = [tk for tk in valid_cols if bool(is_nh.loc[last_dt, tk])]
        nl_oggi = [tk for tk in valid_cols if bool(is_nl.loc[last_dt, tk])]

        rows_nh = []
        for tk in nh_oggi[:50]:
            p_now = float(C.loc[last_dt, tk])
            p_1m = float(C[tk].iloc[-22]) if len(C[tk].dropna()) >= 22 else p_now
            rows_nh.append({
                "Ticker": tk,
                "Descrizione": _ottieni_descrizione_ticker(tk),
                "Prezzo": round(p_now, 2),
                "Var. 1M %": round(((p_now / p_1m) - 1.0) * 100.0, 2)
            })

        rows_nl = []
        for tk in nl_oggi[:50]:
            p_now = float(C.loc[last_dt, tk])
            p_1m = float(C[tk].iloc[-22]) if len(C[tk].dropna()) >= 22 else p_now
            rows_nl.append({
                "Ticker": tk,
                "Descrizione": _ottieni_descrizione_ticker(tk),
                "Prezzo": round(p_now, 2),
                "Var. 1M %": round(((p_now / p_1m) - 1.0) * 100.0, 2)
            })

        return df_serie, pd.DataFrame(rows_nh), pd.DataFrame(rows_nl)

    if st.button("📶 Calcola Indicatore 52W High-Low (`HIGN - LOWN`)", type="primary", use_container_width=True, key="btn_run_hign_lown"):
        lista_hl_target = [t.strip().upper() for t in hl_tickers_str.split(",") if t.strip()][:hl_max_tk]
        with st.spinner(f"Elaborazione massimi/minimi a {hl_win_52w} sedute su {len(lista_hl_target)} titoli..."):
            df_hl_calc, df_nh_calc, df_nl_calc = _calcola_breadth_52w(tuple(lista_hl_target), bench_hl, hl_per_map[hl_per_lbl], int(hl_win_52w))

        if df_hl_calc.empty:
            st.error("❌ Dati storici insufficienti per calcolare la finestra a 52 settimane su questo paniere.")
            st.stop()

        st.session_state["hl_cache_data"] = {
            "df_hl": df_hl_calc,
            "df_nh": df_nh_calc,
            "df_nl": df_nl_calc,
            "borsa": hl_borsa,
            "bench": bench_hl,
            "smooth": int(hl_smooth)
        }

    # Legge i dati salvati in session_state così sopravvivono al clic sulla tabella
    if "hl_cache_data" in st.session_state and not st.session_state["hl_cache_data"]["df_hl"].empty:
        cache_hl = st.session_state["hl_cache_data"]
        df_hl = cache_hl["df_hl"].copy()
        df_nh_today = cache_hl["df_nh"].copy()
        df_nl_today = cache_hl["df_nl"].copy()
        borsa_saved = cache_hl["borsa"]
        bench_saved = cache_hl["bench"]
        smooth_saved = int(hl_smooth)

        df_hl["EMA_Signal"] = df_hl["HIGN_LOWN"].ewm(span=smooth_saved, adjust=False).mean()
        last_r = df_hl.iloc[-1]

        net_now = int(last_r["HIGN_LOWN"])
        nh_now = int(last_r["New_Highs"])
        nl_now = int(last_r["New_Lows"])
        net_pct_now = float(last_r["HIGN_LOWN_Pct"])
        ema_now = float(last_r["EMA_Signal"])
        p05_ext = float(np.percentile(df_hl["HIGN_LOWN"], 5))
        p95_ext = float(np.percentile(df_hl["HIGN_LOWN"], 95))

        # Controllo Divergenza rispetto all'Indice Benchmark (ultime 63 sedute)
        div_msg = "✅ Ampiezza allineata al trend dell'indice."
        if len(df_hl) >= 65 and df_hl["Bench"].notna().sum() >= 65:
            bench_63 = df_hl["Bench"].tail(63)
            hl_63 = df_hl["EMA_Signal"].tail(63)
            idx_vicino_max = float(bench_63.iloc[-1]) >= float(bench_63.max()) * 0.985
            breadth_in_calo = float(hl_63.iloc[-1]) < float(hl_63.max()) * 0.65 or float(hl_63.iloc[-1]) < 0
            if idx_vicino_max and breadth_in_calo:
                div_msg = "⚠️ **DIVERGENZA RIBASSISTA RILEVATA:** L'indice è vicino ai massimi a 3 mesi ma `HIGN-LOWN` si sta indebolendo (rialzo stretto)."
            elif float(bench_63.iloc[-1]) <= float(bench_63.min()) * 1.02 and float(hl_63.iloc[-1]) > float(hl_63.min()) * 1.3:
                div_msg = "🟢 **DIVERGENZA RIALZISTA RILEVATA:** L'indice testa i minimi ma diminuiscono i nuovi minimi a 52 settimane (assorbimento)."

        # Banner Stato Regime
        if net_now <= p05_ext:
            st.error(f"🚨 **ZONA CAPITOLAZIONE / IPERVENDUTO ESTREMO (`HIGN-LOWN = {net_now:+d}` | ≤ 5° Percentile `{p05_ext:.0f}`):** Forte pressione ribassista diffusa; area storica di esaurimento vendite.")
        elif net_now >= p95_ext:
            st.success(f"🔥 **ESPANSIONE RIALZISTA ESTREMA (`HIGN-LOWN = {net_now:+d}` | ≥ 95° Percentile `{p95_ext:.0f}`):** Partecipazione ampia e forte momentum su tutto il listino.")
        elif net_now > 0:
            st.success(f"🟢 **AMPIEZZA POSITIVA (`HIGN-LOWN = {net_now:+d}` | `{net_pct_now:+.1f}%` del paniere):** I nuovi massimi (`{nh_now}`) superano i nuovi minimi (`{nl_now}`).")
        else:
            st.warning(f"🔴 **AMPIEZZA NEGATIVA (`HIGN-LOWN = {net_now:+d}` | `{net_pct_now:+.1f}%` del paniere):** I nuovi minimi (`{nl_now}`) superano i nuovi massimi (`{nh_now}`).")

        st.info(div_msg)

        k1, k2, k3, k4 = st.columns(4)
        with k1:
            st.metric("📶 HIGN − LOWN Netto", f"{net_now:+d}", f"EMA({smooth_saved}g): {ema_now:+.1f} | {net_pct_now:+.1f}% paniere")
        with k2:
            st.metric("🟢 Nuovi Massimi 52W (HIGN)", f"{nh_now} titoli", f"Su {int(last_r['Titoli_Attivi'])} attivi")
        with k3:
            st.metric("🔴 Nuovi Minimi 52W (LOWN)", f"{nl_now} titoli", f"Soglia Panico 5° pct: {p05_ext:.0f}")
        with k4:
            st.metric("📏 Range Storico Estremo", f"{int(df_hl['HIGN_LOWN'].min()):+d} / {int(df_hl['HIGN_LOWN'].max()):+d}", "Min / Max periodo selezionato")

        # Grafico a 3 Pannelli Sincronizzati
        fig_hl = make_subplots(
            rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.055,
            row_heights=[0.36, 0.40, 0.24],
            subplot_titles=(
                f"1. Indice Benchmark ({bench_saved})",
                f"2. Indicatore Net New Highs − New Lows (`HIGN - LOWN`) + EMA({smooth_saved}) & Zone Estreme",
                "3. Scomposizione Componenti: Nuovi Massimi 52W (Verde) vs Nuovi Minimi 52W (Rosso)"
            )
        )

        fig_hl.add_trace(grp.Scatter(x=df_hl.index, y=df_hl["Bench"], mode="lines", name=bench_saved, line=dict(color="#38bdf8", width=2.0)), row=1, col=1)
        bar_colors = ["#22c55e" if v >= 0 else "#ef4444" for v in df_hl["HIGN_LOWN"]]
        fig_hl.add_trace(grp.Bar(x=df_hl.index, y=df_hl["HIGN_LOWN"], name="HIGN - LOWN", marker_color=bar_colors, opacity=0.75), row=2, col=1)
        fig_hl.add_trace(grp.Scatter(x=df_hl.index, y=df_hl["EMA_Signal"], mode="lines", name=f"EMA({smooth_saved})", line=dict(color="#facc15", width=2.0)), row=2, col=1)
        fig_hl.add_hrect(y0=float(df_hl["HIGN_LOWN"].min()), y1=p05_ext, fillcolor="rgba(34, 197, 94, 0.12)", line_width=0, row=2, col=1)
        fig_hl.add_hline(y=0, line_color="rgba(255,255,255,0.4)", line_width=1.2, row=2, col=1)
        fig_hl.add_hline(y=p05_ext, line_dash="dash", line_color="#22c55e", annotation_text=f"Zona Capitolazione ({p05_ext:.0f})", row=2, col=1)

        fig_hl.add_trace(grp.Scatter(x=df_hl.index, y=df_hl["New_Highs"], mode="lines", name="Nuovi Massimi 52W", line=dict(color="#22c55e", width=1.6), fill="tozeroy", fillcolor="rgba(34,197,94,0.12)"), row=3, col=1)
        fig_hl.add_trace(grp.Scatter(x=df_hl.index, y=-df_hl["New_Lows"], mode="lines", name="Nuovi Minimi 52W (-)", line=dict(color="#ef4444", width=1.6), fill="tozeroy", fillcolor="rgba(239,68,68,0.12)"), row=3, col=1)

        fig_hl.update_layout(
            template="plotly_dark", height=740, margin=dict(l=20, r=20, t=35, b=20),
            dragmode="pan", showlegend=True,
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        applica_crosshair_tv(fig_hl, hovermode="x", sync_all_x=True)
        st.plotly_chart(fig_hl, use_container_width=True, key="chart_hign_lown_breadth", config={"scrollZoom": True})

        # Riquadro Diagnosi Dinamica
        st.markdown("---")
        tot_att = int(last_r["Titoli_Attivi"])
        sopra_ema_hl = net_now > ema_now
        is_div_bear = "DIVERGENZA RIBASSISTA" in div_msg

        if net_now <= p05_ext:
            regime_html = (
                f"🚨 <b>1. Stato del Mercato (Capitolazione Estrema):</b> Su <b>{tot_att} titoli</b> analizzati in <b>{borsa_saved}</b>, "
                f"ben <b>{nl_now}</b> hanno toccato un nuovo minimo annuale contro soli <b>{nh_now}</b> sui massimi "
                f"(saldo netto <b>{net_now:+d}</b>, sotto la soglia critica del 5° percentile a <code>{p05_ext:.0f}</code>)."
            )
            azione_hl_html = (
                f"🟢 <b>2. Cosa Fare Ora (Finestra di Rimbalzo / Mean-Reversion):</b> Il saldo netto (<code>{net_now:+d}</code>) ha già iniziato a risalire sopra la sua EMA({smooth_saved}) (<code>{ema_now:+.1f}</code>). Seleziona i titoli dalla tabella <b>Nuovi Minimi 52W</b> o passa a <b>🎯 Radar POC &amp; Audit AI</b>."
                if sopra_ema_hl else
                f"⏳ <b>2. Cosa Fare Ora (Attendi la Svolta della Media Mobile):</b> La pressione in vendita è ancora attiva (saldo <code>{net_now:+d}</code> sotto la EMA({smooth_saved}) a <code>{ema_now:+.1f}</code>). Prepara la watchlist dalla tabella <b>Nuovi Minimi 52W</b> e attendi che l'istogramma risalga sopra la linea gialla."
            )
        elif is_div_bear:
            regime_html = (
                f"⚠️ <b>1. Stato del Mercato (Divergenza Ribassista Nascosta):</b> L'indice <b>{bench_saved}</b> quota vicino ai massimi a 3 mesi, ma l'ampiezza interna si sta restringendo (<code>HIGN-LOWN = {net_now:+d}</code>, EMA({smooth_saved}) = <code>{ema_now:+.1f}</code>, con <b>{nl_now}</b> titoli già sui nuovi minimi annuali)."
            )
            azione_hl_html = (
                f"🛡️ <b>2. Cosa Fare Ora (Difesa &amp; Selettività Estrema):</b> Il rialzo è sostenuto da pochi titoli guida mentre il resto del listino perde terreno. Stringi gli Stop Loss sulle posizioni aperte e limita gli eventuali acquisti ai leader presenti nella tabella <b>Nuovi Massimi 52W</b>."
            )
        elif net_now >= p95_ext:
            regime_html = (
                f"🔥 <b>1. Stato del Mercato (Euforia / Espansione Massima):</b> Partecipazione eccezionale su <b>{borsa_saved}</b>: <b>{nh_now} titoli</b> su {tot_att} hanno segnato un nuovo massimo a 52 settimane contro soli <b>{nl_now}</b> sui minimi (saldo <b>{net_now:+d}</b>, oltre il 95° percentile storico a <code>{p95_ext:.0f}</code>)."
            )
            azione_hl_html = (
                f"⚖️ <b>2. Cosa Fare Ora (Trend Forte ma Esteso):</b> Mantieni le posizioni in essere lasciando correre i profitti, ma per i nuovi ingressi attendi brevi ritracciamenti sui titoli della lista <b>Nuovi Massimi 52W</b>."
            )
        elif net_now > 0 and sopra_ema_hl:
            regime_html = (
                f"🟢 <b>1. Stato del Mercato (Trend Rialzista Sano e Diffuso):</b> I titoli sui nuovi massimi (<b>{nh_now}</b>) superano quelli sui nuovi minimi (<b>{nl_now}</b>) con saldo netto <b>{net_now:+d}</b> in crescita sopra la EMA({smooth_saved}) (<code>{ema_now:+.1f}</code>)."
            )
            azione_hl_html = (
                f"🚀 <b>2. Cosa Fare Ora (Via Libera a Breakout &amp; Trend-Following):</b> L'ampiezza conferma la solidità del mercato. Puoi operare sulle strategie di continuazione (<b>🚀 Breakout Swing &amp; Higher Low</b> e <b>🧭 Scanner Quantitativo 8-Pilastri</b>), selezionando i titoli dalla tabella <b>Nuovi Massimi 52W</b>."
            )
        else:
            regime_html = (
                f"🟡 <b>1. Stato del Mercato (Fase di Transizione / Debolezza Interna):</b> Saldo netto pari a <b>{net_now:+d}</b> ({nh_now} nuovi massimi vs {nl_now} nuovi minimi a 52 settimane; EMA({smooth_saved}) a <code>{ema_now:+.1f}</code>)."
            )
            azione_hl_html = (
                f"🧭 <b>2. Cosa Fare Ora (Operatività Selettiva):</b> Riduci la taglia delle posizioni (0.5%–0.75% di rischio) e lavora solo sui singoli titoli con confluenza volumetrica chiara su <b>TradingView Pro</b>."
            )

        st.markdown(f"""
        <div style='background: rgba(15, 23, 42, 0.88); border: 1px solid rgba(56, 189, 248, 0.40); border-radius: 14px; padding: 18px; line-height: 1.68; color: #e2e8f0; font-size: 14.5px; margin-bottom: 18px;'>
            <div style='font-size: 16px; font-weight: 700; color: #38bdf8; margin-bottom: 10px;'>
                🧭 Diagnosi Dinamica &amp; Piano Operativo — {borsa_saved} (Saldo HIGN-LOWN: {net_now:+d})
            </div>
            <p style='margin-bottom: 10px;'>• {regime_html}</p>
            <p style='margin-bottom: 0;'>• {azione_hl_html}</p>
        </div>
        """, unsafe_allow_html=True)

        # ======================================================================
        # TABELLE INTERATTIVE CON SALTO DIRETTO A TRADINGVIEW PRO
        # ======================================================================
        st.markdown("##### 📋 Titoli Protagonisti dell'Ultima Seduta *(Clicca sulla casella a sinistra di una riga per aprire TradingView Pro)*")
        t_col1, t_col2 = st.columns(2)

        with t_col1:
            st.markdown(f"**🟢 Nuovi Massimi a 52 Settimane ({len(df_nh_today)} titoli)**")
            if not df_nh_today.empty:
                df_nh_sorted = df_nh_today.sort_values(by="Var. 1M %", ascending=False).reset_index(drop=True)
                ev_nh = st.dataframe(
                    df_nh_sorted,
                    use_container_width=True,
                    hide_index=True,
                    height=300,
                    on_select="rerun",
                    selection_mode="single-row",
                    key="hl_table_nh_click"
                )
                sel_nh = ev_nh.get("selection", {}).get("rows", []) if isinstance(ev_nh, dict) else getattr(ev_nh.selection, "rows", [])
                if len(sel_nh) > 0 and sel_nh[0] < len(df_nh_sorted):
                    tk_jump_nh = str(df_nh_sorted.iloc[sel_nh[0]]["Ticker"])
                    st.session_state["tv_test_tk"] = tk_jump_nh
                    st.session_state["jump_to_modulo"] = "🧪 TradingView Pro"
                    st.rerun()
            else:
                st.info("Nessun nuovo massimo a 52 settimane nell'ultima seduta.")

        with t_col2:
            st.markdown(f"**🔴 Nuovi Minimi a 52 Settimane ({len(df_nl_today)} titoli)**")
            if not df_nl_today.empty:
                df_nl_sorted = df_nl_today.sort_values(by="Var. 1M %", ascending=True).reset_index(drop=True)
                ev_nl = st.dataframe(
                    df_nl_sorted,
                    use_container_width=True,
                    hide_index=True,
                    height=300,
                    on_select="rerun",
                    selection_mode="single-row",
                    key="hl_table_nl_click"
                )
                sel_nl = ev_nl.get("selection", {}).get("rows", []) if isinstance(ev_nl, dict) else getattr(ev_nl.selection, "rows", [])
                if len(sel_nl) > 0 and sel_nl[0] < len(df_nl_sorted):
                    tk_jump_nl = str(df_nl_sorted.iloc[sel_nl[0]]["Ticker"])
                    st.session_state["tv_test_tk"] = tk_jump_nl
                    st.session_state["jump_to_modulo"] = "🧪 TradingView Pro"
                    st.rerun()
            else:
                st.info("Nessun nuovo minimo a 52 settimane nell'ultima seduta.")

# ==============================================================================
# MODULO: GAP NEGATIVO & NUOVO MINIMO (WEEKLY EVENT STUDY + SCANNER MULTI-PANIERE)
# ==============================================================================
if scelta_modulo == "📉 Gap Negativo & Nuovo Minimo (Weekly)":

    st.subheader("📉 Gap Negativo & Nuovo Minimo (Weekly) — Event Study & Scanner Multi-Paniere")

    with st.expander("📖 Guida Operativa: Come Funziona e Come Leggere i 5 Grafici & lo Scanner", expanded=False):
        st.markdown("""
        ### 🎯 Obiettivo e Logica del Modulo
        * **Scheda 1 (Event Study Singolo Asset):** Analizza tutto lo storico settimanale di un indice, materia prima o azione per misurare la reazione statistica a `1 / 5 / 10 / 20 / 60 settimane` dopo un **Gap Negativo + Nuovo Minimo rolling**, verificandone la robustezza parametrica:
          * **📈 1. Prezzo (Log) con Segnali:** Linea del prezzo settimanale, puntini arancioni sui nuovi minimi a $N$ settimane e triangoli verdi sui segnali completi (`Gap Negativo + Nuovo Minimo`).
          * **📊 2. Event Study (`1 / 5 / 10 / 20 / 60 settimane`):** Mediana dei rendimenti futuri post-segnale con banda `10°–90° percentile`, confrontata con la baseline incondizionata di tutte le settimane.
          * **🎻 3. Distribuzioni Condizionate:** Violin/Box plot dei rendimenti successivi ai segnali rispetto al comportamento normale.
          * **🌡️ 4. Heatmap di Robustezza:** Verifica se l'edge rimane positivo cambiando la soglia del gap e la lunghezza della finestra dei minimi.
          * **⚠️ 5. Rischio Post-Segnale:** Distribuzione del Max Drawdown sofferto entro $H$ settimane dall'ingresso e correlazione di **Spearman**.
        * **Scheda 2 (Scanner Multi-Paniere Settimanale):** Scansiona interi listini (**USA**, **Italia FTSE MIB/Mid/Small Cap**, **Europa**, **Crypto**) per trovare i titoli che **nell'ultima settimana** (o nelle ultime 2–3 settimane) hanno registrato questa combinazione di capitolazione, calcolando subito il loro **Edge storico a +20 settimane**, il **Win Rate** e il controllo **Earnings**.
        """)

    tab_gw_singolo, tab_gw_scanner = st.tabs([
        "🔍 1. Event Study Singolo Asset (5 Grafici & Robustezza)",
        "🌐 2. Scanner Multi-Paniere Settimanale (USA / Italia / Europa / Crypto)"
    ])

    # ==========================================================================
    # SCHEDA 1: EVENT STUDY SINGOLO ASSET (5 GRAFICI & ROBUSTEZZA)
    # ==========================================================================
    with tab_gw_singolo:
        SCORCIATOIE_GAP_WK = {
            "🇺🇸 S&P 500 (^GSPC)": "^GSPC",
            "🇺🇸 Nasdaq 100 (^NDX)": "^NDX",
            "🇩🇪 DAX 40 (^GDAXI)": "^GDAXI",
            "🇮🇹 FTSE MIB (FTSEMIB.MI)": "FTSEMIB.MI",
            "🪙 Bitcoin (BTC-USD)": "BTC-USD",
            "🪙 Ethereum (ETH-USD)": "ETH-USD",
            "🇯🇵 Nikkei 225 (^N225)": "^N225",
            "🇭🇰 Hang Seng (^HSI)": "^HSI",
            "🥇 Oro (GC=F)": "GC=F",
            "🛢️ Petrolio WTI (CL=F)": "CL=F",
            "⚡ VIX (^VIX)": "^VIX",
        }

        sc_g1, sc_g2 = st.columns([1.6, 1.4])
        with sc_g1:
            preset_gap_lbl = st.selectbox("⚡ Scorciatoie Asset Rapidi:", list(SCORCIATOIE_GAP_WK.keys()), index=1, key="gap_wk_preset")
        with sc_g2:
            gap_tk_in = st.text_input("Oppure inserisci Ticker esatto:", value=SCORCIATOIE_GAP_WK[preset_gap_lbl], key=f"gap_wk_tk_{preset_gap_lbl}").strip().upper()

        gp_c1, gp_c2, gp_c3, gp_c4 = st.columns(4)
        with gp_c1:
            gap_soglia_pct = st.number_input(
                "Soglia Gap Negativo (%):",
                min_value=-15.0, max_value=-0.1, value=-1.0, step=0.25,
                help="Es. -1.0 significa che l'apertura del lunedì deve essere almeno 1% sotto la chiusura del venerdì precedente.",
                key="gap_wk_thresh"
            )
        with gp_c2:
            gap_win_weeks = st.slider(
                "Finestra Nuovo Minimo (Settimane):",
                min_value=10, max_value=156, value=52, step=4,
                help="52 settimane = Nuovo minimo annuale.",
                key="gap_wk_win"
            )
        with gp_c3:
            gap_orizz_focus = st.selectbox(
                "Orizzonte Focus Distribuzione & Rischio:",
                [1, 5, 10, 20, 60], index=3,
                format_func=lambda x: f"{x} Settimane",
                key="gap_wk_h_focus"
            )
        with gp_c4:
            gap_cooldown = st.slider(
                "Cooldown tra Segnali (Settimane):",
                min_value=1, max_value=12, value=2, step=1,
                help="Evita segnali duplicati in settimane consecutive.",
                key="gap_wk_cd"
            )

        if st.button("🚀 Esegui Analisi Weekly (Gap Negativo + Nuovo Minimo)", type="primary", use_container_width=True, key="btn_run_gap_wk") or st.session_state.pop("auto_run_gap_wk_single", False):
            with st.spinner(f"Download storico massimo settimanale e calcolo Event Study per {gap_tk_in}..."):
                df_w = yf.download(tickers=gap_tk_in, period="max", interval="1wk", auto_adjust=False, multi_level_index=False, progress=False)

            if df_w is None or df_w.empty or len(df_w) < int(gap_win_weeks) + 65:
                st.error("❌ Dati storici settimanali insufficienti per questo asset.")
            else:
                df_w.columns = [str(c).strip() for c in df_w.columns]
                df_w = df_w.dropna(subset=["Open", "High", "Low", "Close"]).copy()
                df_w.index = pd.to_datetime(df_w.index).tz_localize(None)

                o_w = df_w["Open"].astype(float)
                h_w = df_w["High"].astype(float)
                l_w = df_w["Low"].astype(float)
                c_w = df_w["Close"].astype(float)

                prev_close = c_w.shift(1)
                gap_pct_s = ((o_w - prev_close) / prev_close) * 100.0

                prev_min_n = l_w.shift(1).rolling(int(gap_win_weeks), min_periods=max(10, int(gap_win_weeks) // 2)).min()
                is_new_low = (l_w <= prev_min_n) & prev_min_n.notna()
                is_gap_neg = gap_pct_s <= float(gap_soglia_pct)
                raw_sig = (is_new_low & is_gap_neg).values

                sig_indices = []
                last_sig_i = -999
                for i in range(int(gap_win_weeks), len(df_w) - 1):
                    if raw_sig[i] and (i - last_sig_i) >= int(gap_cooldown):
                        sig_indices.append(i)
                        last_sig_i = i

                if len(sig_indices) < 3:
                    st.warning(f"⚠️ Trovati solo **{len(sig_indices)} segnali** con Gap ≤ `{gap_soglia_pct}%` e Nuovo Minimo a `{gap_win_weeks}` settimane. Prova a rendere la soglia del gap meno severa (es. `-0.5%`) o ridurre la finestra.")
                else:
                    orizzonti_wk = [1, 5, 10, 20, 60]
                    c_arr = c_w.values
                    l_arr = l_w.values
                    n_tot_w = len(c_arr)

                    ev_records = []
                    for idx_s in sig_indices:
                        p_entry = float(c_arr[idx_s])
                        rec = {
                            "Data": df_w.index[idx_s].strftime("%Y-%m-%d"),
                            "Prezzo Close": round(p_entry, 2),
                            "Gap Apertura %": round(float(gap_pct_s.iloc[idx_s]), 2)
                        }
                        for h in orizzonti_wk:
                            if idx_s + h < n_tot_w:
                                p_fut = float(c_arr[idx_s + h])
                                min_path = float(np.min(l_arr[idx_s + 1 : idx_s + h + 1]))
                                rec[f"Ret_{h}w"] = ((p_fut - p_entry) / p_entry) * 100.0
                                rec[f"MaxDD_{h}w"] = ((min_path - p_entry) / p_entry) * 100.0
                            else:
                                rec[f"Ret_{h}w"] = np.nan
                                rec[f"MaxDD_{h}w"] = np.nan
                        ev_records.append(rec)

                    df_ev_wk = pd.DataFrame(ev_records)

                    col_ret_f = f"Ret_{gap_orizz_focus}w"
                    col_dd_f = f"MaxDD_{gap_orizz_focus}w"
                    s_valid_f = df_ev_wk[col_ret_f].dropna()
                    s_dd_f = df_ev_wk[col_dd_f].dropna()

                    base_ret_f = (((c_w.shift(-gap_orizz_focus) - c_w) / c_w) * 100.0).dropna()
                    med_sig_f = float(s_valid_f.median()) if not s_valid_f.empty else 0.0
                    med_base_f = float(base_ret_f.median()) if not base_ret_f.empty else 0.0
                    wr_sig_f = float((s_valid_f > 0).mean() * 100.0) if not s_valid_f.empty else 0.0
                    _, pval_f = stats.ttest_1samp(s_valid_f, med_base_f) if len(s_valid_f) > 2 else (0.0, 1.0)

                    k1, k2, k3, k4 = st.columns(4)
                    with k1:
                        st.metric("🎯 Segnali Rilevati", f"{len(sig_indices)} eventi", f"Dal {df_w.index[0].strftime('%Y')} al {df_w.index[-1].strftime('%Y')}")
                    with k2:
                        st.metric(f"📈 Mediana +{gap_orizz_focus} Sett.", f"{med_sig_f:+.2f}%", f"Vs Baseline: {med_base_f:+.2f}% (Edge: {med_sig_f - med_base_f:+.2f}%)")
                    with k3:
                        st.metric(f"🏆 Win Rate +{gap_orizz_focus} Sett.", f"{wr_sig_f:.1f}%", f"p-value: {pval_f:.4f} ({'✅ Significativo' if pval_f < 0.05 else '⚪ Neutro'})")
                    with k4:
                        st.metric(f"⚠️ Max DD Mediano ({gap_orizz_focus}w)", f"{float(s_dd_f.median()):.2f}%" if not s_dd_f.empty else "N/D", f"Peggiore: {float(s_dd_f.min()):.2f}%" if not s_dd_f.empty else "")

                    # 1. Prezzo Weekly (Scala Log) con Segnali
                    st.markdown("##### 📈 1. Prezzo Settimanale (Scala Log) con Nuovi Minimi e Segnali (`Gap + Minimo`)")
                    fig_w1 = grp.Figure()
                    fig_w1.add_trace(grp.Scatter(x=df_w.index, y=c_w, mode="lines", name=f"{gap_tk_in} (Weekly)", line=dict(color="#38bdf8", width=1.8)))

                    df_nl_only = df_w[is_new_low]
                    fig_w1.add_trace(grp.Scatter(
                        x=df_nl_only.index, y=df_nl_only["Low"], mode="markers",
                        name=f"Nuovo Minimo {gap_win_weeks}w",
                        marker=dict(color="#f59e0b", size=5, opacity=0.65)
                    ))

                    df_sig_plot = df_w.iloc[sig_indices]
                    fig_w1.add_trace(grp.Scatter(
                        x=df_sig_plot.index, y=df_sig_plot["Low"] * 0.97, mode="markers",
                        name=f"⚡ SEGNALE (Gap ≤ {gap_soglia_pct}% + Min {gap_win_weeks}w)",
                        marker=dict(color="#22c55e", size=12, symbol="triangle-up", line=dict(color="white", width=1))
                    ))

                    fig_w1.update_layout(
                        template="plotly_dark", yaxis_type="log", height=440,
                        margin=dict(l=20, r=20, t=20, b=20), dragmode="pan",
                        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
                    )
                    applica_crosshair_tv(fig_w1, hovermode="x", sync_all_x=False)
                    st.plotly_chart(fig_w1, use_container_width=True, key="gap_wk_chart_price", config={"scrollZoom": True})

                    # 2. Event Study Multi-Orizzonte
                    st.markdown("##### 📊 2. Event Study Multi-Orizzonte (Mediana, Banda 10°–90° Pct & Baseline)")
                    med_sig_list, p10_list, p90_list, med_base_list, rows_es = [], [], [], [], []

                    for h in orizzonti_wk:
                        s_sig = df_ev_wk[f"Ret_{h}w"].dropna()
                        s_bas = (((c_w.shift(-h) - c_w) / c_w) * 100.0).dropna()

                        m_s = float(s_sig.median()) if not s_sig.empty else 0.0
                        m_b = float(s_bas.median()) if not s_bas.empty else 0.0
                        p10 = float(np.percentile(s_sig, 10)) if not s_sig.empty else 0.0
                        p90 = float(np.percentile(s_sig, 90)) if not s_sig.empty else 0.0
                        wr_h = float((s_sig > 0).mean() * 100.0) if not s_sig.empty else 0.0
                        _, pv_h = stats.ttest_1samp(s_sig, m_b) if len(s_sig) > 2 else (0.0, 1.0)

                        med_sig_list.append(m_s)
                        p10_list.append(p10)
                        p90_list.append(p90)
                        med_base_list.append(m_b)

                        rows_es.append({
                            "Orizzonte": f"+{h} Settimane",
                            "Eventi Validi": len(s_sig),
                            "Mediana Segnale %": round(m_s, 2),
                            "Mediana Baseline %": round(m_b, 2),
                            "Edge vs Baseline %": round(m_s - m_b, 2),
                            "Win Rate %": f"{wr_h:.1f}%",
                            "10° / 90° Pct": f"{p10:+.1f}% / {p90:+.1f}%",
                            "p-value": round(float(pv_h), 4)
                        })

                    es_c1, es_c2 = st.columns([1.2, 1.3])
                    with es_c1:
                        x_labels = [f"+{h}w" for h in orizzonti_wk]
                        fig_es = grp.Figure()
                        fig_es.add_trace(grp.Scatter(x=x_labels, y=p90_list, mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"))
                        fig_es.add_trace(grp.Scatter(x=x_labels, y=p10_list, mode="lines", line=dict(width=0), fill="tonexty", fillcolor="rgba(34, 197, 94, 0.16)", name="Banda 10°–90° Pct (Segnale)"))
                        fig_es.add_trace(grp.Scatter(x=x_labels, y=med_sig_list, mode="lines+markers", name="Mediana Post-Segnale", line=dict(color="#22c55e", width=2.8), marker=dict(size=8)))
                        fig_es.add_trace(grp.Scatter(x=x_labels, y=med_base_list, mode="lines+markers", name="Baseline Incondizionata", line=dict(color="#94a3b8", width=2.0, dash="dash"), marker=dict(size=7)))
                        fig_es.add_hline(y=0, line_color="rgba(255,255,255,0.25)", line_width=1)
                        fig_es.update_layout(template="plotly_dark", height=360, yaxis_title="Rendimento Futuro (%)", margin=dict(l=15, r=15, t=25, b=15), legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
                        st.plotly_chart(fig_es, use_container_width=True, key="gap_wk_chart_es")

                    with es_c2:
                        st.dataframe(pd.DataFrame(rows_es), use_container_width=True, hide_index=True, height=360)

                    # 3. Distribuzioni Condizionate & 4. Heatmap Robustezza
                    st.markdown("##### 🎻 3. Distribuzioni Condizionate (Violin Plot) & 🌡️ 4. Heatmap di Robustezza Parametrica")
                    d_col1, d_col2 = st.columns(2)

                    with d_col1:
                        fig_vio = grp.Figure()
                        fig_vio.add_trace(grp.Violin(
                            y=base_ret_f, name="Baseline (Tutte le sett.)",
                            box_visible=True, meanline_visible=True,
                            fillcolor="rgba(148, 163, 184, 0.35)", line_color="#94a3b8"
                        ))
                        fig_vio.add_trace(grp.Violin(
                            y=s_valid_f, name=f"Post-Segnale (+{gap_orizz_focus}w)",
                            box_visible=True, meanline_visible=True,
                            fillcolor="rgba(34, 197, 94, 0.40)", line_color="#22c55e"
                        ))
                        fig_vio.add_hline(y=0, line_dash="dash", line_color="rgba(255,255,255,0.3)")
                        fig_vio.update_layout(
                            template="plotly_dark", height=380,
                            title=f"Distribuzione Rendimenti a +{gap_orizz_focus} Settimane",
                            yaxis_title="Rendimento (%)", margin=dict(l=15, r=15, t=40, b=15), showlegend=False
                        )
                        st.plotly_chart(fig_vio, use_container_width=True, key="gap_wk_violin")

                    with d_col2:
                        grid_gaps = [-0.5, -1.0, -1.5, -2.0, -3.0]
                        grid_wins = [13, 26, 52, 78, 104]
                        z_mat = np.full((len(grid_gaps), len(grid_wins)), np.nan)
                        txt_mat = np.empty((len(grid_gaps), len(grid_wins)), dtype=object)

                        fwd_focus_all = (((c_w.shift(-gap_orizz_focus) - c_w) / c_w) * 100.0).values
                        gap_arr = gap_pct_s.values

                        for r_i, g_th in enumerate(grid_gaps):
                            for c_i, w_len in enumerate(grid_wins):
                                p_min_w = l_w.shift(1).rolling(w_len, min_periods=max(8, w_len // 2)).min().values
                                mask_cell = (l_arr <= p_min_w) & (~np.isnan(p_min_w)) & (gap_arr <= g_th) & (~np.isnan(fwd_focus_all))
                                vals_cell = fwd_focus_all[mask_cell]
                                if len(vals_cell) >= 3:
                                    med_c = float(np.median(vals_cell))
                                    z_mat[r_i, c_i] = med_c
                                    txt_mat[r_i, c_i] = f"{med_c:+.1f}%\n(n={len(vals_cell)})"
                                else:
                                    txt_mat[r_i, c_i] = "n<3"

                        fig_hm_rob = grp.Figure(data=grp.Heatmap(
                            z=z_mat,
                            x=[f"{w}w" for w in grid_wins],
                            y=[f"Gap ≤ {g}%" for g in grid_gaps],
                            colorscale=[[0.0, "#ef4444"], [0.5, "#1e293b"], [1.0, "#22c55e"]],
                            zmid=0.0,
                            text=txt_mat,
                            texttemplate="%{text}",
                            textfont=dict(size=10, color="white")
                        ))
                        fig_hm_rob.update_layout(
                            template="plotly_dark", height=380,
                            title=f"Heatmap Robustezza: Mediana +{gap_orizz_focus}w (Soglia Gap vs Finestra Minimi)",
                            xaxis_title="Finestra Minimi (Settimane)",
                            margin=dict(l=15, r=15, t=40, b=15)
                        )
                        st.plotly_chart(fig_hm_rob, use_container_width=True, key="gap_wk_heatmap_rob")

                    # 5. Rischio Post-Segnale
                    st.markdown(f"##### ⚠️ 5. Rischio Post-Segnale (Entro +{gap_orizz_focus} Settimane) & Correlazione di Spearman")
                    df_risk_plot = df_ev_wk[[col_dd_f, col_ret_f, "Data"]].dropna()

                    if not df_risk_plot.empty:
                        r_col1, r_col2 = st.columns(2)
                        with r_col1:
                            fig_dd_h = grp.Figure(data=[grp.Histogram(
                                x=df_risk_plot[col_dd_f], nbinsx=20,
                                marker_color="#ef4444", opacity=0.78
                            )])
                            fig_dd_h.add_vline(x=float(df_risk_plot[col_dd_f].median()), line_dash="dash", line_color="#facc15", annotation_text=f"Mediana: {df_risk_plot[col_dd_f].median():.1f}%")
                            fig_dd_h.update_layout(
                                template="plotly_dark", height=340,
                                title=f"Distribuzione Max Drawdown entro +{gap_orizz_focus} Settimane",
                                xaxis_title="Max Drawdown dal Segnale (%)", yaxis_title="Frequenza",
                                margin=dict(l=15, r=15, t=40, b=15), showlegend=False
                            )
                            st.plotly_chart(fig_dd_h, use_container_width=True, key="gap_wk_dd_hist")

                        with r_col2:
                            rho_sp, pval_sp = stats.spearmanr(df_risk_plot[col_dd_f], df_risk_plot[col_ret_f]) if len(df_risk_plot) >= 4 else (0.0, 1.0)
                            fig_sc_sp = grp.Figure(data=[grp.Scatter(
                                x=df_risk_plot[col_dd_f],
                                y=df_risk_plot[col_ret_f],
                                mode="markers",
                                text=df_risk_plot["Data"],
                                marker=dict(
                                    size=9,
                                    color=["#22c55e" if v >= 0 else "#ef4444" for v in df_risk_plot[col_ret_f]]
                                ),
                                hovertemplate="Data: %{text}<br>Max DD: %{x:.1f}%<br>Rendimento Finale: %{y:+.1f}%<extra></extra>"
                            )])
                            fig_sc_sp.add_hline(y=0, line_dash="dash", line_color="rgba(255,255,255,0.3)")
                            fig_sc_sp.update_layout(
                                template="plotly_dark", height=340,
                                title=f"Max Drawdown vs Rendimento Finale (Spearman ρ = {rho_sp:.2f}, p = {pval_sp:.3f})",
                                xaxis_title="Max Drawdown Sofferto (%)", yaxis_title=f"Rendimento a +{gap_orizz_focus}w (%)",
                                margin=dict(l=15, r=15, t=40, b=15), showlegend=False
                            )
                            st.plotly_chart(fig_sc_sp, use_container_width=True, key="gap_wk_scatter_spearman")

                    with st.expander("📋 Registro Storico Completo di Tutti i Segnali Rilevati", expanded=False):
                        st.dataframe(df_ev_wk.iloc[::-1], use_container_width=True, hide_index=True)

    # ==========================================================================
    # SCHEDA 2: SCANNER MULTI-PANIERE SETTIMANALE (USA / ITALIA / EUROPA / CRYPTO)
    # ==========================================================================
    with tab_gw_scanner:
        st.markdown("##### 🌐 Scansiona interi listini per trovare i titoli che hanno appena chiuso con Gap Negativo + Nuovo Minimo")

        gw_m1, gw_m2, gw_m3 = st.columns(3)
        with gw_m1:
            gw_macro = st.selectbox("1️⃣ Macro Mercato:", list(GERARCHIA_MERCATI.keys()), index=0, key="gw_sc_macro")
        with gw_m2:
            gw_borse = list(GERARCHIA_MERCATI[gw_macro].keys())
            gw_borsa = st.selectbox("2️⃣ Borsa / Indice:", gw_borse, index=0, key=f"gw_sc_borsa_{gw_macro}")
        with gw_m3:
            gw_caps = GERARCHIA_MERCATI[gw_macro][gw_borsa]
            gw_cap = st.selectbox("3️⃣ Capitalizzazione:", gw_caps, index=0, key=f"gw_sc_cap_{gw_macro}_{gw_borsa}")

        gwp1, gwp2, gwp3, gwp4 = st.columns(4)
        with gwp1:
            gw_sc_gap = st.number_input("Soglia Gap Negativo (%):", min_value=-15.0, max_value=-0.1, value=-1.0, step=0.25, key="gw_sc_gap_in")
        with gwp2:
            gw_sc_win = st.slider("Finestra Minimo (Settimane):", min_value=13, max_value=104, value=52, step=13, key="gw_sc_win_sl")
        with gwp3:
            gw_sc_lookback = st.selectbox("Settimane Recenti da Controllare:", [1, 2, 3], index=0, format_func=lambda x: "Ultima settimana" if x == 1 else f"Ultime {x} settimane", key="gw_sc_lb_sel")
        with gwp4:
            gw_sc_max = st.slider("Max Titoli da Scansionare:", min_value=25, max_value=500, value=150, step=25, key="gw_sc_max_sl")

        gw_pan_str, gw_pan_lbl = scarica_paniere_universale(gw_macro, gw_borsa, gw_cap)
        st.caption(f"📌 **{gw_macro} — {gw_borsa} ({gw_cap})** | {gw_pan_lbl}")

        if st.button("🚀 Scansiona Paniere Settimanale (Gap Negativo + Nuovo Minimo)", type="primary", use_container_width=True, key="btn_run_gw_scanner"):
            lista_gw_target = [t.strip().upper() for t in gw_pan_str.split(",") if t.strip()][:gw_sc_max]
            if not lista_gw_target:
                st.error("❌ Nessun ticker trovato nel paniere selezionato.")
                st.stop()

            risultati_gw = []
            barra_gw = st.progress(0.0, text="Download candele settimanali e calcolo Event Study storico...")

            for i in range(0, len(lista_gw_target), 25):
                blocco = lista_gw_target[i : i + 25]
                barra_gw.progress(min(1.0, (i + len(blocco)) / len(lista_gw_target)), text=f"Analisi batch {i + 1}–{min(i + len(blocco), len(lista_gw_target))} di {len(lista_gw_target)}...")
                try:
                    raw_gw = yf.download(tickers=blocco, period="max", interval="1wk", group_by="ticker", auto_adjust=False, threads=False, progress=False)
                except Exception:
                    continue

                for tk_g in blocco:
                    try:
                        df_g = raw_gw[tk_g].dropna(subset=["Open", "High", "Low", "Close"]) if isinstance(raw_gw.columns, pd.MultiIndex) else raw_gw.dropna()
                        if len(df_g) < int(gw_sc_win) + 25:
                            continue

                        df_g.index = pd.to_datetime(df_g.index).tz_localize(None)
                        o_g = df_g["Open"].astype(float)
                        l_g = df_g["Low"].astype(float)
                        c_g = df_g["Close"].astype(float)

                        gap_s = ((o_g - c_g.shift(1)) / c_g.shift(1)) * 100.0
                        prev_min_s = l_g.shift(1).rolling(int(gw_sc_win), min_periods=max(10, int(gw_sc_win) // 2)).min()
                        sig_mask = (l_g <= prev_min_s) & prev_min_s.notna() & (gap_s <= float(gw_sc_gap))

                        ultime_k = sig_mask.tail(int(gw_sc_lookback))
                        if not bool(ultime_k.any()):
                            continue

                        dt_trigger = ultime_k[ultime_k].index[-1]
                        idx_trig = df_g.index.get_loc(dt_trigger)
                        gap_trig_val = float(gap_s.iloc[idx_trig])
                        p_now = float(c_g.iloc[-1])
                        dec_g = 4 if ("=X" in tk_g or ("-USD" in tk_g and p_now < 10)) else 2

                        fwd_20w = (((c_g.shift(-20) - c_g) / c_g) * 100.0)
                        storico_mask = sig_mask.iloc[:-20] & fwd_20w.iloc[:-20].notna()
                        vals_20w = fwd_20w.iloc[:-20][storico_mask]

                        n_ep = len(vals_20w)
                        med_20w = round(float(vals_20w.median()), 2) if n_ep >= 2 else None
                        wr_20w = f"{float((vals_20w > 0).mean() * 100.0):.0f}% ({n_ep} ev.)" if n_ep >= 2 else f"N/D ({n_ep} ev.)"

                        earn_info = "⚪ N/A"
                        if not any(x in tk_g for x in ["-USD", "=F", "=X", "^"]):
                            try:
                                ed_g = yf.Ticker(tk_g).get_earnings_dates(limit=4)
                                if ed_g is not None and not ed_g.empty:
                                    ed_i = pd.to_datetime(ed_g.index).tz_localize(None)
                                    fut = ed_i[ed_i >= pd.Timestamp.now().tz_localize(None)]
                                    if len(fut) > 0:
                                        gg_e = int((fut.min() - pd.Timestamp.now().tz_localize(None)).days)
                                        earn_info = f"🚨 {gg_e}g" if gg_e <= 14 else f"✅ {gg_e}g"
                            except Exception:
                                earn_info = "⚪ N/D"

                        risultati_gw.append({
                            "Ticker": tk_g,
                            "Descrizione": _ottieni_descrizione_ticker(tk_g),
                            "Data Segnale": pd.to_datetime(dt_trigger).strftime("%d/%m/%Y"),
                            "Prezzo Attuale": round(p_now, dec_g),
                            "Gap Settimana %": round(gap_trig_val, 2),
                            "Mediana Storica +20w %": med_20w,
                            "Win Rate Storico +20w": wr_20w,
                            "Earnings": earn_info
                        })
                    except Exception:
                        continue

            barra_gw.empty()
            st.session_state["gw_scanner_cache"] = pd.DataFrame(risultati_gw) if risultati_gw else pd.DataFrame()
            st.session_state["gw_scanner_lbl"] = f"{gw_macro} — {gw_borsa}"

        if "gw_scanner_cache" in st.session_state:
            df_gw_view = st.session_state["gw_scanner_cache"].copy()
            if not df_gw_view.empty:
                df_gw_view = df_gw_view.sort_values(by=["Mediana Storica +20w %", "Gap Settimana %"], ascending=[False, True], na_position="last").reset_index(drop=True)
                st.success(f"✅ Trovati **{len(df_gw_view)} titoli** con Gap Negativo + Nuovo Minimo ({st.session_state.get('gw_scanner_lbl', '')})!")
                st.caption("💡 Seleziona una riga per aprire il grafico su **TradingView Pro** oppure caricare il titolo nell'**Event Study Completo (Scheda 1)**.")

                ev_gw = st.dataframe(
                    df_gw_view,
                    use_container_width=True,
                    hide_index=True,
                    on_select="rerun",
                    selection_mode="single-row",
                    key="gw_tabella_interattiva"
                )

                sel_gw = ev_gw.get("selection", {}).get("rows", []) if isinstance(ev_gw, dict) else getattr(ev_gw.selection, "rows", [])
                idx_gw_sel = sel_gw[0] if (len(sel_gw) > 0 and sel_gw[0] < len(df_gw_view)) else 0
                riga_gw = df_gw_view.iloc[idx_gw_sel]
                tk_sel_gw = str(riga_gw["Ticker"])

                g_act1, g_act2, g_act3 = st.columns(3)
                with g_act1:
                    def _jump_gw_tv(s_tk=tk_sel_gw):
                        st.session_state["tv_test_tk"] = s_tk
                        st.session_state["jump_to_modulo"] = "🧪 TradingView Pro"
                    st.button(f"🧪 Apri {tk_sel_gw} su TradingView Pro", type="primary", use_container_width=True, on_click=_jump_gw_tv, key="btn_gw_tv")

                with g_act2:
                    def _load_gw_tab1(s_tk=tk_sel_gw):
                        st.session_state[f"gap_wk_tk_{preset_gap_lbl}"] = s_tk
                        st.session_state["auto_run_gap_wk_single"] = True
                    st.button(f"📊 Carica {tk_sel_gw} in Scheda 1 (5 Grafici)", use_container_width=True, on_click=_load_gw_tab1, key="btn_gw_t1")

                with g_act3:
                    if st.button("📲 Invia Segnali Settimanali su Telegram", use_container_width=True, key="btn_gw_tg"):
                        righe_tg_gw = [f"📉 <b>SCANNER WEEKLY: GAP NEGATIVO + NUOVO MINIMO ({st.session_state.get('gw_scanner_lbl', '')})</b>\n"]
                        for _, r_g in df_gw_view.head(8).iterrows():
                            tk_c = str(r_g["Ticker"]).replace(".MI", "").replace("-USD", "")
                            med_str = f"{r_g['Mediana Storica +20w %']:+.2f}%" if pd.notna(r_g["Mediana Storica +20w %"]) else "N/D"
                            righe_tg_gw.append(
                                f"• <b>#{tk_c}</b> ({r_g['Data Segnale']}) — Prz: <code>{r_g['Prezzo Attuale']}</code> | Gap: <code>{r_g['Gap Settimana %']}%</code>\n"
                                f"   ▪️ Edge +20w: <b>{med_str}</b> ({r_g['Win Rate Storico +20w']}) | Earnings: {r_g['Earnings']}"
                            )
                        if invia_messaggio_telegram_sbloccato(T_ID, "\n".join(righe_tg_gw)):
                            st.success("✅ Segnali settimanali inviati su Telegram!")
                        else:
                            st.error("❌ Invio fallito: verifica TELEGRAM_TOKEN.")
            else:
                st.info(f"Nessun titolo del paniere ha chiuso nelle ultime {gw_sc_lookback} settimane con Gap ≤ {gw_sc_gap}% e Nuovo Minimo a {gw_sc_win} settimane.")

# ==============================================================================
# MODULO: BRIEFING DOMENICALE v3.0 — MOTORE INTEGRALE 26 STUDI & DOSSIER TITOLI
# ==============================================================================
if scelta_modulo == "📰 Briefing Domenicale (Piano Settimanale)":
    from fpdf import FPDF
    from sklearn.ensemble import RandomForestClassifier

    st.subheader("📰 Briefing Domenicale v3.0 — Analisi Integrale Multi-Studio & Dossier Operativo")
    st.caption("Incrocia GARCH, Hurst, Random Forest AI, Ergodicità/Kelly, Shuffle Drift, Triple-POC, Swing-to-Swing VP, SMC, Gap Weekly, Aziende da Coma, Pairs Trading, Stagionalità e Calendario Macro 3 Stelle.")

    bd_c1, bd_c2, bd_c3, bd_c4 = st.columns([1.35, 0.85, 0.85, 0.95])
    with bd_c1:
        bd_mercati_scan = st.multiselect(
            "🌍 Panieri da analizzare per Lunedì:",
            [
                "🇺🇸 USA — NASDAQ 100",
                "🇺🇸 USA — S&P 500 (Top 60)",
                "🇮🇹 Italia — FTSE MIB",
                "🇪🇺 Europa — EURO STOXX 50",
                "🪙 Crypto — Top 25"
            ],
            default=["🇺🇸 USA — NASDAQ 100", "🇮🇹 Italia — FTSE MIB"],
            key="bd_mkt_sel"
        )
    with bd_c2:
        bd_capitale = st.number_input("Capitale (€/$):", min_value=1000, value=10000, step=500, key="bd_cap_in")
    with bd_c3:
        bd_rischio_pct = st.slider("Rischio/Trade %:", min_value=0.5, max_value=2.5, value=1.0, step=0.25, key="bd_risk_sl")
    with bd_c4:
        bd_top_n = st.slider("Top Titoli Dossier:", min_value=4, max_value=12, value=7, step=1, key="bd_topn_sl")

    def _pulisci_testo_pdf(testo):
        s = str(testo)
        sostituzioni = {
            "—": "-", "–": "-", "’": "'", "‘": "'", "“": '"', "”": '"',
            "•": "-", "→": "->", "≥": ">=", "≤": "<=", "€": "EUR", "≈": "~", "−": "-"
        }
        for k, v in sostituzioni.items():
            s = s.replace(k, v)
        return s.encode("latin-1", "ignore").decode("latin-1")

    def _crea_pdf_settimanale_v3(capitoli, dossier_titoli, df_agenda):
        pdf = FPDF()
        pdf.set_margins(left=12, top=12, right=12)
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()
        w_utile = pdf.epw

        # Header
        pdf.set_fill_color(15, 23, 42)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 13)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(w_utile, 9, _pulisci_testo_pdf("QUANTANALISYS PRO - DOSSIER OPERATIVO SETTIMANALE (26 STUDI)"), fill=True)

        pdf.set_text_color(80, 80, 80)
        pdf.set_font("Helvetica", "I", 9.5)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(w_utile, 6, _pulisci_testo_pdf(f"Elaborato il {pd.Timestamp.now().strftime('%d/%m/%Y alle %H:%M')} | Guida Operativa per la Settimana di Borsa"))
        pdf.ln(4)

        # Capitoli Strategici
        for titolo_cap, corpo_cap in capitoli:
            pdf.set_text_color(15, 23, 42)
            pdf.set_font("Helvetica", "B", 11)
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(w_utile, 7, _pulisci_testo_pdf(titolo_cap))
            pdf.set_draw_color(56, 189, 248)
            y_line = pdf.get_y()
            pdf.line(pdf.l_margin, y_line, pdf.w - pdf.r_margin, y_line)
            pdf.ln(2)

            pdf.set_text_color(30, 30, 30)
            pdf.set_font("Helvetica", "", 9.5)
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(w_utile, 5.2, _pulisci_testo_pdf(corpo_cap))
            pdf.ln(4)

        # Dossier Dettagliato Titolo per Titolo
        if dossier_titoli:
            pdf.add_page()
            pdf.set_fill_color(15, 23, 42)
            pdf.set_text_color(255, 255, 255)
            pdf.set_font("Helvetica", "B", 12)
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(w_utile, 8, _pulisci_testo_pdf("DOSSIER TITOLO PER TITOLO: PERCHE ENTRARE, STATISTICHE E LIVELLI"), fill=True)
            pdf.ln(3)

            for item in dossier_titoli:
                pdf.set_text_color(15, 23, 42)
                pdf.set_font("Helvetica", "B", 10.5)
                pdf.set_x(pdf.l_margin)
                pdf.multi_cell(w_utile, 6.5, _pulisci_testo_pdf(item["intestazione"]))

                pdf.set_text_color(30, 30, 30)
                pdf.set_font("Helvetica", "", 9.2)
                pdf.set_x(pdf.l_margin)
                pdf.multi_cell(w_utile, 5, _pulisci_testo_pdf(item["analisi_testo"]))
                pdf.ln(3)

        # Agenda Macro 3 Stelle
        if df_agenda is not None and not df_agenda.empty:
            pdf.set_text_color(15, 23, 42)
            pdf.set_font("Helvetica", "B", 11)
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(w_utile, 7, _pulisci_testo_pdf("AGENDA EVENTI MACRO AD ALTO IMPATTO (3 STELLE)"))
            pdf.set_font("Helvetica", "", 9)
            for _, r_ev in df_agenda.iterrows():
                riga_ev = (
                    f"- [{r_ev['Giorno']} {r_ev['Ora (IT)']}] {r_ev['Area / Valuta']} - "
                    f"{r_ev['Evento Macroeconomico (3 Stelle)']} (Prev: {r_ev['Previsto']} | Prec: {r_ev['Precedente']})"
                )
                pdf.set_x(pdf.l_margin)
                pdf.multi_cell(w_utile, 5, _pulisci_testo_pdf(riga_ev))

        return bytes(pdf.output())

    def _prob_random_forest_veloce(c_s, h_s, l_s, tr_s):
        try:
            if len(c_s) < 350:
                return 52.0
            atr_s = tr_s.rolling(14).mean()
            sma200_s = c_s.rolling(200).mean()
            dist_sma = ((c_s - sma200_s) / sma200_s) * 100.0
            ma50, sd50 = c_s.rolling(50).mean(), c_s.rolling(50).std().replace(0, 1e-6)
            z_s = (c_s - ma50) / sd50
            dc = c_s.diff()
            rsi_s = 100.0 - (100.0 / (1.0 + dc.where(dc > 0, 0).rolling(14).mean() / (-dc.where(dc < 0, 0)).rolling(14).mean().replace(0, 1e-5)))
            vol30 = np.log(c_s / c_s.shift(1)).rolling(30).std() * np.sqrt(252) * 100.0

            sig = ((c_s > h_s.rolling(20).max().shift(1)) | ((z_s <= -1.3) & (z_s.shift(1) > -1.3))).astype(int).to_numpy()
            ca, ha, la, atra = c_s.to_numpy(), h_s.to_numpy(), l_s.to_numpy(), atr_s.to_numpy()
            da, za, ra, va = dist_sma.to_numpy(), z_s.to_numpy(), rsi_s.to_numpy(), vol30.bfill().to_numpy()

            X_tr, y_tr = [], []
            for idx_i in range(205, len(ca) - 20):
                if sig[idx_i] == 1 and atra[idx_i] > 0 and not np.isnan(da[idx_i]):
                    ep = ca[idx_i]
                    sl_i, tp_i = ep - 1.5 * atra[idx_i], ep + 2.5 * atra[idx_i]
                    lbl = 0
                    for stp in range(1, 21):
                        if la[idx_i + stp] <= sl_i:
                            lbl = 0
                            break
                        if ha[idx_i + stp] >= tp_i:
                            lbl = 1
                            break
                    X_tr.append([da[idx_i], za[idx_i], ra[idx_i], va[idx_i]])
                    y_tr.append(lbl)
            if len(X_tr) >= 25 and len(set(y_tr)) == 2:
                clf = RandomForestClassifier(n_estimators=100, max_depth=3, random_state=42, class_weight="balanced")
                clf.fit(np.array(X_tr), np.array(y_tr))
                return round(float(clf.predict_proba(np.array([[da[-1], za[-1], ra[-1], va[-1]]]))[0, 1]) * 100.0, 1)
        except Exception:
            pass
        return 52.0

    def _scan_coppie_cointegrate():
        coppie_test = [("KO", "PEP"), ("V", "MA"), ("XOM", "CVX"), ("JPM", "BAC"), ("GLD", "SLV"), ("ISP.MI", "UCG.MI")]
        tks_p = list(dict.fromkeys([t for pair in coppie_test for t in pair]))
        trovate = []
        try:
            raw_p = yf.download(tickers=tks_p, period="2y", interval="1d", auto_adjust=True, progress=False)["Close"].ffill()
            for y_tk, x_tk in coppie_test:
                if y_tk not in raw_p.columns or x_tk not in raw_p.columns:
                    continue
                df_c = raw_p[[y_tk, x_tk]].dropna()
                if len(df_c) < 120:
                    continue
                ly, lx = np.log(df_c[y_tk].values), np.log(df_c[x_tk].values)
                beta, alpha = np.polyfit(lx, ly, 1)
                if beta <= 0:
                    continue
                sp = pd.Series(ly - (beta * lx + alpha))
                z_sp = float(((sp - sp.rolling(40).mean()) / sp.rolling(40).std().replace(0, 1e-6)).iloc[-1])
                if abs(z_sp) >= 1.8:
                    azione = f"LONG {y_tk} / SHORT {x_tk}" if z_sp <= -1.8 else f"SHORT {y_tk} / LONG {x_tk}"
                    trovate.append(f"{y_tk}/{x_tk} (Z={z_sp:+.2f} -> {azione})")
        except Exception:
            pass
        return trovate

    if st.button("🧠 Elabora Dossier Domenicale Completo (Tutti i 26 Studi + PDF)", type="primary", use_container_width=True, key="btn_gen_briefing_v3"):
        with st.spinner("1/5 Analisi Regime Macro (GJR-GARCH, Hurst, Nuvola YTD, Stagionalità T-Test, VIX/VVIX, HIGN-LOWN, RSP/SPY)..."):
            db_al, _, _ = gestisci_alert_cloud(azione="leggi")
            db_pf = carica_json_cloud("posizioni_z.json")
            tks_al = [str(v.get("Ticker", "")).upper() for v in db_al.values() if isinstance(v, dict) and v.get("Stato") == "ATTIVO"]
            tks_pf = [str(v.get("Ticker_Puro", "")).upper() for v in db_pf.values() if isinstance(v, dict) and v.get("Direzione") in ["LONG", "SHORT"]]
            macro_d, prezzi_live_map, df_set_h = carica_dati_home_live(tuple(dict.fromkeys(tks_al + tks_pf)))

            df_spx = yf.download("^GSPC", period="15y", interval="1d", auto_adjust=False, multi_level_index=False, progress=False)
            df_spx.columns = [str(c).strip() for c in df_spx.columns]
            c_spx = df_spx["Close"].astype(float).dropna()

            # GJR-GARCH S&P 500
            ret_spx_pct = 100.0 * np.log(c_spx / c_spx.shift(1)).dropna()
            res_g = arch_model(ret_spx_pct.tail(1260), p=1, o=1, q=1, vol="GARCH", dist="normal").fit(disp="off")
            cvol_spx = res_g.conditional_volatility * np.sqrt(252.0)
            vol_spx_now = float(cvol_spx.iloc[-1])
            vol_spx_pct = float((cvol_spx.tail(252) <= vol_spx_now).mean() * 100.0)

            # Hurst S&P 500
            lp_spx = np.log(c_spx.tail(126).values)
            lgs_spx = range(10, 35)
            h_spx = float(np.clip(np.polyfit(np.log(list(lgs_spx)), np.log([max(1e-8, float(np.std(lp_spx[lg:] - lp_spx[:-lg]))) for lg in lgs_spx]), 1)[0] * 2.0, 0.05, 0.95))

            # Stagionalità del mese prossimo / corrente (T-Test)
            m_rets_spx = c_spx.resample("ME").last().pct_change().dropna() * 100.0
            mese_target = int((pd.Timestamp.now() + pd.Timedelta(days=2)).month)
            s_mese = m_rets_spx[m_rets_spx.index.month == mese_target]
            stag_avg = float(s_mese.mean()) if not s_mese.empty else 0.0
            stag_wr = float((s_mese > 0).mean() * 100.0) if not s_mese.empty else 50.0
            _, pv_stag = stats.ttest_1samp(s_mese, 0.0) if len(s_mese) > 3 else (0.0, 1.0)

            # VIX / VVIX & RSP / SPY
            raw_vr = yf.download(["^VIX", "^VVIX", "RSP", "SPY"], period="6mo", interval="1d", auto_adjust=True, progress=False)["Close"].ffill()
            vix_now = float(raw_vr["^VIX"].iloc[-1]) if "^VIX" in raw_vr.columns else 18.0
            vvix_now = float(raw_vr["^VVIX"].iloc[-1]) if "^VVIX" in raw_vr.columns else 90.0
            vvix_up = float(raw_vr["^VVIX"].rolling(63).mean().iloc[-1] + 2 * raw_vr["^VVIX"].rolling(63).std().iloc[-1]) if "^VVIX" in raw_vr.columns else 110.0
            ratio_rs = (raw_vr["RSP"] / raw_vr["SPY"]).dropna() if ("RSP" in raw_vr.columns and "SPY" in raw_vr.columns) else pd.Series(dtype=float)
            rot_broad = bool(ratio_rs.iloc[-1] > ratio_rs.ewm(span=20).mean().iloc[-1]) if len(ratio_rs) > 20 else True
            hl_sp = macro_d.get("HL_SP500") or {"net": 0, "nh": 0, "nl": 0}
            hl_it = macro_d.get("HL_FTSEMIB") or {"net": 0, "nh": 0, "nl": 0}

        with st.spinner("2/5 Scansione Pairs Trading (Cointegrazione Engle-Granger) & Calendario Macro 3 Stelle..."):
            coppie_attive = _scan_coppie_cointegrate()
            df_cal_all = carica_calendario_macro_3stelle()
            oggi_ts = pd.Timestamp.now(tz="Europe/Rome").normalize()
            lun_next = oggi_ts + pd.Timedelta(days=(7 - oggi_ts.weekday()) % 7)
            ven_next = lun_next + pd.Timedelta(days=4)

            df_agenda_week = pd.DataFrame()
            if not df_cal_all.empty:
                dt_ord = pd.to_datetime(df_cal_all["Data_Ord"]).dt.tz_localize("Europe/Rome")
                sub_cal = df_cal_all[(dt_ord >= lun_next) & (dt_ord <= ven_next)].copy()
                if sub_cal.empty:
                    sub_cal = df_cal_all.copy()
                sub_cal["Giorno"] = sub_cal["Tab_Giorno"].str.replace("🔥 ", "").str.replace("📅 ", "")
                df_agenda_week = sub_cal[["Giorno", "Ora (IT)", "Area / Valuta", "Evento Macroeconomico (3 Stelle)", "Previsto", "Precedente"]].reset_index(drop=True)

        with st.spinner("3/5 Audit Completo sui Titoli (8-Pilastri, Random Forest AI, Ergodicità, Shuffle, Triple-POC, Swing VP, SMC, Gap Weekly, Coma, Fondamentali)..."):
            candidati_scan = []
            if "🇺🇸 USA — NASDAQ 100" in bd_mercati_scan:
                s_nq, _ = scarica_paniere_universale("🇺🇸 USA", "NASDAQ 100", "Large Cap (>10B)")
                candidati_scan.extend([t.strip() for t in s_nq.split(",") if t.strip()][:50])
            if "🇺🇸 USA — S&P 500 (Top 60)" in bd_mercati_scan:
                s_sp, _ = scarica_paniere_universale("🇺🇸 USA", "S&P 500", "Large Cap (>10B)")
                candidati_scan.extend([t.strip() for t in s_sp.split(",") if t.strip()][:60])
            if "🇮🇹 Italia — FTSE MIB" in bd_mercati_scan:
                s_it, _ = scarica_paniere_universale("🇮🇹 Italia (Borsa Italiana)", "FTSE MIB", "Large Cap (>10B)")
                candidati_scan.extend([t.strip() for t in s_it.split(",") if t.strip()][:40])
            if "🇪🇺 Europa — EURO STOXX 50" in bd_mercati_scan:
                s_eu, _ = scarica_paniere_universale("🇪🇺 Europa", "EURO STOXX 50", "Large Cap (>10B)")
                candidati_scan.extend([t.strip() for t in s_eu.split(",") if t.strip()][:35])
            if "🪙 Crypto — Top 25" in bd_mercati_scan:
                s_cr, _ = scarica_paniere_universale("🪙 Crypto", "TOTAL 1 & 2 (Top 30)", "Large Cap (>10B)")
                candidati_scan.extend([t.strip() for t in s_cr.split(",") if t.strip()][:25])

            candidati_scan = list(dict.fromkeys(candidati_scan))
            setup_trovati = []
            rischio_euro = float(bd_capitale) * (float(bd_rischio_pct) / 100.0)
            rng_mc = np.random.default_rng(seed=42)
            barra_bd = st.progress(0.0, text="Esecuzione simultanea degli studi sui titoli...")

            for i in range(0, len(candidati_scan), 25):
                blocco = candidati_scan[i:i + 25]
                barra_bd.progress(min(1.0, (i + len(blocco)) / max(1, len(candidati_scan))))
                try:
                    raw_b = yf.download(tickers=blocco, period="max", interval="1d", group_by="ticker", auto_adjust=False, threads=False, progress=False)
                except Exception:
                    continue

                for tk in blocco:
                    try:
                        df_t = raw_b[tk].dropna(subset=["Open", "High", "Low", "Close", "Volume"]) if isinstance(raw_b.columns, pd.MultiIndex) else raw_b.dropna()
                        if len(df_t) < 260:
                            continue

                        c_s = df_t["Close"].astype(float)
                        h_s = df_t["High"].astype(float)
                        l_s = df_t["Low"].astype(float)
                        o_s = df_t["Open"].astype(float)
                        v_s = df_t["Volume"].astype(float)
                        p_now = float(c_s.iloc[-1])
                        dec = 4 if ("-USD" in tk and p_now < 10) else 2

                        # Livelli Settimanali HTF (PWH / PWL)
                        df_wk = df_t.resample("W-FRI").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last"}).dropna()
                        pwh = float(df_wk["High"].iloc[-2]) if len(df_wk) >= 2 else float(h_s.tail(5).max())
                        pwl = float(df_wk["Low"].iloc[-2]) if len(df_wk) >= 2 else float(l_s.tail(5).min())

                        # Indicatori, Hurst, Ergodicità, Kelly, Shuffle Drift & VaR 5g
                        sma200 = float(c_s.rolling(200).mean().iloc[-1])
                        tr = pd.concat([h_s - l_s, (h_s - c_s.shift(1)).abs(), (l_s - c_s.shift(1)).abs()], axis=1).max(axis=1)
                        atr14 = float(tr.rolling(14).mean().bfill().iloc[-1])
                        rvol = float(v_s.iloc[-1] / max(1.0, v_s.tail(20).mean()))

                        lp_126 = np.log(c_s.tail(126).values)
                        lgs = range(10, 35)
                        hurst_v = float(np.clip(np.polyfit(np.log(list(lgs)), np.log([max(1e-8, float(np.std(lp_126[lg:] - lp_126[:-lg]))) for lg in lgs]), 1)[0] * 2.0, 0.05, 0.95))

                        lr_5y = np.log(c_s.tail(1260) / c_s.tail(1260).shift(1)).dropna().values
                        mu_a, var_a = float(np.mean(lr_5y)) * 252.0, (float(np.std(lr_5y)) ** 2) * 252.0
                        g_erg = (mu_a - 0.5 * var_a) * 100.0
                        erg_idx = round((g_erg / (mu_a * 100.0)), 2) if mu_a > 0 else 0.0
                        half_kelly = round(max(0.0, (mu_a / var_a) * 0.5), 2) if var_a > 0 else 0.0
                        _, pval_drift = stats.ttest_1samp(lr_5y, 0.0)

                        sim_5d = rng_mc.choice(lr_5y, size=(5, 500), replace=True)
                        var95_5d = float(np.percentile((np.exp(np.sum(sim_5d, axis=0)) - 1.0) * 100.0, 5))

                        # Drawdown & Severità
                        dd_s = ((c_s - h_s.cummax()) / h_s.cummax()) * 100.0
                        dd_now = float(dd_s.iloc[-1])

                        # Triple-POC
                        poc_st, _, _, _, _ = calc_vp(df_t, div=80)
                        poc_90, _, _, _, _ = calc_vp(df_t.tail(90), div=60)
                        dist_poc_st = ((p_now - poc_st) / poc_st * 100.0) if poc_st else 99.0

                        # Rilevamento Pattern dai Laboratori
                        segnali_attivi = []
                        spiegazioni_studio = []
                        punti_setup = 0
                        entry_op = p_now
                        sl_op = round(p_now - 1.5 * atr14, dec)
                        tp_op = round(p_now + 3.0 * atr14, dec)

                        # 1. Breakout Neckline + Marubozu
                        inv_res = rileva_inversione_doppio_minimo(df_t, lookback=90, soglia_corpo_pct=65.0)
                        if inv_res.get("valido", False):
                            segnali_attivi.append("🚀 Breakout Marubozu")
                            spiegazioni_studio.append(f"rottura della neckline a {inv_res['neckline']} con candela impulsiva Marubozu ({inv_res['corpo_candela_pct']}% corpo)")
                            punti_setup += 28
                            sl_op = inv_res["stop_loss"]
                            tp_op = inv_res["target_resistenza"]

                        # 2. Falling Wedge + Marubozu
                        wedge_res = rileva_wedge_e_marubozu(df_t, finestra=40, soglia_corpo_pct=70.0)
                        if wedge_res.get("breakout_marubozu", False):
                            segnali_attivi.append("📐 Breakout Falling Wedge")
                            spiegazioni_studio.append("uscita rialzista da compressione Falling Wedge confermata da candela piena")
                            punti_setup += 25

                        # 3. Smart Money CHoCH + Fib OTE 0.618-0.786
                        smc_res = rileva_choch_bos_fib(df_t, swing_order=5, lookback=160)
                        if smc_res.get("valido", False) and "IN ZONA ENTRY OTE" in smc_res.get("stato", ""):
                            segnali_attivi.append("📐 SMC Fib OTE (0.618)")
                            spiegazioni_studio.append(f"ritracciamento ideale nella Zona OTE di Fibonacci (0.618-0.786) dopo cambio struttura CHoCH")
                            punti_setup += 26
                            entry_op = round(smc_res["entry_ote"], dec)
                            sl_op = round(smc_res["sl_ote"], dec)
                            tp_op = round(smc_res["tp2"], dec)

                        # 4. Rimbalzo su POC Storico (±2.5%)
                        if abs(dist_poc_st) <= 2.5 and p_now >= float(c_s.iloc[-2]):
                            segnali_attivi.append("🎯 Test POC Storico")
                            spiegazioni_studio.append(f"appoggio millimetrico sul POC Storico ({poc_st:.{dec}f}, dist. {dist_poc_st:+.1f}%) con chiusura in rimbalzo")
                            punti_setup += 24

                        # 5. Swing-to-Swing VP (POC Vergine)
                        sh_r = argrelextrema(h_s.tail(252).values, np.greater_equal, order=6)[0]
                        sl_r = argrelextrema(l_s.tail(252).values, np.less_equal, order=6)[0]
                        if len(sh_r) >= 2 and len(sl_r) >= 2:
                            i0_l, i1_l = min(int(sl_r[-1]), int(sh_r[-1])), max(int(sl_r[-1]), int(sh_r[-1]))
                            if i1_l - i0_l >= 4 and i1_l < len(df_t.tail(252)) - 2:
                                poc_sw, _, _, _, _ = calc_vp(df_t.tail(252).iloc[i0_l : i1_l + 1], div=40)
                                if poc_sw and abs((p_now - poc_sw) / poc_sw * 100.0) <= 2.8:
                                    dopo_l = df_t.tail(252).iloc[i1_l + 1 : -1]
                                    if dopo_l.empty or not bool(((dopo_l["Low"] <= poc_sw) & (dopo_l["High"] >= poc_sw)).any()):
                                        segnali_attivi.append("📊 POC Vergine Swing")
                                        spiegazioni_studio.append(f"primo test di un POC Vergine di gamba swing ({poc_sw:.{dec}f}) mai violato prima")
                                        punti_setup += 22

                        # 6. Capitolazione Settimanale (Gap Negativo + Minimo 52W)
                        if len(df_wk) >= 55:
                            gap_w = ((float(df_wk["Open"].iloc[-1]) - float(df_wk["Close"].iloc[-2])) / float(df_wk["Close"].iloc[-2])) * 100.0
                            if gap_w <= -1.0 and float(df_wk["Low"].iloc[-1]) <= float(df_wk["Low"].iloc[-53:-1].min()):
                                segnali_attivi.append("📉 Capitolazione Weekly")
                                spiegazioni_studio.append(f"gap settimanale negativo ({gap_w:.1f}%) con nuovo minimo a 52 settimane (setup statistico di esaurimento vendite)")
                                punti_setup += 22

                        # 7. Azienda da Coma (>= 20Y in eccesso ribassista)
                        anni_st = len(df_t) / 252.0
                        z_now = float(((c_s - c_s.rolling(50).mean()) / c_s.rolling(50).std().replace(0, 1e-6)).iloc[-1])
                        if anni_st >= 20.0 and z_now <= -1.3:
                            segnali_attivi.append("💤 Azienda da Coma")
                            spiegazioni_studio.append(f"compounder secolare ({anni_st:.0f} anni di storico) in raro eccesso ribassista (Z-Score {z_now:.2f})")
                            punti_setup += 20

                        if not segnali_attivi:
                            continue

                        # Controllo Fondamentali & Anti-Gap Earnings (< 12g)
                        gg_earn = 999
                        earn_txt = "OK (Nessuna trimestrale <12g)"
                        fond_txt = "N/D"
                        fond_bonus = 0
                        if not tk.endswith("-USD"):
                            try:
                                tk_o = yf.Ticker(tk)
                                ed = tk_o.get_earnings_dates(limit=4)
                                if ed is not None and not ed.empty:
                                    fut = pd.to_datetime(ed.index).tz_localize(None)
                                    fut = fut[fut >= pd.Timestamp.now().tz_localize(None)]
                                    if len(fut) > 0:
                                        gg_earn = int((fut.min() - pd.Timestamp.now().tz_localize(None)).days)
                                        earn_txt = f"TRA {gg_earn}g!" if gg_earn <= 12 else f"Tra {gg_earn}gg"
                                info_f = tk_o.info if isinstance(tk_o.info, dict) else {}
                                fcf_v = float(info_f.get("freeCashflow") or 0)
                                rev_g = float(info_f.get("revenueGrowth") or 0) * 100.0
                                if fcf_v > 0:
                                    fond_bonus += 6
                                if rev_g > 0:
                                    fond_bonus += 4
                                fond_txt = f"FCF {'Positivo' if fcf_v > 0 else 'Negativo'} | Fatturato {rev_g:+.1f}%"
                            except Exception:
                                pass

                        if gg_earn <= 12:
                            continue

                        # Random Forest AI Probability sui candidati filtrati
                        prob_ai = _prob_random_forest_veloce(c_s, h_s, l_s, tr)

                        score_tot = 30 + punti_setup + fond_bonus
                        if prob_ai >= 58.0:
                            score_tot += 10
                        elif prob_ai >= 52.0:
                            score_tot += 5
                        if p_now > sma200:
                            score_tot += 8
                        if poc_90 and p_now >= poc_90:
                            score_tot += 5
                        if rvol >= 1.2:
                            score_tot += 5
                        if pval_drift < 0.05 and mu_a > 0:
                            score_tot += 5

                        score_tot = min(100, max(0, int(score_tot)))
                        dist_sl = max(0.01, entry_op - sl_op)
                        taglia_pz = round(rischio_euro / dist_sl, 2)
                        desc_tk = _ottieni_descrizione_ticker(tk)

                        setup_trovati.append({
                            "Ticker": tk,
                            "Descrizione": desc_tk,
                            "Score": score_tot,
                            "Setup": " + ".join(segnali_attivi[:2]),
                            "Prob. AI": f"{prob_ai:.0f}%",
                            "Entry / Trigger": round(entry_op, dec),
                            "Stop Loss": round(sl_op, dec),
                            "Take Profit": round(tp_op, dec),
                            "Taglia (Pz)": taglia_pz,
                            "Hurst": f"{hurst_v:.2f}",
                            "Ergodicità": f"{erg_idx:.2f}",
                            "VaR 5g": f"{var95_5d:.1f}%",
                            "Earnings": earn_txt,
                            "_inv_vol": 1.0 / max(0.08, np.sqrt(var_a)),
                            "_dossier_data": {
                                "tk": tk, "desc": desc_tk, "score": score_tot, "p_now": p_now, "dec": dec,
                                "segnali": segnali_attivi, "spiegazioni": spiegazioni_studio,
                                "prob_ai": prob_ai, "hurst": hurst_v, "erg": erg_idx, "kelly": half_kelly,
                                "pval_drift": pval_drift, "var95_5d": var95_5d, "dd_now": dd_now,
                                "pwh": pwh, "pwl": pwl, "poc_st": poc_st, "poc_90": poc_90,
                                "entry": entry_op, "sl": sl_op, "tp": tp_op, "taglia": taglia_pz,
                                "rvol": rvol, "fond_txt": fond_txt, "earn_txt": earn_txt
                            }
                        })
                    except Exception:
                        continue
            barra_bd.empty()

        with st.spinner("4/5 Costruzione Dossier Narrativo Titolo per Titolo & Piano Operativo Settimanale..."):
            dossier_lista = []
            if setup_trovati:
                df_all_s = pd.DataFrame(setup_trovati).sort_values(by="Score", ascending=False).head(int(bd_top_n)).reset_index(drop=True)
                tot_iv = float(df_all_s["_inv_vol"].sum())
                df_all_s["Peso RP %"] = (df_all_s["_inv_vol"] / tot_iv * 100.0).round(1)

                for idx_d, r_d in df_all_s.iterrows():
                    d = r_d["_dossier_data"]
                    peso_rp = float(r_d["Peso RP %"])
                    dec = d["dec"]
                    regime_h = "Trend-Following (favorisce continuazione/breakout)" if d["hurst"] > 0.54 else ("Mean-Reversion (favorisce rimbalzi dai supporti)" if d["hurst"] < 0.46 else "Misto/Transizione")
                    motivi_str = "; ".join(d["spiegazioni"])

                    if "Breakout" in d["segnali"][0] or "Falling Wedge" in d["segnali"][0]:
                        cosa_fare = f"Ingresso Long alla conferma sopra {d['entry']:.{dec}f} (o sulla rottura del massimo settimanale PWH a {d['pwh']:.{dec}f}) con volumi in aumento (RVOL attuale: {d['rvol']:.2f}x)."
                    elif "SMC" in d["segnali"][0]:
                        cosa_fare = f"Posiziona ordine limite Long nella Zona OTE di Fibonacci intorno a {d['entry']:.{dec}f}, proteggendo sotto il minimo strutturale a {d['sl']:.{dec}f}."
                    else:
                        cosa_fare = f"Attendi una candela giornaliera di conferma rialzista sopra {d['entry']:.{dec}f} per sfruttare il rimbalzo dal nodo volumetrico senza anticipare."

                    testo_scheda = (
                        f"1) PERCHE SOFFERMARSI SU QUESTO TITOLO: Rilevato {motivi_str}. "
                        f"Il modello Random Forest AI stima una probabilita di successo del {d['prob_ai']:.0f}%, supportata da fondamentali ({d['fond_txt']}) e calendario trimestrale pulito ({d['earn_txt']}).\n"
                        f"2) PROFILO STATISTICO & RISCHIO: Regime Hurst H={d['hurst']:.2f} ({regime_h}) | Indice di Ergodicita={d['erg']:.2f} (Half-Kelly {d['kelly']:.2f}x) | "
                        f"VaR 95% a 5 giorni={d['var95_5d']:.1f}% | Drawdown attuale dall'ATH={d['dd_now']:.1f}%.\n"
                        f"3) LIVELLI SETTIMANALI & PIANO OPERATIVO: Prezzo attuale {d['p_now']:.{dec}f} (Range scorsa settimana PWL/PWH: {d['pwl']:.{dec}f} - {d['pwh']:.{dec}f}). "
                        f"Azione: {cosa_fare} Stop Loss a {d['sl']:.{dec}f} | Take Profit a {d['tp']:.{dec}f} | Taglia: {d['taglia']} pz (Peso Risk-Parity: {peso_rp:.1f}%)."
                    )
                    dossier_lista.append({
                        "intestazione": f"#{idx_d + 1}  {d['tk']} — {d['desc']}  |  SCORE INTEGRATO: {d['score']}/100  |  PESO RISK-PARITY: {peso_rp:.1f}%",
                        "analisi_testo": testo_scheda
                    })

                df_setup_top = df_all_s.drop(columns=["_inv_vol", "_dossier_data"])
                df_setup_top["Peso RP %"] = df_setup_top["Peso RP %"].astype(str) + "%"
            else:
                df_setup_top = pd.DataFrame()

            # Capitolo 1: Strategia Generale della Settimana
            if vix_now >= 24 or (vvix_now >= vvix_up and vix_now < 20):
                postura_sett = "CAUTELA & SIZE RIDOTTE (50% della taglia standard): il mercato delle opzioni (VVIX) prezza possibili scossoni di volatilita."
            elif h_spx > 0.54 and hl_sp["net"] > 0 and rot_broad:
                postura_sett = "OFFENSIVA / TREND-FOLLOWING (100% taglia standard): S&P 500 persistente (H > 0.54), ampiezza 52W positiva e rotazione RSP/SPY attiva."
            else:
                postura_sett = "SELETTIVA / MEAN-REVERSION & STOCK PICKING (75% taglia standard): privilegia rimbalzi su POC e rotture confermate dai volumi."

            cap1_txt = (
                f"- POSTURA OPERATIVA CONSIGLIATA DA LUNEDI: {postura_sett}\n"
                f"- Modello GJR-GARCH (S&P 500): Volatilita annualizzata al {vol_spx_now:.1f}% ({vol_spx_pct:.0f}° percentile storico) | Esponente di Hurst S&P 500: H = {h_spx:.2f}.\n"
                f"- Volatilita Implicita: VIX a {vix_now:.2f} | VVIX a {vvix_now:.2f} (Banda sup. 3M: {vvix_up:.2f}).\n"
                f"- Ampiezza 52W (HIGN-LOWN): USA {hl_sp['net']:+d} (Max: {hl_sp['nh']} | Min: {hl_sp['nl']}) | Italia {hl_it['net']:+d} | Rotazione RSP/SPY: {'Sana/Diffusa' if rot_broad else 'Concentrata sulle Mega-Cap'}.\n"
                f"- Stagionalita Storica (T-Test S&P 500): rendimento medio storico del periodo {stag_avg:+.2f}% (Win Rate: {stag_wr:.0f}%, p-value={pv_stag:.3f})."
            )

            # Capitolo 2: Flussi Settoriali & Pairs Trading Market Neutral
            top_sec = ", ".join([f"{r['Ticker']} ({r['Settore']}, Score {int(r['Score'])}/100)" for _, r in df_set_h.head(3).iterrows()]) if not df_set_h.empty else "N/D"
            bot_sec = ", ".join([f"{r['Ticker']} ({r['Settore']}, Score {int(r['Score'])}/100)" for _, r in df_set_h.tail(2).iterrows()]) if not df_set_h.empty else "N/D"
            pairs_txt = "; ".join(coppie_attive) if coppie_attive else "Nessuna coppia istituzionale oltre soglia |Z| >= 1.8 al momento."
            cap2_txt = (
                f"- Settori Leader (dove concentrare gli acquisti Long): {top_sec}.\n"
                f"- Settori Deboli (da evitare o usare per coperture): {bot_sec}.\n"
                f"- Opportunita Arbitraggio Pairs Trading (Cointegrazione): {pairs_txt}"
            )

            # Capitolo 3: Cronoprogramma Operativo Lunedì -> Venerdì
            giorni_sett = ["Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì"]
            righe_gg = []
            for g_n in giorni_sett:
                ev_g = df_agenda_week[df_agenda_week["Giorno"].str.contains(g_n, case=False, na=False)] if not df_agenda_week.empty else pd.DataFrame()
                if not ev_g.empty:
                    ev_str = "; ".join([f"{r['Ora (IT)']} {r['Area / Valuta']} - {r['Evento Macroeconomico (3 Stelle)']}" for _, r in ev_g.iterrows()])
                    righe_gg.append(
                        f"- {g_n.upper()} [EVENTO MACRO 3 STELLE]: {ev_str}.\n"
                        f"  Piano d'Azione: Sospendi nuovi ingressi 30 minuti prima del dato; se hai posizioni in guadagno dai titoli in Dossier, alza lo Stop Loss in pari prima dell'annuncio."
                    )
                else:
                    if g_n == "Lunedì":
                        righe_gg.append("- LUNEDI [APERTURA]: Nessun dato 3 Stelle. Monitora i primi 60 minuti: se i titoli in Dossier confermano i livelli di Entry senza gap eccessivi, imposta gli ordini con protezioni.")
                    elif g_n == "Venerdì":
                        righe_gg.append("- VENERDI [CHIUSURA]: Finestra priva di eventi 3 Stelle. Valuta prese di profitto parziali sui target raggiunti per evitare il rischio gap del weekend.")
                    else:
                        righe_gg.append(f"- {g_n.upper()} [GIORNATA PULITA]: Assenza di dati macro 3 Stelle. Finestra ideale per eseguire gli ingressi sui titoli del Dossier al verificarsi dei trigger.")
            cap3_txt = "\n".join(righe_gg)

            # Capitolo 4: Portafoglio Live & Alert
            cap4_txt = (
                f"- Portafoglio Live: {len(tks_pf)} posizioni aperte ({', '.join(tks_pf) if tks_pf else 'nessuna'}). Controlla nel modulo Portafoglio Live la matrice di correlazione prima di aggiungere nuovi titoli.\n"
                f"- Alert Geometrici & Prezzo Attivi: {len(tks_al)} alert monitorati nel cloud ({', '.join(dict.fromkeys(tks_al)) if tks_al else 'nessuno'})."
            )

            capitoli_report = [
                ("1. POSTURA STRATEGICA & METEO DEI MERCATI (GARCH, HURST, VIX/VVIX, BREADTH)", cap1_txt),
                ("2. FLUSSI SETTORIALI & ARBITRAGGIO PAIRS TRADING", cap2_txt),
                ("3. CRONOPROGRAMMA OPERATIVO LUNEDI -> VENERDI (EVENTI MACRO 3 STELLE)", cap3_txt),
                ("4. GESTIONE RISCHIO PORTAFOGLIO LIVE & ALERT CLOUD", cap4_txt),
            ]

            pdf_bytes = _crea_pdf_settimanale_v3(capitoli_report, dossier_lista, df_agenda_week)
            st.session_state["briefing_dom_v3_cache"] = {
                "capitoli": capitoli_report,
                "dossier": dossier_lista,
                "df_setup": df_setup_top,
                "df_agenda": df_agenda_week,
                "pdf_bytes": pdf_bytes
            }

    if "briefing_dom_v3_cache" in st.session_state:
        b_data = st.session_state["briefing_dom_v3_cache"]

        dl_c1, dl_c2 = st.columns(2)
        with dl_c1:
            st.download_button(
                label="📥 Scarica Dossier Domenicale Completo (PDF)",
                data=b_data["pdf_bytes"],
                file_name=f"Dossier_Domenicale_26Studi_{pd.Timestamp.now().strftime('%Y_%m_%d')}.pdf",
                mime="application/pdf",
                type="primary",
                use_container_width=True
            )
        with dl_c2:
            if st.button("📲 Invia Sintesi & Top Titoli su Telegram", use_container_width=True, key="btn_bd_send_tg_v3"):
                righe_tg = ["📰 <b>DOSSIER DOMENICALE INTEGRALE (26 STUDI)</b>\n"]
                for tit_c, body_c in b_data["capitoli"][:3]:
                    righe_tg.append(f"<b>{tit_c}</b>\n{body_c}\n")
                if b_data["dossier"]:
                    righe_tg.append("🎯 <b>TOP TITOLI SU CUI SOFFERMARSI DA LUNEDI:</b>")
                    for item_d in b_data["dossier"][:4]:
                        righe_tg.append(f"• <b>{item_d['intestazione']}</b>")
                if invia_messaggio_telegram_sbloccato(T_ID, "\n".join(righe_tg)[:4000]):
                    st.success("✅ Dossier Domenicale inviato su Telegram!")
                else:
                    st.error("❌ Invio fallito: verifica TELEGRAM_TOKEN.")

        st.markdown("---")
        for tit_c, body_c in b_data["capitoli"]:
            with st.container(border=True):
                st.markdown(f"#### {tit_c}")
                st.text(body_c)

        if b_data["dossier"]:
            st.markdown("### 📑 Dossier Individuale: Su Quali Titoli Soffermarsi e Cosa Fare da Lunedì")
            for item_d in b_data["dossier"]:
                with st.container(border=True):
                    st.markdown(f"##### {item_d['intestazione']}")
                    st.text(item_d["analisi_testo"])

        if not b_data["df_setup"].empty:
            st.markdown("#### 📊 Tabella Riepilogativa & Salto Rapido a TradingView Pro")
            ev_bd = st.dataframe(
                b_data["df_setup"],
                use_container_width=True,
                hide_index=True,
                on_select="rerun",
                selection_mode="single-row",
                key="bd_table_setup_v3"
            )
            sel_bd = ev_bd.get("selection", {}).get("rows", []) if isinstance(ev_bd, dict) else getattr(ev_bd.selection, "rows", [])
            if len(sel_bd) > 0 and sel_bd[0] < len(b_data["df_setup"]):
                tk_jump_bd = str(b_data["df_setup"].iloc[sel_bd[0]]["Ticker"])
                st.session_state["tv_test_tk"] = tk_jump_bd
                naviga_a("🧪 TradingView Pro")
                st.rerun()

        if not b_data["df_agenda"].empty:
            st.markdown("#### 📅 Calendario Eventi Macroeconomici 3 Stelle (Lunedì → Venerdì)")
            st.dataframe(b_data["df_agenda"], use_container_width=True, hide_index=True)

# ==============================================================================
# MODULO: IN CHE MESE UN ASSET FA IL SUO MASSIMO DELL'ANNO E POI RITRACCIA?
# ==============================================================================
if scelta_modulo == "🏔️ Picchi Annuali & Rendimenti Forward":

    st.subheader("🏔️ In che mese un ASSET fa il suo massimo dell'anno e poi ritraccia?")

    with st.expander("📖 Guida Dettagliata: Cosa Analizza Questo Studio, Come Leggere i 3 Grafici & Regole Operative", expanded=True):
        st.markdown("""
        ### 🎯 A cosa serve questo studio nel tuo Arsenale Quantitativo?
        Molti trader comprano un asset forte nel momento sbagliato dell'anno, restando intrappolati nel ritracciamento stagionale successivo. Questo modulo risponde a **due domande operative fondamentali**:
        1. **Quando prendere profitto o stringere gli stop?** Identifica in quali mesi dell'anno solare l'asset tende a toccare il **massimo intraday dell'anno** e quanto ritraccia mediamente da quel picco fino al 31 dicembre.
        2. **Qual è il miglior orizzonte di detenzione (`Holding Period`)?** Misura la distribuzione statistica dei rendimenti futuri (*Forward Returns*) a **1 Settimana, 1 Mese, 3 Mesi, 6 Mesi e 12 Mesi**.

        ---

        ### 📊 Come leggere i 3 Grafici
        * **📈 1. Equity con Massimi Annuali (Scala Logaritmica):**
          * **Linea Azzurra:** Andamento storico del prezzo di chiusura in scala logaritmica (per confrontare variazioni percentuali lontane nel tempo senza distorsioni).
          * **Puntini Dorati:** Giorno esatto in cui è stato toccato il massimo intraday (`High`) di ciascun anno. Una forte concentrazione di puntini nella parte finale dell'anno indica un **trend strutturale rialzista** (*Compounder*); puntini sparsi nei primi mesi indicano anni distributivi o laterali.
        * **📊 2. Picchi Annuali per Mese (Bar Chart & Linea Rossa):**
          * **Barre (Asse Sinistro):** Quante volte, sullo storico selezionato, il massimo annuale è caduto in quel mese. Il mese più alto (verde) è la zona statistica di **esaurimento del rally annuale**.
          * **Linea Rossa (Asse Destro):** Il ritracciamento medio subito dall'asset dal giorno del picco fino a fine anno quando il massimo cade in quel mese.
        * **🎲 3. Distribuzione dei Rendimenti Forward (`1W / 1M / 3M / 6M / 12M`):**
          * **Campana Istogramma:** Frequenza dei rendimenti osservati. Più la campana è larga, maggiore è la volatilità su quell'orizzonte.
          * **Linee Verticali:** **Arancione tratteggiata = Media** (`Mean`) | **Verde continua = Mediana** (`Median`, il rendimento centrale non influenzato dagli estremi).
          * **Asimmetria (`Skewness`):** Se positiva (`> 0`), la coda destra è più lunga (esplosioni rialziste superiori ai crolli); se negativa (`< 0`), prevale il rischio di crolli improvvisi (*code grasse a sinistra*).

        ---

        ### 🚦 Come usarlo operativamente (3 Regole Pratiche)
        1. **Gestione Take Profit & Trailing Stop:** Se sei in forte guadagno su un titolo ed entri nel **Mese #1 o #2 per frequenza di picco annuale**, alza lo Stop Loss in pari o incassa parzialmente (es. metà posizione).
        2. **Filtro Anti-FOMO:** Evita di aprire nuove posizioni Long di lungo periodo proprio all'inizio dei mesi in cui l'asset segna storicamente i suoi massimi annuali con ritracciamenti profondi (`< -15%`).
        3. **Scelta Timeframe Operativo:** Confronta il **Win Rate (`> 0%`)** tra `1W`, `1M`, `3M` e `12M`: se a `1W` il Win Rate è vicino al `52%` (rumore) ma a `6M–12M` sale oltre il `75%`, l'asset premia strategie **Swing/Position** anziché il trading strettissimo.
        """)

    pa_c1, pa_c2, pa_c3 = st.columns([1.2, 1.1, 1.0])
    with pa_c1:
        pa_ticker = st.text_input("Ticker da Analizzare (es. ^GSPC, NVDA, AAPL, GC=F, BTC-USD):", value="^GSPC", key="pa_tk_in").strip().upper()
    with pa_c2:
        pa_start_date = st.date_input(
            "Data di Partenza Storico:",
            value=pd.to_datetime("1980-01-01"),
            min_value=pd.to_datetime("1920-01-01"),
            max_value=pd.Timestamp.now().date(),
            key="pa_start_dt"
        )
    with pa_c3:
        st.markdown("<div style='padding-top: 28px;'></div>", unsafe_allow_html=True)
        pa_escludi_corr = st.checkbox("Escludi anno in corso (incompleto)", value=True, key="pa_chk_excl_curr")

    if st.button("🏔️ Analizza Massimi Annuali, Ritracciamenti & Rendimenti Forward", type="primary", use_container_width=True, key="btn_run_picchi_ann"):
        with st.spinner(f"Scaricamento storico dal {pa_start_date.strftime('%d/%m/%Y')} e calcolo picchi annuali per {pa_ticker}..."):
            df_pa = yf.download(
                tickers=pa_ticker,
                start=pa_start_date.strftime("%Y-%m-%d"),
                interval="1d",
                auto_adjust=False,
                multi_level_index=False,
                progress=False
            )

        if df_pa is None or df_pa.empty or len(df_pa) < 252:
            st.error("❌ Dati storici insufficienti per questo ticker o data di partenza.")
            st.stop()

        df_pa.columns = [str(c).strip() for c in df_pa.columns]
        df_pa = df_pa.dropna(subset=["High", "Low", "Close"]).copy()
        df_pa.index = pd.to_datetime(df_pa.index).tz_localize(None)

        c_pa = df_pa["Close"].astype(float)
        h_pa = df_pa["High"].astype(float)
        l_pa = df_pa["Low"].astype(float)

        anno_oggi = int(pd.Timestamp.now().year)
        anni_disp = sorted(list(set(df_pa.index.year)))
        if pa_escludi_corr and anno_oggi in anni_disp and len(anni_disp) > 2:
            anni_disp = [y for y in anni_disp if y < anno_oggi]

        picchi_records = []
        for yr in anni_disp:
            sub_y = df_pa[df_pa.index.year == yr]
            if len(sub_y) < 30:
                continue
            dt_max = sub_y["High"].astype(float).idxmax()
            val_max = float(sub_y.loc[dt_max, "High"])
            dopo_picco = sub_y.loc[dt_max:]
            min_dopo = float(dopo_picco["Low"].astype(float).min())
            ritraccio_yr_pct = ((min_dopo - val_max) / val_max) * 100.0 if val_max > 0 else 0.0

            picchi_records.append({
                "Anno": int(yr),
                "Data_Picco": dt_max,
                "Mese_Num": int(dt_max.month),
                "Prezzo_Picco": val_max,
                "Close_Picco": float(sub_y.loc[dt_max, "Close"]),
                "Ritraccio_Post_Picco_Pct": round(ritraccio_yr_pct, 2)
            })

        df_picchi = pd.DataFrame(picchi_records)
        if df_picchi.empty:
            st.warning("⚠️ Nessun anno completo trovato.")
            st.stop()

        nomi_mesi_pa = ["Gen", "Feb", "Mar", "Apr", "Mag", "Giu", "Lug", "Ago", "Set", "Ott", "Nov", "Dic"]
        conteggi_mesi = []
        for m_i in range(1, 13):
            sub_m = df_picchi[df_picchi["Mese_Num"] == m_i]
            n_picchi = len(sub_m)
            ritr_med = float(sub_m["Ritraccio_Post_Picco_Pct"].mean()) if n_picchi > 0 else 0.0
            conteggi_mesi.append({
                "Mese": nomi_mesi_pa[m_i - 1],
                "Mese_Num": m_i,
                "Anni_Picco": n_picchi,
                "Frequenza %": round((n_picchi / len(df_picchi)) * 100.0, 1),
                "Ritraccio Medio Post-Picco %": round(ritr_med, 2)
            })
        df_mesi_pa = pd.DataFrame(conteggi_mesi)

        top_mese = df_mesi_pa.loc[df_mesi_pa["Anni_Picco"].idxmax()]
        second_mese = df_mesi_pa.sort_values(by="Anni_Picco", ascending=False).iloc[1]
        ritr_glob_med = float(df_picchi["Ritraccio_Post_Picco_Pct"].mean())

        k1, k2, k3, k4 = st.columns(4)
        with k1:
            st.metric("🏆 Mese #1 per Picco Annuale", f"{top_mese['Mese']} ({int(top_mese['Anni_Picco'])} anni)", f"{top_mese['Frequenza %']}% degli anni | Ritr: {top_mese['Ritraccio Medio Post-Picco %']:.1f}%")
        with k2:
            st.metric("🥈 Mese #2 per Picco Annuale", f"{second_mese['Mese']} ({int(second_mese['Anni_Picco'])} anni)", f"{second_mese['Frequenza %']}% degli anni | Ritr: {second_mese['Ritraccio Medio Post-Picco %']:.1f}%")
        with k3:
            st.metric("📉 Ritracciamento Medio Post-Picco", f"{ritr_glob_med:.2f} %", "Calo medio dal massimo anno a fine anno")
        with k4:
            st.metric("📅 Anni Analizzati", f"{len(df_picchi)} anni", f"Dal {df_picchi['Anno'].min()} al {df_picchi['Anno'].max()}")

        # GRAFICO 1: Equity Log + Puntini Massimi Annuali
        st.markdown("##### 📈 1. Equity con Massimi Annuali (Scala Logaritmica)")
        fig_pa1 = grp.Figure()
        fig_pa1.add_trace(grp.Scatter(x=c_pa.index, y=c_pa, mode="lines", name=f"Close {pa_ticker}", line=dict(color="#38bdf8", width=1.8)))
        fig_pa1.add_trace(grp.Scatter(
            x=df_picchi["Data_Picco"],
            y=df_picchi["Prezzo_Picco"],
            mode="markers",
            name="Massimo Intraday dell'Anno",
            marker=dict(color="#facc15", size=8, line=dict(color="#0f172a", width=1)),
            hovertemplate="Anno: %{x|%Y}<br>Data Picco: %{x|%d/%m/%Y}<br>Massimo: %{y:.2f}<extra></extra>"
        ))
        fig_pa1.update_layout(
            template="plotly_dark", yaxis_type="log", height=400,
            margin=dict(l=20, r=20, t=20, b=20), dragmode="pan",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        applica_crosshair_tv(fig_pa1, hovermode="x", sync_all_x=False)
        st.plotly_chart(fig_pa1, use_container_width=True, key="pa_chart_equity_peaks", config={"scrollZoom": True})

        # GRAFICO 2: Bar Chart Picchi Annuali per Mese + Ritracciamento Medio
        st.markdown("##### 📊 2. Picchi Annuali per Mese & Ritracciamento Medio Successivo")
        fig_pa2 = make_subplots(specs=[[{"secondary_y": True}]])
        fig_pa2.add_trace(
            grp.Bar(
                x=df_mesi_pa["Mese"],
                y=df_mesi_pa["Anni_Picco"],
                name="N° Anni con Massimo nel Mese",
                marker_color=["#22c55e" if v == df_mesi_pa["Anni_Picco"].max() else "#38bdf8" for v in df_mesi_pa["Anni_Picco"]],
                text=df_mesi_pa["Anni_Picco"],
                textposition="outside"
            ),
            secondary_y=False
        )
        fig_pa2.add_trace(
            grp.Scatter(
                x=df_mesi_pa["Mese"],
                y=df_mesi_pa["Ritraccio Medio Post-Picco %"],
                mode="lines+markers",
                name="Ritracciamento Medio Post-Picco (%)",
                line=dict(color="#ef4444", width=2.2),
                marker=dict(size=7)
            ),
            secondary_y=True
        )
        fig_pa2.update_layout(
            template="plotly_dark", height=360,
            margin=dict(l=20, r=20, t=25, b=20),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        fig_pa2.update_yaxes(title_text="Conteggio Anni", secondary_y=False)
        fig_pa2.update_yaxes(title_text="Ritracciamento Medio (%)", secondary_y=True, showgrid=False)
        st.plotly_chart(fig_pa2, use_container_width=True, key="pa_chart_monthly_bars")

        # GRAFICO 3: 5 Istogrammi dei Rendimenti Forward (1W, 1M, 3M, 6M, 12M)
        st.markdown("##### 🎲 3. Distribuzione dei Rendimenti Forward (1W / 1M / 3M / 6M / 12M)")
        orizzonti_fwd = [("1W (~5g)", 5), ("1M (~21g)", 21), ("3M (~63g)", 63), ("6M (~126g)", 126), ("12M (~252g)", 252)]
        fig_pa3 = make_subplots(rows=1, cols=5, subplot_titles=[lbl for lbl, _ in orizzonti_fwd], horizontal_spacing=0.04)

        righe_fwd_stats = []
        for idx_f, (lbl_f, gg_f) in enumerate(orizzonti_fwd, start=1):
            r_fwd = (((c_pa.shift(-gg_f) - c_pa) / c_pa) * 100.0).dropna()
            if r_fwd.empty:
                continue
            mean_v = float(r_fwd.mean())
            med_v = float(r_fwd.median())
            std_v = float(r_fwd.std())
            skew_v = float(stats.skew(r_fwd))
            wr_v = float((r_fwd > 0).mean() * 100.0)

            fig_pa3.add_trace(
                grp.Histogram(x=r_fwd, nbinsx=35, histnorm="percent", marker_color="rgba(56, 189, 248, 0.55)", showlegend=False),
                row=1, col=idx_f
            )
            fig_pa3.add_vline(x=mean_v, line_dash="dash", line_color="#f59e0b", row=1, col=idx_f)
            fig_pa3.add_vline(x=med_v, line_dash="solid", line_color="#22c55e", row=1, col=idx_f)

            righe_fwd_stats.append({
                "Orizzonte": lbl_f,
                "Media (Linea Arancione)": f"{mean_v:+.2f}%",
                "Mediana (Linea Verde)": f"{med_v:+.2f}%",
                "Win Rate (>0%)": f"{wr_v:.1f}%",
                "Volatilità (Std)": f"{std_v:.2f}%",
                "Asimmetria (Skew)": f"{skew_v:+.2f}"
            })

        fig_pa3.update_layout(template="plotly_dark", height=320, margin=dict(l=15, r=15, t=35, b=20))
        st.plotly_chart(fig_pa3, use_container_width=True, key="pa_chart_fwd_hist")
        st.dataframe(pd.DataFrame(righe_fwd_stats), use_container_width=True, hide_index=True)

        # --- DIAGNOSI OPERATIVA DINAMICA ---
        st.markdown("---")
        mese_attuale_num = int(pd.Timestamp.now().month)
        mese_attuale_nome = nomi_mesi_pa[mese_attuale_num - 1]
        freq_mese_att = float(df_mesi_pa[df_mesi_pa["Mese_Num"] == mese_attuale_num]["Frequenza %"].iloc[0])
        ritr_mese_att = float(df_mesi_pa[df_mesi_pa["Mese_Num"] == mese_attuale_num]["Ritraccio Medio Post-Picco %"].iloc[0])

        if mese_attuale_nome in (top_mese["Mese"], second_mese["Mese"]):
            avviso_mese = (
                f"⚠️ <b>ALLERTA STAGIONALE ATTIVA ({mese_attuale_nome}):</b> Siamo proprio in uno dei due mesi in cui <b>{pa_ticker}</b> "
                f"segna più frequentemente il massimo dell'anno (<b>{freq_mese_att:.1f}%</b> degli anni), con un ritracciamento medio successivo "
                f"pari a <b>{ritr_mese_att:.1f}%</b>. Se sei in profitto, valuta di alzare gli stop o incassare parzialmente."
            )
        else:
            avviso_mese = (
                f"✅ <b>CONTESTO STAGIONALE FAVOREVOLE ({mese_attuale_nome}):</b> Storicamente <b>{pa_ticker}</b> ha toccato il massimo dell'anno "
                f"in {mese_attuale_nome} solo nel <b>{freq_mese_att:.1f}%</b> dei casi, concentrando invece i picchi principali in "
                f"<b>{top_mese['Mese']} ({top_mese['Frequenza %']:.1f}%)</b> e <b>{second_mese['Mese']} ({second_mese['Frequenza %']:.1f}%)</b>."
            )

        best_fwd = max(righe_fwd_stats, key=lambda x: float(x["Win Rate (>0%)"].replace("%", ""))) if righe_fwd_stats else None
        fwd_txt = (
            f"L'orizzonte temporale con la maggiore probabilità storica di chiusura in profitto è <b>{best_fwd['Orizzonte']}</b> "
            f"(Win Rate: <b>{best_fwd['Win Rate (>0%)']}</b> | Rendimento Mediano: <b>{best_fwd['Mediana (Linea Verde)']}</b> | "
            f"Asimmetria: <code>{best_fwd['Asimmetria (Skew)']}</code>)."
            if best_fwd else ""
        )

        st.markdown(f"""
        <div style='background: rgba(15, 23, 42, 0.88); border: 1px solid rgba(56, 189, 248, 0.40); border-radius: 14px; padding: 18px; line-height: 1.68; color: #e2e8f0; font-size: 14.5px; margin-top: 12px;'>
            <div style='font-size: 16px; font-weight: 700; color: #38bdf8; margin-bottom: 10px;'>
                🧭 Diagnosi Operativa & Indicazioni di Gestione — {pa_ticker}
            </div>
            <p style='margin-bottom: 10px;'>• {avviso_mese}</p>
            <p style='margin-bottom: 0;'>• <b>Orizzonte Ottimale di Detenzione:</b> {fwd_txt}</p>
        </div>
        """, unsafe_allow_html=True)

# ==============================================================================
# MODULO: CATENA OPZIONI REALI — CALL/PUT WALL, MAX PAIN & VOLATILITY SMILE
# ==============================================================================
if scelta_modulo == "⛓️ Catena Opzioni, Open Interest & Max Pain (Call / Put)":

    st.subheader("⛓️ Analisi Flussi Opzioni Reali: Call/Put Wall, Max Pain & Volatility Smile")

    with st.expander("📖 Guida Dettagliata: Come Leggere Call, Put, Open Interest e Max Pain per Capire il Mercato", expanded=True):
        st.markdown("""
        ### 🎯 Perché guardare le Opzioni rivela dove andrà il prezzo?
        I grandi fondi e i *Market Maker* (che forniscono liquidità) devono coprire continuamente la loro esposizione delta (*Delta Hedging*). Questo crea **livelli magnetici e barriere reali** invisibili sui grafici tradizionali:

        * **🧱 Call Wall (Muro delle Call — Resistenza):** È lo Strike Price con il più alto **Open Interest sulle Call**. Quando il prezzo sale verso questo livello, i *Market Maker* vendono azioni per coprirsi, frenando la salita.
        * **🛡️ Put Wall (Muro delle Put — Supporto):** È lo Strike Price con il più alto **Open Interest sulle Put**. Quando il prezzo scende verso questo livello, i *Market Maker* ricomprano azioni chiudendo le coperture, creando un pavimento.
        * **🎯 Max Pain (Livello di Massimo Dolore):** È il prezzo di chiusura a scadenza che minimizza il guadagno complessivo dei compratori di opzioni (e massimizza l'incasso dei venditori/istituzionali). Nei giorni vicini alla scadenza, il prezzo tende spesso ad avvicinarsi al **Max Pain**.
        * **⚖️ Put / Call Ratio (PCR):**
          * `PCR > 1.15`: Forte accumulo di Put (paura/difesa → possibile rimbalzo *contrarian* se il Put Wall regge).
          * `PCR < 0.65`: Forte euforia sulle Call (speculazione rialzista → rischio ritracciamento se vicino al Call Wall).
        * **🌪️ Volatility Smile / Skew:** Confronta la **Volatilità Implicita (IV)** delle Put OTM (a sinistra) con quella delle Call OTM (a destra): una curva molto impennata a sinistra indica che gli istituzionali stanno pagando caro per assicurarsi contro un crollo.
        """)

    opt_c1, opt_c2, opt_c3 = st.columns([1.2, 1.3, 1.0])
    with opt_c1:
        opt_ticker = st.text_input(
            "Ticker con Opzioni USA (es. SPY, QQQ, NVDA, AAPL, TSLA, GLD, IWM):",
            value="SPY",
            key="opt_tk_in"
        ).strip().upper()

    try:
        tk_opt_obj = yf.Ticker(opt_ticker)
        scadenze_disp = list(tk_opt_obj.options) if tk_opt_obj.options else []
    except Exception:
        scadenze_disp = []

    if not scadenze_disp:
        st.warning(f"⚠️ Nessuna catena opzioni disponibile su Yahoo Finance per `{opt_ticker}`. Inserisci un titolo o ETF quotato sui mercati USA (es. `SPY`, `QQQ`, `NVDA`, `AAPL`, `MSFT`, `AMZN`, `META`, `GLD`, `TLT`).")
        st.stop()

    with opt_c2:
        opt_expiry = st.selectbox(
            "📅 Seleziona Scadenza Opzioni:",
            options=scadenze_disp,
            index=min(1, len(scadenze_disp) - 1),
            key=f"opt_exp_sel_{opt_ticker}"
        )
    with opt_c3:
        opt_range_pct = st.slider(
            "Raggio Strike attorno al Prezzo (±%):",
            min_value=5, max_value=40, value=15, step=5,
            key="opt_rng_sl"
        )

    @st.cache_data(ttl=600, show_spinner=False)
    def _scarica_chain_live(simbolo, scadenza):
        t_o = yf.Ticker(simbolo)
        hist = t_o.history(period="5d")
        spot = float(hist["Close"].iloc[-1]) if not hist.empty else 0.0
        chain = t_o.option_chain(scadenza)
        return spot, chain.calls.copy(), chain.puts.copy()

    if st.button("⛓️ Analizza Catena Opzioni (Call Wall, Put Wall & Max Pain)", type="primary", use_container_width=True, key="btn_run_opt_chain"):
        with st.spinner(f"Acquisizione Option Chain live per {opt_ticker} (Scadenza {opt_expiry})..."):
            try:
                spot_px, df_calls, df_puts = _scarica_chain_live(opt_ticker, opt_expiry)
            except Exception as ex_o:
                st.error(f"❌ Errore nel caricamento delle opzioni: {ex_o}")
                st.stop()

        if spot_px <= 0 or df_calls.empty or df_puts.empty:
            st.error("❌ Dati della catena opzioni incompleti per questa scadenza.")
            st.stop()

        df_calls["openInterest"] = df_calls["openInterest"].fillna(0).astype(float)
        df_calls["volume"] = df_calls["volume"].fillna(0).astype(float)
        df_puts["openInterest"] = df_puts["openInterest"].fillna(0).astype(float)
        df_puts["volume"] = df_puts["volume"].fillna(0).astype(float)

        # 1. Calcolo Put/Call Ratio (Volumi & Open Interest)
        tot_call_oi = float(df_calls["openInterest"].sum())
        tot_put_oi = float(df_puts["openInterest"].sum())
        tot_call_vol = float(df_calls["volume"].sum())
        tot_put_vol = float(df_puts["volume"].sum())

        pcr_oi = (tot_put_oi / tot_call_oi) if tot_call_oi > 0 else 0.0
        pcr_vol = (tot_put_vol / tot_call_vol) if tot_call_vol > 0 else 0.0

        # 2. Call Wall & Put Wall (Strike con massimo Open Interest)
        call_wall_row = df_calls.loc[df_calls["openInterest"].idxmax()]
        put_wall_row = df_puts.loc[df_puts["openInterest"].idxmax()]
        call_wall_strike = float(call_wall_row["strike"])
        put_wall_strike = float(put_wall_row["strike"])

        # 3. Calcolo Esatto del Max Pain (Livello di Massimo Dolore a Scadenza)
        tutti_strikes = sorted(list(set(df_calls["strike"].tolist() + df_puts["strike"].tolist())))
        call_oi_map = dict(zip(df_calls["strike"], df_calls["openInterest"]))
        put_oi_map = dict(zip(df_puts["strike"], df_puts["openInterest"]))

        min_pain_val = float("inf")
        max_pain_strike = spot_px
        pain_curve = []

        for k_cand in tutti_strikes:
            # Valore intrinseco totale da pagare ai compratori se il titolo chiude a k_cand
            loss_calls = sum(max(0.0, k_cand - s_c) * oi_c for s_c, oi_c in call_oi_map.items())
            loss_puts = sum(max(0.0, s_p - k_cand) * oi_p for s_p, oi_p in put_oi_map.items())
            tot_pain = (loss_calls + loss_puts) * 100.0
            pain_curve.append((k_cand, tot_pain / 1e6))
            if tot_pain < min_pain_val:
                min_pain_val = tot_pain
                max_pain_strike = float(k_cand)

        dist_mp_pct = ((max_pain_strike - spot_px) / spot_px) * 100.0
        dist_cw_pct = ((call_wall_strike - spot_px) / spot_px) * 100.0
        dist_pw_pct = ((put_wall_strike - spot_px) / spot_px) * 100.0

        # KPI Principali
        k1, k2, k3, k4 = st.columns(4)
        with k1:
            st.metric("🎯 Max Pain (Magnete)", f"$ {max_pain_strike:.2f}", f"{dist_mp_pct:+.2f}% vs Spot (${spot_px:.2f})")
        with k2:
            st.metric("🧱 Call Wall (Resistenza)", f"$ {call_wall_strike:.2f}", f"{dist_cw_pct:+.2f}% | OI: {int(call_wall_row['openInterest']):,}")
        with k3:
            st.metric("🛡️ Put Wall (Supporto)", f"$ {put_wall_strike:.2f}", f"{dist_pw_pct:+.2f}% | OI: {int(put_wall_row['openInterest']):,}")
        with k4:
            st.metric("⚖️ Put / Call Ratio (OI)", f"{pcr_oi:.2f}", f"PCR Volumi Oggi: {pcr_vol:.2f}")

        # Filtro Strike attorno al prezzo Spot per grafici puliti
        low_lim = spot_px * (1.0 - opt_range_pct / 100.0)
        high_lim = spot_px * (1.0 + opt_range_pct / 100.0)
        calls_sub = df_calls[(df_calls["strike"] >= low_lim) & (df_calls["strike"] <= high_lim)].copy()
        puts_sub = df_puts[(df_puts["strike"] >= low_lim) & (df_puts["strike"] <= high_lim)].copy()

        # GRAFICO 1: Open Interest Call (Verde) vs Put (Rosso) per Strike
        st.markdown(f"##### 📊 1. Mappa Open Interest per Strike Price (`{opt_ticker}` — Scadenza `{opt_expiry}`)")
        fig_oi = grp.Figure()
        fig_oi.add_trace(grp.Bar(
            x=calls_sub["strike"], y=calls_sub["openInterest"],
            name="🟢 Call Open Interest (Resistenze)", marker_color="rgba(34, 197, 94, 0.78)"
        ))
        fig_oi.add_trace(grp.Bar(
            x=puts_sub["strike"], y=-puts_sub["openInterest"],
            name="🔴 Put Open Interest (Supporti)", marker_color="rgba(239, 68, 68, 0.78)"
        ))
        fig_oi.add_vline(x=spot_px, line_color="#38bdf8", line_width=2.2, annotation_text=f"Spot: ${spot_px:.2f}")
        fig_oi.add_vline(x=max_pain_strike, line_color="#facc15", line_dash="dash", line_width=2.0, annotation_text=f"Max Pain: ${max_pain_strike:.2f}", annotation_position="bottom right")
        fig_oi.update_layout(
            template="plotly_dark", barmode="relative", height=440,
            xaxis_title="Strike Price ($)", yaxis_title="Open Interest (Call Sopra / Put Sotto)",
            margin=dict(l=20, r=20, t=25, b=20),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        st.plotly_chart(fig_oi, use_container_width=True, key="opt_chart_oi_walls")

        # GRAFICO 2: Volumi Giornalieri + Volatility Smile (IV)
        g_o1, g_o2 = st.columns(2)
        with g_o1:
            fig_vol_opt = grp.Figure()
            fig_vol_opt.add_trace(grp.Bar(x=calls_sub["strike"], y=calls_sub["volume"], name="Volumi Call Oggi", marker_color="#22c55e"))
            fig_vol_opt.add_trace(grp.Bar(x=puts_sub["strike"], y=puts_sub["volume"], name="Volumi Put Oggi", marker_color="#ef4444"))
            fig_vol_opt.add_vline(x=spot_px, line_color="#38bdf8", line_width=1.8)
            fig_vol_opt.update_layout(
                template="plotly_dark", barmode="group", height=350,
                title="2. Flussi Giornalieri: Volumi Call vs Put per Strike",
                xaxis_title="Strike ($)", yaxis_title="Contratti Scambiati Oggi",
                margin=dict(l=15, r=15, t=40, b=15),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
            )
            st.plotly_chart(fig_vol_opt, use_container_width=True, key="opt_chart_vol_today")

        with g_o2:
            fig_iv = grp.Figure()
            c_iv = calls_sub[calls_sub["impliedVolatility"] > 0.01]
            p_iv = puts_sub[puts_sub["impliedVolatility"] > 0.01]
            fig_iv.add_trace(grp.Scatter(x=c_iv["strike"], y=c_iv["impliedVolatility"] * 100.0, mode="lines+markers", name="IV Call (%)", line=dict(color="#22c55e", width=2)))
            fig_iv.add_trace(grp.Scatter(x=p_iv["strike"], y=p_iv["impliedVolatility"] * 100.0, mode="lines+markers", name="IV Put (%)", line=dict(color="#ef4444", width=2)))
            fig_iv.add_vline(x=spot_px, line_color="#38bdf8", line_width=1.8)
            fig_iv.update_layout(
                template="plotly_dark", height=350,
                title="3. Volatility Smile / Skew (Volatilità Implicita %)",
                xaxis_title="Strike ($)", yaxis_title="Volatilità Implicita (%)",
                margin=dict(l=15, r=15, t=40, b=15),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
            )
            st.plotly_chart(fig_iv, use_container_width=True, key="opt_chart_iv_smile")

        # --- DIAGNOSI OPERATIVA DINAMICA IN LINGUAGGIO SEMPLICE ---
        st.markdown("---")

        # 1. Traduzione del Put/Call Ratio e dello Skew in linguaggio chiaro
        iv_put_media = float(p_iv["impliedVolatility"].mean() * 100.0) if not p_iv.empty else 0.0
        iv_call_media = float(c_iv["impliedVolatility"].mean() * 100.0) if not c_iv.empty else 0.0
        skew_diff = iv_put_media - iv_call_media

        if pcr_oi >= 1.15:
            chi_comanda = (
                f"<b>Prevalgono le difese (Put/Call Ratio = {pcr_oi:.2f}):</b> I grandi fondi hanno comprato molte più <b>Put</b> (assicurazioni contro i ribassi) rispetto alle Call. "
                f"Quando c'è così tanta paura già prezzata, spesso basta che il mercato non crolli per scatenare un <b>rimbalzo tecnico</b> (perché chi aveva aperto coperture le chiude ricomprando)."
            )
            direzione_badge = "🟢 PROBABILE TENUTA / RIMBALZO DAI SUPPORTI"
        elif pcr_oi <= 0.65:
            chi_comanda = (
                f"<b>Prevale l'euforia rialzista (Put/Call Ratio = {pcr_oi:.2f}):</b> Gli operatori stanno scommettendo quasi solo al rialzo sulle <b>Call</b>, trascurando le coperture. "
                f"Il trend è forte, ma l'eccesso di ottimismo rende il titolo vulnerabile a <b>improvvise prese di profitto</b> appena tocca le resistenze."
            )
            direzione_badge = "🟡 TREND RIALZISTA MA ESTESO (ATTENZIONE A RESPINTA)"
        else:
            chi_comanda = (
                f"<b>Mercato in equilibrio (Put/Call Ratio = {pcr_oi:.2f}):</b> C'è un bilanciamento sano tra scommesse al rialzo (Call) e coperture al ribasso (Put). "
                f"Non si vedono segnali di panico né di euforia estrema: il prezzo tenderà a rispettare i livelli tecnici."
            )
            direzione_badge = "🔵 MOVIMENTO ORDINATO DENTRO IL CORRIDOIO"

        if skew_diff > 4.0:
            paura_txt = f"Inoltre, le opzioni Put costano molto più delle Call (Volatilità Implicita Put <b>{iv_put_media:.1f}%</b> vs Call <b>{iv_call_media:.1f}%</b>): gli istituzionali stanno pagando un sovrapprezzo per proteggersi da eventuali scossoni."
        else:
            paura_txt = f"Il costo della volatilità tra Put (<b>{iv_put_media:.1f}%</b>) e Call (<b>{iv_call_media:.1f}%</b>) è allineato: non c'è tensione anomala sulle opzioni."

        # 2. Traduzione dei Muri (Call Wall / Put Wall) e del Max Pain
        if spot_px > call_wall_strike:
            pos_muri_txt = (
                f"Il prezzo attuale (<b>${spot_px:.2f}</b>) ha <b>sfondato al rialzo</b> anche il principale muro delle Call (<b>${call_wall_strike:.2f}</b>). "
                f"Se mantiene questa quota in chiusura, i venditori di opzioni sono costretti a ricoprirsi accelerando la salita (<i>Gamma Squeeze</i>)."
            )
        elif spot_px < put_wall_strike:
            pos_muri_txt = (
                f"Il prezzo attuale (<b>${spot_px:.2f}</b>) è sceso <b>sotto il pavimento principale delle Put (${put_wall_strike:.2f})</b>. "
                f"Finché resta sotto questo livello, la pressione ribassista rimane attiva."
            )
        else:
            pos_muri_txt = (
                f"Il prezzo (<b>${spot_px:.2f}</b>) si trova ingabbiato tra due barriere molto chiare: "
                f"un <b>pavimento (supporto) a ${put_wall_strike:.2f}</b> ({dist_pw_pct:+.1f}%) difeso dai venditori di Put, e "
                f"un <b>soffitto (resistenza) a ${call_wall_strike:.2f}</b> ({dist_cw_pct:+.1f}%) difeso dai venditori di Call."
            )

        # 3. Consiglio pratico su cosa fare
        if abs(dist_mp_pct) <= 1.0:
            consiglio_op = (
                f"Il prezzo è già attaccato al <b>Max Pain (${max_pain_strike:.2f})</b>: fino alla scadenza del <b>{opt_expiry}</b> "
                f"aspettati movimenti laterali o falsi breakout attorno a questa quota. Evita di inseguire il prezzo."
            )
        elif dist_mp_pct > 1.0:
            consiglio_op = (
                f"Il magnete di scadenza (<b>Max Pain a ${max_pain_strike:.2f}</b>) si trova <b>{dist_mp_pct:+.1f}% più in alto</b> rispetto a oggi: "
                f"statistica favorevole a un <b>recupero verso ${max_pain_strike:.2f}</b> entro il {opt_expiry}, purché regga il supporto a ${put_wall_strike:.2f}."
            )
        else:
            consiglio_op = (
                f"Il magnete di scadenza (<b>Max Pain a ${max_pain_strike:.2f}</b>) si trova <b>{dist_mp_pct:.1f}% più in basso</b> rispetto a oggi: "
                f"c'è il rischio che il prezzo <b>ritracci verso ${max_pain_strike:.2f}</b> entro il {opt_expiry}. Se vuoi comprare, attendi quel livello invece di entrare ora."
            )

        st.markdown(f"""
        <div style='background: rgba(15, 23, 42, 0.90); border: 1px solid rgba(56, 189, 248, 0.45); border-radius: 14px; padding: 20px; line-height: 1.72; color: #e2e8f0; font-size: 15px; margin-bottom: 18px;'>
            <div style='display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom: 12px;'>
                <span style='font-size: 17px; font-weight: 700; color: #38bdf8;'>🧠 Traduzione Pratica: Cosa Dicono le Opzioni su {opt_ticker}</span>
                <span style='background: rgba(56, 189, 248, 0.18); color: #7dd3fc; padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 700;'>{direzione_badge}</span>
            </div>
            <p style='margin-bottom: 10px;'><b>1️⃣ Cosa stanno facendo i grandi operatori:</b> {chi_comanda} {paura_txt}</p>
            <p style='margin-bottom: 10px;'><b>2️⃣ Dove si muoverà il prezzo (Supporti e Resistenze):</b> {pos_muri_txt}</p>
            <p style='margin-bottom: 0;'><b>3️⃣ Cosa fare operativamente fino al {opt_expiry}:</b> {consiglio_op}</p>
        </div>
        """, unsafe_allow_html=True)


        # --- SIMULATORE PAYOFF INTERATTIVO DELLE 4 STRATEGIE BASE ---
        with st.expander("📐 Simulatore Payoff a Scadenza (Long Call, Short Call, Long Put, Short Put)", expanded=False):
            sp1, sp2, sp3 = st.columns([1.2, 1.0, 1.0])
            with sp1:
                strat_opt = st.selectbox(
                    "Scegli la Strategia:",
                    ["🟢 Long Call (Diritto di Comprare)", "🔴 Short Call (Obbligo di Vendere)", "🔴 Long Put (Diritto di Vendere)", "🟢 Short Put (Obbligo di Comprare)"],
                    key="opt_payoff_strat"
                )
            with sp2:
                k_sim = st.number_input("Strike Price (K):", value=round(spot_px, 2), step=1.0, key="opt_payoff_k")
            with sp3:
                p_sim = st.number_input("Premio Opzione (P $):", min_value=0.05, value=round(max(0.50, spot_px * 0.02), 2), step=0.25, key="opt_payoff_p")

            s_grid = np.linspace(k_sim * 0.80, k_sim * 1.20, 150)
            if "Long Call" in strat_opt:
                pnl_grid = np.maximum(s_grid - k_sim, 0.0) - p_sim
                be_px = k_sim + p_sim
            elif "Short Call" in strat_opt:
                pnl_grid = np.minimum(k_sim - s_grid, 0.0) + p_sim
                be_px = k_sim + p_sim
            elif "Long Put" in strat_opt:
                pnl_grid = np.maximum(k_sim - s_grid, 0.0) - p_sim
                be_px = k_sim - p_sim
            else:
                pnl_grid = np.minimum(s_grid - k_sim, 0.0) + p_sim
                be_px = k_sim - p_sim

            fig_pay = grp.Figure()
            fig_pay.add_trace(grp.Scatter(x=s_grid, y=pnl_grid, mode="lines", name="P&L a Scadenza ($)", line=dict(color="#38bdf8", width=2.5)))
            fig_pay.add_hline(y=0, line_color="rgba(255,255,255,0.4)", line_width=1.2)
            fig_pay.add_vline(x=be_px, line_dash="dash", line_color="#facc15", annotation_text=f"Breakeven: ${be_px:.2f}")
            fig_pay.update_layout(
                template="plotly_dark", height=310,
                title=f"Profilo Rischio/Rendimento a Scadenza — {strat_opt} (1 Contratto = 100 azioni -> P&L x 100)",
                xaxis_title="Prezzo del Sottostante a Scadenza (S)", yaxis_title="Profitto / Perdita per Azione ($)",
                margin=dict(l=20, r=20, t=40, b=20), showlegend=False
            )
            st.plotly_chart(fig_pay, use_container_width=True, key="opt_chart_payoff_sim")

# ==============================================================================
# MODULO: ENTROPIA DEI MERCATI (SHANNON & PERMUTATION ENTROPY — 6 STUDI)
# ==============================================================================
if scelta_modulo == "🌪️ Entropia dei Mercati":

    st.subheader("🌪️ Entropia dei Mercati — Shannon, Permutation Entropy & Regimi (6 Studi)")

    with st.expander("📖 Guida Operativa: Come Leggere i 6 Studi dell'Entropia dei Mercati", expanded=False):
        st.markdown("""
        ### 🎯 Cosa misura l'Entropia dei Mercati?
        L'entropia misura **quanto il mercato è prevedibile o caotico** in un dato periodo:
        * **Entropia Alta (vicina a 1 / Zona Rossa > 80° pct):** I rendimenti sono dispersi e casuali. Mercato confuso, alto rischio di falsi segnali.
        * **Entropia Bassa (Zona Verde < 20° pct o sotto P33):** Il mercato segue un **pattern ripetibile e direzionale**, ideale per strategie di continuazione.

        ---

        ### 📊 I 6 Studi Inclusi
        1. **Studio 1 — Panoramica Shannon:** Sovrappone al prezzo le 3 entropie normalizzate (**Returns**, **Volatilità**, **Skewness**). Quando tutte e 3 scendono insieme, segnala un **trend forte e leggibile**.
        2. **Studio 2 — Permutation Entropy:** Misura la complessità dell'ordine dei movimenti (*su/giù*). Sotto il **33° percentile (P33)** segnala sequenze ripetitive sfruttabili (su indici efficienti come l'S&P 500 resta quasi sempre vicina a 1).
        3. **Studio 3 — Regime → Forward Returns:** Confronta il rendimento futuro medio dopo fasi di **bassa entropia (barre verdi)** rispetto ad **alta entropia (barre rosse)**.
        4. **Studio 4 — Scatter Entropia vs Ritorni:** Mostra la retta di regressione tra entropia odierna e rendimento futuro con **correlazione $r$ e $p$-value**.
        5. **Studio 5 — Percentile Storico:** Colloca l'entropia attuale nella storia dell'asset (**Zona Verde < 20°** = direzionalità chiara vs **Zona Rossa > 80°** = caos).
        6. **Studio 6 — Heatmap Stagionale:** Evidenzia in quali mesi e anni l'asset è stato storicamente più ordinato o caotico.
        """)

    en_c1, en_c2, en_c3, en_c4 = st.columns([1.2, 1.1, 1.0, 1.0])
    with en_c1:
        en_ticker = st.text_input(
            "Ticker da Analizzare:",
            value=st.session_state.get("ticker_globale_attivo", "NVDA"),
            key="entropia_tk_in"
        ).strip().upper()
    with en_c2:
        en_per_lbl = st.selectbox(
            "Orizzonte Storico:",
            ["2 Anni", "5 Anni", "10 Anni", "15 Anni", "Storico Massimo (Max)"],
            index=2,
            key="entropia_per_sel"
        )
        mappa_per_en = {"2 Anni": "2y", "5 Anni": "5y", "10 Anni": "10y", "15 Anni": "15y", "Storico Massimo (Max)": "max"}
    with en_c3:
        en_win = st.slider(
            "Finestra Rolling (Giorni):",
            min_value=20, max_value=120, value=40, step=5,
            key="entropia_win_sl"
        )
    with en_c4:
        en_fwd_days = st.selectbox(
            "Orizzonte Forward Returns:",
            [5, 10, 20, 40, 60],
            index=2,
            format_func=lambda x: f"+{x} Giorni Borsa",
            key="entropia_fwd_sel"
        )

    en_p1, en_p2 = st.columns([1.2, 1.8])
    with en_p1:
        en_perm_order = st.slider(
            "Ordine Embedding Permutation Entropy (m):",
            min_value=3, max_value=5, value=4, step=1,
            help="Lunghezza delle sequenze ordinali (es. 4 = pattern su 4 giorni consecutivi).",
            key="entropia_m_sl"
        )
    with en_p2:
        st.markdown("<div style='padding-top: 28px;'></div>", unsafe_allow_html=True)
        st.caption("💡 Nota: Tutte le entropie sono normalizzate tra **0** (ordine perfetto) e **1** (massimo caos / rumore bianco).")

    # --- FUNZIONI DI CALCOLO ENTROPIA (SHANNON & PERMUTATION) ---
    def _shannon_entropy_norm(arr, bins=12):
        arr = np.asarray(arr, dtype=float)
        arr = arr[np.isfinite(arr)]
        if len(arr) < 10 or np.ptp(arr) < 1e-12:
            return 0.0
        counts, _ = np.histogram(arr, bins=bins)
        probs = counts[counts > 0] / float(np.sum(counts))
        ent = -np.sum(probs * np.log2(probs))
        return float(np.clip(ent / np.log2(bins), 0.0, 1.0))

    def _permutation_entropy_norm(arr, order=4):
        arr = np.asarray(arr, dtype=float)
        n = len(arr)
        if n < order + 5:
            return np.nan
        # Costruzione matrice finestre e pattern ordinali
        idx_mat = np.arange(order)[None, :] + np.arange(n - order + 1)[:, None]
        windows = arr[idx_mat]
        # Aggiunge rumore infinitesimo deterministico per risolvere eventuali parità esatte
        tie_breaker = np.arange(order)[None, :] * 1e-12
        patterns = np.argsort(windows + tie_breaker, axis=1)
        _, counts = np.unique(patterns, axis=0, return_counts=True)
        probs = counts / float(np.sum(counts))
        ent = -np.sum(probs * np.log2(probs))
        max_ent = np.log2(float(np.math.factorial(order)))
        return float(np.clip(ent / max_ent, 0.0, 1.0))

    @st.cache_data(ttl=1800, show_spinner=False)
    def _calcola_tutti_studi_entropia(tk_sym, per_yf, win_roll, m_order):
        df_raw = yf.download(tickers=tk_sym, period=per_yf, interval="1d", auto_adjust=True, multi_level_index=False, progress=False)
        if df_raw is None or df_raw.empty or len(df_raw) < win_roll + 60:
            return pd.DataFrame()

        df_raw.columns = [str(c).strip() for c in df_raw.columns]
        c_s = df_raw["Close"].astype(float).dropna()
        ret_s = c_s.pct_change().dropna()
        vol_roll_s = ret_s.rolling(5).std().bfill()
        skew_roll_s = ret_s.rolling(10).skew().fillna(0.0)

        n = len(ret_s)
        ent_ret = np.full(n, np.nan)
        ent_vol = np.full(n, np.nan)
        ent_skew = np.full(n, np.nan)
        ent_perm = np.full(n, np.nan)

        r_vals = ret_s.values
        v_vals = vol_roll_s.values
        sk_vals = skew_roll_s.values
        p_vals = c_s.loc[ret_s.index].values

        for i in range(win_roll, n):
            ent_ret[i] = _shannon_entropy_norm(r_vals[i - win_roll : i], bins=12)
            ent_vol[i] = _shannon_entropy_norm(v_vals[i - win_roll : i], bins=10)
            ent_skew[i] = _shannon_entropy_norm(sk_vals[i - win_roll : i], bins=10)
            ent_perm[i] = _permutation_entropy_norm(p_vals[i - win_roll : i], order=m_order)

        df_out = pd.DataFrame({
            "Close": c_s.loc[ret_s.index],
            "Ret": r_vals,
            "Ent_Returns": ent_ret,
            "Ent_Vol": ent_vol,
            "Ent_Skew": ent_skew,
            "Ent_Perm": ent_perm
        }, index=ret_s.index).dropna()

        df_out["Ent_Media"] = (df_out["Ent_Returns"] + df_out["Ent_Vol"] + df_out["Ent_Skew"]) / 3.0
        df_out["Pct_Storico"] = df_out["Ent_Media"].rank(pct=True) * 100.0
        return df_out

    if st.button("🌪️ Avvia Analisi Completa Entropia (6 Studi)", type="primary", use_container_width=True, key="btn_run_entropia"):
        with st.spinner(f"Calcolo Entropia di Shannon (Returns, Volatilità, Skewness) e Permutation Entropy su {en_ticker}..."):
            df_en = _calcola_tutti_studi_entropia(en_ticker, mappa_per_en[en_per_lbl], int(en_win), int(en_perm_order))

        if df_en.empty or len(df_en) < 40:
            st.error("❌ Dati storici insufficienti per calcolare le serie di entropia su questo ticker.")
            st.stop()

        st.session_state["entropia_cache_df"] = df_en
        st.session_state["entropia_cache_meta"] = {"ticker": en_ticker, "win": int(en_win), "m": int(en_perm_order)}

    if "entropia_cache_df" in st.session_state and not st.session_state["entropia_cache_df"].empty:
        df_en = st.session_state["entropia_cache_df"].copy()
        meta_en = st.session_state["entropia_cache_meta"]
        tk_en = meta_en["ticker"]
        fwd_h = int(en_fwd_days)

        df_en["Fwd_Ret"] = ((df_en["Close"].shift(-fwd_h) - df_en["Close"]) / df_en["Close"]) * 100.0

        last_e = df_en.iloc[-1]
        ent_att = float(last_e["Ent_Media"])
        pct_att = float(last_e["Pct_Storico"])
        perm_att = float(last_e["Ent_Perm"])
        p33_perm = float(np.percentile(df_en["Ent_Perm"], 33))

        # KPI Principali & Diagnosi Regime
        k1, k2, k3, k4 = st.columns(4)
        with k1:
            st.metric("🌪️ Entropia Shannon Media", f"{ent_att:.3f}", f"Ret: {last_e['Ent_Returns']:.2f} | Vol: {last_e['Ent_Vol']:.2f} | Skew: {last_e['Ent_Skew']:.2f}")
        with k2:
            stato_pct = "🟢 Zona Direzionale (<20°)" if pct_att < 20 else ("🔴 Zona Caotica (>80°)" if pct_att > 80 else "⚪ Regime Neutro (20°–80°)")
            st.metric("📊 Percentile Storico", f"{pct_att:.1f}° pct", stato_pct)
        with k3:
            st.metric(f"🧬 Permutation Entropy (m={meta_en['m']})", f"{perm_att:.3f}", f"Soglia P33: {p33_perm:.3f} ({'✅ Sotto P33' if perm_att < p33_perm else '⚪ Sopra P33'})")
        with k4:
            # Controllo discesa sincronizzata delle 3 entropie negli ultimi 5 giorni
            d_r = float(df_en["Ent_Returns"].diff(5).iloc[-1])
            d_v = float(df_en["Ent_Vol"].diff(5).iloc[-1])
            d_s = float(df_en["Ent_Skew"].diff(5).iloc[-1])
            tutti_giu = (d_r < 0) and (d_v < 0) and (d_s < 0)
            st.metric("📉 Sincronia 3 Entropie (5g)", "🟢 TUTTE IN CALO" if tutti_giu else "🟡 MISTA / IN SALITA", "Trend forte se tutte in calo")

        if pct_att < 20.0 or (tutti_giu and perm_att < p33_perm):
            st.success(f"🟢 **MERCATO ORDINATO E LEGGIBILE ({tk_en}):** Entropia al **{pct_att:.1f}° percentile** (Permutation Entropy: `{perm_att:.3f}` vs P33 `{p33_perm:.3f}`). Struttura favorevole a segnali direzionali.")
        elif pct_att > 80.0:
            st.error(f"🔴 **MERCATO CAOTICO E DISPERSO ({tk_en}):** Entropia al **{pct_att:.1f}° percentile** (> 80°). Alta probabilità di falsi breakout e rumore.")
        else:
            st.info(f"⚪ **REGIME INTERMEDIO ({tk_en}):** Entropia al **{pct_att:.1f}° percentile**. Attendi compressione sotto il 20° percentile o sotto P33 per massima leggibilità.")

        st.markdown("---")

        # ======================================================================
        # STUDIO 1 & STUDIO 2: PANORAMICA SHANNON + PERMUTATION ENTROPY (P33)
        # ======================================================================
        st.markdown("##### 📈 Studio 1 — Panoramica Shannon (Returns, Volatilità, Skewness) & 🧬 Studio 2 — Permutation Entropy (P33)")
        fig_s12 = make_subplots(
            rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.055,
            row_heights=[0.40, 0.32, 0.28],
            subplot_titles=(
                f"Prezzo Chiusura {tk_en} (Evidenziati in verde i momenti in cui tutte e 3 le entropie scendono)",
                "Studio 1 — Le 3 Entropie di Shannon (Returns, Volatilità, Skewness)",
                f"Studio 2 — Permutation Entropy (m={meta_en['m']}) vs Soglia P33 ({p33_perm:.3f})"
            )
        )

        fig_s12.add_trace(grp.Scatter(x=df_en.index, y=df_en["Close"], mode="lines", name=f"Prezzo {tk_en}", line=dict(color="#38bdf8", width=2.0)), row=1, col=1)

        mask_sync_down = (df_en["Ent_Returns"].diff(5) < 0) & (df_en["Ent_Vol"].diff(5) < 0) & (df_en["Ent_Skew"].diff(5) < 0) & (df_en["Pct_Storico"] < 35.0)
        df_sync = df_en[mask_sync_down]
        if not df_sync.empty:
            fig_s12.add_trace(grp.Scatter(
                x=df_sync.index, y=df_sync["Close"], mode="markers",
                name="🟢 3 Entropie in Calo (Trend Leggibile)",
                marker=dict(color="#22c55e", size=6, opacity=0.8)
            ), row=1, col=1)

        fig_s12.add_trace(grp.Scatter(x=df_en.index, y=df_en["Ent_Returns"], mode="lines", name="Entropia Returns", line=dict(color="#38bdf8", width=1.5)), row=2, col=1)
        fig_s12.add_trace(grp.Scatter(x=df_en.index, y=df_en["Ent_Vol"], mode="lines", name="Entropia Volatilità", line=dict(color="#f59e0b", width=1.5)), row=2, col=1)
        fig_s12.add_trace(grp.Scatter(x=df_en.index, y=df_en["Ent_Skew"], mode="lines", name="Entropia Skewness", line=dict(color="#c084fc", width=1.5)), row=2, col=1)

        fig_s12.add_trace(grp.Scatter(x=df_en.index, y=df_en["Ent_Perm"], mode="lines", name="Permutation Entropy", line=dict(color="#10b981", width=1.8)), row=3, col=1)
        fig_s12.add_hline(y=p33_perm, line_dash="dash", line_color="#22c55e", annotation_text=f"Soglia P33 ({p33_perm:.3f})", row=3, col=1)

        fig_s12.update_layout(
            template="plotly_dark", height=720, margin=dict(l=20, r=20, t=35, b=20), dragmode="pan",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        applica_crosshair_tv(fig_s12, hovermode="x", sync_all_x=True)
        st.plotly_chart(fig_s12, use_container_width=True, key=f"entropia_s12_{tk_en}", config={"scrollZoom": True})

        # ======================================================================
        # STUDIO 3 & STUDIO 4: REGIME FORWARD RETURNS + SCATTER (r & p-value)
        # ======================================================================
        st.markdown(f"##### 📊 Studio 3 — Regime → Forward Returns (+{fwd_h}g) & 🎯 Studio 4 — Scatter Entropia vs Ritorni")
        df_fwd_valid = df_en.dropna(subset=["Fwd_Ret"]).copy()

        c_s3, c_s4 = st.columns(2)
        with c_s3:
            orizz_list = [5, 10, 20, 40, 60]
            ret_low_ent, ret_mid_ent, ret_high_ent = [], [], []
            for h_i in orizz_list:
                fwd_s = ((df_en["Close"].shift(-h_i) - df_en["Close"]) / df_en["Close"]) * 100.0
                ret_low_ent.append(float(fwd_s[df_en["Pct_Storico"] <= 25.0].dropna().mean()))
                ret_mid_ent.append(float(fwd_s[(df_en["Pct_Storico"] > 25.0) & (df_en["Pct_Storico"] < 75.0)].dropna().mean()))
                ret_high_ent.append(float(fwd_s[df_en["Pct_Storico"] >= 75.0].dropna().mean()))

            fig_s3 = grp.Figure()
            x_h_lbl = [f"+{h_i}g" for h_i in orizz_list]
            fig_s3.add_trace(grp.Bar(x=x_h_lbl, y=ret_low_ent, name="🟢 Bassa Entropia (≤25° pct — Ordinato)", marker_color="#22c55e"))
            fig_s3.add_trace(grp.Bar(x=x_h_lbl, y=ret_mid_ent, name="⚪ Media Entropia (25°–75° pct)", marker_color="#64748b"))
            fig_s3.add_trace(grp.Bar(x=x_h_lbl, y=ret_high_ent, name="🔴 Alta Entropia (≥75° pct — Caotico)", marker_color="#ef4444"))
            fig_s3.add_hline(y=0, line_color="rgba(255,255,255,0.3)", line_width=1)
            fig_s3.update_layout(
                template="plotly_dark", barmode="group", height=390,
                title="Studio 3: Rendimento Futuro Medio per Regime di Entropia",
                yaxis_title="Rendimento Medio (%)", margin=dict(l=15, r=15, t=40, b=15),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
            )
            st.plotly_chart(fig_s3, use_container_width=True, key=f"entropia_s3_{tk_en}")

        with c_s4:
            if len(df_fwd_valid) >= 20:
                x_sc = df_fwd_valid["Ent_Media"].values
                y_sc = df_fwd_valid["Fwd_Ret"].values
                r_pearson, p_pearson = stats.pearsonr(x_sc, y_sc)
                m_reg, q_reg = np.polyfit(x_sc, y_sc, 1)
                x_line = np.linspace(float(np.min(x_sc)), float(np.max(x_sc)), 50)
                y_line = m_reg * x_line + q_reg

                fig_s4 = grp.Figure()
                fig_s4.add_trace(grp.Scatter(
                    x=x_sc, y=y_sc, mode="markers",
                    marker=dict(size=5, color="rgba(56, 189, 248, 0.45)"),
                    name="Giorni Storici",
                    hovertemplate="Entropia: %{x:.3f}<br>Rendimento +" + str(fwd_h) + "g: %{y:+.2f}%<extra></extra>"
                ))
                fig_s4.add_trace(grp.Scatter(
                    x=x_line, y=y_line, mode="lines",
                    line=dict(color="#facc15", width=2.4, dash="dash"),
                    name=f"Regressione (r={r_pearson:.2f}, p={p_pearson:.4f})"
                ))
                fig_s4.add_hline(y=0, line_color="rgba(255,255,255,0.25)", line_width=1)
                fig_s4.update_layout(
                    template="plotly_dark", height=390,
                    title=f"Studio 4: Scatter Entropia vs Ritorni +{fwd_h}g (r = {r_pearson:.3f} | p = {p_pearson:.4f})",
                    xaxis_title="Entropia Media di Shannon", yaxis_title=f"Rendimento +{fwd_h}g (%)",
                    margin=dict(l=15, r=15, t=40, b=15),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
                )
                st.plotly_chart(fig_s4, use_container_width=True, key=f"entropia_s4_{tk_en}")

        # ======================================================================
        # STUDIO 5 & STUDIO 6: PERCENTILE STORICO + HEATMAP STAGIONALE
        # ======================================================================
        st.markdown("##### 🌡️ Studio 5 — Percentile Storico (<20° Verde / >80° Rosso) & 📅 Studio 6 — Heatmap Stagionale")
        c_s5, c_s6 = st.columns([1.15, 1.0])

        with c_s5:
            fig_s5 = grp.Figure()
            fig_s5.add_trace(grp.Scatter(
                x=df_en.index, y=df_en["Pct_Storico"], mode="lines",
                name="Percentile Storico Entropia", line=dict(color="#38bdf8", width=1.8)
            ))
            fig_s5.add_hrect(y0=80, y1=100, fillcolor="rgba(239, 68, 68, 0.16)", line_width=0)
            fig_s5.add_hrect(y0=0, y1=20, fillcolor="rgba(34, 197, 94, 0.16)", line_width=0)
            fig_s5.add_hline(y=80, line_dash="dash", line_color="#ef4444", annotation_text="Zona Rossa (>80°) — Mercato Confuso")
            fig_s5.add_hline(y=20, line_dash="dash", line_color="#22c55e", annotation_text="Zona Verde (<20°) — Trend Chiaro")
            fig_s5.update_layout(
                template="plotly_dark", height=410,
                title=f"Studio 5: Percentile Storico Entropia (Oggi: {pct_att:.1f}° pct)",
                yaxis=dict(title="Percentile (0–100)", range=[0, 100]),
                margin=dict(l=15, r=15, t=40, b=15), showlegend=False
            )
            applica_crosshair_tv(fig_s5, hovermode="x", sync_all_x=False)
            st.plotly_chart(fig_s5, use_container_width=True, key=f"entropia_s5_{tk_en}", config={"scrollZoom": True})

        with c_s6:
            df_hm = pd.DataFrame({
                "Anno": df_en.index.year,
                "Mese": df_en.index.month,
                "Entropia": df_en["Ent_Media"].values
            })
            nomi_mesi_en = ["Gen", "Feb", "Mar", "Apr", "Mag", "Giu", "Lug", "Ago", "Set", "Ott", "Nov", "Dic"]
            piv_en = df_hm.pivot_table(index="Anno", columns="Mese", values="Entropia", aggfunc="mean").reindex(columns=range(1, 13))
            piv_en.columns = nomi_mesi_en

            z_en = piv_en.values
            txt_en = np.where(np.isnan(z_en), "", np.round(z_en, 2).astype(str))
            fig_s6 = grp.Figure(data=grp.Heatmap(
                z=z_en, x=piv_en.columns, y=piv_en.index,
                colorscale=[[0.0, "#22c55e"], [0.5, "#1e293b"], [1.0, "#ef4444"]],
                text=txt_en, texttemplate="%{text}", textfont=dict(size=10, color="white")
            ))
            fig_s6.update_layout(
                template="plotly_dark", height=410,
                title="Studio 6: Heatmap Stagionale (Verde = Ordinato | Rosso = Caotico)",
                yaxis=dict(autorange="reversed", dtick=1),
                margin=dict(l=15, r=15, t=40, b=15)
            )
            st.plotly_chart(fig_s6, use_container_width=True, key=f"entropia_s6_{tk_en}")

        # Pulsante Rapido verso TradingView Pro
        def _jump_en_tv(s_tk=tk_en):
            st.session_state["tv_test_tk"] = s_tk
            naviga_a("🧪 TradingView Pro")
        st.button(f"🧪 Apri Grafico Completo {tk_en} su TradingView Pro", use_container_width=True, on_click=_jump_en_tv, key=f"btn_en_tv_{tk_en}")
