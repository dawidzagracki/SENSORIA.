#!/usr/bin/env bash
# Podpina Dysk Google jako zdalne miejsce kopii zapasowych (rclone, zakres drive.file:
# rclone widzi wyłącznie pliki, które sam utworzył). Token wklejasz w ukryte pole.
#
# Wymaga własnego klienta OAuth Google typu „Aplikacja komputerowa” (wspólny klient rclone
# bywa zablokowany limitem). Ten sam client_id/secret podajesz przy autoryzacji i tutaj.
# 1. Na komputerze z przeglądarką:
#      rclone authorize "drive" "$(printf '{"client_id":"ID","client_secret":"SEKRET","scope":"drive.file"}' | base64 | tr -d '=\n')"
#    zaloguj się do Google i skopiuj cały wypisany blok JSON {"access_token": ... }.
# 2. Na serwerze:  ./scripts/setup-gdrive-backup.sh
set -euo pipefail
cd "$(dirname "$0")/.."
command -v rclone >/dev/null || { echo "Brak rclone na serwerze" >&2; exit 1; }

read -r -p "Client ID klienta Google (…apps.googleusercontent.com): " client_id
read -r -s -p "Client secret (nic się nie wyświetli): " client_secret; echo
read -r -s -p "Wklej token JSON z rclone authorize (nic się nie wyświetli): " token; echo
case "$token" in *access_token*) ;; *) echo "To nie wygląda na token z rclone authorize" >&2; exit 1;; esac

rclone config create gdrive drive scope=drive.file client_id="$client_id" client_secret="$client_secret" token="$token" --non-interactive >/dev/null
unset token client_secret
echo "  utworzono zdalne miejsce gdrive"

REMOTE="gdrive:sensoria-backups"
python3 - "$REMOTE" <<'PY'
import pathlib, sys
path, remote = pathlib.Path(".env"), sys.argv[1]
lines = [l for l in path.read_text().splitlines() if not l.startswith("RCLONE_REMOTE=")]
path.write_text("\n".join([*lines, f"RCLONE_REMOTE={remote}"]) + "\n")
PY
echo "  RCLONE_REMOTE=$REMOTE"

echo "== Próbna kopia"
set -a; . ./.env; set +a
./scripts/backup.sh
echo "== Pliki na Dysku Google (folder sensoria-backups):"
rclone ls "$REMOTE" | tail -5
