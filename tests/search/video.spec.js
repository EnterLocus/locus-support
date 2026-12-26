const { test, expect } = require('@playwright/test');

const releases = [
  ['/whats-new/2-0-1/', 'o-LwGYoLQ0M'],
  ['/whats-new/2-0-0/', 'L8g8J1L1qoc'],
  ['/whats-new/1-7-0/', 'hVtAMKOGhj0'],
  ['/whats-new/1-4-0/', 'ZSZR2hGGOCk'],
  ['/whats-new/1-3-0/', 'bahHCqyB9M4'],
  ['/whats-new/1-2/', 'nO2B7MP0uzI'],
  ['/whats-new/1-1-5/', 'RPbFXq5-KVE'],
  ['/whats-new/1-1-3/', 'XfSBNZlIKw4'],
  ['/whats-new/1-1/', '77sy7ONjdCU'],
  ['/whats-new/1-0/', 'zg7WsyTJT4Q'],
];

test('homepage offers an explicit film action without starting an embedded player', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/');
  const link = page.getByRole('link', { name: 'Play Locus promotional video', exact: true });
  await expect(link).toHaveAttribute('href', 'https://www.youtube.com/watch?v=L8g8J1L1qoc');
  await expect(page.locator('iframe')).toHaveCount(0);
  await expect(page.locator('video')).toHaveCount(0);
});

test('mobile release films autoplay muted when scrolled into view and fit the viewport', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route('https://www.youtube-nocookie.com/**', route => route.abort());
  for (const [url, id] of releases) {
    await page.goto(url);
    const video = page.locator('.youtube-video').first();
    await video.scrollIntoViewIfNeeded();
    await expect(video.locator('iframe')).toHaveAttribute('src', `https://www.youtube-nocookie.com/embed/${id}?autoplay=1&mute=1&playsinline=1&rel=0&loop=1&playlist=${id}`);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
    const size = await video.boundingBox();
    expect(size.width).toBeGreaterThanOrEqual(200);
    expect(size.height).toBeGreaterThanOrEqual(200);
  }
});

test('without visibility observation, release-film keyboard activation still loads a muted player', async ({ page }) => {
  await page.addInitScript(() => { delete window.IntersectionObserver; });
  await page.route('https://www.youtube-nocookie.com/**', route => route.abort());
  await page.goto('/whats-new/1-4-0/');
  await expect(page.locator('.youtube-video iframe')).toHaveCount(0);
  const play = page.locator('a[data-youtube-id="ZSZR2hGGOCk"]');
  await play.focus();
  await page.keyboard.press('Enter');
  await expect(page.locator('.youtube-video iframe')).toHaveAttribute('src', /autoplay=1&mute=1/);
});

test('without JavaScript, posters remain direct YouTube links', async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false });
  const page = await context.newPage();
  await page.goto('http://127.0.0.1:4186/');
  await expect(page.getByRole('link', { name: 'Play Locus promotional video', exact: true })).toHaveAttribute('href', 'https://www.youtube.com/watch?v=L8g8J1L1qoc');
  await expect(page.locator('iframe')).toHaveCount(0);
  await context.close();
});

test('homepage download and film actions stay inside small phone viewports', async ({ page }) => {
  for (const width of [320, 360, 375, 390]) {
    await page.setViewportSize({ width, height: 800 });
    await page.goto('/');
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `no sideways scroll at ${width}px`).toBeTruthy();
    for (const selector of ['.hero .app-store-link', '.hero .film-link']) {
      const action = page.locator(selector);
      await expect(action).toBeInViewport();
      const bounds = await action.boundingBox();
      expect(bounds.x).toBeGreaterThanOrEqual(0);
      expect(bounds.x + bounds.width).toBeLessThanOrEqual(width);
    }
  }
});

test('tutorial chapters seek inline and switching lessons stops the first player', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route('https://www.youtube-nocookie.com/**', route => route.abort());
  await page.goto('/tutorials/');
  const player = page.locator('.tutorial-film iframe');
  await expect(player).toHaveCount(0);
  await page.getByRole('link', { name: '4:16 Black hole' }).click();
  await expect(player).toHaveAttribute('src', /embed\/F6fckjdFfDk\?.*start=256$/);
  await page.getByRole('link', { name: '4:16 Studio feedback' }).press('Enter');
  await expect(player).toHaveCount(1);
  await expect(player).toHaveAttribute('src', /embed\/u317KemY1OE\?.*start=256$/);
  await page.locator('#sky-video .youtube-video-cover').click();
  await expect(player).toHaveAttribute('src', /embed\/F6fckjdFfDk\?.*start=0$/);
  await page.getByRole('link', { name: '0:22 Play on TV' }).click();
  await expect(player).toHaveCount(1);
  await expect(player).toHaveAttribute('src', /embed\/g5ntrONc-A4\?.*start=22$/);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
});

test('locus-studio page opens inline player from poster and chapters', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.route('https://www.youtube-nocookie.com/**', route => route.abort());
  await page.route('https://api.github.com/**', route => route.abort());
  await page.goto('/locus-studio/');
  const player = page.locator('#morning-drift-video iframe');
  await expect(player).toHaveCount(0);
  await expect(page.locator('#morning-drift-video .youtube-video-play')).toBeInViewport();
  await page.getByRole('link', { name: '4:16 Studio feedback' }).click();
  await expect(player).toHaveCount(1);
  await expect(player).toHaveAttribute('src', /embed\/u317KemY1OE\?.*start=256$/);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
});

test('guide posters and chapter links work without JavaScript', async ({ browser, baseURL }) => {
  const context = await browser.newContext({ javaScriptEnabled: false, baseURL });
  const page = await context.newPage();
  for (const [path, id, seconds] of [['/make-a-room/', 'u317KemY1OE', 48], ['/locus-studio/', 'u317KemY1OE', 48], ['/tune-your-place/', 'F6fckjdFfDk', 98]]) {
    await page.goto(path);
    const url = 'https://www.youtube.com/watch?v=' + id;
    await expect(page.locator('.youtube-video-cover')).toHaveAttribute('href', url);
    await expect(page.locator('.film-chapters a').first()).toHaveAttribute('href', url + '&t=' + seconds + 's');
  }
  await context.close();
});
