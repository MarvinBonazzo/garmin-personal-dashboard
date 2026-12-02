"""
Riassunti a parole accanto a ogni grafico della dashboard.

Ogni riassunto ha sempre la stessa forma, per leggerlo in pochi secondi:
  1. GIUDIZIO: un'etichetta (Bene / Così così / Attenzione) e una frase che dice come va;
  2. NUMERI CHIAVE: pochi, scritti in modo compatto;
  3. OSSERVAZIONI: cose che si notano nei tuoi dati (orari irregolari, giorni migliori,
     effetto degli allenamenti duri...), solo se i dati sono abbastanza;
  4. CONSIGLIO: al massimo uno, solo se serve.

Le frasi sono costruite con regole fisse (niente intelligenza artificiale) e sono scritte in
italiano e in inglese con tr("...", "..."). Puoi cambiare testi e soglie qui.
La prima frase di ogni lista è il giudizio: la dashboard la mostra in evidenza.
"""

from dataclasses import dataclass

import pandas as pd

import metrics
from lingua import TIPI_ATTIVITA, data_breve, data_lunga, distanza, num, passo_testo, tr, traduci


@dataclass
class Periodo:
    dati: dict                 # dati ripuliti (metrics.solo_dati_validi)
    inizio: pd.Timestamp
    fine: pd.Timestamp
    prec_inizio: pd.Timestamp
    prec_fine: pd.Timestamp
    giorni: int
    grezzi: dict = None        # dati originali (servono nella vista di un giorno)
    oggi: pd.Timestamp = None  # il "giorno di oggi" di chi guarda (fuso orario del browser)


# ======================================================================
# FUNZIONI DI AIUTO
# ======================================================================
def ore_min(minuti):
    m = round(minuti)
    return f"{m // 60}h{m % 60:02d}"


def durata(minuti):
    """'1h29' oppure '45 min'."""
    m = round(abs(minuti))
    return f"{m // 60}h{m % 60:02d}" if m >= 60 else f"{m} min"


def _data(d, da, a):
    """Per periodi lunghi (più di 2 mesi) aggiungiamo l'anno, altrimenti le date sarebbero ambigue."""
    return data_lunga(d) if (a - da).days > 60 else data_breve(d)


def intervallo(da, a):
    return f"{_data(da, da, a)}–{_data(a, da, a)}"


def dal_al(da, a):
    """'Dal 01/11 al 30/11' / 'From 11/01 to 11/30' (a inizio frase)."""
    return tr(f"Dal {_data(da, da, a)} al {_data(a, da, a)}", f"From {_data(da, da, a)} to {_data(a, da, a)}")


def _oggi(p):
    return p.oggi if p.oggi is not None else pd.Timestamp.today().normalize()


def serie(p, tabella, colonna, precedente=False):
    """Una colonna giornaliera ritagliata sul periodo (o sul periodo precedente)."""
    df = p.dati[tabella]
    da, a = (p.prec_inizio, p.prec_fine) if precedente else (p.inizio, p.fine)
    if df.empty or colonna not in df.columns:
        return pd.Series(dtype=float)
    return pd.to_numeric(df[colonna], errors="coerce").reindex(pd.date_range(da, a, freq="D")) \
        if colonna not in ("ora_inizio", "ora_fine", "stato") else df[colonna].reindex(pd.date_range(da, a, freq="D"))


def media(s):
    s = pd.to_numeric(s, errors="coerce").dropna()
    return s.mean() if len(s) else None


def giudizio(livello, testo):
    """Prima frase di ogni riassunto: etichetta colorata + frase.
    livello: 'bene', 'medio', 'male' oppure 'info' (nessuna etichetta)."""
    etichette = {"bene": tr("Bene", "Good"), "medio": tr("Così così", "So-so"), "male": tr("Attenzione", "Watch out")}
    if livello in etichette:
        return f"<span class='giudizio {livello}'>{etichette[livello]}</span> {testo}"
    return testo


def piu_meno(diff, formato):
    """'+12 min' / '−12 min' (con il segno meno tipografico)."""
    return f"{'+' if diff >= 0 else '−'}{formato(abs(diff))}"


def rispetto_prima(p):
    """'rispetto ai 30 giorni prima'"""
    return {1: tr("rispetto al giorno prima", "compared with the day before"),
            7: tr("rispetto ai 7 giorni prima", "compared with the previous 7 days"),
            30: tr("rispetto ai 30 giorni prima", "compared with the previous 30 days"),
            90: tr("rispetto ai 3 mesi prima", "compared with the previous 3 months"),
            365: tr("rispetto all'anno prima", "compared with the previous year")}[p.giorni]


def variazione(p, ora, prima, formato, soglia, meglio="alto"):
    """Frase corta sul cambiamento rispetto al periodo precedente, o '' se non c'è niente da dire."""
    if ora is None or prima is None:
        return ""
    diff = ora - prima
    if abs(diff) <= soglia:
        return tr(f"Stabile {rispetto_prima(p)} ({formato(prima)}).", f"Stable {rispetto_prima(p)} ({formato(prima)}).")
    meglio_txt = ""
    if meglio:
        buono = (diff > 0) == (meglio == "alto")
        meglio_txt = tr(", in meglio" if buono else ", in peggio", ", better" if buono else ", worse")
    return tr(f"{piu_meno(diff, formato)} {rispetto_prima(p)} (era {formato(prima)}){meglio_txt}.",
              f"{piu_meno(diff, formato)} {rispetto_prima(p)} (was {formato(prima)}){meglio_txt}.")


NOMI_GIORNI = [("lunedì", "Monday"), ("martedì", "Tuesday"), ("mercoledì", "Wednesday"), ("giovedì", "Thursday"),
               ("venerdì", "Friday"), ("sabato", "Saturday"), ("domenica", "Sunday")]


def nome_giorno(i):
    return tr(*NOMI_GIORNI[i])


def esclusi(p, quali):
    """Nota finale su giorni/notti esclusi perché l'orologio non era indossato."""
    date = p.dati["esclusi_notti" if quali == "notti" else "esclusi_giorni"]
    oggi = _oggi(p)
    dentro = [d for d in date if p.inizio <= d <= p.fine and d != oggi]
    if not dentro:
        return ""
    n = len(dentro)
    nome_it = ("notte" if n == 1 else "notti") if quali == "notti" else ("giorno" if n == 1 else "giorni")
    nome_en = ("night" if n == 1 else "nights") if quali == "notti" else ("day" if n == 1 else "days")
    parola = ("contata" if n == 1 else "contate") if quali == "notti" else ("contato" if n == 1 else "contati")
    return tr(f"<span class='nota-piccola'>Non {parola} {n} {nome_it} senza orologio.</span>",
              f"<span class='nota-piccola'>{n} {nome_en} without the watch not counted.</span>")


def minuti_da_mezzogiorno(hhmm):
    """Per fare la media degli orari a cavallo della mezzanotte (23:30 e 00:30 sono vicini)."""
    if not isinstance(hhmm, str):
        return None
    h, m = map(int, hhmm.split(":"))
    return (h * 60 + m - 12 * 60) % (24 * 60)


