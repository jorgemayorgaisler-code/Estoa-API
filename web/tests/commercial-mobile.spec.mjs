import { expect, test } from "@playwright/test";

test("register, verify, select a station, trial, expire and opt into checkout", async ({ page }) => {
  const email = "mobile@example.test";
  const password = "test-only-password";
  const code = "a".repeat(43);
  const requests = [];
  let registered = false;
  let verified = false;
  let loggedIn = false;
  let status = { plan: "free", station_id: null, trial_active: false };
  const checkout = "https://www.mercadopago.cl/fixture-checkout";

  await page.route(checkout, route => route.fulfill({ body: "Checkout simulado" }));
  await page.route("https://account-preview.example.test/**", async route => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    if (request.method() === "OPTIONS") return route.fulfill({ status: 204, headers: {
      "Access-Control-Allow-Origin": "*",
      "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
      "Access-Control-Allow-Headers": "authorization,content-type",
    } });
    requests.push(path);
    const respond = (json, status = 200) => route.fulfill({ json, status, headers: { "Access-Control-Allow-Origin": "*" } });
    const body = request.postDataJSON();
    switch (path) {
      case "/accounts/register":
        expect(body).toEqual({ email, password });
        registered = true;
        return respond({});
      case "/accounts/verification/request":
        expect(registered).toBe(true);
        expect(body).toEqual({ email });
        return respond({});
      case "/accounts/verification/confirm":
        expect(body).toEqual({ token: code });
        verified = true;
        return respond({});
      case "/accounts/login":
        expect(verified).toBe(true);
        expect(body).toEqual({ email, password });
        loggedIn = true;
        return respond({ access_token: "fixture-session" });
      default:
        expect(loggedIn).toBe(true);
        expect(request.headers().authorization).toBe("Bearer fixture-session");
    }
    switch (path) {
      case "/private/stations":
        return respond([{ station_id: "CUR001", station_name: "Estación de prueba" }]);
      case "/accounts/me":
        return respond(status);
      case "/accounts/me/free-station":
        expect(body).toEqual({ station_id: "CUR001" });
        status.station_id = body.station_id;
        return respond({});
      case "/accounts/me/trial":
        expect(body).toBeNull();
        status = { ...status, plan: "premium", trial_active: true, activated_at: new Date().toISOString(),
          expires_at: new Date(Date.now() + 30 * 86400000).toISOString() };
        return respond(status);
      case "/accounts/me/checkout":
        expect(status.plan).toBe("free");
        expect(body).toEqual({ consent: true });
        return respond({ checkout_url: checkout });
      case "/accounts/logout":
        loggedIn = false;
        return respond({});
      default:
        return respond({}, 404);
    }
  });

  await page.clock.install();
  await page.goto("/");
  await page.getByRole("button", { name: "Crear cuenta" }).click();
  await page.getByLabel("Correo electrónico").fill(email);
  await page.getByLabel("Contraseña", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Registrarme" }).click();
  await expect(page.getByText("Cuenta solicitada.", { exact: false })).toBeVisible();
  await page.getByLabel("Correo", { exact: true }).fill(email);
  await page.getByRole("button", { name: "Solicitar código" }).click();
  await expect(page.getByText("Si corresponde, recibirás un código por correo.")).toBeVisible();
  await page.getByLabel("Código recibido").fill(code);
  await page.getByRole("button", { name: "Confirmar", exact: true }).click();
  await expect(page.getByText("Operación completada. Puedes iniciar sesión.")).toBeVisible();
  await page.getByRole("button", { name: "Ya tengo cuenta" }).click();
  const login = async () => {
    await page.getByLabel("Correo electrónico").fill(email);
    await page.getByLabel("Contraseña", { exact: true }).fill(password);
    await page.getByRole("button", { name: "Ingresar" }).click();
  };
  await login();
  await page.getByLabel("Estación gratuita").selectOption("CUR001");
  await page.getByRole("button", { name: "Confirmar estación permanente" }).click();
  await expect(page.getByText("Estación gratuita permanente: Estación de prueba")).toBeVisible();
  const buy = page.getByRole("button", { name: "Contratar Premium" });
  await expect(buy).toHaveCount(0);
  await page.getByRole("button", { name: "Activar mes gratuito" }).click();
  await expect(page.getByText("Plan vigente: Premium")).toBeVisible();
  await expect(buy).toHaveCount(0);
  const viewport = await page.evaluate(() => ({ width: document.documentElement.scrollWidth, screen: innerWidth }));
  expect(viewport.width).toBeLessThanOrEqual(viewport.screen);

  status = { ...status, plan: "free", trial_active: false, expires_at: new Date(Date.now() - 1000).toISOString() };
  await page.clock.fastForward(60000);
  await expect(page.getByText("Plan vigente: Free")).toBeVisible();
  await expect(buy).toBeDisabled();
  expect(requests).not.toContain("/accounts/me/checkout");
  await page.getByRole("button", { name: "Cerrar sesión" }).click();
  await expect(page.getByRole("button", { name: "Ingresar" })).toBeVisible();
  await login();
  await expect(page.getByText("Estación gratuita permanente: Estación de prueba")).toBeVisible();
  await page.getByRole("checkbox", { name: /990 CLP/ }).check();
  await buy.click();
  await expect(page).toHaveURL(checkout);
  expect(requests.filter(path => path === "/accounts/me/checkout")).toHaveLength(1);
});
