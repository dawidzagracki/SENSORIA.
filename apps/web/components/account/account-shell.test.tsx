import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { AccountShell } from "@/components/account/account-shell";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("AccountShell", () => {
  it("shows one navigation with every account section and marks the active one", () => {
    render(
      <AccountShell
        active="orders"
        contentLabel="Historia"
        customerName="Anna Kowalska"
        title="Zamówienia"
      >
        <p>Treść strony</p>
      </AccountShell>,
    );
    const nav = screen.getByRole("navigation", { name: "Twoje konto" });
    const links = nav.querySelectorAll("a");
    expect(Array.from(links).map((link) => link.getAttribute("href"))).toEqual([
      "/konto/biblioteka",
      "/konto/vouchery",
      "/konto/zamowienia",
      "/konto/dane",
    ]);
    expect(screen.getByRole("link", { name: "Zamówienia" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(
      "Zamówienia",
    );
    expect(screen.getByText("Anna Kowalska")).toBeInTheDocument();
    expect(screen.getByText("Treść strony")).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: "Centrum pomocy" }),
    ).toHaveAttribute("href", "/pomoc");
  });

  it("looks the name up from the session only when asked to", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        customer: { first_name: "Ewa", last_name: "Nowak" },
      }),
    });
    vi.stubGlobal("fetch", fetchMock);
    render(
      <AccountShell
        active="library"
        contentLabel="Biblioteka"
        lookupProfile
        title="Moja biblioteka"
      >
        <p>x</p>
      </AccountShell>,
    );
    expect(await screen.findByText("Ewa Nowak")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(1);
    vi.unstubAllGlobals();
  });

  it("does not call the API when the page supplies its own data", () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    render(
      <AccountShell active="data" contentLabel="Dane" title="Dane i zgody">
        <p>x</p>
      </AccountShell>,
    );
    expect(fetchMock).not.toHaveBeenCalled();
    vi.unstubAllGlobals();
  });
});
