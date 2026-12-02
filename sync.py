"""
Sincronizza i dati della Garmin Personal API nel database locale data/garmin.db.

PRIMO AVVIO
  1. cerca da quando esistono i dati giornalieri (prova date sempre più vecchie,
     poi restringe con una ricerca binaria) e da quando esistono le attività;
  2. scarica tutto lo storico a blocchi (con le pause previste da garmin_client);
  3. scarica il file .FIT delle attività (da quando ci sono i dati giornalieri)
     per leggere il tempo di recupero. I .FIT restano in data/fit/.
  Se si interrompe, al riavvio riparte da dove era arrivato.

AVVII SUCCESSIVI
  scarica solo i giorni nuovi + riscarica gli ultimi 3 giorni
  (Garmin a volte aggiorna i dati in ritardo).

Fa solo letture (GET). L'unica POST è quella per ottenere il token.

Avvio:  .venv/bin/python sync.py
"""

import argparse
import io
import os
import sys
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import fitparse

import db
from garmin_client import GarminClient, TroppeRichieste
from lingua import tr

GIORNI_DA_RISCARICARE = 3      # quanti giorni recenti riscaricare a ogni avvio
CARTELLA_FIT = db.PERCORSO_DB.parent / "fit"          # i file .FIT stanno accanto al database

# Distanze (in giorni) provate per cercare il limite dello storico
TENTATIVI_STORICO = [30, 90, 180, 365, 730, 1095, 1460, 1825, 2190, 2555, 2920, 3650]

# Quanti giorni chiedere al massimo per chiamata, per ogni tipo di dato
# (sonno non accetta più di ~31 giorni; gli altri accettano un anno)
BLOCCO = {"sonno": 31, "hrv": 365, "giornaliero": 365, "vo2max": 365}

OGGI = date.today()


FILE_BLOCCO = db.PERCORSO_DB.parent / "sync.lock"     # esiste mentre una sincronizzazione è in corso


def progresso(conn, fase, n, totale):
    """Avanzamento leggibile dalla dashboard: una riga speciale per la barra di avanzamento
    (quando la dashboard aspetta il sync) e una voce nel database (quando il sync va in background)."""
    print(f"@@PROGRESSO|{fase}|{n}|{totale}", flush=True)
    db.scrivi_meta(conn, "progresso", f"{fase}|{n}|{totale}")


def processo_attivo(pid):
    """True se il processo con questo numero esiste ancora."""
    if os.name == "nt":   # Windows
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x1000, False, pid)   # permesso di sola lettura
        if not handle:
            return False
        codice = ctypes.c_ulong()
        kernel32.GetExitCodeProcess(handle, ctypes.byref(codice))
        kernel32.CloseHandle(handle)
        return codice.value == 259                          # 259 = ancora in esecuzione
    try:
        os.kill(pid, 0)   # macOS/Linux: il "segnale 0" non fa nulla, controlla solo che il processo esista
        return True
    except (ProcessLookupError, PermissionError, OSError):
        return False


def sync_in_corso(file_blocco=None):
    """True se un'altra sincronizzazione sta già girando (il suo numero di processo è nel file di blocco)."""
    file_blocco = Path(file_blocco or FILE_BLOCCO)
    if not file_blocco.exists():
        return False
    try:
        pid = int(file_blocco.read_text().strip())
    except ValueError:
        return False
    return pid != os.getpid() and processo_attivo(pid)   # se no: file vecchio di un sync interrotto


def scrivi(testo):
    """print che si vede subito anche quando lo script è lanciato dalla dashboard."""
    print(testo, flush=True)


# ======================================================================
# 1. RICERCA DEL LIMITE DI STORICO
# ======================================================================
def giorno_ha_dati(client, giorno):
    """True se per quel giorno esiste un riepilogo giornaliero con i passi."""
    r = client.get("/usersummary-service/usersummary/daily", {"calendarDate": giorno.isoformat()})
    return r.status_code == 200 and bool(r.content) and r.json().get("totalSteps") is not None


