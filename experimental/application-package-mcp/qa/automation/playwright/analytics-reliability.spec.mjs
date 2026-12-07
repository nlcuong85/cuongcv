import {test, expect} from '@playwright/test';

test('analytics reporting stays coherent across dates, charts, errors and mobile', async ({page,request})=>{
  test.skip(!process.env.ANALYTICS_URL, 'Requires disposable or private analytics URL');
  const url=process.env.ANALYTICS_URL,errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.goto(url);
  await expect(page.locator('#cityPieLegend button').first()).toBeVisible();
  for(const mode of ['30d','3m','all','1d']){
    const response=page.waitForResponse(r=>r.url().includes('/api/summary'));
    await page.selectOption('#rangeMode',mode);
    const data=await (await response).json();
    const total=data.requestOrigin.requests+data.requestOrigin.historicalCities.reduce((s,r)=>s+r.visits,0);
    await page.waitForFunction(value=>Number(document.querySelector('#originStats strong')?.textContent.replace(/,/g,''))===value,total);
    expect(data.requestOrigin.clients.reduce((s,r)=>s+r.visits,0)).toBe(total);
    expect(data.analytics.series.reduce((s,r)=>s+r.endpointRequests,0)).toBe(total);
    expect(data.analytics.weekdayHours.reduce((s,r)=>s+r.requests,0)).toBe(total);
    await expect(page.locator('#mcpStats')).toContainText('Completed checks');
    await expect(page.locator('#reliabilityStatus')).toBeVisible();
    await expect(page.locator('#error')).toBeHidden();
  }
  const slice=page.locator('#cityPieLegend button').first();
  await slice.click();
  await expect(page.locator('#cityFilterNote')).toContainText('Showing');
  await expect(page.locator('#cities tr').first()).toBeVisible();
  await page.locator('#clearCityFilter').click();
  const mark=page.locator('[data-chart-tip]').first();
  await mark.focus();
  await expect(page.locator('#chartTooltip')).toBeVisible();
  await page.setViewportSize({width:390,height:844});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  const invalid=await request.get(url+'/api/summary?from=2&to=1');
  expect(invalid.status()).toBe(400);
  expect(errors).toEqual([]);
});
