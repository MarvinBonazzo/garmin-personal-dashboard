"""
Client minimale per la Garmin Connect Personal API.

Cosa fa:
  1. legge la API key dal file .env (variabile GARMIN_API_KEY);
  2. la scambia con un access token OAuth2 (valido 24 ore);
  3. tiene il token SOLO in memoria (mai su file, mai a schermo);
  4. offre una funzione get() che fa esclusivamente richieste GET,
     con una pausa tra una chiamata e l'altra e i ritentativi in caso di 429.

Uso:
    from garmin_client import GarminClient
    client = GarminClient()
    risposta = client.get("/userprofile-service/userprofile/settings")
"""

import os
import time

import requests
from dotenv import load_dotenv

from lingua import tr

# Indirizzo base delle API (preso dallo Swagger, sezione "servers")
BASE_URL = "https://personal.connectapi.garmin.com"

# Indirizzo dove si scambia la API key con il token
TOKEN_URL = (
    "https://personal.connectapi.garmin.com/personalapitoken-service"
    "/personal-api/personal-api-key/token"
)

PAUSA_TRA_CHIAMATE = 1.5     # secondi di attesa prima di ogni chiamata
MAX_TENTATIVI_429 = 3        # quante volte riprovare se Garmin risponde 429 (poi ci si ferma)
TIMEOUT = 60                 # secondi massimi di attesa per una risposta


class TroppeRichieste(Exception):
    """Garmin ha risposto 429 (troppe richieste) anche dopo tutti i tentativi."""


class GarminClient:
    def __init__(self):
        # Carica le variabili dal file .env nella cartella corrente
        load_dotenv()
        self._api_key = os.getenv("GARMIN_API_KEY")
        if not self._api_key:
            raise SystemExit(tr("Manca GARMIN_API_KEY nel file .env (copia .env.example in .env e inserisci la tua chiave)",
                                "GARMIN_API_KEY is missing from the .env file (copy .env.example to .env and add your key)"))
        self._token = None          # il token vive solo qui, in memoria
        self._ultima_chiamata = 0.0

    # ------------------------------------------------------------------
    # Token
    # ------------------------------------------------------------------
    def _nascondi_segreti(self, testo):
        """Toglie chiave e token da un testo prima di stamparlo, per sicurezza."""
        testo = str(testo)
        for segreto in (self._api_key, self._token):
            if segreto:
                testo = testo.replace(segreto, "<nascosto>")
        return testo

    def ottieni_token(self):
        """Chiede a Garmin un nuovo access token usando la API key.

        È l'unica richiesta POST del progetto: serve solo a ottenere il token
        e non modifica nulla sull'account.
        """
        risposta = requests.post(
            TOKEN_URL,
            headers={"Authorization": f"ApiKey {self._api_key}"},
            timeout=TIMEOUT,
        )
        if risposta.status_code != 200:
            raise SystemExit(
                tr("Impossibile ottenere il token", "Could not get the access token") + f": HTTP {risposta.status_code} - "
                f"{self._nascondi_segreti(risposta.text[:300])}"
            )
        # Garmin restituisce il token come testo semplice (un JWT, del tipo
        # "eyJ...xxx.yyy"), non come JSON. Gestiamo comunque anche il caso JSON.
        testo = risposta.text.strip()
        if testo.startswith("{"):
            dati = risposta.json()
            testo = dati.get("access_token") or dati.get("accessToken") or ""
        self._token = testo
        if not self._token:
            raise SystemExit(tr("Token non trovato nella risposta di Garmin.", "Token not found in Garmin's response."))
        print(tr("Token ottenuto (tenuto solo in memoria).", "Access token obtained (kept in memory only)."))

    # ------------------------------------------------------------------
    # Richieste GET
    # ------------------------------------------------------------------
    def get(self, percorso, params=None):
        """Fa una richiesta GET e restituisce l'oggetto risposta di requests.

        - aspetta PAUSA_TRA_CHIAMATE secondi dalla chiamata precedente;
        - se riceve 429 (troppe richieste) aspetta sempre di più e riprova;
          dopo MAX_TENTATIVI_429 tentativi falliti solleva TroppeRichieste;
        - se riceve 401 (token scaduto) chiede un nuovo token e riprova una volta.
        """
        if self._token is None:
            self.ottieni_token()

        url = BASE_URL + percorso
        token_rinnovato = False
        attesa_429 = 2  # secondi: raddoppia a ogni 429 (2, 4, 8)

        for tentativo in range(MAX_TENTATIVI_429 + 1):
            # Pausa di cortesia tra una chiamata e l'altra
            trascorso = time.time() - self._ultima_chiamata
            if trascorso < PAUSA_TRA_CHIAMATE:
                time.sleep(PAUSA_TRA_CHIAMATE - trascorso)

            # requests.get fa SOLO letture: nessun dato viene modificato
            risposta = requests.get(
                url,
                params=params,
                headers={"Authorization": f"Bearer {self._token}"},
                timeout=TIMEOUT,
            )
            self._ultima_chiamata = time.time()

            if risposta.status_code == 429:
                # Se Garmin dice quanto aspettare (header Retry-After) lo rispettiamo
                retry_after = risposta.headers.get("Retry-After", "")
                secondi = int(retry_after) if retry_after.isdigit() else attesa_429
                print(tr(f"  429 ricevuto: aspetto {secondi} s e riprovo...", f"  429 received: waiting {secondi} s and retrying..."))
                time.sleep(secondi)
                attesa_429 *= 2
                continue

            if risposta.status_code == 401 and not token_rinnovato:
                print(tr("  401 ricevuto: chiedo un nuovo token e riprovo...", "  401 received: requesting a new token and retrying..."))
                self.ottieni_token()
                token_rinnovato = True
                continue

            return risposta

        # Siamo qui solo se anche l'ultimo tentativo ha ricevuto 429
        raise TroppeRichieste(
            tr(f"Garmin ha risposto 429 (troppe richieste) {MAX_TENTATIVI_429 + 1} volte di fila per {percorso}.",
               f"Garmin answered 429 (too many requests) {MAX_TENTATIVI_429 + 1} times in a row for {percorso}.")
        )