def orario(minuti_da_mezzog):
    m = round(minuti_da_mezzog + 12 * 60) % (24 * 60)
    return f"{m // 60:02d}:{m % 60:02d}"


def pulisci(frasi):
    return [f for f in frasi if f]


# ======================================================================
# SONNO
# ======================================================================
def sonno(p):
    tot = serie(p, "sonno", "totale_min")
    n = int(tot.notna().sum())
    if n == 0:
        return [tr("Nessuna notte registrata in questo periodo.", "No nights recorded in this period.")]
    m = media(tot)
    fabb = media(serie(p, "sonno", "fabbisogno_min"))
    punti = serie(p, "sonno", "punteggio")
    pm = media(punti)
    manca = (fabb - m) if fabb else None

    # 1. Giudizio
    if m >= 420 and (manca is None or manca <= 20) and (pm is None or pm >= 80):
        frasi = [giudizio("bene", tr("Dormi abbastanza e bene.", "You sleep enough and well."))]
    elif m < 390 or (manca is not None and manca > 90) or (pm is not None and pm < 65):
        frasi = [giudizio("male", tr("Dormi meno di quanto ti serve.", "You sleep less than you need."))]
    elif pm is not None and pm >= 75:
        frasi = [giudizio("medio", tr("Sonno di buona qualità, ma troppo corto.", "Good quality sleep, but too short."))]
    else:
        frasi = [giudizio("medio", tr("Il sonno è discreto, ma c'è margine.", "Sleep is fair, with room to improve."))]

    # 2. Numeri chiave
    f = tr(f"<b>{ore_min(m)}</b> a notte in media", f"<b>{ore_min(m)}</b> per night on average")
    if fabb and manca > 10:
        f += tr(f"; Garmin ne consiglia {ore_min(fabb)}, ti mancano circa <b>{durata(manca)}</b>.",
                f"; Garmin recommends {ore_min(fabb)}, you're about <b>{durata(manca)}</b> short.")
    else:
        f += "."
    frasi.append(f)
    corte = int((tot < 420).sum())
    if pm is not None:
        frasi.append(tr(f"Punteggio medio <b>{num(pm)}/100</b>; {corte} notti su {n} sotto le 7 ore.",
                        f"Average score <b>{num(pm)}/100</b>; {corte} of {n} nights under 7 hours."))
    frasi.append(variazione(p, m, media(serie(p, "sonno", "totale_min", True)), durata, soglia=5))

    # 3. Osservazioni
    letto = serie(p, "sonno", "ora_inizio").map(minuti_da_mezzogiorno).dropna().astype(float)
    if len(letto) >= 5:
        mediana = letto.median()
        oscillazione = letto.std()
        if oscillazione >= 50:
            frasi.append(tr(f"Vai a letto a orari irregolari: in media alle {orario(letto.mean())}, ma spesso un'ora prima o dopo.",
                            f"Your bedtime is irregular: on average {orario(letto.mean())}, but often an hour earlier or later."))
        presto = punti[letto.index][letto <= mediana].dropna()
        tardi = punti[letto.index][letto > mediana].dropna()
        if len(presto) >= 3 and len(tardi) >= 3 and presto.mean() - tardi.mean() >= 4:
            frasi.append(tr(f"Quando ti addormenti prima delle {orario(mediana)} il punteggio è {num(presto.mean())}, "
                            f"dopo scende a {num(tardi.mean())}.",
                            f"When you fall asleep before {orario(mediana)} your score is {num(presto.mean())}, "
                            f"after that it drops to {num(tardi.mean())}."))
    if p.giorni >= 14 and n >= 10:
        # Il sonno è registrato nel giorno del risveglio: le notti del fine settimana finiscono sabato e domenica
        fine_sett = tot[tot.index.dayofweek >= 5].mean()
        feriali = tot[tot.index.dayofweek < 5].mean()
        if pd.notna(fine_sett) and pd.notna(feriali) and abs(fine_sett - feriali) >= 30:
            frasi.append(tr(f"Nel fine settimana dormi {durata(fine_sett - feriali)} {'in più' if fine_sett > feriali else 'in meno'} "
                            "che in settimana.",
                            f"At weekends you sleep {durata(fine_sett - feriali)} {'more' if fine_sett > feriali else 'less'} "
                            "than on weekdays."))
    rem = media(serie(p, "sonno", "rem_min"))
    # rem = 0 vuol dire che l'orologio non misura il REM: in quel caso non diamo consigli sul REM
    rem_basso = bool(rem) and m and 100 * rem / m < 21

    # 4. Consiglio
    if manca is not None and manca > 30 and len(letto) >= 5:
        frasi.append(tr(f"Consiglio: prova ad andare a letto 30 minuti prima (verso le {orario(letto.mean() - 30)}).",
                        f"Tip: try going to bed 30 minutes earlier (around {orario(letto.mean() - 30)})."))
    elif rem_basso:
        frasi.append(tr("Consiglio: il sonno REM è un po' basso; orari regolari e meno schermi la sera lo aiutano.",
                        "Tip: REM sleep is a bit low; regular hours and fewer screens in the evening help."))
    frasi.append(esclusi(p, "notti"))
    return pulisci(frasi)


def sonno_giorno(p):
    tot = _valore(p, "sonno", "totale_min")
    if tot is None:
        return [tr("Nessun sonno registrato per questa notte (forse l'orologio non era al polso).",
                   "No sleep recorded for this night (maybe the watch was not on your wrist).")]
    punti = _valore(p, "sonno", "punteggio")
    fabb = _valore(p, "sonno", "fabbisogno_min")
    corta = fabb and tot < fabb - 20
    if (punti or 0) >= 80 and not corta:
        frasi = [giudizio("bene", tr("Bella notte: lunga abbastanza e riposante.", "Good night: long enough and restful."))]
    elif (punti or 0) >= 80:
        frasi = [giudizio("bene", tr("Notte di qualità, ma un po' corta.", "Good quality night, but a bit short."))]
    elif (punti is not None and punti < 65) or (fabb and tot < fabb - 90):
        frasi = [giudizio("male", tr("Notte corta o poco riposante.", "Short or not very restful night."))]
    else:
        frasi = [giudizio("medio", tr("Notte discreta.", "Fair night."))]
    inizio, fine = _valore(p, "sonno", "ora_inizio"), _valore(p, "sonno", "ora_fine")
    f = tr(f"<b>{ore_min(tot)}</b>", f"<b>{ore_min(tot)}</b>") + (f" ({inizio}–{fine})" if inizio and fine else "")
    if punti is not None:
        f += tr(f", punteggio <b>{num(punti)}/100</b>", f", score <b>{num(punti)}/100</b>")
    frasi.append(f + ".")
    frasi.append(frase_storia(p, "sonno", "punteggio", punti, "alto", {
        "alto": ("Una delle tue notti migliori {periodo} (meglio di {quota} notti su 100).",
                 "One of your best nights {periodo} (better than {quota} out of 100 nights)."),
        "basso": ("Una delle tue notti peggiori {periodo}.", "One of your worst nights {periodo}.")}))
    if fabb:
        frasi.append(tr(f"Garmin ne consigliava {ore_min(fabb)}: " + ("obiettivo raggiunto." if tot >= fabb else f"mancano {durata(fabb - tot)}."),
                        f"Garmin recommended {ore_min(fabb)}: " + ("target reached." if tot >= fabb else f"{durata(fabb - tot)} short.")))
    m7 = _media7(p, "sonno", "totale_min")
    if m7 is not None and abs(tot - m7) >= 15:
        frasi.append(tr(f"{piu_meno(tot - m7, durata)} rispetto alla tua media della settimana ({ore_min(m7)}).",
                        f"{piu_meno(tot - m7, durata)} compared with your weekly average ({ore_min(m7)})."))
    prof, rem = _valore(p, "sonno", "profondo_min"), _valore(p, "sonno", "rem_min")
    giud = lambda v, lo, hi: tr("nella norma", "normal") if lo <= v <= hi else (tr("basso", "low") if v < lo else tr("alto", "high"))
    if prof and rem:
        pp, pr = 100 * prof / tot, 100 * rem / tot
        frasi.append(tr(f"Profondo {num(pp)}% ({giud(pp, 16, 33)}), REM {num(pr)}% ({giud(pr, 21, 31)}).",
                        f"Deep {num(pp)}% ({giud(pp, 16, 33)}), REM {num(pr)}% ({giud(pr, 21, 31)})."))
    elif prof:      # orologio che non misura il REM
        pp = 100 * prof / tot
        frasi.append(tr(f"Sonno profondo {num(pp)}% ({giud(pp, 16, 33)}).", f"Deep sleep {num(pp)}% ({giud(pp, 16, 33)})."))
    return pulisci(frasi)


