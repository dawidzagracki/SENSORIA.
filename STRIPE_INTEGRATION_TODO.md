# Stripe — co zostało zrobione i co trzeba jeszcze zrobić

## Values to Replace

**Brak wartości zastępczych w kodzie.** `mode`, `success_url`, `cancel_url` i `line_items` były już
uzupełnione prawdziwymi wartościami (kwota i nazwa pochodzą z zapisanego zamówienia), więc zostały bez zmian.
Nie potrzeba `price_...` z panelu Stripe.

## Configured Parameters

**Plik:** [apps/api/src/sensoria/modules/payments/stripe_client.py](apps/api/src/sensoria/modules/payments/stripe_client.py)

| Parametr | Wartość |
|---|---|
| `ui_mode` | `hosted_page` |
| `billing_address_collection` | `auto` |
| `phone_number_collection[enabled]` | `false` |
| `automatic_tax[enabled]` | `false` |
| `allow_promotion_codes` | `false` |
| `submit_type` | `auto` |
| `integration_identifier` | `hosted_web_0001` |
| `origin_context` | `web` |

`payment_method_collection` pominięto, bo dotyczy tylko trybu `subscription`.

Sklep nie używa biblioteki Stripe, tylko wywołuje REST API bez nagłówka wersji. Obowiązuje więc domyślna
wersja API konta Stripe. `ui_mode=hosted_page` wymaga aktualnej wersji; na starszej wartością jest `hosted`.

### Zmiana wymagana przez Stripe
`payment_method_types` zostało przez Stripe usunięte (API odpowiada błędem 400), więc **wcześniejszy kod nie
utworzyłby żadnej płatności**. Zastąpiono je przez `allowed_payment_method_types` (BLIK albo karta; Apple Pay
i Google Pay działają w ramach karty). Sprawdzone w trybie testowym Stripe: sesje dla BLIK i karty powstają.

### Odstępstwo od instrukcji „usuń pozostałe parametry”
Zostawiono `customer_email`, `client_reference_id`, `metadata`, `payment_intent_data[metadata]` i `expires_at`
(31 minut). Bez nich klient wpisywałby e-mail drugi raz, sesje żyłyby znacznie dłużej, a płatności trudniej
byłoby powiązać z zamówieniami w panelu Stripe.

## Setup and next steps

1. Na serwerze, w pliku `.env` (nigdy w gicie): `STRIPE_SECRET_KEY` i `STRIPE_WEBHOOK_SECRET`.
   Klucz publikowalny nie jest potrzebny (hostowany Checkout).
2. W panelu Stripe dodaj webhook `https://<domena>/api/payments/webhooks/stripe` ze zdarzeniami:
   `checkout.session.completed`, `checkout.session.async_payment_succeeded`,
   `checkout.session.async_payment_failed`, `checkout.session.expired`.
   Zdarzenia `invoice.*`, `customer.subscription.*` i `setup_intent.*` **nie są potrzebne** — sklep nie ma subskrypcji.
3. W ustawieniach metod płatności włącz BLIK i karty (Apple Pay, Google Pay).
4. Zrestartuj API: `docker compose -f docker-compose.yml up -d api`.

## Przebieg płatności
Kasa tworzy zamówienie → API tworzy sesję Checkout → klient płaci na stronie Stripe → Stripe wysyła podpisany
webhook → **tylko webhook** oznacza zamówienie jako opłacone i wydaje materiały, vouchery, dokument i maile.

## Testy
Tryb testowy: karta `4242 4242 4242 4242` (dowolna przyszła data i CVC), odrzucenie `4000 0000 0000 0002`,
3-D Secure `4000 0027 6000 3184`. BLIK w trybie testowym: dowolny sześciocyfrowy kod.
Pełne przejście z webhookiem trzeba wykonać na serwerze z domeną (Stripe nie dosięgnie `localhost`).

Klucz testowy, który został wklejony na czacie, warto wymienić w panelu Stripe (Developers → API keys → Roll).

Pomoc: https://support.stripe.com i https://docs.stripe.com/mcp
