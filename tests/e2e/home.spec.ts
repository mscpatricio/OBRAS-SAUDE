import { expect, test } from "@playwright/test";

test("home page shows the product name in Portuguese", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveTitle("Autuam");
  await expect(page.getByRole("heading", { level: 1, name: "Autuam" })).toBeVisible();
  await expect(page.locator("html")).toHaveAttribute("lang", "pt-BR");
});