# ======================================================================
# HRV
# ======================================================================
def _notti_di_fila_sotto(v, bassa):
    """Quante notti di fila (contando dall'ultima) l'HRV è stata sotto la fascia normale."""
    sotto = (v < bassa).reindex(v.index)
    conta = 0
    for x in reversed(list(sotto[v.notna()])):
        if x:
            conta += 1
        else:
            break
    return conta


def hrv(p):
    v = serie(p, "hrv", "media_notte_ms")
    n = int(v.notna().sum())
    if n == 0:
        return [tr("Nessuna HRV registrata in questo periodo.", "No HRV recorded in this period.")]
    bassa, alta = serie(p, "hrv", "baseline_bassa_ms"), serie(p, "hrv", "baseline_alta_ms")
    m = media(v)
    sotto = int((v < bassa).sum())
    di_fila = _notti_di_fila_sotto(v, bassa)
    quota = sotto / n

    if di_fila >= 3:
        frasi = [giudizio("male", tr(f"Le ultime {di_fila} notti sono sotto il tuo normale: il corpo sta recuperando poco.",
                                     f"The last {di_fila} nights are below your normal: your body is recovering poorly."))]
    elif quota > 0.3:
        frasi = [giudizio("medio", tr("Recupero altalenante: diverse notti sotto il tuo normale.",
                                      "Uneven recovery: several nights below your normal."))]
    else:
        frasi = [giudizio("bene", tr("Recupero nella norma.", "Recovery is normal."))]

    ultima_b, ultima_a = bassa.dropna(), alta.dropna()
    fascia = f" ({tr('normale per te', 'normal for you')}: {num(ultima_b.iloc[-1])}–{num(ultima_a.iloc[-1])} ms)" if len(ultima_b) else ""
    frasi.append(tr(f"HRV media <b>{num(m)} ms</b>{fascia}; {sotto} notti su {n} sotto la fascia.",
                    f"Average HRV <b>{num(m)} ms</b>{fascia}; {sotto} of {n} nights below the range."))
    frasi.append(variazione(p, m, media(serie(p, "hrv", "media_notte_ms", True)), lambda x: f"{num(x)} ms", soglia=1.5))

    # Osservazione: dopo gli allenamenti duri l'HRV scende?
    c = p.dati.get("carichi")
    if c is not None and not c.empty and n >= 10:
        carico_ieri = c["carico"].shift(1).reindex(v.index)
        soglia = carico_ieri[carico_ieri > 0].quantile(0.75) if (carico_ieri > 0).sum() >= 4 else None
        if soglia:
            dopo_duro = v[carico_ieri >= soglia].dropna()
            dopo_riposo = v[carico_ieri == 0].dropna()
            if len(dopo_duro) >= 3 and len(dopo_riposo) >= 3 and dopo_riposo.mean() - dopo_duro.mean() >= 3:
                frasi.append(tr(f"Dopo gli allenamenti più duri la tua HRV scende ({num(dopo_duro.mean())} ms contro "
                                f"{num(dopo_riposo.mean())} dopo un giorno di riposo).",
                                f"After your hardest workouts your HRV drops ({num(dopo_duro.mean())} ms vs "
                                f"{num(dopo_riposo.mean())} after a rest day)."))
    if di_fila >= 3 or quota > 0.4:
        frasi.append(tr("Consiglio: qualche giorno più leggero e qualche ora di sonno in più aiutano l'HRV a risalire.",
                        "Tip: a few lighter days and some extra sleep help HRV recover."))
    frasi.append(esclusi(p, "notti"))
    return pulisci(frasi)


def hrv_giorno(p, intraday):
    h = (intraday or {}).get("hrv") or {}
    riepilogo = h.get("hrvSummary") or {}
    valore = riepilogo.get("lastNightAvg")
    if not valore:
        return [tr("Nessuna HRV per questa notte.", "No HRV for this night.")]
    base = riepilogo.get("baseline") or {}
    lo, hi = base.get("balancedLow"), base.get("balancedUpper")
    if lo and valore < lo:
        frasi = [giudizio("male", tr("Sotto il tuo normale: oggi il corpo è meno recuperato.",
                                     "Below your normal: your body is less recovered today."))]
    elif hi and valore > hi:
        frasi = [giudizio("bene", tr("Sopra il tuo normale: molto ben recuperato.", "Above your normal: very well recovered."))]
    else:
        frasi = [giudizio("bene", tr("Nel tuo normale: recupero regolare.", "Within your normal: regular recovery."))]
    frasi.append(tr(f"HRV della notte <b>{valore} ms</b>" + (f" (normale per te {lo}–{hi} ms)" if lo else "") + ".",
                    f"Overnight HRV <b>{valore} ms</b>" + (f" (normal for you {lo}-{hi} ms)" if lo else "") + "."))
    frasi.append(frase_storia(p, "hrv", "media_notte_ms", valore, "alto", {
        "alto": ("Tra le HRV più alte {periodo}: il recupero è ottimo.", "Among your highest HRV values {periodo}: excellent recovery."),
        "basso": ("Tra le HRV più basse {periodo}.", "Among your lowest HRV values {periodo}.")}))
    m7 = _media7(p, "hrv", "media_notte_ms")
    if m7 is not None and abs(valore - m7) >= 3:
        frasi.append(tr(f"{piu_meno(valore - m7, lambda x: num(x) + ' ms')} rispetto alla media della settimana.",
                        f"{piu_meno(valore - m7, lambda x: num(x) + ' ms')} compared with your weekly average."))
    if lo and valore < lo:
        frasi.append(tr("Consiglio: oggi meglio un allenamento leggero.", "Tip: better keep training light today."))
    return pulisci(frasi)


