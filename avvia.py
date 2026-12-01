"""
Avvio dell'applicazione con un doppio clic (lo usano "Garmin Dashboard.app" su Mac,
"Avvia Garmin Dashboard.bat" su Windows e "avvia.sh" su Linux).

Cosa fa:
  1. cerca sul computer un Python abbastanza recente (3.10 o più);
  2. la prima volta crea l'ambiente .venv e installa le librerie (qualche minuto);
  3. avvia la dashboard e la apre nel browser;
  4. resta in attesa finché la dashboard è aperta (si chiude dal menu Impostazioni dell'app).

Usa solo la libreria standard di Python, così funziona anche prima di installare il resto.
"""

import glob
import hashlib
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

CARTELLA = Path(__file__).resolve().parent
os.chdir(CARTELLA)
LOG = CARTELLA / "data" / "avvio.log"
WINDOWS = os.name == "nt"
MAC = sys.platform == "darwin"
PYTHON_MINIMO = (3, 10)


# ----------------------------------------------------------------------
# Messaggi all'utente (finestre del sistema, perché non c'è un terminale)
# ----------------------------------------------------------------------
def lingua():
    env = CARTELLA / ".env"
    if env.exists():
        for riga in env.read_text(encoding="utf-8").splitlines():
            if riga.startswith("LINGUA="):
                return riga.split("=", 1)[1].strip()
    return "it"


def tr(it, en):
    return en if lingua() == "en" else it


def finestra(testo, errore=False):
    """Mostra un messaggio in una finestra del sistema operativo."""
    print(testo)
    try:
        if MAC:
            testo_sicuro = testo.replace('"', "'")
            icona = "stop" if errore else "note"
            subprocess.run(["osascript", "-e", f'display dialog "{testo_sicuro}" with title "Garmin Dashboard" '
                                              f'buttons {{"OK"}} default button "OK" with icon {icona}'], check=False)
        elif WINDOWS:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, testo, "Garmin Dashboard", 0x10 if errore else 0x40)
        elif shutil.which("zenity"):
            subprocess.run(["zenity", "--error" if errore else "--info", "--title=Garmin Dashboard", f"--text={testo}"], check=False)
    except Exception:
        pass


def notifica(testo):
    """Avviso discreto (senza bottoni) per le operazioni lunghe."""
    print(testo)
    try:
        if MAC:
            subprocess.run(["osascript", "-e", f'display notification "{testo}" with title "Garmin Dashboard"'], check=False)
        elif not WINDOWS and shutil.which("notify-send"):
            subprocess.run(["notify-send", "Garmin Dashboard", testo], check=False)
    except Exception:
        pass


def registra(testo):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + testo + "\n")


# ----------------------------------------------------------------------
# 1. Trovare Python
# ----------------------------------------------------------------------
def versione(comando):
    """Versione di un Python, come tupla (3, 12); None se non funziona."""
    try:
        uscita = subprocess.run(comando + ["-c", "import sys; print(sys.version_info[0], sys.version_info[1])"],
                                capture_output=True, text=True, timeout=20)
        major, minor = uscita.stdout.split()
        return int(major), int(minor)
    except Exception:
        return None


def trova_python():
    """Il Python più recente tra quelli installati (almeno 3.10)."""
    candidati = [[sys.executable]]
    for nome in ["python3.13", "python3.12", "python3.11", "python3.10", "python3", "python"]:
        if shutil.which(nome):
            candidati.append([shutil.which(nome)])
    if WINDOWS and shutil.which("py"):
        candidati.append([shutil.which("py"), "-3"])
    for percorso in ["/opt/homebrew/bin/python3", "/usr/local/bin/python3", os.path.expanduser("~/.pyenv/shims/python3"),
                     *glob.glob("/Library/Frameworks/Python.framework/Versions/3.*/bin/python3"),
                     *glob.glob(os.path.expanduser("~/AppData/Local/Programs/Python/Python3*/python.exe"))]:
        if os.path.exists(percorso):
            candidati.append([percorso])
    migliore, v_migliore = None, None
    for c in candidati:
        v = versione(c)
        if v and v >= PYTHON_MINIMO and (v_migliore is None or v > v_migliore):
            migliore, v_migliore = c, v
    return migliore


# ----------------------------------------------------------------------
# 2. Ambiente .venv e librerie
# ----------------------------------------------------------------------
def python_venv():
    return CARTELLA / ".venv" / ("Scripts/python.exe" if WINDOWS else "bin/python")


