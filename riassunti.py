"""
Riassunti a parole che compaiono SOTTO ogni grafico della dashboard.

Ogni funzione riceve il "periodo" (dati già ripuliti dai giorni senza orologio,
date del periodo scelto e del periodo precedente di pari durata) e restituisce
una lista di frasi. Le frasi sono costruite con regole fisse (niente intelligenza
artificiale) e sono scritte in italiano e in inglese con tr("...", "...").

I confronti dicono sempre con QUALI date si confronta e quali sono i due valori,
così si capisce esattamente cosa è cambiato.

Nelle frasi si può usare <b>grassetto</b>.
"""

from dataclasses import dataclass

import pandas as pd

import metrics
from lingua import TIPI_ATTIVITA, STATI_HRV, data_breve, data_lunga, num, tr, traduci


@dataclass
class Periodo:
    dati: dict                 # dati ripuliti (metrics.solo_dati_validi)
    inizio: pd.Timestamp
    fine: pd.Timestamp
    prec_inizio: pd.Timestamp
    prec_fine: pd.Timestamp
    giorni: int


# ----------------------------------------------------------------------
# Funzioni di aiuto
# ----------------------------------------------------------------------
def ore_min(minuti):
    m = round(minuti)
    return f"{m // 60}h{m % 60:02d}"


def _data(d, da, a):
    """Per periodi lunghi (più di 2 mesi) aggiungiamo l'anno, altrimenti le date sarebbero ambigue."""
    return data_lunga(d) if (a - da).days > 60 else data_breve(d)


def intervallo(da, a):
    return f"{_data(da, da, a)}–{_data(a, da, a)}"


def dal_al(da, a):
    """'Dal 01/11 al 30/11' / 'From 11/01 to 11/30' (a inizio frase)."""
    return tr(f"Dal {_data(da, da, a)} al {_data(a, da, a)}", f"From {_data(da, da, a)} to {_data(a, da, a)}")


def nome_precedente(p):
    """'nei 30 giorni precedenti (02/10–31/10)'"""
    testo = {7: tr("nei 7 giorni precedenti", "in the previous 7 days"),
             30: tr("nei 30 giorni precedenti", "in the previous 30 days"),
             90: tr("nei 3 mesi precedenti", "in the previous 3 months"),
             365: tr("nell'anno precedente", "in the previous year")}[p.giorni]
    return f"{testo} ({intervallo(p.prec_inizio, p.prec_fine)})"


def serie(p, tabella, colonna, precedente=False):
    """Una colonna giornaliera ritagliata sul periodo (o sul periodo precedente)."""
    df = p.dati[tabella]
    da, a = (p.prec_inizio, p.prec_fine) if precedente else (p.inizio, p.fine)
    if df.empty or colonna not in df.columns:
        return pd.Series(dtype=float)
    return df[colonna].reindex(pd.date_range(da, a, freq="D"))


def media(s):
    s = pd.to_numeric(s, errors="coerce").dropna()
    return s.mean() if len(s) else None


def confronto(p, ora, prima, formato, soglia, meglio="alto", unita_diff=None):
    """Frase completa di confronto con il periodo precedente, con date e valori.
    formato(x)  -> come scrivere un valore (es. 6h42)
    unita_diff  -> come scrivere la differenza (es. lambda d: '6 minuti'); se manca usa formato
    meglio      -> 'alto', 'basso' o None (se nessuna direzione è migliore)"""
    if ora is None or prima is None:
        return tr(f"Per {nome_precedente(p)} non ci sono abbastanza dati per un confronto.",
                  f"There is not enough data {nome_precedente(p)} for a comparison.")
    diff = ora - prima
    inizio = tr(f"Per confronto, {nome_precedente(p)} la media era {formato(prima)}",
                f"For comparison, {nome_precedente(p)} the average was {formato(prima)}")
    if abs(diff) <= soglia:
        return inizio + tr(": praticamente uguale.", ": practically the same.")
    quanto = (unita_diff or formato)(abs(diff))
    direzione = tr("in più", "more") if diff > 0 else tr("in meno", "less")
    frase = inizio + tr(f", quindi adesso sono {quanto} {direzione}", f", so now it is {quanto} {direzione}")
    if meglio:
        buono = (diff > 0) == (meglio == "alto")
        frase += tr(", un miglioramento" if buono else ", un peggioramento",
                    ", an improvement" if buono else ", a worsening")
    return frase + "."


