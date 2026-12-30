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
  await page.route('**/api/reports?scope=*', (route) => route.fulfill({json: report}))
  await signIn(page)
  const nav = page.getByRole('navigation')
  await expect(nav.getByRole('link', {name: 'Reports', exact: true})).toBeVisible()
  await nav.getByRole('link', {name: 'Reports', exact: true}).click()
  await expect(page.getByRole('heading', {name: 'Reports', exact: true})).toBeVisible()
  await expect(page.getByText('Business date Dec 25, 2026')).toBeVisible()
  await expect(page.locator('.reportCard').filter({hasText: 'Open opportunities'})).toContainText('3')
  await expect(page.locator('.reportCard').filter({hasText: 'Open opportunity value'})).toContainText(
    'USD 150.50',
  )
  await page.getByRole('tab',{name:'Agreements and billing'}).click()
  const unavailable = page.locator('.reportCard').filter({hasText: 'Invoiced USD'})
  await expect(unavailable).toContainText('Unavailable')
  await expect(unavailable).toContainText('Provider sync is not configured.')
  await unavailable.getByText('How this metric is measured').click()
  await expect(unavailable).toContainText('Linked Inkvoice invoice observations')
  await expect(unavailable).toContainText('never added')
  await page.getByRole('tab',{name:'Integration health'}).click()
  await expect(page.locator('.reportCard').filter({hasText: 'Integration health'})).toContainText(
    'Inkvoice',
  )
  await page.getByRole('tab',{name:'Integration health'}).click()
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

const historyReport = {
  generatedAt: stamp,
  businessDate: '2026-12-25',
  from: '2026-11-26',
  to: '2026-12-25',
  days: 30,
  maxDays: 366,
  timezone: 'America/New_York',
  timezoneLabel: 'Eastern time',
  sections: [
    {
      key: 'customers',
      label: 'Customers',
      source: 'Jasper One customers and safe business events',
      dateBasis: 'Records and events within the selected business dates',
      exclusions: 'Merged customer identifiers excluded.',
      note: 'Recorded customer activity. This view does not reconstruct a point-in-time snapshot.',
      status: 'available',
      unavailableReason: '',
      totalEvents: 1,
      truncated: false,
      metrics: [
        {
          key: 'history_new_customers',
          label: 'Customers created in range',
          source: 'Jasper One customers',
          unit: 'count',
          dateBasis: 'Customer creation time in business timezone',
          timezone: 'America/New_York',
          exclusions: 'Merged identifiers excluded.',
          freshness: stamp,
          status: 'available',
          value: 2,
          display: '2',
          detail: '',
          unavailableReason: '',
        },
      ],
      events: [
        {
          id: 'ev-1',
          at: stamp,
          action: 'customer.created',
          label: 'Customer created',
          entity: 'customer',
          customer: 'Synthetic Client',
          url: '/customers/123',
        },
      ],
    },
    {
      key: 'integrations',
      label: 'Integration health',
      source: 'Configured provider sync state and saved provider observations',
      dateBasis: 'Recorded observations in range and current provider status',
      exclusions: 'Only configured and verified providers.',
      note: 'Current configuration and link health are shown separately.',
      status: 'available',
      unavailableReason: '',
      totalEvents: 0,
      truncated: false,
      metrics: [
        {
          key: 'history_integration_observations',
          label: 'Recorded provider activity in range',
          source: 'Configured provider sync state',
          unit: 'count',
          dateBasis: 'Recorded observations in range',
          timezone: 'America/New_York',
          exclusions: 'Only configured and verified providers.',
          freshness: stamp,
          status: 'available',
          value: 3,
          display: '3',
          detail: '1 configured integration.',
          unavailableReason: '',
        },
      ],
      events: [],
      providers: [
        {
          name: 'Gmail',
          configured: false,
          currentStatus: 'unavailable',
          lastSuccessfulSync: null,
          openExceptions: null,
          reason: 'Not configured.',
          observationsInRange: null,
          observationLabel: 'Mail items recorded',
          lastObservationAt: null,
        },
        {
          name: 'Inkvoice',
          configured: true,
          currentStatus: 'ok',
          lastSuccessfulSync: stamp,
          openExceptions: 0,
          reason: '',
          observationsInRange: 3,
          observationLabel: 'Provider observations',
          lastObservationAt: stamp,
        },
      ],
    },
  ],
}

