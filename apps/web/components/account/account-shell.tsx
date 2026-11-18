"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";

export type AccountSection = "library" | "vouchers" | "orders" | "data";

const NAV: Array<{ id: AccountSection; label: string; href: string }> = [
  { id: "library", label: "Moja biblioteka", href: "/konto/biblioteka" },
  { id: "vouchers", label: "Moje vouchery", href: "/konto/vouchery" },
  { id: "orders", label: "Zamówienia", href: "/konto/zamowienia" },
  { id: "data", label: "Dane i zgody", href: "/konto/dane" },
];

const API = process.env.NEXT_PUBLIC_API_URL?.replace(/\/+$/, "") || "/api";

function initials(name: string | null): string {
  const letters = (name ?? "")
    .split(/\s+/)
    .map((part) => part[0])
    .filter(Boolean)
    .slice(0, 2)
    .join("")
    .toUpperCase();
  return letters || "S";
}

function monthYear(value: string | null | undefined): string | null {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  // With a day in the pattern Polish uses the genitive ("listopada"); then drop the day.
  return new Intl.DateTimeFormat("pl-PL", {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "Europe/Warsaw",
  })
    .format(date)
    .replace(/^\d+\s+/, "");
}

export type AccountShellProps = {
  active: AccountSection;
  title: string;
  subtitle?: string;
  /** Page-specific name/date win over the session lookup. */
  customerName?: string | null;
  firstPurchaseAt?: string | null;
  contactEmail?: string | null;
  contactPhone?: string | null;
  voucherCount?: number;
  /** Pages without their own profile data let the shell look the name up from the session. */
  lookupProfile?: boolean;
  heroExtra?: ReactNode;
  contentLabel: string;
  children: ReactNode;
};

/** One frame for every account screen: hero, profile, navigation, help and the content column. */
export function AccountShell({
  active,
  title,
  subtitle,
  customerName,
  firstPurchaseAt,
  contactEmail,
  contactPhone,
  voucherCount,
  lookupProfile = false,
  heroExtra,
  contentLabel,
  children,
}: AccountShellProps) {
  const [sessionName, setSessionName] = useState<string | null>(null);
  useEffect(() => {
    if (!lookupProfile || customerName) return;
    let active = true;
    void fetch(`${API}/accounts/session`, {
      credentials: "include",
      cache: "no-store",
    })
      .then((response) => (response.ok ? response.json() : null))
      .then(
        (
          body: {
            customer?: { first_name?: string; last_name?: string };
          } | null,
        ) => {
          if (!active || !body?.customer) return;
          setSessionName(
            `${body.customer.first_name ?? ""} ${body.customer.last_name ?? ""}`.trim() ||
              null,
          );
        },
      )
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, [customerName, lookupProfile]);
  const name = customerName ?? sessionName;
  const since = monthYear(firstPurchaseAt);

  return (
    <main id="main-content" className="min-h-[60vh] bg-surface text-ink">
      <section className="bg-gradient-to-br from-surface-muted to-surface py-10 md:py-12">
        <div className="mx-auto max-w-page-shell px-4">
          <p className="text-caption font-bold tracking-wide text-accent-action">
            TWOJE KONTO
          </p>
          <h1 className="mt-2 font-display text-title font-bold md:text-display">
            {title}
          </h1>
          {subtitle ? (
            <p className="mt-3 max-w-prose text-body text-ink-muted">
              {subtitle}
            </p>
          ) : null}
          {heroExtra ? <div className="mt-4">{heroExtra}</div> : null}
        </div>
      </section>
      <div className="mx-auto grid max-w-page-shell gap-8 px-4 py-8 lg:grid-cols-[17rem_minmax(0,1fr)] lg:py-12">
        <aside className="space-y-4">
          <section
            aria-label="Profil"
            className="flex items-center gap-3 rounded-card bg-surface-muted p-4"
          >
            <span
              aria-hidden="true"
              className="grid size-12 shrink-0 place-items-center rounded-full bg-accent-action font-bold text-surface"
            >
              {initials(name)}
            </span>
            <div className="min-w-0">
              <p className="break-words font-semibold">
                {name ?? "Twoje konto"}
              </p>
              {since ? (
                <p className="text-caption text-ink-muted">Klient od {since}</p>
              ) : null}
            </div>
          </section>
          <nav
            aria-label="Twoje konto"
            className="rounded-card border border-border bg-surface p-2"
          >
            <ul className="space-y-1">
              {NAV.map((item) => (
                <li key={item.id}>
                  <Link
                    href={item.href}
                    aria-current={item.id === active ? "page" : undefined}
                    className={`flex min-h-touch items-center justify-between gap-2 rounded-control px-3 text-body-small focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-action ${
                      item.id === active
                        ? "bg-ink font-semibold text-surface"
                        : "text-ink hover:bg-surface-muted"
                    }`}
                  >
                    {item.label}
                    {item.id === "vouchers" && voucherCount ? (
                      <span className="rounded-pill bg-accent-action px-2 text-caption font-bold text-surface">
                        {voucherCount}
                      </span>
                    ) : null}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
          <section className="rounded-card border border-border bg-surface p-4 text-body-small">
            <h2 className="font-semibold">Potrzebujesz pomocy?</h2>
            {contactEmail ? (
              <a
                className="mt-2 block break-all text-accent-action underline"
                href={`mailto:${contactEmail}`}
              >
                {contactEmail}
              </a>
            ) : null}
            {contactPhone ? (
              <a
                className="mt-1 block text-accent-action underline"
                href={`tel:${contactPhone}`}
              >
                {contactPhone}
              </a>
            ) : null}
            <Link
              className="mt-2 inline-block font-semibold text-accent-action underline"
              href="/pomoc"
            >
              Centrum pomocy
            </Link>
          </section>
        </aside>
        <section aria-label={contentLabel} className="min-w-0">
          {children}
        </section>
      </div>
    </main>
  );
}
