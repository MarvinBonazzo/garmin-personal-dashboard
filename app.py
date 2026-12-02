"""
Dashboard personale dei dati Garmin, in stile Grafana.

Avvio:  .venv/bin/streamlit run app.py
Poi si apre da sola nel browser (di solito su http://localhost:8501).

Struttura:
  1. impostazioni, colori e stile
  2. caricamento dati (con cache: si rilegge il database solo se è cambiato)
  3. funzioni di aiuto (formattazione, pannelli, grafici)
  4. barra in alto (periodo, lingua, aggiornamento, esportazione)
  5. riassunto a parole e riquadri statistici
  6. pannelli con i grafici, ognuno con il suo riassunto sotto (testi in riassunti.py)

Tutti i testi sono scritti con tr("italiano", "english"): la lingua si sceglie in alto a destra.
"""

import os
import signal
import sqlite3
import subprocess
import sys
import shutil
import tempfile
import threading
import time
import uuid
from datetime import date, datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from html import escape

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import db
import export
import giorno
import glossario
import impostazioni
import lingua
import metrics
import riassunti
from garmin_client import verifica_chiave
from lingua import TIPI_ATTIVITA, data_estesa, data_lunga, num, tr, traduci
from sync import sync_in_corso

# ======================================================================
# 1. IMPOSTAZIONI E STILE
# ======================================================================
st.set_page_config(page_title="Garmin dashboard", layout="wide")

# La lingua scelta resta in memoria finché la pagina è aperta
if "lingua_scelta" not in st.session_state:
    st.session_state["lingua_scelta"] = lingua.attuale()
lingua.imposta(st.session_state["lingua_scelta"])

PERIODI = [1, 7, 30, 90, 365]

# ----------------------------------------------------------------------
# Versione web (sito pubblico) o versione per computer?
# Sul sito (Streamlit Community Cloud, che mette il programma in /mount/src) ogni visitatore
# ha la SUA chiave e i SUOI dati, tenuti solo in una cartella temporanea per la durata della visita.
# Si può forzare la versione web anche altrove con la variabile GARMIN_WEB=1.
# ----------------------------------------------------------------------
WEB = os.getenv("GARMIN_WEB") == "1" or Path("/mount/src").exists()


def fuso_orario():
    """Fuso orario del browser di chi guarda (sul sito il server usa l'ora UTC, non quella italiana)."""
    try:
        nome = st.context.timezone
        ZoneInfo(nome)
        return nome
    except Exception:
        return None


FUSO = fuso_orario()


def oggi():
    return datetime.now(ZoneInfo(FUSO)).date() if FUSO else date.today()
CARTELLA_SESSIONI = Path(tempfile.gettempdir()) / "garmin_dashboard_sessioni"
ORE_CONSERVAZIONE_WEB = 6     # dopo quante ore si cancellano i dati di un visitatore


def pulisci_sessioni_vecchie():
    """Cancella i dati temporanei dei visitatori più vecchi di ORE_CONSERVAZIONE_WEB."""
    limite = time.time() - ORE_CONSERVAZIONE_WEB * 3600
    for cartella in CARTELLA_SESSIONI.glob("*"):
        try:
            if cartella.stat().st_mtime < limite:
                shutil.rmtree(cartella, ignore_errors=True)
        except OSError:
            pass


def cartella_dati():
    """Dove stanno database, file .FIT e log: data/ sul computer, una cartella temporanea per
    ogni visitatore sul sito."""
    if not WEB:
        return db.PERCORSO_DB.parent
    if "id_visita" not in st.session_state:
        pulisci_sessioni_vecchie()
        st.session_state["id_visita"] = uuid.uuid4().hex
    cartella = CARTELLA_SESSIONI / st.session_state["id_visita"]
    cartella.mkdir(parents=True, exist_ok=True)
    return cartella


DB = cartella_dati() / "garmin.db"
FILE_BLOCCO = DB.parent / "sync.lock"


def nome_periodo(giorni):
    return {1: tr("1 giorno", "1 day"), 7: tr("7 giorni", "7 days"), 30: tr("30 giorni", "30 days"),
            90: tr("3 mesi", "3 months"), 365: tr("1 anno", "1 year")}[giorni]


# Colori (palette di Grafana)
# Pagina grigio-nera; come colore secondario un sabbia caldo (si accorda con il grigio e con i grafici color panna).
# Verde/giallo/rosso solo per dire "bene / così così / male".
VERDE, GIALLO, ROSSO = "#73BF69", "#FADE2A", "#F2495C"     # colori dei cerchi (come prima)
BLU_CERCHIO = "#5794F2"
SABBIA, SABBIA_SCURO, GRIGIO = "#D8C9A6", "#9C8560", "#8a8a8a"
BLU, AZZURRO, ARANCIO, VIOLA = SABBIA, "#C9C9C9", "#D9A066", "#B8A9C9"   # nomi storici, ora toni neutri
SFONDO_PAGINA, SFONDO_PANNELLO, BORDO, TESTO, TESTO2 = "#161619", "#1d1d21", "#2f2f34", "#e4e4e4", "#9b9b9b"
# Grafici chiari color panna: sfondo, griglia e colori delle linee più scuri, per leggerli bene sul chiaro
PANNA, PANNA_FONDO, PANNA_GRIGLIA, G_TESTO = "#FBF6EA", "#F4EDDC", "#E4DAC4", "#4a4538"
G_VERDE, G_ROSSO, G_BLU, G_AZZURRO = "#2E8B4E", "#C93C3C", "#2F6FD1", "#7FB0EC"
G_VIOLA, G_ARANCIO, G_GIALLO, G_GRIGIO = "#8A5CD1", "#E07A2E", "#B88A00", "#8C8471"

st.markdown(f"""
<style>
  .block-container {{ padding-top: 3.8rem; padding-bottom: 2rem; max-width: 1600px; }}
  /* Pannelli: rettangoli scuri con bordo sottile, come Grafana */
  [class*="st-key-pannello"] {{ background: {SFONDO_PANNELLO}; border: 1px solid {BORDO} !important;
      border-radius: 3px !important; padding: 10px 12px 6px 12px !important; }}
  .titolo-pannello {{ font-size: 13px; font-weight: 600; color: {TESTO}; margin-bottom: 2px; }}
  .termini {{ font-size: 12px; color: {TESTO2}; margin-bottom: 4px; }}
  .termini span.t {{ margin-right: 12px; white-space: nowrap; }}
  /* Icona (i) con il fumetto che compare al passaggio del mouse */
  .info {{ position: relative; display: inline-block; cursor: help; color: {GRIGIO}; font-size: 12px; margin-left: 3px; }}
  .info .tip {{ visibility: hidden; opacity: 0; position: absolute; z-index: 9999; left: -10px; top: 125%; width: 330px;
      background: #22252b; color: {TESTO}; border: 1px solid #3a3f45; border-radius: 4px; padding: 10px 12px;
      font-size: 12.5px; font-weight: 400; line-height: 1.45; white-space: normal; text-align: left;
      box-shadow: 0 6px 18px rgba(0,0,0,.45); transition: opacity .12s; }}
  .info:hover .tip {{ visibility: visible; opacity: 1; transition-delay: 0s; }}
  /* La finestra resta aperta mentre ci porti sopra il cursore: un "ponte" invisibile copre lo spazio
     tra l'icona e la finestra, e la chiusura aspetta un attimo */
  .info .tip {{ transition: opacity .15s ease .25s, visibility 0s linear .4s; cursor: text; }}
  .info .tip::before {{ content: ""; position: absolute; left: 0; right: 0; top: -14px; height: 14px; }}
  /* Nelle colonne a destra il fumetto si apre verso sinistra, per non uscire dallo schermo */
  [data-testid="stColumn"]:nth-last-child(-n+2) .info .tip {{ left: auto; right: -10px; }}
  /* Riquadri statistici */
  .stat {{ background: {SFONDO_PANNELLO}; border: 1px solid {BORDO}; border-radius: 3px; padding: 10px 12px; min-height: 150px; height: 100%; }}
  .stat .tit {{ font-size: 13px; font-weight: 600; color: {TESTO}; }}
  .stat .num {{ font-size: 32px; font-weight: 600; line-height: 1.15; margin-top: 6px; font-variant-numeric: tabular-nums; }}
  .stat .sub {{ font-size: 12px; color: {TESTO2}; margin-top: 4px; line-height: 1.45; }}
  .riassunto {{ background: {SFONDO_PANNELLO}; border: 1px solid {BORDO}; border-left: 3px solid {SABBIA};
      border-radius: 3px; padding: 12px 16px; font-size: 15px; line-height: 1.6; margin-bottom: 12px; }}
  .nota {{ font-size: 13.5px; color: {TESTO}; padding: 4px 4px 4px 4px; }}
  /* Barra dei periodi e scelta della data al centro */
  .st-key-periodo, .st-key-giorno_scelto, .st-key-gran {{ display: flex; justify-content: center; }}
  /* Riassunti: giudizio in evidenza, poi l'elenco */
  .nota-testa {{ font-size: 15px; font-weight: 600; color: {TESTO}; margin-bottom: 8px; line-height: 1.45; }}
  .giudizio {{ display: inline-block; font-size: 11.5px; font-weight: 700; padding: 2px 8px; border-radius: 10px;
      margin-right: 6px; vertical-align: 1px; text-transform: uppercase; letter-spacing: .03em; }}
  .giudizio.bene {{ background: rgba(127,191,122,.18); color: {VERDE}; }}
  .giudizio.medio {{ background: rgba(230,199,96,.18); color: {GIALLO}; }}
  .giudizio.male {{ background: rgba(224,102,102,.18); color: {ROSSO}; }}
  .nota-piccola {{ color: {TESTO2}; font-size: 12px; }}
  .st-key-periodo {{ align-self: center; margin-left: auto; margin-right: auto; }}
  /* Riquadri a cerchio: anello colorato e numero grande al centro */
  .cerchio-box {{ text-align: center; padding: 4px 0 8px 0; }}
  .cerchio-tit {{ font-size: 13.5px; font-weight: 600; color: {TESTO}; }}
  .cerchio-box .info .tip {{ left: 50%; right: auto; transform: translateX(-50%); }}
  .cerchio {{ width: 136px; height: 136px; border-radius: 50%; margin: 10px auto 8px auto;
      display: flex; align-items: center; justify-content: center; }}
  .cerchio-int {{ width: 114px; height: 114px; border-radius: 50%; background: {SFONDO_PAGINA};
      display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 6px; }}
  .cerchio-num {{ font-size: 30px; font-weight: 650; line-height: 1.05; font-variant-numeric: tabular-nums; }}
  .cerchio-unita {{ font-size: 12px; color: {TESTO2}; margin-top: 2px; }}
  .cerchio-sub {{ font-size: 11.5px; color: {TESTO2}; line-height: 1.45; padding: 0 4px; }}
  /* Grafici chiari color panna, con gli angoli arrotondati */
  [data-testid="stPlotlyChart"] {{ border-radius: 8px; overflow: hidden; }}
  .titolo-riga {{ font-size: 15px; font-weight: 650; color: {TESTO}; margin: 2px 0 8px 0; }}
  .titolo-riga .info .tip {{ width: 380px; }}
  /* Spiegazioni a scomparsa a sinistra dei grafici */
  [class*="st-key-pannello"] [data-testid="stExpander"] details {{ border: none; background: transparent; }}
  [class*="st-key-pannello"] [data-testid="stExpander"] summary {{ padding-left: 0; font-size: 13px; color: {TESTO2}; }}
  .spiega-nome {{ font-weight: 650; color: {TESTO}; margin-top: 10px; font-size: 13.5px; }}
  .spiega {{ font-size: 12.5px; color: {TESTO2}; line-height: 1.45; margin-top: 2px; }}
  .nota ul {{ margin: 0; padding-left: 18px; }} .nota li {{ margin-bottom: 4px; line-height: 1.45; }}
  .vuoto {{ color: {TESTO2}; font-size: 13px; padding: 70px 0; text-align: center; }}
  .barra {{ font-size: 12px; color: {TESTO2}; line-height: 1.55; margin-top: 2px; }}
  .avviso {{ color: {GIALLO}; }}
</style>
""", unsafe_allow_html=True)


