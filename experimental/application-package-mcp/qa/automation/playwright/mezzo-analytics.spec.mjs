import { test, expect } from '@playwright/test';

test('Mezzo separates checks, page traffic and request origin', async ({ page }, testInfo) => {
  test.skip(!process.env.MEZZO_TEST_URL, 'Set MEZZO_TEST_URL to a seeded local dashboard');
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto(process.env.MEZZO_TEST_URL);
  const summary = page.waitForResponse(response => {
    const url = new URL(response.url());
    return url.pathname.endsWith('/api/summary') &&
      Number(url.searchParams.get('to')) - Number(url.searchParams.get('from')) === 30 * 86400;
  }, { timeout: 8000 });
  await page.getByLabel('Date range').selectOption({ label: 'Last 30 days' });
  const data = await (await summary).json();
  expect(data.range.to - data.range.from).toBe(30 * 86400);
  await expect(page.getByRole('meter', { name: /ATS resume match/ })).toHaveAttribute('value', '50');
  await expect(page.getByText('75.0%', { exact: true })).toBeVisible();
  await expect(page.getByText(/Cover-letter checks: 1/)).toBeVisible();
  expect(data.mcp.checks.successfulChecks).toBe(6);
  expect(data.website.pageViews).toBe(2);
  expect(data.requestOrigin.requests).toBe(18);
  await expect(page.getByRole('region', { name: 'Job MCP tool usage' })).toContainText('Successful MCP checks');
  await expect(page.getByRole('region', { name: 'Website traffic' })).toContainText('Page views');
  const origin = page.getByRole('region', { name: 'MCP request origin' });
  await page.getByRole('navigation', { name: 'Job MCP report sections' }).getByRole('link', { name: 'Request origin' }).click();
  const city = origin.getByRole('group', { name: 'MCP requests by city' });
  await expect(city.getByRole('list', { name: 'City ranking' })).toContainText('Columbus, US');
  await city.getByText('Open city data table').click();
  await expect(city.getByRole('table', { name: 'City data' })).toBeVisible();
  await origin.getByText('Open country data table').click();
  await expect(origin.getByRole('cell', { name: 'US', exact: true }).first()).toBeVisible();
  await expect(origin).not.toContainText('GermanyWebsiteOnly');
  expect(errors).toEqual([]);
  await page.screenshot({ path: testInfo.outputPath('mezzo-usage.png'), fullPage: true });
});
