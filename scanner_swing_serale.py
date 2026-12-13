import os
import json
import requests
import numpy as np
import pandas as pd
import yfinance as yf

BOT_TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "2072895073")
CAPITALE_CONTO = float(os.getenv("SWING_CAPITALE", "10000"))
RISCHIO_PCT = float(os.getenv("SWING_RISCHIO_PCT", "1.0"))
RR_TARGET = float(os.getenv("SWING_RR_TARGET", "2.0"))

PANIERE_ITA = [
    "ENEL.MI", "ENI.MI", "ISP.MI", "UCG.MI", "RACE.MI", "STLAM.MI", "STMPA.MI",
    "PRY.MI", "LDO.MI", "G.MI", "BAMI.MI", "BMED.MI", "FBK.MI", "MONC.MI",
    "BC.MI", "REC.MI", "AMP.MI", "DIA.MI", "NEXI.MI", "PST.MI", "SRG.MI", "TRN.MI",
    "A2A.MI", "AZM.MI", "BPER.MI", "BPSO.MI", "CPR.MI", "HER.MI", "IG.MI", "INW.MI",
    "IP.MI", "IRE.MI", "IVG.MI", "MB.MI", "PIRC.MI", "SPM.MI", "TEN.MI", "UNI.MI"
]

PANIERE_USA = [
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AVGO", "COST",
    "NFLX", "AMD", "PLTR", "CRM", "ADBE", "INTU", "FFIV", "PANW", "CRWD",
    "NOW", "ORCL", "QCOM", "TXN", "AMAT", "LRCX", "MU", "ISRG", "UNH", "LLY",
    "JPM", "V", "MA", "GS", "MS", "CAT", "DE", "GE", "HON", "ETN", "LIN", "APH"
]

def invia_telegram(testo):
    if not BOT_TOKEN:
        print("TELEGRAM_TOKEN non configurato.")
        return False
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": int(CHAT_ID),
        "text": testo,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }
    res = requests.post(url, data=json.dumps(payload), headers={"Content-Type": "application/json"}, timeout=15)
    return res.status_code == 200

def calc_poc(df, div=80):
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
def analizza_fondamentali_5min(tk_sym):
    res = {
        "nome": tk_sym, "gg_earn": 999, "earn_lbl": "N/D",
        "score_fond": 0, "fond_ok": False, "eps_str": "N/D", "pe_str": "N/D",
        "rev_growth_str": "N/D", "earn_growth_str": "N/D",
        "fcf_str": "N/D", "fcf_positivo": True,
        "debito_ebitda_str": "N/D", "debito_ok": True, "margine_op_str": "N/D"
    }
    punti_f = 0
    try:
        tk_obj = yf.Ticker(tk_sym)

        ed = tk_obj.get_earnings_dates(limit=6)
        if ed is not None and not ed.empty:
            ed_i = pd.to_datetime(ed.index).tz_localize(None)
            oggi = pd.Timestamp.now().tz_localize(None)
            fut = ed_i[ed_i >= oggi]
            if len(fut) > 0:
                gg = int((fut.min() - oggi).days)
                res["gg_earn"] = gg
                res["earn_lbl"] = f"TRA {gg}g ({fut.min().strftime('%d/%m')})"

        info = tk_obj.info if isinstance(tk_obj.info, dict) else {}
        res["nome"] = str(info.get("shortName") or info.get("longName") or tk_sym).strip()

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
            res["debito_ebitda_str"] = "0.00x"
            res["debito_ok"] = True
            punti_f += 4

        res["score_fond"] = min(20, punti_f)
        res["fond_ok"] = (res["score_fond"] >= 11) and res["fcf_positivo"] and res["debito_ok"]
    except Exception:
        pass
    return res
