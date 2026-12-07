import os
import requests
import numpy as np
import pandas as pd
import yfinance as yf
from scipy import stats
from sklearn.ensemble import RandomForestClassifier
from urllib.parse import quote
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
APP_URL = os.getenv("STREAMLIT_APP_URL", "").rstrip("/")
CAPITALE_BASE = float(os.getenv("CAPITALE_OPERATIVO", "10000"))
RISCHIO_PCT = float(os.getenv("RISCHIO_TRADE_PCT", "1.0"))


def invia_telegram(testo):
    if not BOT_TOKEN or not CHAT_ID:
        print("⚠️ TELEGRAM_TOKEN o TELEGRAM_CHAT_ID mancanti.")
        return False
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": int(CHAT_ID),
        "text": testo,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    try:
        res = requests.post(url, json=payload, timeout=12)
        return res.status_code == 200
    except Exception as e:
        print(f"Errore Telegram: {e}")
        return False


def _parse_mc(val):
    try:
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


def ottieni_tutti_i_panieri(mercato="ALL"):
    panieri = {}
    headers_nq = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://nasdaq.com",
        "Referer": "https://nasdaq.com"
    }

    # 1. PANIERI USA (S&P 500 completo + NASDAQ 100)
    if mercato in ("USA", "ALL"):
        try:
            res = requests.get("https://nasdaq.com", headers=headers_nq, timeout=15)
            if res.status_code == 200:
                rows = res.json().get("data", {}).get("rows", [])
                cand = []
                for r in rows:
                    sym = str(r.get("symbol", "")).strip()
                    if sym and sym.isalpha() and len(sym) <= 5:
                        mc = _parse_mc(r.get("marketCap", "0"))
                        if mc > 0:
                            cand.append((sym, mc))
                cand.sort(key=lambda x: x[1], reverse=True)
                panieri["🇺🇸 USA — S&P 500 (Top 500)"] = [s for s, _ in cand[:500]]
        except Exception as e:
            print(f"Errore download S&P 500: {e}")

    # 2. PANIERE ITALIA (FTSE MIB + Mid Cap .MI via Yahoo Screener)
    if mercato in ("EU", "ITA", "ALL"):
        try:
            q_it = yf.EquityQuery("and", [yf.EquityQuery("eq", ["region", "it"]), yf.EquityQuery("eq", ["exchange", "MIL"])])
            res_it = yf.screen(q_it, size=120, sortField="intradaymarketcap", sortAsc=False)
            titoli_it = [str(q.get("symbol", "")).strip() for q in res_it.get("quotes", []) if str(q.get("symbol", "")).endswith(".MI")]
            if titoli_it:
                panieri["🇮🇹 ITALIA — FTSE MIB & Mid Cap (.MI)"] = list(dict.fromkeys(titoli_it))[:100]
        except Exception as e:
            print(f"Errore download Italia: {e}")

    # 3. PANIERE EUROPA (DAX 40 + CAC 40 + IBEX 35 + AEX 25)
    if mercato in ("EU", "ALL"):
        eu_list = []
        for reg, exch, suf, n_top in [("de", "GER", ".DE", 40), ("fr", "PAR", ".PA", 40), ("es", "MCE", ".MC", 25), ("nl", "AMS", ".AS", 20)]:
            try:
                q_eu = yf.EquityQuery("and", [yf.EquityQuery("eq", ["region", reg]), yf.EquityQuery("eq", ["exchange", exch])])
                res_eu = yf.screen(q_eu, size=n_top + 10, sortField="intradaymarketcap", sortAsc=False)
                eu_list.extend([str(q.get("symbol", "")).strip() for q in res_eu.get("quotes", []) if str(q.get("symbol", "")).endswith(suf)][:n_top])
            except Exception:
                continue
        if eu_list:
            panieri["🇪🇺 EUROPA — DAX, CAC, IBEX & AEX"] = list(dict.fromkeys(eu_list))

    # 4. PANIERE CRYPTO (Top 50 Capitalizzazione via CoinPaprika)
    if mercato in ("CRYPTO", "ALL"):
        stable = {"USDT", "USDC", "DAI", "FDUSD", "TUSD", "USDE", "BUSD", "USDS", "PYUSD", "WBTC", "STETH"}
        try:
            res_cp = requests.get("https://coinpaprika.com", timeout=15)
            if res_cp.status_code == 200:
                dati_cp = sorted(res_cp.json(), key=lambda x: int(x.get("rank") or 999999))
                coins = [f"{str(c.get('symbol', '')).upper()}-USD" for c in dati_cp if str(c.get("symbol", "")).upper() not in stable and str(c.get("symbol", "")).isalnum()]
                panieri["🪙 CRYPTO — Top 50 Market Cap"] = list(dict.fromkeys(coins))[:50]
        except Exception as e:
            print(f"Errore download Crypto: {e}")

    # 5. SETTORI USA & FUTURES MACRO
    if mercato in ("USA", "MACRO", "ALL"):
        panieri["📊 ETF SETTORIALI & FUTURES MACRO"] = [
            "XLK", "XLF", "XLC", "XLV", "XLY", "XLP", "XLE", "XLI", "XLB", "XLU", "XLRE",
            "SMH", "XBI", "ITA", "GLD", "SLV", "TLT", "GC=F", "SI=F", "CL=F", "ES=F", "NQ=F"
        ]

    return panieri


