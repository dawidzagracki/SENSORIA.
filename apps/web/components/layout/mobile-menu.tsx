"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Button } from "../ui/button";
import { Modal } from "../ui/modal";
import { breakpointTokens } from "../../tailwind.config";
import { MainNavigation } from "./main-navigation";

const desktopBreakpoint = breakpointTokens.find(
  ({ name }) => name === "lg",
)!.value;
const dialogId = "mobile-navigation-dialog";

export function MobileMenu({
  desktopNavigationRef,
}: {
  desktopNavigationRef: React.RefObject<HTMLElement | null>;
}) {
  const [open, setOpen] = useState(false);
  const openRef = useRef(false);
  useEffect(() => {
    openRef.current = open;
  }, [open]);
  useEffect(() => {
    const media = window.matchMedia(`(min-width: ${desktopBreakpoint})`);
    function closeAtDesktop(event: MediaQueryListEvent) {
      if (!event.matches || !openRef.current) return;
      setOpen(false);
      window.requestAnimationFrame(() => {
        desktopNavigationRef.current?.querySelector<HTMLElement>("a")?.focus();
      });
    }
    media.addEventListener("change", closeAtDesktop);
    return () => media.removeEventListener("change", closeAtDesktop);
  }, [desktopNavigationRef]);

  return (
    <div className="lg:hidden">
      <Button
        aria-controls={dialogId}
        aria-expanded={open}
        aria-label="Menu"
        className="!min-h-touch !min-w-touch !p-0 md:!px-4 md:!py-2"
        onClick={() => setOpen(true)}
        variant="secondary"
      >
        <svg
          aria-hidden="true"
          className="h-5 w-5 md:hidden"
          fill="none"
          viewBox="0 0 24 24"
        >
          <path
            d="M4 7h16M4 12h16M4 17h16"
            stroke="currentColor"
            strokeLinecap="round"
            strokeWidth="1.8"
          />
        </svg>
        <span aria-hidden="true" className="hidden md:inline">
          Menu
        </span>
      </Button>
      <Modal
        id={dialogId}
        onOpenChange={setOpen}
        open={open}
        title="Nawigacja główna"
      >
        {open ? (
          <>
            <MainNavigation onNavigate={() => setOpen(false)} />
            <div className="mt-4 border-t border-border pt-4">
              <Link
                className="flex min-h-touch items-center rounded-card px-3 py-2 font-interface text-button font-semibold text-accent-action hover:bg-surface-muted"
                href="/konto"
                onClick={() => setOpen(false)}
              >
                Zaloguj się / moje konto
              </Link>
            </div>
          </>
        ) : null}
      </Modal>
    </div>
  );
}
