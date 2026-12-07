import { expect, test } from '@playwright/test';

test('Dragon Gate shows the whole legend at phone width without motion', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  const art = page.getByRole('img', { name: 'Cá chép vượt Vũ Môn' });
  await expect(art).toBeVisible();
  for (const stage of ['Swim upstream', 'Fall and try again', 'Cross the gate']) {
    await expect(page.locator('.dragon-gate figcaption').getByText(stage, { exact: true })).toBeVisible();
  }
  expect(await art.evaluate(svg => ({
    animations: svg.getAnimations({ subtree: true }).length,
    fits: svg.getBoundingClientRect().right <= window.innerWidth,
  }))).toEqual({ animations: 0, fits: true });
});

test('Dragon Gate animates the journey when motion is enabled', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.goto('/');
  const art = page.getByRole('img', { name: 'Cá chép vượt Vũ Môn' });
  await expect.poll(() => art.evaluate(svg =>
    svg.getAnimations({ subtree: true }).map(animation => animation.animationName).sort()
  )).toEqual(['gate-carp', 'gate-current', 'gate-dragon', 'gate-droplets', 'gate-ember', 'gate-orbit', 'gate-parallax', 'gate-release', 'gate-retry', 'gate-splash', 'gate-streak', 'gate-swim', 'gate-tail', 'gate-wake']);
  await page.getByRole('checkbox', { name: 'Pause animation' }).check();
  await expect.poll(() => art.evaluate(svg => svg.getAnimations({ subtree: true }).every(animation => animation.playState === 'paused'))).toBe(true);
  const sample = time => art.evaluate((svg, time) => {
    for (const animation of svg.getAnimations({ subtree: true })) animation.currentTime = time;
    const style = name => getComputedStyle(svg.querySelector('.dragon-gate__' + name));
    return { carp: style('carp').transform, orbit: style('orbit').transform, dragon: Number(style('dragon').opacity) };
  }, time);
  const start = await sample(6100), end = await sample(7500), reveal = await sample(8800);
  expect(start.carp).toBe(end.carp);
  expect(start.orbit).not.toBe(end.orbit);
  expect(end.dragon).toBe(0);
  expect(reveal.dragon).toBe(1);
});
