"""
Metriche "ricostruite": calcoli MIEI, non i numeri ufficiali Garmin.

  - carico acuto, carico cronico e rapporto acuto/cronico (ACWR)
  - stato di forma (la mia versione del Training Status)

Tutti i parametri sono qui sotto: puoi cambiarli e la dashboard li userà subito,
anche per tutto lo storico (le metriche non sono salvate nel database, si calcolano ogni volta).
"""

import numpy as np
import pandas as pd

from lingua import tr

# ======================================================================
# PARAMETRI (modificabili)
# ======================================================================
GIORNI_ACUTO = 7          # finestra del carico acuto
GIORNI_CRONICO = 28       # finestra del carico cronico (servono almeno questi giorni di storico)

# Zone del rapporto acuto/cronico: (limite superiore, nome, colore)
ZONE_ACWR = [
    (0.8, "In calo", "#5794F2"),          # blu
    (1.3, "Produttivo", "#73BF69"),       # verde
    (1.5, "Attenzione", "#FADE2A"),       # giallo
    (float("inf"), "Sovraccarico", "#F2495C"),  # rosso
]

# Andamento del VO2 max: variazione sulle ultime 4 settimane oltre cui diciamo "in salita"/"in discesa"
GIORNI_TENDENZA_VO2 = 28
SOGLIA_TENDENZA_VO2 = 0.5

# Stato di forma: (zona ACWR, andamento VO2) -> stato
STATO_FORMA = {
    ("In calo", "in salita"): "Mantenimento",   ("In calo", "stabile"): "Recupero",
    ("In calo", "in discesa"): "Fuori allenamento",
    ("Produttivo", "in salita"): "In miglioramento", ("Produttivo", "stabile"): "Mantenimento",
    ("Produttivo", "in discesa"): "Non produttivo",
    ("Attenzione", "in salita"): "Al limite",   ("Attenzione", "stabile"): "Al limite",
    ("Attenzione", "in discesa"): "Affaticato",
    ("Sovraccarico", "in salita"): "Sovraccarico", ("Sovraccarico", "stabile"): "Sovraccarico",
    ("Sovraccarico", "in discesa"): "Affaticato",
}
# Colore di ogni stato nella dashboard
COLORE_STATO = {
    "In miglioramento": "#73BF69", "Mantenimento": "#73BF69", "Recupero": "#5794F2",
    "Fuori allenamento": "#FF9830", "Non produttivo": "#FF9830", "Al limite": "#FADE2A",
    "Affaticato": "#F2495C", "Sovraccarico": "#F2495C",
}

# Traduzione in inglese dei nomi usati qui (zone, stati, tendenze)
INGLESE = {
    "In calo": "Detraining", "Produttivo": "Productive", "Attenzione": "Caution", "Sovraccarico": "Overload",
    "In miglioramento": "Improving", "Mantenimento": "Maintaining", "Recupero": "Recovery",
    "Fuori allenamento": "Losing fitness", "Non produttivo": "Unproductive", "Al limite": "At the limit",
    "Affaticato": "Strained", "in salita": "rising", "stabile": "stable", "in discesa": "falling",
}


def etichetta(nome):
    """Nome di zona/stato/tendenza nella lingua attuale."""
    if nome is None or nome != nome:
        return nome
    return tr(nome, INGLESE.get(nome, nome))


# Orologio non indossato (vedi giorni_validi e notti_valide più sotto)
MAX_ORE_SENZA_OROLOGIO = 5        # un giorno con più ore senza misura non entra nelle medie
SONNO_CREDIBILE_MIN = 300         # un sonno di almeno 5 ore è valido anche se di giorno l'orologio era tolto
ORE_GIORNATA_COMPLETA = 23.5      # il giorno in corso (non ancora finito) non entra nelle medie


# ======================================================================
# OROLOGIO NON INDOSSATO
# ======================================================================
def giorni_validi(giornaliero):
    """True per i giorni completi in cui l'orologio è stato tolto per al massimo
    MAX_ORE_SENZA_OROLOGIO ore. Le ore 'senza misura' sono quelle in cui Garmin non ha
    potuto misurare lo stress: orologio tolto (più qualche momento di movimento, 1-3 ore
    in una giornata normale)."""
    if giornaliero.empty or "ore_indossato" not in giornaliero.columns:
        return pd.Series(dtype=bool)
    senza = giornaliero["ore_giornata"] - giornaliero["ore_indossato"]
    # Alcuni orologi non misurano lo stress: allora non possiamo sapere quanto è stato indossato
    # e teniamo il giorno (meglio un dato in più che una dashboard vuota)
    indossato = (senza <= MAX_ORE_SENZA_OROLOGIO) | senza.isna()
    completo = giornaliero["ore_giornata"].fillna(24) >= ORE_GIORNATA_COMPLETA
    return indossato & completo


def notti_valide(sonno, giornaliero):
    """True per le notti affidabili: il giorno del risveglio ha l'orologio indossato
    quasi sempre, oppure il sonno è abbastanza lungo da essere credibile comunque."""
    if sonno.empty:
        return pd.Series(dtype=bool)
    senza = (giornaliero["ore_giornata"] - giornaliero["ore_indossato"]).reindex(sonno.index)
    indossato = (senza <= MAX_ORE_SENZA_OROLOGIO) | senza.isna()     # senza misura dello stress: teniamo la notte
    lungo = sonno["totale_min"] >= SONNO_CREDIBILE_MIN
    return (indossato | lungo).fillna(False)