def ricerca_binaria(con_dati, senza_dati, ha_dati):
    """Trova il primo giorno con dati tra 'senza_dati' (più vecchio) e 'con_dati' (più recente)."""
    while (con_dati - senza_dati).days > 1:
        meta = senza_dati + (con_dati - senza_dati) / 2
        if ha_dati(meta):
            con_dati = meta
        else:
            senza_dati = meta
    return con_dati


def cerca_primo_giorno(client):
    scrivi(tr("Cerco da quando esistono i dati giornalieri...", "Looking for the first day with daily data..."))
    ultimo_con_dati = OGGI - timedelta(days=1)
    for giorni in TENTATIVI_STORICO:
        giorno = OGGI - timedelta(days=giorni)
        presente = giorno_ha_dati(client, giorno)
        scrivi(f"  {giorni:>5} " + tr("giorni fa", "days ago") + f" ({giorno}): "
               + (tr("dati", "data") if presente else tr("nessun dato", "no data")))
        if not presente:
            return ricerca_binaria(ultimo_con_dati, giorno, lambda g: giorno_ha_dati(client, g))
        ultimo_con_dati = giorno
    return ultimo_con_dati  # dati presenti anche 10 anni fa: ci fermiamo lì


def cerca_prima_attivita(client):
    """Le attività hanno un loro storico. L'API permette di chiedere direttamente la
    più vecchia (ordinamento crescente): se funziona usiamo quella, altrimenti
    facciamo la ricerca binaria come per i dati giornalieri."""
    scrivi(tr("Cerco la prima attività...", "Looking for the first activity..."))
    r = client.get("/activitylist-service/activities/search/activities",
                   {"start": 0, "limit": 1, "sortOrder": "asc"})
    if r.status_code == 200 and r.json():
        return date.fromisoformat(r.json()[0]["startTimeLocal"][:10])

    scrivi(tr("  ordinamento non disponibile: uso la ricerca binaria", "  sorting not available: using binary search"))

    def ci_sono_attivita_fino_a(giorno):
        r = client.get("/activitylist-service/activities/search/activities",
                       {"start": 0, "limit": 1, "endDate": giorno.isoformat()})
        return r.status_code == 200 and bool(r.json())

    ultimo = OGGI
    for giorni in TENTATIVI_STORICO:
        giorno = OGGI - timedelta(days=giorni)
        if not ci_sono_attivita_fino_a(giorno):
            return ricerca_binaria(ultimo, giorno, ci_sono_attivita_fino_a)
        ultimo = giorno
    return ultimo


# ======================================================================
# 2. TRASFORMAZIONE DELLE RISPOSTE IN RIGHE DEL DATABASE
# ======================================================================
def ora_locale(ms):
    """I timestamp 'Local' di Garmin sono millisecondi già spostati sull'ora locale."""
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%H:%M") if ms else None


def minuti(secondi):
    return round(secondi / 60) if secondi is not None else None


def pct(frazione):
    return round(frazione * 100, 1) if frazione is not None else None


def riga_sonno(r):
    punteggio = ((r.get("sleepScores") or {}).get("overall") or {}).get("value")
    return {
        "data": r["calendarDate"],
        "ora_inizio": ora_locale(r.get("sleepStartTimestampLocal")),
        "ora_fine": ora_locale(r.get("sleepEndTimestampLocal")),
        "totale_min": minuti(r.get("sleepTimeSeconds")),
        "profondo_min": minuti(r.get("deepSleepSeconds")),
        "leggero_min": minuti(r.get("lightSleepSeconds")),
        "rem_min": minuti(r.get("remSleepSeconds")),
        "sveglio_min": minuti(r.get("awakeSleepSeconds")),
        "punteggio": punteggio,
        "fabbisogno_min": (r.get("sleepNeed") or {}).get("actual"),   # Garmin lo dà già in minuti
        "respirazione_media": r.get("averageRespirationValue"),
        "respirazione_min": r.get("lowestRespirationValue"),
        "respirazione_max": r.get("highestRespirationValue"),
        "battito_medio": r.get("avgHeartRate"),
        "stress_medio": r.get("avgSleepStress"),
    }


STATI_HRV = {"BALANCED": "equilibrato", "UNBALANCED": "sbilanciato", "LOW": "basso", "POOR": "molto basso"}