def calcola_poc_storico(df, div=100):
    p_min, p_max = float(df["Low"].min()), float(df["High"].max())
    if p_max - p_min <= 0:
        return p_min
    bins = np.linspace(p_min, p_max, div + 1)
    vols = np.zeros(div)
    for h, l, v in zip(df["High"].values, df["Low"].values, df["Volume"].values):
        if v <= 0 or h == l:
            continue
        mask = (bins[1:] >= l) & (bins[:-1] <= h)
        vols[mask] += v / max(1, np.sum(mask))
    prices = [(bins[i] + bins[i + 1]) / 2.0 for i in range(div)]
    return float(prices[int(np.argmax(vols))])


def check_earnings_antigap(ticker):
    if any(x in ticker for x in ["-USD", "=F", "=X", "^"]):
        return 999
    try:
        ed = yf.Ticker(ticker).get_earnings_dates(limit=6)
        if ed is not None and not ed.empty:
            ed_idx = pd.to_datetime(ed.index).tz_localize(None)
            oggi = pd.Timestamp.now().tz_localize(None)
            fut = ed_idx[ed_idx >= oggi]
            if len(fut) > 0:
                return int((fut.min() - oggi).days)
    except Exception:
        pass
    return 999
def audit_ai_6_filtri(ticker, df_det, poc_st, tolleranza_pct=2.5):
    c_det = df_det["Close"].astype(float)
    h_det = df_det["High"].astype(float)
    l_det = df_det["Low"].astype(float)
    o_det = df_det["Open"].astype(float)

    p_now = float(c_det.iloc[-1])
    dist_poc = ((p_now - poc_st) / poc_st) * 100.0 if poc_st > 0 else 999.0

    # Filtro preliminare: prezzo entro +-2.5% dal POC Storico
    if abs(dist_poc) > tolleranza_pct:
        return None

    # 1. Earnings Anti-Gap (> 12 giorni)
    gg_earn = check_earnings_antigap(ticker)
    if gg_earn <= 12:
        return None

    # 2. ATR & Livelli Operativi (SL 1.5x ATR | TP 3.0x ATR)
    tr = pd.concat([h_det - l_det, (h_det - c_det.shift(1)).abs(), (l_det - c_det.shift(1)).abs()], axis=1).max(axis=1)
    atr_14 = float(tr.rolling(14).mean().bfill().iloc[-1])
    sl_p = p_now - (1.5 * atr_14)
    tp_p = p_now + (3.0 * atr_14)
    res_10g = float(h_det.iloc[-11:-1].max())

    # 3. Trigger Strutturale (10g) + Candela Marubozu (>= 70%) o Bullish Engulfing
    o_last, h_last, l_last = float(o_det.iloc[-1]), float(h_det.iloc[-1]), float(l_det.iloc[-1])
    o_prev, c_prev = float(o_det.iloc[-2]), float(c_det.iloc[-2])
    rng = max(1e-6, h_last - l_last)
    body = p_now - o_last
    pct_body = (body / rng) * 100.0

    is_maru = (body > 0) and (pct_body >= 70.0)
    is_engulf = (c_prev < o_prev) and (p_now > o_last) and (o_last <= c_prev * 1.002) and (p_now >= o_prev)
    rottura_ok = (p_now > res_10g) and (is_maru or is_engulf)
    nome_candela = f"Marubozu ({pct_body:.0f}%)" if is_maru else ("Bullish Engulfing" if is_engulf else "Standard")

    # 4. Esponente di Hurst (126g)
    lp = np.log(c_det.tail(126).values)
    lags = range(10, 40)
    tau = [max(1e-8, float(np.std(lp[lg:] - lp[:-lg]))) for lg in lags]
    hurst = float(np.clip(np.polyfit(np.log(list(lags)), np.log(tau), 1)[0] * 2.0, 0.05, 0.95))

    # 5. Volatilità 30g, Cluster Poisson, Z-Score (50) & RSI (14)
    lr = np.log(c_det / c_det.shift(1)).dropna()
    vol30 = lr.rolling(30).std() * np.sqrt(252) * 100.0
    vol_calo = float(vol30.diff(7).iloc[-1]) < 0

    sog_crash = float(lr.mean()) - 2.0 * float(lr.std())
    isc = (lr <= sog_crash).astype(int)
    kc = int(isc.rolling(20).sum().tail(10).max())
    pval_pois = float(1.0 - stats.poisson.cdf(kc - 1, mu=max(1e-6, float(isc.mean()) * 20))) if kc > 0 else 1.0

    ma50, sd50 = c_det.rolling(50).mean(), c_det.rolling(50).std().replace(0, 1e-6)
    z_s = (c_det - ma50) / sd50
    z_now = float(z_s.iloc[-1])

    dc = c_det.diff()
    rsi_s = 100.0 - (100.0 / (1.0 + dc.where(dc > 0, 0).rolling(14).mean() / (-dc.where(dc < 0, 0)).rolling(14).mean().replace(0, 1e-5)))
    rsi_now = float(rsi_s.iloc[-1])

    # 6. Classificatore Random Forest AI
    prob_ai = 50.0
    try:
        sma200 = c_det.rolling(200).mean()
        dist_sma = ((c_det - sma200) / sma200) * 100.0
        sig_ai = ((z_s <= -1.2) & (z_s.shift(1) > -1.2)).astype(int).to_numpy()
        ca, ha, la, atra = c_det.to_numpy(), h_det.to_numpy(), l_det.to_numpy(), tr.rolling(14).mean().to_numpy()
        da, za, ra, va = dist_sma.to_numpy(), z_s.to_numpy(), rsi_s.to_numpy(), vol30.reindex(c_det.index).bfill().to_numpy()

        X_r, y_r = [], []
        for idx_i in range(205, len(ca) - 20):
            if sig_ai[idx_i] == 1 and atra[idx_i] > 0 and not np.isnan(da[idx_i]):
                ep_i, sl_i, tp_i = ca[idx_i], ca[idx_i] - 1.5 * atra[idx_i], ca[idx_i] + 3.0 * atra[idx_i]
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
            clf = RandomForestClassifier(n_estimators=120, max_depth=3, random_state=42, class_weight="balanced")
            clf.fit(np.array(X_r), np.array(y_r))
            prob_ai = round(float(clf.predict_proba(np.array([[da[-1], za[-1], ra[-1], va[-1]]]))[0, 1]) * 100.0, 1)
    except Exception:
        prob_ai = 50.0

    # Punteggio Finale (0 - 100)
    score = 15
    score += 20 if (vol_calo and pval_pois < 0.10) else (15 if vol_calo else 0)
    score += 15 if hurst <= 0.50 else 8
    score += 15 if (z_now <= -1.0 or rsi_now <= 45.0) else 5
    score += 15 if prob_ai >= 58.0 else (8 if prob_ai >= 50.0 else 0)
    score += 20 if rottura_ok else 0

    if score >= 70 and rottura_ok:
        rischio_monetario = CAPITALE_BASE * (RISCHIO_PCT / 100.0)
        pezzi = round(rischio_monetario / max(0.01, p_now - sl_p), 2)
        return {
            "ticker": ticker,
            "score": score,
            "prob_ai": prob_ai,
            "prezzo": round(p_now, 2),
            "poc": round(poc_st, 2),
            "dist_poc": round(dist_poc, 2),
            "sl": round(sl_p, 2),
            "tp": round(tp_p, 2),
            "pezzi": pezzi,
            "candela": nome_candela,
            "hurst": round(hurst, 2),
        }
    return None
  