def esclusi(p, quali):
    """Frase su giorni/notti esclusi nel periodo perché l'orologio non era indossato."""
    date = p.dati["esclusi_notti" if quali == "notti" else "esclusi_giorni"]
    oggi = pd.Timestamp.today().normalize()
    dentro = [d for d in date if p.inizio <= d <= p.fine and d != oggi]
    frasi = []
    if dentro:
        elenco = ", ".join(_data(d, p.inizio, p.fine) for d in dentro[:8]) + ("…" if len(dentro) > 8 else "")
        frasi.append(tr(f"{'Escluse dalle medie' if quali == 'notti' else 'Esclusi dalle medie'} {len(dentro)} "
                        f"{'notti' if quali == 'notti' else 'giorni'} "
                        f"in cui l'orologio non è stato indossato abbastanza ({elenco}).",
                        f"{len(dentro)} {'nights' if quali == 'notti' else 'days'} left out of the averages "
                        f"because the watch was not worn enough ({elenco})."))
    if quali == "giorni" and p.inizio <= oggi <= p.fine:
        frasi.append(tr("Oggi non è incluso perché la giornata non è ancora finita.",
                        "Today is not included because the day is not over yet."))
    return " ".join(frasi)


def minuti_da_mezzogiorno(hhmm):
    """Per fare la media degli orari a cavallo della mezzanotte (23:30 e 00:30 sono vicini)."""
    if not isinstance(hhmm, str):
        return None
    h, m = map(int, hhmm.split(":"))
    return (h * 60 + m - 12 * 60) % (24 * 60)


def orario(minuti_da_mezzog):
    m = round(minuti_da_mezzog + 12 * 60) % (24 * 60)
    return f"{m // 60:02d}:{m % 60:02d}"


def minuti_testo(d):
    return tr(f"{round(d)} minuti", f"{round(d)} minutes")


# ----------------------------------------------------------------------
# Un riassunto per ogni grafico
# ----------------------------------------------------------------------
def sonno(p):
    tot = serie(p, "sonno", "totale_min")
    n = int(tot.notna().sum())
    if n == 0:
        return []
    periodo = intervallo(p.inizio, p.fine)
    m, m_prec = media(tot), media(serie(p, "sonno", "totale_min", True))
    frasi = [tr(f"{dal_al(p.inizio, p.fine)} hai dormito in media <b>{ore_min(m)}</b> a notte (calcolato su {n} notti valide).",
                f"{dal_al(p.inizio, p.fine)} you slept on average <b>{ore_min(m)}</b> per night (based on {n} valid nights)."),
             confronto(p, m, m_prec, ore_min, soglia=4, unita_diff=minuti_testo)]
    corte = int((tot < 420).sum())
    debito = media(serie(p, "sonno", "fabbisogno_min") - tot)
    f = tr(f"<b>{corte} notti su {n}</b> sono state sotto le 7 ore.", f"<b>{corte} of {n} nights</b> were under 7 hours.")
    if debito is not None and debito > 10:
        f += tr(f" Garmin stimava che ti servisse di più: in media ti sono mancati <b>{round(debito)} minuti</b> a notte.",
                f" Garmin estimated you needed more: on average you were <b>{round(debito)} minutes</b> short per night.")
    elif debito is not None:
        f += tr(" In media hai dormito quanto ti serviva secondo Garmin.", " On average you slept as much as Garmin estimated you needed.")
    frasi.append(f)
    punti = serie(p, "sonno", "punteggio")
    pm, pm_prec = media(punti), media(serie(p, "sonno", "punteggio", True))
    if pm is not None:
        giudizio = (tr("ottimo", "excellent") if pm >= 90 else tr("buono", "good") if pm >= 80
                    else tr("discreto", "fair") if pm >= 60 else tr("scarso", "poor"))
        frasi.append(tr(f"Punteggio medio del sonno <b>{num(pm)}/100</b>, cioè {giudizio}. ",
                        f"Average sleep score <b>{num(pm)}/100</b>, which is {giudizio}. ")
                     + confronto(p, pm, pm_prec, lambda x: f"{num(x)}/100", soglia=1,
                                 unita_diff=lambda d: tr(f"{num(d)} punti", f"{num(d)} points")))
    prof, rem = media(serie(p, "sonno", "profondo_min")), media(serie(p, "sonno", "rem_min"))
    if prof is not None and rem is not None and m:
        pp, pr = 100 * prof / m, 100 * rem / m
        f = tr(f"Sonno profondo {num(pp)}% (di solito 16–33%), REM {num(pr)}% (di solito 21–31%).",
               f"Deep sleep {num(pp)}% (usually 16-33%), REM {num(pr)}% (usually 21-31%).")
        if pr < 21:
            f += tr(" Il REM è un po' basso: di solito cresce andando a letto prima e con orari regolari.",
                    " REM is a bit low: it usually increases with earlier, more regular bedtimes.")
        frasi.append(f)
    letto = media(serie(p, "sonno", "ora_inizio").map(minuti_da_mezzogiorno))
    if letto is not None:
        frasi.append(tr(f"Di solito ti addormenti verso le <b>{orario(letto)}</b>.", f"You usually fall asleep around <b>{orario(letto)}</b>."))
    if punti.notna().sum() >= 3:
        frasi.append(tr(f"Notte migliore: {data_breve(punti.idxmax())} ({num(punti.max())}/100); "
                        f"peggiore: {data_breve(punti.idxmin())} ({num(punti.min())}/100).",
                        f"Best night: {data_breve(punti.idxmax())} ({num(punti.max())}/100); "
                        f"worst: {data_breve(punti.idxmin())} ({num(punti.min())}/100)."))
    escl = esclusi(p, "notti")
    if escl:
        frasi.append(escl)
    return frasi