def riga_hrv(r):
    base = r.get("baseline") or {}
    return {
        "data": r["calendarDate"],
        "media_notte_ms": r.get("lastNightAvg"),
        "picco_5min_ms": r.get("lastNight5MinHigh"),
        "media_7gg_ms": r.get("weeklyAvg"),
        "baseline_bassa_ms": base.get("balancedLow"),
        "baseline_alta_ms": base.get("balancedUpper"),
        "stato": STATI_HRV.get(r.get("status"), r.get("status")),
    }


def riga_giornaliero(r):
    mov, fc, bb = r.get("movement") or {}, r.get("heartRate") or {}, r.get("bodyBattery") or {}
    st, resp, cal = r.get("stress") or {}, r.get("respiration") or {}, r.get("calories") or {}
    im = r.get("intensityMinutes") or {}
    passi = mov.get("steps") or {}
    return {
        "data": r["calendarDate"],
        "battito_riposo": fc.get("restingValue"), "battito_min": fc.get("minValue"), "battito_max": fc.get("maxValue"),
        "bb_min": bb.get("minValue"), "bb_max": bb.get("maxValue"),
        "bb_caricata": bb.get("chargedValue"), "bb_scaricata": bb.get("drainedValue"),
        "stress_medio": st.get("avgLevel"), "stress_max": st.get("maxLevel"),
        "stress_riposo_pct": pct(st.get("restProportion")), "stress_basso_pct": pct(st.get("lowStressProportion")),
        "stress_medio_pct": pct(st.get("mediumStressProportion")), "stress_alto_pct": pct(st.get("highStressProportion")),
        "respirazione_media": resp.get("avgValue"), "respirazione_min": resp.get("minValue"),
        "respirazione_max": resp.get("maxValue"),
        "passi": passi.get("value"), "obiettivo_passi": passi.get("goal"), "distanza_m": passi.get("distanceInMeters"),
        "piani_saliti": (mov.get("floorsAscended") or {}).get("value"),
        "minuti_moderati": im.get("moderate"), "minuti_intensi": im.get("vigorous"),
        "calorie_totali": cal.get("burnedTotal"), "calorie_attive": cal.get("burnedActive"),
        # Ore con l'orologio al polso: Garmin misura lo stress solo quando lo indossi.
        # Il tempo senza orologio finisce nello stress "non classificato" (insieme a qualche
        # momento di movimento), quindi: ore misurate = durata totale - non classificato.
        "ore_indossato": round((st["totalDurationInMillis"] - (st.get("uncategorizedDurationInMillis") or 0))
                               / 3_600_000, 2) if st.get("totalDurationInMillis") else None,
        # Ore coperte dalla giornata (24, meno per il giorno in corso)
        "ore_giornata": round((r.get("wellnessChronology") or {}).get("totalDurationInMillis", 0) / 3_600_000, 2) or None,
    }


def passo_plausibile(a):
    """False per le 'corse' con passo impossibile: più veloce di 2:30/km (es. registrata in auto o in bici).
    Il limite lento è largo (20:00/km) perché c'è chi alterna corsa e camminata."""
    if "running" not in a["activityType"]["typeKey"] or not a.get("distance") or a["distance"] < 500:
        return True
    return 150 <= a["duration"] / (a["distance"] / 1000) <= 1200


def riga_attivita(a):
    distanza = a.get("distance") or 0
    return {
        "id": a["activityId"],
        "data": a["startTimeLocal"][:10], "inizio": a["startTimeLocal"],
        "tipo": a["activityType"]["typeKey"], "nome": a.get("activityName"),
        "durata_s": a.get("duration"), "distanza_m": distanza or None,
        "passo_s_km": round(a["duration"] / (distanza / 1000), 1) if distanza > 0 and a.get("duration") else None,
        "dislivello_m": a.get("elevationGain"), "calorie": a.get("calories"),
        "battito_medio": a.get("averageHR"), "battito_max": a.get("maxHR"),
        "te_aerobico": a.get("aerobicTrainingEffect"), "te_anaerobico": a.get("anaerobicTrainingEffect"),
        "tipo_allenamento": a.get("trainingEffectLabel"),
        "carico": a.get("activityTrainingLoad"),
        **{f"zona{z}_s": a.get(f"hrTimeInZone_{z}") for z in range(1, 6)},
        "plausibile": 1 if passo_plausibile(a) else 0,
    }