def scansiona_paniere_completo(nome_paniere, lista_tickers):
    print(f"🔍 Avvio scansione {nome_paniere} ({len(lista_tickers)} strumenti)...")
    segnali_trovati = []

    for i in range(0, len(lista_tickers), 40):
        blocco = lista_tickers[i : i + 40]
        try:
            df_batch = yf.download(
                tickers=blocco,
                period="10y",
                interval="1d",
                group_by="ticker",
                auto_adjust=False,
                threads=True,
                progress=False,
            )
        except Exception:
            continue

        for tk in blocco:
            try:
                if isinstance(df_batch.columns, pd.MultiIndex):
                    if tk not in df_batch.columns.get_level_values(0):
                        continue
                    df_t = df_batch[tk].dropna(subset=["Open", "High", "Low", "Close", "Volume"])
                else:
                    df_t = df_batch.dropna(subset=["Open", "High", "Low", "Close", "Volume"])

                if len(df_t) < 250:
                    continue

                poc_st = calcola_poc_storico(df_t)
                esito = audit_ai_6_filtri(tk, df_t, poc_st, tolleranza_pct=2.5)
                if esito:
                    segnali_trovati.append(esito)
            except Exception:
                continue

    if segnali_trovati:
        segnali_trovati.sort(key=lambda x: x["score"], reverse=True)
        # Suddivide in messaggi da max 10 titoli per non superare il limite caratteri di Telegram
        for chunk_idx in range(0, len(segnali_trovati), 10):
            sotto_lista = segnali_trovati[chunk_idx : chunk_idx + 10]
            righe_msg = [f"🎯 <b>RADAR POC &amp; AUDIT AI — {nome_paniere}</b>\n"]
            for s in sotto_lista:
                tk_clean = s["ticker"].replace(".MI", "").replace("-USD", "")
                link_txt = f" | <a href='{APP_URL}/?ticker={quote(s['ticker'])}&tf=Giornaliero+(1D)'>Grafico</a>" if APP_URL else ""
                righe_msg.append(
                    f"🟢 <b>#{tk_clean}</b> — Score: <b>{s['score']}/100</b> (AI: {s['prob_ai']}%){link_txt}\n"
                    f"   ▪️ Prezzo: <code>{s['prezzo']}</code> | POC: <code>{s['poc']}</code> ({s['dist_poc']:+.2f}%)\n"
                    f"   ▪️ Trigger: {s['candela']} | Hurst: {s['hurst']}\n"
                    f"   ▪️ 🛑 SL: <code>{s['sl']}</code> | 🎯 TP: <code>{s['tp']}</code> | Taglia: <b>{s['pezzi']} Pz</b>\n"
                )
            invia_telegram("\n".join(righe_msg))
        print(f"✅ Inviati {len(segnali_trovati)} segnali per {nome_paniere}")
    else:
        print(f"⚪ Nessun Semaforo Verde oggi su {nome_paniere}")


if __name__ == "__main__":
    mercato_target = os.getenv("MERCATO_TARGET", "ALL").upper()
    tutti_panieri = ottieni_tutti_i_panieri(mercato_target)
    for nome_p, lista_tk in tutti_panieri.items():
        if lista_tk:
            scansiona_paniere_completo(nome_p, lista_tk)  
if os.getenv("TEST_TELEGRAM", "").lower() == "true":
    invia_telegram(f"🧪 <b>TEST COLLEGAMENTO OK!</b>\nModulo attivo: <code>{os.path.basename(__file__)}</code>\n⏰ Orario server: {pd.Timestamp.now(tz='Europe/Rome').strftime('%d/%m/%Y %H:%M:%S')}")
