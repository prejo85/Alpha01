import os
import json
import requests
import numpy as np
import pandas as pd
import yfinance as yf
from urllib.parse import quote
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = (os.getenv("TELEGRAM_TOKEN") or "").strip()
CHAT_ID = (os.getenv("TELEGRAM_CHAT_ID") or "2072895073").strip()
APP_URL = (os.getenv("STREAMLIT_APP_URL") or "").strip().rstrip("/")
FILE_ALERTS = "alerts_geometrici_v2.json"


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


def scarica_dati_tf(ticker, tf):
    periodo = "60d" if tf in ("15m", "1h", "4h") else "2y"
    intervallo_dl = "1h" if tf == "4h" else tf
    df = yf.download(
        tickers=ticker,
        period=periodo,
        interval=intervallo_dl,
        auto_adjust=False,
        multi_level_index=False,
        threads=False,
        progress=False,
    )
    if df is None or df.empty:
        return pd.DataFrame()
    df.columns = [str(c).strip() for c in df.columns]
    df = df.dropna(subset=["Open", "High", "Low", "Close"])
    if tf == "4h":
        df = df.resample("4h").agg({
            "Open": "first",
            "High": "max",
            "Low": "min",
            "Close": "last",
            "Volume": "sum",
        }).dropna()
    return df


def verifica_corpo_candela(row_last, soglia_pct):
    if soglia_pct <= 0:
        return True, 100.0
    rng = float(row_last["High"]) - float(row_last["Low"])
    if rng <= 0:
        return False, 0.0
    corpo = abs(float(row_last["Close"]) - float(row_last["Open"]))
    pct = (corpo / rng) * 100.0
    return (pct >= soglia_pct), round(pct, 1)
