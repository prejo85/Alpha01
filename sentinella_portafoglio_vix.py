import os
import json
import requests
import numpy as np
import pandas as pd
import yfinance as yf
from scipy import stats
from urllib.parse import quote
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = (os.getenv("TELEGRAM_TOKEN") or "").strip()
CHAT_ID = (os.getenv("TELEGRAM_CHAT_ID") or "2072895073").strip()
APP_URL = (os.getenv("STREAMLIT_APP_URL") or "").strip().rstrip("/")
FILE_POSIZIONI = "posizioni_z.json"

SOGLIA_PROSSIMITA_PCT = 1.5
SOGLIA_CORR_PORTAFOGLIO = 0.75
SOGLIA_VIX_PANICO = 25.0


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


def carica_posizioni_reali():
    if not os.path.exists(FILE_POSIZIONI):
        return []
    try:
        with open(FILE_POSIZIONI, "r", encoding="utf-8") as f:
            db_pos = json.load(f)
        if not isinstance(db_pos, dict):
            return []
        attive = []
        for k_id, v in db_pos.items():
            if isinstance(v, dict) and v.get("Direzione") in ("LONG", "SHORT"):
                tk_puro = str(v.get("Ticker_Puro", str(k_id).split("_")[0])).strip().upper()
                paniere = str(v.get("Paniere", ""))
                tk_yf = f"{tk_puro}-USD" if paniere == "Crypto" and not tk_puro.endswith("-USD") else tk_puro
                if tk_yf:
                    attive.append({
                        "id": k_id,
                        "ticker": tk_yf,
                        "ticker_label": tk_puro,
                        "direzione": v.get("Direzione"),
                        "pezzi": float(v.get("Taglia_Pz", 0.0)),
                        "entry": float(v.get("Prezzo_Ingresso", 0.0)),
                        "sl": float(v.get("Stop_Loss", 0.0)),
                        "tp": float(v.get("Take_Profit", 0.0)),
                        "strategia": str(v.get("Strategia", "Portafoglio Live")),
                    })
        return attive
    except Exception as e:
        print(f"Errore lettura posizioni_z.json: {e}")
        return []


