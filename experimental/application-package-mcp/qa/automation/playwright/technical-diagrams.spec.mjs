// FIG-04: qa/manual-testcases/job-mcp-privacy-web.md
import { expect, test } from '@playwright/test';

for (const width of [390, 1440]) {
  test(`detailed NexCanvas sources and text are available at ${width}px`, async ({ page, request }, testInfo) => {
    await page.setViewportSize({ width, height: 900 });
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto('/technical-flow');
    await expect(page.getByRole('heading', { name: 'Private selected-text review.' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'How a human prompt creates the local foundation.' })).toBeVisible();
    for (const [key, title] of [['technical-review', 'the review diagram'], ['technical-bootstrap', 'the bootstrap diagram']]) {
      const figure = page.getByTestId(key);
      const art = figure.getByRole('img');
      await art.scrollIntoViewIfNeeded();
      expect(await art.evaluate(async img => { await img.decode(); return img.naturalWidth; })).toBeGreaterThan(2000);
      const region = figure.getByRole('region');
      const full = figure.getByRole('link', { name: `Open ${title} full size ↗` });
      await expect(full).toHaveAttribute('target', '_blank');
      const image = await request.get(await full.getAttribute('href'));
      expect(image.headers()['content-type']).toBe('image/png');
      const download = figure.getByRole('link', { name: 'Download editable Draw.io source' });
      const source = await request.get(await download.getAttribute('href'));
      expect(source.headers()['content-disposition']).toContain('attachment;');
      const xml = await source.text();
      expect((xml.match(/edge="1"/g) || []).length).toBeGreaterThanOrEqual(19);
      expect(xml).toContain(key === 'technical-review' ? 'Resolve permission' : 'Verify the checksum');
      expect(xml).toContain('strokeWidth=3.6');
      expect(xml).toContain('fontSize=21');
      if (width < 560) {
        expect(await region.evaluate(el => { el.scrollLeft = 160; return el.scrollLeft; })).toBeGreaterThan(0);
        await region.evaluate(el => { el.scrollLeft = 0; });
      }
      const readWidth = await art.evaluate(img => img.clientWidth);
      expect(readWidth).toBeGreaterThanOrEqual(1760);
      await figure.getByRole('checkbox', {name:'Fit entire diagram'}).check();
      expect(await region.evaluate(el => el.scrollWidth <= el.clientWidth + 1)).toBe(true);
      await figure.getByRole('checkbox', {name:'Fit entire diagram'}).uncheck();
      expect(await art.evaluate(img => img.clientWidth)).toBe(readWidth);
      await figure.getByText(`Read ${title} as text`, { exact: true }).click();
      await expect(figure.getByRole('listitem')).toHaveCount(6);
      await figure.screenshot({path:testInfo.outputPath(`${key}-${width}.png`)});
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    expect(errors).toEqual([]);
  });
}
