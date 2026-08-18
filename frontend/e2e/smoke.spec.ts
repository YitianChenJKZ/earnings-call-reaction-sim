import { test, expect } from "@playwright/test";
import path from "path";
import fs from "fs";

const DOCS = path.join(__dirname, "..", "..", "docs");

test.beforeAll(() => {
  fs.mkdirSync(DOCS, { recursive: true });
});

test("invite + sample remarks + run streams results", async ({ page }) => {
  await page.goto("/access?code=DEMO-2026");
  await page.waitForURL("**/");
  await expect(page.getByRole("heading", { name: /Rehearse your earnings call/i })).toBeVisible();
  await page.getByRole("button", { name: /use sample remarks/i }).click();
  await expect(page.locator("textarea")).not.toHaveValue("");
  await page.screenshot({ path: path.join(DOCS, "landing.png"), fullPage: true });
  await page.getByRole("button", { name: /run simulation/i }).click();
  await page.waitForURL(/\/run\//, { timeout: 30_000 });
  await expect(page.getByRole("heading", { name: /Predicted Q&A/i })).toBeVisible();
  await expect(page.getByText(/completed|partial/i).first()).toBeVisible({ timeout: 60_000 });
  await expect(page.getByRole("heading", { name: /Sarah Chen/i }).first()).toBeVisible();
  await expect(page.getByText(/8 \/ 8/)).toBeVisible({ timeout: 10_000 });
  await page.screenshot({ path: path.join(DOCS, "run.png"), fullPage: true });
});

test("eval report is public and scored", async ({ page }) => {
  await page.goto("/eval/ACME/2026-07-29");
  await expect(page.getByRole("heading", { name: /ACME/ })).toBeVisible({ timeout: 60_000 });
  await expect(page.getByText(/Coverage/i).first()).toBeVisible();
  await expect(page.getByText(/Actually asked/i)).toBeVisible();
  await page.screenshot({ path: path.join(DOCS, "eval.png"), fullPage: true });
});

test("quota screen is a designed refusal, not a 500", async ({ page }) => {
  await page.goto("/quota?code=daily_cap&msg=This%20invite%20is%20limited%20to%205%20runs/day.");
  await expect(page.getByRole("heading", { name: /Daily cap reached/i })).toBeVisible();
  await expect(page.getByText(/Not a 500/i)).toBeVisible();
  await page.screenshot({ path: path.join(DOCS, "quota.png"), fullPage: true });
});

test("access page without code", async ({ page }) => {
  await page.goto("/access");
  await expect(page.getByRole("heading", { name: "Access" })).toBeVisible();
  await page.screenshot({ path: path.join(DOCS, "access.png"), fullPage: true });
});