# ======================================================================
# 2. CARICAMENTO DATI
# ======================================================================
def versione_db():
    """Data di modifica del database: quando cambia, la cache si svuota da sola."""
    return DB.stat().st_mtime if DB.exists() else 0


@st.cache_data(show_spinner=False, max_entries=20, ttl=ORE_CONSERVAZIONE_WEB * 3600)
def carica(percorso, versione):
    # "percorso" e "versione" (data di modifica del database) fanno da chiave della cache:
    # se cambiano, Streamlit rilegge i dati. (Non devono iniziare con "_", altrimenti verrebbero ignorati.)
    grezzi = db.tutto(percorso)
    # Giorni e notti in cui l'orologio non era indossato abbastanza diventano vuoti
    dati = metrics.solo_dati_validi(grezzi)
    dati["carichi"] = metrics.carichi(grezzi["attivita"])
    dati["grezzi"] = grezzi          # valori originali: servono nella vista di un giorno
    return dati


# ======================================================================
# PRIMO AVVIO: schermata della chiave API e caricamento dei dati
# ======================================================================
LOG_SYNC = DB.parent / "sync.log"

# Cosa stiamo scaricando, per la barra di avanzamento: (inizio %, fine %, descrizione)
FASI = {
    "storico": (0, 5, ("Cerco da quando esistono i tuoi dati", "Finding how far back your data goes")),
    "sonno": (5, 25, ("Sonno", "Sleep")),
    "hrv": (25, 40, ("HRV", "HRV")),
    "giornaliero": (40, 60, ("Battito, passi, stress e Body Battery", "Heart rate, steps, stress and Body Battery")),
    "vo2max": (60, 70, ("VO2 max", "VO2 max")),
    "attivita": (70, 100, ("Attività", "Activities")),
    "eta_fitness": (0, 100, ("Età fitness", "Fitness age")),
    "fit": (0, 100, ("Tempo di recupero dai file .FIT", "Recovery time from .FIT files")),
}


def selettore_lingua():
    st.segmented_control("Lingua / Language", ["it", "en"], key="lingua_scelta", label_visibility="collapsed",
                         format_func=lambda x: {"it": "Italiano", "en": "English"}[x])
    if not st.session_state.get("lingua_scelta"):   # se si deseleziona, resta la lingua precedente
        st.session_state["lingua_scelta"] = lingua.attuale()


def chiave_attuale():
    """La API key: sul sito resta solo nella memoria della visita, sul computer è nel file .env."""
    if WEB:
        return st.session_state.get("chiave_api")
    return os.getenv("GARMIN_API_KEY") or impostazioni.leggi().get("GARMIN_API_KEY")


def ambiente_sync():
    """Variabili per i processi di sync: chiave, database di questo visitatore e lingua scelta."""
    ambiente = {**os.environ, "GARMIN_API_KEY": chiave_attuale() or "", "GARMIN_DB": str(DB), "LINGUA": lingua.attuale()}
    if FUSO:
        ambiente["TZ"] = FUSO      # il sync usa il "giorno di oggi" di chi guarda, non quello del server
    return ambiente