# ======================================================================
# 3. SCARICAMENTO DEI DATI GIORNALIERI
# ======================================================================
def blocchi(da, a, giorni):
    """Divide l'intervallo [da, a] in pezzi da al massimo 'giorni' giorni."""
    inizio = da
    while inizio <= a:
        fine = min(inizio + timedelta(days=giorni - 1), a)
        yield inizio, fine
        inizio = fine + timedelta(days=1)


def chiedi(client, tipo, da, a):
    """Fa la chiamata giusta per un tipo di dato e restituisce le righe per il database."""
    da_s, a_s = da.isoformat(), a.isoformat()
    if tipo == "sonno":
        r = client.get("/sleep-service/sleep/dailySleepSummariesByDate", {"startDate": da_s, "endDate": a_s})
        lista = r.json() if r.status_code == 200 and r.content else []
        return "sonno", [riga_sonno(x) for x in lista if x.get("sleepTimeSeconds")]
    if tipo == "hrv":
        r = client.get(f"/hrv-service/hrv/daily/{da_s}/{a_s}")
        lista = (r.json() or {}).get("hrvSummaries", []) if r.status_code == 200 and r.content else []
        return "hrv", [riga_hrv(x) for x in lista if x.get("lastNightAvg")]
    if tipo == "giornaliero":
        r = client.get("/usersummary-service/v2/dailysummaries", {"startDate": da_s, "endDate": a_s})
        lista = (r.json() or {}).get("data", []) if r.status_code == 200 and r.content else []
        return "giornaliero", [riga_giornaliero(x) for x in lista if x.get("includesWellnessData")]
    if tipo == "vo2max":
        r = client.get(f"/metrics-service/metrics/maxmet/daily/{da_s}/{a_s}")
        lista = r.json() if r.status_code == 200 and r.content else []
        # Il VO2 max di corsa ("generic") se c'è, altrimenti quello della bici (per chi va solo in bici)
        righe = []
        for x in lista:
            fonte = x.get("generic") or x.get("cycling")
            if fonte and fonte.get("calendarDate"):
                righe.append({"data": fonte["calendarDate"], "vo2max": fonte.get("vo2MaxPreciseValue") or fonte.get("vo2MaxValue")})
        return "forma", righe
    raise ValueError(tipo)


GIORNI_INIZIALI = 60       # al primo avvio: ultimi 60 giorni (bastano per le viste 1, 7 e 30 giorni)
TIPI_BASE = ["sonno", "hrv", "giornaliero", "vo2max", "attivita"]


def leggi_data(conn, chiave):
    valore = db.leggi_meta(conn, chiave)
    return date.fromisoformat(valore) if valore else None


def intervalli(conn, nome, dal):
    """Quali intervalli di date scaricare per un tipo di dato.
    Ogni tipo ricorda nei meta il primo giorno coperto (copertura_<nome>) e l'ultimo (scaricato_<nome>):
      - "indietro": se ora serve un periodo più vecchio (es. vista 1 anno), da 'dal' al giorno prima della copertura;
      - "avanti": dagli ultimi giorni già scaricati (meno 3, Garmin aggiorna in ritardo) fino a oggi."""
    copertura, fatto = leggi_data(conn, f"copertura_{nome}"), leggi_data(conn, f"scaricato_{nome}")
    if copertura is None or fatto is None:
        return [(dal, OGGI)]
    risultato = []
    if dal < copertura:
        risultato.append((dal, copertura - timedelta(days=1)))
    risultato.append((max(copertura, fatto - timedelta(days=GIORNI_DA_RISCARICARE)), OGGI))
    return risultato


def segna_fatto(conn, nome, da, a):
    """Aggiorna nei meta il periodo coperto da un tipo di dato."""
    copertura, fatto = leggi_data(conn, f"copertura_{nome}"), leggi_data(conn, f"scaricato_{nome}")
    db.scrivi_meta(conn, f"copertura_{nome}", min(copertura or da, da).isoformat())
    db.scrivi_meta(conn, f"scaricato_{nome}", max(fatto or a, a).isoformat())


