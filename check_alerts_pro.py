import os
import json
import requests
import numpy as np
import pandas as pd
import yfinance as yf
from urllib.parse import quote

FILE_ALERTS = "alerts_geometrici_v2.json"
BOT_TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "2072895073")
APP_URL = os.getenv("STREAMLIT_APP_URL", "https://streamlit.app").rstrip("/")


def invia_telegram(testo):
    if not BOT_TOKEN:
        print("TELEGRAM_TOKEN mancante.")
        return False
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": int(CHAT_ID),
        "text": testo,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    try:
        r = requests.post(url, json=payload, timeout=12)
        return r.status_code == 200
    except Exception as e:
        print(f"Errore invio Telegram: {e}")
        return False


def scarica_candela_tf(tk, tf):
    per_dl = "60d" if tf in ["15m", "1h", "4h"] else "2y"
    int_dl = "1h" if tf == "4h" else tf
    df = yf.download(tickers=tk, period=per_dl, interval=int_dl, auto_adjust=False, multi_level_index=False, progress=False)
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


def main():
    # Messaggio di test immediato se avviato manualmente da GitHub Actions
    if os.getenv("TEST_TELEGRAM", "").strip().lower() == "true":
        ora_it = pd.Timestamp.now(tz="Europe/Rome").strftime("%d/%m/%Y %H:%M:%S")
        invia_telegram(f"🧪 <b>TEST COLLEGAMENTO OK!</b>\nScript: <code>check_alerts_pro.py</code>\n⏰ {ora_it}")

    if not os.path.exists(FILE_ALERTS):
        print("Nessun file alerts_geometrici_v2.json trovato.")
        return

    with open(FILE_ALERTS, "r", encoding="utf-8") as f:
        db = json.load(f)

    if not isinstance(db, dict) or not db:
        print("Database alert vuoto.")
        return

    oggi_str = pd.Timestamp.now(tz="Europe/Rome").strftime("%Y-%m-%d")
    modificato = False

    for k_id, cfg in list(db.items()):
        if not cfg or cfg.get("Stato") != "ATTIVO":
            continue

        tk = str(cfg.get("Ticker", "")).strip().upper()
        tf = str(cfg.get("Timeframe", "1d")).strip()
        tf_lbl = str(cfg.get("Timeframe_Label", tf))
        tipo = str(cfg.get("Tipo_Geometria", "")).lower()
        regola = str(cfg.get("Regola", ""))
        soglia_corpo = float(cfg.get("Soglia_Corpo_Pct", 0.0))

        # 1. CONTROLLO ALERT TEMPORALE (LINEA VERTICALE)
        if tipo == "vertical":
            data_target = str(cfg.get("x0", ""))[:10]
            if data_target and oggi_str >= data_target:
                msg = (
                    f"⏳ <b>ALERT TEMPORALE RAGGIUNTO</b>\n\n"
                    f"🎯 <b>Asset:</b> #{tk.replace('-USD', '').replace('.MI', '')}\n"
                    f"📅 <b>Data Target:</b> {data_target}\n"
                    f"📌 <b>Nota:</b> {regola}\n\n"
                    f"🔗 <a href='{APP_URL}/?ticker={quote(tk)}'>APRI GRAFICO NELLA DASHBOARD</a>"
                )
                if invia_telegram(msg):
                    del db[k_id]
                    modificato = True
            continue

        # Download dati per controlli di prezzo e indicatori
        df = scarica_candela_tf(tk, tf)
        if len(df) < 30:
            continue

        c_open = float(df["Open"].to_numpy()[-1])
        c_high = float(df["High"].to_numpy()[-1])
        c_low = float(df["Low"].to_numpy()[-1])
        c_close = float(df["Close"].to_numpy()[-1])
        c_prev_close = float(df["Close"].to_numpy()[-2])
        r_tot = c_high - c_low
        pct_corpo = (abs(c_close - c_open) / r_tot * 100.0) if r_tot > 0 else 0.0

        scattato = False
        dettaglio = ""

        # 2. LIVELLO ORIZZONTALE (cattura anche eventuali aperture in gap)
        if tipo == "horizontal":
            lvl = float(cfg.get("y0", 0.0))
            rottura = (c_prev_close < lvl <= c_close) or (c_prev_close > lvl >= c_close)
            if rottura and pct_corpo >= soglia_corpo:
                scattato = True
                direz = "RIALZISTA 🟢" if c_close >= lvl else "RIBASSISTA 🔴"
                dettaglio = f"Rottura {direz} livello {lvl:.2f} $ (Corpo: {pct_corpo:.1f}%)"

        # 3. TRENDLINE DIAGONALE
        elif tipo == "line":
            t0_s = pd.to_datetime(cfg["x0"]).timestamp()
            t1_s = pd.to_datetime(cfg["x1"]).timestamp()
            t_last_s = pd.to_datetime(df.index[-1]).timestamp()
            t_prev_s = pd.to_datetime(df.index[-2]).timestamp()
            if t1_s != t0_s:
                m = (float(cfg["y1"]) - float(cfg["y0"])) / (t1_s - t0_s)
                lvl_oggi = float(cfg["y0"]) + m * (t_last_s - t0_s)
                lvl_ieri = float(cfg["y0"]) + m * (t_prev_s - t0_s)
                rottura = (c_prev_close < lvl_ieri and c_close >= lvl_oggi) or (c_prev_close > lvl_ieri and c_close <= lvl_oggi)
                if rottura and pct_corpo >= soglia_corpo:
                    scattato = True
                    dettaglio = f"Breakout Trendline a {lvl_oggi:.2f} $ (Corpo: {pct_corpo:.1f}%)"

        # 4. RETTANGOLO ZONA
        elif tipo == "rectangle":
            y_top = max(float(cfg["y0"]), float(cfg["y1"]))
            y_bot = min(float(cfg["y0"]), float(cfg["y1"]))
            up = (c_prev_close <= y_top < c_close)
            dn = (c_prev_close >= y_bot > c_close)
            if (up or dn) and pct_corpo >= soglia_corpo:
                scattato = True
                dettaglio = f"Breakout Rettangolo {'SOPRA ' + str(round(y_top, 2)) if up else 'SOTTO ' + str(round(y_bot, 2))} $"

        # 5. INDICATORI QUANTITATIVI
        elif tipo == "indicator":
            close_s = df["Close"].astype(float)
            if "Z-Score" in regola and len(close_s) >= 50:
                ma50 = close_s.rolling(50).mean()
                sd50 = close_s.rolling(50).std().replace(0, 1e-6)
                z_s = (close_s - ma50) / sd50
                z_prev, z_now = float(z_s.to_numpy()[-2]), float(z_s.to_numpy()[-1])
                if (z_prev < 2.0 <= z_now) or (z_prev > -2.0 >= z_now):
                    scattato = True
                    dettaglio = f"Z-Score Estremo raggiunto: {z_now:+.2f}"

            elif "EMA 200" in regola and len(close_s) >= 200:
                ema200 = close_s.ewm(span=200, adjust=False).mean()
                e_prev, e_now = float(ema200.to_numpy()[-2]), float(ema200.to_numpy()[-1])
                if (c_prev_close <= e_prev and c_close > e_now) or (c_prev_close >= e_prev and c_close < e_now):
                    scattato = True
                    dettaglio = f"Incrocio EMA 200 ({e_now:.2f} $) — Chiusura: {c_close:.2f} $"

            elif "Forza Relativa" in regola:
                bench = "QQQ" if "QQQ" in regola else ("FTSEMIB.MI" if "FTSEMIB" in regola else "SPY")
                df_b = scarica_candela_tf(bench, tf)
                if not df_b.empty:
                    b_c = df_b["Close"].astype(float).reindex(df.index).ffill().bfill()
                    rs = (close_s / b_c.replace(0, np.nan)).ffill()
                    rs_ema = rs.ewm(span=20, adjust=False).mean()
                    if float(rs.to_numpy()[-2]) <= float(rs_ema.to_numpy()[-2]) and float(rs.to_numpy()[-1]) > float(rs_ema.to_numpy()[-1]):
                        scattato = True
                        dettaglio = f"Forza Relativa (RS) sopra EMA 20 vs {bench}"

            elif "Volatility Squeeze" in regola and len(close_s) >= 120:
                bb_m = close_s.rolling(20).mean()
                bb_s = close_s.rolling(20).std()
                bb_w = (4 * bb_s) / bb_m.replace(0, np.nan)
                pct_rank = float((bb_w.rank(pct=True) * 100.0).to_numpy()[-1])
                if pct_rank <= 15.0:
                    scattato = True
                    dettaglio = f"Volatility Squeeze attivo ({pct_rank:.1f}° percentile)"

        if scattato:
            msg = (
                f"🚨 <b>TRADINGVIEW PRO: ALERT SCATTATO</b>\n\n"
                f"🎯 <b>Asset:</b> #{tk.replace('-USD', '').replace('.MI', '')} ({tf_lbl})\n"
                f"⚡ <b>Evento:</b> {dettaglio}\n"
                f"📊 <b>Chiusura Candela:</b> {c_close:.2f} $\n\n"
                f"🔗 <a href='{APP_URL}/?ticker={quote(tk)}'>APRI IL GRAFICO NELLA DASHBOARD</a>"
            )
            if invia_telegram(msg):
                del db[k_id]
                modificato = True

    if modificato:
        with open(FILE_ALERTS, "w", encoding="utf-8") as f:
            json.dump(db, f, indent=4)
        print("Database alerts_geometrici_v2.json aggiornato.")


if __name__ == "__main__":
    main()