def avvia_in_background(fase):
    """Lancia sync.py senza aspettarlo: continua anche mentre usi la dashboard."""
    LOG_SYNC.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_SYNC, "a", encoding="utf-8") as log:
        # Il processo resta staccato dalla dashboard: continua anche se chiudi la pagina
        staccato = ({"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP}
                    if os.name == "nt" else {"start_new_session": True})
        subprocess.Popen([sys.executable, "sync.py", "--fase", fase], stdout=log, stderr=subprocess.STDOUT,
                         env=ambiente_sync(), **staccato)


def leggi_meta_veloce(chiave):
    """Legge una voce dei meta senza caricare tutto il database."""
    if not DB.exists():
        return None
    try:
        with sqlite3.connect(DB, timeout=5) as conn:
            riga = conn.execute("SELECT valore FROM meta WHERE chiave=?", (chiave,)).fetchone()
        return riga[0] if riga else None
    except sqlite3.Error:
        return None


def percentuale(fase, n, totale):
    da, a, _ = FASI.get(fase, (0, 100, ("", "")))
    return int(da + (a - da) * (n / totale if totale else 0))


def descrizione(fase):
    return tr(*FASI.get(fase, (0, 0, (fase, fase)))[2])


def schermata_chiave():
    """Prima schermata: chiede la Garmin Personal API key, la verifica e la salva sul computer."""
    schermo = st.empty()      # tutta la schermata sta qui dentro: si cancella di colpo prima di cambiare pagina
    _, centro, _ = schermo.container().columns([1, 2, 1])
    with centro:
        st.write("")
        selettore_lingua()
        st.markdown(f"## {tr('Collega il tuo account Garmin', 'Connect your Garmin account')}")
        st.markdown(tr(
            "Per vedere i tuoi dati serve la tua **Garmin Connect Personal API key**. "
            "Se non ce l'hai, la ottieni dal programma "
            "[Garmin Connect Personal API](https://developer.garmin.com/gc-developer-program/personal/personal-api).",
            "To see your data you need your **Garmin Connect Personal API key**. "
            "If you don't have one, get it from the "
            "[Garmin Connect Personal API](https://developer.garmin.com/gc-developer-program/personal/personal-api) program."))
        with st.form("chiave"):
            chiave = st.text_input(tr("La tua API key", "Your API key"), type="password",
                                   placeholder=tr("Incolla qui la chiave", "Paste the key here"))
            inviata = st.form_submit_button(tr("Collega e scarica i miei dati", "Connect and download my data"),
                                            type="primary", width="stretch")
        if WEB:
            st.caption(tr(
                f"La chiave non viene salvata: resta solo in memoria finché questa pagina è aperta, e serve solo a "
                f"chiedere i tuoi dati a Garmin. I dati scaricati restano su questo sito solo per la visita e vengono "
                f"cancellati entro {ORE_CONSERVAZIONE_WEB} ore. Il programma legge i dati, non modifica niente sul tuo account.",
                f"The key is not saved: it stays in memory only while this page is open, and is used only to ask "
                f"Garmin for your data. Downloaded data stays on this site only for your visit and is deleted within "
                f"{ORE_CONSERVAZIONE_WEB} hours. The program reads your data, it does not change anything on your account."))
        else:
            st.caption(tr(
                "La chiave viene salvata solo su questo computer (nel file .env della cartella del programma) "
                "e viene inviata solo a Garmin. Il programma legge i dati, non modifica niente sul tuo account.",
                "The key is saved only on this computer (in the .env file in the program folder) and is sent only "
                "to Garmin. The program reads your data, it does not change anything on your account."))
        if inviata:
            with st.spinner(tr("Controllo la chiave con Garmin...", "Checking the key with Garmin...")):
                valida, messaggio = verifica_chiave(chiave)
            if valida:
                if WEB:
                    st.session_state["chiave_api"] = chiave.strip()     # solo in memoria
                else:
                    impostazioni.salva(GARMIN_API_KEY=chiave.strip(), LINGUA=lingua.attuale())
                schermo.empty()
                st.rerun()
            else:
                st.error(messaggio)


def schermata_caricamento():
    """Seconda schermata: scarica lo storico principale mostrando una barra di avanzamento.
    Le parti lente (età fitness e file .FIT) continuano poi in background."""
    schermo = st.empty()      # tutta la schermata sta qui dentro: si cancella di colpo prima di cambiare pagina
    _, centro, _ = schermo.container().columns([1, 2, 1])
    with centro:
        st.write("")
        st.markdown(f"## {tr('Sto scaricando i tuoi dati', 'Downloading your data')}")
        st.markdown(tr(
            "Scarico gli ultimi 60 giorni di sonno, HRV, battito, passi e attività. Bastano **pochi secondi**: "
            "la dashboard si apre da sola alla fine. Se poi scegli 3 mesi o 1 anno, scarico in quel momento il resto.",
            "I'm downloading the last 60 days of sleep, HRV, heart rate, steps and activities. It takes **a few seconds**: "
            "the dashboard opens by itself when it's done. If you then choose 3 months or 1 year, I'll download the rest."))
        barra = st.progress(0, text=tr("Avvio...", "Starting..."))
        dettagli = st.empty()

        if sync_in_corso(FILE_BLOCCO):
            # Un sync è già partito (per esempio da un'altra scheda): seguiamo il suo avanzamento
            while sync_in_corso(FILE_BLOCCO):
                valore = leggi_meta_veloce("progresso") or ""
                parti = valore.split("|")
                if len(parti) == 3:
                    fase, n, totale = parti[0], int(parti[1]), int(parti[2])
                    barra.progress(percentuale(fase, n, totale), text=descrizione(fase))
                time.sleep(2)
            schermo.empty()
            st.rerun()

        processo = subprocess.Popen([sys.executable, "sync.py", "--fase", "base"], stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True, bufsize=1, env=ambiente_sync())
        ultime = []
        for riga in processo.stdout:
            riga = riga.rstrip()
            if riga.startswith("@@PROGRESSO|"):
                _, fase, n, totale = riga.split("|")
                barra.progress(percentuale(fase, int(n), int(totale)),
                               text=f"{descrizione(fase)} ({n}/{totale})")
            elif riga.strip():
                ultime.append(riga)
                dettagli.caption(ultime[-1])
        processo.wait()
        if processo.returncode == 0:
            # Prima di aprire la dashboard prepariamo tutto quello che le serve (dettagli del giorno
            # e dati in memoria): così, finita la barra, compare subito senza un secondo caricamento.
            barra.progress(97, text=tr("Preparo la dashboard...", "Preparing the dashboard..."))
            try:
                with sqlite3.connect(DB, timeout=10) as conn:
                    ultimo = conn.execute("SELECT MAX(data) FROM (SELECT data FROM sonno UNION SELECT data FROM giornaliero)"
                                          " WHERE data <= ?", (oggi().isoformat(),)).fetchone()[0]
                if ultimo:
                    giorno.dati_giorno(DB, date.fromisoformat(ultimo), chiave_attuale())
                carica(str(DB), versione_db())      # dopo i dettagli del giorno, che modificano il database
            except Exception:
                pass                                # se qualcosa va storto, la dashboard li caricherà da sola
            if not WEB:
                # Età fitness e tempo di recupero (lenti) continuano in background.
                # Sul sito li saltiamo: la visita deve essere veloce.
                avvia_in_background("extra")
            barra.progress(100, text=tr("Fatto!", "Done!"))
            schermo.empty()
            st.rerun()
        else:
            st.error(tr("Il download si è fermato. Quello che è stato scaricato è salvato: premi 'Riprova' per continuare.",
                        "The download stopped. What was downloaded is saved: press 'Try again' to continue."))
            st.code("\n".join(ultime[-8:]), language=None)
            if st.button(tr("Riprova", "Try again"), type="primary"):
                schermo.empty()
                st.rerun()


# Se manca la chiave: prima schermata. Se mancano i dati: schermata di caricamento.
if not chiave_attuale():
    schermata_chiave()
    st.stop()
if not (leggi_meta_veloce("base_completata") or leggi_meta_veloce("ultimo_sync")):
    schermata_caricamento()
    st.stop()

VERSIONE = versione_db()
DATI = carica(str(DB), VERSIONE)
META = DATI["meta"]
lingua.imposta_unita(META.get("sistema_misura"))      # km o miglia, come su Garmin Connect


# ======================================================================
# 3. FUNZIONI DI AIUTO
# ======================================================================
def info(chiave):
    """Icona (i) con il fumetto al passaggio del mouse (usata nei riquadri in alto)."""
    # Gli "a capo" diventano <br>: un a capo vero spezzerebbe l'HTML dentro Streamlit
    testo = escape(glossario.tooltip(chiave)).replace("\n", "<br>")
    return f"<span class='info'>ⓘ<span class='tip'>{testo}</span></span>"


def nota(frasi):
    """Riassunto a parole accanto a un grafico (le frasi arrivano da riassunti.py).
    La prima frase è il giudizio e va in evidenza; le altre sono un elenco."""
    if frasi:
        testa, resto = frasi[0], frasi[1:]
        st.markdown(f"<div class='nota'><div class='nota-testa'>{testa}</div><ul>"
                    + "".join(f"<li>{f}</li>" for f in resto) + "</ul></div>", unsafe_allow_html=True)


# Dati che alcuni orologi non misurano: se non ce n'è nemmeno uno nel database, lo diciamo chiaramente
# invece di un generico "dati insufficienti". (tabella, colonna, messaggio italiano, messaggio inglese)
MAI_MISURATO = {
    "sonno": ("sonno", "totale_min", "Nessun sonno registrato: per averlo, indossa l'orologio anche di notte.",
              "No sleep recorded: to get it, wear the watch at night too."),
    "hrv": ("hrv", "media_notte_ms", "Il tuo orologio non misura l'HRV notturna (serve un modello con HRV Status).",
            "Your watch doesn't measure overnight HRV (a model with HRV Status is needed)."),
    "battito": ("giornaliero", "battito_riposo", "Nessun battito a riposo registrato.", "No resting heart rate recorded."),
    "bb": ("giornaliero", "bb_max", "Il tuo orologio non misura la Body Battery.", "Your watch doesn't measure Body Battery."),
    "carico": ("attivita", "carico", "Garmin non calcola il carico di allenamento per il tuo orologio o per le tue attività.",
               "Garmin doesn't calculate training load for your watch or your activities."),
    "vo2": ("forma", "vo2max", "Nessun VO2 max: Garmin lo calcola dopo corse all'aperto con GPS e battito "
            "(o uscite in bici con misuratore di potenza).",
            "No VO2 max: Garmin calculates it after outdoor runs with GPS and heart rate "
            "(or rides with a power meter)."),
    "passi": ("giornaliero", "passi", "Nessun dato di passi registrato.", "No step data recorded."),
}


def mai_misurato(chiave):
    tabella, colonna, _, _ = MAI_MISURATO[chiave]
    df = DATI["grezzi"][tabella]
    return df.empty or colonna not in df.columns or pd.to_numeric(df[colonna], errors="coerce").notna().sum() == 0


def vuoto(chiave=None):
    if chiave and mai_misurato(chiave):
        testo = tr(*MAI_MISURATO[chiave][2:])
    else:
        testo = tr("Dati insufficienti per questo periodo", "Not enough data for this period")
    st.markdown(f"<div class='vuoto'>{testo}</div>", unsafe_allow_html=True)


def ore_min(minuti):
    if minuti is None or pd.isna(minuti):
        return "—"
    m = round(minuti)
    return f"{m // 60}h{m % 60:02d}"


def passo(secondi):
    if secondi is None or pd.isna(secondi):
        return "—"
    s = round(secondi)
    return f"{s // 60}:{s % 60:02d}"


def media(serie):
    s = pd.to_numeric(serie, errors="coerce").dropna()
    return s.mean() if len(s) else None


def ritaglia(df, colonna, inizio, fine):
    """Una colonna di una tabella giornaliera, con tutti i giorni del periodo (NaN = buco)."""
    tutti = pd.date_range(inizio, fine, freq="D")
    if df.empty or colonna not in df.columns:
        return pd.Series(index=tutti, dtype=float)
    return pd.to_numeric(df[colonna].reindex(tutti), errors="coerce")


def raggruppa(serie, granularita):
    """Per la vista settimanale: media di ogni settimana (dal lunedì). Una settimana senza dati resta vuota."""
    if granularita == "giorno":
        return serie
    return serie.resample("W-MON", label="left", closed="left").mean()


def valore_giorno(tabella, colonna):
    """Valore originale di una colonna nel giorno scelto (vista 1 giorno)."""
    df = GREZZI[tabella]
    if df.empty or colonna not in df.columns or FINE not in df.index:
        return None
    v = df.loc[FINE, colonna]
    return None if pd.isna(v) else v


def riquadro(colonna, titolo, chiave, numero, colore, sotto, unita="", pieno=1.0):
    """Riquadro a cerchio: titolo con (i), anello colorato riempito per la frazione 'pieno' (0-1),
    numero grande al centro e sotto il confronto."""
    pieno = 1.0 if pieno is None or pd.isna(pieno) else max(0.0, min(1.0, float(pieno)))
    anello = f"conic-gradient({colore} {pieno * 360:.0f}deg, {BORDO} 0deg)"
    colonna.markdown(
        f"<div class='cerchio-box'><div class='cerchio-tit'>{escape(titolo)}{info(chiave)}</div>"
        f"<div class='cerchio' style='background:{anello}'><div class='cerchio-int'>"
        f"<div class='cerchio-num' style='color:{colore}'>{numero}</div>"
        + (f"<div class='cerchio-unita'>{unita}</div>" if unita else "")
        + f"</div></div><div class='cerchio-sub'>{sotto}</div></div>",
        unsafe_allow_html=True)


def figura(righe=1, altezze=None, orario=False):
    """Figura Plotly con lo stile scuro di Grafana. orario=True per i grafici di una sola giornata."""
    fig = make_subplots(rows=righe, cols=1, shared_xaxes=True, vertical_spacing=0.08, row_heights=altezze) \
        if righe > 1 else go.Figure()
    fig.update_layout(
        height=320 if righe == 1 else 380, margin=dict(l=12, r=12, t=12, b=24),
        paper_bgcolor=PANNA_FONDO, plot_bgcolor=PANNA, font=dict(color=G_TESTO, size=11), hovermode="x unified",
        legend=dict(orientation="h", y=-0.12, yanchor="top", x=0, font=dict(size=11, color=G_TESTO), bgcolor="rgba(0,0,0,0)"),
        hoverlabel=dict(bgcolor="#ffffff", bordercolor="#d8cfbb", font=dict(color="#222222")),
        bargap=0.25,
    )
    fig.update_xaxes(tickformat="%H:%M" if orario else FORMATO_DATA,
                     hoverformat="%H:%M" if orario else FORMATO_DATA_LUNGO)
    fig.update_xaxes(gridcolor=PANNA_GRIGLIA, linecolor=PANNA_GRIGLIA, zeroline=False, showspikes=True, spikecolor="#9a917e",
                     spikethickness=1, spikedash="dot", spikemode="across")
    fig.update_yaxes(gridcolor=PANNA_GRIGLIA, linecolor=PANNA_GRIGLIA, zeroline=False, automargin=True)
    return fig


def mostra(fig):
    # theme=None: senza, Streamlit applicherebbe il suo tema scuro (testo chiaro, invisibile sul color panna)
    st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False})


