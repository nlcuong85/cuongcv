import { test, expect } from '@playwright/test';
import { readFile } from 'node:fs/promises';

const summary = {
  updatedAt: '2026-12-04T10:00:00Z',
  range: { from: 1796378400, to: 1796382000 },
  sites: [],
  website: { visitorHashes: 0, pageViews: 0, routes: [] },
  requestOrigin: { requests: 10, countries: [], cities: [], clients: [] },
  mcp: {
    healthy: true, calls: 10, sessionsStarted: 1, failures: 0, averageResponseMs: 20,
    checks: { coverageStartedAt: '2026-10-01T00:00:00Z', successfulChecks: 4, attempts: 4, coverLetterChecks: 0, tools: [] },
    tools: [
      { tool: 'check_ats_resume_fit', calls: 2, errors: 0 },
      { tool: 'check_writing_human_fit', calls: 1, errors: 0 },
      { tool: 'suggest_writing_revision', calls: 1, errors: 0 },
      { tool: 'get_complete_bootstrap', calls: 2, errors: 0 }
    ],
    protocol: [{ tool: 'tools/list', calls: 4, errors: 0 }]
  },
  analytics: { timezone: 'Europe/Berlin', period: 'day', series: [], weekdayHours: [] },
  cityUsage: {
    coverageStartedAt: '2026-10-01T00:00:00Z',
    operations: [
      { city: 'Heilbronn', country: 'DE', region: 'BW', category: 'feature_check', operation: 'check_ats_resume_fit', calls: 2, errors: 0, checkAttempts: 2, checkSuccesses: 2 },
      { city: 'Heilbronn', country: 'DE', region: 'BW', category: 'feature_check', operation: 'check_writing_human_fit', calls: 1, errors: 0, checkAttempts: 1, checkSuccesses: 1 },
      { city: 'Heilbronn', country: 'DE', region: 'BW', category: 'feature_check', operation: 'suggest_writing_revision', calls: 1, errors: 0, checkAttempts: 1, checkSuccesses: 1 },
      { city: 'Heilbronn', country: 'DE', region: 'BW', category: 'protocol', operation: 'tools/list', calls: 4, errors: 1, checkAttempts: 0, checkSuccesses: 0 },
      { city: 'Leesburg', country: 'US', region: 'VA', category: 'setup_support', operation: 'get_complete_bootstrap', calls: 2, errors: 0, checkAttempts: 0, checkSuccesses: 0 }
    ]
  }
};

test('populated analytics charts reveal and dismiss accessible tooltips', async ({ page }) => {
  const html = await readFile(new URL('../../../../../ops/mezzo-traffic-dashboard/traffic_dashboard.html', import.meta.url), 'utf8');
  const fixture = structuredClone(summary);
  fixture.requestOrigin.cities = [{ city: 'Heilbronn', country: 'DE', region: 'BW', uniqueVisitors: 12, visits: 42 }];
  fixture.analytics.series = [{ period: '2026-12-04', endpointRequests: 42 }];
  fixture.analytics.weekdayHours = [{ weekday: 'Friday', hour: 10, requests: 42 }];
  fixture.mcp.checks.attempts = 6;
  await page.route('https://mezzo.test/traffic', route => route.fulfill({ contentType: 'text/html', body: html }));
  await page.route('https://mezzo.test/traffic/api/summary*', route => route.fulfill({ json: fixture }));
  await page.goto('https://mezzo.test/traffic');
  await expect(page.getByLabel('Date range')).toHaveValue('7d');
  await expect(page.getByText('Checks that did not complete: 2.', { exact: false })).toBeVisible();
  const tooltip = page.getByRole('tooltip');
  const city = page.locator('#scatterChart [data-chart-tip]');
  await city.hover();
  await expect(tooltip).toHaveText(/Heilbronn.*4 completed checks.*42 MCP requests/);
  await page.keyboard.press('Escape');
  await expect(tooltip).toBeHidden();
  await page.locator('#trendChart [data-chart-tip]').first().focus();
  await expect(tooltip).toHaveText(/2026-12-04.*42/);
  const cell = page.locator('#heatmapChart [data-chart-tip*="Friday 10:00"]');
  await cell.dispatchEvent('pointerup', { pointerType: 'touch' });
  await expect(tooltip).toHaveText(/Friday 10:00.*42 requests/);
});

test('city selector filters MCP tool and protocol usage without person-level data', async ({ page }, testInfo) => {
  test.skip(!process.env.MEZZO_TEST_URL, 'Set MEZZO_TEST_URL to a local Mezzo dashboard instance');
  const errors = [];
  const summaryRequests = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.route('**/api/summary*', async route => {
    summaryRequests.push(new URL(route.request().url()));
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(summary) });
  });
  await page.goto(process.env.MEZZO_TEST_URL);

  const usage = page.getByRole('group', { name: 'What the MCP was used for in each city' });
  const city = usage.getByLabel('City');
  await expect(city).toHaveValue('*');
  await expect(usage).toContainText('ATS, writing and revision checks');
  await expect(usage).toContainText('40.0%');
  await expect(usage).toContainText('Connection and protocol operations');
  await expect(usage).toContainText('Setup and workspace support');

  await city.selectOption({ label: 'Heilbronn, DE' });
  await expect(usage).toContainText('50.0%');
  await usage.getByText('See tool and protocol details').click();
  const table = usage.getByRole('table');
  await expect(table).toContainText('ATS resume check');
  await expect(table).toContainText('Writing check');
  await expect(table).toContainText('Revision suggestions');
  await expect(table).toContainText('tools/list');
  await expect(table).not.toContainText('Full workspace setup');
  await expect(table).toContainText('1 / 1');
  await expect(usage).not.toContainText('visitorHash');

  await city.selectOption({ label: 'Leesburg, US' });
  await expect(usage).toContainText('Setup and workspace support');
  await expect(usage).toContainText('100.0%');
  await expect(table).toContainText('Full workspace setup');
  await expect(table).not.toContainText('ATS resume check');

  await page.getByLabel('Date range').selectOption({ label: 'Last 30 days' });
  await expect.poll(() => summaryRequests.length).toBeGreaterThan(1);
  expect(summaryRequests.at(-1).searchParams.has('from')).toBe(true);
  expect(summaryRequests.at(-1).searchParams.has('to')).toBe(true);
  expect(errors).toEqual([]);
  await page.screenshot({ path: testInfo.outputPath('mezzo-city-tool-usage.png'), fullPage: true });
});
