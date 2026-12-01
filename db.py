"""
Archivio locale dei dati Garmin: un file SQLite in data/garmin.db.

Contiene:
  - lo schema delle tabelle (vedi SCHEMA qui sotto);
  - funzioni per salvare righe (senza cancellare le colonne che non si passano);
  - funzioni per leggere i dati come tabelle pandas, pronte per i grafici.
"""

import os
import sqlite3
from pathlib import Path

import pandas as pd

# Dove sta il database. Si può cambiare con la variabile GARMIN_DB (la usa la versione web:
# ogni visitatore ha il suo database temporaneo).
PERCORSO_DB = Path(os.getenv("GARMIN_DB", "data/garmin.db"))

SCHEMA = """
-- Informazioni sul sync: primo giorno disponibile, ultima sincronizzazione, avanzamento...
CREATE TABLE IF NOT EXISTS meta (chiave TEXT PRIMARY KEY, valore TEXT);

CREATE TABLE IF NOT EXISTS sonno (
  data TEXT PRIMARY KEY,            -- giorno del risveglio, AAAA-MM-GG
  ora_inizio TEXT, ora_fine TEXT,   -- ora locale, HH:MM
  totale_min INTEGER, profondo_min INTEGER, leggero_min INTEGER, rem_min INTEGER, sveglio_min INTEGER,
  punteggio INTEGER,                -- 0-100
  fabbisogno_min INTEGER,           -- quanto sonno Garmin dice che ti serviva
  respirazione_media REAL, respirazione_min REAL, respirazione_max REAL,
  battito_medio INTEGER, stress_medio REAL
);

CREATE TABLE IF NOT EXISTS hrv (
  data TEXT PRIMARY KEY,
  media_notte_ms INTEGER, picco_5min_ms INTEGER, media_7gg_ms INTEGER,
  baseline_bassa_ms INTEGER, baseline_alta_ms INTEGER,
  stato TEXT                        -- equilibrato / sbilanciato / basso / molto basso
);

CREATE TABLE IF NOT EXISTS giornaliero (   -- battito, Body Battery, stress, respirazione, movimento
  data TEXT PRIMARY KEY,
  battito_riposo INTEGER, battito_min INTEGER, battito_max INTEGER,
  bb_min INTEGER, bb_max INTEGER, bb_caricata INTEGER, bb_scaricata INTEGER,
  stress_medio INTEGER, stress_max INTEGER,
  stress_riposo_pct REAL, stress_basso_pct REAL, stress_medio_pct REAL, stress_alto_pct REAL,
  respirazione_media REAL, respirazione_min REAL, respirazione_max REAL,
  passi INTEGER, obiettivo_passi INTEGER, distanza_m REAL,
  piani_saliti INTEGER, minuti_moderati INTEGER, minuti_intensi INTEGER,
  calorie_totali INTEGER, calorie_attive INTEGER,
  ore_indossato REAL,               -- ore in cui l'orologio era al polso (dalla durata dello stress misurato)
  ore_giornata REAL                 -- ore della giornata coperte dai dati (24, meno per il giorno in corso)
);

CREATE TABLE IF NOT EXISTS forma (
  data TEXT PRIMARY KEY,
  vo2max REAL,                      -- corsa
  eta_reale INTEGER, eta_fitness REAL, eta_raggiungibile REAL
);

-- Dati "dentro la giornata" per la vista di un giorno (battito ogni 2 minuti, HRV della notte,
-- Body Battery): la risposta di Garmin salvata così com'è, per non richiederla ogni volta.
CREATE TABLE IF NOT EXISTS intraday (
  data TEXT, tipo TEXT, contenuto TEXT, salvato_il TEXT,
  PRIMARY KEY (data, tipo)
);

CREATE TABLE IF NOT EXISTS attivita (
  id INTEGER PRIMARY KEY,           -- activityId di Garmin
  data TEXT, inizio TEXT,           -- giorno (AAAA-MM-GG) e ora locale di inizio (AAAA-MM-GG HH:MM:SS)
  tipo TEXT, nome TEXT,
  durata_s REAL, distanza_m REAL, passo_s_km REAL, dislivello_m REAL, calorie INTEGER,
  battito_medio INTEGER, battito_max INTEGER,
  te_aerobico REAL, te_anaerobico REAL, tipo_allenamento TEXT,   -- training effect
  carico REAL,
  zona1_s REAL, zona2_s REAL, zona3_s REAL, zona4_s REAL, zona5_s REAL,
  recupero_min INTEGER,             -- tempo di recupero letto dal .FIT; NULL se non disponibile
  fit_letto INTEGER DEFAULT 0,      -- 1 = .FIT già scaricato e letto
  plausibile INTEGER DEFAULT 1      -- 0 = dati impossibili (es. una "corsa" fatta in auto)
);
"""

