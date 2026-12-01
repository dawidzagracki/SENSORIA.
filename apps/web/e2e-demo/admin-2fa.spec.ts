import { createHmac } from "node:crypto";
import { expect, test, type Page } from "@playwright/test";
import { acceptEssentialCookies, expectNoServerError, STAFF } from "./helpers";

test.beforeEach(async ({ context, baseURL }) => {
  await acceptEssentialCookies(context, baseURL!);
});

/** RFC 6238 (SHA-1, 6 digits, 30 s), the same as authenticator apps. */
function totp(secret: string, step: number): string {
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  const bits = [...secret.replace(/[\s=]/g, "")]
    .map((char) => alphabet.indexOf(char).toString(2).padStart(5, "0"))
    .join("");
  const key = Buffer.from(
    (bits.match(/.{8}/g) ?? []).map((byte) => parseInt(byte, 2)),
  );
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(step));
  const digest = createHmac("sha1", key).update(counter).digest();
  const offset = digest[digest.length - 1]! & 0x0f;
  const value = (digest.readUInt32BE(offset) & 0x7fffffff) % 1_000_000;
  return String(value).padStart(6, "0");
}

const currentStep = () => Math.floor(Date.now() / 30_000);

async function passwordStep(page: Page) {
  await page.goto("/admin/logowanie");
  await page.getByLabel("Adres e-mail").fill(STAFF.email);
  await page.getByLabel("Hasło").fill(STAFF.password);
  await page.getByRole("button", { name: "Zaloguj się" }).click();
}

test("logowanie dwuskładnikowe: włączenie, kod przy logowaniu, kod zapasowy, wyłączenie", async ({
  page,
}) => {
  await passwordStep(page);
  await page.waitForURL(/\/admin$/);
  await page.goto("/admin/bezpieczenstwo");
  await page.getByRole("button", { name: "Skonfiguruj" }).click();
  await expect(page.getByRole("img", { name: /Kod QR/ })).toBeVisible();
  expect(
    await page
      .getByRole("img", { name: /Kod QR/ })
      .evaluate((node) => (node as HTMLImageElement).naturalWidth),
  ).toBeGreaterThan(0);
  const secret = await page.getByTestId("totp-secret").innerText();
  const enrolStep = currentStep();
  await page.getByLabel("Kod z aplikacji").fill(totp(secret, enrolStep));
  await page.getByRole("button", { name: "Włącz", exact: true }).click();
  const list = page.getByRole("list", { name: "Kody zapasowe" });
  await expect(list).toBeVisible();
  const codes = await list.getByRole("listitem").allInnerTexts();
  expect(codes.length).toBeGreaterThanOrEqual(8);
  await page.getByRole("button", { name: "Zapisałam kody" }).click();
  await page.getByRole("button", { name: "Wyloguj" }).first().click();
  await page.waitForURL(/\/admin\/logowanie/);

  // A wrong code is refused; a recovery code works once.
  await passwordStep(page);
  await page.getByLabel("Kod weryfikacyjny").fill("000000");
  await page.getByRole("button", { name: "Potwierdź kod" }).click();
  await expect(page.getByText(/Nieprawidłowy kod/)).toBeVisible();
  await page.getByLabel("Kod weryfikacyjny").fill(codes[0]!);
  await page.getByRole("button", { name: "Potwierdź kod" }).click();
  await page.waitForURL(/\/admin$/);

  // Disabling needs the password and a fresh code, so the demo account stays reusable.
  await page.goto("/admin/bezpieczenstwo");
  await page.getByLabel("Hasło").fill(STAFF.password);
  await page.getByLabel("Kod z aplikacji").fill(codes[1]!);
  await page
    .getByRole("button", { name: "Wyłącz logowanie dwuskładnikowe" })
    .click();
  await expect(page.getByRole("button", { name: "Skonfiguruj" })).toBeVisible();
  await expectNoServerError(page);
});
