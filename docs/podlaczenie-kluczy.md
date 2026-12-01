# Podłączenie kluczy — Stripe, poczta (Mailgun), InPost, Google

Aplikacja jest gotowa do pracy bez żadnych kluczy: dopóki ich nie wpiszesz, odpowiednia funkcja
jest wyłączona albo wiadomości czekają w kolejce (nic nie ginie). Po wpisaniu klucza **wystarczy
zrestartować API** — nie trzeba nic zmieniać w kodzie.

Stan wszystkich integracji widzisz w panelu: **Panel → Integracje** (tylko właścicielka). Każda ma
znacznik „Skonfigurowane / Do podpięcia”, listę potrzebnych zmiennych i podpowiedź. Na tej samej
stronie wyślesz **testowy e-mail**.

Najprościej: na serwerze uruchom `./scripts/set-keys.sh` — pyta o każdy klucz (sekrety bez echa na ekranie),
zapisuje je do `.env`, restartuje API i sprawdza, czy działają (`python -m sensoria.modules.ops.check_integrations`).
Klucze wpisujesz **wyłącznie** na serwerze (w skrypcie albo w pliku `.env` (`chmod 600`, nie trafia do gita), potem:

```bash
cd /opt/sensoria
docker compose -f docker-compose.yml up -d api      # API wczytuje .env przy starcie
```

## 1. Stripe (płatności)

| Zmienna | Skąd |
|---|---|
| `STRIPE_SECRET_KEY` | Stripe → Developers → API keys (`sk_test_…`, potem `sk_live_…`) |
| `STRIPE_WEBHOOK_SECRET` | Stripe → Developers → Webhooks → endpoint → „Signing secret” (`whsec_…`) |

1. Dodaj endpoint `https://<domena>/api/payments/webhooks/stripe`.
2. Zdarzenia: `checkout.session.completed`, `checkout.session.async_payment_succeeded`,
   `checkout.session.async_payment_failed`, `checkout.session.expired`.
3. Włącz BLIK, karty, Google Pay i Apple Pay w ustawieniach metod płatności Stripe.
4. Test: kupno za klucze testowe (karta `4242 4242 4242 4242`) → zamówienie zmienia status na „Opłacone”,
   w poczcie jest potwierdzenie, materiały cyfrowe są w bibliotece.

Zamówienie oznacza jako opłacone **wyłącznie** podpisany webhook — nigdy przeglądarka klienta.

## 2. Poczta (Mailgun, alternatywnie SMTP)

Domyślnie używamy API Mailgun (region UE). W Mailgun dodaj domenę wysyłkową (np. `mg.sensoria.shop.pl`),
wpisz w DNS podane rekordy SPF, DKIM i DMARC i kliknij „Verify DNS”.

| Zmienna | Przykład |
|---|---|
| `MAILGUN_API_KEY` | Mailgun → Settings → API keys |
| `MAILGUN_DOMAIN` | `mg.sensoria.shop.pl` |
| `MAILGUN_API_BASE` | `https://api.eu.mailgun.net` (UE) lub `https://api.mailgun.net` (USA) |
| `MAIL_FROM` | `SENSORIA <sklep@sensoria.shop.pl>` (domena uwierzytelniona w Mailgun) |
| `MAIL_REPLY_TO` | `sensoriaolsztyn@gmail.com` |

Zamiast Mailgun można użyć dowolnego SMTP (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`,
`SMTP_STARTTLS`); Mailgun ma pierwszeństwo, gdy klucz i domena są ustawione.
Test: **Panel → Integracje → Wyślij testowy e-mail**. Wiadomości zaległe z okresu bez konfiguracji
zostaną wysłane automatycznie po restarcie.

Wysyłane są: potwierdzenie zamówienia, dostęp do materiałów, voucher (PDF), nadanie przesyłki,
gotowość do odbioru, kody logowania, linki (reset hasła, potwierdzenie adresu), przypomnienia o voucherach,
prośby o opinię, potwierdzenia zgłoszeń i alerty operacyjne. SMS-ów nie wysyłamy.

## 4. InPost

### 4.1 Mapa punktów (Paczkomaty) — bez klucza
Wyszukiwarka i mapa korzystają z publicznego API punktów InPost. Nic nie trzeba konfigurować.
Zmienna `INPOST_POINTS_API_URL` służy tylko do środowisk testowych.

### 4.2 Nadawanie przesyłek i etykiety (ShipX) — opcjonalne, zalecane

| Zmienna | Skąd |
|---|---|
| `INPOST_SHIPX_TOKEN` | Manager Paczek → Moje konto → API → token |
| `INPOST_ORGANIZATION_ID` | Manager Paczek → Moje konto → API → numer organizacji |

1. Wpisz zmienne i zrestartuj API.
2. **Panel → Ustawienia → Dane nadawcy przesyłek** — nazwa, e-mail, telefon i adres, które pojawią się na etykiecie.
3. W szczegółach zamówienia fizycznego pojawi się przycisk **„Utwórz przesyłkę InPost i etykietę”**:
   tworzy przesyłkę w InPost (paczkomat lub kurier), zapisuje numer, oznacza zamówienie jako wysłane,
   wysyła klientowi e-mail, a etykieta PDF jest do pobrania w zamówieniu.
4. Rozmiar gabarytu paczkomatu (A/B/C) dobiera się z wysokości książek; wymiary i wagę uzupełnij przy produkcie.

Bez tych zmiennych działa ścieżka ręczna: wpisujesz numer nadania w zamówieniu (powiadomienia idą tak samo).
Link „śledź przesyłkę” klient dostaje automatycznie (ustawienie `orders.shipment_tracking.v1` jest
zasiewane przez `python -m sensoria.seed`).

## 5. Logowanie przez Google (opcjonalne)

`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` — Google Cloud Console → OAuth 2.0 Client ID (typ „Web”).
Redirect URI: `https://sensoria.shop.pl/api/auth/google/callback`. Ekran zgody: typ „External”, zakresy `openid`, `email`, `profile`, status „In production”. Przycisk „Zaloguj przez Google” pojawia się
dopiero po wpisaniu obu wartości.

## 6. Kopie zapasowe i serwer
Patrz `docs/wdrozenie-vps.md` (VPS, domena, HTTPS, kopie zapasowe w OVH, monitoring).

## 7. Lista kontrolna „klucze”

- [ ] Panel → Integracje: wszystkie wymagane pozycje „Skonfigurowane”
- [ ] Testowy e-mail dotarł (sprawdź też folder spam)
- [ ] Płatność testowa Stripe kończy się statusem „Opłacone” i mailem
- [ ] Zamówienie z książką: „Utwórz przesyłkę InPost” zwraca numer, etykietę i e-mail do klienta
- [ ] Klucze `sk_live…` wpisane dopiero po przejściu całej listy na kluczach testowych
