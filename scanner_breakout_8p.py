import os
import requests
import numpy as np
import pandas as pd
import yfinance as yf
from scipy import stats
from scipy.signal import argrelextrema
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
        print("⚠️ ERRORE SECRETS: TELEGRAM_TOKEN o TELEGRAM_CHAT_ID non letti!")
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
        if res.status_code == 200:
            print("✅ Messaggio inviato correttamente su Telegram!")
            return True
        else:
            print(f"❌ Telegram API Error {res.status_code}: {res.text}")
            return False
    except Exception as e:
        print(f"❌ Eccezione connessione Telegram: {e}")
        return False


def ottieni_tutti_i_panieri(mercato="ALL"):
    panieri = {}

    # 1. PANIERI USA (Top 500 per Market Cap via Yahoo Screener)
    if mercato in ("USA", "ALL"):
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
                panieri["🇺🇸 USA — S&P 500 (Top 500)"] = ("SPY", list(dict.fromkeys(usa_syms))[:500])
        except Exception as e:
            print(f"Errore download USA: {e}")

    # 2. PANIERE ITALIA (FTSE MIB + Mid Cap .MI)
    if mercato in ("EU", "ITA", "ALL"):
        try:
            q_it = yf.EquityQuery("and", [yf.EquityQuery("eq", ["region", "it"]), yf.EquityQuery("eq", ["exchange", "MIL"])])
            res_it = yf.screen(q_it, size=120, sortField="intradaymarketcap", sortAsc=False)
            titoli_it = [str(q.get("symbol", "")).strip() for q in res_it.get("quotes", []) if str(q.get("symbol", "")).endswith(".MI")]
            if titoli_it:
                panieri["🇮🇹 ITALIA — FTSE MIB & Mid Cap (.MI)"] = ("FTSEMIB.MI", list(dict.fromkeys(titoli_it))[:100])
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
            panieri["🇪🇺 EUROPA — DAX, CAC, IBEX & AEX"] = ("^STOXX50E", list(dict.fromkeys(eu_list)))

    # 4. PANIERE CRYPTO (Top Capitalizzazione via Yahoo Screener Crypto)
    if mercato in ("CRYPTO", "ALL"):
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
                panieri["🪙 CRYPTO — Top Market Cap"] = ("BTC-USD", list(dict.fromkeys(coins))[:45])
        except Exception as e:
            print(f"Errore download Crypto: {e}")

    # 5. SETTORI USA & FUTURES MACRO
    if mercato in ("USA", "MACRO", "ALL"):
        panieri["📊 ETF SETTORIALI & FUTURES MACRO"] = ("SPY", [
            "XLK", "XLF", "XLC", "XLV", "XLY", "XLP", "XLE", "XLI", "XLB", "XLU", "XLRE",
            "SMH", "XBI", "ITA", "GLD", "SLV", "TLT", "GC=F", "SI=F", "CL=F", "ES=F", "NQ=F"
        ])

    return panieri


def calcola_poc(df, div=80):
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
    prices = [(bins[i] + bins[i + 1]) / 2.0 for i in range(div)]
    return float(prices[int(np.argmax(vols))])


