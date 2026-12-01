"""
Testi delle spiegazioni (i) della dashboard e legenda delle colonne dell'export,
in italiano e in inglese. Puoi modificarli liberamente.

Ogni termine ha quattro voci, ognuna come coppia ("italiano", "english"):
  nome      -> come appare
  cosa      -> cos'è, in una frase semplice
  analogia  -> un paragone di tutti i giorni
  lettura   -> come leggere il valore (cosa è buono, cosa no)
"""

from lingua import tr

TERMINI = {
    "hrv": {
        "nome": ("HRV", "HRV"),
        "cosa": ("Variabilità della frequenza cardiaca: quanto cambia il tempo tra un battito e l'altro, misurata di notte.",
                 "Heart rate variability: how much the time between one heartbeat and the next changes, measured at night."),
        "analogia": ("È come un motore al minimo: se è rilassato gira in modo irregolare e flessibile, se è sotto sforzo diventa rigido.",
                     "Like an idling engine: when relaxed it runs in a loose, flexible way; under strain it becomes rigid."),
        "lettura": ("Più alta rispetto alla TUA baseline = più recuperato. Non confrontarla con quella degli altri: conta solo il tuo andamento.",
                    "Higher than YOUR baseline = better recovered. Don't compare it with other people: only your own trend matters."),
    },
    "baseline": {
        "nome": ("Baseline", "Baseline"),
        "cosa": ("Il tuo intervallo 'normale' di HRV, calcolato da Garmin sulle ultime settimane.",
                 "Your 'normal' HRV range, calculated by Garmin over the last few weeks."),
        "analogia": ("Come la tua temperatura corporea abituale: 37,2 può essere normale per uno e febbre per un altro.",
                     "Like your usual body temperature: 99°F can be normal for one person and a fever for another."),
        "lettura": ("Dentro la fascia = tutto nella norma. Sotto la fascia per più giorni = stanchezza, stress o malanno in arrivo.",
                    "Inside the band = normal. Below the band for several days = fatigue, stress or an illness coming."),
    },
    "battito_riposo": {
        "nome": ("Battito a riposo", "Resting heart rate"),
        "cosa": ("Il numero di battiti al minuto quando sei completamente rilassato (di solito misurato nel sonno).",
                 "Beats per minute when you are completely relaxed (usually measured during sleep)."),
        "analogia": ("Come i giri del motore da fermo: un motore efficiente tiene il minimo basso.",
                     "Like engine revs at idle: an efficient engine idles low."),
        "lettura": ("Più basso = cuore più allenato e riposato. Se sale di 5 o più battiti rispetto al solito per qualche giorno, il corpo è sotto stress.",
                    "Lower = fitter and more rested heart. If it rises 5 or more beats above usual for a few days, your body is under stress."),
    },
    "body_battery": {
        "nome": ("Body Battery", "Body Battery"),
        "cosa": ("Stima di Garmin della tua energia, da 0 a 100, che si carica col riposo e si scarica con sforzo e stress.",
                 "Garmin's estimate of your energy, 0 to 100: it charges with rest and drains with effort and stress."),
        "analogia": ("È la batteria del telefono: la notte si ricarica, durante il giorno si consuma.",
                     "It's your phone battery: it recharges at night and drains during the day."),
        "lettura": ("Al risveglio sopra 75 = ben ricaricato; sotto 50 = sonno poco riposante o giornate molto pesanti.",
                    "Above 75 on waking = well recharged; below 50 = poor sleep or very heavy days."),
    },
    "stress": {
        "nome": ("Stress", "Stress"),
        "cosa": ("Livello da 0 a 100 calcolato dal battito e dall'HRV durante il giorno: non è lo stress 'psicologico', ma quanto è attivato il corpo.",
                 "A 0-100 level calculated from heart rate and HRV during the day: not 'mental' stress, but how activated your body is."),
        "analogia": ("Come il contagiri dell'auto in città: sale con salite, sorpassi e traffico, anche se non stai correndo.",
                     "Like a rev counter in city traffic: it rises with hills, overtaking and traffic, even when you are not racing."),
        "lettura": ("0–25 riposo, 26–50 basso, 51–75 medio, 76–100 alto. Una media giornaliera sotto 35 è buona.",
                    "0-25 rest, 26-50 low, 51-75 medium, 76-100 high. A daily average below 35 is good."),
    },
    "sonno_profondo": {
        "nome": ("Sonno profondo", "Deep sleep"),
        "cosa": ("La fase in cui il corpo si ripara: muscoli, sistema immunitario, ormoni.",
                 "The phase when the body repairs itself: muscles, immune system, hormones."),
        "analogia": ("È l'officina notturna: quando chiudono le luci, arrivano i meccanici.",
                     "It's the night-shift workshop: when the lights go off, the mechanics arrive."),
        "lettura": ("Di solito tra il 16% e il 33% del sonno totale.", "Usually between 16% and 33% of total sleep."),
    },
    "sonno_leggero": {
        "nome": ("Sonno leggero", "Light sleep"),
        "cosa": ("La fase di passaggio tra le altre: occupa la maggior parte della notte.",
                 "The transition phase between the others: it takes up most of the night."),
        "analogia": ("È il corridoio che collega le stanze della casa.", "It's the hallway connecting the rooms of a house."),
        "lettura": ("Normale che sia circa la metà o più del sonno (30–64%).", "Normal for it to be about half or more of your sleep (30-64%)."),
    },
    "sonno_rem": {
        "nome": ("Sonno REM", "REM sleep"),
        "cosa": ("La fase dei sogni, importante per memoria, apprendimento e umore.",
                 "The dreaming phase, important for memory, learning and mood."),
        "analogia": ("È l'archivista che di notte mette in ordine i fascicoli della giornata.",
                     "It's the archivist who files away the day's papers at night."),
        "lettura": ("Di solito tra il 21% e il 31% del sonno totale. Andare a letto molto tardi tende a ridurlo.",
                    "Usually between 21% and 31% of total sleep. Going to bed very late tends to reduce it."),
    },
    "sonno_sveglio": {
        "nome": ("Sveglio", "Awake"),
        "cosa": ("Il tempo in cui eri sveglio durante la notte, anche senza accorgertene.",
                 "Time you were awake during the night, even without noticing."),
        "analogia": ("Le pause pubblicitarie durante un film.", "The commercial breaks during a movie."),
        "lettura": ("Pochi minuti sono normali; tanti risvegli abbassano il punteggio del sonno.",
                    "A few minutes are normal; many awakenings lower the sleep score."),
    },
    "punteggio_sonno": {
        "nome": ("Punteggio del sonno", "Sleep score"),
        "cosa": ("Voto da 0 a 100 che Garmin dà alla notte, considerando durata, fasi, risvegli e stress notturno.",
                 "A 0-100 grade Garmin gives the night, based on duration, phases, awakenings and night-time stress."),
        "analogia": ("Come il voto in pagella: riassume tante materie in un numero.",
                     "Like a report card grade: it sums up many subjects in one number."),
        "lettura": ("90–100 ottimo, 80–89 buono, 60–79 discreto, sotto 60 scarso.", "90-100 excellent, 80-89 good, 60-79 fair, below 60 poor."),
    },
    "fabbisogno_sonno": {
        "nome": ("Fabbisogno di sonno", "Sleep need"),
        "cosa": ("Quanto sonno Garmin stima che ti serva quella notte, in base ad allenamenti, HRV e debito di sonno.",
                 "How much sleep Garmin estimates you need that night, based on training, HRV and sleep debt."),
        "analogia": ("Come il serbatoio da riempire: dopo un viaggio lungo serve più benzina.",
                     "Like a fuel tank to fill: after a long trip you need more fuel."),
        "lettura": ("Se dormi regolarmente meno del fabbisogno accumuli 'debito di sonno'.",
                    "If you regularly sleep less than you need, you build up 'sleep debt'."),
    },
    "orologio_indossato": {
        "nome": ("Giorni esclusi", "Excluded days"),
        "cosa": ("Giorni e notti in cui l'orologio non è stato indossato abbastanza: non entrano nelle medie e nei grafici compaiono come buchi.",
                 "Days and nights when the watch was not worn enough: they are left out of averages and appear as gaps in the charts."),
        "analogia": ("Come un termometro tolto a metà misurazione: il numero che leggi non è affidabile.",
                     "Like a thermometer removed halfway through: the reading isn't reliable."),
        "lettura": ("Un giorno è escluso se l'orologio è rimasto senza misurare per più di 5 ore, o se la giornata non è finita. "
                    "Una notte è esclusa se in quel giorno l'orologio è stato tolto a lungo e il sonno registrato dura meno di 5 ore. "
                    "Le soglie si cambiano in metrics.py.",
                    "A day is excluded if the watch went unmeasured for more than 5 hours, or if the day is not over yet. "
                    "A night is excluded if the watch was off for long that day and the recorded sleep is under 5 hours. "
                    "Thresholds can be changed in metrics.py."),
    },
    "vo2max": {
        "nome": ("VO2 max", "VO2 max"),
        "cosa": ("La quantità massima di ossigeno che il corpo riesce a usare durante lo sforzo: il principale indicatore della forma aerobica.",
                 "The maximum amount of oxygen your body can use during exercise: the main indicator of aerobic fitness."),
        "analogia": ("È la cilindrata del motore: più è grande, più potenza puoi tirare fuori a lungo.",
                     "It's engine displacement: the bigger it is, the more power you can sustain."),
        "lettura": ("Conta il tuo andamento: sale con l'allenamento costante, scende con le pause. I valori di riferimento dipendono da età e sesso.",
                    "Your trend is what matters: it rises with consistent training and drops with breaks. Reference values depend on age and sex."),
    },
    "eta_fitness": {
        "nome": ("Età fitness", "Fitness age"),
        "cosa": ("L'età che il tuo fisico 'dimostra', calcolata da VO2 max, battito a riposo, BMI e attività intensa.",
                 "The age your body 'looks like', calculated from VO2 max, resting heart rate, BMI and vigorous activity."),
        "analogia": ("Come l'età di un'auto valutata dal meccanico invece che dal libretto.",
                     "Like a car's age judged by the mechanic instead of the registration papers."),
        "lettura": ("Più bassa della tua età reale = sei in forma meglio della media dei tuoi coetanei.",
                    "Lower than your real age = fitter than the average person your age."),
    },
    "training_effect_aerobico": {
        "nome": ("Training effect aerobico", "Aerobic training effect"),
        "cosa": ("Quanto un allenamento ha migliorato la tua resistenza, su una scala da 0 a 5.",
                 "How much a workout improved your endurance, on a 0-5 scale."),
        "analogia": ("Come il voto a un compito di fondo: quanto hai costruito 'benzina' per le distanze lunghe.",
                     "Like a grade on an endurance test: how much 'fuel' you built for long distances."),
        "lettura": ("0–1 nessun effetto, 2–2,9 mantenimento, 3–3,9 miglioramento, 4–4,9 miglioramento forte, 5 eccessivo.",
                    "0-1 no effect, 2-2.9 maintaining, 3-3.9 improving, 4-4.9 highly improving, 5 overreaching."),
    },
    "training_effect_anaerobico": {
        "nome": ("Training effect anaerobico", "Anaerobic training effect"),
        "cosa": ("Quanto un allenamento ha migliorato la capacità di fare sforzi brevi e molto intensi, da 0 a 5.",
                 "How much a workout improved your ability to do short, very hard efforts, 0 to 5."),
        "analogia": ("Come il voto a un compito di scatto: quanto hai allenato le 'marce alte'.",
                     "Like a grade on a sprint test: how much you trained your 'top gears'."),
        "lettura": ("Alto solo con ripetute veloci o sprint. Nelle corse lente è normale che sia vicino a 0.",
                    "High only with fast intervals or sprints. On easy runs it is normally close to 0."),
    },
    "carico": {
        "nome": ("Carico di allenamento", "Training load"),
        "cosa": ("Quanto 'pesa' un allenamento per il corpo, calcolato da Garmin da durata e intensità.",
                 "How 'heavy' a workout is for your body, calculated by Garmin from duration and intensity."),
        "analogia": ("Come i chili sullo zaino: un'ora tranquilla è uno zaino leggero, un'ora di ripetute uno zaino pieno.",
                     "Like weight in a backpack: an easy hour is a light pack, an hour of intervals a full one."),
        "lettura": ("Non c'è un valore giusto in assoluto: conta come cambia rispetto alle settimane precedenti (vedi ACWR).",
                    "There's no absolute right value: what matters is how it changes compared with previous weeks (see ACWR)."),
    },
    "carico_acuto": {
        "nome": ("Carico acuto", "Acute load"),
        "cosa": ("La media del carico degli ultimi 7 giorni: quanto ti stai allenando adesso.",
                 "Average training load over the last 7 days: how much you are training right now."),
        "analogia": ("La fatica della settimana appena passata.", "The fatigue of the week that just went by."),
        "lettura": ("Da solo dice poco: va confrontato con il carico cronico.", "On its own it says little: compare it with chronic load."),
    },
    "carico_cronico": {
        "nome": ("Carico cronico", "Chronic load"),
        "cosa": ("La media del carico degli ultimi 28 giorni: quanto il corpo è abituato ad allenarsi.",
                 "Average training load over the last 28 days: how much your body is used to training."),
        "analogia": ("La forma di base costruita nell'ultimo mese: la tua 'abitudine'.",
                     "The base fitness built over the last month: your 'habit'."),
        "lettura": ("Se sale lentamente nel tempo, stai costruendo forma.", "If it rises slowly over time, you are building fitness."),
    },
    "acwr": {
        "nome": ("ACWR (rapporto acuto/cronico)", "ACWR (acute:chronic ratio)"),
        "cosa": ("Carico acuto diviso carico cronico: dice se questa settimana ti stai allenando più o meno di quanto sei abituato.",
                 "Acute load divided by chronic load: tells you whether this week you are training more or less than you are used to."),
        "analogia": ("Come aumentare i pesi in palestra: un po' alla volta fai progressi, tutto insieme ti fai male.",
                     "Like adding weight at the gym: a little at a time you progress, all at once you get hurt."),
        "lettura": ("Sotto 0,8 in calo · 0,8–1,3 produttivo · 1,3–1,5 attenzione · sopra 1,5 sovraccarico (rischio infortuni più alto). Servono almeno 28 giorni di dati.",
                    "Below 0.8 detraining · 0.8-1.3 productive · 1.3-1.5 caution · above 1.5 overload (higher injury risk). Needs at least 28 days of data."),
    },
    "zone_fc": {
        "nome": ("Zone di frequenza cardiaca", "Heart rate zones"),
        "cosa": ("Cinque fasce di battito, dalla più facile (zona 1) alla più dura (zona 5), calcolate da Garmin sulla tua FC massima.",
                 "Five heart rate bands, from easiest (zone 1) to hardest (zone 5), calculated by Garmin from your max heart rate."),
        "analogia": ("Come le marce dell'auto: la 1 e la 2 per andare tranquilli e a lungo, la 5 per gli scatti.",
                     "Like car gears: 1 and 2 for cruising long and easy, 5 for sprints."),
        "lettura": ("Molti allenatori consigliano circa l'80% del tempo in zona 1–2 e il 20% più intenso.",
                    "Many coaches recommend about 80% of the time in zones 1-2 and 20% harder."),
    },
    "recupero": {
        "nome": ("Tempo di recupero", "Recovery time"),
        "cosa": ("Le ore che servono al corpo per riprendersi del tutto dopo un allenamento, stimate dall'orologio a fine attività. "
                 "NOTA: l'API non lo fornisce ufficialmente; viene letto da un campo non documentato del file .FIT.",
                 "Hours your body needs to fully recover after a workout, estimated by the watch at the end of the activity. "
                 "NOTE: the API does not officially provide it; it is read from an undocumented field of the .FIT file."),
        "analogia": ("Come il tempo di ricarica di una batteria dopo l'uso.", "Like the recharge time of a battery after use."),
        "lettura": ("Poche ore dopo un allenamento facile, 24–72 dopo uno duro o lungo. Allenarsi forte prima di aver recuperato aumenta il rischio di sovraccarico.",
                    "A few hours after an easy workout, 24-72 after a hard or long one. Training hard before recovering raises the risk of overload."),
    },
    "stato_forma": {
        "nome": ("Stato di forma", "Training state"),
        "cosa": ("CALCOLO DI QUESTO PROGRAMMA, non il Training Status ufficiale Garmin (l'API non lo fornisce). Riassume se l'allenamento ti sta facendo bene.",
                 "CALCULATED BY THIS PROGRAM, not Garmin's official Training Status (the API does not provide it). It sums up whether training is working for you."),
        "analogia": ("Come il bilancio di un conto: entrate (allenamento) e risultati (forma) messi a confronto.",
                     "Like a bank statement: what goes in (training) compared with what you get (fitness)."),
        "lettura": ("Formula: guarda la zona dell'ACWR (quanto ti alleni rispetto al solito) e se il VO2 max delle ultime 4 settimane "
                    "sale, è stabile o scende. Es.: carico produttivo + VO2 in salita = 'In miglioramento'; carico alto + VO2 in discesa = 'Affaticato'.",
                    "Formula: it looks at the ACWR zone (how much you train compared with usual) and whether VO2 max over the last 4 weeks "
                    "is rising, stable or falling. E.g. productive load + rising VO2 = 'Improving'; high load + falling VO2 = 'Strained'."),
    },
    "dinamiche_corsa": {
        "nome": ("Dinamiche di corsa", "Running dynamics"),
        "cosa": ("Misure su come corri: cadenza (passi al minuto), lunghezza del passo, tempo di contatto col suolo, oscillazione verticale.",
                 "Measurements of how you run: cadence (steps per minute), stride length, ground contact time, vertical oscillation."),
        "analogia": ("Come l'analisi della pedalata in un negozio di bici: non quanto vai forte, ma come ti muovi.",
                     "Like a bike-fit analysis: not how fast you go, but how you move."),
        "lettura": ("Utili per confrontarti con te stesso nel tempo; la cadenza di molti runner sta tra 160 e 180 passi al minuto.",
                    "Useful to compare yourself over time; many runners have a cadence between 160 and 180 steps per minute."),
    },
    "passo": {
        "nome": ("Passo", "Pace"),
        "cosa": ("Quanti minuti e secondi ci metti a percorrere un chilometro.", "How many minutes and seconds it takes you to cover one kilometer."),
        "analogia": ("È il contrario del tachimetro: invece dei km all'ora, i minuti per km.",
                     "It's the opposite of a speedometer: minutes per km instead of km per hour."),
        "lettura": ("Più basso = più veloce. Per vedere progressi, confrontalo a parità di battito.",
                    "Lower = faster. To see progress, compare it at the same heart rate."),
    },
    "minuti_intensi": {
        "nome": ("Minuti intensi", "Intensity minutes"),
        "cosa": ("I minuti in cui ti sei mosso con un'intensità almeno moderata (camminata veloce o più).",
                 "Minutes you moved at least at moderate intensity (brisk walking or more)."),
        "analogia": ("Come il conteggio delle ore di straordinario: contano solo quelle 'vere'.",
                     "Like counting overtime hours: only the 'real' ones count."),
        "lettura": ("L'OMS consiglia almeno 150 minuti a settimana; Garmin conta doppi i minuti vigorosi.",
                    "The WHO recommends at least 150 minutes a week; Garmin counts vigorous minutes double."),
    },
    "passi": {
        "nome": ("Passi", "Steps"),
        "cosa": ("I passi fatti nella giornata, conteggiati dall'orologio.", "Steps taken during the day, counted by the watch."),
        "analogia": ("Il contachilometri delle gambe.", "Your legs' odometer."),
        "lettura": ("Intorno a 7.000–10.000 al giorno è un buon livello di movimento quotidiano.",
                    "Around 7,000-10,000 a day is a good level of daily movement."),
    },
}