def scarica_giornalieri(client, conn, dal):
    for tipo, giorni in BLOCCO.items():
        pezzi = [pezzo for da, a in intervalli(conn, tipo, dal) for pezzo in blocchi(da, a, giorni)]
        for n, (inizio, fine) in enumerate(pezzi, 1):
            tabella, righe = chiedi(client, tipo, inizio, fine)
            db.salva(conn, tabella, righe)
            segna_fatto(conn, tipo, inizio, fine)
            scrivi(f"  {tipo:12} [{n}/{len(pezzi)}] {inizio} → {fine}: {len(righe)} " + tr("giorni", "days"))
            progresso(conn, tipo, n, len(pezzi))


def scarica_eta_fitness(client, conn, dal):
    """L'età fitness si chiede un giorno alla volta. Per i periodi lontani ne prendiamo
    una a settimana (il lunedì): cambia lentamente. Gli ultimi 14 giorni li prendiamo tutti."""
    recenti = OGGI - timedelta(days=14)
    giorni = []
    for da, a in intervalli(conn, "eta_fitness", dal):
        giorni += [g for g in (da + timedelta(days=i) for i in range((a - da).days + 1))
                   if g >= recenti or g.weekday() == 0]
    for n, g in enumerate(giorni, 1):
        r = client.get(f"/fitnessage-service/fitnessage/v2/{g.isoformat()}")
        e = r.json() if r.status_code == 200 and r.content else {}
        if e.get("fitnessAge") is not None:
            db.salva(conn, "forma", [{"data": g.isoformat(), "eta_reale": e.get("chronologicalAge"),
                                      "eta_fitness": round(e["fitnessAge"], 1),
                                      "eta_raggiungibile": round(e["achievableFitnessAge"], 1)
                                      if e.get("achievableFitnessAge") is not None else None}])
        segna_fatto(conn, "eta_fitness", g, g)
        progresso(conn, "eta_fitness", n, len(giorni))
        if n % 10 == 0 or n == len(giorni):
            scrivi(tr("  età fitness  ", "  fitness age  ") + f"[{n}/{len(giorni)}] " + tr("fino al", "up to") + f" {g}")


# ======================================================================
# 4. ATTIVITÀ E FILE .FIT
# ======================================================================
def scarica_attivita(client, conn, dal):
    """Scarica le attività nei periodi che mancano (indietro e/o avanti)."""
    totale = 0
    for da, a in intervalli(conn, "attivita", dal):
        pagina, PAGINA = 0, 100   # Garmin dà al massimo 100 attività per chiamata
        while True:
            r = client.get("/activitylist-service/activities/search/activities",
                           {"start": pagina, "limit": PAGINA, "startDate": da.isoformat(), "endDate": a.isoformat()})
            if r.status_code != 200:
                scrivi(tr(f"  attività: errore HTTP {r.status_code}, mi fermo qui", f"  activities: HTTP error {r.status_code}, stopping here"))
                return
            lista = r.json()
            db.salva(conn, "attivita", [riga_attivita(x) for x in lista])
            totale += len(lista)
            progresso(conn, "attivita", totale, totale + (PAGINA if len(lista) == PAGINA else 0))
            if len(lista) < PAGINA:
                break
            pagina += PAGINA
        segna_fatto(conn, "attivita", da, a)
    scrivi(tr(f"  attività: {totale} scaricate/aggiornate", f"  activities: {totale} downloaded/updated"))


def leggi_recupero(percorso_fit):
    """Tempo di recupero (minuti) dal .FIT. NON è un campo ufficiale Garmin:
    si trova nel messaggio 140, campo 9 (posizione ricostruita dalla community)."""
    fit = fitparse.FitFile(str(percorso_fit))
    for m in fit.get_messages():
        if m.mesg_num == 140:
            return m.get_values().get("unknown_9")
    return None


