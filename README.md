# Garmin Personal Dashboard

Repository: https://github.com/MarvinBonazzo/garmin-personal-dashboard

[Italiano](#italiano) | [English](#english)

A Grafana-style dashboard for your own Garmin data, built **only** with the official
[Garmin Connect Personal API](https://developer.garmin.com/gc-developer-program/personal/personal-api).
Open it with a double click, paste your API key, and it does the rest. Everything runs on your
computer: your API key and your data never leave it.

---

## Italiano

Dashboard in stile Grafana dei tuoi dati Garmin, costruita **solo** con la Garmin Connect Personal API
ufficiale. Si apre con un doppio clic, chiede la chiave, scarica i dati e mostra la dashboard: niente terminale.
Funziona tutto sul tuo computer: la chiave API e i dati restano lì. Interfaccia in italiano o inglese.

### Cosa serve

1. **Python 3.10 o più recente.** Se non ce l'hai, scaricalo da https://www.python.org/downloads/ e installalo
   (su Windows spunta "Add python.exe to PATH" durante l'installazione).
2. **La tua Garmin Connect Personal API key**, dal programma
   [Garmin Connect Personal API](https://developer.garmin.com/gc-developer-program/personal/personal-api).

### Come si usa

1. **Scarica il programma**: in alto in questa pagina premi il pulsante verde **Code**, poi **Download ZIP**,
   e decomprimi la cartella dove preferisci (per esempio in Documenti).
2. **Aprilo con un doppio clic**:
   - **Mac**: `Garmin Dashboard` (l'app nella cartella)
   - **Windows**: `Avvia Garmin Dashboard.bat`
   - **Linux**: `avvia.sh`
3. La **prima volta** il programma si prepara da solo (qualche minuto: installa le librerie che gli servono),
   poi si apre nel browser.
4. **Incolla la tua API key** e premi "Collega e scarica i miei dati". La chiave viene controllata subito con Garmin.
5. Una barra mostra il **download dello storico** (di solito pochi minuti). Alla fine si apre la dashboard.
   Due cose più lente (età fitness e tempo di recupero dai file .FIT) continuano in background:
   puoi già usare la dashboard, un avviso in alto ti dice quando hanno finito.

Le volte successive basta il doppio clic: la dashboard si apre direttamente. Per scaricare i dati nuovi premi
**Aggiorna dati**. Per uscire: **Impostazioni**, **Chiudi l'applicazione**.

**Mac, prima apertura.** Il programma non è firmato da Apple, quindi macOS potrebbe bloccarlo. In quel caso:
clic destro su `Garmin Dashboard`, **Apri**, poi ancora **Apri**. Sulle versioni più recenti di macOS vai invece in
Impostazioni di Sistema, Privacy e sicurezza, e premi **Apri comunque** accanto al messaggio su Garmin Dashboard.
Basta farlo una volta.

**Windows.** Resta aperta una finestra nera: è il programma che lavora, non chiuderla mentre usi la dashboard.

### Cosa trovi nella dashboard

- Periodi selezionabili: 7 giorni, 30 giorni, 3 mesi, 1 anno.
- Sonno, HRV, battito a riposo, Body Battery e stress, carico di allenamento, VO2 max, passi, attività.
- Sotto ogni grafico un riassunto in parole semplici, con confronti espliciti con il periodo precedente.
- Un'icona (i) accanto a ogni termine tecnico, con una spiegazione semplice.
- **I giorni in cui l'orologio non è stato indossato abbastanza sono esclusi** da medie e grafici.
- Metriche che l'API non fornisce, calcolate dal programma: carico acuto/cronico, ACWR, stato di forma.
- Esportazione in Excel, CSV o JSON (pulsante **Esporta**).
- Lingua italiano o inglese (in alto a destra).

### Impostazioni

- **Cambia API key**: scollega l'account e torna alla schermata della chiave. Se colleghi un account diverso,
  spunta "Cancella anche i dati scaricati su questo computer".
- **Chiudi l'applicazione**: spegne il programma.

### Privacy

- La chiave viene salvata solo nel file `.env` nella cartella del programma, leggibile solo dal tuo utente,
  e viene inviata solo a Garmin per ottenere l'accesso ai tuoi dati.
- I dati scaricati restano nella cartella `data/` sul tuo computer.
- Il programma fa solo letture: non modifica niente sul tuo account Garmin.

### Giorni senza orologio

Garmin misura lo stress solo quando l'orologio è al polso: il tempo in cui non lo indossi finisce nello
stress "non classificato". Da qui il programma ricava le ore di orologio indossato e:
- **esclude un giorno** (passi, stress, Body Battery, battito, calorie) se l'orologio è rimasto senza
  misurare per più di 5 ore, o se la giornata non è ancora finita;
- **esclude una notte** (sonno e HRV) se in quel giorno l'orologio è stato tolto a lungo e il sonno
  registrato dura meno di 5 ore.

Le soglie sono in cima a `metrics.py`. L'export contiene comunque i valori originali, con le colonne
`giorno_valido` e `notte_valida`.

### Note

- Il **tempo di recupero** non è un campo ufficiale dell'API: viene letto da una posizione non documentata
  del file .FIT. Confrontalo ogni tanto con quello che mostra l'orologio.
- Stato di forma, carico acuto/cronico e ACWR sono calcoli di questo programma, non numeri ufficiali Garmin.
- Le attività con dati impossibili (per esempio una "corsa" a velocità da auto) sono escluse dai calcoli.
- Non è un dispositivo medico e non dà pareri medici. Progetto indipendente, non affiliato a Garmin.

### Uso avanzato (terminale)

Se preferisci il terminale: crea l'ambiente con `python3 -m venv .venv` e `.venv/bin/pip install -r requirements.txt`,
copia `.env.example` in `.env` e inserisci la chiave, poi:

```bash
.venv/bin/python sync.py
```

```bash
.venv/bin/streamlit run app.py
```

```bash
.venv/bin/python export.py --periodo 30 --formato xlsx
```

`sync.py` accetta `--fase base` (dati giornalieri e attività), `--fase extra` (età fitness e .FIT) o `--fase tutto` (predefinito).

**Aggiornamento automatico ogni giorno.** Su Mac crea `~/Library/LaunchAgents/garmin.dashboard.sync.plist`
(sostituisci `/PERCORSO/garmin-personal-dashboard` con la cartella del programma) e attivalo con
`launchctl load ~/Library/LaunchAgents/garmin.dashboard.sync.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>garmin.dashboard.sync</string>
  <key>WorkingDirectory</key><string>/PERCORSO/garmin-personal-dashboard</string>
  <key>ProgramArguments</key>
  <array>
    <string>/PERCORSO/garmin-personal-dashboard/.venv/bin/python</string>
    <string>sync.py</string>
  </array>
  <key>StartCalendarInterval</key>
  <dict><key>Hour</key><integer>9</integer><key>Minute</key><integer>30</integer></dict>
  <key>StandardOutPath</key><string>/PERCORSO/garmin-personal-dashboard/data/sync_automatico.log</string>
  <key>StandardErrorPath</key><string>/PERCORSO/garmin-personal-dashboard/data/sync_automatico.log</string>
</dict>
</plist>
```

Su Linux: `crontab -e` con `30 9 * * * cd /PERCORSO/garmin-personal-dashboard && .venv/bin/python sync.py`.
Su Windows: Utilità di pianificazione, programma `.venv\Scripts\python.exe`, argomento `sync.py`,
"Inizia in" = cartella del programma.

### File del progetto

| File | Cosa fa |
|---|---|
| `Garmin Dashboard.app`, `Avvia Garmin Dashboard.bat`, `avvia.sh` | avvio con doppio clic (Mac, Windows, Linux) |
| `avvia.py` | prepara Python e librerie, avvia la dashboard e apre il browser |
| `app.py` | la dashboard (Streamlit + Plotly), con le schermate della chiave e del caricamento |
| `sync.py` | scarica i dati da Garmin nel database locale `data/garmin.db` |
| `garmin_client.py` | accesso alla Personal API: token, verifica della chiave, pause, gestione del 429 |
| `impostazioni.py` | salvataggio della chiave e della lingua nel file `.env` |
| `db.py` | schema del database e funzioni per leggere e scrivere |
| `metrics.py` | formule e parametri: giorni senza orologio, carico, ACWR, stato di forma |
| `riassunti.py` | i riassunti a parole sotto i grafici |
| `glossario.py` | i testi delle spiegazioni (i) e la legenda dell'export |
| `lingua.py` | italiano / inglese |
| `export.py` | esportazione in Excel, CSV, JSON |

---

## English

A Grafana-style dashboard for your own Garmin data, built **only** with the official Garmin Connect
Personal API. Double-click to open, paste your key, and it downloads your data and shows the dashboard:
no terminal needed. Everything runs on your computer. Interface in Italian or English.

### What you need

1. **Python 3.10 or newer**, from https://www.python.org/downloads/ (on Windows tick "Add python.exe to PATH").
2. **Your Garmin Connect Personal API key**, from the
   [Garmin Connect Personal API](https://developer.garmin.com/gc-developer-program/personal/personal-api) program.

### How to use it

1. **Download**: press the green **Code** button at the top of this page, then **Download ZIP**, and unzip the folder.
2. **Double-click**: `Garmin Dashboard` on Mac, `Avvia Garmin Dashboard.bat` on Windows, `avvia.sh` on Linux.
3. The **first time** it sets itself up (a few minutes), then opens in your browser.
4. Choose **English** at the top, **paste your API key** and press "Connect and download my data".
5. A progress bar shows the **history download** (usually a few minutes), then the dashboard opens.
   Fitness age and recovery time (.FIT files) keep downloading in the background while you use it.

Next time just double-click. Press **Refresh data** to get new data; quit with **Settings**, **Quit the application**.

**Mac, first launch.** The app is not signed by Apple, so macOS may block it: right-click `Garmin Dashboard`,
**Open**, then **Open** again; on recent macOS versions go to System Settings, Privacy & Security, and press
**Open Anyway**. You only need to do this once.

**Windows.** A black window stays open: that's the program running, don't close it while you use the dashboard.

### Privacy

The key is saved only in the `.env` file in the program folder and is sent only to Garmin. Downloaded data stays
in the `data/` folder on your computer. The program is read-only: nothing on your Garmin account is changed.

### Days without the watch

Garmin only measures stress while the watch is on your wrist. From this the program works out the hours the watch
was worn and leaves out days with more than 5 unmeasured hours (and today, which isn't over yet), and nights when
the watch was off for long that day and the recorded sleep is under 5 hours. Thresholds are at the top of `metrics.py`.

### Notes

- **Recovery time** is not an official API field: it is read from an undocumented location in the .FIT file.
- Training state, acute/chronic load and ACWR are calculated by this program, not official Garmin numbers.
- Not a medical device and not medical advice. Independent project, not affiliated with Garmin.

### Advanced use (terminal)

See the Italian section above for the terminal commands (`sync.py`, `streamlit run app.py`, `export.py`)
and the daily automatic sync setup: they are the same in both languages.

## License

MIT, see [LICENSE](LICENSE).
