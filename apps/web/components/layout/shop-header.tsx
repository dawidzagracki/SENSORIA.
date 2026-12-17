"use client";

import Link from "next/link";
import { useRef } from "react";
import { BrandLogo } from "./brand-logo";
import { CartLink } from "./cart-link";
import { AccountLink } from "./account-link";
import { MainNavigation } from "./main-navigation";
import { MobileMenu } from "./mobile-menu";

export function ShopHeader() {
  const desktopNavigationRef = useRef<HTMLElement>(null);

  return (
    <header className="sticky top-0 z-30 border-b border-border bg-surface/95 backdrop-blur">
      <div className="mx-auto flex max-w-page-shell items-center justify-between gap-2 px-4 py-3 sm:py-4">
        <Link
          aria-label="Sensoria — strona główna"
          className="inline-flex min-h-touch shrink-0 items-center whitespace-nowrap rounded-card text-[22px] leading-none sm:text-[26px] text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-action focus-visible:ring-offset-2 focus-visible:ring-offset-surface"
          href="/"
        >
          <BrandLogo />
        </Link>
        <MainNavigation
          className="hidden lg:block"
          navRef={desktopNavigationRef}
        />
        <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
          <AccountLink />
          <CartLink />
          <MobileMenu desktopNavigationRef={desktopNavigationRef} />
        </div>
      </div>
    </header>
  );
}