def valuta_titolo_swing(tk, df_raw, spx_bull):
    df = df_raw.dropna(subset=["Open", "High", "Low", "Close"]).copy()
    if len(df) < 120:
        return None

    c = df["Close"].astype(float)
    h = df["High"].astype(float)
    l = df["Low"].astype(float)
    o = df["Open"].astype(float)
    v = df["Volume"].astype(float) if "Volume" in df.columns else pd.Series(0.0, index=df.index)

    p_now, p_prev = float(c.iloc[-1]), float(c.iloc[-2])
    o_now, h_now, l_now, o_prev = float(o.iloc[-1]), float(h.iloc[-1]), float(l.iloc[-1]), float(o.iloc[-2])

    res_10g = float(h.iloc[-11:-1].max())
    rng_now = max(1e-6, h_now - l_now)
    body_pct = ((p_now - o_now) / rng_now) * 100.0
    is_maru = (p_now > o_now) and (body_pct >= 70.0)
    is_engulf = (p_prev < o_prev) and (p_now > o_now) and (o_now <= p_prev * 1.003) and (p_now >= o_prev)
    candela_ok = is_maru or is_engulf

    poc_90 = calc_poc(df.tail(90), div=70)
    sopra_poc90 = (poc_90 is not None) and (p_now >= poc_90)
    trigger_ok = (p_now > res_10g) and candela_ok and sopra_poc90

    if not trigger_ok:
        return None

    fond = analizza_fondamentali_5min(tk)
    if fond["gg_earn"] <= 15:
        return None

    vol_20 = float(v.tail(20).mean())
    rvol = float(v.iloc[-1] / vol_20) if vol_20 > 0 else 1.0
    liq_ok = (vol_20 * p_now) >= 3_000_000

    sma200_now = float(c.rolling(200).mean().iloc[-1])
    ema20_now = float(c.ewm(span=20, adjust=False).mean().iloc[-1])
    dist_sma200 = ((p_now - sma200_now) / sma200_now) * 100.0 if sma200_now > 0 else 0.0

    ath_val = float(h.max())
    dd_ath = ((p_now - ath_val) / ath_val) * 100.0 if ath_val > 0 else 0.0
    d_ath = h.idxmax()
    poc_ath = calc_poc(df.loc[d_ath:] if len(df.loc[d_ath:]) >= 10 else df.tail(15), div=70)

    score = 15
    score += fond["score_fond"] if liq_ok else max(0, fond["score_fond"] - 5)
    score += 15 if spx_bull else 0
    score += 15 if sopra_poc90 else 0
    score += 10 if p_now > ema20_now else 0
    score += 25

    if score < 70:
        return None

    tr = pd.concat([h - l, (h - c.shift(1)).abs(), (l - c.shift(1)).abs()], axis=1).max(axis=1)
    atr_14 = float(tr.rolling(14).mean().bfill().iloc[-1])
    swing_low_10g = float(l.tail(10).min())
    sl_prezzo = max(p_now - (2.0 * atr_14), min(p_now - (1.5 * atr_14), swing_low_10g * 0.995))
    rischio_unit = max(0.01, p_now - sl_prezzo)
    tp_prezzo = p_now + (rischio_unit * RR_TARGET)
    rischio_euro = CAPITALE_CONTO * (RISCHIO_PCT / 100.0)
    taglia_pz = rischio_euro / rischio_unit

    return {
        "ticker": tk, "nome": fond["nome"], "score": int(score),
        "p_now": p_now, "res_10g": res_10g, "sl": sl_prezzo, "tp": tp_prezzo,
        "pezzi": taglia_pz, "rischio_euro": rischio_euro, "controvalore": taglia_pz * p_now,
        "rvol": rvol, "atr_14": atr_14, "sma200": sma200_now, "dist_sma200": dist_sma200,
        "dd_ath": dd_ath, "poc_90": poc_90, "poc_ath": poc_ath,
        "pattern": f"Marubozu {body_pct:.0f}%" if is_maru else "Bullish Engulfing",
        "fond": fond
    }