# ======================================================================
# BATTITO
# ======================================================================
def battito(p):
    v = serie(p, "giornaliero", "battito_riposo")
    n = int(v.notna().sum())
    if n == 0:
        return [tr("Nessun battito a riposo registrato in questo periodo.", "No resting heart rate recorded in this period.")]
    m = media(v)
    tutto = pd.to_numeric(p.dati["giornaliero"]["battito_riposo"], errors="coerce")
    base = tutto.rolling(30, min_periods=7).mean().shift(1).reindex(v.index)
    alti = v[v >= base + 5].dropna()
    valori = v.dropna()
    meta = len(valori) // 2
    sale = len(valori) >= 8 and valori.iloc[meta:].mean() - valori.iloc[:meta].mean() >= 2

    if len(alti) >= 2 or sale:
        frasi = [giudizio("medio", tr("Battito a riposo un po' sopra il solito in alcuni giorni.",
                                      "Resting heart rate a bit above usual on some days."))]
    else:
        frasi = [giudizio("bene", tr("Battito a riposo stabile: il cuore è riposato.", "Stable resting heart rate: your heart is rested."))]
    frasi.append(tr(f"Media <b>{num(m)} bpm</b>, da {num(valori.min())} a {num(valori.max())}.",
                    f"Average <b>{num(m)} bpm</b>, from {num(valori.min())} to {num(valori.max())}."))
    frasi.append(variazione(p, m, media(serie(p, "giornaliero", "battito_riposo", True)), lambda x: f"{num(x)} bpm",
                            soglia=0.6, meglio="basso"))
    if len(alti):
        elenco = ", ".join(data_breve(d) for d in alti.index[:5]) + ("…" if len(alti) > 5 else "")
        frasi.append(tr(f"Giorni con il battito alto (5+ sopra il tuo solito): {elenco}. Di solito dipende da stanchezza, "
                        "notte corta, alcol o un malanno in arrivo.",
                        f"Days with a high heart rate (5+ above usual): {elenco}. Usually due to fatigue, a short night, "
                        "alcohol or an illness coming."))
    if sale:
        frasi.append(tr("Nella seconda metà del periodo è salito: se ti senti stanco, concediti più riposo.",
                        "It went up in the second half of the period: if you feel tired, allow more rest."))
    frasi.append(esclusi(p, "giorni"))
    return pulisci(frasi)


def battito_giorno(p, intraday):
    fc = (intraday or {}).get("battito") or {}
    riposo = fc.get("restingHeartRate") or _valore(p, "giornaliero", "battito_riposo")
    if not riposo:
        return [tr("Nessun dato di battito per questo giorno.", "No heart rate data for this day.")]
    m7 = _media7(p, "giornaliero", "battito_riposo")
    if m7 is not None and riposo >= m7 + 5:
        frasi = [giudizio("male", tr("Battito a riposo alto rispetto al solito.", "Resting heart rate high compared with usual."))]
    else:
        frasi = [giudizio("bene", tr("Battito a riposo normale.", "Normal resting heart rate."))]
    frasi.append(tr(f"A riposo <b>{riposo} bpm</b>" + (f" (tua media settimanale {num(m7)})" if m7 else "") + ".",
                    f"Resting <b>{riposo} bpm</b>" + (f" (your weekly average {num(m7)})" if m7 else "") + "."))
    frasi.append(frase_storia(p, "giornaliero", "battito_riposo", riposo, "basso", {
        "alto": ("Tra i battiti a riposo più bassi {periodo}: cuore molto riposato.",
                 "Among your lowest resting heart rates {periodo}: very rested heart."),
        "basso": ("Tra i battiti a riposo più alti {periodo}.", "Among your highest resting heart rates {periodo}.")}))
    punti = [x for x in (fc.get("heartRateValues") or []) if x[1] is not None]
    if punti:
        massimo = max(punti, key=lambda x: x[1])
        try:
            scarto = pd.Timestamp(fc["startTimestampLocal"]) - pd.Timestamp(fc["startTimestampGMT"])
            quando = (pd.to_datetime(massimo[0], unit="ms") + scarto).strftime("%H:%M")
            frasi.append(tr(f"Massimo della giornata {massimo[1]} bpm alle {quando}.",
                            f"Highest of the day {massimo[1]} bpm at {quando}."))
        except (KeyError, ValueError, TypeError):
            pass
    if m7 is not None and riposo >= m7 + 5:
        frasi.append(tr("Spesso succede dopo una notte corta, alcol o all'inizio di un malanno: oggi vai piano.",
                        "This often happens after a short night, alcohol or at the start of an illness: take it easy today."))
    frasi.append(_nota_giornata(p))
    return pulisci(frasi)


# ======================================================================
# BODY BATTERY E STRESS
# ======================================================================
def body_battery_stress(p):
    bb = serie(p, "giornaliero", "bb_max")
    n = int(bb.notna().sum())
    if n == 0:
        return [tr("Nessun dato di Body Battery in questo periodo.", "No Body Battery data in this period.")]
    m = media(bb)
    st = media(serie(p, "giornaliero", "stress_medio"))
    bene = int((bb >= 75).sum())
    if m >= 75 and (st is None or st <= 35):
        frasi = [giudizio("bene", tr("Ti ricarichi bene e lo stress è basso.", "You recharge well and stress is low."))]
    elif m < 60 or (st is not None and st > 45):
        frasi = [giudizio("male", tr("Energia bassa: ti ricarichi poco o le giornate sono pesanti.",
                                     "Low energy: you recharge little or your days are heavy."))]
    else:
        frasi = [giudizio("medio", tr("Energia discreta.", "Fair energy."))]
    frasi.append(tr(f"Body Battery massima <b>{num(m)}</b> in media; ben carico (sopra 75) {bene} giorni su {n}.",
                    f"Average Body Battery high <b>{num(m)}</b>; well charged (above 75) on {bene} of {n} days."))
    if st is not None:
        frasi.append(tr(f"Stress medio <b>{num(st)}</b> su 100 ({'basso' if st <= 35 else 'medio' if st <= 50 else 'alto'}).",
                        f"Average stress <b>{num(st)}</b> out of 100 ({'low' if st <= 35 else 'medium' if st <= 50 else 'high'})."))
    frasi.append(variazione(p, m, media(serie(p, "giornaliero", "bb_max", True)), num, soglia=2))

    # Osservazione: le notti lunghe ricaricano di più?
    sonno_tot = serie(p, "sonno", "totale_min")
    if (sonno_tot.notna() & bb.notna()).sum() >= 10:
        lunghe = bb[sonno_tot >= 420].dropna()
        corte = bb[sonno_tot < 390].dropna()
        if len(lunghe) >= 3 and len(corte) >= 3 and lunghe.mean() - corte.mean() >= 5:
            frasi.append(tr(f"Dopo le notti da 7 ore o più arrivi a {num(lunghe.mean())}, dopo quelle corte solo a {num(corte.mean())}.",
                            f"After nights of 7 hours or more you reach {num(lunghe.mean())}, after short ones only {num(corte.mean())}."))
    # Osservazione: giorno della settimana più stressante
    stress = serie(p, "giornaliero", "stress_medio")
    if p.giorni >= 28 and stress.notna().sum() >= 20:
        per_giorno = stress.groupby(stress.index.dayofweek).mean()
        if per_giorno.max() - per_giorno.mean() >= 4:
            frasi.append(tr(f"Il giorno più stressante di solito: {nome_giorno(int(per_giorno.idxmax()))}.",
                            f"Your most stressful day is usually {nome_giorno(int(per_giorno.idxmax()))}."))
    frasi.append(esclusi(p, "giorni"))
    return pulisci(frasi)