def hrv(p):
    v = serie(p, "hrv", "media_notte_ms")
    n = int(v.notna().sum())
    if n == 0:
        return []
    bassa, alta = serie(p, "hrv", "baseline_bassa_ms"), serie(p, "hrv", "baseline_alta_ms")
    m, m_prec = media(v), media(serie(p, "hrv", "media_notte_ms", True))
    ms = lambda x: f"{num(x)} ms"
    frasi = [tr(f"{dal_al(p.inizio, p.fine)} la tua HRV notturna media è <b>{num(m)} ms</b> ({n} notti valide).",
                f"{dal_al(p.inizio, p.fine)} your average overnight HRV is <b>{num(m)} ms</b> ({n} valid nights)."),
             confronto(p, m, m_prec, ms, soglia=1)]
    sotto = int((v < bassa).sum())
    ultima_b, ultima_a = bassa.dropna(), alta.dropna()
    f = ""
    if len(ultima_b):
        f = tr(f"La tua fascia normale (baseline) adesso è {num(ultima_b.iloc[-1])}–{num(ultima_a.iloc[-1])} ms. ",
               f"Your normal range (baseline) is now {num(ultima_b.iloc[-1])}-{num(ultima_a.iloc[-1])} ms. ")
    f += tr(f"<b>{sotto} notti su {n}</b> sono state sotto la fascia", f"<b>{sotto} of {n} nights</b> were below the range")
    f += (tr(": il corpo sta recuperando meno del solito, controlla sonno, stress e carico.",
             ": your body is recovering less than usual, check sleep, stress and training load.") if sotto / n > 0.3
          else tr(": nella norma.", ": normal."))
    frasi.append(f)
    if n >= 6:
        valori = v.dropna()
        meta = len(valori) // 2
        prima, dopo = valori.iloc[:meta].mean(), valori.iloc[meta:].mean()
        soglia = max(2, 0.04 * prima)
        andamento = (tr("in salita", "rising") if dopo - prima > soglia else
                     tr("in discesa", "falling") if prima - dopo > soglia else tr("stabile", "stable"))
        frasi.append(tr(f"Dentro il periodo l'HRV è <b>{andamento}</b>: media della prima metà {num(prima)} ms, della seconda metà {num(dopo)} ms.",
                        f"Within the period HRV is <b>{andamento}</b>: first-half average {num(prima)} ms, second-half {num(dopo)} ms."))
    stati = serie(p, "hrv", "stato").dropna()
    stati = stati[stati.isin(STATI_HRV.keys())].value_counts()   # "NONE" = Garmin non ha dato un giudizio
    if len(stati):
        frasi.append(tr("Giudizio di Garmin sulle notti: ", "Garmin's status for the nights: ")
                     + ", ".join(f"{traduci(STATI_HRV, s)} {c}" for s, c in stati.items()) + ".")
    escl = esclusi(p, "notti")
    if escl:
        frasi.append(escl)
    return frasi


