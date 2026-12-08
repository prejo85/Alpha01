import os
import json
import requests
import numpy as np
import pandas as pd
import yfinance as yf
from scipy import stats
from sklearn.ensemble import RandomForestClassifier
from urllib.parse import quote

T_ID = (os.getenv("TELEGRAM_CHAT_ID") or "2072895073").strip()
BOT_TOKEN = (os.getenv("TELEGRAM_TOKEN") or "").strip()
APP_URL = (os.getenv("STREAMLIT_APP_URL") or "").strip().rstrip("/")

CAPITALE_OPERATIVO = 10000.0
RISCHIO_PCT = 1.0
MIN_PROB_AI = 55.0
RR_MINIMO = 2.0


def invia_telegram(testo: str) -> bool:
    if not BOT_TOKEN:
        print("❌ TELEGRAM_TOKEN mancante.")
        return False
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": int(T_ID),
        "text": testo,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }
    try:
        res = requests.post(url, data=json.dumps(payload), headers={"Content-Type": "application/json"}, timeout=15)
        if res.status_code == 200:
            print("✅ Messaggio inviato su Telegram!")
            return True
        else:
            print(f"❌ Errore API Telegram ({res.status_code}): {res.text}")
            return False
    except Exception as e:
        print(f"❌ Eccezione Telegram: {e}")
        return False


def ottieni_tutti_i_panieri():
    panieri = {}

    # 1. USA — S&P 500 (Top 500 per Market Cap via Yahoo Screener)
    try:
        q_us = yf.EquityQuery("and", [
            yf.EquityQuery("eq", ["region", "us"]),
            yf.EquityQuery("is-in", ["exchange", "NMS", "NYQ"])
        ])
        usa_syms = []
        for offset in (0, 250):
            res_us = yf.screen(q_us, size=250, offset=offset, sortField="intradaymarketcap", sortAsc=False)
            for q in res_us.get("quotes", []):
                sym = str(q.get("symbol", "")).strip()
                if sym and "." not in sym and "-" not in sym:
                    usa_syms.append(sym)
        if usa_syms:
            panieri["🇺🇸 USA — S&P 500 (Top 500)"] = list(dict.fromkeys(usa_syms))[:500]
    except Exception as e:
        print(f"Errore download USA: {e}")

    # 2. ITALIA — FTSE MIB & Mid Cap (.MI)
    try:
        q_it = yf.EquityQuery("and", [
            yf.EquityQuery("eq", ["region", "it"]),
            yf.EquityQuery("eq", ["exchange", "MIL"])
        ])
        res_it = yf.screen(q_it, size=120, sortField="intradaymarketcap", sortAsc=False)
        titoli_it = [str(q.get("symbol", "")).strip() for q in res_it.get("quotes", []) if str(q.get("symbol", "")).endswith(".MI")]
        if titoli_it:
            panieri["🇮🇹 ITALIA — FTSE MIB & Mid Cap (.MI)"] = list(dict.fromkeys(titoli_it))[:100]
    except Exception as e:
        print(f"Errore download Italia: {e}")

    # 3. EUROPA — DAX 40, CAC 40, IBEX 35 & AEX 25
    eu_list = []
    for reg, exch, suf, n_top in [("de", "GER", ".DE", 40), ("fr", "PAR", ".PA", 40), ("es", "MCE", ".MC", 25), ("nl", "AMS", ".AS", 20)]:
        try:
            q_eu = yf.EquityQuery("and", [
                yf.EquityQuery("eq", ["region", reg]),
                yf.EquityQuery("eq", ["exchange", exch])
            ])
            res_eu = yf.screen(q_eu, size=n_top + 10, sortField="intradaymarketcap", sortAsc=False)
            eu_list.extend([str(q.get("symbol", "")).strip() for q in res_eu.get("quotes", []) if str(q.get("symbol", "")).endswith(suf)][:n_top])
        except Exception:
            continue
    if eu_list:
        panieri["🇪🇺 EUROPA — DAX, CAC, IBEX & AEX"] = list(dict.fromkeys(eu_list))

    # 4. CRYPTO — Top Capitalizzazione via Yahoo Screener Crypto
    try:
        q_cr = yf.EquityQuery("and", [
            yf.EquityQuery("eq", ["currency", "USD"]),
            yf.EquityQuery("gt", ["intradaymarketcap", 500000000])
        ])
        res_cr = yf.screen(q_cr, size=60, sortField="intradaymarketcap", sortAsc=False, predefined="all_cryptocurrencies_us")
        stable_pref = ("USDT-", "USDC-", "DAI-", "FDUSD-", "TUSD-", "USDE-", "BUSD-", "USDS-", "PYUSD-", "WBTC-", "STETH-", "WSTETH-")
        coins = [
            str(q.get("symbol", "")).strip()
            for q in res_cr.get("quotes", [])
            if str(q.get("symbol", "")).endswith("-USD") and not str(q.get("symbol", "")).startswith(stable_pref)
        ]
        if coins:
            panieri["🪙 CRYPTO — Top Market Cap"] = list(dict.fromkeys(coins))[:45]
    except Exception as e:
        print(f"Errore download Crypto: {e}")

    # 5. SETTORI USA & FUTURES MACRO
    panieri["📊 ETF SETTORIALI & FUTURES MACRO"] = [
        "XLK", "XLF", "XLC", "XLV", "XLY", "XLP", "XLE", "XLI", "XLB", "XLU", "XLRE",
        "SMH", "XBI", "ITA", "GLD", "SLV", "TLT", "GC=F", "SI=F", "CL=F", "ES=F", "NQ=F"
    ]

    return panieri