def solo_dati_validi(dati):
    """Copia dei dati in cui i giorni e le notti non validi sono svuotati (NaN):
    così non entrano né nelle medie né nei grafici (dove diventano buchi).
    Aggiunge dati["esclusi_giorni"] e dati["esclusi_notti"]: le date escluse."""
    puliti = dict(dati)
    gio, sonno, hrv = dati["giornaliero"], dati["sonno"], dati["hrv"]
    gv = giorni_validi(gio)
    nv = notti_valide(sonno, gio)
    misure = [c for c in gio.columns if c not in ("ore_indossato", "ore_giornata", "obiettivo_passi")]
    g = gio.copy()
    g.loc[~gv.reindex(g.index, fill_value=False), misure] = None
    puliti["giornaliero"] = g
    s = sonno.copy()
    s.loc[~nv.reindex(s.index, fill_value=False), :] = None
    puliti["sonno"] = s
    h = hrv.copy()
    notti_ok = nv[nv].index
    h.loc[~h.index.isin(notti_ok), :] = None
    puliti["hrv"] = h
    puliti["esclusi_giorni"] = gv[~gv].index
    puliti["esclusi_notti"] = nv[~nv].index
    return puliti


# ======================================================================
# CARICO
# ======================================================================
def carico_giornaliero(attivita):
    """Somma del carico di allenamento di ogni giorno.
    - I giorni di riposo valgono 0 (hai davvero caricato zero, non è un dato mancante).
    - Prima della prima attività con un carico registrato non c'è nulla (NaN = buco)."""
    a = attivita[(attivita["plausibile"] == 1) & attivita["carico"].notna()]
    if a.empty:
        return pd.Series(dtype=float)
    per_giorno = a.groupby(a["data"].dt.normalize())["carico"].sum()
    tutti = pd.date_range(per_giorno.index.min(), pd.Timestamp.today().normalize(), freq="D")
    return per_giorno.reindex(tutti, fill_value=0.0)


def carichi(attivita):
    """DataFrame giornaliero con: carico, acuto, cronico, acwr, zona_acwr.
    Le medie mobili guardano sempre ai giorni PRECEDENTI, anche fuori dal periodo visualizzato:
    per questo si calcola tutto sullo storico intero e poi si ritaglia."""
    c = carico_giornaliero(attivita)
    df = pd.DataFrame({"carico": c})
    if df.empty:
        return pd.DataFrame(columns=["carico", "acuto", "cronico", "acwr", "zona_acwr"])
    df["acuto"] = c.rolling(GIORNI_ACUTO, min_periods=GIORNI_ACUTO).mean()
    df["cronico"] = c.rolling(GIORNI_CRONICO, min_periods=GIORNI_CRONICO).mean()  # NaN se mancano giorni
    df["acwr"] = (df["acuto"] / df["cronico"]).where(df["cronico"] > 0)
    df["zona_acwr"] = df["acwr"].map(zona_acwr)
    return df


def zona_acwr(valore):
    """Nome della zona per un valore di ACWR; None se non calcolabile ("Dati insufficienti")."""
    if valore is None or pd.isna(valore):
        return None
    for limite, nome, _ in ZONE_ACWR:
        if valore < limite:
            return nome
    return ZONE_ACWR[-1][1]


def colore_zona(nome):
    return next((c for _, n, c in ZONE_ACWR if n == nome), "#8e8e8e")


# ======================================================================
# VO2 MAX E STATO DI FORMA
# ======================================================================
def tendenza_vo2(forma, giorno):
    """'in salita' / 'stabile' / 'in discesa' guardando le ultime 4 settimane fino a 'giorno'.
    Si traccia una retta che passa il più vicino possibile ai valori e si guarda di quanto
    sale o scende in 4 settimane. None se ci sono meno di 2 valori o coprono meno di 2 settimane."""
    v = forma["vo2max"].dropna()
    v = v[(v.index > giorno - pd.Timedelta(days=GIORNI_TENDENZA_VO2)) & (v.index <= giorno)]
    if len(v) < 2 or (v.index.max() - v.index.min()).days < 14:
        return None, None
    giorni = (v.index - v.index.min()).days.to_numpy(dtype=float)
    pendenza = np.polyfit(giorni, v.to_numpy(dtype=float), 1)[0]   # variazione al giorno
    variazione = pendenza * GIORNI_TENDENZA_VO2
    if variazione > SOGLIA_TENDENZA_VO2:
        return "in salita", variazione
    if variazione < -SOGLIA_TENDENZA_VO2:
        return "in discesa", variazione
    return "stabile", variazione


def stato_forma(carichi_df, forma, giorno):
    """Combina la zona del carico con l'andamento del VO2 max. Restituisce un dizionario
    con stato, zona, acwr, tendenza (o stato=None e il motivo se mancano dati)."""
    riga = carichi_df.loc[:giorno].tail(1)
    acwr = riga["acwr"].iloc[0] if not riga.empty else None
    zona = zona_acwr(acwr)
    tendenza, variazione = tendenza_vo2(forma, giorno)
    if zona is None:
        return {"stato": None, "motivo": tr("Dati insufficienti (servono 28 giorni di carico)",
                                            "Not enough data (28 days of load needed)"),
                "zona": None, "acwr": None, "tendenza": tendenza, "variazione_vo2": variazione}
    if tendenza is None:
        return {"stato": None, "motivo": tr("Dati insufficienti (pochi valori di VO2 max nelle ultime 4 settimane)",
                                            "Not enough data (few VO2 max values in the last 4 weeks)"),
                "zona": zona, "acwr": acwr, "tendenza": None, "variazione_vo2": None}
    return {"stato": STATO_FORMA[(zona, tendenza)], "motivo": None, "zona": zona, "acwr": acwr,
            "tendenza": tendenza, "variazione_vo2": variazione}
