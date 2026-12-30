import { expect, test } from '@playwright/test';

test.beforeEach(async ({ page, context }) => {
  // A build pointing at a demo API must never create a forecast in that database.
  await context.route(({ origin, pathname }) => {
    const expected = pathname.startsWith('/api/') ? 'http://127.0.0.1:8010' : 'http://127.0.0.1:3010';
    return origin !== expected;
  }, route => route.abort('blockedbyclient'));
  await expect.poll(async () => {
    try { return (await page.request.get('http://127.0.0.1:3010')).status(); }
    catch { return 0; }
  }).toBe(200);
});

test('real replay persists forecasts and keeps actual reveal local to the tab', async ({ page, context }) => {
  const actualRequests: string[] = [];
  page.on('request', request => {
    if (request.url().endsWith('/actual')) actualRequests.push(request.url());
  });
  await page.goto('/forecast');
  const date = page.getByLabel('Replay date');
  await date.fill('2012-12-15');
  const eligible = page.getByLabel('Eligible hour');
  await expect(eligible).toBeEnabled();
  const hour = await eligible.locator('option').nth(1).getAttribute('value');
  expect(hour).toBeTruthy();
  await eligible.selectOption(hour!);
  const post = page.waitForResponse(response => response.url().endsWith('/forecasts') && response.request().method() === 'POST');
  await page.getByRole('button', { name: 'Run forecast', exact: true }).click();
  const response = await post;
  expect(response.status()).toBe(201);
  const saved = await response.json();
  await expect(page.getByText('View saved explanation')).toBeVisible();
  expect(actualRequests).toEqual([]);
  expect(Number(await page.locator('.forecast-value [data-value]').getAttribute('data-value'))).toBe(saved.prediction);
  await page.route('**/actual', route => route.abort('failed'), { times: 1 });
  await page.getByRole('button', { name: 'Reveal actual', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Retry reveal', exact: true })).toBeVisible();
  await expect(page.getByLabel('Revealed actual and error')).toHaveCount(0);
  await page.getByRole('button', { name: 'Retry reveal', exact: true }).click();
  await expect(page.getByLabel('Revealed actual and error')).toBeVisible();
  const nav = page.getByRole('navigation', { name: 'Primary' });
  await nav.getByRole('link', { name: 'History', exact: true }).click();
  await expect(page.getByText('Actual revealed', { exact: true }).first()).toBeVisible();
  await page.getByRole('link', { name: /^Explain forecast/ }).first().click();
  await expect(page.getByRole('heading', { name: 'Local contributions', exact: true })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'From base value to saved forecast' })).toBeVisible();
  await page.goto('/forecast?forecast_id=' + saved.forecast_id);
  await expect(page.getByRole('button', { name: 'Reveal actual', exact: true })).toBeVisible();
  await page.reload();
  await expect(page.getByRole('button', { name: 'Reveal actual', exact: true })).toBeVisible();
  expect(actualRequests).toHaveLength(2);
  const other = await context.newPage();
  const otherRequests: string[] = [];
  other.on('request', request => { if (request.url().endsWith('/actual')) otherRequests.push(request.url()); });
  await other.goto('/forecast?forecast_id=' + saved.forecast_id);
  await expect(other.getByRole('button', { name: 'Reveal actual', exact: true })).toBeVisible();
  expect(otherRequests).toEqual([]);
  await other.close();

  let release!: () => void;
  const blocked = new Promise<void>(resolve => { release = resolve; });
  await page.route('http://127.0.0.1:8010/api/v1/forecast/eligible?date=2012-12-21*', async route => {
    await blocked;
    await route.continue().catch(() => {});
  }, { times: 1 });
  const old = page.waitForRequest(request => request.url().includes('date=2012-12-21'));
  await date.fill('2012-12-21');
  await old;
  await date.fill('2012-12-22');
  await expect(eligible).toBeEnabled();
  release();
  await expect.poll(() => eligible.locator('option').evaluateAll(options => options.length > 1 && options.slice(1).every(option => option.getAttribute('value')?.startsWith('2012-12-22')))).toBe(true);
  await expect(date).toHaveValue('2012-12-22');
});

const screens = [
  ['Overview', 'Hourly demand profile'],
  ['Forecast', 'Choose an eligible hour'],
  ['Analytics', 'Demand by weather'],
  ['Model Performance', 'MAE by hour'],
  ['Explainability', 'Global importance'],
  ['History', 'Saved forecasts'],
  ['About', 'Evaluation and coverage'],
];

for (const width of [360, 1440]) {
  test(`keyboard navigation and page width at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 960 });
    await page.goto('/');
    const menu = page.getByRole('button', { name: 'Open navigation' });
    if (width === 360) {
      await menu.press('Enter');
      await expect(page.getByRole('dialog')).toBeVisible();
      await page.keyboard.press('Escape');
      await expect(menu).toBeFocused();
    }
    for (const [name, panel] of screens) {
      if (name !== 'Overview') {
        if (width === 360) await menu.press('Enter');
        await page.getByRole('navigation', { name: 'Primary' })
          .getByRole('link', { name, exact: true }).press('Enter');
        await expect(page.getByRole('heading', { level: 1, name, exact: true })).toBeFocused();
      }
      await expect(page.getByRole('heading', { level: 1 })).toHaveText(name);
      await expect(page.getByRole('heading', { name: panel, exact: true })).toBeVisible();
      await expect(page.locator('[aria-busy="true"]')).toHaveCount(0);
      await expect(page.getByRole('main').getByRole('alert')).toHaveCount(0);
      expect(await page.evaluate(() => document.documentElement.scrollWidth), name).toBeLessThanOrEqual(width);
    }
  });
}
