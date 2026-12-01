"use client";

import { useState, type FormEvent } from "react";
import { AdminShell } from "@/components/admin/admin-shell";
import { Card, ErrorBox, Field, inputClass } from "@/components/admin/ui";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  adminJson,
  errorText,
  loadAdminSession,
  type AdminMfaState,
} from "@/lib/admin-api";

type Setup = { secret: string; otpauth_uri: string; qr_svg: string };

function RecoveryCodes({
  codes,
  onDone,
}: {
  codes: string[];
  onDone: () => void;
}) {
  return (
    <Card title="Kody zapasowe — zapisz je teraz">
      <Alert variant="warning">
        Pokazujemy je tylko raz. Każdy działa jeden raz i pozwala zalogować się
        bez telefonu. Przechowuj je w menedżerze haseł albo wydrukowane.
      </Alert>
      <ul
        aria-label="Kody zapasowe"
        className="mt-4 grid grid-cols-2 gap-2 font-mono text-body md:grid-cols-5"
      >
        {codes.map((code) => (
          <li
            key={code}
            className="rounded-control bg-surface-muted px-3 py-2 text-center"
          >
            {code}
          </li>
        ))}
      </ul>
      <div className="mt-4">
        <Button onClick={onDone}>Zapisałam kody</Button>
      </div>
    </Card>
  );
}

function Security({ initial }: { initial: AdminMfaState }) {
  const [mfa, setMfa] = useState(initial);
  const [setup, setSetup] = useState<Setup | null>(null);
  const [codes, setCodes] = useState<string[] | null>(null);
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  async function run(name: string, action: () => Promise<void>) {
    setBusy(name);
    setError("");
    try {
      await action();
    } catch (e) {
      setError(errorText(e, "Operacja nie powiodła się."));
    } finally {
      setBusy("");
    }
  }

  const refresh = async () => {
    const admin = await loadAdminSession();
    if (admin.mfa) setMfa(admin.mfa);
  };

  const start = () =>
    run("setup", async () => {
      setSetup(await adminJson<Setup>("/auth/2fa/setup", { method: "POST" }));
    });

  const enable = (event: FormEvent) => {
    event.preventDefault();
    void run("enable", async () => {
      const result = await adminJson<{ recovery_codes: string[] }>(
        "/auth/2fa/enable",
        { method: "POST", json: { code: code.trim() } },
      );
      setCodes(result.recovery_codes);
      setSetup(null);
      setCode("");
      await refresh();
    });
  };

  const regenerate = () =>
    run("codes", async () => {
      const result = await adminJson<{ recovery_codes: string[] }>(
        "/auth/2fa/recovery-codes",
        { method: "POST", json: { password, code: code.trim() } },
      );
      setCodes(result.recovery_codes);
      setPassword("");
      setCode("");
      await refresh();
    });

  const disable = () =>
    run("disable", async () => {
      await adminJson("/auth/2fa/disable", {
        method: "POST",
        json: { password, code: code.trim() },
      });
      setPassword("");
      setCode("");
      await refresh();
    });

  if (codes)
    return <RecoveryCodes codes={codes} onDone={() => setCodes(null)} />;

  return (
    <div className="space-y-4">
      <ErrorBox message={error} />
      <Card title="Logowanie dwuskładnikowe">
        {mfa.enabled ? (
          <>
            <Alert variant="success">
              Włączone. Przy logowaniu oprócz hasła podajesz kod z aplikacji.
            </Alert>
            <p className="mt-3 text-body-small text-ink-muted">
              Pozostałe kody zapasowe: {mfa.recovery_codes_left}. Aby
              wygenerować nowe
              {mfa.required ? "" : " lub wyłączyć zabezpieczenie"}, podaj hasło
              i aktualny kod.
            </p>
            <div className="mt-4 grid max-w-xl gap-3 md:grid-cols-2">
              <Field label="Hasło">
                <input
                  className={inputClass}
                  type="password"
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
              </Field>
              <Field label="Kod z aplikacji">
                <input
                  className={inputClass}
                  autoComplete="one-time-code"
                  maxLength={32}
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                />
              </Field>
            </div>
            <div className="mt-4 flex flex-wrap gap-3">
              <Button
                variant="secondary"
                loading={busy === "codes"}
                disabled={!password || code.trim().length < 6}
                onClick={() => void regenerate()}
              >
                Nowe kody zapasowe
              </Button>
              {mfa.required ? null : (
                <Button
                  variant="text"
                  loading={busy === "disable"}
                  disabled={!password || code.trim().length < 6}
                  onClick={() => void disable()}
                >
                  Wyłącz logowanie dwuskładnikowe
                </Button>
              )}
            </div>
          </>
        ) : (
          <>
            {mfa.required ? (
              <Alert variant="warning">
                Włącz to zabezpieczenie, aby korzystać z panelu.
              </Alert>
            ) : null}
            <p className="mt-3 text-body-small text-ink-muted">
              Potrzebujesz aplikacji uwierzytelniającej na telefonie, np. Google
              Authenticator, Microsoft Authenticator lub 1Password.
            </p>
            {setup ? (
              <div className="mt-4 space-y-4">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  alt="Kod QR do zeskanowania w aplikacji uwierzytelniającej"
                  className="h-56 w-56 rounded-card border border-border bg-surface p-2"
                  height={224}
                  width={224}
                  src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(setup.qr_svg)}`}
                />
                <p className="text-body-small text-ink-muted">
                  Nie możesz zeskanować? Wpisz w aplikacji klucz:{" "}
                  <code
                    className="break-all font-mono text-ink"
                    data-testid="totp-secret"
                  >
                    {setup.secret}
                  </code>
                </p>
                <form onSubmit={enable} className="max-w-xs space-y-3">
                  <Field label="Kod z aplikacji">
                    <input
                      className={inputClass}
                      inputMode="numeric"
                      autoComplete="one-time-code"
                      maxLength={6}
                      required
                      value={code}
                      onChange={(e) => setCode(e.target.value)}
                    />
                  </Field>
                  <Button
                    type="submit"
                    loading={busy === "enable"}
                    disabled={code.trim().length !== 6}
                  >
                    Włącz
                  </Button>
                </form>
              </div>
            ) : (
              <div className="mt-4">
                <Button loading={busy === "setup"} onClick={() => void start()}>
                  Skonfiguruj
                </Button>
              </div>
            )}
          </>
        )}
      </Card>
    </div>
  );
}

export function AdminSecurity() {
  return (
    <AdminShell title="Bezpieczeństwo">
      {(admin) => (
        <Security
          initial={
            admin.mfa ?? {
              enabled: false,
              required: false,
              recovery_codes_left: 0,
            }
          }
        />
      )}
    </AdminShell>
  );
}