def nome(chiave):
    return tr(*TERMINI[chiave]["nome"])


# ======================================================================
# Spiegazioni BREVI: una frase semplice per termine. Sono quelle che compaiono
# passando sulle (i). Le versioni lunghe qui sopra restano per chi vuole approfondire.
# ======================================================================
BREVE = {
    "hrv": ("Quanto varia il tempo tra un battito e l'altro di notte. Più alta del tuo solito = più riposato.",
            "How much the time between heartbeats varies at night. Higher than your usual = more rested."),
    "baseline": ("La tua fascia normale di HRV. Dentro = tutto ok, sotto = stanchezza.",
                 "Your normal HRV range. Inside = all good, below = fatigue."),
    "battito_riposo": ("I battiti al minuto quando sei a riposo. Più basso = cuore più allenato e riposato.",
                       "Heartbeats per minute at rest. Lower = fitter, more rested heart."),
    "body_battery": ("La tua energia da 0 a 100: si ricarica dormendo, si scarica con sforzo e stress.",
                     "Your energy from 0 to 100: charges while sleeping, drains with effort and stress."),
    "stress": ("Quanto è attivato il corpo durante il giorno, da 0 a 100. Sotto 35 di media è buono.",
               "How activated your body is during the day, 0 to 100. A daily average below 35 is good."),
    "sonno_profondo": ("La fase in cui il corpo si ripara. Di solito 16–33% della notte.",
                       "The phase when your body repairs itself. Usually 16-33% of the night."),
    "sonno_leggero": ("La fase di passaggio, la più lunga della notte.", "The transition phase, the longest of the night."),
    "sonno_rem": ("La fase dei sogni, utile per memoria e umore. Di solito 21–31%.",
                  "The dreaming phase, good for memory and mood. Usually 21-31%."),
    "sonno_sveglio": ("Minuti svegli durante la notte. Pochi è normale.", "Minutes awake during the night. A few is normal."),
    "punteggio_sonno": ("Il voto di Garmin alla notte, da 0 a 100. Sopra 80 è buono.",
                        "Garmin's grade for the night, 0 to 100. Above 80 is good."),
    "fabbisogno_sonno": ("Quanto sonno ti serviva secondo Garmin.", "How much sleep Garmin thinks you needed."),
    "orologio_indossato": ("Giorni in cui l'orologio è stato tolto a lungo: non contano nelle medie.",
                           "Days when the watch was off for long: they don't count in averages."),
    "vo2max": ("Quanto ossigeno usa il corpo sotto sforzo: è la tua forma aerobica. Più alto = più in forma.",
               "How much oxygen your body uses during effort: your aerobic fitness. Higher = fitter."),
    "eta_fitness": ("L'età che il tuo fisico dimostra. Più bassa della tua età = sei in forma.",
                    "The age your body looks like. Lower than your age = you're fit."),
    "training_effect_aerobico": ("Quanto un allenamento ha migliorato la resistenza, da 0 a 5.",
                                 "How much a workout improved endurance, 0 to 5."),
    "training_effect_anaerobico": ("Quanto un allenamento ha allenato gli scatti, da 0 a 5.",
                                   "How much a workout trained short hard efforts, 0 to 5."),
    "carico": ("Quanto pesa un allenamento per il corpo.", "How heavy a workout is for your body."),
    "carico_acuto": ("Quanto ti sei allenato negli ultimi 7 giorni.", "How much you trained in the last 7 days."),
    "carico_cronico": ("Quanto ti sei allenato in media nelle ultime 4 settimane.", "How much you trained on average in the last 4 weeks."),
    "acwr": ("Ultima settimana diviso ultimo mese. Tra 0,8 e 1,3 = giusto, sopra 1,5 = troppo.",
             "Last week divided by last month. 0.8-1.3 = right, above 1.5 = too much."),
    "zone_fc": ("Cinque fasce di battito, da facile (1) a massimo (5).", "Five heart rate bands, from easy (1) to max (5)."),
    "recupero": ("Ore che servono per riprendersi dopo un allenamento (stima dell'orologio).",
                 "Hours needed to recover after a workout (watch estimate)."),
    "stato_forma": ("Calcolo di questo programma: dice se l'allenamento ti sta facendo bene.",
                    "Calculated by this program: tells you whether training is working for you."),
    "dinamiche_corsa": ("Come corri: cadenza, passo, contatto col suolo.", "How you run: cadence, stride, ground contact."),
    "passo": ("Minuti per fare un km. Più basso = più veloce.", "Minutes per km. Lower = faster."),
    "minuti_intensi": ("Minuti di movimento intenso. Consigliati almeno 150 a settimana.",
                       "Minutes of brisk movement. At least 150 a week recommended."),
    "passi": ("Passi fatti nella giornata. 7.000–10.000 è un buon livello.", "Steps taken in the day. 7,000-10,000 is a good level."),
}


