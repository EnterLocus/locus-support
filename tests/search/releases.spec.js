const { test, expect } = require('@playwright/test');

// Exercise release links without smooth scrolling racing locator stability.
test.use({ reducedMotion: 'reduce' });
test.beforeEach(async ({ page }) => {
  // Navigation assertions do not depend on the external player responding.
  await page.route('https://www.youtube-nocookie.com/**', route => route.abort());
});

for (const width of [1440, 390, 320]) {
  test(`1.7.0 entry and release navigation at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    // Release navigation should not wait for the third-party video player.
    await page.goto('/#whats-new', { waitUntil: 'domcontentloaded' });
    const entry = page.locator('.whats-new-latest');
    await expect(entry).toContainText('New in Locus 1.7.0');
    await expect(page.locator('.hero .app-store-link')).toBeVisible();
    await expect(page.locator('.hero iframe')).toHaveCount(0);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
    await entry.scrollIntoViewIfNeeded();
    await page.screenshot({ path: `.scratch/release-home-${width}.png` });
    await entry.focus();
    await page.keyboard.press('Enter');
    await expect(page).toHaveURL(/\/whats-new\/1-7-0\/$/);
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Move faster, save your favorite Scenes, and drift above the clouds.');
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
    await page.screenshot({ path: `.scratch/release-article-${width}.png`, fullPage: true });
    await page.locator('.release-pagination a[href="../1-6-1/"]').click();
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Smoother frame rates across complex Rooms and Views.');
    await page.locator('.release-pagination a[href="../1-7-0/"]').click();
    await expect(page).toHaveURL(/\/whats-new\/1-7-0\/$/);
    await page.locator('.release-back').click();
    await expect(page.locator('.release-card').first()).toHaveAttribute('href', './1-7-0/');
    await page.screenshot({ path: `.scratch/release-archive-${width}.png` });
    await page.locator('.release-card').first().click();
    await expect(page).toHaveURL(/\/whats-new\/1-7-0\/$/);
  });
}

for (const locale of ['zh-Hans', 'zh-Hant', 'ja', 'ko', 'de', 'fr', 'es']) {
  test(`localized 1.7.0 entry stays in ${locale} on mobile`, async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(`/${locale}/`, { waitUntil: 'domcontentloaded' });
    const entry = page.locator('.whats-new-latest');
    await expect(entry).not.toContainText('Move faster');
    await entry.scrollIntoViewIfNeeded();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
    await page.screenshot({ path: `.scratch/release-home-${locale}.png` });
    await entry.click();
    await expect(page).toHaveURL(new RegExp(`/${locale}/whats-new/1-7-0/$`));
    await expect(page.getByRole('heading', { level: 1 })).not.toHaveText('Move faster, save your favorite Scenes, and drift above the clouds.');
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
    await page.screenshot({ path: `.scratch/release-article-${locale}.png`, fullPage: true });
    await page.locator('.release-pagination a').first().click();
    await expect(page).toHaveURL(new RegExp(`/${locale}/whats-new/1-6-1/$`));
  });
}

for (const [locale, width, height] of [['zh-Hans', 1440, 900], ['en', 390, 844]]) {
  test(`release archive covers render and titles use the available space in ${locale}`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.goto(`${locale === 'en' ? '' : '/' + locale}/whats-new/`);
    const cards = page.locator('.release-card');
    await expect(cards).toHaveCount(21);
    for (const card of await cards.all()) {
      const image = card.locator('img');
      await expect(image).toHaveCount(1);
      await image.scrollIntoViewIfNeeded();
      await expect.poll(() => image.evaluate(img => img.complete && img.naturalWidth > 0)).toBeTruthy();
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
    if (width === 1440) {
      const heading = cards.first().locator('strong');
      const metrics = await heading.evaluate(el => ({ height: el.getBoundingClientRect().height, line: parseFloat(getComputedStyle(el).lineHeight) }));
      expect(metrics.height).toBeLessThanOrEqual(metrics.line * 1.5);
    }
    await page.evaluate(() => scrollTo(0, 0));
    await page.screenshot({ path: `.scratch/release-archive-covers-${locale}.png`, fullPage: true });
  });
}
