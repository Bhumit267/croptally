import { expect, test } from "@playwright/test";

test("explore reported market prices and calculate net proceeds", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Make your next sale count." })).toBeVisible();
  await page.getByRole("button", { name: "Onion", exact: true }).click();
  await expect(page.getByRole("button", { name: "Onion", exact: true })).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("link", { name: "Compare markets" }).last().click();
  await expect(page.getByRole("heading", { name: "Selling scenario" })).toBeVisible({ timeout: 20_000 });
  await page.getByLabel("Historical demo").check();
  await expect(page.getByText("Demo · 15 Oct 2025", { exact: true })).toBeVisible();
  const destination = page.getByLabel("Destination market");
  await expect(destination.locator("option").nth(1)).toBeAttached({ timeout: 20_000 });
  await destination.selectOption({ index: 1 });
  await page.getByRole("button", { name: "Add market" }).click();
  await page.getByLabel("Transport", { exact: true }).first().fill("40");
  await page.getByLabel("Transport", { exact: true }).last().fill("80");
  await page.getByRole("button", { name: "Calculate net proceeds" }).click();
  await expect(page.getByRole("heading", { name: "Selling comparison" })).toBeVisible();
  await expect(page.getByRole("columnheader", { name: "Difference vs origin" })).toBeVisible();
  await expect(page.getByRole("row").filter({ hasText: "Historical archive" })).toHaveCount(2);
});

test("historical forecasts show measured uncertainty and current stale forecasts are withheld", async ({ page }) => {
  await page.goto("/forecasts");
  await expect(page.getByRole("heading", { name: "Sell now or wait" })).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText("holdout prices fell within intervals", { exact: false })).toBeVisible();
  await page.getByLabel("Historical demo").uncheck();
  await expect(page.getByText("The last price report is too old", { exact: false })).toBeVisible({ timeout: 25_000 });
});

test("admin data is gated by authentication", async ({ request }) => {
  const result = await request.get("/api/v1/admin/health");
  expect(result.status()).toBe(401);
});
