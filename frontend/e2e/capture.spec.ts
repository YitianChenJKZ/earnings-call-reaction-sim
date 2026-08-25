import { test } from '@playwright/test';
import path from 'node:path';
import fs from 'node:fs';

const out = path.join('..', 'docs', 'screenshots');

test('capture desktop and mobile', async ({ page }) => {
  fs.mkdirSync(out, { recursive: true });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  await page.screenshot({ path: path.join(out, '01-landing-desktop.png') });
  await page.getByTestId('sample-btn').click();
  await page.getByTestId('network-canvas').waitFor({ timeout: 30_000 });
  await page.waitForTimeout(1200);
  await page.screenshot({ path: path.join(out, '02-running-desktop.png') });
  const rail = page.getByTestId('name-rail').locator('button');
  await rail.nth(0).click();
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(out, '03-card-desktop.png') });
  await page.getByRole('button', { name: 'Close' }).click();
  await rail.nth(1).click();
  await page.waitForTimeout(300);
  await page.getByTestId('share-btn').click();
  await page.getByTestId('share-menu').waitFor();
  await page.screenshot({ path: path.join(out, '04-share-desktop.png') });
  const download = page.waitForEvent('download');
  await page.getByTestId('share-download').click();
  const file = await download;
  await file.saveAs(path.join(out, '08-share-card.png'));

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/');
  await page.screenshot({ path: path.join(out, '05-landing-mobile.png') });
  await page.getByTestId('sample-btn').click();
  await page.getByTestId('network-canvas').waitFor({ timeout: 30_000 });
  await page.waitForTimeout(1000);
  await page.screenshot({ path: path.join(out, '06-running-mobile.png') });
  await page.getByTestId('name-rail').locator('button').first().click();
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(out, '07-card-mobile.png') });
});