def main():
    mercato_target = os.getenv("MERCATO_SWING", "TUTTI").upper()
    if mercato_target == "ITA":
        paniere, titolo_mkt = PANIERE_ITA, "Piazza Affari (ITA)"
    elif mercato_target == "USA":
        paniere, titolo_mkt = PANIERE_USA, "Wall Street (USA)"
    else:
        paniere, titolo_mkt = PANIERE_ITA + PANIERE_USA, "Globale (ITA + USA)"

    df_spy = yf.download("^GSPC", period="1y", interval="1d", auto_adjust=True, multi_level_index=False, progress=False)
    spx_bull = True
    if df_spy is not None and len(df_spy) >= 200:
        c_spy = df_spy["Close"].astype(float).dropna()
        spx_bull = float(c_spy.iloc[-1]) >= float(c_spy.rolling(200).mean().iloc[-1])

    segnali = []
    for i in range(0, len(paniere), 25):
        blocco = paniere[i:i + 25]
        raw = yf.download(blocco, period="2y", interval="1d", group_by="ticker", auto_adjust=False, threads=False, progress=False)
        for tk in blocco:
            try:
                df_t = raw[tk] if isinstance(raw.columns, pd.MultiIndex) else raw
                res = valuta_titolo_swing(tk, df_t, spx_bull)
                if res:
                    segnali.append(res)
            except Exception:
                continue

    if not segnali:
        print(f"Nessun semaforo verde swing rilevato oggi su {titolo_mkt}.")
        return

    segnali.sort(key=lambda x: x["score"], reverse=True)
    header = (
        f"🎯 <b>SCANNER SWING TRADING PRO — {titolo_mkt}</b>\n"
        f"<i>Trovati {len(segnali)} setup con Semaforo Verde (Score &gt;= 70)</i>"
    )
    invia_telegram(header)

    for s in segnali[:6]:
        f = s["fond"]
        tag = s["ticker"].replace(".MI", "")
        poc_ath_txt = (
            f"supporto sottostante a ${s['poc_ath']:.2f}"
            if (s["poc_ath"] and s["p_now"] >= s["poc_ath"])
            else (f"resistenza superiore a ${s['poc_ath']:.2f}" if s["poc_ath"] else "N/D")
        )
        msg = (
            f"🟢 <b>ENTRA ORA — {s['nome']} (#{tag}) | Score: {s['score']}/100</b>\n\n"
            f"• <b>1. Fondamentali (5 Min):</b> Fatturato <code>{f['rev_growth_str']}</code> | Utili <code>{f['earn_growth_str']}</code> | "
            f"FCF: <code>{f['fcf_str']}</code> | Debito/EBITDA: <code>{f['debito_ebitda_str']}</code> | P/E: <code>{f['pe_str']}</code> | Utili: <b>{f['earn_lbl']}</b>\n"
            f"• <b>2. Trend &amp; Volumi:</b> Prezzo <b>${s['p_now']:.2f}</b> (SMA200: ${s['sma200']:.2f}, {s['dist_sma200']:+.1f}% | DD ATH: {s['dd_ath']:.1f}%) | "
            f"POC 90g: ${s['poc_90']:.2f} | POC ATH: {poc_ath_txt}\n"
            f"• <b>3. Trigger Confermato:</b> Rottura <code>${s['res_10g']:.2f}</code> con <b>{s['pattern']}</b> (RVOL {s['rvol']:.2f}x)\n"
            f"• <b>4. Piano Operativo (ATR: ${s['atr_14']:.2f}):</b>\n"
            f"  — 🎯 <b>Entry:</b> <code>${s['p_now']:.2f}</code>\n"
            f"  — 🛑 <b>Stop Loss:</b> <code>${s['sl']:.2f}</code>\n"
            f"  — 🏁 <b>Take Profit (1:{RR_TARGET}):</b> <code>${s['tp']:.2f}</code>\n"
            f"  — ⚖️ <b>Taglia ({RISCHIO_PCT}% su {CAPITALE_CONTO:,.0f}):</b> <b>{s['pezzi']:.2f} azioni</b> (Noz. {s['controvalore']:,.0f})"
        )
        invia_telegram(msg)

if __name__ == "__main__":
    main()
