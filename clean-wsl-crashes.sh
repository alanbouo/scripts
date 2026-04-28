#!/usr/bin/env bash
# Vide le dossier wsl-crashes et supprime les dumps de plus de MAX_AGE_DAYS jours.
# Peut aussi tout supprimer avec --all.

set -euo pipefail

WSL_CRASHES="/mnt/c/Users/Utilisateur/AppData/Local/Temp/wsl-crashes"
MAX_AGE_DAYS=7
LOG_FILE="/tmp/clean-wsl-crashes.log"

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "$LOG_FILE"; }

if [[ ! -d "$WSL_CRASHES" ]]; then
  log "Dossier introuvable : $WSL_CRASHES"
  exit 0
fi

before=$(du -sh "$WSL_CRASHES" 2>/dev/null | cut -f1)

if [[ "${1:-}" == "--all" ]]; then
  count=$(find "$WSL_CRASHES" -type f | wc -l)
  find "$WSL_CRASHES" -type f -delete
  log "Suppression totale : $count fichier(s) (était $before)"
else
  count=$(find "$WSL_CRASHES" -type f -mtime +"$MAX_AGE_DAYS" | wc -l)
  find "$WSL_CRASHES" -type f -mtime +"$MAX_AGE_DAYS" -delete
  log "Suppression des fichiers > ${MAX_AGE_DAYS}j : $count fichier(s) supprimé(s) (était $before)"
fi

after=$(du -sh "$WSL_CRASHES" 2>/dev/null | cut -f1)
log "Taille restante : $after"
