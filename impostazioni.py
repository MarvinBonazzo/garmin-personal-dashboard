"""
Lettura e scrittura delle impostazioni locali nel file .env (chiave API e lingua).

Il file .env resta SOLO sul tuo computer: è escluso da git e non viene mai inviato a nessuno,
tranne la chiave che va a Garmin per ottenere l'accesso ai tuoi dati.
"""

import os
from pathlib import Path

FILE_ENV = Path(".env")


def leggi():
    """Dizionario con le impostazioni del file .env (vuoto se il file non c'è)."""
    valori = {}
    if FILE_ENV.exists():
        for riga in FILE_ENV.read_text(encoding="utf-8").splitlines():
            if "=" in riga and not riga.strip().startswith("#"):
                nome, valore = riga.split("=", 1)
                valori[nome.strip()] = valore.strip().strip('"').strip("'")
    return valori


def chiave_presente():
    return bool(os.getenv("GARMIN_API_KEY") or leggi().get("GARMIN_API_KEY"))


def salva(**nuovi):
    """Aggiorna (o aggiunge) delle voci nel file .env, lasciando invariate le altre.
    Esempio: salva(GARMIN_API_KEY="...", LINGUA="it")"""
    righe = FILE_ENV.read_text(encoding="utf-8").splitlines() if FILE_ENV.exists() else []
    fatti = set()
    for i, riga in enumerate(righe):
        nome = riga.split("=", 1)[0].strip()
        if nome in nuovi and not riga.strip().startswith("#"):
            righe[i] = f"{nome}={nuovi[nome]}"
            fatti.add(nome)
    righe += [f"{nome}={valore}" for nome, valore in nuovi.items() if nome not in fatti]
    FILE_ENV.write_text("\n".join(righe) + "\n", encoding="utf-8")
    try:
        os.chmod(FILE_ENV, 0o600)      # leggibile solo dal tuo utente
    except OSError:
        pass
    os.environ.update({k: str(v) for k, v in nuovi.items()})   # vale subito, senza riavviare


def rimuovi_chiave():
    """Toglie la chiave dal file .env (per scollegare l'account o cambiarla)."""
    if FILE_ENV.exists():
        righe = [r for r in FILE_ENV.read_text(encoding="utf-8").splitlines()
                 if r.split("=", 1)[0].strip() != "GARMIN_API_KEY"]
        FILE_ENV.write_text("\n".join(righe) + "\n", encoding="utf-8")
    os.environ.pop("GARMIN_API_KEY", None)