def scarica_fit(client, conn, primo_giorno):
    """Per le attività da 'primo_giorno' in poi (il periodo scaricato), scarica il .FIT e legge il tempo di recupero."""
    CARTELLA_FIT.mkdir(parents=True, exist_ok=True)
    da_fare = conn.execute("SELECT id, data FROM attivita WHERE fit_letto=0 AND data>=? ORDER BY data",
                           (primo_giorno.isoformat(),)).fetchall()
    for n, (id_attivita, giorno) in enumerate(da_fare, 1):
        r = client.get(f"/download-service/files/activity/{id_attivita}")
        recupero = None
        if r.status_code == 200 and r.content:
            destinazione = CARTELLA_FIT / f"{id_attivita}.fit"
            try:
                # Di solito arriva uno .zip con dentro il .fit
                with zipfile.ZipFile(io.BytesIO(r.content)) as z:
                    nomi_fit = [x for x in z.namelist() if x.lower().endswith(".fit")]
                    if nomi_fit:
                        destinazione.write_bytes(z.read(nomi_fit[0]))
            except zipfile.BadZipFile:
                destinazione.write_bytes(r.content)
            if destinazione.exists():
                try:
                    recupero = leggi_recupero(destinazione)
                except Exception:  # file illeggibile: lo segniamo come letto, senza valore
                    recupero = None
        # fit_letto=1 anche se il file non c'è (es. attività inserite a mano): non lo richiediamo più
        db.salva(conn, "attivita", [{"id": id_attivita, "recupero_min": recupero, "fit_letto": 1}])
        progresso(conn, "fit", n, len(da_fare))
        if n % 10 == 0 or n == len(da_fare):
            scrivi(f"  .FIT        [{n}/{len(da_fare)}] " + tr("fino al", "up to") + f" {giorno}")


# ======================================================================
# 5. PROGRAMMA PRINCIPALE
# ======================================================================
def riepilogo(conn):
    scrivi(tr("\nCosa c'è nel database:", "\nWhat is in the database:"))
    for nome, colonna in [("sonno", "totale_min"), ("hrv", "media_notte_ms"), ("giornaliero", "passi"),
                          ("forma", "vo2max"), ("forma", "eta_fitness")]:
        n, da, a = conn.execute(f"SELECT COUNT(*), MIN(data), MAX(data) FROM {nome} WHERE {colonna} IS NOT NULL").fetchone()
        scrivi(f"  {nome + ' (' + colonna + ')':32} {n:5} " + tr("giorni", "days") + f"  ({da} → {a})")
    n, da, a = conn.execute("SELECT COUNT(*), MIN(data), MAX(data) FROM attivita").fetchone()
    r = conn.execute("SELECT COUNT(*) FROM attivita WHERE recupero_min IS NOT NULL").fetchone()[0]
    scrivi(f"  {tr('attività', 'activities'):32} {n:5}        ({da} → {a}), {r} "
           + tr("con tempo di recupero", "with recovery time"))


