import { test, expect } from '@playwright/test'
test.use({ baseURL: 'https://localhost:18443', ignoreHTTPSErrors: true, hasTouch: true })
for (const width of [390, 820, 1440, 320]) {
  test('service tickets ' + width, async ({ page }) => {
    test.setTimeout(60000)
    page.setDefaultTimeout(6500)
    await page.setViewportSize({ width, height: 900 })
    await page.emulateMedia({ colorScheme: width === 390 || width === 1440 ? 'dark' : 'light' })
    await page.goto('/service')
    const button = (name: string) => page.getByRole('button', { name, exact: true })
    const label = (name: string) => page.getByLabel(name, { exact: true })
    const fits = async () =>
      expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThan(
        2,
      )
    await label('Username').fill('operator')
    await label('Password').fill(process.env.TEST_PASSWORD!)
    await button('Sign in').click()
    await expect(page.getByRole('link', { name: 'New ticket' })).toBeVisible()
    await page.goto('/service')
    await page.getByRole('link', { name: 'New ticket' }).click()
    const title = 'Synthetic network issue ' + width
    await label('Issue summary').fill(title)
    await label('Issue description').fill('Synthetic test only')
    await fits()
    await button('Create ticket').click()
    await expect(page.getByRole('heading', { name: title })).toBeVisible()
    await button('Change status').click()
    await page.getByRole('combobox', { name: 'New status' }).selectOption('Awaiting Customer')
    await label('Reason or resolution').fill('Waiting for confirmation')
    await button('Change status').click()
    await expect(page.locator('.svc .eyebrow')).toContainText('Awaiting Customer')
    await button('Schedule follow-up').click()
    await label('Follow-up time (Eastern)').fill('2026-05-01T10:00')
    await button('Schedule follow-up').click()
    await expect(button('Complete follow-up')).toBeVisible()
    await fits()
    await page.getByRole('link', { name: 'Service queues' }).click()
    await page
      .locator('.svcQueues button')
      .filter({ hasText: /^Waiting/ })
      .click()
    await expect(page.locator('.svcQueues button[aria-pressed=true]')).toContainText('Waiting')
    await expect(page.locator('.svcCard').filter({ hasText: title })).toBeVisible()
    await fits()
    if (process.env.CAPTURE)
      await page.screenshot({ path: 'test-results/qa-service-' + width + '.png', fullPage: true })
  })
}

test('provisional intake to ticket and two draft orders', async ({ page }) => {
  page.setDefaultTimeout(8000)
  await page.setViewportSize({ width: 820, height: 1024 })
  const button = (name: string) => page.getByRole('button', { name, exact: true })
  const label = (name: string) => page.getByLabel(name, { exact: true })
  await page.goto('/service')
  await label('Username').fill('operator')
  await label('Password').fill(process.env.TEST_PASSWORD!)
  await button('Sign in').click()
  await page.locator('.svcQueues button').filter({ hasText: 'Intake review' }).click()
  await page.locator('.svcCard').filter({ hasText: 'Synthetic switch failure' }).click()
  await expect(page.getByText(/Provisional format/)).toBeVisible()
  await button('Create ticket').click()
  await label('Customer (optional)').fill('Service Fixture')
  await page.locator('.joResults button').filter({ hasText: 'Service Fixture' }).click()
  await button('Create ticket').click()
  for (const scope of ['Replace switch', 'Inspect patch panel']) {
    await button('Create draft order').click()
    await label('Proposed scope').fill(scope)
    await button('Create draft order').click()
    await expect(page.getByText(/External approval unavailable/)).toBeVisible()
    await button('Change status').click()
    const status = page.getByRole('combobox', { name: 'New status' })
    await expect(status.locator('option')).toHaveText([
      'Choose a status',
      'Awaiting Authorization',
      'Cancelled',
    ])
    await status.selectOption('Awaiting Authorization')
    await label('Reason or resolution').fill('Scope proposed')
    await button('Change status').click()
    await expect(page.locator('.svc .eyebrow')).toContainText('Awaiting Authorization')
    await page.locator('.svcCard').filter({ hasText: 'TKT-' }).click()
    await expect(page.locator('.svc .eyebrow')).toContainText('Work Order Created')
  }
  await expect(page.locator('.svcCard').filter({ hasText: 'WO-' })).toHaveCount(2)
})
