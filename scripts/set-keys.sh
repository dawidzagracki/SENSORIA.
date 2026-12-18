#!/usr/bin/env bash
# Wpisywanie kluczy do .env na serwerze. Sekrety wklejasz w ukryte pola: nie są wyświetlane,
# nie trafiają do historii powłoki ani do argumentów procesów. Enter = zostaw obecną wartość.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] || { echo "Brak pliku .env w $(pwd)" >&2; exit 1; }
chmod 600 .env

set_value() { # name value — the value travels through the environment, never through argv
  KEY="$1" VALUE="$2" python3 - <<'PY'
import os, pathlib
path = pathlib.Path(".env")
key, value = os.environ["KEY"], os.environ["VALUE"]
if any(c in value for c in "\r\n'"):
    raise SystemExit(f"{key}: niedozwolony znak w wartości")
line = f"{key}='{value}'" if any(c in value for c in " <>$#\"") else f"{key}={value}"
lines = [l for l in path.read_text().splitlines() if not l.startswith(f"{key}=")]
path.write_text("\n".join([*lines, line]) + "\n")
PY
}

ask() { # name description hidden(yes/no)
  local value=""
  if [ "$3" = yes ]; then
    read -r -s -p "$2 (wklej, nic się nie wyświetli): " value; echo
  else
    read -r -p "$2: " value
  fi
  value="$(printf '%s' "$value" | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//')"
  if [ -n "$value" ]; then set_value "$1" "$value"; echo "  zapisano $1"; else echo "  bez zmian"; fi
}

echo "== Stripe";      ask STRIPE_SECRET_KEY "Klucz tajny Stripe (sk_...)" yes
                       ask STRIPE_WEBHOOK_SECRET "Sekret webhooka (whsec_...)" yes
echo "== Poczta"
read -r -p "Dostawca poczty [brevo / mailgun / Enter = bez zmian]: " provider
case "$provider" in
  brevo)
    set_value SMTP_HOST smtp-relay.brevo.com
    set_value SMTP_PORT 587
    set_value SMTP_STARTTLS true
    ask SMTP_USERNAME "Login SMTP z Brevo (Ustawienia → SMTP i API)" no
    ask SMTP_PASSWORD "Klucz SMTP z Brevo (xsmtpsib-...)" yes
    # Mailgun takes precedence when configured, so switch it off.
    set_value MAILGUN_API_KEY ""
    set_value MAILGUN_DOMAIN ""
    echo "  wybrano Brevo (SMTP), Mailgun wyłączony" ;;
  mailgun)
    ask MAILGUN_API_KEY "Klucz API Mailgun" yes
    ask MAILGUN_DOMAIN "Domena wysyłkowa, np. mg.twojadomena.pl" no
    ask MAILGUN_API_BASE "Region [https://api.eu.mailgun.net lub https://api.mailgun.net]" no ;;
  *) echo "  dostawca bez zmian" ;;
esac
ask MAIL_FROM "Nadawca, np. SENSORIA <sklep@twojadomena.pl>" no
ask MAIL_REPLY_TO "Adres do odpowiedzi" no
echo "== Google";      ask GOOGLE_CLIENT_ID "Client ID" no
                       ask GOOGLE_CLIENT_SECRET "Client secret" yes
echo "== InPost";      ask INPOST_SHIPX_TOKEN "Token ShipX" yes
                       ask INPOST_ORGANIZATION_ID "ID organizacji" no

echo "== Restart API i sprawdzenie kluczy"
docker compose -f docker-compose.yml up -d --wait api
docker compose -f docker-compose.yml exec -T api python -m sensoria.modules.ops.check_integrations
