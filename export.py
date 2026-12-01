"""
Esportazione dei dati di un periodo in Excel, CSV (in uno ZIP) o JSON.

Usato in due modi:
  - dalla dashboard (bottone "Esporta")
  - da terminale, senza aprire la dashboard:
        .venv/bin/python export.py --periodo 30
        .venv/bin/python export.py --periodo 365 --formato xlsx
    I file finiscono nella cartella export/. La lingua di colonne e fogli è quella
    di LINGUA nel file .env (oppure --lingua it / --lingua en).

Regole: una riga per giorno (o per attività), date AAAA-MM-GG, colonne con l'unità di misura,
giorni senza dati = cella vuota. I valori sono quelli originali di Garmin; le colonne
"giorno_valido" e "notte_valida" dicono se la dashboard li usa nelle medie.
"""

import argparse
import io
import json
import zipfile
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

import db
import glossario
import lingua
import metrics
from lingua import STATI_HRV, TIPI_ALLENAMENTO, TIPI_ATTIVITA, tr, traduci

PERIODI = {1: ("1giorno", "1day"), 7: ("7giorni", "7days"), 30: ("30giorni", "30days"), 90: ("3mesi", "3months"), 365: ("1anno", "1year")}


def nomi_fogli():
    return {"sonno": tr("Sonno", "Sleep"), "hrv": "HRV", "battito": tr("Battito", "HeartRate"),
            "bb": "BodyBattery_Stress", "movimento": tr("Movimento", "Movement"), "attivita": tr("Attività", "Activities"),
            "forma": tr("Forma", "Fitness"), "metriche": tr("Metriche_ricostruite", "Calculated_metrics"),
            "legenda": tr("Legenda", "Legend")}


def intervallo(giorni, oggi=None):
    """Primo e ultimo giorno del periodo (oggi compreso)."""
    oggi = oggi or date.today()
    return oggi - timedelta(days=giorni - 1), oggi


def nome_file(giorni, inizio, fine, estensione):
    etichetta = tr(*PERIODI[giorni]) if giorni in PERIODI else f"{giorni}d"
    return f"garmin_{etichetta}_{inizio}_{fine}.{estensione}"


def _si_no(valore):
    return tr("sì", "yes") if valore else tr("no", "no")


def _giorni(df, inizio, fine, colonne):
    """Ritaglia una tabella giornaliera sul periodo, con UNA riga per ogni giorno
    (anche quelli senza dati, che restano vuoti). colonne: {colonna_db: id_colonna_export}."""
    tutti = pd.date_range(inizio, fine, freq="D")
    out = pd.DataFrame({"data": tutti.strftime("%Y-%m-%d")})
    for colonna_db, chiave in colonne.items():
        out[chiave] = df[colonna_db].reindex(tutti).values if colonna_db in df.columns else None
    return out


def _interi(df):
    """Le colonne con solo numeri interi restano intere anche se ci sono celle vuote."""
    for c in df.columns:
        s = df[c]
        if pd.api.types.is_float_dtype(s) and s.notna().any() and (s.dropna() % 1 == 0).all():
            df[c] = s.astype("Int64")
    return df


def _passo(secondi):
    if pd.isna(secondi):
        return None
    s = round(secondi)
    return f"{s // 60}:{s % 60:02d}"