def main():
    # --fase base  : dati giornalieri e attività (pochi minuti: serve per aprire la dashboard)
    # --fase extra : età fitness e file .FIT per il tempo di recupero (può durare a lungo, va in background)
    # --fase tutto : entrambe (predefinito; è quello che usa l'aggiornamento automatico)
    # --dal AAAA-MM-GG : primo giorno da avere (per esempio per la vista 1 anno). Senza, al primo
    #                    avvio prende gli ultimi 60 giorni e poi aggiorna solo i giorni nuovi.
    parser = argparse.ArgumentParser()
    parser.add_argument("--fase", choices=["base", "extra", "tutto"], default="tutto")
    parser.add_argument("--dal", default=None)
    argomenti = parser.parse_args()
    fase = argomenti.fase

    if sync_in_corso():
        scrivi(tr("Una sincronizzazione è già in corso: aspetta che finisca.", "A sync is already running: wait for it to finish."))
        sys.exit(3)
    FILE_BLOCCO.parent.mkdir(parents=True, exist_ok=True)
    FILE_BLOCCO.write_text(str(os.getpid()))

    conn = db.connetti()
    client = GarminClient()
    try:
        # 0. Aggiornamento del database: dalla versione 3 si salvano le ore di orologio indossato,
        #    quindi riscarichiamo una volta i riepiloghi giornalieri (poche chiamate)
        if db.leggi_meta(conn, "versione_schema") != "3":
            conn.execute("DELETE FROM meta WHERE chiave IN ('scaricato_giornaliero', 'copertura_giornaliero')")
            conn.commit()
            db.scrivi_meta(conn, "versione_schema", "3")
        # Database delle versioni precedenti (che scaricavano tutto lo storico): ricordiamo cosa c'è già
        vecchio_inizio = db.leggi_meta(conn, "primo_giorno_giornaliero")
        if vecchio_inizio:
            for nome in TIPI_BASE + ["eta_fitness"]:
                if db.leggi_meta(conn, f"scaricato_{nome}") and not db.leggi_meta(conn, f"copertura_{nome}"):
                    db.scrivi_meta(conn, f"copertura_{nome}", db.leggi_meta(conn, "prima_attivita")
                                   if nome == "attivita" and db.leggi_meta(conn, "prima_attivita") else vecchio_inizio)
            if not db.leggi_meta(conn, "copertura_dal"):
                db.scrivi_meta(conn, "copertura_dal", vecchio_inizio)

        # 1. Da quale giorno servono i dati
        copertura = leggi_data(conn, "copertura_dal")
        if argomenti.dal:
            dal = date.fromisoformat(argomenti.dal)
        elif copertura:
            dal = copertura
        else:
            dal = OGGI - timedelta(days=GIORNI_INIZIALI - 1)
        if copertura:
            dal = min(dal, copertura)
        scrivi(tr(f"Dati dal {dal} a oggi", f"Data from {dal} to today"))

        # 2. Dati giornalieri e attività (fase base)
        if fase in ("base", "tutto"):
            # Impostazioni dell'utente su Garmin Connect: chilometri o miglia (una sola richiesta, leggera)
            r = client.get("/userprofile-service/userprofile/settings")
            if r.status_code == 200 and r.content:
                db.scrivi_meta(conn, "sistema_misura", (r.json() or {}).get("measurementSystem") or "metric")
            scrivi(tr("\nDati giornalieri:", "\nDaily data:"))
            scarica_giornalieri(client, conn, dal)
            scrivi(tr("\nAttività:", "\nActivities:"))
            scarica_attivita(client, conn, dal)
            # Periodo coperto da TUTTI i tipi di dato
            coperture = [leggi_data(conn, f"copertura_{nome}") for nome in TIPI_BASE]
            db.scrivi_meta(conn, "copertura_dal", max(c for c in coperture if c).isoformat())
            db.scrivi_meta(conn, "base_completata", "1")
            db.scrivi_meta(conn, "ultimo_sync", datetime.now().strftime("%Y-%m-%d %H:%M"))

        # 3. Età fitness e .FIT (fase extra)
        if fase in ("extra", "tutto"):
            copertura = leggi_data(conn, "copertura_dal") or dal
            scrivi(tr("\nEtà fitness:", "\nFitness age:"))
            scarica_eta_fitness(client, conn, copertura)
            scrivi(tr("\nFile .FIT (tempo di recupero):", "\n.FIT files (recovery time):"))
            scarica_fit(client, conn, copertura)
            db.scrivi_meta(conn, "ultimo_sync", datetime.now().strftime("%Y-%m-%d %H:%M"))

        db.scrivi_meta(conn, "progresso", "completato")
        riepilogo(conn)
        scrivi(tr("\nSincronizzazione completata.", "\nSync completed."))
    except TroppeRichieste as e:
        scrivi(tr("\nGarmin ha risposto troppe volte 429 (troppe richieste). Mi fermo: riprova più tardi.",
                  "\nGarmin answered 429 (too many requests) too many times. Stopping: try again later."))
        scrivi(f"  ({e})")
        scrivi(tr("I dati scaricati fin qui sono salvati: al prossimo avvio riparto da dove mi sono fermato.",
                  "Data downloaded so far is saved: next run resumes from where it stopped."))
        sys.exit(2)
    except Exception as e:
        scrivi(tr("\nErrore imprevisto:", "\nUnexpected error:") + f" {e}")
        scrivi(tr("I dati scaricati fin qui sono salvati: al prossimo avvio riparto da dove mi sono fermato.",
                  "Data downloaded so far is saved: next run resumes from where it stopped."))
        sys.exit(1)
    finally:
        conn.close()
        FILE_BLOCCO.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