def body_battery_stress_giorno(p, intraday):
    bb_max, bb_min = _valore(p, "giornaliero", "bb_max"), _valore(p, "giornaliero", "bb_min")
    stress = _valore(p, "giornaliero", "stress_medio")
    if bb_max is None:
        return [tr("Nessun dato di Body Battery per questo giorno.", "No Body Battery data for this day.")]
    if bb_max >= 75:
        frasi = [giudizio("bene", tr("Ti sei ricaricato bene.", "You recharged well."))]
    elif bb_max < 50:
        frasi = [giudizio("male", tr("Ricarica scarsa: la notte non è bastata.", "Poor recharge: the night wasn't enough."))]
    else:
        frasi = [giudizio("medio", tr("Ricarica discreta.", "Fair recharge."))]
    frasi.append(tr(f"Body Battery da <b>{num(bb_max)}</b> a {num(bb_min)}.", f"Body Battery from <b>{num(bb_max)}</b> to {num(bb_min)}."))
    frasi.append(frase_storia(p, "giornaliero", "bb_max", bb_max, "alto", {
        "alto": ("Una delle ricariche migliori {periodo}.", "One of your best recharges {periodo}."),
        "basso": ("Una delle ricariche più scarse {periodo}.", "One of your weakest recharges {periodo}.")}))
    eventi = ((intraday or {}).get("body_battery") or {}).get("bodyBatteryActivityEvent") or []
    if eventi:
        nomi = {"SLEEP": ("sonno", "sleep"), "ACTIVITY": ("attività", "activity"), "NAP": ("sonnellino", "nap"),
                "RECOVERY": ("riposo", "rest"), "STRESS": ("stress", "stress")}
        parti = [f"{tr(*nomi.get(e.get('eventType'), (str(e.get('eventType', '?')).lower(),) * 2))} "
                 f"{'+' if (e.get('bodyBatteryImpact') or 0) >= 0 else '−'}{abs(e.get('bodyBatteryImpact') or 0)}" for e in eventi]
        frasi.append(tr("Cosa l'ha cambiata: ", "What changed it: ") + ", ".join(parti) + ".")
    if stress is not None:
        frasi.append(tr(f"Stress medio <b>{num(stress)}</b> ({'basso' if stress <= 35 else 'medio' if stress <= 50 else 'alto'}).",
                        f"Average stress <b>{num(stress)}</b> ({'low' if stress <= 35 else 'medium' if stress <= 50 else 'high'})."))
    frasi.append(_nota_giornata(p))
    return pulisci(frasi)


# ======================================================================
# CARICO DI ALLENAMENTO
# ======================================================================
SPIEGAZIONE_ZONA = {
    "In calo": ("ti alleni meno del solito: va bene per recuperare, ma se dura a lungo la forma cala.",
                "you're training less than usual: fine to recover, but if it lasts your fitness drops."),
    "Produttivo": ("stai costruendo forma senza esagerare.", "you're building fitness without overdoing it."),
    "Attenzione": ("stai aumentando in fretta.", "you're ramping up quickly."),
    "Sovraccarico": ("aumento troppo brusco, rischio di infortuni più alto.", "too sudden an increase, higher injury risk."),
}
LIVELLO_ZONA = {"In calo": "medio", "Produttivo": "bene", "Attenzione": "medio", "Sovraccarico": "male"}
CONSIGLIO_ZONA = {
    "In calo": ("Consiglio: se stai bene, aggiungi gradualmente un allenamento a settimana.",
                "Tip: if you feel fine, gradually add one workout a week."),
    "Attenzione": ("Consiglio: nei prossimi giorni tieni gli allenamenti facili.", "Tip: keep workouts easy for the next few days."),
    "Sovraccarico": ("Consiglio: 2–3 giorni leggeri o di riposo prima di riprendere.", "Tip: 2-3 easy or rest days before resuming."),
}


def carico(p):
    c = p.dati["carichi"]
    if c.empty:
        return [tr("Nessun allenamento con carico registrato.", "No workouts with a training load recorded.")]
    periodo = c.reindex(pd.date_range(p.inizio, p.fine))
    oggi = c.loc[:p.fine].tail(1)
    zona = oggi["zona_acwr"].iloc[0] if len(oggi) else None
    if zona:
        frasi = [giudizio(LIVELLO_ZONA[zona], tr(f"Carico «{metrics.etichetta(zona)}»: ", f"'{metrics.etichetta(zona)}' load: ")
                          + tr(*SPIEGAZIONE_ZONA[zona]))]
    else:
        frasi = [tr("Servono almeno 28 giorni di dati per giudicare il carico.", "At least 28 days of data are needed to judge the load.")]
    tot = periodo["carico"].sum(min_count=1)
    allenamenti = int((periodo["carico"] > 0).sum())
    riposo = int((periodo["carico"] == 0).sum())
    if pd.notna(tot):
        frasi.append(tr(f"Carico totale <b>{num(tot)}</b> in {allenamenti} giorni di allenamento e {riposo} di riposo.",
                        f"Total load <b>{num(tot)}</b> over {allenamenti} training days and {riposo} rest days."))
        prima = c.reindex(pd.date_range(p.prec_inizio, p.prec_fine))["carico"].sum(min_count=1)
        if pd.notna(prima) and prima > 0:
            pct = 100 * (tot - prima) / prima
            if abs(pct) >= 10:
                frasi.append(tr(f"{'+' if pct > 0 else '−'}{num(abs(pct))}% {rispetto_prima(p)}.",
                                f"{'+' if pct > 0 else '−'}{num(abs(pct))}% {rispetto_prima(p)}."))
            else:
                frasi.append(tr(f"Simile {rispetto_prima(p)}.", f"Similar {rispetto_prima(p)}."))
    if zona:
        frasi.append(tr(f"Rapporto ultima settimana / ultimo mese (ACWR): {num(oggi['acwr'].iloc[0], 2)}.",
                        f"Last week / last month ratio (ACWR): {num(oggi['acwr'].iloc[0], 2)}."))
        if zona in CONSIGLIO_ZONA:
            frasi.append(tr(*CONSIGLIO_ZONA[zona]))
    return pulisci(frasi)