def calcola_hurst(log_p):
    if len(log_p) < 40:
        return 0.50
    lags = range(10, min(35, len(log_p) // 2))
    tau = [max(1e-8, float(np.std(log_p[lg:] - log_p[:-lg]))) for lg in lags]
    if len(tau) < 5:
        return 0.50
    poly = np.polyfit(np.log(list(lags)), np.log(tau), 1)
    return float(np.clip(poly[0] * 2.0, 0.05, 0.95))


def calcola_irr_pac(prezzi_mensili, rata=500.0):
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
def valuta_breakout_8_pilastri(ticker, df_t, bm_close, benchmark_tk, rng_mc):
    c_s = df_t["Close"].astype(float)
    h_s = df_t["High"].astype(float)
    l_s = df_t["Low"].astype(float)
    o_s = df_t["Open"].astype(float)
    v_s = df_t["Volume"].astype(float)

    p_now = float(c_s.iloc[-1])

    # --- CONTROLLO TRIGGER TECNICO: ROTTURA SWING HIGH + MARUBOZU + RVOL ---
    ord_sw = 5
    sh_indices = argrelextrema(h_s.values[:-1], np.greater_equal, order=ord_sw)[0]
    if len(sh_indices) == 0:
        return None

    ultimo_sh_idx = int(sh_indices[-1])
    livello_sh = float(h_s.iloc[ultimo_sh_idx])
    massimo_intermedio = float(h_s.iloc[ultimo_sh_idx + 1 : -1].max()) if ultimo_sh_idx + 1 < len(h_s) - 1 else 0.0
    if massimo_intermedio > livello_sh:
        return None

    o_last, h_last, l_last = float(o_s.iloc[-1]), float(h_s.iloc[-1]), float(l_s.iloc[-1])
    rng_last = max(1e-6, h_last - l_last)
    body_last = p_now - o_last
    pct_maru = (body_last / rng_last) * 100.0

    vol_sma20 = float(v_s.iloc[-21:-1].mean()) if len(v_s) >= 21 else float(v_s.mean())
    rvol_now = float(v_s.iloc[-1]) / max(1.0, vol_sma20)

    hl_rng = (h_s - l_s).replace(0, np.nan)
    mf_vol = (((c_s - l_s) - (h_s - c_s)) / hl_rng).fillna(0.0) * v_s
    cmf_20 = float((mf_vol.rolling(20).sum() / v_s.rolling(20).sum().replace(0, np.nan)).iloc[-1])
    if np.isnan(cmf_20):
        cmf_20 = 0.0

    if not (p_now > livello_sh and body_last > 0 and pct_maru >= 75.0 and rvol_now >= 1.30 and cmf_20 > 0.0):
        return None

    # --- CALCOLO SCORE 8 PILASTRI (0 - 100) ---
    c_1y = c_s.tail(252)
    nuovi_max_1y = int(((c_1y >= c_1y.cummax()) & (c_1y > c_1y.shift(1).fillna(0))).sum())
    rs_3m = 0.0
    if not bm_close.empty and ticker != benchmark_tk:
        bm_al = bm_close.reindex(c_s.index).ffill().bfill()
        if len(bm_al) >= 64 and float(bm_al.iloc[-64]) > 0:
            rs_3m = float(((c_s.iloc[-1] / c_s.iloc[-64] - 1.0) - (bm_al.iloc[-1] / bm_al.iloc[-64] - 1.0)) * 100.0)
    pt_1 = (9 if nuovi_max_1y >= 15 else (5 if nuovi_max_1y >= 5 else 0)) + (6 if rs_3m > 0 else 0)

    irr_pac = calcola_irr_pac(c_s.resample("ME").last().dropna().tail(36).values)
    pt_2 = 10 if irr_pac >= 10.0 else (6 if irr_pac > 0.0 else 0)

    sma200 = float(c_s.rolling(200).mean().iloc[-1])
    dist_sma200 = ((p_now - sma200) / sma200) * 100.0 if sma200 > 0 else 0.0
    pt_3 = 10 if 0.0 <= dist_sma200 <= 35.0 else (5 if dist_sma200 > 35.0 else 0)

    poc_st = calcola_poc(df_t, div=80)
    poc_90 = calcola_poc(df_t.tail(90), div=60)
    sopra_st = (poc_st is not None) and (p_now >= poc_st)
    sopra_90 = (poc_90 is not None) and (p_now >= poc_90)
    pt_4 = 15 if (sopra_st and sopra_90) else (8 if (sopra_st or sopra_90) else 0)

    hurst_v = calcola_hurst(np.log(c_s.tail(126).values))
    pt_5 = 15 if hurst_v > 0.55 else (12 if hurst_v < 0.45 else 5)

    lr_arr = np.log(c_s / c_s.shift(1)).dropna().values
    cagr_ann = ((p_now / float(c_s.iloc[0])) ** (252.0 / len(lr_arr)) - 1.0) * 100.0
    _, pv_drift = stats.ttest_1samp(lr_arr, 0.0)
    mu_a, var_a = float(np.mean(lr_arr)) * 252.0, (float(np.std(lr_arr)) ** 2) * 252.0
    g_erg = (mu_a - 0.5 * var_a) * 100.0
    erg_idx = (g_erg / (mu_a * 100.0)) if mu_a > 0 else 0.0
    pt_6 = (8 if (cagr_ann > 0 and pv_drift < 0.05) else (4 if cagr_ann > 0 else 0)) + (7 if (erg_idx >= 0.50 and g_erg > 0) else (3 if g_erg > 0 else 0))

    vol_30d = pd.Series(lr_arr).rolling(30).std() * np.sqrt(252) * 100.0
    dd_ath = ((p_now - float(h_s.max())) / float(h_s.max())) * 100.0
    pt_7 = (5 if dd_ath >= -50.0 else 0) + (5 if (float(vol_30d.diff(7).iloc[-1]) < 0 or float(vol_30d.iloc[-1]) < 45.0) else 0)

    sl_swing = float(l_s.iloc[ultimo_sh_idx:].min())
    dist_sl = max(0.0001, p_now - sl_swing)
    dist_sl_pct = (dist_sl / p_now) * 100.0
    tp_1_3 = p_now + (3.0 * dist_sl)

    sim_20 = rng_mc.choice(lr_arr, size=(20, 400), replace=True)
    pend_20 = p_now * np.exp(np.sum(sim_20, axis=0))
    pup_20 = float(np.mean(pend_20 > p_now) * 100.0)
    var95_20 = float(np.percentile(((pend_20 - p_now) / p_now) * 100.0, 5))
    pt_8 = 10 if (pup_20 >= 53.0 and abs(var95_20) <= dist_sl_pct * 2.5) else (5 if pup_20 >= 50.0 else 0)

    score_tot = pt_1 + pt_2 + pt_3 + pt_4 + pt_5 + pt_6 + pt_7 + pt_8
    if score_tot < 75:
        return None

    # Controllo trimestrale solo sui titoli già promossi dall'8-Pilastri
    if check_earnings_antigap(ticker) <= 12:
        return None

    dec = 4 if ("-USD" in ticker or "=X" in ticker) else 2
    rischio_usd = CAPITALE_BASE * (RISCHIO_PCT / 100.0)
    pezzi = round(rischio_usd / dist_sl, 2)

    return {
        "ticker": ticker,
        "score": int(score_tot),
        "prezzo": round(p_now, dec),
        "swing_high": round(livello_sh, dec),
        "sl": round(sl_swing, dec),
        "tp": round(tp_1_3, dec),
        "pezzi": pezzi,
        "pct_maru": round(pct_maru, 1),
        "rvol": round(rvol_now, 2),
        "hurst": round(hurst_v, 2),
        "rs_3m": round(rs_3m, 1),
    }


def scansiona_breakout_paniere(nome_paniere, benchmark_tk, lista_tickers):
    print(f"🚀 Avvio scansione Breakout 8P su {nome_paniere} ({len(lista_tickers)} strumenti)...")
    rng_mc = np.random.default_rng(seed=42)
    segnali = []
    analizzati = 0

    df_bm = yf.download(tickers=benchmark_tk, period="3y", interval="1d", auto_adjust=True, multi_level_index=False, threads=False, progress=False)
    bm_close = df_bm["Close"].astype(float).dropna() if (df_bm is not None and not df_bm.empty) else pd.Series(dtype=float)

    for i in range(0, len(lista_tickers), 40):
        blocco = lista_tickers[i : i + 40]
        try:
            df_batch = yf.download(
                tickers=blocco,
                period="5y",
                interval="1d",
                group_by="ticker",
                auto_adjust=False,
                threads=False,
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

                if len(df_t) < 260:
                    continue

                analizzati += 1
                res = valuta_breakout_8_pilastri(tk, df_t, bm_close, benchmark_tk, rng_mc)
                if res:
                    segnali.append(res)
            except Exception:
                continue

    if segnali:
        segnali.sort(key=lambda x: x["score"], reverse=True)
        for chunk_idx in range(0, len(segnali), 10):
            sotto_lista = segnali[chunk_idx : chunk_idx + 10]
            righe_msg = [f"🚀 <b>BREAKOUT SWING HIGH + 8-PILASTRI — {nome_paniere}</b>\n"]
            for s in sotto_lista:
                tk_clean = s["ticker"].replace(".MI", "").replace("-USD", "")
                link_txt = f" | <a href='{APP_URL}/?ticker={quote(s['ticker'])}&tf=Giornaliero+(1D)'>Grafico</a>" if APP_URL else ""
                righe_msg.append(
                    f"🟢 <b>#{tk_clean}</b> — Score 8P: <b>{s['score']}/100</b> (Hurst: {s['hurst']} | RS 3M: {s['rs_3m']:+.1f}%){link_txt}\n"
                    f"   ▪️ Rottura Swing High: <code>{s['swing_high']}</code> → Close: <code>{s['prezzo']}</code>\n"
                    f"   ▪️ Candela: 🔥 Marubozu <b>{s['pct_maru']}%</b> | Volumi: <b>{s['rvol']}x RVOL</b>\n"
                    f"   ▪️ 🛑 SL (Swing Low): <code>{s['sl']}</code> | 🎯 TP (1:3): <code>{s['tp']}</code> | Taglia: <b>{s['pezzi']} Pz</b>\n"
                )
            invia_telegram("\n".join(righe_msg))
        print(f"✅ Inviati {len(segnali)} segnali Breakout 8-Pilastri per {nome_paniere}")
    else:
        print(f"⚪ Nessun Breakout 8-Pilastri rilevato oggi su {nome_paniere}")

    return analizzati, len(segnali)


if __name__ == "__main__":
    yf.set_tz_cache_location("/tmp/yf_cache")

    if os.getenv("TEST_TELEGRAM", "").strip().lower() == "true":
        ora_it = pd.Timestamp.now(tz="Europe/Rome").strftime("%d/%m/%Y %H:%M:%S")
        invia_telegram(f"🧪 <b>TEST COLLEGAMENTO OK!</b>\nModulo: <code>{os.path.basename(__file__)}</code>\n⏰ {ora_it}")

    mercato_target = os.getenv("MERCATO_TARGET", "ALL").upper()
    tutti_panieri = ottieni_tutti_i_panieri(mercato_target)

    tot_an, tot_seg = 0, 0
    riepilogo = []
    for nome_p, (bench_tk, lista_tk) in tutti_panieri.items():
        if lista_tk:
            an_p, seg_p = scansiona_breakout_paniere(nome_p, bench_tk, lista_tk)
            tot_an += an_p
            tot_seg += seg_p
            riepilogo.append(f"• {nome_p}: <b>{seg_p}</b> breakout su {an_p} titoli")

    if os.getenv("TEST_TELEGRAM", "").strip().lower() == "true" or tot_seg > 0:
        ora_fine = pd.Timestamp.now(tz="Europe/Rome").strftime("%H:%M:%S")
        invia_telegram(
            f"✅ <b>SCANNER BREAKOUT 8-PILASTRI COMPLETATO</b> ({ora_fine})\n\n"
            f"📊 <b>Analizzati:</b> {tot_an} titoli | <b>Breakout validi:</b> {tot_seg}\n"
            + "\n".join(riepilogo)
        )
