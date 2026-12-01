"use client";

import { BrandLogo } from "@/components/layout/brand-logo";
import { useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/text-field";
import { setSession, type AdminIdentity } from "@/lib/admin-api";
import { apiJson, ClientApiError } from "@/lib/client-api";

export function AdminLoginForm() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [challenge, setChallenge] = useState("");
  const [code, setCode] = useState("");

  function enter(data: { admin: AdminIdentity; csrf_token: string }) {
    setSession(data.admin, data.csrf_token);
    window.location.assign("/admin");
  }

  async function submitCode(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      enter(
        await apiJson("/admin/auth/login/mfa", {
          method: "POST",
          json: { challenge, code: code.trim() },
        }),
      );
    } catch (caught) {
      setError(
        caught instanceof Error ? caught.message : "Nie udało się zalogować.",
      );
      if (
        caught instanceof ClientApiError &&
        caught.code === "ADMIN_CHALLENGE_EXPIRED"
      ) {
        setChallenge("");
        setPassword("");
      }
      setCode("");
      setBusy(false);
    }
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const data = await apiJson<
        | { mfa_required: true; challenge: string }
        | { mfa_required?: false; admin: AdminIdentity; csrf_token: string }
      >("/admin/auth/login", { method: "POST", json: { email, password } });
      if (data.mfa_required) {
        setChallenge(data.challenge);
        setBusy(false);
        return;
      }
      enter(data);
    } catch (caught) {
      setError(
        caught instanceof Error ? caught.message : "Nie udało się zalogować.",
      );
      setBusy(false);
    }
  }

  return (
    <main
      id="main-content"
      tabIndex={-1}
      className="mx-auto flex min-h-screen w-full max-w-md flex-col justify-center px-4 py-10 focus:outline-none"
    >
      <p className="font-display text-emphasis">
        <BrandLogo />
      </p>
      <h1 className="mt-2 font-display text-title text-ink">Panel sklepu</h1>
      {challenge ? (
        <form onSubmit={submitCode} className="mt-6 space-y-4" noValidate>
          {error ? <Alert variant="error">{error}</Alert> : null}
          <p className="text-body-small text-ink-muted">
            Wpisz 6-cyfrowy kod z aplikacji uwierzytelniającej. Nie masz
            telefonu? Użyj jednego z kodów zapasowych.
          </p>
          <TextField
            label="Kod weryfikacyjny"
            autoComplete="one-time-code"
            autoFocus
            required
            maxLength={32}
            value={code}
            onChange={(e) => setCode(e.target.value)}
          />
          <Button
            type="submit"
            size="lg"
            loading={busy}
            disabled={code.trim().length < 6}
            className="w-full"
          >
            Potwierdź kod
          </Button>
          <Button
            variant="text"
            onClick={() => {
              setChallenge("");
              setPassword("");
              setCode("");
              setError("");
            }}
          >
            Wróć do logowania
          </Button>
        </form>
      ) : null}
      <form
        onSubmit={submit}
        className="mt-6 space-y-4"
        noValidate
        hidden={Boolean(challenge)}
      >
        {error && !challenge ? <Alert variant="error">{error}</Alert> : null}
        <TextField
          label="Adres e-mail"
          type="email"
          autoComplete="username"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <TextField
          label="Hasło"
          type="password"
          autoComplete="current-password"
          required
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        <Button type="submit" size="lg" loading={busy} className="w-full">
          Zaloguj się
        </Button>
        <p className="text-caption text-ink-muted">
          Po kilku nieudanych próbach logowanie jest blokowane na 15 minut.
        </p>
      </form>
    </main>
  );
}
