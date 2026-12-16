import { expect, test } from "@playwright/test";

test("an invalid invitation link explains what happened", async ({ page }) => {
  await page.goto("/invite/token-que-nao-existe-1234567890");
  await expect(page.getByRole("heading", { level: 1, name: "Convite para o Autuam" })).toBeVisible();
  await expect(page.getByRole("alert").filter({ hasText: "não é válido" })).toBeVisible();
});

test("the consent page requires signing in", async ({ page }) => {
  await page.goto("/consent");
  await expect(page).toHaveURL(/\/login$/);
});