def esegui_vigilante():
    yf.set_tz_cache_location("/tmp/yf_cache")

    if not os.path.exists(FILE_ALERTS):
        print("Nessun file alerts_geometrici_v2.json trovato.")
        return 0, 0

    with open(FILE_ALERTS, "r", encoding="utf-8") as f:
        db_alerts = json.load(f)

    if not isinstance(db_alerts, dict) or not db_alerts:
        print("Database alert vuoto.")
        return 0, 0

    modificato = False
    oggi = pd.Timestamp.now(tz="Europe/Rome").normalize().tz_localize(None)
    cache_dati = {}
    attivi_cnt = 0
    scattati_cnt = 0

    for k_id, cfg in db_alerts.items():
        if not isinstance(cfg, dict) or cfg.get("Stato") != "ATTIVO":
            continue

        attivi_cnt += 1
        ticker = str(cfg.get("Ticker", "")).strip().upper()
        tf = str(cfg.get("Timeframe", "1d")).strip()
        tf_label = str(cfg.get("Timeframe_Label", tf))
        tipo = str(cfg.get("Tipo_Geometria", "")).lower()
        regola = str(cfg.get("Regola", ""))
        soglia_corpo = float(cfg.get("Soglia_Corpo_Pct", 0.0))

        scattato = False
        dettaglio_esito = ""

        # 1. LINEA VERTICALE TEMPORALE
        if tipo == "vertical":
            data_target = pd.to_datetime(str(cfg.get("x0", ""))[:10], errors="coerce")
            if pd.notna(data_target) and oggi >= data_target:
                scattato = True
                dettaglio_esito = f"⏳ Data raggiunta: <b>{data_target.strftime('%d/%m/%Y')}</b>"

        # 2. ALERT SU PREZZO / GEOMETRIA / INDICATORI
        else:
            chiave_cache = f"{ticker}_{tf}"
            if chiave_cache not in cache_dati:
                cache_dati[chiave_cache] = scarica_dati_tf(ticker, tf)
            df = cache_dati[chiave_cache]

            if len(df) < 5:
                continue

            # Usiamo la penultima candela (chiusa) per evitare falsi segnali su candela in formazione
            candela_chiusa = df.iloc[-2]
            candela_prec = df.iloc[-3]
            c_now = float(candela_chiusa["Close"])
            c_prev = float(candela_prec["Close"])
            corpo_ok, pct_eff = verifica_corpo_candela(candela_chiusa, soglia_corpo)

            if tipo == "horizontal" and corpo_ok:
                livello = float(cfg.get("y0", 0.0))
                if (c_prev < livello <= c_now) or (c_prev > livello >= c_now):
                    direzione = "ROTTURA RIALZISTA 🟢" if c_now >= livello else "ROTTURA RIBASSISTA 🔴"
                    scattato = True
                    dettaglio_esito = f"{direzione} livello <b>{livello:.2f}</b> | Close: <code>{c_now:.2f}</code> (Corpo: {pct_eff}%)"

            elif tipo == "line" and corpo_ok:
                t0 = pd.to_datetime(cfg.get("x0")).timestamp()
                t1 = pd.to_datetime(cfg.get("x1")).timestamp()
                y0, y1 = float(cfg.get("y0", 0.0)), float(cfg.get("y1", 0.0))
                if t1 != t0:
                    m = (y1 - y0) / (t1 - t0)
                    t_now = pd.to_datetime(df.index[-2]).timestamp()
                    t_prev = pd.to_datetime(df.index[-3]).timestamp()
                    liv_now = y0 + m * (t_now - t0)
                    liv_prev = y0 + m * (t_prev - t0)
                    if (c_prev < liv_prev and c_now >= liv_now) or (c_prev > liv_prev and c_now <= liv_now):
                        direzione = "BREAKOUT RIALZISTA 🟢" if c_now >= liv_now else "BREAKDOWN RIBASSISTA 🔴"
                        scattato = True
                        dettaglio_esito = f"{direzione} Trendline a <b>{liv_now:.2f}</b> | Close: <code>{c_now:.2f}</code> (Corpo: {pct_eff}%)"

            elif tipo == "rectangle" and corpo_ok:
                y_top = max(float(cfg.get("y0", 0.0)), float(cfg.get("y1", 0.0)))
                y_bot = min(float(cfg.get("y0", 0.0)), float(cfg.get("y1", 0.0)))
                if c_prev <= y_top and c_now > y_top:
                    scattato = True
                    dettaglio_esito = f"🟢 USCITA RIALZISTA da Box ({y_bot:.2f}–{y_top:.2f}) | Close: <code>{c_now:.2f}</code>"
                elif c_prev >= y_bot and c_now < y_bot:
                    scattato = True
                    dettaglio_esito = f"🔴 USCITA RIBASSISTA da Box ({y_bot:.2f}–{y_top:.2f}) | Close: <code>{c_now:.2f}</code>"

            elif tipo == "zscore":
                close_s = df["Close"].astype(float)
                win_z = int(cfg.get("y1", 50))
                liv_z = float(cfg.get("y0", 0.0))
                if len(close_s) >= win_z + 2:
                    ma_z = close_s.rolling(win_z).mean()
                    sd_z = close_s.rolling(win_z).std().replace(0, 1e-6)
                    z_s = (close_s - ma_z) / sd_z
                    z_now, z_prev = float(z_s.iloc[-2]), float(z_s.iloc[-3])
                    if (z_prev < liv_z <= z_now) or (z_prev > liv_z >= z_now):
                        scattato = True
                        dettaglio_esito = f"🌀 Z-Score ({win_z}) incrocia <b>{liv_z:+.2f}</b> (Attuale: <code>{z_now:+.2f}</code>)"

            elif tipo == "indicator":
                close_s = df["Close"].astype(float)
                if "EMA 200" in regola and len(close_s) >= 200:
                    ema200 = close_s.ewm(span=200, adjust=False).mean()
                    e_now, e_prev = float(ema200.iloc[-2]), float(ema200.iloc[-3])
                    if (c_prev < e_prev and c_now >= e_now) or (c_prev > e_prev and c_now <= e_now):
                        scattato = True
                        dettaglio_esito = f"🏛️ Incrocio EMA 200 (<b>{e_now:.2f}</b>) | Close: <code>{c_now:.2f}</code>"

                elif "Z-Score" in regola and len(close_s) >= 52:
                    ma50 = close_s.rolling(50).mean()
                    sd50 = close_s.rolling(50).std().replace(0, 1e-6)
                    z_s = (close_s - ma50) / sd50
                    z_now, z_prev = float(z_s.iloc[-2]), float(z_s.iloc[-3])
                    if (z_prev > -2.0 and z_now <= -2.0) or (z_prev < 2.0 and z_now >= 2.0):
                        scattato = True
                        dettaglio_esito = f"🌀 Z-Score Estremo: <b>{z_now:+.2f}</b> | Close: <code>{c_now:.2f}</code>"

        if scattato:
            link_html = ""
            if APP_URL:
                link_tv = f"{APP_URL}/?ticker={quote(ticker)}&tf={quote(tf_label)}"
                link_html = f"\n\n📈 <a href='{link_tv}'>Apri {ticker} su TradingView Pro</a>"

            msg = (
                f"🔔 <b>ALERT TRADINGVIEW PRO: #{ticker.replace('.MI', '').replace('-USD', '')}</b>\n"
                f"⏱️ <b>Timeframe:</b> {tf_label}\n"
                f"📌 <b>Regola:</b> {regola}\n"
                f"⚡ <b>Esito:</b> {dettaglio_esito}"
                f"{link_html}"
            )
            if invia_telegram(msg):
                db_alerts[k_id]["Stato"] = "SCATTATO"
                db_alerts[k_id]["Data_Scatto"] = pd.Timestamp.now(tz="Europe/Rome").strftime("%Y-%m-%d %H:%M")
                modificato = True
                scattati_cnt += 1
                print(f"✅ Alert inviato per {ticker} ({k_id})")

    if modificato:
        with open(FILE_ALERTS, "w", encoding="utf-8") as f:
            json.dump(db_alerts, f, indent=4)

    return attivi_cnt, scattati_cnt


if __name__ == "__main__":
    n_attivi, n_scattati = esegui_vigilante()
    if os.getenv("TEST_TELEGRAM", "").strip().lower() == "true":
        ora_it = pd.Timestamp.now(tz="Europe/Rome").strftime("%d/%m/%Y %H:%M:%S")
        invia_telegram(
            f"🧪 <b>TEST COLLEGAMENTO OK!</b>\n"
            f"Modulo: <code>{os.path.basename(__file__)}</code>\n"
            f"📌 <b>Alert attivi controllati:</b> {n_attivi} | <b>Scattati ora:</b> {n_scattati}\n"
            f"⏰ {ora_it}"
        )
