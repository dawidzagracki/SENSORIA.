"use client";

import { useEffect, useState } from "react";
import { AdminShell } from "@/components/admin/admin-shell";
import {
  Card,
  ErrorBox,
  Field,
  Loading,
  inputClass,
} from "@/components/admin/ui";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { adminJson, errorText } from "@/lib/admin-api";

type Item = {
  key: string;
  name: string;
  configured: boolean;
  detail: string | null;
  env: string[];
  help: string;
};

function Integrations() {
  const [items, setItems] = useState<Item[] | null>(null);
  const [error, setError] = useState("");
  const [mail, setMail] = useState("");
  const [phone, setPhone] = useState("");
  const [info, setInfo] = useState("");
  const [busy, setBusy] = useState("");

  useEffect(() => {
    adminJson<{ items: Item[] }>("/integrations")
      .then((data) => setItems(data.items))
      .catch((e: unknown) =>
        setError(errorText(e, "Nie udało się wczytać integracji.")),
      );
  }, []);

  async function test(kind: "mail" | "sms") {
    setBusy(kind);
    setError("");
    setInfo("");
    try {
      const result = await adminJson<{ message: string; configured: boolean }>(
        `/integrations/test-${kind}`,
        {
          method: "POST",
          json: kind === "mail" ? { to: mail } : { phone },
        },
      );
      setInfo(
        result.configured
          ? result.message
          : `${result.message} Integracja nie jest jeszcze skonfigurowana — wiadomość poczeka w kolejce.`,
      );
    } catch (e) {
      setError(errorText(e, "Nie udało się wysłać testu."));
    } finally {
      setBusy("");
    }
  }

  if (error && !items) return <ErrorBox message={error} />;
  if (!items) return <Loading />;
  const missing = items.filter((item) => !item.configured).length;
  return (
    <div className="space-y-4">
      <Card>
        <p className="text-body">
          {missing === 0
            ? "Wszystkie integracje są skonfigurowane."
            : `Do podpięcia: ${missing}. Klucze wpisujesz w pliku .env na serwerze (nigdy w panelu) i restartujesz usługę API — szczegóły w docs/podlaczenie-kluczy.md.`}
        </p>
      </Card>
      <div className="grid gap-4 md:grid-cols-2">
        {items.map((item) => (
          <Card key={item.key} title={item.name}>
            <p className="mb-3">
              <span
                className={`inline-flex min-h-8 items-center rounded-pill px-3 text-caption font-bold ${
                  item.configured
                    ? "bg-success text-on-success"
                    : "bg-warning text-on-warning"
                }`}
              >
                {item.configured ? "Skonfigurowane" : "Do podpięcia"}
              </span>
              {item.detail ? (
                <span className="ml-2 text-caption text-ink-muted">
                  {item.detail}
                </span>
              ) : null}
            </p>
            <p className="text-body-small text-ink-muted">{item.help}</p>
            <p className="mt-3 break-words font-mono text-caption text-ink">
              {item.env.join(" · ")}
            </p>
          </Card>
        ))}
      </div>
      <Card title="Wyślij wiadomość testową">
        {error ? <ErrorBox message={error} /> : null}
        {info ? <Alert variant="success">{info}</Alert> : null}
        <div className="mt-3 grid gap-4 md:grid-cols-2">
          <form
            className="space-y-3"
            onSubmit={(e) => {
              e.preventDefault();
              void test("mail");
            }}
          >
            <Field label="Adres e-mail odbiorcy">
              <input
                className={inputClass}
                type="email"
                required
                value={mail}
                onChange={(e) => setMail(e.target.value)}
              />
            </Field>
            <Button type="submit" loading={busy === "mail"}>
              Wyślij testowy e-mail
            </Button>
          </form>
          <form
            className="space-y-3"
            onSubmit={(e) => {
              e.preventDefault();
              void test("sms");
            }}
          >
            <Field label="Numer telefonu (np. 600 100 200)">
              <input
                className={inputClass}
                type="tel"
                required
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
              />
            </Field>
            <Button type="submit" loading={busy === "sms"}>
              Wyślij testowy SMS
            </Button>
          </form>
        </div>
      </Card>
    </div>
  );
}

export function AdminIntegrations() {
  return (
    <AdminShell title="Integracje">
      {(admin) =>
        admin.role === "owner" ? (
          <Integrations />
        ) : (
          <Alert variant="warning">
            Ta sekcja jest dostępna dla właścicielki.
          </Alert>
        )
      }
    </AdminShell>
  );
}
