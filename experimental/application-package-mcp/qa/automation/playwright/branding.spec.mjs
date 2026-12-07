import { expect, test } from '@playwright/test';

test('original carp-to-dragon favicon is linked and served on site routes', async ({ page, request }) => {
  for (const route of ['/', '/docs']) {
    await page.goto(route);
    const icon = page.locator('link[rel="icon"]');
    await expect(icon).toHaveAttribute('type', 'image/svg+xml');
    await expect(icon).toHaveAttribute('href', /^\/favicon\.svg\?v=[a-f0-9]{12}$/);

    const response = await request.get(new URL(await icon.getAttribute('href'), page.url()).toString());
    expect(response.status()).toBe(200);
    expect(response.headers()['content-type']).toContain('image/svg+xml');
    const svg = await response.text();
    expect(svg).toContain('viewBox="0 0 32 32"');
    expect(svg).not.toContain('suitcase');
    await expect(page.getByRole('link', { name: /Job MCP by pmlecuong.*Home/ })).toBeVisible();
  }
});

for (const width of [390, 1440]) {
  test(`full-color wordmark and navigation fit at ${width}px`, async ({ page }, testInfo) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto('/');
    const nav = page.getByRole('navigation', { name: 'Main navigation' });
    const brand = nav.getByRole('link', { name: /Job MCP by pmlecuong.*Home/ });
    await expect(brand).toBeVisible();
    const size = await brand.evaluate(link => ({
      mark: link.querySelector('svg').getBoundingClientRect().width,
      wordmark: parseFloat(getComputedStyle(link).fontSize),
      credit: parseFloat(getComputedStyle(link.querySelector('em')).fontSize),
      fits: document.documentElement.scrollWidth <= window.innerWidth,
    }));
    expect(size.mark).toBeGreaterThanOrEqual(48);
    expect(size.wordmark).toBeGreaterThanOrEqual(23);
    expect(size.credit).toBeGreaterThanOrEqual(13);
    expect(size.fits).toBe(true);
    await nav.screenshot({ path: testInfo.outputPath(`wordmark-${width}.png`) });
  });
}