def linea(nome, serie, colore, formato_hover, larghezza=2, tratteggio=None, punti=False):
    """Linea in cui i giorni mancanti restano buchi (connectgaps=False)."""
    return go.Scatter(x=serie.index, y=serie.values, name=nome, mode="lines+markers" if punti else "lines",
                      marker=dict(size=4), connectgaps=False, line=dict(color=colore, width=larghezza, dash=tratteggio),
                      hovertemplate=f"{formato_hover}<extra>{nome}</extra>")


def riga(chiave, titolo, termini):
    """Una riga a tutta larghezza per ogni grafico:
    a sinistra il titolo e una voce "Spiegazioni" che si apre con un clic, al centro il grafico,
    a destra il riassunto. Restituisce le colonne (centro, destra)."""
    contenitore = st.container(border=True, key=f"pannello_{chiave}")
    with contenitore:
        # Titolo con la (i): passandoci sopra compaiono le spiegazioni brevi dei termini del grafico
        testo = escape(glossario.tooltip_elenco(termini)).replace("\n", "<br><br>")
        st.markdown(f"<div class='titolo-riga'>{escape(titolo)}"
                    f"<span class='info'>ⓘ<span class='tip'>{testo}</span></span></div>", unsafe_allow_html=True)
        centro, destra = st.columns([3, 2], gap="medium")
    return centro, destra


def ora_locale(ms, scarto):
    """Da millisecondi GMT (come li dà Garmin) a ora locale."""
    return pd.to_datetime(ms, unit="ms") + scarto


def scarto_orario(record):
    """Differenza tra ora locale e GMT, ricavata dai campi startTimestampLocal/GMT di Garmin."""
    try:
        return pd.Timestamp(record["startTimestampLocal"]) - pd.Timestamp(record["startTimestampGMT"])
    except (KeyError, TypeError, ValueError):
        return pd.Timedelta(0)


# ======================================================================
# 4. BARRA IN ALTO
# ======================================================================
t1, t2, t3, t4 = st.columns([5.2, 1.3, 1.1, 1.4], vertical_alignment="center")
with t1:
    st.markdown(f"<h3 style='margin:0'>{tr('Il mio Garmin', 'My Garmin')}</h3>", unsafe_allow_html=True)
    area_informazioni = st.empty()      # riempita più sotto (ultimo aggiornamento, avvisi)

SYNC_ATTIVO = sync_in_corso(FILE_BLOCCO)
with t2:
    aggiorna = st.button(tr("Aggiorna dati", "Refresh data"), width="stretch", disabled=SYNC_ATTIVO,
                         help=tr("Un download è già in corso", "A download is already running") if SYNC_ATTIVO else None)

with t4:
    with st.popover(tr("Impostazioni", "Settings"), width="stretch"):
        st.markdown(f"**{tr('Lingua', 'Language')}**")
        selettore_lingua()
        st.divider()
        if WEB:
            # Sul sito: "Esci" dimentica la chiave e cancella subito i dati di questa visita.
            # (Niente "Chiudi l'applicazione": spegnerebbe il sito per tutti.)
            st.caption(tr("La chiave e i dati di questa visita vengono dimenticati quando esci "
                          f"(e comunque entro {ORE_CONSERVAZIONE_WEB} ore).",
                          "The key and the data of this visit are forgotten when you log out "
                          f"(and anyway within {ORE_CONSERVAZIONE_WEB} hours)."))
            if st.button(tr("Esci e cancella i miei dati", "Log out and delete my data"), width="stretch",
                         disabled=SYNC_ATTIVO):
                shutil.rmtree(DB.parent, ignore_errors=True)
                st.session_state.clear()
                st.rerun()
        else:
            st.markdown(f"**{tr('Account Garmin', 'Garmin account')}**")
            cancella = st.checkbox(tr("Cancella anche i dati scaricati su questo computer",
                                      "Also delete the data downloaded on this computer"),
                                   help=tr("Da fare se colleghi un account diverso.", "Do this if you connect a different account."))
            if st.button(tr("Cambia API key", "Change API key"), width="stretch", disabled=SYNC_ATTIVO):
                impostazioni.rimuovi_chiave()
                if cancella:
                    DB.unlink(missing_ok=True)
                    for f in (DB.parent / "fit").glob("*.fit"):
                        f.unlink()
                st.rerun()
            st.divider()
            if st.button(tr("Chiudi l'applicazione", "Quit the application"), width="stretch"):
                st.success(tr("Applicazione chiusa: puoi chiudere questa scheda del browser.",
                              "Application closed: you can close this browser tab."))
                # Ferma il server dopo un secondo (il tempo di mostrare il messaggio)
                threading.Timer(1.0, lambda: os.kill(os.getpid(), signal.SIGTERM)).start()

OGGI = oggi()
COPERTURA = pd.Timestamp(META.get("copertura_dal") or META.get("primo_giorno_giornaliero") or OGGI.isoformat())
# Giorno più recente con dati (di solito oggi, se i dati sono aggiornati): è quello mostrato all'apertura
_ultimi = [df.index.max() for df in (DATI["grezzi"]["sonno"], DATI["grezzi"]["giornaliero"]) if not df.empty]
ULTIMO_GIORNO_DATI = min(max(_ultimi), pd.Timestamp(OGGI)) if _ultimi else pd.Timestamp(OGGI)

