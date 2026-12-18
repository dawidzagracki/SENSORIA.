"use client";

import Link from "next/link";
import { BrandLogo } from "@/components/layout/brand-logo";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import {
  adminJson,
  clearSession,
  loadAdminSession,
  type AdminIdentity,
} from "@/lib/admin-api";
import { ClientApiError } from "@/lib/client-api";

type NavItem = { href: string; label: string; icon: string; owner?: boolean };

/** Grouped by task so fourteen entries read as five short lists. Icons are 24px strokes. */
const NAV_GROUPS: Array<{ title: string; items: NavItem[] }> = [
  {
    title: "Sprzedaż",
    items: [
      {
        href: "/admin",
        label: "Pulpit",
        icon: "M4 13h6V4H4zM14 20h6v-9h-6zM4 20h6v-3H4zM14 7h6V4h-6z",
      },
      {
        href: "/admin/zamowienia",
        label: "Zamówienia",
        icon: "M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6",
      },
      {
        href: "/admin/produkty",
        label: "Produkty",
        icon: "M4 8l8-4 8 4v8l-8 4-8-4zM4 8l8 4 8-4M12 12v8",
      },
      {
        href: "/admin/vouchery",
        label: "Vouchery",
        icon: "M4 7h16v4a2 2 0 0 0 0 4v4H4v-4a2 2 0 0 0 0-4zM14 7v12",
      },
      {
        href: "/admin/rabaty",
        label: "Kody rabatowe",
        owner: true,
        icon: "M4 12l8-8h8v8l-8 8zM15.5 8.5h.01",
      },
    ],
  },
  {
    title: "Klienci",
    items: [
      {
        href: "/admin/klienci",
        label: "Klienci",
        icon: "M16 20v-1a4 4 0 0 0-8 0v1M12 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
      },
      {
        href: "/admin/opinie",
        label: "Opinie",
        icon: "M12 4l2.4 4.9 5.4.8-3.9 3.8.9 5.4-4.8-2.6-4.8 2.6.9-5.4L4.2 9.7l5.4-.8z",
      },
      {
        href: "/admin/zgloszenia",
        label: "Zgłoszenia",
        icon: "M4 5h16v11H9l-5 4zM8 9h8M8 12h5",
      },
    ],
  },
  {
    title: "Treści i analiza",
    items: [
      {
        href: "/admin/strony",
        label: "Strony i FAQ",
        owner: true,
        icon: "M7 3h7l5 5v13H7zM14 3v5h5M10 13h6M10 17h6",
      },
      {
        href: "/admin/raporty",
        label: "Raporty",
        icon: "M4 20V10M10 20V4M16 20v-7M22 20H2",
      },
      {
        href: "/admin/dziennik",
        label: "Dziennik",
        owner: true,
        icon: "M12 7v5l3 2M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z",
      },
    ],
  },
  {
    title: "System",
    items: [
      {
        href: "/admin/ustawienia",
        label: "Ustawienia",
        owner: true,
        icon: "M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0M14 4v4M8 10v4M16 16v4",
      },
      {
        href: "/admin/integracje",
        label: "Integracje",
        owner: true,
        icon: "M9 7V3M15 7V3M7 7h10v4a5 5 0 0 1-10 0zM12 16v5",
      },
      {
        href: "/admin/bezpieczenstwo",
        label: "Bezpieczeństwo",
        icon: "M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6zM9 12l2 2 4-4",
      },
    ],
  },
];

function NavIcon({ path }: { path: string }) {
  return (
    <svg
      aria-hidden="true"
      className="h-5 w-5 shrink-0"
      fill="none"
      viewBox="0 0 24 24"
    >
      <path
        d={path}
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="1.7"
      />
    </svg>
  );
}

