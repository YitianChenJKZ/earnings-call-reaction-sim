import { test, expect } from '@playwright/test';

test('sample run lights the network and opens two personas', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: /what will they actually ask/i })).toBeVisible();
  await expect(page.getByTestId('fixture-badge')).toBeVisible();
  await page.getByTestId('sample-btn').click();
  await page.getByTestId('network-canvas').waitFor({ timeout: 30_000 });
  await page.waitForTimeout(800);
  const rail = page.getByTestId('name-rail').locator('button');
  await rail.nth(0).click();
  await expect(page.getByRole('dialog')).toBeVisible();
  await page.getByRole('button', { name: 'Close' }).click();
  await rail.nth(1).click();
  await expect(page.getByRole('dialog')).toBeVisible();
  await page.getByTestId('share-btn').click();
  await expect(page.getByTestId('share-menu')).toBeVisible();
  await expect(page.getByTestId('share-linkedin')).toHaveAttribute('href', /linkedin\.com/);
  await expect(page.getByTestId('share-x')).toHaveAttribute('href', /twitter\.com\/intent\/tweet/);
  await page.getByTestId('home-btn').click();
  await expect(page.getByRole('heading', { name: /what will they actually ask/i })).toBeVisible();
  await expect(page).not.toHaveURL(/[?&]run=/);
});
