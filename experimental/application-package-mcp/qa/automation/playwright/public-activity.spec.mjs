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
    await expect(activity.getByText(/TRACKING SINCE|LAST 30 DAYS/)).toBeVisible();
    await expect(activity.getByText('successful MCP checks')).toBeVisible();
    await expect(activity).not.toContainText(/visits|cities/i);
    const box = await activity.boundingBox();
    expect(box.y + box.height).toBeLessThanOrEqual(viewport.height);
    expect(await page.locator('body').evaluate(el => el.scrollWidth)).toBeLessThanOrEqual(viewport.width);
    expect(errors).toEqual([]);
    expect(analytics).toEqual([]);
    await activity.screenshot({ path: testInfo.outputPath('homepage-checks.png') });
  });
}