def prepara_ambiente():
    venv = python_venv()
    v = versione([str(venv)]) if venv.exists() else None
    if not v or v < PYTHON_MINIMO:
        python = trova_python()
        if not python:
            finestra(tr("Serve Python 3.10 o più recente, ma non l'ho trovato sul computer.\n\n"
                        "Scaricalo da https://www.python.org/downloads/ , installalo e poi riapri Garmin Dashboard.",
                        "Python 3.10 or newer is needed, but I couldn't find it on this computer.\n\n"
                        "Download it from https://www.python.org/downloads/ , install it and open Garmin Dashboard again."),
                     errore=True)
            webbrowser.open("https://www.python.org/downloads/")
            sys.exit(1)
        if (CARTELLA / ".venv").exists():
            shutil.rmtree(CARTELLA / ".venv")      # ambiente vecchio con un Python troppo vecchio
        notifica(tr("Prima apertura: preparo il programma, può richiedere qualche minuto...",
                    "First launch: setting up the program, this can take a few minutes..."))
        registra("creo .venv con " + " ".join(python))
        subprocess.run(python + ["-m", "venv", str(CARTELLA / ".venv")], check=True)

    # Installa (o aggiorna) le librerie solo se requirements.txt è cambiato dall'ultima volta
    requisiti = (CARTELLA / "requirements.txt").read_bytes()
    impronta = hashlib.sha256(requisiti).hexdigest()
    segno = CARTELLA / ".venv" / "requisiti_installati.txt"
    if not segno.exists() or segno.read_text().strip() != impronta:
        notifica(tr("Installo le librerie necessarie (solo la prima volta)...",
                    "Installing the required libraries (first time only)..."))
        with open(LOG, "a", encoding="utf-8") as log:
            esito = subprocess.run([str(python_venv()), "-m", "pip", "install", "--disable-pip-version-check",
                                    "-r", "requirements.txt"], stdout=log, stderr=subprocess.STDOUT)
        if esito.returncode != 0:
            finestra(tr(f"Non sono riuscito a installare le librerie. Controlla la connessione a internet e riprova.\n\nDettagli in: {LOG}",
                        f"Could not install the libraries. Check your internet connection and try again.\n\nDetails in: {LOG}"),
                     errore=True)
            sys.exit(1)
        segno.write_text(impronta)


# ----------------------------------------------------------------------
# 3. Avvio della dashboard
# ----------------------------------------------------------------------
def dashboard_attiva(porta):
    try:
        with urllib.request.urlopen(f"http://localhost:{porta}/_stcore/health", timeout=2) as r:
            return r.read().decode().strip() == "ok"
    except Exception:
        return False


def porta_libera(porta):
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", porta)) != 0


def main():
    prepara_ambiente()

    # Se la dashboard è già aperta, basta mostrarla di nuovo nel browser
    for porta in range(8501, 8511):
        if dashboard_attiva(porta):
            webbrowser.open(f"http://localhost:{porta}")
            return
    porta = next((p for p in range(8501, 8521) if porta_libera(p)), 8501)

    registra(f"avvio la dashboard sulla porta {porta}")
    with open(LOG, "a", encoding="utf-8") as log:
        server = subprocess.Popen([str(python_venv()), "-m", "streamlit", "run", "app.py",
                                   "--server.headless", "true", "--server.port", str(porta),
                                   "--browser.gatherUsageStats", "false"], stdout=log, stderr=subprocess.STDOUT)
    for _ in range(120):            # aspetta fino a 60 secondi che la dashboard sia pronta
        if dashboard_attiva(porta):
            break
        if server.poll() is not None:
            finestra(tr(f"La dashboard non è partita. Dettagli in: {LOG}", f"The dashboard did not start. Details in: {LOG}"),
                     errore=True)
            sys.exit(1)
        time.sleep(0.5)
    webbrowser.open(f"http://localhost:{porta}")
    if WINDOWS:
        print(tr("\nGarmin Dashboard è aperta nel browser. Non chiudere questa finestra finché la usi:\n"
                 "per uscire usa Impostazioni > Chiudi l'applicazione nella dashboard.",
                 "\nGarmin Dashboard is open in your browser. Keep this window open while you use it:\n"
                 "to quit use Settings > Quit the application in the dashboard."))
    server.wait()                   # finisce quando chiudi l'applicazione dalla dashboard


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        registra(f"errore: {e}")
        finestra(tr(f"Si è verificato un errore: {e}\n\nDettagli in: {LOG}", f"An error occurred: {e}\n\nDetails in: {LOG}"),
                 errore=True)
        sys.exit(1)
