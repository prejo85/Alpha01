import os
import json
import requests
import numpy as np
import pandas as pd
import yfinance as yf
from scipy import stats
from sklearn.ensemble import RandomForestClassifier
from urllib.parse import quote
import xml.etree.ElementTree as ET
from fpdf import FPDF
import math


T_ID_RAW = (os.getenv("TELEGRAM_CHAT_ID") or "2072895073").strip()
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
        "chat_id": int(T_ID_RAW),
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

def invia_telegram_pdf(percorso_pdf: str, didascalia: str) -> bool:
    if not BOT_TOKEN:
        print("❌ BOT_TOKEN mancante per invio PDF.")
        return False
    if not os.path.exists(percorso_pdf):
        print(f"❌ File PDF non trovato: {percorso_pdf}")
        invia_telegram(f"⚠️ Errore: il file PDF <code>{percorso_pdf}</code> non è stato generato.")
        return False
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendDocument"
    try:
        with open(percorso_pdf, "rb") as f_pdf:
            res = requests.post(
                url,
                data={"chat_id": int(T_ID_RAW), "caption": didascalia[:1000], "parse_mode": "HTML"},
                files={"document": (os.path.basename(percorso_pdf), f_pdf, "application/pdf")},
                timeout=30
            )
        if res.status_code == 200:
            print("✅ PDF settimanale inviato con successo su Telegram!")
            return True
        print(f"❌ Errore API Telegram sendDocument ({res.status_code}): {res.text}")
        invia_telegram(f"⚠️ Errore invio PDF Telegram ({res.status_code}): <code>{res.text[:200]}</code>")
        return False
    except Exception as ex:
        print(f"❌ Eccezione invio PDF: {ex}")
        invia_telegram(f"⚠️ Eccezione invio PDF: <code>{ex}</code>")
        return False


# ==============================================================================
# MOTORE ENTROPIA DEI MERCATI (SHANNON + PERMUTATION ENTROPY)
# ==============================================================================
def _shannon_entropy_norm_bot(arr, bins=12) -> float:
    arr = np.asarray(arr, dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) < 10 or np.ptp(arr) < 1e-12:
        return 0.0
    counts, _ = np.histogram(arr, bins=bins)
    probs = counts[counts > 0] / float(np.sum(counts))
    ent = -np.sum(probs * np.log2(probs))
    return float(np.clip(ent / np.log2(bins), 0.0, 1.0))


def _permutation_entropy_norm_bot(arr, order=4) -> float:
    arr = np.asarray(arr, dtype=float)
    n = len(arr)
    if n < order + 5:
        return 0.5
    idx_mat = np.arange(order)[None, :] + np.arange(n - order + 1)[:, None]
    windows = arr[idx_mat]
    tie_breaker = np.arange(order)[None, :] * 1e-12
    patterns = np.argsort(windows + tie_breaker, axis=1)
    _, counts = np.unique(patterns, axis=0, return_counts=True)
    probs = counts / float(np.sum(counts))
    ent = -np.sum(probs * np.log2(probs))
    max_ent = np.log2(float(math.factorial(order)))
    return float(np.clip(ent / max_ent, 0.0, 1.0))


def analizza_entropia_weekly(close_series: pd.Series, win_roll: int = 40, m_order: int = 4) -> dict:
    c_s = pd.Series(close_series).astype(float).dropna()
    ret_s = c_s.pct_change().dropna()
    if len(ret_s) < win_roll + 30:
        return {"pct": 50.0, "ent_media": 0.5, "perm": 0.5, "badge": "⚪ N/D", "badge_pdf": "N/D", "caotico": False}

    vol_s = ret_s.rolling(5).std().bfill()
    skew_s = ret_s.rolling(10).skew().fillna(0.0)

    r_vals = ret_s.values
    v_vals = vol_s.values
    sk_vals = skew_s.values
    p_vals = c_s.loc[ret_s.index].values
    n = len(ret_s)

    start_calc = max(win_roll, n - 252)
    serie_media = []
    for i in range(start_calc, n):
        e_r = _shannon_entropy_norm_bot(r_vals[i - win_roll : i], bins=12)
        e_v = _shannon_entropy_norm_bot(v_vals[i - win_roll : i], bins=10)
        e_s = _shannon_entropy_norm_bot(sk_vals[i - win_roll : i], bins=10)
        serie_media.append((e_r + e_v + e_s) / 3.0)

    ent_oggi = float(serie_media[-1])
    pct_oggi = float((np.array(serie_media) <= ent_oggi).mean() * 100.0)
    perm_oggi = _permutation_entropy_norm_bot(p_vals[-win_roll:], order=m_order)

    if pct_oggi <= 25.0:
        badge = f"🟢 Ordinato ({pct_oggi:.0f}° pct)"
        badge_pdf = f"Ordinato ({pct_oggi:.0f} pct)"
    elif pct_oggi >= 75.0:
        badge = f"🔴 Caotico ({pct_oggi:.0f}° pct)"
        badge_pdf = f"Caotico ({pct_oggi:.0f} pct)"
    else:
        badge = f"🟡 Neutro ({pct_oggi:.0f}° pct)"
        badge_pdf = f"Neutro ({pct_oggi:.0f} pct)"

    return {
        "pct": round(pct_oggi, 1),
        "ent_media": round(ent_oggi, 3),
        "perm": round(perm_oggi, 3),
        "badge": badge,
        "badge_pdf": badge_pdf,
        "caotico": (pct_oggi >= 75.0)
    }

