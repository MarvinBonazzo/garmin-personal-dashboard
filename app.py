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
from datetime import date
from pathlib import Path
from html import escape

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import db
import export
import glossario
import impostazioni
import lingua
import metrics
import riassunti
from garmin_client import verifica_chiave
from lingua import TIPI_ATTIVITA, data_lunga, num, tr, traduci
from sync import sync_in_corso

# ======================================================================
# 1. IMPOSTAZIONI E STILE
# ======================================================================
st.set_page_config(page_title="Garmin dashboard", layout="wide")

# La lingua scelta resta in memoria finché la pagina è aperta
if "lingua_scelta" not in st.session_state:
    st.session_state["lingua_scelta"] = lingua.attuale()
lingua.imposta(st.session_state["lingua_scelta"])

PERIODI = [7, 30, 90, 365]

# ----------------------------------------------------------------------
# Versione web (sito pubblico) o versione per computer?
# Sul sito (Streamlit Community Cloud, che mette il programma in /mount/src) ogni visitatore
# ha la SUA chiave e i SUOI dati, tenuti solo in una cartella temporanea per la durata della visita.
# Si può forzare la versione web anche altrove con la variabile GARMIN_WEB=1.
# ----------------------------------------------------------------------
WEB = os.getenv("GARMIN_WEB") == "1" or Path("/mount/src").exists()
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
    return {7: tr("7 giorni", "7 days"), 30: tr("30 giorni", "30 days"),
            90: tr("3 mesi", "3 months"), 365: tr("1 anno", "1 year")}[giorni]


# Colori (palette di Grafana)
VERDE, GIALLO, ROSSO = "#73BF69", "#FADE2A", "#F2495C"
BLU, AZZURRO, ARANCIO, VIOLA, GRIGIO = "#5794F2", "#8AB8FF", "#FF9830", "#B877D9", "#8e8e8e"
SFONDO_PANNELLO, BORDO, TESTO, TESTO2 = "#181b1f", "#2c3235", "#ccccdc", "#9fa7b3"