def battito(p):
    v = serie(p, "giornaliero", "battito_riposo")
    n = int(v.notna().sum())
    if n == 0:
        return []
    m, m_prec = media(v), media(serie(p, "giornaliero", "battito_riposo", True))
    bpm = lambda x: f"{num(x)} bpm"
    frasi = [tr(f"{dal_al(p.inizio, p.fine)} il battito a riposo medio è <b>{num(m)} bpm</b> ({n} giorni validi).",
                f"{dal_al(p.inizio, p.fine)} your average resting heart rate is <b>{num(m)} bpm</b> ({n} valid days)."),
             confronto(p, m, m_prec, bpm, soglia=0.5, meglio="basso"),
             tr(f"Il più basso è stato {num(v.min())} bpm ({data_breve(v.idxmin())}), il più alto {num(v.max())} bpm ({data_breve(v.idxmax())}).",
                f"The lowest was {num(v.min())} bpm ({data_breve(v.idxmin())}), the highest {num(v.max())} bpm ({data_breve(v.idxmax())}).")]
    # Giorni "anomali": 5 o più battiti sopra la tua media dei 30 giorni precedenti
    tutto = p.dati["giornaliero"]["battito_riposo"]
    base = tutto.rolling(30, min_periods=7).mean().shift(1).reindex(v.index)
    alti = v[v >= base + 5]
    if len(alti):
        elenco = ", ".join(data_breve(d) for d in alti.index[:6]) + ("…" if len(alti) > 6 else "")
        frasi.append(tr(f"<b>{len(alti)} giorni</b> con il battito 5 o più sopra la tua media dei 30 giorni prima ({elenco}): "
                        "di solito coincidono con stanchezza, notti corte, alcol o un malanno in arrivo.",
                        f"<b>{len(alti)} days</b> with heart rate 5 or more above your previous 30-day average ({elenco}): "
                        "these usually match fatigue, short nights, alcohol or an illness coming."))
    else:
        frasi.append(tr("Nessun giorno con il battito anomalo (5 o più sopra la tua media dei 30 giorni prima).",
                        "No days with an unusual heart rate (5 or more above your previous 30-day average)."))
    escl = esclusi(p, "giorni")
    if escl:
        frasi.append(escl)
    return frasi


def body_battery_stress(p):
    bb = serie(p, "giornaliero", "bb_max")
    n = int(bb.notna().sum())
    if n == 0:
        return []
    m, m_prec = media(bb), media(serie(p, "giornaliero", "bb_max", True))
    bene, scarichi = int((bb >= 75).sum()), int((bb < 50).sum())
    frasi = [tr(f"{dal_al(p.inizio, p.fine)} la Body Battery ha raggiunto in media un massimo di <b>{num(m)}</b> al giorno ({n} giorni validi).",
                f"{dal_al(p.inizio, p.fine)} Body Battery reached on average a daily peak of <b>{num(m)}</b> ({n} valid days)."),
             confronto(p, m, m_prec, num, soglia=1,
                       unita_diff=lambda d: tr(f"{num(d)} punti", f"{num(d)} points")),
             tr(f"Ti sei ricaricato bene (sopra 75) <b>{bene} giorni su {n}</b>" + (f", poco (sotto 50) {scarichi} giorni." if scarichi else "."),
                f"You recharged well (above 75) on <b>{bene} of {n} days</b>" + (f", poorly (below 50) on {scarichi} days." if scarichi else "."))]
    st = serie(p, "giornaliero", "stress_medio")
    sm, sm_prec = media(st), media(serie(p, "giornaliero", "stress_medio", True))
    if sm is not None:
        giudizio = (tr("molto rilassato", "very relaxed") if sm <= 25 else tr("buono", "good") if sm <= 35
                    else tr("moderato", "moderate") if sm <= 50 else tr("alto", "high"))
        frasi.append(tr(f"Stress medio della giornata <b>{num(sm)}</b> su 100, cioè {giudizio}. ",
                        f"Average daily stress <b>{num(sm)}</b> out of 100, which is {giudizio}. ")
                     + confronto(p, sm, sm_prec, num, soglia=1, meglio="basso",
                                 unita_diff=lambda d: tr(f"{num(d)} punti", f"{num(d)} points")))
        alto, riposo = media(serie(p, "giornaliero", "stress_alto_pct")), media(serie(p, "giornaliero", "stress_riposo_pct"))
        if alto is not None and riposo is not None:
            frasi.append(tr(f"In una giornata tipo passi il <b>{num(riposo)}%</b> del tempo in riposo e il <b>{num(alto)}%</b> con stress alto.",
                            f"On a typical day you spend <b>{num(riposo)}%</b> of the time at rest and <b>{num(alto)}%</b> with high stress."))
    escl = esclusi(p, "giorni")
    if escl:
        frasi.append(escl)
    return frasi


