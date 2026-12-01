#!/bin/bash
# Avvio di Garmin Dashboard su Linux: doppio clic (o ./avvia.sh).
cd "$(dirname "$0")" || exit 1
exec python3 avvia.py