def temi(dati, inizio, fine):
    """Tutte le tabelle dell'export, una per tema. Le colonne usano gli identificativi di
    glossario.COLONNE e alla fine vengono rinominate nella lingua scelta."""
    tutti = pd.date_range(inizio, fine, freq="D")
    gio, sonno = dati["giornaliero"], dati["sonno"]
    gv = metrics.giorni_validi(gio).reindex(tutti)
    nv = metrics.notti_valide(sonno, gio).reindex(tutti)
    t = {}

    t["sonno"] = _giorni(sonno, inizio, fine, {
        "ora_inizio": "sonno_inizio", "ora_fine": "sonno_fine", "totale_min": "sonno_totale",
        "profondo_min": "sonno_profondo", "leggero_min": "sonno_leggero", "rem_min": "sonno_rem",
        "sveglio_min": "sonno_sveglio", "punteggio": "sonno_punteggio", "fabbisogno_min": "sonno_fabbisogno",
        "respirazione_media": "sonno_resp_media", "respirazione_min": "sonno_resp_min",
        "respirazione_max": "sonno_resp_max", "battito_medio": "sonno_battito", "stress_medio": "sonno_stress"})
    t["sonno"]["notte_valida"] = [_si_no(v) if t["sonno"]["sonno_totale"].iloc[i] == t["sonno"]["sonno_totale"].iloc[i]
                                  else None for i, v in enumerate(nv.fillna(False))]

    t["hrv"] = _giorni(dati["hrv"], inizio, fine, {
        "media_notte_ms": "hrv_media", "picco_5min_ms": "hrv_picco", "media_7gg_ms": "hrv_7gg",
        "baseline_bassa_ms": "hrv_base_bassa", "baseline_alta_ms": "hrv_base_alta", "stato": "hrv_stato"})
    t["hrv"]["hrv_stato"] = t["hrv"]["hrv_stato"].map(lambda x: traduci(STATI_HRV, x))
    t["hrv"]["notte_valida"] = [_si_no(v) if t["hrv"]["hrv_media"].iloc[i] == t["hrv"]["hrv_media"].iloc[i]
                                else None for i, v in enumerate(nv.fillna(False))]

    def con_validita(df):
        df["ore_indossato"] = gio["ore_indossato"].reindex(tutti).values if "ore_indossato" in gio.columns else None
        df["giorno_valido"] = [(_si_no(v) if tutti[i] in gio.index else None) for i, v in enumerate(gv.fillna(False))]
        return df

    t["battito"] = con_validita(_giorni(gio, inizio, fine, {
        "battito_riposo": "battito_riposo", "battito_min": "battito_min", "battito_max": "battito_max"}))
    t["bb"] = con_validita(_giorni(gio, inizio, fine, {
        "bb_min": "bb_min", "bb_max": "bb_max", "bb_caricata": "bb_caricata", "bb_scaricata": "bb_scaricata",
        "stress_medio": "stress_medio", "stress_max": "stress_max", "stress_riposo_pct": "stress_riposo",
        "stress_basso_pct": "stress_basso", "stress_medio_pct": "stress_medio_pct", "stress_alto_pct": "stress_alto",
        "respirazione_media": "resp_media", "respirazione_min": "resp_min", "respirazione_max": "resp_max"}))
    mov = gio.assign(distanza_km=gio["distanza_m"] / 1000)
    t["movimento"] = con_validita(_giorni(mov, inizio, fine, {
        "passi": "passi", "obiettivo_passi": "passi_obiettivo", "distanza_km": "distanza_passi",
        "piani_saliti": "piani", "minuti_moderati": "minuti_moderati", "minuti_intensi": "minuti_vigorosi",
        "calorie_totali": "calorie_totali", "calorie_attive": "calorie_attive"}))

    # Attività: una riga per attività
    a = dati["attivita"]
    a = a[(a["data"] >= pd.Timestamp(inizio)) & (a["data"] <= pd.Timestamp(fine))].sort_values("inizio")
    t["attivita"] = pd.DataFrame({
        "data": a["data"].dt.strftime("%Y-%m-%d"), "inizio": a["inizio"], "attivita_id": a["id"],
        "tipo": a["tipo"].map(lambda x: traduci(TIPI_ATTIVITA, x)), "nome": a["nome"],
        "durata": (a["durata_s"] / 60).round(1), "distanza": (a["distanza_m"] / 1000).round(2),
        "passo": a["passo_s_km"].where(a["distanza_m"] > 0).map(_passo),
        "dislivello": a["dislivello_m"], "calorie": a["calorie"],
        "battito_medio_att": a["battito_medio"], "battito_max_att": a["battito_max"],
        "te_aerobico": a["te_aerobico"].round(1), "te_anaerobico": a["te_anaerobico"].round(1),
        "tipo_allenamento": a["tipo_allenamento"].map(lambda x: traduci(TIPI_ALLENAMENTO, x)),
        "carico": a["carico"].round(1),
        **{f"zona{z}": (a[f"zona{z}_s"] / 60).round(1) for z in range(1, 6)},
        "recupero": (a["recupero_min"] / 60).round(1),
        "plausibile": a["plausibile"].map(lambda x: _si_no(x == 1)),
    }).reset_index(drop=True)

    t["forma"] = _giorni(dati["forma"], inizio, fine, {
        "vo2max": "vo2max", "eta_reale": "eta_reale", "eta_fitness": "eta_fitness", "eta_raggiungibile": "eta_raggiungibile"})

    # Metriche ricostruite (calcolate al momento, vedi metrics.py)
    c = metrics.carichi(dati["attivita"])
    stati = [metrics.stato_forma(c, dati["forma"], g) for g in tutti]
    t["metriche"] = pd.DataFrame({
        "data": tutti.strftime("%Y-%m-%d"),
        "carico_giorno": c["carico"].reindex(tutti).round(1).values,
        "carico_acuto": c["acuto"].reindex(tutti).round(1).values,
        "carico_cronico": c["cronico"].reindex(tutti).round(1).values,
        "acwr": c["acwr"].reindex(tutti).round(2).values,
        "zona_acwr": [metrics.etichetta(z) for z in c["zona_acwr"].reindex(tutti).values],
        "tendenza_vo2": [metrics.etichetta(s["tendenza"]) for s in stati],
        "stato_forma": [metrics.etichetta(s["stato"]) for s in stati],
    })

    # Nomi dei fogli e delle colonne nella lingua scelta
    fogli = nomi_fogli()
    return {fogli[k]: _interi(df.rename(columns=glossario.nome_colonna)) for k, df in t.items()}