SPIEGAZIONE_ZONA = {
    "In calo": ("ti stai allenando meno di quanto sei abituato: va bene per recuperare, ma se dura a lungo la forma cala.",
                "you are training less than you are used to: fine for recovery, but if it lasts your fitness drops."),
    "Produttivo": ("giusto equilibrio: stai costruendo forma senza esagerare.",
                   "good balance: you are building fitness without overdoing it."),
    "Attenzione": ("stai aumentando in fretta: tieni d'occhio sonno, HRV e dolori.",
                   "you are ramping up quickly: keep an eye on sleep, HRV and aches."),
    "Sovraccarico": ("aumento troppo brusco: il rischio di infortuni è più alto, conviene alleggerire qualche giorno.",
                     "too sudden an increase: injury risk is higher, consider easing off for a few days."),
}


def carico(p):
    c = p.dati["carichi"]
    if c.empty:
        return []
    periodo = c.reindex(pd.date_range(p.inizio, p.fine))
    prima = c.reindex(pd.date_range(p.prec_inizio, p.prec_fine))
    frasi = []
    tot, tot_prec = periodo["carico"].sum(min_count=1), prima["carico"].sum(min_count=1)
    if pd.notna(tot):
        riposo = int((periodo["carico"] == 0).sum())
        frasi.append(tr(f"{dal_al(p.inizio, p.fine)} il carico di allenamento totale è <b>{num(tot)}</b>, con {riposo} giorni di riposo su {periodo['carico'].notna().sum()}.",
                        f"{dal_al(p.inizio, p.fine)} total training load is <b>{num(tot)}</b>, with {riposo} rest days out of {periodo['carico'].notna().sum()}."))
        if pd.notna(tot_prec) and tot_prec > 0:
            pct = 100 * (tot - tot_prec) / tot_prec
            frasi.append(tr(f"Per confronto, {nome_precedente(p)} il totale era {num(tot_prec)}: adesso ti alleni il {num(abs(pct))}% {'di più' if pct >= 0 else 'di meno'}.",
                            f"For comparison, {nome_precedente(p)} the total was {num(tot_prec)}: now you are training {num(abs(pct))}% {'more' if pct >= 0 else 'less'}."))
    oggi = c.loc[:p.fine].tail(1)
    zona = oggi["zona_acwr"].iloc[0] if len(oggi) else None
    if zona:
        frasi.append(tr(f"Oggi il rapporto acuto/cronico (ACWR) è <b>{num(oggi['acwr'].iloc[0], 2)}</b>, zona «<b>{metrics.etichetta(zona)}</b>»: ",
                        f"Today the acute:chronic ratio (ACWR) is <b>{num(oggi['acwr'].iloc[0], 2)}</b>, zone '<b>{metrics.etichetta(zona)}</b>': ")
                     + tr(*SPIEGAZIONE_ZONA[zona]))
    else:
        frasi.append(tr("Il rapporto acuto/cronico non è calcolabile: servono almeno 28 giorni di dati.",
                        "The acute:chronic ratio cannot be calculated: at least 28 days of data are needed."))
    zone = periodo["zona_acwr"].dropna().value_counts()
    if len(zone) and p.giorni > 7:
        frasi.append(tr("Giorni passati in ogni zona: ", "Days spent in each zone: ")
                     + ", ".join(f"{metrics.etichetta(z).lower()} {n}" for z, n in zone.items()) + ".")
    return frasi


