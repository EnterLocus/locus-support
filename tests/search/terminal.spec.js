const { test, expect } = require('@playwright/test');

const studio = 'brew install --cask enterlocus/tap/locus-studio';
const setup = 'brew install --cask blender enterlocus/tap/locus-studio';
const server = '/usr/bin/python3 -IB "/Applications/Locus Studio.app/Contents/Resources/Agent/studio.py" mcp';
const config = JSON.stringify({ mcpServers: { 'locus-studio': {
  command: '/usr/bin/python3',
  args: ['-IB', '/Applications/Locus Studio.app/Contents/Resources/Agent/studio.py', 'mcp'],
} } }, null, 2);
const pages = [
  ['/', [studio]],
  ['/locus-studio/', [
    setup,
    'xcode-select --install',
    'git clone https://github.com/EnterLocus/locus-support.git',
    `codex mcp add locus-studio -- ${server}`,
    `claude mcp add --scope user locus-studio -- ${server}`,
    config,
  ]],
  ['/make-a-room/', [
    setup,
    'git clone https://github.com/EnterLocus/locus-support.git\ncd locus-support',
  ]],
];

for (const [path, commands] of pages) {
  test(`terminal copies the exact command on ${path}`, async ({ page, context }) => {
    await context.grantPermissions(['clipboard-read', 'clipboard-write']);
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(path);
    const buttons = page.locator('.terminal-copy');
    await expect(buttons).toHaveCount(commands.length);
    for (const [index, command] of commands.entries()) {
      await buttons.nth(index).focus();
      await page.keyboard.press('Enter');
      await expect(buttons.nth(index)).toHaveText('Copied');
      expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(command);
    }
    await expect(buttons.first()).toHaveText('Copy');
  });
}

test('terminal copy is localized and falls back to selecting the command', async ({ page }) => {
  await page.addInitScript(() => {
    navigator.clipboard.writeText = () => Promise.reject(new Error('blocked'));
  });
  await page.goto('/zh-Hans/locus-studio/');
  const button = page.locator('.terminal-copy').first();
  await expect(button).toHaveText('复制');
  await button.click();
  await expect(button).toHaveText('复制');
  expect(await page.evaluate(() => getSelection().toString())).toBe(setup);
});
