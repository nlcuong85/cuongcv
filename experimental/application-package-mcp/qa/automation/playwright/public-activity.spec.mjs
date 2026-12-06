import { test, expect } from '@playwright/test';

for (const viewport of [{ width: 390, height: 844 }, { width: 1366, height: 768 }]) {
  test(`homepage shows verified checks without a public analytics endpoint at ${viewport.width}px`, async ({ page }, testInfo) => {
    const errors = [];
    const analytics = [];
    page.on('pageerror', error => errors.push(error.message));
    page.on('request', request => {
      if (/\/api\/(?:public-usage|analytics)|usage\.json/.test(request.url())) analytics.push(request.url());
    });
    await page.setViewportSize(viewport);
    await page.goto('/');
    const activity = page.getByTestId('public-activity');
    await expect(activity).toContainText(/successful MCP checks|Numbers are temporarily unavailable/i);
    await expect(activity).not.toContainText(/unique users|visitor hashes|requests by city/i);
    const box = await page.getByRole('link', { name: 'Start setup', exact: true }).boundingBox();
    expect(box.y + box.height).toBeLessThanOrEqual(viewport.height);
    expect(await page.locator('body').evaluate(el => el.scrollWidth)).toBeLessThanOrEqual(viewport.width);
    expect(errors).toEqual([]);
    expect(analytics).toEqual([]);
    await activity.screenshot({ path: testInfo.outputPath('homepage-checks.png') });
  });
}
