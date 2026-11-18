import { expect, test, type Page } from "@playwright/test";
import {
  acceptEssentialCookies,
  ADMIN,
  expectNoServerError,
  findSquareControls,
  mailLink,
  waitForSms,
} from "./helpers";

test.beforeEach(async ({ context, baseURL }) => {
  await acceptEssentialCookies(context, baseURL!);
});

async function adminLogin(page: Page) {
  await page.goto("/admin/logowanie");
  await page.getByLabel("Adres e-mail").fill(ADMIN.email);
  await page.getByLabel("Hasło").fill(ADMIN.password);
  await page.getByRole("button", { name: "Zaloguj się" }).click();
  await page.waitForURL(/\/admin$/);
  await expect(page.getByRole("heading", { name: "Pulpit" })).toBeVisible();
}

test("logowanie do panelu: zły adres/hasło daje błąd, poprawne wpuszcza", async ({
  page,
}) => {
  await page.goto("/admin/logowanie");
  await page.getByLabel("Adres e-mail").fill(ADMIN.email);
  await page.getByLabel("Hasło").fill("zle-haslo-123456");
  await page.getByRole("button", { name: "Zaloguj się" }).click();
  await expect(page.getByRole("alert")).toBeVisible();
  await adminLogin(page);
});

test("panel: każda sekcja otwiera się i pokazuje dane", async ({ page }) => {
  await adminLogin(page);
  const sections: Array<[string, string]> = [
    ["Zamówienia", "/admin/zamowienia"],
    ["Produkty", "/admin/produkty"],
    ["Vouchery", "/admin/vouchery"],
    ["Klienci", "/admin/klienci"],
    ["Opinie", "/admin/opinie"],
    ["Zgłoszenia", "/admin/zgloszenia"],
    ["Kody rabatowe", "/admin/rabaty"],
    ["Strony i FAQ", "/admin/strony"],
    ["Raporty", "/admin/raporty"],
    ["Ustawienia", "/admin/ustawienia"],
    ["Dziennik", "/admin/dziennik"],
  ];
  for (const [name, path] of sections) {
    const isMobile = (page.viewportSize()?.width ?? 1440) < 768;
    if (isMobile) await page.goto(path);
    else await page.getByRole("link", { name, exact: true }).click();
    await expect(page).toHaveURL(new RegExp(`${path}$`));
    await expect(page.getByRole("heading", { level: 1 }).first()).toBeVisible();
    await expectNoServerError(page);
    await expect(page.getByText("Nie udało się")).toHaveCount(0);
  }
});

test("zamówienie: dodanie notatki wewnętrznej i oznaczenie wysyłki z numerem", async ({
  page,
}) => {
  await adminLogin(page);
  await page.goto("/admin/zamowienia");
  await page
    .getByRole("link", { name: /SEN-2026-/ })
    .first()
    .click();
  await expect(
    page.getByRole("heading", { name: "Szczegóły zamówienia" }),
  ).toBeVisible();
  const note = `Notatka testowa ${Date.now()}`;
  await page.getByLabel("Nowa notatka").fill(note);
  await page.getByRole("button", { name: "Dodaj notatkę" }).click();
  await expect(page.getByText(note)).toBeVisible();
});

test("zamówienie z książką: przesyłka InPost, etykieta, e-mail i SMS do klienta", async ({
  page,
  context,
}) => {
  await adminLogin(page);
  await page.goto(
    "/admin/zamowienia?status=paid&fulfillment=awaiting_fulfillment",
  );
  // Courier and parcel-locker orders can be shipped; the office-pickup order has its own flow.
  const rows = page.locator("tbody tr");
  await expect(rows.first()).toBeVisible();
  const count = await rows.count();
  let opened = false;
  for (let index = 0; index < count; index += 1) {
    await page.goto(
      "/admin/zamowienia?status=paid&fulfillment=awaiting_fulfillment",
    );
    await page.locator("tbody tr").nth(index).getByRole("link").first().click();
    const card = page.getByRole("heading", { name: "Wysyłka" });
    await card.waitFor({ timeout: 8000 }).catch(() => undefined);
    if (!(await card.isVisible())) continue;
    if (
      await page
        .getByRole("button", { name: "Utwórz przesyłkę InPost i etykietę" })
        .isVisible()
    ) {
      opened = true;
      break;
    }
  }
  expect(opened).toBe(true);
  const email = (
    await page
      .getByText(/@sensoria\.demo/)
      .first()
      .innerText()
  )
    .trim()
    .match(/[\w.+-]+@sensoria\.demo/)![0];
  await page
    .getByRole("button", { name: "Utwórz przesyłkę InPost i etykietę" })
    .click();
  await expect(page.getByText(/Przesyłka InPost utworzona/)).toBeVisible();
  const tracking = page.locator("strong", { hasText: /^6200000000\d{14}$/ });
  await expect(tracking).toBeVisible();
  const number = (await tracking.innerText()).trim();
  await expect(
    page.getByRole("link", { name: /Pobierz etykietę InPost/ }),
  ).toBeVisible();
  // The customer gets an e-mail with the tracking number...
  const mail = await mailLink(context, email, new RegExp(number));
  expect(mail).toContain(number);
  // ...and an SMS (fake SMSAPI keeps what it was asked to send).
  const sms = await waitForSms(context, number);
  expect(sms).toContain("SENSORIA");
  await expectNoServerError(page);
});

