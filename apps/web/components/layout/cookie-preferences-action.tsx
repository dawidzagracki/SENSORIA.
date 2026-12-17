"use client";

import { OPEN_EVENT } from "../cookies/cookie-consent";

/** Footer entry point that reopens the cookie settings dialog. */
export function CookiePreferencesAction({
  onOpenPreferences,
}: {
  /** Kept for tests and non-browser hosts; defaults to the shared window event. */
  onOpenPreferences?: () => void;
  demoEnabled?: boolean;
}) {
  return (
    <button
      className="inline-flex min-h-touch items-center rounded-card text-left text-body-small text-ink-muted underline-offset-4 hover:text-ink hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-action"
      onClick={() => {
        if (onOpenPreferences) onOpenPreferences();
        else window.dispatchEvent(new Event(OPEN_EVENT));
      }}
      type="button"
    >
      Ustawienia cookies
    </button>
  );
}