def vo2max(p):
    forma = p.dati["forma"]
    v = forma["vo2max"].loc[p.inizio:p.fine].dropna() if not forma.empty else pd.Series(dtype=float)
    frasi = []
    if len(v) >= 2:
        diff = v.iloc[-1] - v.iloc[0]
        andamento = (tr("salito", "risen") if diff >= 0.5 else tr("sceso", "dropped") if diff <= -0.5
                     else tr("rimasto stabile", "stayed stable"))
        frasi.append(tr(f"Il VO2 max è <b>{andamento}</b>: era {num(v.iloc[0], 1)} il {data_breve(v.index[0])} "
                        f"ed è <b>{num(v.iloc[-1], 1)}</b> il {data_breve(v.index[-1])}. Il valore più alto del periodo è {num(v.max(), 1)}.",
                        f"VO2 max has <b>{andamento}</b>: it was {num(v.iloc[0], 1)} on {data_breve(v.index[0])} "
                        f"and is <b>{num(v.iloc[-1], 1)}</b> on {data_breve(v.index[-1])}. The highest value in the period is {num(v.max(), 1)}."))
    tendenza, variazione = metrics.tendenza_vo2(forma, p.fine)
    if tendenza:
        frasi.append(tr(f"Considerando solo le ultime 4 settimane è <b>{metrics.etichetta(tendenza)}</b> "
                        f"(la retta di tendenza cambia di {num(variazione, 1)} in 4 settimane). "
                        "Sale con allenamento costante e qualche seduta intensa, scende con le pause.",
                        f"Looking only at the last 4 weeks it is <b>{metrics.etichetta(tendenza)}</b> "
                        f"(the trend line changes by {num(variazione, 1)} over 4 weeks). "
                        "It rises with consistent training and some hard sessions, and drops with breaks."))
    eta = forma[["eta_fitness", "eta_reale"]].loc[:p.fine].dropna() if not forma.empty else pd.DataFrame()
    if len(eta):
        e, r = eta["eta_fitness"].iloc[-1], eta["eta_reale"].iloc[-1]
        frasi.append(tr(f"Età fitness secondo Garmin: <b>{num(e, 1)} anni</b>, contro {num(r)} anni reali"
                        + (": il tuo fisico è più giovane della tua età." if e < r else "."),
                        f"Fitness age according to Garmin: <b>{num(e, 1)} years</b>, compared with a real age of {num(r)}"
                        + (": your body is younger than your age." if e < r else ".")))
    frasi.append(tr("Un punto nel grafico = un giorno in cui Garmin ha aggiornato il VO2 max (di solito dopo una corsa).",
                    "One point in the chart = one day Garmin updated VO2 max (usually after a run)."))
    return frasi


def passi(p):
    s = serie(p, "giornaliero", "passi")
    n = int(s.notna().sum())
    if n == 0:
        return []
    m, m_prec = media(s), media(serie(p, "giornaliero", "passi", True))
    frasi = [tr(f"{dal_al(p.inizio, p.fine)} hai fatto in media <b>{num(m)} passi al giorno</b> ({n} giorni validi).",
                f"{dal_al(p.inizio, p.fine)} you averaged <b>{num(m)} steps per day</b> ({n} valid days)."),
             confronto(p, m, m_prec, num, soglia=200,
                       unita_diff=lambda d: tr(f"{num(d)} passi al giorno", f"{num(d)} steps per day"))]
    raggiunti = int((s >= serie(p, "giornaliero", "obiettivo_passi")).sum())
    frasi.append(tr(f"Hai raggiunto l'obiettivo di passi <b>{raggiunti} giorni su {n}</b> (l'obiettivo si adatta da solo: sale se lo raggiungi spesso). "
                    f"Giorno con più passi: {data_breve(s.idxmax())}, {num(s.max())}.",
                    f"You reached your step goal on <b>{raggiunti} of {n} days</b> (the goal adapts: it rises if you hit it often). "
                    f"Day with most steps: {data_breve(s.idxmax())}, {num(s.max())}."))
    im = serie(p, "giornaliero", "minuti_moderati") + 2 * serie(p, "giornaliero", "minuti_intensi")
    settimanali = im.dropna().mean() * 7 if im.notna().any() else None
    if settimanali is not None:
        frasi.append(tr(f"Minuti intensi: circa <b>{num(settimanali)} a settimana</b> (l'OMS consiglia almeno 150)"
                        + (": sei sopra la soglia." if settimanali >= 150 else ": sei sotto la soglia."),
                        f"Intensity minutes: about <b>{num(settimanali)} per week</b> (the WHO recommends at least 150)"
                        + (": you are above it." if settimanali >= 150 else ": you are below it.")))
    escl = esclusi(p, "giorni")
    if escl:
        frasi.append(escl)
    return frasi


