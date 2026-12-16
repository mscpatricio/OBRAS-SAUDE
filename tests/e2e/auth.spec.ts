import { expect, test } from "@playwright/test";

test("protected pages send signed-out visitors to the login page", async ({ page }) => {
  await page.goto("/home");
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByRole("heading", { level: 1, name: "Entrar no Autuam" })).toBeVisible();
});

test("the API refuses patient data without a session", async ({ request }) => {
  const response = await request.get("/api/patients/qualquer-id");
  expect(response.status()).toBe(401);
});

test("the login page explains an inactivity sign-out", async ({ page }) => {
  await page.goto("/login?motivo=inatividade");
  await expect(page.getByText("30 minutos sem atividade")).toBeVisible();
});
