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
      className="relative inline-flex min-h-touch min-w-touch items-center justify-center gap-2 rounded-pill border border-accent-action p-0 md:px-4 md:py-2 font-interface text-button font-semibold text-accent-action transition-colors hover:bg-surface-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-action focus-visible:ring-offset-2 focus-visible:ring-offset-surface"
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
          className="absolute -right-1 -top-1 flex h-5 min-w-5 items-center justify-center rounded-pill bg-accent-action px-1 text-caption leading-none text-surface md:static md:h-auto md:min-w-0 md:px-2 md:py-1 md:text-button"
        >
          {count}
        </span>
      ) : null}
    </Link>
  );
}