def attivita(p):
    a = p.dati["attivita"]
    tutte = a[(a["data"] >= p.inizio) & (a["data"] <= p.fine)]
    valide = tutte[tutte["plausibile"] == 1]
    if tutte.empty:
        return []
    per_tipo = valide["tipo"].map(lambda t: traduci(TIPI_ATTIVITA, t).lower()).value_counts()
    ore = valide["durata_s"].sum() / 3600
    frasi = [tr(f"{dal_al(p.inizio, p.fine)}: <b>{len(valide)} attività</b> per {num(ore, 1)} ore in tutto (",
                f"{dal_al(p.inizio, p.fine)}: <b>{len(valide)} activities</b>, {num(ore, 1)} hours in total (")
             + ", ".join(f"{t} {n}" for t, n in per_tipo.items()) + ")."]

    def corse(df):
        return df[df["tipo"].str.contains("running", na=False) & (df["distanza_m"] > 0)]

    def passo(c):
        r = c["durata_s"].sum() / (c["distanza_m"].sum() / 1000)
        return f"{int(r // 60)}:{int(r % 60):02d} /km"
    c = corse(valide)
    c_prec = corse(a[(a["data"] >= p.prec_inizio) & (a["data"] <= p.prec_fine) & (a["plausibile"] == 1)])
    if len(c):
        km = c["distanza_m"].sum() / 1000
        frasi.append(tr(f"Corsa: <b>{num(km, 1)} km</b> in {len(c)} uscite, passo medio <b>{passo(c)}</b>, battito medio {num(c['battito_medio'].mean())} bpm.",
                        f"Running: <b>{num(km, 1)} km</b> in {len(c)} runs, average pace <b>{passo(c)}</b>, average heart rate {num(c['battito_medio'].mean())} bpm."))
        if len(c_prec):
            km_p = c_prec["distanza_m"].sum() / 1000
            frasi.append(tr(f"Per confronto, {nome_precedente(p)}: {num(km_p, 1)} km in {len(c_prec)} uscite, passo {passo(c_prec)}, "
                            f"battito {num(c_prec['battito_medio'].mean())} bpm. Se il passo migliora a parità di battito, stai migliorando.",
                            f"For comparison, {nome_precedente(p)}: {num(km_p, 1)} km in {len(c_prec)} runs, pace {passo(c_prec)}, "
                            f"heart rate {num(c_prec['battito_medio'].mean())} bpm. If pace improves at the same heart rate, you are getting fitter."))
        zone = [c[f"zona{z}_s"].sum() for z in range(1, 6)]
        if sum(zone) > 0:
            facili = 100 * (zone[0] + zone[1]) / sum(zone)
            frasi.append(tr(f"Il <b>{num(facili)}%</b> del tempo di corsa è stato in zona 1–2 (facile). Molti allenatori consigliano circa l'80%"
                            + (": corri spesso più forte del necessario nelle uscite lente." if facili < 60 else "."),
                            f"<b>{num(facili)}%</b> of running time was in zones 1-2 (easy). Many coaches recommend about 80%"
                            + (": you often run harder than needed on easy runs." if facili < 60 else ".")))
    rec = valide["recupero_min"].dropna()
    if len(rec):
        frasi.append(tr(f"Dopo le attività l'orologio ha stimato in media <b>{num(rec.mean() / 60)} ore</b> di recupero (al massimo {num(rec.max() / 60)} ore).",
                        f"After activities the watch estimated on average <b>{num(rec.mean() / 60)} hours</b> of recovery (at most {num(rec.max() / 60)} hours)."))
    escluse = tutte[tutte["plausibile"] == 0]
    if len(escluse):
        frasi.append(tr(f"{len(escluse)} attività con dati impossibili (per esempio una corsa a velocità da auto) sono escluse dai calcoli.",
                        f"{len(escluse)} activities with impossible data (for example a run at car speed) are left out of calculations."))
    return frasi