st.write("")
GIORNI = st.segmented_control(tr("Periodo", "Period"), PERIODI, default=1, format_func=nome_periodo, key="periodo",
                              label_visibility="collapsed") or 1
_, p2, _ = st.columns([2, 1.1, 2])
with p2:
    GRAN = "giorno"
    if GIORNI == 1:
        GIORNO_SCELTO = st.date_input(tr("Giorno", "Day"), value=ULTIMO_GIORNO_DATI.date(), max_value=OGGI,
                                      label_visibility="collapsed", key="giorno_scelto",
                                      format="DD/MM/YYYY" if lingua.attuale() == "it" else "MM/DD/YYYY")
    elif GIORNI == 90:
        GRAN = st.radio(tr("Raggruppa per", "Group by"), ["giorno", "settimana"], horizontal=True, key="gran",
                        label_visibility="collapsed",
                        format_func=lambda g: {"giorno": tr("per giorno", "by day"), "settimana": tr("per settimana", "by week")}[g])
    elif GIORNI == 365:
        GRAN = "settimana"

FINE = pd.Timestamp(GIORNO_SCELTO) if GIORNI == 1 else pd.Timestamp(OGGI)
INIZIO = FINE - pd.Timedelta(days=GIORNI - 1)
PREC_FINE, PREC_INIZIO = INIZIO - pd.Timedelta(days=1), INIZIO - pd.Timedelta(days=GIORNI)
if lingua.attuale() == "en":
    FORMATO_DATA = "%m/%d" if GIORNI <= 90 else "%m/%Y"
    FORMATO_DATA_LUNGO = "%m/%d/%Y"
else:
    FORMATO_DATA = "%d/%m" if GIORNI <= 90 else "%m/%Y"
    FORMATO_DATA_LUNGO = "%d/%m/%Y"

# Servono dati dal periodo precedente (per i confronti) e 28 giorni prima dell'inizio (carico cronico)
NECESSARIO_DAL = min(PREC_INIZIO, INIZIO - pd.Timedelta(days=28))

with area_informazioni.container():
    ultimo_sync = META.get("ultimo_sync")
    ultimo_sync = data_estesa(pd.Timestamp(ultimo_sync), con_ora=True) if ultimo_sync else tr("mai", "never")
    testo = (f"{tr('Ultimo aggiornamento', 'Last update')}: <b>{ultimo_sync}</b> · "
             f"{tr('Dati scaricati dal', 'Data downloaded from')}: <b>{data_estesa(COPERTURA)}</b>")
    primo_dato = DATI["grezzi"]["giornaliero"].index.min() if not DATI["grezzi"]["giornaliero"].empty else None
    if primo_dato is not None and INIZIO < primo_dato and COPERTURA <= NECESSARIO_DAL:
        disponibili = max(0, (FINE - primo_dato).days + 1)
        testo += "<br><span class='avviso'>" + tr(f"Il tuo orologio ha dati per {disponibili} giorni su {GIORNI}",
                                                   f"Your watch has data for {disponibili} of {GIORNI} days") + "</span>"
    esclusi_periodo = [d for d in DATI["esclusi_giorni"] if INIZIO <= d < pd.Timestamp(OGGI)]
    if esclusi_periodo and GIORNI > 1:
        testo += "<br>" + tr(f"Giorni esclusi nel periodo: {len(esclusi_periodo)}",
                             f"Excluded days in this period: {len(esclusi_periodo)}") + info("orologio_indossato")
    if ULTIMO_GIORNO_DATI < pd.Timestamp(OGGI) and not SYNC_ATTIVO:
        testo += "<br><span style='color:" + TESTO + "'>" + tr(f"Ultimi dati: {data_estesa(ULTIMO_GIORNO_DATI)}. "
                                                   "Premi Aggiorna dati per scaricare quelli di oggi.",
                                                   f"Latest data: {data_estesa(ULTIMO_GIORNO_DATI)}. "
                                                   "Press Refresh data to download today's.") + "</span>"
    if SYNC_ATTIVO:
        parti = (leggi_meta_veloce("progresso") or "").split("|")
        if len(parti) == 3:
            testo += ("<br><span class='avviso'>" + tr("Download in background", "Downloading in background")
                      + f": {descrizione(parti[0]).lower()} {parti[1]}/{parti[2]}. "
                      + tr("Ricarica la pagina per vedere i nuovi dati.", "Reload the page to see new data.") + "</span>")
    st.markdown(f"<div class='barra'>{testo}</div>", unsafe_allow_html=True)

with t3:
    with st.popover(tr("Esporta", "Export"), width="stretch"):
        st.caption(tr(f"Dati del periodo selezionato ({nome_periodo(GIORNI)})",
                      f"Data for the selected period ({nome_periodo(GIORNI)})"))
        formato = st.radio(tr("Formato", "Format"), ["xlsx", "csv", "json"], key="formato",
                           format_func=lambda f: {"xlsx": "Excel (.xlsx)", "csv": "CSV (ZIP)", "json": "JSON"}[f])
        if st.button(tr("Prepara il file", "Prepare file"), width="stretch"):
            with st.spinner(tr("Preparo il file...", "Preparing file...")):
                st.session_state["file_export"] = export.esporta(GIORNI, formato, db.tutto(DB), FINE.date())
        if "file_export" in st.session_state:
            nome_f, contenuto = st.session_state["file_export"]
            st.download_button(tr(f"Scarica {nome_f}", f"Download {nome_f}"), contenuto, file_name=nome_f, width="stretch")


def esegui_sync(argomenti, titolo):
    """Lancia sync.py mostrando una barra di avanzamento. True se è andato tutto bene."""
    with st.status(titolo, expanded=True) as stato:
        barra = st.progress(0)
        riquadro_log = st.empty()
        righe = []
        processo = subprocess.Popen([sys.executable, "sync.py", *argomenti], stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True, bufsize=1, env=ambiente_sync())
        for r in processo.stdout:
            r = r.rstrip()
            if r.startswith("@@PROGRESSO|"):
                _, fase, n, totale = r.split("|")
                barra.progress(min(100, percentuale(fase, int(n), int(totale))), text=f"{descrizione(fase)} ({n}/{totale})")
            elif r.strip():
                righe.append(r)
                riquadro_log.caption(righe[-1])
        processo.wait()
        if processo.returncode == 0:
            stato.update(label=tr("Dati aggiornati", "Data updated"), state="complete", expanded=False)
            return True
        stato.update(label=tr("Il download si è fermato: leggi il messaggio qui sotto",
                              "The download stopped: read the message below"), state="error")
        st.code("\n".join(righe[-8:]), language=None)
        return False


if aggiorna:
    # Sul sito solo la fase base (veloce); sul computer tutto
    if esegui_sync(["--fase", "base" if WEB else "tutto"], tr("Aggiorno i dati...", "Updating data...")):
        st.session_state.pop("file_export", None)
        st.rerun()

# Periodo più lungo di quello scaricato (es. 3 mesi o 1 anno): scarichiamo adesso quello che manca
if NECESSARIO_DAL < COPERTURA and not SYNC_ATTIVO:
    if esegui_sync(["--fase", "base", "--dal", NECESSARIO_DAL.date().isoformat()],
                   tr(f"Scarico i dati per la vista {nome_periodo(GIORNI)}: serve solo la prima volta...",
                      f"Downloading data for the {nome_periodo(GIORNI)} view: only needed the first time...")):
        if not WEB:
            avvia_in_background("extra")      # età fitness e tempo di recupero del nuovo periodo
        st.rerun()
    st.stop()


# ======================================================================
# 5. RIASSUNTO E RIQUADRI
# ======================================================================
sonno, hrv, gio, forma, att = DATI["sonno"], DATI["hrv"], DATI["giornaliero"], DATI["forma"], DATI["attivita"]
GREZZI = DATI["grezzi"]
carichi = DATI["carichi"]
PERIODO = riassunti.Periodo(DATI, INIZIO, FINE, PREC_INIZIO, PREC_FINE, GIORNI, GREZZI, pd.Timestamp(OGGI))
SETTE_PRIMA = (FINE - pd.Timedelta(days=7), FINE - pd.Timedelta(days=1))

# Dati della singola giornata (battito ogni 2 minuti, HRV della notte, Body Battery)
INTRADAY = {}
if GIORNI == 1:
    with st.spinner(tr("Carico i dettagli della giornata...", "Loading the day's details...")):
        try:
            INTRADAY = giorno.dati_giorno(DB, FINE.date(), chiave_attuale())
        except Exception:
            INTRADAY = {}


