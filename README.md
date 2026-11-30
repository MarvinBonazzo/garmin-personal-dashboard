# Garmin Personal Dashboard

Repository: https://github.com/MarvinBonazzo/garmin-personal-dashboard

[Italiano](#italiano) | [English](#english)

A Grafana-style dashboard for your own Garmin data, built **only** with the official
[Garmin Connect Personal API](https://developer.garmin.com/gc-developer-program/personal/personal-api).
Everything runs on your computer: your API key and your data never leave it.

---

## Italiano

Dashboard in stile Grafana dei tuoi dati Garmin, costruita **solo** con la Garmin Connect Personal API
ufficiale. Funziona tutto sul tuo computer: la chiave API e i dati restano lì, in un database SQLite locale.
Interfaccia in **italiano o inglese** (selettore in alto a destra).

### Cosa fa

- Scarica tutto lo storico disponibile (sonno, HRV, battito, Body Battery, stress, passi, attività,
  VO2 max, età fitness) e poi solo i giorni nuovi.
- Mostra una dashboard con periodi selezionabili: 7 giorni, 30 giorni, 3 mesi, 1 anno.
- Sotto ogni grafico c'è un riassunto in parole semplici, con confronti espliciti con il periodo precedente.
- Ogni termine tecnico ha un'icona (i) con una spiegazione semplice.
- **I giorni in cui l'orologio non è stato indossato abbastanza vengono esclusi** da medie e grafici.
- Calcola metriche che l'API non fornisce: carico acuto/cronico, ACWR, stato di forma.
- Esporta i dati in Excel, CSV o JSON.

### Requisiti

- Python 3.10 o più recente
- Una **Garmin Connect Personal API key**: la ottieni dal programma
  [Garmin Connect Personal API](https://developer.garmin.com/gc-developer-program/personal/personal-api).

### Installazione

```bash
git clone https://github.com/MarvinBonazzo/garmin-personal-dashboard.git
```

```bash
cd garmin-personal-dashboard
```

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

Su Windows usa `.venv\Scripts\pip` e `.venv\Scripts\python` al posto di `.venv/bin/pip` e `.venv/bin/python`.

Poi copia il file di esempio e scrivi dentro la tua chiave:

```bash
cp .env.example .env
```

Apri `.env` con un editor di testo e sostituisci il testo di esempio con la tua chiave. `LINGUA` può essere `it` o `en`.
Il file `.env` è escluso da git: **non condividerlo mai**.

### Prima sincronizzazione

```bash
.venv/bin/python sync.py
```

La prima volta:
1. cerca da quando esistono i tuoi dati giornalieri e le tue attività;
2. scarica tutto lo storico, con una pausa tra una chiamata e l'altra per rispettare i limiti di Garmin;
3. scarica i file .FIT delle attività per leggere il tempo di recupero (restano in `data/fit/`).

Può richiedere da qualche minuto a un'ora, a seconda di quanto storico hai. Se si interrompe
(anche per un errore 429 di Garmin), rilancialo: riparte da dove si era fermato.
Le volte successive scarica solo i giorni nuovi più gli ultimi 3: bastano pochi secondi.

### Avviare la dashboard

```bash
.venv/bin/streamlit run app.py
```

Si apre nel browser (di solito su http://localhost:8501). Per chiuderla premi `Ctrl+C` nel terminale.

Dalla dashboard puoi scegliere il periodo e la lingua, premere **Aggiorna dati** per lanciare la sincronizzazione
ed **Esporta** per scaricare i dati del periodo.

### Esportare da terminale

```bash
.venv/bin/python export.py --periodo 30
```

`--periodo` può essere 7, 30, 90 o 365; `--formato` può essere `xlsx`, `csv` o `json` (senza, li crea tutti);
`--lingua it` o `--lingua en` sceglie la lingua di fogli e colonne. I file finiscono in `export/`.

### Aggiornare i dati ogni giorno in automatico

**macOS (launchd).** Crea il file `~/Library/LaunchAgents/garmin.dashboard.sync.plist` con questo contenuto,
sostituendo `/PERCORSO/garmin-personal-dashboard` con il percorso della cartella del progetto:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>garmin.dashboard.sync</string>
  <key>WorkingDirectory</key>
  <string>/PERCORSO/garmin-personal-dashboard</string>
  <key>ProgramArguments</key>
  <array>
    <string>/PERCORSO/garmin-personal-dashboard/.venv/bin/python</string>
    <string>sync.py</string>
  </array>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key><integer>9</integer>
    <key>Minute</key><integer>30</integer>
  </dict>
  <key>StandardOutPath</key>
  <string>/PERCORSO/garmin-personal-dashboard/data/sync_automatico.log</string>
  <key>StandardErrorPath</key>
  <string>/PERCORSO/garmin-personal-dashboard/data/sync_automatico.log</string>
</dict>
</plist>
```

Poi attivalo (parte ogni giorno alle 9:30, o appena il Mac si riaccende):

```bash
launchctl load ~/Library/LaunchAgents/garmin.dashboard.sync.plist
```

Se il progetto è nella Scrivania o in Documenti e nel log trovi "Operation not permitted", dai a
`.venv/bin/python` l'accesso in Impostazioni di Sistema, Privacy e sicurezza, Accesso completo al disco,
oppure sposta il progetto in un'altra cartella.

**Linux (cron).** `crontab -e` e aggiungi:
`30 9 * * * cd /PERCORSO/garmin-personal-dashboard && .venv/bin/python sync.py >> data/sync_automatico.log 2>&1`

**Windows.** Utilità di pianificazione: nuova attività giornaliera con programma
`C:\PERCORSO\garmin-personal-dashboard\.venv\Scripts\python.exe`, argomento `sync.py`
e "Inizia in" impostato sulla cartella del progetto.

### Giorni senza orologio

Garmin misura lo stress solo quando l'orologio è al polso: il tempo in cui non lo indossi finisce nello
stress "non classificato". Da qui il programma ricava le ore di orologio indossato e:
- **esclude un giorno** (passi, stress, Body Battery, battito, calorie) se l'orologio è rimasto senza
  misurare per più di 5 ore, o se la giornata non è ancora finita;
- **esclude una notte** (sonno e HRV) se in quel giorno l'orologio è stato tolto a lungo e il sonno
  registrato dura meno di 5 ore.

I giorni esclusi non entrano nelle medie e nei grafici compaiono come buchi. Le soglie sono in cima a `metrics.py`.
L'export contiene comunque i valori originali, con le colonne `giorno_valido` e `notte_valida`.

### Metriche calcolate da questo programma (non ufficiali Garmin)

- **Carico acuto / cronico**: media del carico di allenamento degli ultimi 7 / 28 giorni (i giorni di riposo contano 0).
- **ACWR** = acuto diviso cronico. Sotto 0,8 in calo, 0,8-1,3 produttivo, 1,3-1,5 attenzione, sopra 1,5 sovraccarico.
  Servono almeno 28 giorni di dati.
- **Stato di forma** = zona dell'ACWR più andamento del VO2 max nelle ultime 4 settimane.

### File del progetto

| File | Cosa fa |
|---|---|
| `garmin_client.py` | accesso alla Personal API: token, pause tra le chiamate, gestione del 429 |
| `sync.py` | scarica i dati da Garmin nel database locale `data/garmin.db` |
| `db.py` | schema del database e funzioni per leggere e scrivere |
| `metrics.py` | formule e parametri: giorni senza orologio, carico, ACWR, stato di forma |
| `riassunti.py` | i riassunti a parole sotto i grafici |
| `glossario.py` | i testi delle spiegazioni (i) e la legenda dell'export |
| `lingua.py` | italiano / inglese |
| `app.py` | la dashboard (Streamlit + Plotly) |
| `export.py` | esportazione in Excel, CSV, JSON |

### Note

- Fa solo letture: nessuna modifica al tuo account Garmin. L'unica richiesta POST serve a ottenere il token.
- Il **tempo di recupero** non è un campo ufficiale dell'API: viene letto da una posizione non documentata
  del file .FIT. Confrontalo ogni tanto con quello che mostra l'orologio.
- Le attività con dati impossibili (per esempio una "corsa" a velocità da auto) sono escluse dai calcoli.
- Non è un dispositivo medico e non dà pareri medici.
- Progetto indipendente, non affiliato a Garmin.

---

## English

A Grafana-style dashboard for your own Garmin data, built **only** with the official Garmin Connect
Personal API. Everything runs on your computer: your API key and data stay there, in a local SQLite database.
The interface is in **Italian or English** (selector at the top right).

### What it does

- Downloads all available history (sleep, HRV, heart rate, Body Battery, stress, steps, activities,
  VO2 max, fitness age), then only new days.
- Shows a dashboard with selectable periods: 7 days, 30 days, 3 months, 1 year.
- Every chart has a plain-language summary below it, with explicit comparisons with the previous period.
- Every technical term has an (i) icon with a simple explanation.
- **Days when the watch was not worn enough are left out** of averages and charts.
- Calculates metrics the API does not provide: acute/chronic load, ACWR, training state.
- Exports data to Excel, CSV or JSON.

### Requirements

- Python 3.10 or newer
- A **Garmin Connect Personal API key**, from the
  [Garmin Connect Personal API](https://developer.garmin.com/gc-developer-program/personal/personal-api) program.

### Installation

```bash
git clone https://github.com/MarvinBonazzo/garmin-personal-dashboard.git
```

```bash
cd garmin-personal-dashboard
```

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

On Windows use `.venv\Scripts\pip` and `.venv\Scripts\python` instead of `.venv/bin/pip` and `.venv/bin/python`.

Then copy the example file and put your key in it:

```bash
cp .env.example .env
```

Open `.env` in a text editor and replace the placeholder with your key. Set `LINGUA=en` for English.
`.env` is excluded from git: **never share it**.

### First sync

```bash
.venv/bin/python sync.py
```

The first run finds how far back your data goes, downloads the whole history (pausing between calls to
respect Garmin's limits) and downloads activity .FIT files to read recovery time (kept in `data/fit/`).
It can take from a few minutes to an hour. If it stops (for example on a Garmin 429 error), run it again:
it resumes where it stopped. Later runs only fetch new days plus the last 3 and take a few seconds.

### Start the dashboard

```bash
.venv/bin/streamlit run app.py
```

It opens in your browser (usually http://localhost:8501). Press `Ctrl+C` in the terminal to stop it.
From the dashboard you can pick period and language, press **Refresh data** to sync and **Export** to download the period's data.

### Export from the terminal

```bash
.venv/bin/python export.py --period 30 --language en
```

`--period` can be 7, 30, 90 or 365; `--format` can be `xlsx`, `csv` or `json` (omit it to create all three).
Files are saved in `export/`.

### Daily automatic sync

Use the macOS launchd file, the Linux cron line or the Windows Task Scheduler setup described in the
Italian section above: they are the same, just replace `/PERCORSO/garmin-personal-dashboard`
with the path of your project folder.

### Days without the watch

Garmin only measures stress while the watch is on your wrist; time without it ends up as "uncategorized"
stress. From this the program derives the hours the watch was worn and:
- **leaves out a day** (steps, stress, Body Battery, heart rate, calories) if the watch went unmeasured
  for more than 5 hours, or if the day is not over yet;
- **leaves out a night** (sleep and HRV) if the watch was off for long that day and the recorded sleep is under 5 hours.

Thresholds are at the top of `metrics.py`. Exports keep the original values, with `day_valid` and `night_valid` columns.

### Metrics calculated by this program (not official Garmin)

- **Acute / chronic load**: average training load of the last 7 / 28 days (rest days count as 0).
- **ACWR** = acute divided by chronic. Below 0.8 detraining, 0.8-1.3 productive, 1.3-1.5 caution, above 1.5 overload.
- **Training state** = ACWR zone plus VO2 max trend over the last 4 weeks.

### Notes

- Read-only: nothing on your Garmin account is changed. The only POST request gets the access token.
- **Recovery time** is not an official API field: it is read from an undocumented location in the .FIT file.
- Activities with impossible data (for example a "run" at car speed) are left out of calculations.
- Not a medical device and not medical advice.
- Independent project, not affiliated with Garmin.

## License

MIT, see [LICENSE](LICENSE).
