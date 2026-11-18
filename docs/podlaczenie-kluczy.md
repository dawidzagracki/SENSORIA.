# Podłączenie kluczy — Stripe, poczta, SMS, InPost, Google

Aplikacja jest gotowa do pracy bez żadnych kluczy: dopóki ich nie wpiszesz, odpowiednia funkcja
jest wyłączona albo wiadomości czekają w kolejce (nic nie ginie). Po wpisaniu klucza **wystarczy
zrestartować API** — nie trzeba nic zmieniać w kodzie.

Stan wszystkich integracji widzisz w panelu: **Panel → Integracje** (tylko właścicielka). Każda ma
znacznik „Skonfigurowane / Do podpięcia”, listę potrzebnych zmiennych i podpowiedź. Na tej samej
stronie wyślesz **testowy e-mail i testowy SMS**.

Klucze wpisujesz **wyłącznie** w pliku `.env` na serwerze (`chmod 600`, nie trafia do gita), potem:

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

## 2. Poczta (SMTP)

| Zmienna | Przykład |
|---|---|
| `SMTP_HOST` | `smtp.postmarkapp.com` / `email-smtp.eu-central-1.amazonaws.com` |
| `SMTP_PORT` | `587` |
| `SMTP_USERNAME`, `SMTP_PASSWORD` | dane dostawcy |
| `SMTP_STARTTLS` | `true` |
| `MAIL_FROM` | `SENSORIA <sklep@twojadomena.pl>` (domena uwierzytelniona u dostawcy) |
| `MAIL_REPLY_TO` | opcjonalnie |

Skonfiguruj SPF, DKIM i DMARC dla domeny. Test: **Panel → Integracje → Wyślij testowy e-mail**.
Wiadomości zaległe z okresu bez konfiguracji zostaną wysłane automatycznie po restarcie.

Wysyłane są: potwierdzenie zamówienia, dostęp do materiałów, voucher (PDF), nadanie przesyłki,
gotowość do odbioru, kody logowania, linki (reset hasła, potwierdzenie adresu), przypomnienia o voucherach,
prośby o opinię, potwierdzenia zgłoszeń i alerty operacyjne.

## 3. SMS (SMSAPI.pl)

| Zmienna | Skąd |
|---|---|
| `SMS_API_TOKEN` | SMSAPI → Ustawienia → Tokeny API (token OAuth z uprawnieniem „SMS”) |
| `SMS_SENDER` | zatwierdzona nazwa nadawcy, maks. 11 znaków (np. `SENSORIA`) |

SMS-y są **transakcyjne**: wysyłamy je tylko o zamówieniu klienta — nadanie przesyłki (z numerem
przesyłki) i gotowość do odbioru w gabinecie, pod numer podany przy zamówieniu fizycznym. Treść jest
bez polskich znaków (jeden tani segment). Test: **Panel → Integracje → Wyślij testowy SMS**.
Historię SMS widzisz w szczegółach zamówienia obok historii e-maili.

Aby użyć innego dostawcy, wystarczy dodać adapter w `apps/api/src/sensoria/modules/sms/provider.py`
(interfejs `SmsProvider.send(to, text)`); reszta (kolejka, ponowienia, podgląd) działa bez zmian.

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
   wysyła klientowi e-mail i SMS, a etykieta PDF jest do pobrania w zamówieniu.
4. Rozmiar gabarytu paczkomatu (A/B/C) dobiera się z wysokości książek; wymiary i wagę uzupełnij przy produkcie.

Bez tych zmiennych działa ścieżka ręczna: wpisujesz numer nadania w zamówieniu (powiadomienia idą tak samo).
Link „śledź przesyłkę” klient dostaje automatycznie (ustawienie `orders.shipment_tracking.v1` jest
zasiewane przez `python -m sensoria.seed`).

## 5. Logowanie przez Google (opcjonalne)

`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` — Google Cloud Console → OAuth 2.0 Client ID (typ „Web”).
Redirect URI: `https://<domena>/api/auth/google/callback`. Przycisk „Zaloguj przez Google” pojawia się
dopiero po wpisaniu obu wartości.

## 6. Kopie zapasowe i serwer
Patrz `docs/wdrozenie-vps.md` (VPS, domena, HTTPS, kopie na Dysk Google, monitoring).

## 7. Lista kontrolna „klucze”

- [ ] Panel → Integracje: wszystkie wymagane pozycje „Skonfigurowane”
- [ ] Testowy e-mail i SMS dotarły
- [ ] Płatność testowa Stripe kończy się statusem „Opłacone” i mailem
- [ ] Zamówienie z książką: „Utwórz przesyłkę InPost” zwraca numer, etykietę, e-mail i SMS do klienta
- [ ] Klucze `sk_live…` wpisane dopiero po przejściu całej listy na kluczach testowych