def ora_e_prima(tabella, colonna, ultimo=False):
    """Valore attuale e di riferimento per i riquadri:
    - vista 1 giorno: valore del giorno e media dei 7 giorni prima;
    - altre viste: media del periodo e del periodo precedente (ultimo=True: ultimo valore invece della media)."""
    df = DATI[tabella]
    if GIORNI == 1:
        attuale = valore_giorno(tabella, colonna)
        if ultimo and attuale is None:
            prima_ora = ritaglia(df, colonna, FINE - pd.Timedelta(days=60), FINE).dropna()
            attuale = prima_ora.iloc[-1] if len(prima_ora) else None
        return attuale, media(ritaglia(df, colonna, *SETTE_PRIMA))
    adesso, prima = ritaglia(df, colonna, INIZIO, FINE).dropna(), ritaglia(df, colonna, PREC_INIZIO, PREC_FINE).dropna()
    if ultimo:
        return (adesso.iloc[-1] if len(adesso) else None), (prima.iloc[-1] if len(prima) else None)
    return media(adesso), media(prima)


sonno_ora, sonno_prima = ora_e_prima("sonno", "totale_min")
punti_ora, punti_prima = ora_e_prima("sonno", "punteggio")
hrv_ora, hrv_prima = ora_e_prima("hrv", "media_notte_ms")
rhr_ora, rhr_prima = ora_e_prima("giornaliero", "battito_riposo")
vo2_ora, vo2_prima = ora_e_prima("forma", "vo2max", ultimo=True)
att_periodo = att[(att["data"] >= INIZIO) & (att["data"] <= FINE) & (att["plausibile"] == 1)]
corse = att_periodo[att_periodo["tipo"].str.contains("running", na=False)]
stato_oggi = metrics.stato_forma(carichi, forma, FINE)

# --- Riquadri a cerchio ---
k = st.columns(6)
s = stato_oggi
if s["stato"]:
    # Lo stato di forma è una parola: lo mettiamo al centro, un po' più piccolo dei numeri
    riquadro(k[0], tr("Stato di forma", "Training state"), "stato_forma",
             f"<span style='font-size:13.5px;line-height:1.25;display:block;word-break:break-word'>{metrics.etichetta(s['stato'])}</span>",
             metrics.COLORE_STATO.get(s["stato"], TESTO),
             f"ACWR {num(s['acwr'], 2)} ({metrics.etichetta(s['zona']).lower()})<br>"
             + tr(f"VO2 max ultime 4 settimane: {metrics.etichetta(s['tendenza'])}",
                  f"VO2 max last 4 weeks: {metrics.etichetta(s['tendenza'])}"))
else:
    riquadro(k[0], tr("Stato di forma", "Training state"), "stato_forma", "—", GRIGIO, s["motivo"])

# Sotto ogni cerchio non un confronto, ma un'informazione utile per leggere il numero
if GIORNI == 1:
    fabbisogno = valore_giorno("sonno", "fabbisogno_min")
else:
    fabbisogno = media(ritaglia(sonno, "fabbisogno_min", INIZIO, FINE))
colore_sonno = GRIGIO if sonno_ora is None else (VERDE if sonno_ora >= 420 else GIALLO if sonno_ora >= 360 else ROSSO)
riquadro(k[1], tr("Sonno", "Sleep") if GIORNI == 1 else tr("Sonno medio", "Average sleep"), "fabbisogno_sonno",
         ore_min(sonno_ora), colore_sonno,
         (tr("Consigliato da Garmin", "Recommended by Garmin") + f": <b>{ore_min(fabbisogno)}</b>") if fabbisogno
         else tr("Per un adulto: almeno 7 ore", "For an adult: at least 7 hours"),
         unita=tr("a notte", "per night") if GIORNI > 1 else "",
         pieno=(sonno_ora or 0) / (fabbisogno or 480))

colore_punti = GRIGIO if punti_ora is None else (VERDE if punti_ora >= 80 else GIALLO if punti_ora >= 60 else ROSSO)
riquadro(k[2], tr("Punteggio sonno", "Sleep score"), "punteggio_sonno", num(punti_ora), colore_punti,
         tr("Buono da 80, ottimo da 90", "Good from 80, excellent from 90"),
         unita=tr("su 100", "out of 100"), pieno=(punti_ora or 0) / 100)

ultima_base = hrv.loc[:FINE].dropna(subset=["baseline_bassa_ms"]).tail(1)
bassa = ultima_base["baseline_bassa_ms"].iloc[0] if len(ultima_base) else None
alta = ultima_base["baseline_alta_ms"].iloc[0] if len(ultima_base) else None
colore_hrv = GRIGIO if hrv_ora is None or bassa is None else (VERDE if hrv_ora >= bassa else GIALLO if hrv_ora >= bassa * 0.9 else ROSSO)
riquadro(k[3], "HRV" if GIORNI == 1 else tr("HRV medio", "Average HRV"), "hrv", num(hrv_ora), colore_hrv,
         (tr("La tua fascia normale", "Your normal range") + f": <b>{num(bassa)}–{num(alta)} ms</b>") if bassa
         else tr("Più alta del tuo solito = più riposato", "Higher than your usual = more rested"),
         unita="ms", pieno=(hrv_ora or 0) / alta if alta else 1)

if GIORNI == 1:
    sotto_battito = tr("Più basso = più riposato", "Lower = more rested")
else:
    minimo = ritaglia(gio, "battito_riposo", INIZIO, FINE).min()
    sotto_battito = (tr("Il più basso del periodo", "Lowest in the period") + f": <b>{num(minimo)} bpm</b>") if pd.notna(minimo) \
        else tr("Più basso = più riposato", "Lower = more rested")
riquadro(k[4], tr("Battito a riposo", "Resting heart rate"), "battito_riposo", num(rhr_ora), ROSSO if rhr_ora else GRIGIO,
         sotto_battito, unita="bpm")

eta = forma[["eta_fitness"]].loc[:FINE].dropna() if not forma.empty else pd.DataFrame()
riquadro(k[5], "VO2 max", "vo2max", num(vo2_ora, 1), BLU_CERCHIO if vo2_ora else GRIGIO,
         (tr("Età fitness", "Fitness age") + f": <b>{num(eta['eta_fitness'].iloc[-1], 1)} " + tr("anni", "years") + "</b>")
         if len(eta) else tr("Più alto = più in forma", "Higher = fitter"),
         unita="ml/kg/min")

st.write("")


# ======================================================================
# 6. GRAFICI: una riga per grafico (spiegazioni | grafico | riassunto)
# ======================================================================
GIORNI_PERIODO = pd.date_range(INIZIO, FINE)
UN_GIORNO = GIORNI == 1

# --- 1. Sonno ---
centro, destra = riga("sonno", tr("Sonno", "Sleep"),
                      ["punteggio_sonno", "sonno_profondo", "sonno_leggero", "sonno_rem", "sonno_sveglio", "fabbisogno_sonno"])
FASI_SONNO = [(tr("Profondo", "Deep"), "profondo_min", "#2A5DB0"), (tr("Leggero", "Light"), "leggero_min", G_AZZURRO),
              ("REM", "rem_min", G_VIOLA), (tr("Sveglio", "Awake"), "sveglio_min", G_ARANCIO)]
with centro:
    if UN_GIORNO:
        if valore_giorno("sonno", "totale_min") is None:
            vuoto("sonno")
        else:
            # Una barra orizzontale divisa nelle fasi della notte
            fig = figura()
            for nome, col, colore in FASI_SONNO:
                minuti = valore_giorno("sonno", col) or 0
                fig.add_trace(go.Bar(y=[tr("Notte", "Night")], x=[minuti / 60], name=f"{nome} {ore_min(minuti)}",
                                     orientation="h", marker_color=colore, hovertemplate=f"{nome}: {ore_min(minuti)}<extra></extra>"))
            fabb = valore_giorno("sonno", "fabbisogno_min")
            if fabb:
                fig.add_vline(x=fabb / 60, line_dash="dot", line_color=G_GRIGIO,
                              annotation_text=tr(f"fabbisogno {ore_min(fabb)}", f"need {ore_min(fabb)}"),
                              annotation_font_color=G_GRIGIO)
            fig.update_layout(barmode="stack", height=230, hovermode="closest")
            fig.update_yaxes(showticklabels=False)
            fig.update_xaxes(title_text=tr("ore", "hours"), tickformat=None, showspikes=False)
            mostra(fig)
    else:
        totale = raggruppa(ritaglia(sonno, "totale_min", INIZIO, FINE), GRAN)
        punteggio = raggruppa(ritaglia(sonno, "punteggio", INIZIO, FINE), GRAN)
        con_punteggio = punteggio.notna().sum() >= 2     # alcuni orologi non danno il punteggio del sonno
        if totale.notna().sum() < 2:
            vuoto("sonno")
        else:
            fig = figura(2, [0.68, 0.32]) if con_punteggio else figura()
            dove = dict(row=1, col=1) if con_punteggio else {}
            for nome, col, colore in FASI_SONNO:
                ore_fase = raggruppa(ritaglia(sonno, col, INIZIO, FINE), GRAN) / 60
                if ore_fase.fillna(0).sum() == 0:
                    continue                             # fase non misurata da questo orologio (es. REM)
                fig.add_trace(go.Bar(x=ore_fase.index, y=ore_fase.values, name=nome, marker_color=colore,
                                     hovertemplate=f"%{{y:.1f}} h<extra>{nome}</extra>"), **dove)
            fabb = raggruppa(ritaglia(sonno, "fabbisogno_min", INIZIO, FINE), GRAN) / 60
            if fabb.notna().any():
                fig.add_trace(linea(tr("Fabbisogno", "Sleep need"), fabb, G_GRIGIO, "%{y:.1f} h", 1.5, "dot"), **dove)
            fig.update_layout(barmode="stack")
            if con_punteggio:
                fig.add_trace(linea(tr("Punteggio", "Score"), punteggio, G_VERDE, "%{y:.0f}/100", punti=True), row=2, col=1)
                fig.update_yaxes(title_text=tr("ore", "hours"), row=1, col=1, title_font=dict(size=11))
                fig.update_yaxes(title_text=tr("punteggio", "score"), range=[30, 100], row=2, col=1, title_font=dict(size=11))
            else:
                fig.update_yaxes(title_text=tr("ore", "hours"), title_font=dict(size=11))
            mostra(fig)