def carico_giorno(p):
    c = p.dati["carichi"]
    g = _giorno(p)
    if c.empty or g not in c.index:
        return [tr("Nessun dato di carico.", "No training load data.")]
    riga = c.loc[g]
    zona = riga["zona_acwr"] if pd.notna(riga["zona_acwr"]) else None
    frasi = [giudizio(LIVELLO_ZONA[zona], tr(f"Carico «{metrics.etichetta(zona)}»: ", f"'{metrics.etichetta(zona)}' load: ")
                      + tr(*SPIEGAZIONE_ZONA[zona])) if zona else
             tr("Servono almeno 28 giorni di dati per giudicare il carico.", "At least 28 days of data are needed to judge the load.")]
    frasi.append(tr(f"Oggi: carico <b>{num(riga['carico'])}</b>" + (" (riposo)." if riga["carico"] == 0 else "."),
                    f"Today: load <b>{num(riga['carico'])}</b>" + (" (rest)." if riga["carico"] == 0 else ".")))
    ultimi7 = c["carico"].reindex(pd.date_range(g - pd.Timedelta(days=6), g))
    frasi.append(tr(f"Negli ultimi 7 giorni: {int((ultimi7 > 0).sum())} allenamenti, carico {num(ultimi7.sum())}.",
                    f"Last 7 days: {int((ultimi7 > 0).sum())} workouts, load {num(ultimi7.sum())}."))
    if zona in CONSIGLIO_ZONA:
        frasi.append(tr(*CONSIGLIO_ZONA[zona]))
    return pulisci(frasi)


# ======================================================================
# VO2 MAX
# ======================================================================
def _frase_vo2(p, giorno_fine):
    forma = p.dati["forma"]
    frasi = []
    tendenza, variazione_4s = metrics.tendenza_vo2(forma, giorno_fine)
    if tendenza == "in salita":
        frasi.append(giudizio("bene", tr("La tua forma aerobica sta migliorando.", "Your aerobic fitness is improving.")))
    elif tendenza == "in discesa":
        frasi.append(giudizio("medio", tr("La tua forma aerobica sta calando un po'.", "Your aerobic fitness is dropping a little.")))
    elif tendenza == "stabile":
        frasi.append(giudizio("bene", tr("La tua forma aerobica è stabile.", "Your aerobic fitness is stable.")))
    return frasi, tendenza


def vo2max(p):
    forma = p.dati["forma"]
    v = forma["vo2max"].loc[p.inizio:p.fine].dropna() if not forma.empty else pd.Series(dtype=float)
    frasi, tendenza = _frase_vo2(p, p.fine)
    if v.empty:
        return frasi or [tr("Nessun VO2 max in questo periodo (serve correre con l'orologio).",
                            "No VO2 max in this period (you need to run with the watch).")]
    if not frasi:
        frasi.append(giudizio("info", tr("Forma aerobica.", "Aerobic fitness.")))
    frasi.append(tr(f"VO2 max <b>{num(v.iloc[-1], 1)}</b>" + (f" (era {num(v.iloc[0], 1)} il {data_breve(v.index[0])})" if len(v) >= 2 else "") + ".",
                    f"VO2 max <b>{num(v.iloc[-1], 1)}</b>" + (f" (was {num(v.iloc[0], 1)} on {data_breve(v.index[0])})" if len(v) >= 2 else "") + "."))
    eta = forma[["eta_fitness", "eta_reale"]].loc[:p.fine].dropna()
    if len(eta):
        e, r = eta["eta_fitness"].iloc[-1], eta["eta_reale"].iloc[-1]
        frasi.append(tr(f"Età fitness {num(e, 1)} anni (età reale {num(r)}).", f"Fitness age {num(e, 1)} years (real age {num(r)})."))
    # Consiglio legato a come ti alleni: poche sedute intense = VO2 fermo
    a = p.dati["attivita"]
    corse = a[(a["data"] >= p.fine - pd.Timedelta(days=27)) & (a["data"] <= p.fine) & a["tipo"].str.contains("running", na=False)]
    zone = [corse[f"zona{z}_s"].sum() for z in range(1, 6)]
    if tendenza in ("stabile", "in discesa") and sum(zone) > 0 and (zone[3] + zone[4]) / sum(zone) < 0.05:
        frasi.append(tr("Consiglio: per far salire il VO2 max servono anche brevi tratti veloci (zona 4–5) una volta a settimana.",
                        "Tip: to raise VO2 max you also need short fast efforts (zone 4-5) once a week."))
    return pulisci(frasi)


def vo2max_giorno(p):
    forma = p.dati["forma"]
    v = forma["vo2max"].loc[:_giorno(p)].dropna() if not forma.empty else pd.Series(dtype=float)
    if v.empty:
        return [tr("Nessun VO2 max registrato.", "No VO2 max recorded.")]
    frasi, _ = _frase_vo2(p, _giorno(p))
    if not frasi:
        frasi.append(giudizio("info", tr("Forma aerobica.", "Aerobic fitness.")))
    frasi.append(tr(f"VO2 max <b>{num(v.iloc[-1], 1)}</b> (aggiornato il {data_breve(v.index[-1])}).",
                    f"VO2 max <b>{num(v.iloc[-1], 1)}</b> (updated on {data_breve(v.index[-1])})."))
    frasi.append(tr("Il grafico mostra gli ultimi 60 giorni.", "The chart shows the last 60 days."))
    return pulisci(frasi)


# ======================================================================
# PASSI
# ======================================================================
def passi(p):
    s = serie(p, "giornaliero", "passi")
    n = int(s.notna().sum())
    if n == 0:
        return [tr("Nessun dato di passi in questo periodo.", "No step data in this period.")]
    m = media(s)
    obiettivo = serie(p, "giornaliero", "obiettivo_passi")
    raggiunti = int((s >= obiettivo).sum())
    im = (serie(p, "giornaliero", "minuti_moderati") + 2 * serie(p, "giornaliero", "minuti_intensi")).dropna()
    settimanali = im.mean() * 7 if len(im) else None
    if m >= 8000 and (settimanali is None or settimanali >= 150):
        frasi = [giudizio("bene", tr("Ti muovi molto.", "You move a lot."))]
    elif m < 5000:
        frasi = [giudizio("male", tr("Ti muovi poco durante il giorno.", "You don't move much during the day."))]
    else:
        frasi = [giudizio("medio", tr("Movimento discreto.", "Fair amount of movement."))]
    frasi.append(tr(f"<b>{num(m)}</b> passi al giorno; obiettivo raggiunto {raggiunti} giorni su {n}.",
                    f"<b>{num(m)}</b> steps per day; goal reached on {raggiunti} of {n} days."))
    if settimanali is not None:
        frasi.append(tr(f"Minuti intensi: circa {num(settimanali)} a settimana (consigliati 150).",
                        f"Intensity minutes: about {num(settimanali)} per week (150 recommended)."))
    frasi.append(variazione(p, m, media(serie(p, "giornaliero", "passi", True)), num, soglia=300))
    if p.giorni >= 14 and n >= 10:
        per_giorno = s.groupby(s.index.dayofweek).mean()
        if per_giorno.max() - per_giorno.min() >= 2000:
            frasi.append(tr(f"Giorno più attivo: {nome_giorno(int(per_giorno.idxmax()))} ({num(per_giorno.max())} passi); "
                            f"meno attivo: {nome_giorno(int(per_giorno.idxmin()))} ({num(per_giorno.min())}).",
                            f"Most active day: {nome_giorno(int(per_giorno.idxmax()))} ({num(per_giorno.max())} steps); "
                            f"least active: {nome_giorno(int(per_giorno.idxmin()))} ({num(per_giorno.min())})."))
    if m < 7000:
        frasi.append(tr("Consiglio: una camminata di 20 minuti al giorno aggiunge circa 2.000 passi.",
                        "Tip: a 20-minute walk a day adds about 2,000 steps."))
    frasi.append(esclusi(p, "giorni"))
    return pulisci(frasi)