def controlla_portafoglio_live():
    posizioni = carica_posizioni_reali()
    if not posizioni:
        print("📭 Nessuna posizione reale aperta in posizioni_z.json.")
        return "Nessuna posizione aperta in posizioni_z.json."

    tickers_unici = list(dict.fromkeys([p["ticker"] for p in posizioni]))
    try:
        raw_dl = yf.download(tickers=tickers_unici, period="3mo", interval="1d", auto_adjust=True, threads=False, progress=False)
        if isinstance(raw_dl.columns, pd.MultiIndex):
            closes_df = raw_dl["Close"].copy()
        elif "Close" in raw_dl.columns:
            closes_df = raw_dl[["Close"]].rename(columns={"Close": tickers_unici[0]})
        else:
            closes_df = raw_dl.copy()

        if isinstance(closes_df, pd.Series):
            closes_df = closes_df.to_frame(name=tickers_unici[0])
        closes_df = closes_df.ffill().dropna(how="all")
    except Exception as e:
        print(f"Errore download prezzi portafoglio: {e}")
        return f"Errore download prezzi: {e}"

    allarmi_pos = []
    pnl_totale_aperto = 0.0

    for p in posizioni:
        tk = p["ticker"]
        tk_lbl = p["ticker_label"]
        if tk not in closes_df.columns or closes_df[tk].dropna().empty:
            continue

        p_live = float(closes_df[tk].dropna().iloc[-1])
        is_long = p["direzione"] == "LONG"
        pnl_pos = ((p_live - p["entry"]) * p["pezzi"]) if is_long else ((p["entry"] - p_live) * p["pezzi"])
        pnl_totale_aperto += pnl_pos

        link_txt = f" | <a href='{APP_URL}/?ticker={quote(tk)}&tf=Giornaliero+(1D)'>Grafico</a>" if APP_URL else ""

        if p["sl"] > 0:
            dist_sl_pct = ((p_live - p["sl"]) / p_live * 100.0) if is_long else ((p["sl"] - p_live) / p_live * 100.0)
            if dist_sl_pct <= 0:
                allarmi_pos.append(
                    f"🚨 <b>STOP LOSS ROTTO — #{tk_lbl}</b> ({p['direzione']}){link_txt}\n"
                    f"   ▪️ Live: <code>{p_live:.2f}</code> | SL: <code>{p['sl']:.2f}</code> | PnL: <code>{pnl_pos:+.2f}</code>"
                )
            elif dist_sl_pct <= SOGLIA_PROSSIMITA_PCT:
                allarmi_pos.append(
                    f"⚠️ <b>VICINO A STOP LOSS — #{tk_lbl}</b> ({p['direzione']}){link_txt}\n"
                    f"   ▪️ Live: <code>{p_live:.2f}</code> | SL: <code>{p['sl']:.2f}</code> (Distanza: <b>{dist_sl_pct:.2f}%</b>)"
                )

        if p["tp"] > 0:
            dist_tp_pct = ((p["tp"] - p_live) / p_live * 100.0) if is_long else ((p_live - p["tp"]) / p_live * 100.0)
            if dist_tp_pct <= 0:
                allarmi_pos.append(
                    f"🎯 <b>TAKE PROFIT RAGGIUNTO — #{tk_lbl}</b> ({p['direzione']}){link_txt}\n"
                    f"   ▪️ Live: <code>{p_live:.2f}</code> | TP: <code>{p['tp']:.2f}</code> | PnL: <code>{pnl_pos:+.2f}</code>"
                )
            elif dist_tp_pct <= SOGLIA_PROSSIMITA_PCT:
                allarmi_pos.append(
                    f"🟢 <b>VICINO A TAKE PROFIT — #{tk_lbl}</b> ({p['direzione']}){link_txt}\n"
                    f"   ▪️ Live: <code>{p_live:.2f}</code> | TP: <code>{p['tp']:.2f}</code> (Distanza: <b>{dist_tp_pct:.2f}%</b>)"
                )

    avvisi_corr = []
    if len(tickers_unici) >= 2:
        corr_mat = closes_df.pct_change().dropna(how="all").corr(min_periods=15).fillna(0.0)
        cols = list(corr_mat.columns)
        for i in range(len(cols)):
            for j in range(i + 1, len(cols)):
                c_val = float(corr_mat.iloc[i, j])
                if abs(c_val) >= SOGLIA_CORR_PORTAFOGLIO:
                    avvisi_corr.append(f"🔗 <b>{cols[i]} / {cols[j]}</b>: Correlazione live <b>{c_val:.2f}</b>")

    if allarmi_pos or avvisi_corr:
        msg = [f"⚖️ <b>SENTINELLA PORTAFOGLIO LIVE</b> (PnL Aperto Tot: <code>{pnl_totale_aperto:+.2f}</code>)\n"]
        if allarmi_pos:
            msg.extend(allarmi_pos)
        if avvisi_corr:
            msg.append("\n⚠️ <b>Allarme Correlazione Eccessiva:</b>")
            msg.extend(avvisi_corr)
        invia_telegram("\n".join(msg))
        print("✅ Allarme Portafoglio Live inviato su Telegram.")
    else:
        print(f"🟢 Portafoglio Live sotto controllo ({len(posizioni)} posizioni, PnL: {pnl_totale_aperto:+.2f}).")

    return f"{len(posizioni)} posizioni attive (PnL aperto: {pnl_totale_aperto:+.2f})"
