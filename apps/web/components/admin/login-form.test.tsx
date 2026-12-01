import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { AdminLoginForm } from "@/components/admin/login-form";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });

afterEach(() => vi.unstubAllGlobals());

test("asks for the second factor and sends it with the challenge", async () => {
  const fetchMock = vi
    .fn()
    .mockResolvedValueOnce(json({ mfa_required: true, challenge: "abc" }))
    .mockResolvedValueOnce(
      json(
        {
          error: {
            code: "ADMIN_CODE_INVALID",
            message: "Nieprawidłowy kod weryfikacyjny.",
          },
        },
        401,
      ),
    );
  vi.stubGlobal("fetch", fetchMock);
  render(<AdminLoginForm />);
  fireEvent.change(screen.getByLabelText(/Adres e-mail/), {
    target: { value: "a@example.com" },
  });
  fireEvent.change(screen.getByLabelText(/Hasło/), {
    target: { value: "sekretne-haslo" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Zaloguj się" }));

  const code = await screen.findByLabelText(/Kod weryfikacyjny/);
  fireEvent.change(code, { target: { value: "123456" } });
  fireEvent.click(screen.getByRole("button", { name: "Potwierdź kod" }));

  await screen.findByText("Nieprawidłowy kod weryfikacyjny.");
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
  const [url, init] = fetchMock.mock.calls[1] ?? [];
  expect(String(url)).toContain("/admin/auth/login/mfa");
  expect(JSON.parse(String(init.body))).toEqual({
    challenge: "abc",
    code: "123456",
  });
});