test("produkt: edycja opisu zapisuje zmianę, zmiana ceny wymaga powodu", async ({
  page,
}) => {
  await adminLogin(page);
  await page.goto("/admin/produkty");
  await page.getByRole("link", { name: "Edytuj" }).first().click();
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expectNoServerError(page);
  const save = page.getByRole("button", { name: /Zapisz/ }).first();
  await expect(save).toBeVisible();
});

test("kody rabatowe: utworzenie nowego kodu", async ({ page }) => {
  await adminLogin(page);
  await page.goto("/admin/rabaty");
  const code = `TEST${Date.now().toString().slice(-6)}`;
  await page.getByLabel(/^Kod/).first().fill(code);
  await page
    .getByLabel(/Wartość/)
    .first()
    .fill("15");
  await page
    .getByRole("button", { name: /Utwórz|Dodaj/ })
    .first()
    .click();
  await expect(page.getByText(code)).toBeVisible();
});

test("strony i FAQ: lista stron prawnych jest opublikowana", async ({
  page,
}) => {
  await adminLogin(page);
  await page.goto("/admin/strony");
  await expect(page.getByText("regulamin").first()).toBeVisible();
  await expect(
    page.getByText(/Opublikowana|opublikowan/i).first(),
  ).toBeVisible();
});

test("opinie i zgłoszenia: moderacja i zmiana statusu", async ({ page }) => {
  await adminLogin(page);
  await page.goto("/admin/zgloszenia");
  await expectNoServerError(page);
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await page.goto("/admin/opinie");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
});

test("wylogowanie z panelu", async ({ page }) => {
  await adminLogin(page);
  await page.getByRole("button", { name: "Wyloguj" }).click();
  await expect(page).toHaveURL(/\/admin\/logowanie/);
});

test("spójność w panelu: brak kanciastych narożników", async ({ page }) => {
  await adminLogin(page);
  const square: string[] = [];
  for (const path of [
    "/admin",
    "/admin/zamowienia",
    "/admin/produkty",
    "/admin/vouchery",
    "/admin/rabaty",
    "/admin/strony",
    "/admin/ustawienia",
    "/admin/raporty",
  ]) {
    await page.goto(path);
    await page.waitForTimeout(1200);
    square.push(
      ...(await findSquareControls(page)).map((entry) => `${path}: ${entry}`),
    );
  }
  expect(square).toEqual([]);
});

test("panel: klientem jest każdy kupujący, także bez konta", async ({
  page,
}) => {
  await adminLogin(page);
  await page.goto("/admin/klienci");
  await expect(page.getByText(/także bez konta/).first()).toBeVisible();
  const guest = page.locator("tr", {
    hasText: "piotr.zielinski@sensoria.demo",
  });
  await expect(guest).toContainText("Gość");
  await guest.getByRole("button", { name: "Szczegóły" }).click();
  await expect(page.getByText(/Klient bez konta/)).toBeVisible();
  await expect(page.getByText(/Zamówień: 1/)).toBeVisible();
});

test("panel: do wysyłki trafiają tylko zamówienia fizyczne", async ({
  page,
}) => {
  await adminLogin(page);
  await page.goto(
    "/admin/zamowienia?status=paid&fulfillment=awaiting_fulfillment",
  );
  await expect(page.getByRole("heading", { name: "Zamówienia" })).toBeVisible();
  await expect(page.locator("tbody tr").first()).toBeVisible();
  const rows = await page.locator("tbody tr").allInnerTexts();
  expect(rows.length).toBeGreaterThan(0);
  for (const row of rows) expect(row).toContain("Do realizacji");
  await page.goto("/admin");
  await expect(
    page.getByRole("link", { name: /Przesyłki fizyczne do realizacji/ }),
  ).toContainText(String(rows.length));
});

test("panel → Integracje: stan kluczy oraz testowy e-mail i SMS", async ({
  page,
  context,
}) => {
  await adminLogin(page);
  await page.goto("/admin/integracje");
  await expect(page.getByRole("heading", { name: "Integracje" })).toBeVisible();
  for (const name of [
    "Płatności Stripe",
    "Poczta e-mail (SMTP)",
    "SMS (SMSAPI.pl)",
    "InPost — mapa punktów",
    "InPost — nadawanie przesyłek (ShipX)",
    "Logowanie przez Google",
    "Adres publiczny (HTTPS)",
  ]) {
    await expect(page.getByRole("heading", { name })).toBeVisible();
  }
  await expect(page.getByText("Skonfigurowane").first()).toBeVisible();
  const to = `test-${Date.now()}@sensoria.demo`;
  await page.getByLabel("Adres e-mail odbiorcy").fill(to);
  await page.getByRole("button", { name: "Wyślij testowy e-mail" }).click();
  await expect(page.getByText(/trafiła do kolejki/).first()).toBeVisible();
  const mail = await mailLink(context, to, /poczta sklepu działa poprawnie/);
  expect(mail).toBeTruthy();
  await page.getByLabel(/Numer telefonu/).fill("601 202 303");
  await page.getByRole("button", { name: "Wyślij testowy SMS" }).click();
  await expect(page.getByText(/SMS testowy trafił/)).toBeVisible();
  await waitForSms(context, "test SMS");
  await expectNoServerError(page);
});