def controlla_macro_vix_e_etf():
    markets_vix = {
        "🇺🇸 S&P 500": {"index": "^GSPC", "vol": "^VIX", "long": "CSSPX", "short": "XSPS"},
        "🇺🇸 Nasdaq 100": {"index": "^NDX", "vol": "^VXN", "long": "CNDX", "short": "LQQS"},
        "🇩🇪 DAX 40": {"index": "^GDAXI", "vol": "^VIX", "long": "EXS1", "short": "DXSN"},
        "🇮🇹 FTSE MIB": {"index": "FTSEMIB.MI", "vol": "^VIX", "long": "ETFMIB", "short": "BERMIB"},
    }

    avvisi_macro = []
    vix_str = "N/D"

    try:
        df_vix = yf.download(tickers="^VIX", period="1mo", interval="1d", auto_adjust=False, multi_level_index=False, threads=False, progress=False)
        if df_vix is not None and not df_vix.empty and len(df_vix["Close"].dropna()) >= 2:
            c_vix = df_vix["Close"].dropna()
            v_now = float(c_vix.iloc[-1])
            v_prev = float(c_vix.iloc[-2])
            v_chg = ((v_now - v_prev) / v_prev) * 100.0 if v_prev > 0 else 0.0
            vix_str = f"{v_now:.2f} ({v_chg:+.1f}%)"
            if v_now >= SOGLIA_VIX_PANICO or v_chg >= 15.0:
                avvisi_macro.append(
                    f"⚡ <b>SPIKE VOLATILITÀ VIX:</b> Quota <code>{v_now:.2f}</code> (<b>{v_chg:+.1f}%</b> oggi) — Regime di paura/stress!"
                )
    except Exception:
        pass

    for nome_mkt, cfg in markets_vix.items():
        try:
            raw = yf.download([cfg["index"], cfg["vol"]], period="6mo", interval="1d", auto_adjust=False, threads=False, progress=False)
            if raw is None or raw.empty or not isinstance(raw.columns, pd.MultiIndex):
                continue
            df = raw["Close"].rename(columns={cfg["index"]: "IDX", cfg["vol"]: "VOL"}).dropna()
            if len(df) < 30:
                continue

            df["corr_20"] = df["IDX"].pct_change().rolling(20).corr(df["VOL"].pct_change())
            corr_c = float(np.clip(df["corr_20"].iloc[-1], -0.9999, 0.9999))
            t_st = corr_c * np.sqrt(18.0 / (1.0 - corr_c ** 2))
            p_val = float(2.0 * (1.0 - stats.t.cdf(abs(t_st), df=18)))

            delta = df["IDX"].diff()
            gain = delta.where(delta > 0, 0).rolling(14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(14).mean().replace(0, 1e-5)
            rsi_now = float((100.0 - (100.0 / (1.0 + gain / loss))).iloc[-1])

            if corr_c < -0.80 and rsi_now < 35.0 and p_val < 0.05:
                avvisi_macro.append(
                    f"🟢 <b>{nome_mkt} — SEGNALE LONG RIMBALZO (Panico Sincronizzato)</b>\n"
                    f"   ▪️ ETF Fineco: <b>{cfg['long']}</b> | RSI(14): <code>{rsi_now:.1f}</code> | Corr VIX: <code>{corr_c:.2f}</code> (p={p_val:.3f})"
                )
            elif corr_c > -0.45 and rsi_now > 65.0:
                avvisi_macro.append(
                    f"🔴 <b>{nome_mkt} — SEGNALE SHORT / COPERTURA (Divergenza VIX)</b>\n"
                    f"   ▪️ ETF Fineco: <b>{cfg['short']}</b> | RSI(14): <code>{rsi_now:.1f}</code> | Corr VIX: <code>{corr_c:.2f}</code>"
                )
        except Exception:
            continue

    if avvisi_macro:
        testo_m = "🛡️ <b>SENTINELLA MACRO VIX &amp; SEGNALI ETF FINECO</b>\n\n" + "\n\n".join(avvisi_macro)
        invia_telegram(testo_m)
        print("✅ Allarme Macro VIX / ETF Fineco inviato su Telegram.")
    else:
        print(f"⚪ Nessun segnale estremo VIX / ETF Fineco rilevato (VIX: {vix_str}).")

    return vix_str, len(avvisi_macro)


if __name__ == "__main__":
    yf.set_tz_cache_location("/tmp/yf_cache")

    stato_ptf = controlla_portafoglio_live()
    vix_val, n_macro = controlla_macro_vix_e_etf()

    if os.getenv("TEST_TELEGRAM", "").strip().lower() == "true":
        ora_it = pd.Timestamp.now(tz="Europe/Rome").strftime("%d/%m/%Y %H:%M:%S")
        invia_telegram(
            f"🧪 <b>TEST COLLEGAMENTO OK!</b>\n"
            f"Modulo: <code>{os.path.basename(__file__)}</code>\n"
            f"⚖️ <b>Portafoglio:</b> {stato_ptf}\n"
            f"⚡ <b>VIX Live:</b> <code>{vix_val}</code> | Segnali ETF Fineco: <b>{n_macro}</b>\n"
            f"⏰ {ora_it}"
        )
