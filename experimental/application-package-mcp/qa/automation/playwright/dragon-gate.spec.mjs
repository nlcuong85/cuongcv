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
  )).toEqual(['gate-carp', 'gate-current', 'gate-dragon', 'gate-retry', 'gate-splash', 'gate-swim', 'gate-tail']);
  await page.getByRole('checkbox', { name: 'Pause animation' }).check();
  await expect.poll(() => art.evaluate(svg => svg.getAnimations({ subtree: true }).every(animation => animation.playState === 'paused'))).toBe(true);
});