export function AdminShell({
  title,
  children,
}: {
  title: string;
  children: (admin: AdminIdentity) => ReactNode;
}) {
  const pathname = usePathname();
  const [admin, setAdmin] = useState<AdminIdentity | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    loadAdminSession()
      .then(setAdmin)
      .catch((caught: unknown) => {
        if (caught instanceof ClientApiError && caught.status === 401) {
          window.location.assign("/admin/logowanie");
          return;
        }
        setError("Nie udało się połączyć z serwerem.");
      });
  }, []);

  // The API refuses everything else until a required second factor is enrolled.
  const mustEnrol =
    Boolean(admin?.mfa?.required && !admin.mfa.enabled) &&
    pathname !== "/admin/bezpieczenstwo";
  useEffect(() => {
    if (mustEnrol) window.location.assign("/admin/bezpieczenstwo");
  }, [mustEnrol]);

  async function logout() {
    try {
      await adminJson("/auth/logout", { method: "POST" });
    } finally {
      clearSession();
      window.location.assign("/admin/logowanie");
    }
  }

  if (error)
    return (
      <main id="main-content" className="p-8">
        <p role="alert">{error}</p>
      </main>
    );
  if (!admin || mustEnrol)
    return (
      <main id="main-content" className="p-8">
        <p role="status" aria-busy="true">
          Wczytujemy panel…
        </p>
      </main>
    );
  const groups = NAV_GROUPS.map((group) => ({
    ...group,
    items: group.items.filter((item) => !item.owner || admin.role === "owner"),
  })).filter((group) => group.items.length > 0);
  const isActive = (href: string) =>
    href === "/admin" ? pathname === "/admin" : pathname.startsWith(href);
  const initials = admin.display_name
    .split(/\s+/)
    .map((part) => part[0] ?? "")
    .join("")
    .slice(0, 2)
    .toLocaleUpperCase("pl-PL");
  return (
    <div className="min-h-screen bg-surface-muted text-ink lg:grid lg:grid-cols-[16rem_minmax(0,1fr)]">
      <aside className="border-b border-border bg-surface lg:sticky lg:top-0 lg:flex lg:h-screen lg:flex-col lg:border-b-0 lg:border-r">
        <div className="flex items-center justify-between gap-3 px-4 pt-4 lg:px-5 lg:pt-6">
          <p className="flex items-baseline gap-2 font-display text-emphasis">
            <BrandLogo />
            <span className="uppercase-label text-ink-muted">panel</span>
          </p>
          <div className="flex items-center gap-2 lg:hidden">
            <a
              href="/pomoc/instrukcja-panelu-sensoria.pdf"
              download
              className="flex min-h-touch items-center rounded-pill border border-border px-4 text-body-small font-semibold text-ink"
            >
              Instrukcja
            </a>
            <button
              type="button"
              onClick={logout}
              className="min-h-touch rounded-pill border border-border px-4 text-body-small font-semibold text-accent-action"
            >
              Wyloguj
            </button>
          </div>
        </div>
        <nav
          aria-label="Panel administracyjny"
          className="mt-3 lg:mt-6 lg:flex-1 lg:overflow-y-auto lg:px-3"
        >
          <ul className="flex gap-1 overflow-x-auto px-4 pb-3 lg:block lg:space-y-5 lg:overflow-visible lg:px-0 lg:pb-4">
            {groups.map((group) => (
              <li className="contents lg:block" key={group.title}>
                <p className="uppercase-label mb-1 hidden px-3 text-ink-muted lg:block">
                  {group.title}
                </p>
                <ul className="contents lg:block lg:space-y-0.5">
                  {group.items.map((item) => {
                    const active = isActive(item.href);
                    return (
                      <li className="shrink-0 lg:shrink" key={item.href}>
                        <Link
                          href={item.href}
                          aria-current={active ? "page" : undefined}
                          ref={(node) => {
                            if (active && node && window.innerWidth < 1024)
                              node.scrollIntoView({
                                inline: "center",
                                block: "nearest",
                              });
                          }}
                          className={`flex min-h-touch items-center gap-3 whitespace-nowrap rounded-pill px-4 text-body-small transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-action lg:rounded-control lg:px-3 ${
                            active
                              ? "bg-ink font-semibold text-surface"
                              : "text-ink hover:bg-surface-muted"
                          }`}
                        >
                          <span className="hidden lg:inline-flex">
                            <NavIcon path={item.icon} />
                          </span>
                          {item.label}
                        </Link>
                      </li>
                    );
                  })}
                </ul>
              </li>
            ))}
          </ul>
        </nav>
        <div className="hidden border-t border-border px-5 py-4 lg:block">
          <div className="flex items-center gap-3">
            <span
              aria-hidden="true"
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-pill bg-surface-muted font-interface text-caption font-bold text-accent-action"
            >
              {initials}
            </span>
            <div className="min-w-0">
              <p className="break-words text-body-small font-semibold leading-tight text-ink">
                {admin.display_name}
              </p>
              <p className="text-caption text-ink-muted">
                {admin.role === "owner" ? "właścicielka" : "obsługa"}
              </p>
            </div>
          </div>
          <a
            href="/pomoc/instrukcja-panelu-sensoria.pdf"
            download
            className="mt-2 flex min-h-touch w-full items-center gap-3 rounded-control px-3 text-body-small text-ink-muted transition-colors hover:bg-surface-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-action"
          >
            <NavIcon path="M12 4v11M7 10l5 5 5-5M5 20h14" />
            Instrukcja (PDF)
          </a>
          <button
            type="button"
            onClick={logout}
            className="mt-2 flex min-h-touch w-full items-center gap-3 rounded-control px-3 text-body-small text-ink-muted transition-colors hover:bg-surface-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-action"
          >
            <NavIcon path="M15 4h4v16h-4M10 8l-4 4 4 4M6 12h10" />
            Wyloguj
          </button>
        </div>
      </aside>
      <main
        id="main-content"
        tabIndex={-1}
        className="min-w-0 p-4 focus:outline-none md:p-8 lg:p-10"
      >
        <div className="mx-auto max-w-page-shell">
          <h1 className="font-display text-title font-extrabold tracking-tight text-ink">
            {title}
          </h1>
          <div className="mt-6">{children(admin)}</div>
        </div>
      </main>
    </div>
  );
}