st.markdown(f"""
<style>
  .block-container {{ padding-top: 1.2rem; padding-bottom: 2rem; max-width: 1600px; }}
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
  .info:hover .tip {{ visibility: visible; opacity: 1; }}
  /* Nelle colonne a destra il fumetto si apre verso sinistra, per non uscire dallo schermo */
  [data-testid="stColumn"]:nth-last-child(-n+2) .info .tip {{ left: auto; right: -10px; }}
  /* Riquadri statistici */
  .stat {{ background: {SFONDO_PANNELLO}; border: 1px solid {BORDO}; border-radius: 3px; padding: 10px 12px; min-height: 150px; height: 100%; }}
  .stat .tit {{ font-size: 13px; font-weight: 600; color: {TESTO}; }}
  .stat .num {{ font-size: 32px; font-weight: 600; line-height: 1.15; margin-top: 6px; font-variant-numeric: tabular-nums; }}
  .stat .sub {{ font-size: 12px; color: {TESTO2}; margin-top: 4px; line-height: 1.45; }}
  .riassunto {{ background: {SFONDO_PANNELLO}; border: 1px solid {BORDO}; border-left: 3px solid {BLU};
      border-radius: 3px; padding: 12px 16px; font-size: 15px; line-height: 1.6; margin-bottom: 12px; }}
  .nota {{ font-size: 13px; color: {TESTO}; border-top: 1px solid {BORDO}; margin-top: 2px; padding: 8px 2px 4px 2px; }}
  .nota ul {{ margin: 0; padding-left: 18px; }} .nota li {{ margin-bottom: 4px; line-height: 1.45; }}
  .vuoto {{ color: {TESTO2}; font-size: 13px; padding: 70px 0; text-align: center; }}
  .barra {{ font-size: 12.5px; color: {TESTO2}; padding-top: 8px; line-height: 1.6; }}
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
    _, centro, _ = st.columns([1, 2, 1])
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
                st.rerun()
            else:
                st.error(messaggio)


def schermata_caricamento():
    """Seconda schermata: scarica lo storico principale mostrando una barra di avanzamento.
    Le parti lente (età fitness e file .FIT) continuano poi in background."""
    _, centro, _ = st.columns([1, 2, 1])
    with centro:
        st.write("")
        st.markdown(f"## {tr('Sto scaricando i tuoi dati', 'Downloading your data')}")
        st.markdown(tr(
            "Scarico tutto lo storico di sonno, HRV, battito, passi e attività. Di solito servono **pochi minuti**: "
            "puoi lasciare aperta questa pagina, la dashboard si apre da sola alla fine.",
            "I'm downloading your full history of sleep, HRV, heart rate, steps and activities. It usually takes "
            "**a few minutes**: keep this page open, the dashboard opens by itself when it's done."))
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
            barra.progress(100, text=tr("Fatto!", "Done!"))
            if not WEB:
                # Età fitness e tempo di recupero (lenti) continuano in background.
                # Sul sito li saltiamo: la visita deve essere veloce.
                avvia_in_background("extra")
            time.sleep(1)
            st.rerun()
        else:
            st.error(tr("Il download si è fermato. Quello che è stato scaricato è salvato: premi 'Riprova' per continuare.",
                        "The download stopped. What was downloaded is saved: press 'Try again' to continue."))
            st.code("\n".join(ultime[-8:]), language=None)
            if st.button(tr("Riprova", "Try again"), type="primary"):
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


# ======================================================================
# 3. FUNZIONI DI AIUTO
# ======================================================================
def info(chiave):
    """Icona (i) con il tooltip preso da glossario.py."""
    # Gli "a capo" diventano <br>: un a capo vero spezzerebbe l'HTML dentro Streamlit
    testo = escape(glossario.tooltip(chiave)).replace("\n", "<br>")
    return f"<span class='info'>ⓘ<span class='tip'>{testo}</span></span>"


def termine(chiave):
    return f"<span class='t'>{escape(glossario.nome(chiave))}{info(chiave)}</span>"


def titolo_pannello(testo, chiave=None, termini=()):
    html = f"<div class='titolo-pannello'>{escape(testo)}{info(chiave) if chiave else ''}</div>"
    if termini:
        html += "<div class='termini'>" + "".join(termine(k) for k in termini) + "</div>"
    st.markdown(html, unsafe_allow_html=True)


def nota(frasi):
    """Riassunto a parole sotto un grafico (le frasi arrivano da riassunti.py)."""
    if frasi:
        st.markdown("<div class='nota'><ul>" + "".join(f"<li>{f}</li>" for f in frasi) + "</ul></div>",
                    unsafe_allow_html=True)


def vuoto():
    st.markdown(f"<div class='vuoto'>{tr('Dati insufficienti per questo periodo', 'Not enough data for this period')}</div>",
                unsafe_allow_html=True)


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


def confronto_riquadro(attuale, precedente, formato, meglio="alto", decimali=0):
    """Testo sotto un riquadro: valore del periodo precedente (con le date) e differenza colorata."""
    etichetta = tr("Periodo precedente", "Previous period") + f" ({riassunti.intervallo(PREC_INIZIO, PREC_FINE)})"
    if attuale is None or precedente is None or pd.isna(attuale) or pd.isna(precedente):
        return f"{etichetta}: <span style='color:{GRIGIO}'>{tr('nessun dato', 'no data')}</span>"
    diff = attuale - precedente
    testo = f"{etichetta}: {formato(precedente)}<br>"
    if round(abs(diff), decimali) == 0:
        return testo + f"<span style='color:{GRIGIO}'>{tr('uguale', 'same')}</span>"
    buono = None if meglio is None else (diff > 0) == (meglio == "alto")
    colore = GRIGIO if buono is None else (VERDE if buono else ROSSO)
    simbolo = "▲" if diff > 0 else "▼"
    differenza = formato(abs(diff)) if formato is not ore_min else tr(f"{round(abs(diff))} min", f"{round(abs(diff))} min")
    return testo + (f"<span style='color:{colore}'>{simbolo} {differenza} "
                    f"{tr('in più', 'more') if diff > 0 else tr('in meno', 'less')}</span>")


def riquadro(colonna, titolo, chiave, numero, colore, sotto):
    colonna.markdown(
        f"<div class='stat'><div class='tit'>{escape(titolo)}{info(chiave)}</div>"
        f"<div class='num' style='color:{colore}'>{numero}</div><div class='sub'>{sotto}</div></div>",
        unsafe_allow_html=True)


def figura(righe=1, altezze=None):
    """Figura Plotly con lo stile scuro di Grafana."""
    fig = make_subplots(rows=righe, cols=1, shared_xaxes=True, vertical_spacing=0.08, row_heights=altezze) \
        if righe > 1 else go.Figure()
    fig.update_layout(
        height=300 if righe == 1 else 370, margin=dict(l=8, r=8, t=8, b=8),
        paper_bgcolor=SFONDO_PANNELLO, plot_bgcolor=SFONDO_PANNELLO,
        font=dict(color=TESTO2, size=11), hovermode="x unified",
        legend=dict(orientation="h", y=-0.1, yanchor="top", x=0, font=dict(size=11), bgcolor="rgba(0,0,0,0)"),
        hoverlabel=dict(bgcolor="#22252b", bordercolor="#3a3f45", font=dict(color=TESTO)),
        bargap=0.25,
    )
    # Date su una sola riga, nel formato della lingua scelta
    fig.update_xaxes(tickformat=FORMATO_DATA, hoverformat=FORMATO_DATA_LUNGO)
    fig.update_xaxes(gridcolor=BORDO, linecolor=BORDO, zeroline=False, showspikes=True, spikecolor=GRIGIO,
                     spikethickness=1, spikedash="dot", spikemode="across")
    fig.update_yaxes(gridcolor=BORDO, linecolor=BORDO, zeroline=False)
    return fig


def mostra(fig):
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def linea(nome, serie, colore, formato_hover, larghezza=2, tratteggio=None, punti=False):
    """Linea in cui i giorni mancanti restano buchi (connectgaps=False)."""
    return go.Scatter(x=serie.index, y=serie.values, name=nome, mode="lines+markers" if punti else "lines",
                      marker=dict(size=4), connectgaps=False, line=dict(color=colore, width=larghezza, dash=tratteggio),
                      hovertemplate=f"{formato_hover}<extra>{nome}</extra>")


# ======================================================================
# 4. BARRA IN ALTO
# ======================================================================
st.markdown(f"<h3 style='margin:0 0 6px 0'>{tr('Il mio Garmin', 'My Garmin')}</h3>", unsafe_allow_html=True)

c1, c2, c3, c4, c5, c6 = st.columns([3.2, 3, 1.2, 1, 1.2, 1.3], vertical_alignment="center")
with c5:
    selettore_lingua()
with c1:
    GIORNI = st.segmented_control(tr("Periodo", "Period"), PERIODI, default=30, format_func=nome_periodo,
                                  label_visibility="collapsed") or 30
    if GIORNI == 365:
        GRAN = "settimana"
    elif GIORNI == 90:
        GRAN = st.radio(tr("Raggruppa per", "Group by"), ["giorno", "settimana"], horizontal=True, key="gran",
                        format_func=lambda g: {"giorno": tr("giorno", "day"), "settimana": tr("settimana", "week")}[g])
    else:
        GRAN = "giorno"

OGGI = date.today()
FINE = pd.Timestamp(OGGI)
INIZIO = FINE - pd.Timedelta(days=GIORNI - 1)
PREC_FINE, PREC_INIZIO = INIZIO - pd.Timedelta(days=1), INIZIO - pd.Timedelta(days=GIORNI)
PRIMO = pd.Timestamp(META.get("primo_giorno_giornaliero", OGGI.isoformat()))
if lingua.attuale() == "en":
    FORMATO_DATA = "%m/%d" if GIORNI <= 90 else "%m/%Y"
    FORMATO_DATA_LUNGO = "%m/%d/%Y"
else:
    FORMATO_DATA = "%d/%m" if GIORNI <= 90 else "%m/%Y"
    FORMATO_DATA_LUNGO = "%d/%m/%Y"

with c2:
    testo = (f"{tr('Ultimo aggiornamento', 'Last update')}: <b>{META.get('ultimo_sync', tr('mai', 'never'))}</b><br>"
             f"{tr('Storico disponibile dal', 'History available from')}: <b>{data_lunga(PRIMO)}</b>")
    if INIZIO < PRIMO:
        disponibili = max(0, (FINE - PRIMO).days + 1)
        testo += "<br><span class='avviso'>" + tr(f"Disponibili {disponibili} giorni su {GIORNI}",
                                                   f"{disponibili} of {GIORNI} days available") + "</span>"
    esclusi_periodo = [d for d in DATI["esclusi_giorni"] if INIZIO <= d < FINE]
    if esclusi_periodo:
        testo += "<br>" + tr(f"Giorni esclusi nel periodo: {len(esclusi_periodo)}",
                             f"Excluded days in this period: {len(esclusi_periodo)}") + info("orologio_indossato")
    # Download ancora in corso in background (età fitness, tempo di recupero)
    SYNC_ATTIVO = sync_in_corso(FILE_BLOCCO)
    if SYNC_ATTIVO:
        parti = (leggi_meta_veloce("progresso") or "").split("|")
        if len(parti) == 3:
            testo += ("<br><span class='avviso'>" + tr("Download in background", "Downloading in background")
                      + f": {descrizione(parti[0]).lower()} {parti[1]}/{parti[2]}. "
                      + tr("Ricarica la pagina per vedere i nuovi dati.", "Reload the page to see new data.") + "</span>")
    st.markdown(f"<div class='barra'>{testo}</div>", unsafe_allow_html=True)

with c3:
    aggiorna = st.button(tr("Aggiorna dati", "Refresh data"), width="stretch", disabled=SYNC_ATTIVO,
                         help=tr("Un download è già in corso", "A download is already running") if SYNC_ATTIVO else None)

with c6:
    with st.popover(tr("Impostazioni", "Settings"), width="stretch"):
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

with c4:
    with st.popover(tr("Esporta", "Export"), width="stretch"):
        st.caption(tr(f"Dati del periodo selezionato ({nome_periodo(GIORNI)})",
                      f"Data for the selected period ({nome_periodo(GIORNI)})"))
        formato = st.radio(tr("Formato", "Format"), ["xlsx", "csv", "json"], key="formato",
                           format_func=lambda f: {"xlsx": "Excel (.xlsx)", "csv": "CSV (ZIP)", "json": "JSON"}[f])
        if st.button(tr("Prepara il file", "Prepare file"), width="stretch"):
            with st.spinner(tr("Preparo il file...", "Preparing file...")):
                st.session_state["file_export"] = export.esporta(GIORNI, formato, db.tutto(DB))
        if "file_export" in st.session_state:
            nome_f, contenuto = st.session_state["file_export"]
            st.download_button(tr(f"Scarica {nome_f}", f"Download {nome_f}"), contenuto, file_name=nome_f, width="stretch")

if aggiorna:
    # Lancia sync.py (nella lingua scelta) e mostra quello che scrive, riga per riga
    with st.status(tr("Sincronizzazione in corso...", "Sync in progress..."), expanded=True) as stato:
        righe = []
        riquadro_log = st.empty()
        # Sul sito solo la fase base (veloce); sul computer tutto
        processo = subprocess.Popen([sys.executable, "sync.py", "--fase", "base" if WEB else "tutto"],
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, bufsize=1, env=ambiente_sync())
        for riga in processo.stdout:
            if riga.startswith("@@PROGRESSO|"):
                continue          # righe tecniche per la barra di avanzamento
            righe.append(riga.rstrip())
            riquadro_log.code("\n".join(righe[-15:]), language=None)
        processo.wait()
        if processo.returncode == 0:
            stato.update(label=tr("Dati aggiornati", "Data updated"), state="complete", expanded=False)
            st.session_state.pop("file_export", None)
            st.rerun()
        else:
            stato.update(label=tr("La sincronizzazione si è fermata: leggi il messaggio qui sotto",
                                  "The sync stopped: read the message below"), state="error")


# ======================================================================
# 5. RIASSUNTO E RIQUADRI
# ======================================================================
sonno, hrv, gio, forma, att = DATI["sonno"], DATI["hrv"], DATI["giornaliero"], DATI["forma"], DATI["attivita"]
carichi = DATI["carichi"]
PERIODO = riassunti.Periodo(DATI, INIZIO, FINE, PREC_INIZIO, PREC_FINE, GIORNI)

# Medie del periodo e del periodo precedente (solo giorni/notti validi)
sonno_ora = media(ritaglia(sonno, "totale_min", INIZIO, FINE))
sonno_prima = media(ritaglia(sonno, "totale_min", PREC_INIZIO, PREC_FINE))
hrv_ora = media(ritaglia(hrv, "media_notte_ms", INIZIO, FINE))
hrv_prima = media(ritaglia(hrv, "media_notte_ms", PREC_INIZIO, PREC_FINE))
rhr_ora = media(ritaglia(gio, "battito_riposo", INIZIO, FINE))
rhr_prima = media(ritaglia(gio, "battito_riposo", PREC_INIZIO, PREC_FINE))
vo2_periodo = ritaglia(forma, "vo2max", INIZIO, FINE).dropna()
vo2_prec = ritaglia(forma, "vo2max", PREC_INIZIO, PREC_FINE).dropna()
vo2_ora = vo2_periodo.iloc[-1] if len(vo2_periodo) else None
vo2_prima = vo2_prec.iloc[-1] if len(vo2_prec) else None
att_periodo = att[(att["data"] >= INIZIO) & (att["data"] <= FINE) & (att["plausibile"] == 1)]
corse = att_periodo[att_periodo["tipo"].str.contains("running", na=False)]
stato_oggi = metrics.stato_forma(carichi, forma, FINE)

# --- Riassunto a parole (regole fisse, niente AI) ---
frasi = []
periodo_txt = riassunti.intervallo(INIZIO, FINE)
if sonno_ora is not None:
    frasi.append(riassunti.dal_al(INIZIO, FINE) + tr(f" hai dormito in media <b>{ore_min(sonno_ora)}</b> a notte",
                                                      f" you slept on average <b>{ore_min(sonno_ora)}</b> per night")
                 + (tr(f" (nel periodo precedente {ore_min(sonno_prima)}).", f" (previous period {ore_min(sonno_prima)}).")
                    if sonno_prima is not None else "."))
if hrv_ora is not None:
    frasi.append(tr(f"HRV notturna media <b>{num(hrv_ora)} ms</b>", f"Average overnight HRV <b>{num(hrv_ora)} ms</b>")
                 + (tr(f" (nel periodo precedente {num(hrv_prima)} ms).", f" (previous period {num(hrv_prima)} ms).")
                    if hrv_prima is not None else "."))
if stato_oggi["zona"]:
    frasi.append(tr(f"Il carico di allenamento è nella zona «<b>{metrics.etichetta(stato_oggi['zona'])}</b>» (ACWR {num(stato_oggi['acwr'], 2)}).",
                    f"Training load is in the '<b>{metrics.etichetta(stato_oggi['zona'])}</b>' zone (ACWR {num(stato_oggi['acwr'], 2)})."))
if len(corse):
    altre = len(att_periodo) - len(corse)
    frasi.append(tr(f"Hai corso <b>{num(corse['distanza_m'].sum() / 1000)} km</b> in {len(corse)} uscite",
                    f"You ran <b>{num(corse['distanza_m'].sum() / 1000)} km</b> in {len(corse)} runs")
                 + (tr(f", più {altre} allenamenti di altro tipo.", f", plus {altre} other workouts.") if altre else "."))
elif len(att_periodo):
    frasi.append(tr(f"Hai fatto {len(att_periodo)} allenamenti, nessuna corsa.", f"You did {len(att_periodo)} workouts, no runs."))
st.markdown(f"<div class='riassunto'>{' '.join(frasi)}</div>", unsafe_allow_html=True)

# --- Riquadri statistici ---
k = st.columns(5)
s = stato_oggi
if s["stato"]:
    riquadro(k[0], tr("Stato di forma", "Training state"), "stato_forma",
             f"<span style='font-size:22px'>{metrics.etichetta(s['stato'])}</span>", metrics.COLORE_STATO.get(s["stato"], TESTO),
             f"ACWR {num(s['acwr'], 2)} ({metrics.etichetta(s['zona']).lower()})<br>"
             + tr(f"VO2 max ultime 4 settimane: {metrics.etichetta(s['tendenza'])}",
                  f"VO2 max last 4 weeks: {metrics.etichetta(s['tendenza'])}"))
else:
    riquadro(k[0], tr("Stato di forma", "Training state"), "stato_forma", "<span style='font-size:22px'>—</span>", GRIGIO, s["motivo"])

colore_sonno = GRIGIO if sonno_ora is None else (VERDE if sonno_ora >= 420 else GIALLO if sonno_ora >= 360 else ROSSO)
riquadro(k[1], tr("Sonno medio", "Average sleep"), "punteggio_sonno", ore_min(sonno_ora), colore_sonno,
         confronto_riquadro(sonno_ora, sonno_prima, ore_min))

ultima_base = hrv.loc[:FINE].dropna(subset=["baseline_bassa_ms"]).tail(1)
bassa = ultima_base["baseline_bassa_ms"].iloc[0] if len(ultima_base) else None
alta = ultima_base["baseline_alta_ms"].iloc[0] if len(ultima_base) else None
colore_hrv = GRIGIO if hrv_ora is None or bassa is None else (VERDE if hrv_ora >= bassa else GIALLO if hrv_ora >= bassa * 0.9 else ROSSO)
riquadro(k[2], tr("HRV medio", "Average HRV"), "hrv", f"{num(hrv_ora)} <span style='font-size:16px'>ms</span>", colore_hrv,
         confronto_riquadro(hrv_ora, hrv_prima, lambda x: f"{num(x)} ms")
         + (f"<br>Baseline {num(bassa)}–{num(alta)} ms" if bassa else ""))

riquadro(k[3], tr("Battito a riposo", "Resting heart rate"), "battito_riposo",
         f"{num(rhr_ora)} <span style='font-size:16px'>bpm</span>", TESTO,
         confronto_riquadro(rhr_ora, rhr_prima, lambda x: f"{num(x)} bpm", meglio="basso"))

riquadro(k[4], "VO2 max", "vo2max", num(vo2_ora, 1), TESTO,
         tr("Ultimo valore del periodo. ", "Latest value in the period. ")
         + confronto_riquadro(vo2_ora, vo2_prima, lambda x: num(x, 1), decimali=1))

st.write("")


# ======================================================================
# 6. PANNELLI
# ======================================================================
def pannello(chiave):
    return st.container(border=True, key=f"pannello_{chiave}")


GIORNI_PERIODO = pd.date_range(INIZIO, FINE)
sinistra, destra = st.columns(2)

# --- 1. Sonno ---
with sinistra, pannello("sonno"):
    titolo_pannello(tr("Sonno", "Sleep"), "punteggio_sonno",
                    ["sonno_profondo", "sonno_leggero", "sonno_rem", "sonno_sveglio", "punteggio_sonno", "fabbisogno_sonno"])
    punteggio = raggruppa(ritaglia(sonno, "punteggio", INIZIO, FINE), GRAN)
    if punteggio.notna().sum() < 2:
        vuoto()
    else:
        fasi = [(tr("Profondo", "Deep"), "profondo_min", "#3274D9"), (tr("Leggero", "Light"), "leggero_min", AZZURRO),
                ("REM", "rem_min", VIOLA), (tr("Sveglio", "Awake"), "sveglio_min", ARANCIO)]
        fig = figura(2, [0.68, 0.32])
        for nome, col, colore in fasi:
            ore_fase = raggruppa(ritaglia(sonno, col, INIZIO, FINE), GRAN) / 60
            fig.add_trace(go.Bar(x=ore_fase.index, y=ore_fase.values, name=nome, marker_color=colore,
                                 hovertemplate=f"%{{y:.1f}} h<extra>{nome}</extra>"), row=1, col=1)
        fabb = raggruppa(ritaglia(sonno, "fabbisogno_min", INIZIO, FINE), GRAN) / 60
        fig.add_trace(linea(tr("Fabbisogno", "Sleep need"), fabb, TESTO2, "%{y:.1f} h", 1.5, "dot"), row=1, col=1)
        fig.add_trace(linea(tr("Punteggio", "Score"), punteggio, VERDE, "%{y:.0f}/100", punti=True), row=2, col=1)
        fig.update_layout(barmode="stack")
        fig.update_yaxes(title_text=tr("ore", "hours"), row=1, col=1, title_font=dict(size=11))
        fig.update_yaxes(title_text=tr("punteggio", "score"), range=[30, 100], row=2, col=1, title_font=dict(size=11))
        mostra(fig)
        nota(riassunti.sonno(PERIODO))

# --- 2. HRV ---
with destra, pannello("hrv"):
    titolo_pannello(tr("HRV notturna", "Overnight HRV"), "hrv", ["hrv", "baseline"])
    valori = raggruppa(ritaglia(hrv, "media_notte_ms", INIZIO, FINE), GRAN)
    if valori.notna().sum() < 2:
        vuoto()
    else:
        bassa_s = raggruppa(ritaglia(hrv, "baseline_bassa_ms", INIZIO, FINE), GRAN)
        alta_s = raggruppa(ritaglia(hrv, "baseline_alta_ms", INIZIO, FINE), GRAN)
        fig = figura()
        # Fascia della baseline: prima il limite basso (invisibile), poi l'alto riempito fino al basso
        fig.add_trace(go.Scatter(x=bassa_s.index, y=bassa_s.values, mode="lines", line=dict(width=0),
                                 showlegend=False, hoverinfo="skip", connectgaps=False))
        fig.add_trace(go.Scatter(x=alta_s.index, y=alta_s.values, mode="lines", line=dict(width=0), name="Baseline",
                                 fill="tonexty", fillcolor="rgba(115,191,105,0.15)", hoverinfo="skip", connectgaps=False))
        fig.add_trace(linea(tr("HRV della notte", "Overnight HRV"), valori, VERDE, "%{y:.0f} ms", punti=True))
        fig.update_yaxes(title_text="ms", title_font=dict(size=11))
        mostra(fig)
        nota(riassunti.hrv(PERIODO))

sinistra, destra = st.columns(2)

# --- 3. Battito a riposo ---
with sinistra, pannello("battito"):
    titolo_pannello(tr("Battito a riposo", "Resting heart rate"), "battito_riposo")
    valori = raggruppa(ritaglia(gio, "battito_riposo", INIZIO, FINE), GRAN)
    if valori.notna().sum() < 2:
        vuoto()
    else:
        fig = figura()
        fig.add_trace(linea(tr("Battito a riposo", "Resting heart rate"), valori, ROSSO, "%{y:.0f} bpm", punti=True))
        fig.update_yaxes(title_text="bpm", title_font=dict(size=11))
        mostra(fig)
        nota(riassunti.battito(PERIODO))

# --- 4. Body Battery e stress ---
with destra, pannello("bb"):
    titolo_pannello(tr("Body Battery e stress", "Body Battery and stress"), None, ["body_battery", "stress"])
    bb_max = raggruppa(ritaglia(gio, "bb_max", INIZIO, FINE), GRAN)
    if bb_max.notna().sum() < 2:
        vuoto()
    else:
        fig = figura()
        fig.add_trace(linea("Body Battery max", bb_max, VERDE, "%{y:.0f}"))
        fig.add_trace(linea("Body Battery min", raggruppa(ritaglia(gio, "bb_min", INIZIO, FINE), GRAN), VERDE, "%{y:.0f}", 1.5, "dot"))
        fig.add_trace(linea(tr("Stress medio", "Average stress"), raggruppa(ritaglia(gio, "stress_medio", INIZIO, FINE), GRAN),
                            ARANCIO, "%{y:.0f}"))
        fig.update_yaxes(range=[0, 100], title_text="0–100", title_font=dict(size=11))
        mostra(fig)
        nota(riassunti.body_battery_stress(PERIODO))

sinistra, destra = st.columns(2)

# --- 5. Carico ---
with sinistra, pannello("carico"):
    titolo_pannello(tr("Carico di allenamento", "Training load"), "carico", ["carico_acuto", "carico_cronico", "acwr"])
    acwr = raggruppa(carichi["acwr"].reindex(GIORNI_PERIODO), GRAN) if not carichi.empty else pd.Series(dtype=float)
    if acwr.notna().sum() < 2:
        vuoto()
    else:
        fig = figura(2, [0.55, 0.45])
        giornaliero = raggruppa(carichi["carico"].reindex(GIORNI_PERIODO), GRAN)
        fig.add_trace(go.Bar(x=giornaliero.index, y=giornaliero.values, name=tr("Carico del giorno", "Daily load"),
                             marker_color="rgba(159,167,179,0.35)", hovertemplate="%{y:.0f}<extra></extra>"), row=1, col=1)
        fig.add_trace(linea(tr("Acuto (7 gg)", "Acute (7 d)"), raggruppa(carichi["acuto"].reindex(GIORNI_PERIODO), GRAN), BLU, "%{y:.0f}"), row=1, col=1)
        fig.add_trace(linea(tr("Cronico (28 gg)", "Chronic (28 d)"), raggruppa(carichi["cronico"].reindex(GIORNI_PERIODO), GRAN), VIOLA, "%{y:.0f}"), row=1, col=1)
        # Zone dell'ACWR colorate sullo sfondo
        minimo = 0
        for limite, nome, colore in metrics.ZONE_ACWR:
            fig.add_hrect(y0=minimo, y1=min(limite, 2.2), fillcolor=colore, opacity=0.12, line_width=0, row=2, col=1)
            minimo = limite
        fig.add_trace(linea("ACWR", acwr, TESTO, "%{y:.2f}"), row=2, col=1)
        fig.update_yaxes(title_text=tr("carico", "load"), row=1, col=1, title_font=dict(size=11))
        fig.update_yaxes(title_text="ACWR", range=[0, 2.2], row=2, col=1, title_font=dict(size=11))
        mostra(fig)
        st.caption(tr("Sfondo dell'ACWR: blu = in calo, verde = produttivo, giallo = attenzione, rosso = sovraccarico",
                      "ACWR background: blue = detraining, green = productive, yellow = caution, red = overload"))
        nota(riassunti.carico(PERIODO))

# --- 6. VO2 max ---
with destra, pannello("vo2"):
    titolo_pannello("VO2 max", "vo2max", ["vo2max", "eta_fitness"])
    v = forma["vo2max"].loc[INIZIO:FINE].dropna() if not forma.empty else pd.Series(dtype=float)
    if len(v) < 2:
        vuoto()
    else:
        fig = figura()
        # Il VO2 max viene aggiornato solo nei giorni con una corsa: uniamo i punti che ci sono
        fig.add_trace(go.Scatter(x=v.index, y=v.values, name="VO2 max", mode="lines+markers", marker=dict(size=5),
                                 line=dict(color=BLU, width=2), hovertemplate="%{y:.1f}<extra>VO2 max</extra>"))
        # Asse con almeno 4 punti di escursione: così piccole variazioni non sembrano crolli
        centro = (v.max() + v.min()) / 2
        meta_escursione = max(2, (v.max() - v.min()) / 2 + 0.5)
        fig.update_yaxes(title_text="ml/kg/min", title_font=dict(size=11),
                         range=[centro - meta_escursione, centro + meta_escursione])
        mostra(fig)
        nota(riassunti.vo2max(PERIODO))

sinistra, destra = st.columns(2)

# --- 7. Passi ---
with sinistra, pannello("passi"):
    titolo_pannello(tr("Passi", "Steps"), "passi", ["passi", "minuti_intensi"])
    passi_s = ritaglia(gio, "passi", INIZIO, FINE)
    if passi_s.notna().sum() < 2:
        vuoto()
    else:
        settimanale = GIORNI == 365 or GRAN == "settimana"
        valori = raggruppa(passi_s, "settimana" if settimanale else "giorno")
        obiettivo = raggruppa(ritaglia(gio, "obiettivo_passi", INIZIO, FINE), "settimana" if settimanale else "giorno")
        nome = tr("Passi (media al giorno della settimana)", "Steps (daily average for the week)") if settimanale else tr("Passi", "Steps")
        fig = figura()
        fig.add_trace(go.Bar(x=valori.index, y=valori.values, name=nome, marker_color=BLU,
                             hovertemplate="%{y:,.0f}<extra></extra>"))
        fig.add_trace(linea(tr("Obiettivo", "Goal"), obiettivo, GIALLO, "%{y:,.0f}", 1.5, "dot"))
        mostra(fig)
        nota(riassunti.passi(PERIODO))

# --- 8. Attività ---
with destra, pannello("attivita"):
    titolo_pannello(tr("Attività", "Activities"), None, ["passo", "carico", "recupero", "training_effect_aerobico", "zone_fc"])
    a = att[(att["data"] >= INIZIO) & (att["data"] <= FINE)].sort_values("inizio", ascending=False)
    if a.empty:
        vuoto()
    else:
        con_passo = a["tipo"].str.contains("running|walking|hiking", na=False) & (a["distanza_m"] > 0)
        tabella = pd.DataFrame({
            tr("Data", "Date"): a["data"].map(data_lunga),
            tr("Tipo", "Type"): a["tipo"].map(lambda t: traduci(TIPI_ATTIVITA, t)),
            tr("Distanza (km)", "Distance (km)"): (a["distanza_m"] / 1000).round(1),
            tr("Durata", "Duration"): (a["durata_s"] / 60).map(ore_min),
            tr("Passo (/km)", "Pace (/km)"): a["passo_s_km"].where(con_passo).map(passo),
            tr("Carico", "Load"): a["carico"].round(0),
            tr("Recupero (h)", "Recovery (h)"): (a["recupero_min"] / 60).round(0),
            tr("TE aerobico", "Aerobic TE"): a["te_aerobico"].round(1),
            tr("Note", "Notes"): a["plausibile"].map({0: tr("dati impossibili, escluso dai calcoli",
                                                           "impossible data, left out of calculations"), 1: ""}),
        })
        st.dataframe(tabella, hide_index=True, width="stretch", height=300)
        nota(riassunti.attivita(PERIODO))

st.caption(tr("Stato di forma, carico acuto/cronico e ACWR sono calcolati da questo programma (vedi metrics.py), non sono numeri "
              "ufficiali Garmin. Il tempo di recupero viene da un campo non documentato del file .FIT. Non è un parere medico.",
              "Training state, acute/chronic load and ACWR are calculated by this program (see metrics.py), they are not official "
              "Garmin numbers. Recovery time comes from an undocumented field of the .FIT file. This is not medical advice."))