with destra:
    if not mai_misurato("sonno"):
        nota(riassunti.sonno_giorno(PERIODO) if UN_GIORNO else riassunti.sonno(PERIODO))

# --- 2. HRV ---
centro, destra = riga("hrv", tr("HRV notturna", "Overnight HRV"), ["hrv", "baseline"])
with centro:
    if UN_GIORNO:
        h = INTRADAY.get("hrv") or {}
        letture = h.get("hrvReadings") or []
        if len(letture) < 2:
            vuoto("hrv")
        else:
            serie_hrv = pd.Series([x["hrvValue"] for x in letture], index=pd.to_datetime([x["readingTimeLocal"] for x in letture]))
            fig = figura(orario=True)
            base = (h.get("hrvSummary") or {}).get("baseline") or {}
            if base.get("balancedLow"):
                fig.add_hrect(y0=base["balancedLow"], y1=base["balancedUpper"], fillcolor=G_VERDE, opacity=0.12, line_width=0,
                              annotation_text=tr("fascia normale", "normal range"), annotation_font_color=G_GRIGIO)
            fig.add_trace(linea(tr("HRV ogni 5 minuti", "HRV every 5 minutes"), serie_hrv, G_VERDE, "%{y:.0f} ms", punti=True))
            fig.update_yaxes(title_text="ms", title_font=dict(size=11))
            mostra(fig)
    else:
        valori = raggruppa(ritaglia(hrv, "media_notte_ms", INIZIO, FINE), GRAN)
        if valori.notna().sum() < 2:
            vuoto("hrv")
        else:
            bassa_s = raggruppa(ritaglia(hrv, "baseline_bassa_ms", INIZIO, FINE), GRAN)
            alta_s = raggruppa(ritaglia(hrv, "baseline_alta_ms", INIZIO, FINE), GRAN)
            fig = figura()
            # Fascia della baseline: prima il limite basso (invisibile), poi l'alto riempito fino al basso
            fig.add_trace(go.Scatter(x=bassa_s.index, y=bassa_s.values, mode="lines", line=dict(width=0),
                                     showlegend=False, hoverinfo="skip", connectgaps=False))
            fig.add_trace(go.Scatter(x=alta_s.index, y=alta_s.values, mode="lines", line=dict(width=0), name="Baseline",
                                     fill="tonexty", fillcolor="rgba(46,139,78,0.15)", hoverinfo="skip", connectgaps=False))
            fig.add_trace(linea(tr("HRV della notte", "Overnight HRV"), valori, G_VERDE, "%{y:.0f} ms", punti=True))
            fig.update_yaxes(title_text="ms", title_font=dict(size=11))
            mostra(fig)
with destra:
    if not mai_misurato("hrv"):
        nota(riassunti.hrv_giorno(PERIODO, INTRADAY) if UN_GIORNO else riassunti.hrv(PERIODO))

# --- 3. Battito ---
centro, destra = riga("battito", tr("Battito cardiaco", "Heart rate"), ["battito_riposo"])
with centro:
    if UN_GIORNO:
        fc = INTRADAY.get("battito") or {}
        punti_fc = [x for x in (fc.get("heartRateValues") or []) if x[1] is not None]
        if len(punti_fc) < 2:
            vuoto("battito")
        else:
            scarto = scarto_orario(fc)
            serie_fc = pd.Series([x[1] for x in punti_fc], index=ora_locale([x[0] for x in punti_fc], scarto))
            fig = figura(orario=True)
            fig.add_trace(linea(tr("Battito ogni 2 minuti", "Heart rate every 2 minutes"), serie_fc, G_ROSSO, "%{y:.0f} bpm", 1.5))
            if fc.get("restingHeartRate"):
                fig.add_hline(y=fc["restingHeartRate"], line_dash="dot", line_color=G_GRIGIO,
                              annotation_text=tr(f"a riposo {fc['restingHeartRate']}", f"resting {fc['restingHeartRate']}"),
                              annotation_font_color=G_GRIGIO)
            fig.update_yaxes(title_text="bpm", title_font=dict(size=11))
            mostra(fig)
    else:
        valori = raggruppa(ritaglia(gio, "battito_riposo", INIZIO, FINE), GRAN)
        if valori.notna().sum() < 2:
            vuoto("battito")
        else:
            fig = figura()
            fig.add_trace(linea(tr("Battito a riposo", "Resting heart rate"), valori, G_ROSSO, "%{y:.0f} bpm", punti=True))
            fig.update_yaxes(title_text="bpm", title_font=dict(size=11))
            mostra(fig)
with destra:
    if not mai_misurato("battito"):
        nota(riassunti.battito_giorno(PERIODO, INTRADAY) if UN_GIORNO else riassunti.battito(PERIODO))

# --- 4. Body Battery e stress ---
centro, destra = riga("bb", tr("Body Battery e stress", "Body Battery and stress"), ["body_battery", "stress"])
with centro:
    if UN_GIORNO:
        bb = INTRADAY.get("body_battery") or {}
        punti_bb = [x for x in (bb.get("bodyBatteryValuesArray") or []) if x[1] is not None]
        if len(punti_bb) < 2:
            vuoto("bb")
        else:
            scarto = scarto_orario(bb)
            serie_bb = pd.Series([x[1] for x in punti_bb], index=ora_locale([x[0] for x in punti_bb], scarto))
            fig = figura(orario=True)
            fig.add_trace(go.Scatter(x=serie_bb.index, y=serie_bb.values, name="Body Battery", mode="lines+markers",
                                     line=dict(color=G_VERDE, width=2), marker=dict(size=7),
                                     fill="tozeroy", fillcolor="rgba(46,139,78,0.14)", hovertemplate="%{y:.0f}<extra>Body Battery</extra>"))
            fig.update_yaxes(range=[0, 100], title_text="0–100", title_font=dict(size=11))
            mostra(fig)
            st.caption(tr("Garmin fornisce solo i punti chiave della giornata, non la curva completa.",
                          "Garmin only provides the key points of the day, not the full curve."))
    else:
        bb_max = raggruppa(ritaglia(gio, "bb_max", INIZIO, FINE), GRAN)
        if bb_max.notna().sum() < 2:
            vuoto("bb")
        else:
            fig = figura()
            fig.add_trace(linea("Body Battery max", bb_max, G_VERDE, "%{y:.0f}"))
            fig.add_trace(linea("Body Battery min", raggruppa(ritaglia(gio, "bb_min", INIZIO, FINE), GRAN), G_VERDE, "%{y:.0f}", 1.5, "dot"))
            fig.add_trace(linea(tr("Stress medio", "Average stress"), raggruppa(ritaglia(gio, "stress_medio", INIZIO, FINE), GRAN),
                                G_ARANCIO, "%{y:.0f}"))
            fig.update_yaxes(range=[0, 100], title_text="0–100", title_font=dict(size=11))
            mostra(fig)
with destra:
    if not mai_misurato("bb"):
        nota(riassunti.body_battery_stress_giorno(PERIODO, INTRADAY) if UN_GIORNO else riassunti.body_battery_stress(PERIODO))

