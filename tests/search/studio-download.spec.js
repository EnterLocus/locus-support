const { test, expect } = require('@playwright/test');

const LATEST_TAG = 'locus-studio-v1.5.0-b40';
const LATEST_DMG = 'LocusStudio-1.5.0-b40.dmg';
const LATEST_URL = `https://github.com/EnterLocus/locus-support/releases/download/${LATEST_TAG}/${LATEST_DMG}`;
const FALLBACK_URL = 'https://github.com/EnterLocus/locus-support/releases/download/locus-studio-v1.4.5-b30/LocusStudio-1.4.5-b30.dmg';

test('updates Locus Studio download links and localized version labels from latest GitHub release', async ({ page }) => {
  await page.route('https://api.github.com/repos/EnterLocus/locus-support/releases/latest', route =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        tag_name: LATEST_TAG,
        draft: false,
        prerelease: false,
        assets: [
          { name: `${LATEST_DMG}.sig`, browser_download_url: `${LATEST_URL}.sig` },
          { name: LATEST_DMG, browser_download_url: LATEST_URL },
        ],
      }),
    })
  );

  await page.goto('/zh-Hans/locus-studio/', { waitUntil: 'domcontentloaded' });
  await expect(page.locator('[data-studio-download]')).toHaveAttribute('href', LATEST_URL);
  await expect(page.locator('[data-studio-version]')).toContainText('1.5.0');

  await page.goto('/', { waitUntil: 'domcontentloaded' });
  await expect(page.locator('[data-studio-download]')).toHaveAttribute('href', LATEST_URL);
});

test('falls back to newer Studio release in releases list when latest release is not Studio', async ({ page }) => {
  await page.route('https://api.github.com/repos/EnterLocus/locus-support/releases/latest', route =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ tag_name: 'site-downloads-2026-12-30', draft: false, prerelease: false, assets: [] }),
    })
  );
  await page.route('https://api.github.com/repos/EnterLocus/locus-support/releases?per_page=10', route =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        { tag_name: 'site-downloads-2026-12-30', draft: false, prerelease: false, assets: [] },
        {
          tag_name: LATEST_TAG,
          draft: false,
          prerelease: false,
          assets: [{ name: LATEST_DMG, browser_download_url: LATEST_URL }],
        },
      ]),
    })
  );

  await page.goto('/locus-studio/', { waitUntil: 'domcontentloaded' });
  await expect(page.locator('[data-studio-download]')).toHaveAttribute('href', LATEST_URL);
  await expect(page.locator('[data-studio-version]')).toContainText('Version 1.5.0');
});

test('keeps static 1.4.5 fallback link without errors when GitHub API is unreachable', async ({ page }) => {
  const errors = [];
  page.on('pageerror', err => errors.push(err.message));
  await page.route('https://api.github.com/**', route => route.abort());

  await page.goto('/locus-studio/', { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(200);
  await expect(page.locator('[data-studio-download]')).toHaveAttribute('href', FALLBACK_URL);
  await expect(page.locator('[data-studio-version]')).toContainText('Version 1.4.5');
  expect(errors).toEqual([]);
});