def scarica_calendario_3stelle() -> list:
    giorni_it = {0: "Lunedi", 1: "Martedi", 2: "Mercoledi", 3: "Giovedi", 4: "Venerdi"}
    bandiere = {"USD": "USA (USD)", "EUR": "Eurozona (EUR)", "GBP": "UK (GBP)", "JPY": "Giappone (JPY)", "CHF": "Svizzera (CHF)"}
    ora_it = pd.Timestamp.now(tz="Europe/Rome")
    lun_next = ora_it.normalize() + pd.Timedelta(days=(7 - ora_it.weekday()) % 7)
    ven_next = lun_next + pd.Timedelta(days=4)
    eventi = []

    for url_x in ["https://faireconomy.media", "https://faireconomy.media"]:
        try:
            res = requests.get(url_x, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
            if res.status_code == 200 and "<event>" in res.text:
                root = ET.fromstring(res.text)
                for ev in root.findall("event"):
                    if (ev.findtext("impact") or "").strip().lower() not in ("high", "red"):
                        continue
                    val = (ev.findtext("country") or "").strip().upper()
                    tit = (ev.findtext("title") or "").strip()
                    if val not in bandiere or not tit:
                        continue
                    dt_b = pd.to_datetime((ev.findtext("date") or "").strip(), format="%m-%d-%Y", errors="coerce")
                    if pd.isna(dt_b):
                        continue
                    ora_r = (ev.findtext("time") or "").strip().lower()
                    if ":" in ora_r and ("am" in ora_r or "pm" in ora_r):
                        dt_f = pd.to_datetime(f"{dt_b.strftime('%Y-%m-%d')} {ora_r}", errors="coerce")
                        dt_it = dt_f.tz_localize("America/New_York").tz_convert("Europe/Rome") if pd.notna(dt_f) else dt_b.tz_localize("Europe/Rome")
                        ora_s = dt_it.strftime("%H:%M") if pd.notna(dt_f) else ora_r
                    else:
                        dt_it = dt_b.tz_localize("Europe/Rome")
                        ora_s = "Giornata"
                    if lun_next <= dt_it.normalize() <= ven_next and dt_it.weekday() < 5:
                        eventi.append({
                            "giorno": f"{giorni_it[dt_it.weekday()]} {dt_it.strftime('%d/%m')}",
                            "ora": ora_s,
                            "area": bandiere[val],
                            "titolo": tit,
                            "prev": (ev.findtext("forecast") or "-").strip() or "-",
                            "prec": (ev.findtext("previous") or "-").strip() or "-"
                        })
        except Exception:
            continue
    return eventi

def genera_pdf_settimanale(
    stato_macro: str,
    vix_val: float,
    entropia_macro_pdf: list,
    consiglio_entropia_pdf: str,
    eventi_macro: list,
    riepilogo_panieri: dict,
    nome_file: str
):
    def _clean(t):
        s = str(t).replace("—", "-").replace("–", "-").replace("’", "'").replace("€", "EUR")
        return s.encode("latin-1", "ignore").decode("latin-1").strip() or "-"

    pdf = FPDF()
    pdf.set_margins(left=12, top=12, right=12)
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    w = pdf.epw

    # Titolo
    pdf.set_fill_color(15, 23, 42)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(w, 9, _clean("QUANTANALISYS PRO - PIANO D'AZIONE SETTIMANALE"), fill=True, wrapmode="CHAR")

    pdf.set_text_color(80, 80, 80)
    pdf.set_font("Helvetica", "I", 9.5)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(w, 6, _clean(f"Report {pd.Timestamp.now().strftime('%d/%m/%Y')} | Regime: {stato_macro} (VIX: {vix_val:.1f})"), wrapmode="CHAR")
    pdf.ln(3)

    # 1. Regime Entropia & Leggibilità Mercati
    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(w, 7, _clean("1. ENTROPIA DEI MERCATI (SHANNON & PERMUTATION) - LEGGIBILITA' SETTIMANA"), wrapmode="CHAR")
    pdf.set_font("Helvetica", "", 9.2)
    for r_em in entropia_macro_pdf:
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(w, 5, _clean(f"- {r_em}"), wrapmode="CHAR")
    pdf.set_font("Helvetica", "I", 9.2)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(w, 5, _clean(f"Sintesi Operativa: {consiglio_entropia_pdf}"), wrapmode="CHAR")
    pdf.ln(4)

    # 2. Calendario Macro
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(w, 7, _clean("2. EVENTI MACRO 3 STELLE (FED, CPI, BCE) & GESTIONE RISCHIO SETTIMANA"), wrapmode="CHAR")
    pdf.set_font("Helvetica", "", 9.2)
    if eventi_macro:
        for ev in eventi_macro:
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(w, 5, _clean(f"- [{ev['giorno']} {ev['ora']}] {ev['area']} - {ev['titolo']} (Prev: {ev['prev']} | Prec: {ev['prec']}) -> Evita nuovi ingressi 30 min prima del dato."), wrapmode="CHAR")
    else:
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(w, 5, _clean("- Nessun evento macroeconomico a 3 Stelle rilevato per la settimana entrante: finestre operative regolari."), wrapmode="CHAR")
    pdf.ln(4)

    # 3. Top Setup trovati dal motore
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(w, 7, _clean("3. TOP SETUP SELEZIONATI PER LUNEDI (FILTRATI DA EARNINGS, ENTROPIA & AI)"), wrapmode="CHAR")
    pdf.set_font("Helvetica", "", 9.2)
    for pan, lista_top in riepilogo_panieri.items():
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(w, 6, _clean(f"[{pan}]"), wrapmode="CHAR")
        pdf.set_font("Helvetica", "", 9)
        if not lista_top:
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(w, 5, _clean("  Nessun titolo supera i filtri AI/Score/Entropia questa settimana."), wrapmode="CHAR")
        else:
            for c in lista_top:
                azione = "Ingresso sopra massimo 20g (Breakout)" if "BREAKOUT" in c["setup"] else "Ingresso su conferma rimbalzo (Bottom/Mean-Reversion)"
                riga = (
                    f"  - {c['tk']} ({c['setup']} | Score {c['score']}/100 | AI {c['ai']}% | Entropia: {c['ent_pdf']}): {azione}. "
                    f"Entry: {c['entry']} | SL: {c['sl']} | TP: {c['tp']} | Taglia: {c['pz']} Pz | Earnings: {c['earn']}"
                )
                pdf.set_x(pdf.l_margin)
                pdf.multi_cell(w, 5, _clean(riga), wrapmode="CHAR")
        pdf.ln(2)

    pdf.output(nome_file)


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

    # Download Macro & Indici chiave per calcolo Regime + Entropia Settimanale
    indici_macro_map = {
        "🇺🇸 S&P 500": "^GSPC",
        "🇺🇸 Nasdaq 100": "^NDX",
        "🇮🇹 FTSE MIB": "FTSEMIB.MI",
        "🪙 Bitcoin": "BTC-USD"
    }
    simboli_macro_dl = list(dict.fromkeys(list(indici_macro_map.values()) + ["^VIX"]))
    df_mac = yf.download(simboli_macro_dl, period="2y", interval="1d", auto_adjust=True, threads=False, progress=False)

    macro_bull, vix_now = True, 18.0
    righe_entropia_tg = []
    righe_entropia_pdf = []
    count_caotici = 0
    count_ordinati = 0

    if df_mac is not None and not df_mac.empty and isinstance(df_mac.columns, pd.MultiIndex):
        c_mac = df_mac["Close"]
        if "^GSPC" in c_mac.columns and len(c_mac["^GSPC"].dropna()) >= 200:
            spx_s = c_mac["^GSPC"].dropna()
            macro_bull = float(spx_s.iloc[-1]) >= float(spx_s.rolling(200).mean().iloc[-1])
        if "^VIX" in c_mac.columns and not c_mac["^VIX"].dropna().empty:
            vix_now = float(c_mac["^VIX"].dropna().iloc[-1])

        for nome_m, tk_m in indici_macro_map.items():
            if tk_m in c_mac.columns and len(c_mac[tk_m].dropna()) >= 75:
                res_em = analizza_entropia_weekly(c_mac[tk_m].dropna())
                if res_em["caotico"]:
                    count_caotici += 1
                elif res_em["pct"] <= 25.0:
                    count_ordinati += 1
                righe_entropia_tg.append(f"• {nome_m}: {res_em['badge']} (Perm: <code>{res_em['perm']:.2f}</code>)")
                righe_entropia_pdf.append(f"{nome_m}: {res_em['badge_pdf']} (Permutation Entropy: {res_em['perm']:.2f})")

    if count_caotici >= 2:
        consiglio_ent_tg = "⚠️ <b>Mercati ad alta entropia (rumorosi):</b> privilegia size ridotte, stop larghi o rimbalzi su <i>Radar POC</i>; evita breakout aggressivi."
        consiglio_ent_pdf = "Mercati ad alta entropia (rumorosi): privilegia size ridotte, stop larghi o rimbalzi su Radar POC; evita breakout aggressivi."
    elif count_ordinati >= 2:
        consiglio_ent_tg = "🚀 <b>Mercati ordinati e direzionali:</b> bassa entropia favorevole a <i>Breakout Swing</i> e continuazione di trend."
        consiglio_ent_pdf = "Mercati ordinati e direzionali: bassa entropia favorevole a Breakout Swing e continuazione di trend."
    else:
        consiglio_ent_tg = "⚖️ <b>Regime misto:</b> seleziona solo singoli titoli con entropia &lt; 40° pct e forte confluenza volumetrica."
        consiglio_ent_pdf = "Regime misto: seleziona solo singoli titoli con entropia < 40 pct e forte confluenza volumetrica."

    stato_macro_txt = "🟢 RISK-ON (S&P > SMA200)" if macro_bull else "🔴 RISK-OFF (Difensivo)"
    rischio_usd = CAPITALE_OPERATIVO * (RISCHIO_PCT / 100.0)

    panieri_live = ottieni_tutti_i_panieri()

    blocco_ent_msg = (
        "\n\n🌪️ <b>ENTROPIA &amp; LEGGIBILITÀ MERCATI:</b>\n"
        + "\n".join(righe_entropia_tg)
        + f"\n💡 {consiglio_ent_tg}\n\n"
    ) if righe_entropia_tg else "\n\n"

    invia_telegram(
        f"📅 <b>ROUTINE SETTIMANALE QUANTANALISYS PRO</b>\n"
        f"🌐 <b>Regime Macro:</b> {stato_macro_txt} | VIX: <code>{vix_now:.1f}</code>"
        f"{blocco_ent_msg}"
        f"<i>Avvio scansione AI dinamica su {len(panieri_live)} panieri live...</i>"
    )

    tot_analizzati = 0
    tot_promossi = 0
    riepilogo_panieri = []
    riepilogo_per_pdf = {}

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

                    # Controllo Entropia sul singolo titolo (scarta mercati troppo caotici >= 80° pct)
                    res_ent_tk = analizza_entropia_weekly(c_s)
                    if res_ent_tk["pct"] >= 80.0:
                        continue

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

                    bonus_ent = 5 if res_ent_tk["pct"] <= 30.0 else 0
                    score_tot = min(100, max(sc_brk, sc_bot) + (20 if prob_ai >= 65 else 10) + bonus_ent)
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
                        "entry": entry_p, "sl": sl_p, "tp": tp_p, "pz": taglia_pz, "earn": lbl_earn,
                        "ent_tg": res_ent_tk["badge"], "ent_pdf": res_ent_tk["badge_pdf"],
                        "perm": res_ent_tk["perm"]
                    })
                except Exception:
                    continue

        tot_analizzati += analizzati_pan
        candidati.sort(key=lambda x: (x["score"], x["ai"]), reverse=True)
        top3 = candidati[:3]
        riepilogo_per_pdf[nome_pan] = top3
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
                    f"   ▪️ Taglia: <b>{c['pz']} Pz</b> | Entropia: {c['ent_tg']} (Perm: <code>{c['perm']:.2f}</code>) | Earnings: {c['earn']}\n"
                )
            invia_telegram("\n".join(righe_pan))

    ora_fine = pd.Timestamp.now(tz="Europe/Rome").strftime("%H:%M:%S")
    msg_chiusura = (
        f"✅ <b>SCANSIONE SETTIMANALE COMPLETATA</b> ({ora_fine})\n\n"
        f"📊 <b>Totale analizzati:</b> {tot_analizzati} titoli | <b>Setup validi:</b> {tot_promossi}\n"
        + "\n".join(riepilogo_panieri)
    )
    invia_telegram(msg_chiusura)

    eventi_3s = scarica_calendario_3stelle()
    nome_pdf = f"Piano_Settimanale_{pd.Timestamp.now().strftime('%Y_%m_%d')}.pdf"
    genera_pdf_settimanale(
        stato_macro_txt,
        vix_now,
        righe_entropia_pdf,
        consiglio_ent_pdf,
        eventi_3s,
        riepilogo_per_pdf,
        nome_pdf
    )
    invia_telegram_pdf(nome_pdf, "📄 <b>Piano d'Azione Settimanale (PDF)</b> — Setup AI + Entropia + Eventi Macro 3 Stelle.")
    
    print("✅ Routine settimanale completata.")

if __name__ == "__main__":
    esegui_routine_settimanale()