def tooltip(chiave):
    """Spiegazione breve di un termine, per il fumetto (i)."""
    return tr(*BREVE[chiave])


def tooltip_elenco(chiavi):
    """Spiegazioni brevi di più termini, una per riga (fumetto (i) dei grafici)."""
    return "\n".join(f"{nome(k)}: {tooltip(k)}" for k in chiavi)


# ======================================================================
# Colonne dell'export: identificativo -> (nome italiano, nome inglese, descrizione italiana, descrizione inglese)
# ======================================================================
COLONNE = {
    "data": ("data", "date", "Giorno, nel formato AAAA-MM-GG", "Day, in YYYY-MM-DD format"),
    # Sonno
    "sonno_inizio": ("sonno_inizio_ora", "sleep_start_time", "Ora in cui ti sei addormentato (ora locale)", "Time you fell asleep (local time)"),
    "sonno_fine": ("sonno_fine_ora", "sleep_end_time", "Ora in cui ti sei svegliato (ora locale)", "Time you woke up (local time)"),
    "sonno_totale": ("sonno_totale_min", "sleep_total_min", "Durata totale del sonno, in minuti", "Total sleep duration, in minutes"),
    "sonno_profondo": ("sonno_profondo_min", "sleep_deep_min", "Minuti di sonno profondo", "Minutes of deep sleep"),
    "sonno_leggero": ("sonno_leggero_min", "sleep_light_min", "Minuti di sonno leggero", "Minutes of light sleep"),
    "sonno_rem": ("sonno_rem_min", "sleep_rem_min", "Minuti di sonno REM", "Minutes of REM sleep"),
    "sonno_sveglio": ("sonno_sveglio_min", "sleep_awake_min", "Minuti da sveglio durante la notte", "Minutes awake during the night"),
    "sonno_punteggio": ("sonno_punteggio", "sleep_score", "Punteggio del sonno di Garmin (0-100)", "Garmin sleep score (0-100)"),
    "sonno_fabbisogno": ("sonno_fabbisogno_min", "sleep_need_min", "Sonno che Garmin stima ti servisse, in minuti", "Sleep Garmin estimated you needed, in minutes"),
    "sonno_resp_media": ("sonno_respirazione_media_rpm", "sleep_respiration_avg_brpm", "Respiri al minuto, media durante il sonno", "Breaths per minute, average during sleep"),
    "sonno_resp_min": ("sonno_respirazione_min_rpm", "sleep_respiration_min_brpm", "Respiri al minuto, minimo durante il sonno", "Breaths per minute, lowest during sleep"),
    "sonno_resp_max": ("sonno_respirazione_max_rpm", "sleep_respiration_max_brpm", "Respiri al minuto, massimo durante il sonno", "Breaths per minute, highest during sleep"),
    "sonno_battito": ("sonno_battito_medio_bpm", "sleep_heart_rate_avg_bpm", "Battito medio durante il sonno", "Average heart rate during sleep"),
    "sonno_stress": ("sonno_stress_medio", "sleep_stress_avg", "Stress medio durante il sonno (0-100)", "Average stress during sleep (0-100)"),
    "notte_valida": ("notte_valida", "night_valid", "sì/no: 'no' se l'orologio non è stato indossato abbastanza (esclusa dalle medie della dashboard)",
                     "yes/no: 'no' if the watch was not worn enough (left out of dashboard averages)"),
    # HRV
    "hrv_media": ("hrv_media_ms", "hrv_avg_ms", "HRV media della notte, in millisecondi", "Average overnight HRV, in milliseconds"),
    "hrv_picco": ("hrv_picco_5min_ms", "hrv_peak_5min_ms", "HRV più alta su 5 minuti durante la notte", "Highest 5-minute HRV during the night"),
    "hrv_7gg": ("hrv_media_7gg_ms", "hrv_7day_avg_ms", "Media dell'HRV degli ultimi 7 giorni", "Average HRV of the last 7 days"),
    "hrv_base_bassa": ("hrv_baseline_bassa_ms", "hrv_baseline_low_ms", "Limite basso della tua fascia normale di HRV", "Lower limit of your normal HRV range"),
    "hrv_base_alta": ("hrv_baseline_alta_ms", "hrv_baseline_high_ms", "Limite alto della tua fascia normale di HRV", "Upper limit of your normal HRV range"),
    "hrv_stato": ("hrv_stato", "hrv_status", "Giudizio di Garmin: equilibrato, sbilanciato, basso, molto basso", "Garmin's status: balanced, unbalanced, low, poor"),
    # Battito
    "battito_riposo": ("battito_riposo_bpm", "resting_heart_rate_bpm", "Battito a riposo del giorno", "Resting heart rate of the day"),
    "battito_min": ("battito_min_bpm", "heart_rate_min_bpm", "Battito più basso della giornata", "Lowest heart rate of the day"),
    "battito_max": ("battito_max_bpm", "heart_rate_max_bpm", "Battito più alto della giornata", "Highest heart rate of the day"),
    # Body Battery e stress
    "bb_min": ("body_battery_min", "body_battery_min", "Body Battery più bassa della giornata (0-100)", "Lowest Body Battery of the day (0-100)"),
    "bb_max": ("body_battery_max", "body_battery_max", "Body Battery più alta della giornata (0-100)", "Highest Body Battery of the day (0-100)"),
    "bb_caricata": ("body_battery_caricata", "body_battery_charged", "Punti di Body Battery ricaricati nella giornata", "Body Battery points charged during the day"),
    "bb_scaricata": ("body_battery_scaricata", "body_battery_drained", "Punti di Body Battery consumati nella giornata", "Body Battery points drained during the day"),
    "stress_medio": ("stress_medio", "stress_avg", "Stress medio della giornata (0-100)", "Average stress of the day (0-100)"),
    "stress_max": ("stress_max", "stress_max", "Stress più alto della giornata (0-100)", "Highest stress of the day (0-100)"),
    "stress_riposo": ("stress_riposo_pct", "stress_rest_pct", "Percentuale della giornata in riposo (stress 0-25)", "Percent of the day at rest (stress 0-25)"),
    "stress_basso": ("stress_basso_pct", "stress_low_pct", "Percentuale della giornata con stress basso (26-50)", "Percent of the day with low stress (26-50)"),
    "stress_medio_pct": ("stress_medio_pct", "stress_medium_pct", "Percentuale della giornata con stress medio (51-75)", "Percent of the day with medium stress (51-75)"),
    "stress_alto": ("stress_alto_pct", "stress_high_pct", "Percentuale della giornata con stress alto (76-100)", "Percent of the day with high stress (76-100)"),
    "resp_media": ("respirazione_media_rpm", "respiration_avg_brpm", "Respiri al minuto da sveglio, media della giornata", "Waking breaths per minute, daily average"),
    "resp_min": ("respirazione_min_rpm", "respiration_min_brpm", "Respiri al minuto, minimo della giornata", "Breaths per minute, daily low"),
    "resp_max": ("respirazione_max_rpm", "respiration_max_brpm", "Respiri al minuto, massimo della giornata", "Breaths per minute, daily high"),
    # Movimento
    "passi": ("passi", "steps", "Passi fatti nella giornata", "Steps taken during the day"),
    "passi_obiettivo": ("passi_obiettivo", "steps_goal", "Obiettivo di passi del giorno", "Daily step goal"),
    "distanza_passi": ("distanza_passi_km", "steps_distance_km", "Distanza percorsa a piedi, in km", "Distance covered on foot, in km"),
    "piani": ("piani_saliti", "floors_climbed", "Piani di scale saliti", "Floors climbed"),
    "minuti_moderati": ("minuti_moderati", "moderate_minutes", "Minuti di attività moderata", "Minutes of moderate activity"),
    "minuti_vigorosi": ("minuti_vigorosi", "vigorous_minutes", "Minuti di attività vigorosa (Garmin li conta doppi)", "Minutes of vigorous activity (Garmin counts them double)"),
    "calorie_totali": ("calorie_totali_kcal", "calories_total_kcal", "Calorie bruciate in totale, metabolismo compreso", "Total calories burned, including metabolism"),
    "calorie_attive": ("calorie_attive_kcal", "calories_active_kcal", "Calorie bruciate con il movimento", "Calories burned through movement"),
    "ore_indossato": ("orologio_indossato_ore", "watch_worn_hours", "Ore in cui l'orologio ha misurato (al polso)", "Hours the watch was measuring (on the wrist)"),
    "giorno_valido": ("giorno_valido", "day_valid", "sì/no: 'no' se l'orologio è rimasto senza misurare più di 5 ore o la giornata non è finita",
                      "yes/no: 'no' if the watch went unmeasured for over 5 hours or the day is not over"),
    # Attività
    "attivita_id": ("attivita_id", "activity_id", "Identificativo dell'attività su Garmin Connect", "Activity ID on Garmin Connect"),
    "inizio": ("inizio", "start", "Data e ora di inizio (ora locale)", "Start date and time (local time)"),
    "tipo": ("tipo", "type", "Tipo di attività", "Activity type"),
    "nome": ("nome", "name", "Nome dell'attività", "Activity name"),
    "durata": ("durata_min", "duration_min", "Durata in minuti", "Duration in minutes"),
    "distanza": ("distanza_km", "distance_km", "Distanza in km", "Distance in km"),
    "passo": ("passo_min_km", "pace_min_km", "Passo in minuti:secondi per km", "Pace in minutes:seconds per km"),
    "dislivello": ("dislivello_m", "elevation_gain_m", "Metri di salita", "Meters of climbing"),
    "calorie": ("calorie_kcal", "calories_kcal", "Calorie bruciate durante l'attività", "Calories burned during the activity"),
    "battito_medio_att": ("battito_medio_bpm", "heart_rate_avg_bpm", "Battito medio durante l'attività", "Average heart rate during the activity"),
    "battito_max_att": ("battito_max_bpm", "heart_rate_max_bpm", "Battito massimo durante l'attività", "Max heart rate during the activity"),
    "te_aerobico": ("training_effect_aerobico", "aerobic_training_effect", "Training effect aerobico (0-5)", "Aerobic training effect (0-5)"),
    "te_anaerobico": ("training_effect_anaerobico", "anaerobic_training_effect", "Training effect anaerobico (0-5)", "Anaerobic training effect (0-5)"),
    "tipo_allenamento": ("tipo_allenamento", "workout_type", "Tipo di allenamento secondo Garmin", "Workout type according to Garmin"),
    "carico": ("carico", "training_load", "Carico di allenamento dell'attività", "Training load of the activity"),
    "zona1": ("zona1_min", "zone1_min", "Minuti in zona cardiaca 1", "Minutes in heart rate zone 1"),
    "zona2": ("zona2_min", "zone2_min", "Minuti in zona cardiaca 2", "Minutes in heart rate zone 2"),
    "zona3": ("zona3_min", "zone3_min", "Minuti in zona cardiaca 3", "Minutes in heart rate zone 3"),
    "zona4": ("zona4_min", "zone4_min", "Minuti in zona cardiaca 4", "Minutes in heart rate zone 4"),
    "zona5": ("zona5_min", "zone5_min", "Minuti in zona cardiaca 5", "Minutes in heart rate zone 5"),
    "recupero": ("recupero_h", "recovery_h", "Tempo di recupero stimato a fine attività, in ore (campo .FIT non ufficiale)",
                 "Recovery time estimated at the end of the activity, in hours (unofficial .FIT field)"),
    "plausibile": ("dati_plausibili", "plausible_data", "sì/no: 'no' per attività con dati impossibili, escluse dai calcoli",
                   "yes/no: 'no' for activities with impossible data, left out of calculations"),
    # Forma
    "vo2max": ("vo2max", "vo2max", "VO2 max stimato da Garmin", "VO2 max estimated by Garmin"),
    "eta_reale": ("eta_reale_anni", "real_age_years", "Età anagrafica", "Chronological age"),
    "eta_fitness": ("eta_fitness_anni", "fitness_age_years", "Età fitness stimata da Garmin", "Fitness age estimated by Garmin"),
    "eta_raggiungibile": ("eta_fitness_raggiungibile_anni", "achievable_fitness_age_years", "Età fitness raggiungibile secondo Garmin", "Achievable fitness age according to Garmin"),
    # Metriche ricostruite
    "carico_giorno": ("carico_giorno", "daily_load", "Somma del carico delle attività del giorno (0 nei giorni di riposo)", "Sum of the day's activity load (0 on rest days)"),
    "carico_acuto": ("carico_acuto", "acute_load", "Media del carico degli ultimi 7 giorni", "Average load of the last 7 days"),
    "carico_cronico": ("carico_cronico", "chronic_load", "Media del carico degli ultimi 28 giorni", "Average load of the last 28 days"),
    "acwr": ("acwr", "acwr", "Carico acuto diviso carico cronico", "Acute load divided by chronic load"),
    "zona_acwr": ("zona_acwr", "acwr_zone", "Zona dell'ACWR (vuoto = dati insufficienti)", "ACWR zone (empty = not enough data)"),
    "tendenza_vo2": ("tendenza_vo2max", "vo2max_trend", "Andamento del VO2 max nelle 4 settimane precedenti", "VO2 max trend over the previous 4 weeks"),
    "stato_forma": ("stato_forma", "training_state", "Stato di forma calcolato da questo programma (non ufficiale Garmin)",
                    "Training state calculated by this program (not official Garmin)"),
}


def nome_colonna(chiave):
    it, en, _, _ = COLONNE[chiave]
    return tr(it, en)


def descrizione_colonna(chiave):
    _, _, it, en = COLONNE[chiave]
    return tr(it, en)
