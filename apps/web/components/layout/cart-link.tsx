"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { formatCartAccessibleName, useCartCount } from "./cart-count-provider";

export function CartLink() {
  const { count } = useCartCount();
  const pathname = usePathname();
  const accessibleName = formatCartAccessibleName(count);

  return (
    <Link
      aria-label={accessibleName}
      aria-current={pathname === "/koszyk" ? "page" : undefined}
      className="inline-flex min-h-touch items-center justify-center gap-2 rounded-pill border border-accent-action px-3 py-2 md:px-4 font-interface text-button font-semibold text-accent-action transition-colors hover:bg-surface-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-action focus-visible:ring-offset-2 focus-visible:ring-offset-surface"
      href="/koszyk"
    >
      <svg
        aria-hidden="true"
        className="h-5 w-5 md:hidden"
        fill="none"
        viewBox="0 0 24 24"
      >
        <path
          d="M5 8h14l-1.2 11.1a1 1 0 0 1-1 .9H7.2a1 1 0 0 1-1-.9z M9 8V7a3 3 0 0 1 6 0v1"
          stroke="currentColor"
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeWidth="1.8"
        />
      </svg>
      <span className="hidden md:inline">Koszyk</span>
      {count !== null ? (
        <span
          aria-hidden="true"
          className="rounded-pill bg-accent-action px-2 py-1 text-surface"
        >
          {count}
        </span>
      ) : null}
    </Link>
  );
}