def legenda(tabelle):
    """Foglio 'Legenda': il significato di ogni colonna, preso da glossario.py."""
    da_nome = {glossario.nome_colonna(k): k for k in glossario.COLONNE}
    righe = []
    for tema, df in tabelle.items():
        for col in df.columns:
            righe.append({tr("foglio", "sheet"): tema, tr("colonna", "column"): col,
                          tr("significato", "meaning"): glossario.descrizione_colonna(da_nome[col]) if col in da_nome else ""})
    return pd.DataFrame(righe)


# ----------------------------------------------------------------------
# Formati
# ----------------------------------------------------------------------
def in_excel(tabelle):
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as w:
        for nome, df in tabelle.items():
            df.to_excel(w, sheet_name=nome, index=False)
        legenda(tabelle).to_excel(w, sheet_name=nomi_fogli()["legenda"], index=False)
        # Colonne un po' più larghe, per leggibilità
        for foglio in w.sheets.values():
            for colonna in foglio.columns:
                larghezza = max(len(str(c.value or "")) for c in colonna[:50])
                foglio.column_dimensions[colonna[0].column_letter].width = min(max(10, larghezza + 2), 60)
    return buffer.getvalue()


def in_zip_csv(tabelle, prefisso):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, df in tabelle.items():
            z.writestr(f"{prefisso}_{nome}.csv", df.to_csv(index=False, na_rep=""))
        z.writestr(f"{prefisso}_{nomi_fogli()['legenda']}.csv", legenda(tabelle).to_csv(index=False))
    return buffer.getvalue()


def in_json(tabelle, inizio, fine):
    contenuto = {tr("periodo", "period"): {tr("inizio", "start"): str(inizio), tr("fine", "end"): str(fine)}}
    for nome, df in tabelle.items():
        # orient="records" = una lista di righe; le celle vuote diventano null
        contenuto[nome] = json.loads(df.to_json(orient="records", force_ascii=False))
    return json.dumps(contenuto, ensure_ascii=False, indent=2).encode("utf-8")


def esporta(giorni, formato, dati=None, fine=None):
    """Restituisce (nome_file, contenuto in bytes) per il periodo e il formato scelti.
    fine: ultimo giorno del periodo (predefinito: oggi)."""
    dati = dati or db.tutto()
    inizio, fine = intervallo(giorni, fine)
    tabelle = temi(dati, inizio, fine)
    if formato == "xlsx":
        return nome_file(giorni, inizio, fine, "xlsx"), in_excel(tabelle)
    if formato == "csv":
        prefisso = nome_file(giorni, inizio, fine, "")[:-1]
        return nome_file(giorni, inizio, fine, "zip"), in_zip_csv(tabelle, prefisso)
    if formato == "json":
        return nome_file(giorni, inizio, fine, "json"), in_json(tabelle, inizio, fine)
    raise ValueError(formato)


def main():
    parser = argparse.ArgumentParser(description="Esporta i dati Garmin di un periodo / Export Garmin data for a period.")
    parser.add_argument("--periodo", "--period", type=int, choices=sorted(PERIODI), default=30,
                        help="giorni / days: 1, 7, 30, 90, 365")
    parser.add_argument("--formato", "--format", choices=["xlsx", "csv", "json", "tutti", "all"], default="tutti")
    parser.add_argument("--lingua", "--language", choices=["it", "en"], default=None)
    parser.add_argument("--cartella", "--folder", default="export")
    args = parser.parse_args()
    if args.lingua:
        lingua.imposta(args.lingua)

    cartella = Path(args.cartella)
    cartella.mkdir(parents=True, exist_ok=True)
    dati = db.tutto()
    formati = ["xlsx", "csv", "json"] if args.formato in ("tutti", "all") else [args.formato]
    for f in formati:
        nome, contenuto = esporta(args.periodo, f, dati)
        (cartella / nome).write_bytes(contenuto)
        print(tr("Salvato", "Saved"), cartella / nome)


if __name__ == "__main__":
    main()
