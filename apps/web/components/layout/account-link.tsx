"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";

export const ACCOUNT_SESSION_EVENT = "sensoria:account-session";
const API = process.env.NEXT_PUBLIC_API_URL?.replace(/\/+$/, "") || "/api";

/** Shows "Moje konto" for a signed-in customer and "Zaloguj się" otherwise. */
export function AccountLink() {
  const pathname = usePathname();
  const [firstName, setFirstName] = useState<string | null>(null);
  const isAccountPage = pathname === "/konto" || pathname.startsWith("/konto/");

  useEffect(() => {
    let active = true;
    function load() {
      void fetch(`${API}/accounts/session`, {
        credentials: "include",
        cache: "no-store",
      })
        .then(async (response) => {
          if (!response.ok) return null;
          const body = (await response.json()) as {
            customer?: { first_name?: string };
          };
          return body.customer?.first_name ?? "";
        })
        .catch(() => null)
        .then((value) => {
          if (active) setFirstName(value);
        });
    }
    load();
    window.addEventListener(ACCOUNT_SESSION_EVENT, load);
    return () => {
      active = false;
      window.removeEventListener(ACCOUNT_SESSION_EVENT, load);
    };
  }, [pathname]);

  const label = firstName === null ? "Zaloguj się" : "Moje konto";
  return (
    <Link
      aria-current={isAccountPage ? "page" : undefined}
      aria-label={label}
      className="inline-flex min-h-touch min-w-touch items-center justify-center rounded-pill border border-accent-action p-0 font-interface text-button font-semibold text-accent-action transition-colors hover:bg-surface-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-action focus-visible:ring-offset-2 focus-visible:ring-offset-surface md:px-4 md:py-2"
      href="/konto"
    >
      <svg
        aria-hidden="true"
        className="h-5 w-5 md:hidden"
        fill="none"
        viewBox="0 0 24 24"
      >
        <path
          d="M18 20v-1a5 5 0 0 0-10 0v1M13 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7z"
          stroke="currentColor"
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeWidth="1.8"
          transform="translate(-1 0)"
        />
      </svg>
      <span aria-hidden="true" className="hidden md:inline">
        {label}
      </span>
    </Link>
  );
}