# Chiave primaria di ogni tabella (serve per aggiornare le righe esistenti)
CHIAVI = {"sonno": "data", "hrv": "data", "giornaliero": "data", "forma": "data", "attivita": "id"}


COLONNE_TESTO = {"data", "inizio", "tipo", "nome", "tipo_allenamento", "ora_inizio", "ora_fine", "stato"}


# Colonne aggiunte dopo la prima versione: se il database è vecchio, le aggiungiamo
COLONNE_AGGIUNTE = {"giornaliero": {"ore_indossato": "REAL", "ore_giornata": "REAL"}}


def connetti(percorso=None):
    """Apre il database (e lo crea con tutte le tabelle se non esiste)."""
    percorso = Path(percorso or PERCORSO_DB)
    percorso.parent.mkdir(parents=True, exist_ok=True)
    # timeout: se un altro processo sta scrivendo (es. il sync in background), aspetta invece di dare errore
    conn = sqlite3.connect(percorso, timeout=60)
    conn.executescript(SCHEMA)
    for tabella, colonne in COLONNE_AGGIUNTE.items():
        esistenti = {r[1] for r in conn.execute(f"PRAGMA table_info({tabella})")}
        for nome, tipo in colonne.items():
            if nome not in esistenti:
                conn.execute(f"ALTER TABLE {tabella} ADD COLUMN {nome} {tipo}")
    conn.commit()
    return conn


def salva(conn, tabella, righe):
    """Inserisce o aggiorna righe (lista di dizionari colonna -> valore).

    Se la riga esiste già, aggiorna SOLO le colonne passate: per esempio,
    risalvare un'attività dall'elenco non cancella il tempo di recupero letto dal .FIT.
    """
    chiave = CHIAVI[tabella]
    for riga in righe:
        colonne = list(riga)
        segnaposto = ", ".join("?" for _ in colonne)
        aggiorna = ", ".join(f"{c}=excluded.{c}" for c in colonne if c != chiave)
        sql = (f"INSERT INTO {tabella} ({', '.join(colonne)}) VALUES ({segnaposto}) "
               f"ON CONFLICT({chiave}) DO " + (f"UPDATE SET {aggiorna}" if aggiorna else "NOTHING"))
        conn.execute(sql, [riga[c] for c in colonne])
    conn.commit()


def leggi_meta(conn, chiave, predefinito=None):
    riga = conn.execute("SELECT valore FROM meta WHERE chiave=?", (chiave,)).fetchone()
    return riga[0] if riga else predefinito


def scrivi_meta(conn, chiave, valore):
    conn.execute("INSERT INTO meta (chiave, valore) VALUES (?, ?) "
                 "ON CONFLICT(chiave) DO UPDATE SET valore=excluded.valore", (chiave, str(valore)))
    conn.commit()


def tabella(conn, nome):
    """Legge un'intera tabella come DataFrame pandas.
    Per le tabelle giornaliere la colonna 'data' diventa l'indice (tipo data)."""
    df = pd.read_sql_query(f"SELECT * FROM {nome}", conn)
    # Le colonne numeriche tutte vuote arrivano come testo: le rendiamo numeri (vuoto = NaN)
    for colonna in df.columns:
        if df[colonna].dtype == object and colonna not in COLONNE_TESTO:
            df[colonna] = pd.to_numeric(df[colonna], errors="coerce")
    if "data" in df.columns:
        df["data"] = pd.to_datetime(df["data"])
        if nome != "attivita":
            df = df.set_index("data").sort_index()
    return df


def tutto(percorso=None):
    """Legge tutte le tabelle e i meta in un colpo solo (usato da dashboard ed export)."""
    conn = connetti(percorso)
    try:
        dati = {nome: tabella(conn, nome) for nome in CHIAVI}
        dati["meta"] = dict(conn.execute("SELECT chiave, valore FROM meta").fetchall())
    finally:
        conn.close()
    return dati