test('reporting history shows range controls, events, providers and print layout', async ({page}) => {
  test.setTimeout(90000)
  await page.setViewportSize({width: 1440, height: 900})
  const historyCalls: string[] = []
  await page.route('**/api/reports?scope=*', (route) => route.fulfill({json: report}))
  await page.route('**/api/reports/history*', (route) => {
    const url = new URL(route.request().url())
    historyCalls.push(url.toString())
    const from = url.searchParams.get('from') || historyReport.from
    const to = url.searchParams.get('to') || historyReport.to
    return route.fulfill({
      json: {...historyReport, from, to, days: from === to ? 1 : 10},
    })
  })
  await signIn(page)
  await page.goto('/reports')
  await page.getByRole('tab',{name:'History'}).click()
  await expect(page.getByRole('heading', {name: 'Reporting history'})).toBeVisible()
  const customers = page.locator('.historySection').filter({hasText: 'Customers'})
  await expect(customers).toContainText('Customers created in range')
  await expect(customers).toContainText('Customer created')
  await expect(page.locator('.historySection').filter({hasText: 'Integration health'})).toContainText(
    'Provider observations: 3',
  )
  await expect(page.locator('#reports-from')).toHaveValue('2026-11-26')
  await page.locator('#reports-from').fill('2026-12-10')
  await page.locator('#reports-to').fill('2026-12-01')
  await page.getByRole('button', {name: 'Apply range', exact: true}).click()
  await expect(page.getByRole('alert')).toContainText(
    'The start date must not be after the end date.',
  )
  await page.locator('#reports-from').fill('2026-12-01')
  await page.locator('#reports-to').fill('2026-12-10')
  await page.getByRole('button', {name: 'Apply range', exact: true}).click()
  await expect.poll(() => historyCalls.at(-1)).toContain('from=2026-12-01')
  await expect.poll(() => historyCalls.at(-1)).toContain('to=2026-12-10')
  await expect(page.locator('.reportRangeMeta')).toContainText(
    'Showing Dec 1, 2026 through Dec 10, 2026',
  )
  await expect(page.getByRole('button', {name: 'Print', exact: true})).toBeVisible()
  await page.emulateMedia({media: 'print'})
  await expect(page.locator('.reportPrintMeta').first()).toBeVisible()
  await expect(page.locator('.reportControls')).toBeHidden()
  await expect(page.locator('.reportRange')).toBeHidden()
  if (process.env.CAPTURE) {
    await page.screenshot({path: 'test-results/reports-history-print.png', fullPage: true})
  }
  await page.emulateMedia({media: 'screen'})
  for (const width of [320, 390, 768, 1440]) {
    await page.setViewportSize({width, height: 900})
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth - innerWidth),
    ).toBeLessThan(3)
    if (process.env.CAPTURE) {
      await page.screenshot({path: `test-results/reports-history-${width}.png`})
    }
  }
})

test('reporting center shows an error and retries', async ({page}) => {
  test.setTimeout(60000)
  await page.setViewportSize({width: 1440, height: 900})
  // A foreground refresh can also request this scope. Keep the outage in
  // effect until the user actually activates Retry, even during a refetch.
  await page.route('**/api/reports?scope=*', async route => {
    const retried = await page.evaluate(() => document.documentElement.hasAttribute('data-retried'))
    if (!retried) {
      return route.fulfill({status: 503, json: {detail: 'Reports unavailable.'}})
    }
    return route.fulfill({json: report})
  })
  await signIn(page)
  await page.goto('/reports')
  await expect(page.getByRole('alert')).toContainText('Reports unavailable.')
  const retry = page.getByRole('button', {name: 'Retry', exact: true})
  await page.evaluate(() => {
    document.addEventListener('click', event => {
      if (event.target instanceof Element && event.target.closest('.reportsPage [role=alert] button'))
        document.documentElement.setAttribute('data-retried', '')
    }, {capture: true})
    document.dispatchEvent(new Event('visibilitychange'))
  })
  await retry.click()
  await expect(page.locator('.reportCard').filter({hasText: 'Open opportunities'})).toContainText('3')
})

test('restricted reports do not expose metrics or retry advice', async ({page}) => {
  await page.route('**/api/reports?scope=*', route => route.fulfill({status:403, json:{detail:'hidden reason'}}))
  await signIn(page)
  await page.goto('/reports')
  await expect(page.getByRole('alert')).toContainText('does not have access')
  await expect(page.locator('.reportCard')).toHaveCount(0)
  await expect(page.getByText('hidden reason')).toHaveCount(0)
})

test('Snapshot comparison handles incomplete, zero, sparse and large counts on a DST date',async({page})=>{
  test.setTimeout(65000)
  await page.setViewportSize({width:320,height:740})
  const source=report.groups[0].metrics[0]
  let values:(number|null)[]=[1]
  await page.route('**/api/reports?scope=*',route=>route.fulfill({json:{...report,
    businessDate:'2026-11-01',generatedAt:'2026-11-01T06:30:00Z',
    groups:[{...report.groups[0],metrics:values.map((value,index)=>({
      ...source,key:['open','accepted','converted'][index]+'_opportunities',
      status:value===null?'unavailable':'available',value,display:value===null?'Unavailable':String(value)
    }))}]}}))
  await signIn(page)
  const chart=page.locator('.pipelinePlot')
  for(const sample of [[1],[0,0,0],[4,null,0],[1000000000,2,500]]){
    values=sample
    await page.goto('/reports')
    await expect(chart.locator('button')).toHaveCount(3)
    await expect(chart.getByText(/Incomplete comparison/)).toHaveCount(sample.length!==3||sample.includes(null)?1:0)
    await expect(chart.getByText(/No opportunities in these stages/)).toHaveCount(sample.every(x=>x===0)?1:0)
    await chart.locator('button').first().press('ArrowDown')
    await expect(chart.locator('button').nth(1)).toBeFocused()
    await chart.locator('summary').click()
    await expect(chart.getByRole('cell')).toHaveText([0,1,2].map(i=>String(values[i]??'Unavailable')))
    expect(await chart.evaluate(el=>el.scrollWidth-el.clientWidth)).toBeLessThan(2)
  }
})
