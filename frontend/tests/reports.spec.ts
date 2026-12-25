import {test, expect, type Page} from '@playwright/test'

test.use({baseURL: 'https://localhost:18443', ignoreHTTPSErrors: true, hasTouch: true})

const stamp = '2026-12-25T12:00:00.000000+00:00'

const report = {
  generatedAt: stamp,
  businessDate: '2026-12-25',
  timezone: 'America/New_York',
  timezoneLabel: 'Eastern time',
  groups: [
    {
      key: 'pipeline',
      label: 'Pipeline',
      metrics: [
        {
          key: 'open_opportunities',
          label: 'Open opportunities',
          source: 'Jasper One opportunities',
          unit: 'count',
          dateBasis: 'Current stage when the report loads',
          timezone: 'America/New_York',
          exclusions: 'Archived opportunities; archived, merged or Do Not Engage customers.',
          freshness: stamp,
          status: 'available',
          value: 3,
          display: '3',
          detail: '1 open opportunity has no value.',
          unavailableReason: '',
        },
        {
          key: 'open_pipeline_usd',
          label: 'Open opportunity value',
          source: 'Jasper One opportunity values',
          unit: 'USD',
          dateBasis: 'Current stage when the report loads',
          timezone: 'America/New_York',
          exclusions: 'Estimated opportunity values only, not provider financial totals.',
          freshness: stamp,
          status: 'available',
          value: '150.50',
          display: 'USD 150.50',
          detail: '1 open opportunity has no value.',
          unavailableReason: '',
        },
      ],
    },
    {
      key: 'billing',
      label: 'Agreements and billing',
      metrics: [
        {
          key: 'invoiced_usd',
          label: 'Invoiced USD',
          source: 'Linked Inkvoice invoice observations',
          unit: 'USD',
          dateBasis: 'Latest successful provider check per linked invoice',
          timezone: 'America/New_York',
          exclusions:
            'Draft and voided invoices; partial payments reduce outstanding; projects and orders are never added.',
          freshness: null,
          status: 'unavailable',
          value: null,
          display: 'Unavailable',
          detail: '',
          unavailableReason: 'Provider sync is not configured.',
        },
      ],
    },
    {
      key: 'integrations',
      label: 'Integration health',
      metrics: [
        {
          key: 'integration_health',
          label: 'Integration health',
          source: 'Configured provider sync state',
          unit: 'status',
          dateBasis: 'Last successful sync per configured integration',
          timezone: 'America/New_York',
          exclusions: 'Unconfigured integrations are unavailable, not healthy or zero.',
          freshness: stamp,
          status: 'ok',
          value: 'ok',
          display: 'Healthy',
          detail: '1 configured integration.',
          unavailableReason: '',
          providers: [
            {
              name: 'Inkvoice',
              configured: true,
              status: 'ok',
              lastSuccessfulSync: stamp,
              openExceptions: 0,
              reason: '',
            },
            {
              name: 'DocuSeal',
              configured: false,
              status: 'unavailable',
              lastSuccessfulSync: null,
              openExceptions: null,
              reason: 'Not configured.',
            },
          ],
        },
      ],
    },
  ],
}

async function signIn(page: Page) {
  await page.goto('/')
  await page.getByLabel('Username', {exact: true}).fill('operator')
  await page.getByLabel('Password', {exact: true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button', {name: 'Sign in', exact: true}).click()
  await expect(page.getByRole('heading', {name: 'Overview', exact: true})).toBeVisible()
}

test('reporting center shows metric metadata and unavailable provider data', async ({page}) => {
  test.setTimeout(90000)
  await page.setViewportSize({width: 1440, height: 900})
  await page.route('**/api/reports', (route) => route.fulfill({json: report}))
  await signIn(page)
  const nav = page.getByRole('navigation')
  await expect(nav.getByRole('link', {name: 'Reports', exact: true})).toBeVisible()
  await nav.getByRole('link', {name: 'Reports', exact: true}).click()
  await expect(page.getByRole('heading', {name: 'Reports', exact: true})).toBeVisible()
  await expect(page.getByText('Business date 2026-12-25')).toBeVisible()
  await expect(page.locator('.reportCard').filter({hasText: 'Open opportunities'})).toContainText('3')
  await expect(page.locator('.reportCard').filter({hasText: 'Open opportunity value'})).toContainText(
    'USD 150.50',
  )
  const unavailable = page.locator('.reportCard').filter({hasText: 'Invoiced USD'})
  await expect(unavailable).toContainText('Unavailable')
  await expect(unavailable).toContainText('Provider sync is not configured.')
  await unavailable.getByText('How this metric is measured').click()
  await expect(unavailable).toContainText('Linked Inkvoice invoice observations')
  await expect(unavailable).toContainText('never added')
  await expect(page.locator('.reportCard').filter({hasText: 'Integration health'})).toContainText(
    'Inkvoice',
  )
  await expect(page.locator('.reportCard').filter({hasText: 'Integration health'})).toContainText(
    'DocuSeal',
  )
  for (const width of [320, 390, 768, 1440]) {
    await page.setViewportSize({width, height: 900})
    const menu = page.getByRole('button', {name: 'Menu', exact: true})
    if ((await menu.isVisible()) && (await menu.getAttribute('aria-expanded')) === 'false') {
      await menu.click()
    }
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth - innerWidth),
    ).toBeLessThan(3)
    if ((await menu.isVisible()) && (await menu.getAttribute('aria-expanded')) === 'true') {
      await menu.click()
    }
    if (process.env.CAPTURE) {
      await page.screenshot({path: `test-results/reports-${width}.png`})
    }
  }
})

test('reporting center shows an error and retries', async ({page}) => {
  test.setTimeout(60000)
  await page.setViewportSize({width: 1440, height: 900})
  let calls = 0
  await page.route('**/api/reports', (route) => {
    calls += 1
    if (calls === 1) {
      return route.fulfill({status: 503, json: {detail: 'Reports unavailable.'}})
    }
    return route.fulfill({json: report})
  })
  await signIn(page)
  await page.goto('/reports')
  await expect(page.getByRole('alert')).toContainText('Reports unavailable.')
  await page.getByRole('button', {name: 'Retry', exact: true}).click()
  await expect(page.locator('.reportCard').filter({hasText: 'Open opportunities'})).toContainText('3')
})
