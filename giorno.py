"""
Dati di un singolo giorno, per la vista "1 giorno" della dashboard:
  - battito di tutta la giornata (un valore ogni 2 minuti)
  - HRV della notte (una lettura ogni 5 minuti) con la tua fascia normale
  - Body Battery: i punti chiave della giornata e gli eventi (sonno, attività)

Sono 3 richieste a Garmin per giorno. Le risposte vengono salvate nel database (tabella intraday)
così la volta dopo si aprono subito. Il giorno di oggi si riscarica se il salvataggio ha più di 15 minuti.
"""

import json
from datetime import date, datetime, timedelta

import db
from garmin_client import GarminClient

MINUTI_VALIDITA_OGGI = 15


def _scarica(client, tipo, giorno):
    g = giorno.isoformat()
    if tipo == "battito":
        r = client.get("/wellness-service/wellness/dailyHeartRate", {"date": g})
    elif tipo == "hrv":
        r = client.get(f"/hrv-service/hrv/{g}")
    elif tipo == "body_battery":
        r = client.get("/wellness-service/wellness/bodyBattery/reports/daily", {"startDate": g, "endDate": g})
    else:
        raise ValueError(tipo)
    return r.json() if r.status_code == 200 and r.content else None


def dati_giorno(percorso_db, giorno, chiave):
    """Restituisce {"battito": ..., "hrv": ..., "body_battery": ...} per un giorno (date).
    Ogni voce è la risposta di Garmin oppure None se quel giorno non ci sono dati."""
    conn = db.connetti(percorso_db)
    risultato, client = {}, None
    try:
        for tipo in ("battito", "hrv", "body_battery"):
            riga = conn.execute("SELECT contenuto, salvato_il FROM intraday WHERE data=? AND tipo=?",
                                (giorno.isoformat(), tipo)).fetchone()
            scaduto = riga is not None and giorno >= date.today() - timedelta(days=1) and \
                datetime.fromisoformat(riga[1]) < datetime.now() - timedelta(minutes=MINUTI_VALIDITA_OGGI)
            if riga is None or scaduto:
                client = client or GarminClient(chiave)
                contenuto = _scarica(client, tipo, giorno)
                conn.execute("INSERT OR REPLACE INTO intraday (data, tipo, contenuto, salvato_il) VALUES (?, ?, ?, ?)",
                             (giorno.isoformat(), tipo, json.dumps(contenuto), datetime.now().isoformat(timespec="seconds")))
                conn.commit()
                risultato[tipo] = contenuto
            else:
                risultato[tipo] = json.loads(riga[0])
    finally:
        conn.close()
    # Body Battery: la risposta è una lista con un elemento per giorno
    bb = risultato.get("body_battery")
    risultato["body_battery"] = bb[0] if isinstance(bb, list) and bb else None
    return risultato