def passi_giorno(p):
    passi_g = _valore(p, "giornaliero", "passi")
    if passi_g is None:
        return [tr("Nessun dato di passi per questo giorno.", "No step data for this day.")]
    obiettivo = _valore(p, "giornaliero", "obiettivo_passi")
    if obiettivo and passi_g >= obiettivo:
        frasi = [giudizio("bene", tr("Obiettivo di passi raggiunto.", "Step goal reached."))]
    elif obiettivo and passi_g < obiettivo * 0.6:
        frasi = [giudizio("medio", tr("Giornata poco attiva.", "Not a very active day."))]
    else:
        frasi = [giudizio("medio", tr("Quasi all'obiettivo.", "Close to the goal."))]
    frasi.append(tr(f"<b>{num(passi_g)}</b> passi" + (f" su {num(obiettivo)}" if obiettivo else "") + ".",
                    f"<b>{num(passi_g)}</b> steps" + (f" out of {num(obiettivo)}" if obiettivo else "") + "."))
    if _giorno(p) != _oggi(p):      # il giorno in corso non è ancora finito: il confronto non sarebbe giusto
        frasi.append(frase_storia(p, "giornaliero", "passi", passi_g, "alto", {
            "alto": ("Uno dei tuoi giorni più attivi {periodo}.", "One of your most active days {periodo}."),
            "basso": ("Uno dei tuoi giorni meno attivi {periodo}.", "One of your least active days {periodo}.")}))
    m7 = _media7(p, "giornaliero", "passi")
    if m7 is not None and abs(passi_g - m7) >= 1000:
        frasi.append(tr(f"{piu_meno(passi_g - m7, num)} rispetto alla tua media della settimana.",
                        f"{piu_meno(passi_g - m7, num)} compared with your weekly average."))
    mod, vig = _valore(p, "giornaliero", "minuti_moderati") or 0, _valore(p, "giornaliero", "minuti_intensi") or 0
    if mod or vig:
        frasi.append(tr(f"Minuti intensi: {num(mod + 2 * vig)} (i vigorosi contano doppio).",
                        f"Intensity minutes: {num(mod + 2 * vig)} (vigorous ones count double)."))
    frasi.append(_nota_giornata(p))
    return pulisci(frasi)


# ======================================================================
# ATTIVITÀ
# ======================================================================
def _passo(c):
    """Passo medio di un gruppo di attività, in /km o /mi secondo le impostazioni Garmin dell'utente."""
    return passo_testo(c["durata_s"].sum() / (c["distanza_m"].sum() / 1000))


# Gruppi di sport, per riassumere anche chi va in bici, nuota o cammina (non solo chi corre)
def _gruppo(df, parole):
    return df[df["tipo"].str.contains(parole, na=False) & (df["distanza_m"].fillna(0) > 0)]


def _altri_sport(valide):
    """Una riga per bici, nuoto e camminata/escursioni, se nel periodo ce ne sono."""
    frasi = []
    bici = _gruppo(valide, "cycling|ride|biking")
    if len(bici):
        velocita = bici["distanza_m"].sum() / bici["durata_s"].sum() * 3.6     # km/h
        velocita_txt = f"{num(velocita / 1.609344, 1)} mph" if distanza(1).endswith("mi") else f"{num(velocita, 1)} km/h"
        frasi.append(tr(f"Bici: <b>{distanza(bici['distanza_m'].sum())}</b> in {len(bici)} uscite, velocità media {velocita_txt}.",
                        f"Cycling: <b>{distanza(bici['distanza_m'].sum())}</b> in {len(bici)} rides, average speed {velocita_txt}."))
    nuoto = _gruppo(valide, "swimming")
    if len(nuoto):
        passo_100 = nuoto["durata_s"].sum() / (nuoto["distanza_m"].sum() / 100)
        frasi.append(tr(f"Nuoto: <b>{num(nuoto['distanza_m'].sum())} m</b> in {len(nuoto)} sessioni, "
                        f"in media {int(passo_100 // 60)}:{int(passo_100 % 60):02d} ogni 100 m.",
                        f"Swimming: <b>{num(nuoto['distanza_m'].sum())} m</b> in {len(nuoto)} sessions, "
                        f"on average {int(passo_100 // 60)}:{int(passo_100 % 60):02d} per 100 m."))
    cammino = _gruppo(valide, "walking|hiking")
    if len(cammino):
        frasi.append(tr(f"Camminate ed escursioni: <b>{distanza(cammino['distanza_m'].sum())}</b> in {len(cammino)} uscite.",
                        f"Walks and hikes: <b>{distanza(cammino['distanza_m'].sum())}</b> in {len(cammino)} outings."))
    forza = valide[valide["tipo"].str.contains("strength|training|yoga|pilates|hiit", na=False)
                   & ~valide["tipo"].str.contains("running|cycling", na=False)]
    if len(forza):
        frasi.append(tr(f"Palestra, yoga e simili: {len(forza)} sessioni, {num(forza['durata_s'].sum() / 3600, 1)} ore.",
                        f"Gym, yoga and similar: {len(forza)} sessions, {num(forza['durata_s'].sum() / 3600, 1)} hours."))
    return frasi