# --- 5. Carico (nella vista di un giorno: gli ultimi 30 giorni, per avere un contesto) ---
centro, destra = riga("carico", tr("Carico di allenamento", "Training load"), ["carico", "carico_acuto", "carico_cronico", "acwr"])
DA_CARICO = FINE - pd.Timedelta(days=29) if UN_GIORNO else INIZIO
GIORNI_CARICO = pd.date_range(DA_CARICO, FINE)
GRAN_CARICO = "giorno" if UN_GIORNO else GRAN
with centro:
    acwr = raggruppa(carichi["acwr"].reindex(GIORNI_CARICO), GRAN_CARICO) if not carichi.empty else pd.Series(dtype=float)
    if acwr.notna().sum() < 2:
        vuoto("carico")
    else:
        fig = figura(2, [0.55, 0.45])
        giornaliero = raggruppa(carichi["carico"].reindex(GIORNI_CARICO), GRAN_CARICO)
        fig.add_trace(go.Bar(x=giornaliero.index, y=giornaliero.values, name=tr("Carico del giorno", "Daily load"),
                             marker_color="rgba(120,112,95,0.35)", hovertemplate="%{y:.0f}<extra></extra>"), row=1, col=1)
        fig.add_trace(linea(tr("Acuto (7 gg)", "Acute (7 d)"), raggruppa(carichi["acuto"].reindex(GIORNI_CARICO), GRAN_CARICO), G_BLU, "%{y:.0f}"), row=1, col=1)
        fig.add_trace(linea(tr("Cronico (28 gg)", "Chronic (28 d)"), raggruppa(carichi["cronico"].reindex(GIORNI_CARICO), GRAN_CARICO), G_VIOLA, "%{y:.0f}"), row=1, col=1)
        minimo = 0
        for limite, nome, colore in metrics.ZONE_ACWR:
            fig.add_hrect(y0=minimo, y1=min(limite, 2.2), fillcolor=colore, opacity=0.12, line_width=0, row=2, col=1)
            minimo = limite
        fig.add_trace(linea("ACWR", acwr, G_TESTO, "%{y:.2f}"), row=2, col=1)
        fig.update_yaxes(title_text=tr("carico", "load"), row=1, col=1, title_font=dict(size=11))
        fig.update_yaxes(title_text="ACWR", range=[0, 2.2], row=2, col=1, title_font=dict(size=11))
        mostra(fig)
        st.caption(tr("Sfondo dell'ACWR: blu = in calo, verde = produttivo, giallo = attenzione, rosso = sovraccarico",
                      "ACWR background: blue = detraining, green = productive, yellow = caution, red = overload"))
with destra:
    if not mai_misurato("carico"):
        nota(riassunti.carico_giorno(PERIODO) if UN_GIORNO else riassunti.carico(PERIODO))

# --- 6. VO2 max (nella vista di un giorno: gli ultimi 60 giorni) ---
centro, destra = riga("vo2", "VO2 max", ["vo2max", "eta_fitness"])
with centro:
    da_vo2 = FINE - pd.Timedelta(days=59) if UN_GIORNO else INIZIO
    v = forma["vo2max"].loc[da_vo2:FINE].dropna() if not forma.empty else pd.Series(dtype=float)
    if len(v) < 2:
        vuoto("vo2")
    else:
        fig = figura()
        # Il VO2 max viene aggiornato solo nei giorni con una corsa: uniamo i punti che ci sono
        fig.add_trace(go.Scatter(x=v.index, y=v.values, name="VO2 max", mode="lines+markers", marker=dict(size=6),
                                 line=dict(color=G_BLU, width=2), hovertemplate="%{y:.1f}<extra>VO2 max</extra>"))
        # Asse con almeno 4 punti di escursione: così piccole variazioni non sembrano crolli
        centro_y = (v.max() + v.min()) / 2
        meta_escursione = max(2, (v.max() - v.min()) / 2 + 0.5)
        fig.update_yaxes(title_text="ml/kg/min", title_font=dict(size=11),
                         range=[centro_y - meta_escursione, centro_y + meta_escursione])
        mostra(fig)
with destra:
    if not mai_misurato("vo2"):
        nota(riassunti.vo2max_giorno(PERIODO) if UN_GIORNO else riassunti.vo2max(PERIODO))

# --- 7. Passi ---
centro, destra = riga("passi", tr("Passi", "Steps"), ["passi", "minuti_intensi"])
with centro:
    if UN_GIORNO:
        passi_g, obiettivo_g = valore_giorno("giornaliero", "passi"), valore_giorno("giornaliero", "obiettivo_passi")
        if passi_g is None:
            vuoto("passi")
        else:
            # Due barre orizzontali: passi fatti e obiettivo
            fig = figura()
            fig.add_trace(go.Bar(y=[tr("Passi", "Steps")], x=[passi_g], orientation="h", marker_color=G_BLU,
                                 name=tr("Passi", "Steps"), text=[num(passi_g)], textposition="inside",
                                 hovertemplate="%{x:,.0f}<extra></extra>"))
            if obiettivo_g:
                fig.add_trace(go.Bar(y=[tr("Obiettivo", "Goal")], x=[obiettivo_g], orientation="h", marker_color="rgba(184,138,0,0.45)",
                                     name=tr("Obiettivo", "Goal"), text=[num(obiettivo_g)], textposition="inside",
                                     hovertemplate="%{x:,.0f}<extra></extra>"))
            fig.update_layout(height=230, hovermode="closest", showlegend=False)
            fig.update_xaxes(tickformat=",d", showspikes=False)
            mostra(fig)
    else:
        passi_s = ritaglia(gio, "passi", INIZIO, FINE)
        if passi_s.notna().sum() < 2:
            vuoto("passi")
        else:
            settimanale = GIORNI == 365 or GRAN == "settimana"
            valori = raggruppa(passi_s, "settimana" if settimanale else "giorno")
            obiettivo = raggruppa(ritaglia(gio, "obiettivo_passi", INIZIO, FINE), "settimana" if settimanale else "giorno")
            nome = tr("Passi (media al giorno della settimana)", "Steps (daily average for the week)") if settimanale else tr("Passi", "Steps")
            fig = figura()
            fig.add_trace(go.Bar(x=valori.index, y=valori.values, name=nome, marker_color=G_BLU,
                                 hovertemplate="%{y:,.0f}<extra></extra>"))
            fig.add_trace(linea(tr("Obiettivo", "Goal"), obiettivo, G_GIALLO, "%{y:,.0f}", 1.5, "dot"))
            mostra(fig)
with destra:
    if not mai_misurato("passi"):
        nota(riassunti.passi_giorno(PERIODO) if UN_GIORNO else riassunti.passi(PERIODO))

# --- 8. Attività ---
centro, destra = riga("attivita", tr("Attività", "Activities"), ["passo", "carico", "recupero", "training_effect_aerobico", "zone_fc"])
with centro:
    # Le attività con dati impossibili (es. una "corsa" in auto) non compaiono: il riassunto lo segnala
    a = att[(att["data"] >= INIZIO) & (att["data"] <= FINE) & (att["plausibile"] == 1)].sort_values("inizio", ascending=False)
    if a.empty:
        st.markdown(f"<div class='vuoto'>{tr('Nessuna attività in questo periodo', 'No activities in this period')}</div>",
                    unsafe_allow_html=True)
    else:
        con_passo = a["tipo"].str.contains("running|walking|hiking", na=False) & (a["distanza_m"] > 0)
        # Ogni colonna ha una (i): passando sull'intestazione compare la spiegazione breve
        colonne = [
            (tr("Data", "Date"), a["data"].map(data_lunga), tr("Giorno dell'attività.", "Day of the activity.")),
            (tr("Tipo", "Type"), a["tipo"].map(lambda t: traduci(TIPI_ATTIVITA, t)), tr("Che sport hai fatto.", "Which sport you did.")),
            (tr(f"Distanza ({lingua.unita_distanza()})", f"Distance ({lingua.unita_distanza()})"),
             a["distanza_m"].map(lambda m: round(lingua.valore_distanza(m), 1) if pd.notna(m) and m > 0 else None),
             tr("Distanza percorsa (vuoto per palestra, yoga...).", "Distance covered (empty for gym, yoga...).")),
            (tr("Durata", "Duration"), (a["durata_s"] / 60).map(ore_min), tr("Quanto è durata, in ore e minuti.", "How long it lasted, in hours and minutes.")),
            (tr("Passo", "Pace"), a["passo_s_km"].where(con_passo).map(lingua.passo_testo).replace("—", None),
             glossario.tooltip("passo")),
            (tr("Carico", "Load"), a["carico"].round(0), glossario.tooltip("carico")),
            (tr("Recupero (h)", "Recovery (h)"), (a["recupero_min"] / 60).round(0), glossario.tooltip("recupero")),
            (tr("TE aerobico", "Aerobic TE"), a["te_aerobico"].round(1), glossario.tooltip("training_effect_aerobico")),
            (tr("Battito medio", "Avg heart rate"), a["battito_medio"].round(0),
             tr("Battiti al minuto in media durante l'attività.", "Average heartbeats per minute during the activity.")),
        ]
        tabella = pd.DataFrame({f"{nome} ⓘ": valori.values for nome, valori, _ in colonne})
        configurazione = {f"{nome} ⓘ": st.column_config.Column(help=aiuto) for nome, _, aiuto in colonne}
        st.dataframe(tabella, hide_index=True, width="stretch", height=min(320, 40 + 35 * len(tabella)),
                     column_config=configurazione)
with destra:
    nota(riassunti.attivita_giorno(PERIODO) if UN_GIORNO else riassunti.attivita(PERIODO))

st.caption(tr("Stato di forma, carico acuto/cronico e ACWR sono calcolati da questo programma (vedi metrics.py), non sono numeri "
              "ufficiali Garmin. Il tempo di recupero viene da un campo non documentato del file .FIT. Non è un parere medico.",
              "Training state, acute/chronic load and ACWR are calculated by this program (see metrics.py), they are not official "
              "Garmin numbers. Recovery time comes from an undocumented field of the .FIT file. This is not medical advice."))
