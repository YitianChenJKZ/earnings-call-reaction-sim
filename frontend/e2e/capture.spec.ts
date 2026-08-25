import { test } from '@playwright/test';
import path from 'node:path';
import fs from 'node:fs';

const out = path.join('..', 'docs', 'screenshots');

interface TerrainHook {
  firstMarkerScreen?: () => [number, number] | null;
}

async function clickFirstMarkerOrRail(page: import('@playwright/test').Page) {
  const xy = await page.evaluate(() => {
    const hook = (window as unknown as { __terrain?: TerrainHook }).__terrain;
    return hook?.firstMarkerScreen?.() ?? null;
  });
  if (xy) {
    await page.mouse.click(xy[0], xy[1]);
  } else {
    await page.getByTestId('name-rail').locator('button').first().click();
  }
}

test('capture desktop and mobile', async ({ page }) => {
  fs.mkdirSync(out, { recursive: true });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  await page.screenshot({ path: path.join(out, '01-landing-desktop.png') });
  await page.getByTestId('sample-btn').click();
  await page.getByTestId('terrain-stage').waitFor({ timeout: 30_000 });
  // wait for the lazy 3-D chunk so the shot shows deformation, not the loader
  await page.locator('[data-testid="terrain-canvas"]').waitFor({ timeout: 30_000 });
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(out, '02-terrain-deforming.png') });
  await page.waitForTimeout(2600);
  await page.screenshot({ path: path.join(out, '03-terrain-desktop.png') });
  await clickFirstMarkerOrRail(page);
  await page.getByRole('dialog').waitFor();
  await page.waitForTimeout(300);
  await page.screenshot({ path: path.join(out, '04-card-from-marker.png') });
  await page.getByRole('button', { name: 'Close' }).click();
  await page.getByTestId('view-toggle').click();
  await page.waitForTimeout(300);
  await page.screenshot({ path: path.join(out, '05-terrain-2d.png') });
  // back to 3-D so the terrain snapshot is available for the share card
  await page.getByTestId('view-toggle').click();
  await page.waitForTimeout(400);
  await page.getByTestId('share-btn').click();
  await page.getByTestId('share-menu').waitFor();
  await page.screenshot({ path: path.join(out, '06-share-desktop.png') });
  const download = page.waitForEvent('download');
  const terrainItem = page.getByTestId('share-download-terrain');
  if (await terrainItem.count()) {
    await terrainItem.click();
  } else {
    await page.getByTestId('share-download').click();
  }
  const file = await download;
  await file.saveAs(path.join(out, '08-share-card.png'));

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/');
  await page.getByTestId('sample-btn').click();
  await page.getByTestId('terrain-stage').waitFor({ timeout: 30_000 });
  await page.waitForTimeout(2600);
  await page.screenshot({ path: path.join(out, '07-terrain-mobile.png') });
  await clickFirstMarkerOrRail(page);
  await page.getByRole('dialog').waitFor();
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(out, '09-card-mobile.png') });
});