def attivita(p):
    a = p.dati["attivita"]
    tutte = a[(a["data"] >= p.inizio) & (a["data"] <= p.fine)]
    valide = tutte[tutte["plausibile"] == 1]
    if valide.empty:
        return [tr("Nessuna attività in questo periodo.", "No activities in this period.")]
    settimane = max(1, p.giorni / 7)
    a_settimana = len(valide) / settimane
    if p.giorni >= 7:
        if a_settimana >= 3:
            frasi = [giudizio("bene", tr(f"Ti alleni con costanza (circa {num(a_settimana)} volte a settimana).",
                                         f"You train consistently (about {num(a_settimana)} times a week)."))]
        elif a_settimana >= 1.5:
            frasi = [giudizio("medio", tr(f"Ti alleni circa {num(a_settimana)} volte a settimana.",
                                          f"You train about {num(a_settimana)} times a week."))]
        else:
            frasi = [giudizio("male", tr("Pochi allenamenti in questo periodo.", "Few workouts in this period."))]
    else:
        frasi = [giudizio("info", tr("Allenamenti del periodo.", "Workouts in this period."))]
    per_tipo = valide["tipo"].map(lambda t: traduci(TIPI_ATTIVITA, t).lower()).value_counts()
    frasi.append(tr(f"<b>{len(valide)}</b> attività, {num(valide['durata_s'].sum() / 3600, 1)} ore: ",
                    f"<b>{len(valide)}</b> activities, {num(valide['durata_s'].sum() / 3600, 1)} hours: ")
                 + ", ".join(f"{t} {n}" for t, n in per_tipo.items()) + ".")
    corse = valide[valide["tipo"].str.contains("running", na=False) & (valide["distanza_m"] > 0)]
    if len(corse):
        frasi.append(tr(f"Corsa: <b>{distanza(corse['distanza_m'].sum())}</b> in {len(corse)} uscite, passo medio {_passo(corse)}, "
                        f"la più lunga {distanza(corse['distanza_m'].max())}.",
                        f"Running: <b>{distanza(corse['distanza_m'].sum())}</b> in {len(corse)} runs, average pace {_passo(corse)}, "
                        f"longest {distanza(corse['distanza_m'].max())}."))
        prima = a[(a["data"] >= p.prec_inizio) & (a["data"] <= p.prec_fine) & (a["plausibile"] == 1)
                  & a["tipo"].str.contains("running", na=False) & (a["distanza_m"] > 0)]
        if len(prima) and len(corse) >= 2:
            fc_ora, fc_prima = corse["battito_medio"].mean(), prima["battito_medio"].mean()
            r_ora = corse["durata_s"].sum() / (corse["distanza_m"].sum() / 1000)
            r_prima = prima["durata_s"].sum() / (prima["distanza_m"].sum() / 1000)
            if r_ora < r_prima - 5 and fc_ora <= fc_prima + 1:
                frasi.append(tr("Corri più veloce con lo stesso battito di prima: segno che stai migliorando.",
                                "You run faster at the same heart rate as before: a sign you're improving."))
        zone = [corse[f"zona{z}_s"].sum() for z in range(1, 6)]
        if sum(zone) > 0:
            facili = 100 * (zone[0] + zone[1]) / sum(zone)
            if facili < 60:
                frasi.append(tr(f"Solo il {num(facili)}% della corsa è a ritmo facile (zona 1–2). "
                                "Consiglio: rallenta le uscite tranquille, di solito si consiglia circa l'80%.",
                                f"Only {num(facili)}% of your running is easy (zone 1-2). "
                                "Tip: slow down your easy runs, about 80% is usually recommended."))
    frasi += _altri_sport(valide)
    escluse = tutte[tutte["plausibile"] == 0]
    if len(escluse):
        frasi.append(tr(f"<span class='nota-piccola'>{len(escluse)} attività con dati impossibili non contate.</span>",
                        f"<span class='nota-piccola'>{len(escluse)} activities with impossible data not counted.</span>"))
    return pulisci(frasi)


def attivita_giorno(p):
    a = p.dati["attivita"]
    del_giorno = a[a["data"] == _giorno(p)]
    if del_giorno.empty:
        return [giudizio("info", tr("Giorno senza allenamenti.", "No workouts on this day.")),
                tr("Anche il riposo fa parte dell'allenamento.", "Rest is part of training too.")]
    frasi = [giudizio("info", tr(f"{len(del_giorno)} attività in questo giorno.", f"{len(del_giorno)} activities on this day."))]
    for _, x in del_giorno.sort_values("inizio").iterrows():
        f = f"<b>{traduci(TIPI_ATTIVITA, x['tipo'])}</b>: {ore_min(x['durata_s'] / 60)}"
        if pd.notna(x["distanza_m"]) and x["distanza_m"] > 0:
            f += f", {num(x['distanza_m'])} m" if "swimming" in str(x["tipo"]) else f", {distanza(x['distanza_m'])}"
        if pd.notna(x["battito_medio"]):
            f += tr(f", battito medio {num(x['battito_medio'])}", f", average heart rate {num(x['battito_medio'])}")
        if pd.notna(x["recupero_min"]):
            f += tr(f", recupero stimato {num(x['recupero_min'] / 60)} ore", f", estimated recovery {num(x['recupero_min'] / 60)} hours")
        frasi.append(f + ".")
    return frasi


# ======================================================================
# Aiuti per la vista "1 giorno" (il giorno è p.fine)
# ======================================================================
def _giorno(p):
    return p.fine


def _valore(p, tabella, colonna):
    df = (p.grezzi or p.dati)[tabella]
    g = _giorno(p)
    if df.empty or colonna not in df.columns or g not in df.index:
        return None
    v = df.loc[g, colonna]
    return None if pd.isna(v) else v


def _media7(p, tabella, colonna):
    df = p.dati[tabella]
    g = _giorno(p)
    if df.empty or colonna not in df.columns:
        return None
    return media(df[colonna].reindex(pd.date_range(g - pd.Timedelta(days=7), g - pd.Timedelta(days=1))))


def _posizione(p, tabella, colonna, valore, meglio="alto"):
    """Dove si colloca il valore del giorno rispetto alla tua storia (ultimi 3 mesi, o meno se i dati sono meno).
    Restituisce ('alto' o 'basso', percentuale di giorni battuti, giorni considerati) solo se il valore è
    tra i migliori (>= 85%) o i peggiori (<= 15%); altrimenti None."""
    if valore is None:
        return None
    df = p.dati[tabella]
    g = _giorno(p)
    if df.empty or colonna not in df.columns:
        return None
    storia = pd.to_numeric(df[colonna], errors="coerce").loc[g - pd.Timedelta(days=90):g - pd.Timedelta(days=1)].dropna()
    if len(storia) < 20:
        return None
    giorni = (g - storia.index.min()).days
    battuti = (storia < valore).mean() if meglio == "alto" else (storia > valore).mean()
    if battuti >= 0.85:
        return "alto", battuti, giorni
    if battuti <= 0.15:
        return "basso", battuti, giorni
    return None


def _periodo_storia(giorni):
    return tr("degli ultimi 3 mesi", "of the last 3 months") if giorni >= 80 else tr(f"degli ultimi {giorni} giorni", f"of the last {giorni} days")


def frase_storia(p, tabella, colonna, valore, meglio, testi):
    """testi = {'alto': (it, en), 'basso': (it, en)} con {periodo} e {quota} da riempire."""
    pos = _posizione(p, tabella, colonna, valore, meglio)
    if not pos:
        return None
    lato, battuti, giorni = pos
    it, en = testi[lato]
    quota = num(100 * (battuti if lato == "alto" else 1 - battuti))
    lingua_periodo = _periodo_storia(giorni)
    return tr(it.format(periodo=lingua_periodo, quota=quota), en.format(periodo=lingua_periodo, quota=quota))


def _nota_giornata(p):
    """Avviso se la giornata è in corso o se l'orologio è stato tolto a lungo."""
    g = _giorno(p)
    if g == _oggi(p):
        return tr("<span class='nota-piccola'>Giornata in corso: i numeri cresceranno.</span>",
                  "<span class='nota-piccola'>Day in progress: numbers will keep changing.</span>")
    ore, totali = _valore(p, "giornaliero", "ore_indossato"), _valore(p, "giornaliero", "ore_giornata")
    if ore is not None and totali and totali - ore > metrics.MAX_ORE_SENZA_OROLOGIO:
        return tr(f"<span class='nota-piccola'>Orologio tolto per circa {num(totali - ore)} ore: dati parziali.</span>",
                  f"<span class='nota-piccola'>Watch off for about {num(totali - ore)} hours: partial data.</span>")
    return None
