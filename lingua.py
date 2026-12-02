"""
Lingua dell'interfaccia: italiano ("it") o inglese ("en").

Ogni testo del programma è scritto con tr("testo italiano", "english text"):
così le due versioni stanno una accanto all'altra e si modificano facilmente.

- Nella dashboard la lingua si sceglie in alto a destra.
- Per sync.py ed export.py da terminale vale LINGUA nel file .env (it oppure en).
"""

import os
import threading

from dotenv import load_dotenv

load_dotenv()
_PREDEFINITA = os.getenv("LINGUA", "it").strip().lower()
if _PREDEFINITA not in ("it", "en"):
    _PREDEFINITA = "it"

# Ogni visitatore della dashboard ha il suo "filo" di esecuzione: salviamo la lingua lì,
# così due persone collegate insieme al sito possono usare lingue diverse.
_stato = threading.local()


def imposta(lingua):
    _stato.lingua = lingua if lingua in ("it", "en") else "it"


def attuale():
    return getattr(_stato, "lingua", _PREDEFINITA)


def tr(it, en):
    """Restituisce il testo nella lingua attuale."""
    return en if attuale() == "en" else it


def num(x, decimali=0):
    """Numero formattato secondo la lingua: 1.234,5 (it) oppure 1,234.5 (en)."""
    if x is None or x != x:   # x != x vale per NaN
        return "—"
    testo = f"{x:,.{decimali}f}"
    if attuale() == "it":
        testo = testo.replace(",", "X").replace(".", ",").replace("X", ".")
    return testo


def data_breve(ts):
    """30/11 (it) oppure 11/30 (en)."""
    return ts.strftime("%m/%d") if attuale() == "en" else ts.strftime("%d/%m")


def data_lunga(ts):
    return ts.strftime("%m/%d/%Y") if attuale() == "en" else ts.strftime("%d/%m/%Y")


MESI = [("Gennaio", "January"), ("Febbraio", "February"), ("Marzo", "March"), ("Aprile", "April"), ("Maggio", "May"),
        ("Giugno", "June"), ("Luglio", "July"), ("Agosto", "August"), ("Settembre", "September"),
        ("Ottobre", "October"), ("Novembre", "November"), ("Dicembre", "December")]


def data_estesa(ts, con_ora=False):
    """'1 Dicembre 2026' (it) / 'December 1, 2026' (en); con_ora aggiunge ', 01:09'."""
    mese = tr(*MESI[ts.month - 1])
    testo = f"{mese} {ts.day}, {ts.year}" if attuale() == "en" else f"{ts.day} {mese} {ts.year}"
    if con_ora:
        testo += tr(f", ore {ts:%H:%M}", f", {ts:%H:%M}")
    return testo


# Traduzioni di valori che arrivano da Garmin o dal database
TIPI_ATTIVITA = {
    "running": ("Corsa", "Running"), "strength_training": ("Forza", "Strength"), "cycling": ("Bici", "Cycling"),
    "indoor_cycling": ("Bici indoor", "Indoor cycling"), "lap_swimming": ("Nuoto", "Pool swim"),
    "yoga": ("Yoga", "Yoga"), "hiking": ("Escursione", "Hiking"), "virtual_ride": ("Bici virtuale", "Virtual ride"),
    "walking": ("Camminata", "Walking"), "trail_running": ("Trail", "Trail running"),
    "treadmill_running": ("Tapis roulant", "Treadmill"),
}
STATI_HRV = {"equilibrato": ("equilibrato", "balanced"), "sbilanciato": ("sbilanciato", "unbalanced"),
             "basso": ("basso", "low"), "molto basso": ("molto basso", "poor")}
TIPI_ALLENAMENTO = {
    "RECOVERY": ("recupero", "recovery"), "AEROBIC_BASE": ("base aerobica", "aerobic base"),
    "TEMPO": ("ritmo medio", "tempo"), "LACTATE_THRESHOLD": ("soglia", "threshold"),
    "VO2MAX": ("VO2 max", "VO2 max"), "ANAEROBIC_CAPACITY": ("anaerobico", "anaerobic"), "SPRINT": ("sprint", "sprint"),
}


def traduci(dizionario, valore):
    """Traduce un valore usando uno dei dizionari qui sopra (se non lo conosce, lo lascia com'è)."""
    if valore is None or valore != valore:
        return valore
    coppia = dizionario.get(valore)
    if coppia:
        return tr(*coppia)
    # Valore che non conosciamo (es. un'attività rara): lo rendiamo almeno leggibile, "open_water_swimming" -> "Open water swimming"
    return str(valore).replace("_", " ").capitalize() if isinstance(valore, str) and "_" in valore else valore


# ----------------------------------------------------------------------
# Unità di misura: chilometri o miglia, come impostato su Garmin Connect dall'utente
# ----------------------------------------------------------------------
def imposta_unita(sistema):
    """sistema: 'metric' oppure 'statute_us' / 'statute_uk' (miglia), come lo dà Garmin."""
    _stato.miglia = bool(sistema) and str(sistema).startswith("statute")


def miglia():
    return getattr(_stato, "miglia", False)


def distanza(metri, decimali=1):
    """'8,0 km' oppure '5,0 mi'."""
    if metri is None or metri != metri:
        return "—"
    return f"{num(metri / 1609.344, decimali)} mi" if miglia() else f"{num(metri / 1000, decimali)} km"


def unita_distanza():
    return "mi" if miglia() else "km"


def valore_distanza(metri):
    """Solo il numero (per le tabelle), nell'unità scelta."""
    return metri / 1609.344 if miglia() else metri / 1000


def passo_testo(secondi_per_km):
    """'6:40 /km' oppure '10:44 /mi'."""
    if secondi_per_km is None or secondi_per_km != secondi_per_km:
        return "—"
    s = round(secondi_per_km * (1.609344 if miglia() else 1))
    return f"{s // 60}:{s % 60:02d} /{unita_distanza()}"