def calc_poc(df: pd.DataFrame, div: int = 80):
    if df.empty:
        return None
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
    prices = [float((bins[i] + bins[i + 1]) / 2) for i in range(div)]
    return prices[int(np.argmax(vols))]


def check_earnings_gap(tk: str) -> tuple[int, str]:
    if any(x in tk for x in ["-USD", "=F", "=X", "^"]):
        return 999, "N/A"
    try:
        ed = yf.Ticker(tk).get_earnings_dates(limit=6)
        if ed is None or ed.empty:
            return 999, "N/D"
        ed_idx = pd.to_datetime(ed.index).tz_localize(None)
        oggi = pd.Timestamp.now().tz_localize(None)
        fut = ed_idx[ed_idx >= oggi]
        if len(fut) > 0:
            gg = int((fut.min() - oggi).days)
            return gg, f"Tra {gg}g ({fut.min().strftime('%d/%m')})"
    except Exception:
        pass
    return 999, "N/D"
    
def stima_prob_ai(df_in: pd.DataFrame, tipo_setup: str, macro_bull: bool) -> float:
    c_s = df_in["Close"].astype(float)
    h_s = df_in["High"].astype(float)
    l_s = df_in["Low"].astype(float)
    if len(c_s) < 350:
        return 50.0

    tr = pd.concat([h_s - l_s, (h_s - c_s.shift(1)).abs(), (l_s - c_s.shift(1)).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14).mean()
    sma200 = c_s.rolling(200).mean()
    dist_sma = ((c_s - sma200) / sma200) * 100.0
    ma50 = c_s.rolling(50).mean()
    sd50 = c_s.rolling(50).std().replace(0, 1e-6)
    z_sc = (c_s - ma50) / sd50
    dc = c_s.diff()
    rsi = 100.0 - (100.0 / (1.0 + dc.where(dc > 0, 0).rolling(14).mean() / (-dc.where(dc < 0, 0)).rolling(14).mean().replace(0, 1e-5)))
    vol30 = np.log(c_s / c_s.shift(1)).rolling(30).std() * np.sqrt(252) * 100.0

    if "BREAKOUT" in tipo_setup:
        sig = (c_s > h_s.rolling(20).max().shift(1)).astype(int).to_numpy()
    else:
        sig = ((z_sc <= -1.5) & (z_sc.shift(1) > -1.5)).astype(int).to_numpy()

    c_a, h_a, l_a, atr_a = c_s.to_numpy(), h_s.to_numpy(), l_s.to_numpy(), atr.to_numpy()
    d_a, z_a, r_a, v_a = dist_sma.to_numpy(), z_sc.to_numpy(), rsi.to_numpy(), vol30.to_numpy()

    X_rows, y_rows = [], []
    for i in range(205, len(c_a) - 20):
        if sig[i] == 1:
            ep, at = float(c_a[i]), float(atr_a[i])
            if np.isnan(at) or at <= 0 or np.isnan(d_a[i]):
                continue
            sl_l = ep - 1.5 * at
            tp_l = ep + (1.5 * RR_MINIMO) * at
            lbl = 0
            for stp in range(1, 21):
                if float(l_a[i + stp]) <= sl_l:
                    lbl = 0
                    break
                if float(h_a[i + stp]) >= tp_l:
                    lbl = 1
                    break
            X_rows.append([float(d_a[i]), float(z_a[i]), float(r_a[i]), float(v_a[i])])
            y_rows.append(lbl)

    if len(X_rows) < 25 or len(set(y_rows)) < 2:
        return 50.0

    clf = RandomForestClassifier(n_estimators=120, max_depth=3, min_samples_leaf=4, random_state=42, class_weight="balanced")
    clf.fit(np.array(X_rows), np.array(y_rows))
    x_now = np.array([[float(d_a[-1]), float(z_a[-1]), float(r_a[-1]), float(v_a[-1])]])
    prob_win = float(clf.predict_proba(x_now)[0, -1]) * 100.0
    if not macro_bull:
        prob_win *= 0.90
    return round(prob_win, 1)


def esegui_routine_settimanale():
    yf.set_tz_cache_location("/tmp/yf_cache")

    df_mac = yf.download(["^GSPC", "^VIX"], period="1y", interval="1d", auto_adjust=True, threads=False, progress=False)
    macro_bull, vix_now = True, 18.0
    if df_mac is not None and not df_mac.empty and isinstance(df_mac.columns, pd.MultiIndex):
        c_mac = df_mac["Close"]
        if "^GSPC" in c_mac.columns and len(c_mac["^GSPC"].dropna()) >= 200:
            spx_s = c_mac["^GSPC"].dropna()
            macro_bull = float(spx_s.iloc[-1]) >= float(spx_s.rolling(200).mean().iloc[-1])
        if "^VIX" in c_mac.columns and not c_mac["^VIX"].dropna().empty:
            vix_now = float(c_mac["^VIX"].dropna().iloc[-1])

    stato_macro_txt = "🟢 RISK-ON (S&P > SMA200)" if macro_bull else "🔴 RISK-OFF (Difensivo)"
    rischio_usd = CAPITALE_OPERATIVO * (RISCHIO_PCT / 100.0)

    panieri_live = ottieni_tutti_i_panieri()

    invia_telegram(
        f"📅 <b>ROUTINE SETTIMANALE QUANTANALISYS PRO</b>\n"
        f"🌐 <b>Regime Macro:</b> {stato_macro_txt} | VIX: <code>{vix_now:.1f}</code>\n"
        f"<i>Avvio scansione AI dinamica su {len(panieri_live)} panieri live...</i>"
    )

    tot_analizzati = 0
    tot_promossi = 0
    riepilogo_panieri = []

    for nome_pan, tickers in panieri_live.items():
        if not tickers:
            continue
        print(f"🔍 Scansione {nome_pan} ({len(tickers)} titoli)...")
        candidati = []
        analizzati_pan = 0

        for i in range(0, len(tickers), 40):
            blocco = tickers[i : i + 40]
            try:
                df_batch = yf.download(
                    tickers=blocco,
                    period="5y",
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
                    if isinstance(df_batch.columns, pd.MultiIndex):
                        if tk not in df_batch.columns.get_level_values(0):
                            continue
                        df_t = df_batch[tk].dropna(subset=["Open", "High", "Low", "Close", "Volume"])
                    else:
                        df_t = df_batch.dropna(subset=["Open", "High", "Low", "Close", "Volume"])

                    if len(df_t) < 260:
                        continue

                    analizzati_pan += 1
                    c_s = df_t["Close"].astype(float)
                    h_s = df_t["High"].astype(float)
                    l_s = df_t["Low"].astype(float)
                    p_now = float(c_s.iloc[-1])

                    lr = np.log(c_s / c_s.shift(1)).dropna().values
                    cagr = ((p_now / float(c_s.iloc[0])) ** (252.0 / len(lr)) - 1.0) * 100.0
                    _, pv_d = stats.ttest_1samp(lr, 0.0)

                    lp_126 = np.log(c_s.tail(126).values)
                    lgs = range(10, 40)
                    tau = [max(1e-8, np.std(lp_126[lg:] - lp_126[:-lg])) for lg in lgs]
                    hurst_v = float(np.clip(np.polyfit(np.log(list(lgs)), np.log(tau), 1)[0] * 2.0, 0.05, 0.95))

                    sma200_now = float(c_s.rolling(200).mean().iloc[-1])
                    dist_sma_now = ((p_now - sma200_now) / sma200_now) * 100.0
                    poc_90 = calc_poc(df_t.tail(90), div=60)

                    tr = pd.concat([h_s - l_s, (h_s - c_s.shift(1)).abs(), (l_s - c_s.shift(1)).abs()], axis=1).max(axis=1)
                    atr_now = float(tr.rolling(14).mean().iloc[-1])

                    sc_brk = (25 if (cagr > 0 and pv_d < 0.05) else 0) + (20 if hurst_v >= 0.52 else 0) + (30 if (p_now > sma200_now and poc_90 and p_now >= poc_90) else 0)
                    sc_bot = (35 if dist_sma_now <= -15.0 else 0) + (25 if hurst_v <= 0.48 else 0) + (15 if p_now > float(c_s.iloc[-2]) else 0)

                    tipo_setup = "🚀 BREAKOUT" if sc_brk >= sc_bot else "🔄 BOTTOM"
                    prob_ai = stima_prob_ai(df_t, tipo_setup, macro_bull)
                    if prob_ai < MIN_PROB_AI:
                        continue

                    score_tot = min(100, max(sc_brk, sc_bot) + (20 if prob_ai >= 65 else 10))
                    if score_tot < 65:
                        continue

                    gg_earn, lbl_earn = check_earnings_gap(tk)
                    if gg_earn <= 12:
                        continue

                    dec = 4 if ("-USD" in tk or "=X" in tk) else 2
                    if tipo_setup == "🚀 BREAKOUT":
                        entry_p = round(float(h_s.tail(20).max()) * 1.001, dec)
                    else:
                        entry_p = round(float(h_s.iloc[-1]) * 1.001, dec)

                    sl_p = round(entry_p - 1.5 * atr_now, dec)
                    tp_p = round(entry_p + RR_MINIMO * (entry_p - sl_p), dec)
                    taglia_pz = round(rischio_usd / max(0.0001, entry_p - sl_p), 2)

                    candidati.append({
                        "tk": tk, "setup": tipo_setup, "score": score_tot, "ai": prob_ai,
                        "entry": entry_p, "sl": sl_p, "tp": tp_p, "pz": taglia_pz, "earn": lbl_earn
                    })
                except Exception:
                    continue

        tot_analizzati += analizzati_pan
        candidati.sort(key=lambda x: (x["score"], x["ai"]), reverse=True)
        top3 = candidati[:3]
        tot_promossi += len(top3)
        riepilogo_panieri.append(f"• {nome_pan}: <b>{len(top3)}</b> setup su {analizzati_pan} titoli")

        if top3:
            righe_pan = [f"🏆 <b>TOP SETUP {nome_pan}:</b>\n"]
            for c in top3:
                tk_clean = c["tk"].replace(".MI", "").replace("-USD", "")
                link_txt = f" | <a href='{APP_URL}/?ticker={quote(c['tk'])}'>Grafico</a>" if APP_URL else ""
                righe_pan.append(
                    f"{c['setup']} <b>#{tk_clean}</b> (Score: {c['score']}/100 | AI: {c['ai']}%){link_txt}\n"
                    f"   ▪️ Entry: <code>{c['entry']}</code> | SL: <code>{c['sl']}</code> | TP: <code>{c['tp']}</code>\n"
                    f"   ▪️ Taglia: <b>{c['pz']} Pz</b> | Earnings: {c['earn']}\n"
                )
            invia_telegram("\n".join(righe_pan))

    ora_fine = pd.Timestamp.now(tz="Europe/Rome").strftime("%H:%M:%S")
    msg_chiusura = (
        f"✅ <b>SCANSIONE SETTIMANALE COMPLETATA</b> ({ora_fine})\n\n"
        f"📊 <b>Totale analizzati:</b> {tot_analizzati} titoli | <b>Setup validi:</b> {tot_promossi}\n"
        + "\n".join(riepilogo_panieri)
    )
    invia_telegram(msg_chiusura)
    print("✅ Routine settimanale completata.")


if __name__ == "__main__":
    esegui_routine_settimanale()
