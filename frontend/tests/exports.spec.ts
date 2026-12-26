import {test, expect, type Page, type Route} from '@playwright/test'

test.use({baseURL: 'https://localhost:18443', ignoreHTTPSErrors: true, hasTouch: true})

const stamp = '2026-12-25T12:00:00.000000+00:00'
const customer = {
  id: '11111111-1111-4111-8111-111111111111',
  name: 'Synthetic Client With A Very Long Name That Keeps Going Across Narrow Screens',
  number: 'CUS-000123',
  status: 'Client',
  kind: 'Business',
  legal_name: '',
  email: 'synthetic@example.test',
  phone: '',
}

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
          exclusions: 'Archived opportunities.',
          freshness: stamp,
          status: 'available',
          value: 3,
          display: '3',
          detail: '',
          unavailableReason: '',
        },
      ],
    },
  ],
}

const history = {
  generatedAt: stamp,
  businessDate: '2026-12-25',
  from: '2026-11-26',
  to: '2026-12-25',
  days: 30,
  maxDays: 366,
  timezone: 'America/New_York',
  timezoneLabel: 'Eastern time',
  sections: [],
}

const scopes = [
  {
    key: 'internal',
    label: 'Internal reporting export',
    audience: 'Internal use only',
    description: 'Current metrics and an optional bounded historical range.',
    available: true,
    unavailableReason: '',
    requiresCustomer: false,
    formats: [
      {key: 'pdf', label: 'PDF report', extension: 'pdf', description: 'Branded PDF.'},
      {key: 'csv', label: 'Spreadsheet ZIP (CSV)', extension: 'zip', description: 'CSV files.'},
      {key: 'json', label: 'Machine-readable JSON', extension: 'json', description: 'JSON data.'},
      {key: 'zip', label: 'Full ZIP package', extension: 'zip', description: 'All files.'},
    ],
    includes: [
      'Current reporting metrics with source, unit, date basis, exclusions and freshness.',
      'Optional historical range with sections, metrics and events.',
    ],
    excludes: ['Vault data, credentials, integration setup and raw provider payloads.'],
  },
  {
    key: 'handover',
    label: 'Customer handover archive',
    audience: 'Prepared internally; review before disclosure',
    description: 'Active linked Files for one customer.',
    available: true,
    unavailableReason: '',
    requiresCustomer: true,
    formats: [
      {key: 'zip', label: 'Handover ZIP', extension: 'zip', description: 'Linked files.'},
    ],
    includes: ['Current revisions of active linked documents.'],
    excludes: ['Profile portraits, archived files, prior revisions and file notes.'],
  },
  {
    key: 'recovery',
    label: 'Recovery backup',
    audience: 'Separate recovery process',
    description: 'Full encrypted recovery backups stay separate.',
    available: false,
    unavailableReason:
      'Recovery backups use the separate backup and recovery process. They are not created or downloaded through reporting exports.',
    requiresCustomer: false,
    formats: [],
    includes: [],
    excludes: ['Internal reporting data', 'Customer handover files'],
  },
]

function internalPreview(fileFormat: string) {
  const extension = {pdf: '.pdf', csv: '-spreadsheet.zip', json: '.json', zip: '-package.zip'}[
    fileFormat
  ]
  const filename = `jasper-one-report-2026-12-25-2026-11-26-to-2026-12-25${extension}`
  return {
    scope: 'internal',
    format: fileFormat,
    label: 'Internal reporting export',
    audience: 'Internal use only',
    available: true,
    canDownload: true,
    unavailableReason: '',
    filename,
    generatedAt: stamp,
    businessDate: '2026-12-25',
    timezone: 'America/New_York',
    timezoneLabel: 'Eastern time',
    dateRange: {from: '2026-11-26', to: '2026-12-25', days: 30},
    counts: {
      groups: 1,
      metrics: 15,
      historySections: 8,
      historyEvents: 2,
    },
    includes: scopes[0].includes,
    excludes: scopes[0].excludes,
    warnings: [],
    files: [],
  }
}

function handoverPreview() {
  return {
    scope: 'handover',
    manifestRevision: 'synthetic-preview',
    format: 'zip',
    label: 'Customer handover archive',
    audience: 'Prepared internally; review before disclosure',
    available: true,
    canDownload: true,
    unavailableReason: '',
    filename: 'jasper-one-handover-CUS-000123.zip',
    generatedAt: stamp,
    businessDate: '2026-12-25',
    timezone: 'America/New_York',
    timezoneLabel: 'Eastern time',
    dateRange: null,
    customer: {id: customer.id, name: customer.name, number: customer.number},
    counts: {files: 1, missingFiles: 0, totalBytes: 4096},
    includes: scopes[1].includes,
    excludes: scopes[1].excludes,
    warnings: [],
    files: [
      {
        name: 'Synthetic site survey with a very long descriptive filename that must wrap on narrow screens.txt',
        revision: 2,
        size: 4096,
        sha256: 'a'.repeat(64),
        status: 'ready',
      },
    ],
  }
}

function recoveryPreview() {
  return {
    scope: 'recovery',
    format: null,
    label: 'Recovery backup',
    audience: 'Separate recovery process',
    available: false,
    canDownload: false,
    unavailableReason:
      'Recovery backups use the separate backup and recovery process. They are not created or downloaded through reporting exports.',
    filename: '',
    generatedAt: stamp,
    businessDate: '2026-12-25',
    timezone: 'America/New_York',
    timezoneLabel: 'Eastern time',
    dateRange: null,
    counts: {},
    includes: [],
    excludes: scopes[2].excludes,
    warnings: [scopes[2].unavailableReason],
    files: [],
  }
}

async function signIn(page: Page) {
  await page.goto('/')
  await page.getByLabel('Username', {exact: true}).fill('operator')
  await page.getByLabel('Password', {exact: true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button', {name: 'Sign in', exact: true}).click()
  await expect(page.getByRole('heading', {name: 'Overview', exact: true})).toBeVisible()
}

async function mockReports(page: Page) {
  await page.route('**/api/reports?scope=*', (route) => route.fulfill({json: report}))
  await page.route('**/api/reports/history*', (route) => route.fulfill({json: history}))
  await page.route('**/api/customers/search*', (route) =>
    route.fulfill({json: {count: 1, items: [customer]}}),
  )
}

test('reporting exports preview scope, download and stay separate on mobile and print', async ({
  page,
}) => {
  test.setTimeout(120000)
  await page.setViewportSize({width: 1440, height: 900})
  const previewCalls: string[] = []
  const downloadBodies: Record<string, unknown>[] = []
  await mockReports(page)
  await page.route('**/api/exports/preview*', (route) => {
    const url = new URL(route.request().url())
    previewCalls.push(url.toString())
    const scope = url.searchParams.get('scope') || 'internal'
    if (scope === 'handover') {
      return route.fulfill({
        json: {
          generatedAt: stamp,
          businessDate: '2026-12-25',
          timezone: 'America/New_York',
          timezoneLabel: 'Eastern time',
          scopes,
          preview: handoverPreview(),
        },
      })
    }
    if (scope === 'recovery') {
      return route.fulfill({
        json: {
          generatedAt: stamp,
          businessDate: '2026-12-25',
          timezone: 'America/New_York',
          timezoneLabel: 'Eastern time',
          scopes,
          preview: recoveryPreview(),
        },
      })
    }
    const fileFormat = url.searchParams.get('fileFormat') || 'pdf'
    return route.fulfill({
      json: {
        generatedAt: stamp,
        businessDate: '2026-12-25',
        timezone: 'America/New_York',
        timezoneLabel: 'Eastern time',
        scopes,
        preview: internalPreview(fileFormat),
      },
    })
  })
  await page.route('**/api/exports/download', async (route: Route) => {
    const body = route.request().postDataJSON() as Record<string, unknown>
    downloadBodies.push(body)
    const handover = body.scope === 'handover'
    return route.fulfill({
      status: 200,
      headers: {
        'Content-Type': handover ? 'application/zip' : 'application/pdf',
        'Content-Disposition': `attachment; filename="${handover ? 'jasper-one-handover-CUS-000123.zip' : 'jasper-one-report.pdf'}"`,
      },
      body: handover ? Buffer.from('PK-test') : Buffer.from('%PDF-1.4 test'),
    })
  })

  await signIn(page)
  await page.goto('/reports')
  await page.getByRole('tab',{name:'Exports'}).click()
  await expect(page.getByRole('heading', {name: 'Reporting exports'})).toBeVisible()
  await expect(page.getByText('Recovery backups stay in the separate backup and recovery process.')).toBeVisible()
  await page.getByRole('button', {name: 'Preview export', exact: true}).click()
  await expect(page.locator('.exportPreview')).toContainText('Internal reporting export')
  await expect(page.locator('.exportPreview')).toContainText('Internal use only')
  await expect(page.locator('.exportPreview')).toContainText(
    'jasper-one-report-2026-12-25-2026-11-26-to-2026-12-25.pdf',
  )
  await expect(page.locator('.exportPreview')).toContainText('History sections')
  await expect(page.locator('.exportPreview')).toContainText('Current reporting metrics')
  if (process.env.CAPTURE) {
    await page.locator('.exportsSection').scrollIntoViewIfNeeded()
    await page.screenshot({path: 'test-results/exports-internal-1440.png'})
  }
  expect(previewCalls.at(-1)).toContain('scope=internal')
  expect(previewCalls.at(-1)).toContain('fileFormat=pdf')
  expect(previewCalls.at(-1)).toContain('includeHistory=1')

  const [pdfDownload] = await Promise.all([
    page.waitForEvent('download'),
    page.locator('.exportPreview').getByRole('button', {name: 'Download export'}).click(),
  ])
  expect(pdfDownload.suggestedFilename()).toBe(
    'jasper-one-report-2026-12-25-2026-11-26-to-2026-12-25.pdf',
  )
  expect(downloadBodies.at(-1)).toMatchObject({
    scope: 'internal',
    format: 'pdf',
    includeHistory: true,
  })
  await expect(page.locator('.exportPreview').getByRole('status')).toContainText(
    'Download started:',
  )

  await page.locator('input[name=export-format][value=zip]').check()
  await expect(page.locator('.exportPreview')).toHaveCount(0)
  await page.getByRole('button', {name: 'Preview export', exact: true}).click()
  await expect(page.locator('.exportPreview')).toContainText('-package.zip')
  expect(previewCalls.at(-1)).toContain('fileFormat=zip')

  await page.locator('input[name=export-scope][value=handover]').check()
  await expect(page.getByRole('button', {name: 'Preview export', exact: true})).toBeVisible()
  await page.getByPlaceholder('Search by name or reference').fill('Synthetic')
  await page.locator('.exportCustomer .joResult').click()
  await page.getByRole('button', {name: 'Preview export', exact: true}).click()
  await expect(page.locator('.exportPreview')).toContainText('Customer handover archive')
  await expect(page.locator('.exportPreview')).toContainText(customer.name)
  await expect(page.locator('.exportPreview')).toContainText('Synthetic site survey')
  await expect(page.locator('.exportPreview')).toContainText('Profile portraits')
  expect(previewCalls.at(-1)).toContain('scope=handover')
  expect(previewCalls.at(-1)).toContain('customer=' + customer.id)

  await page.setViewportSize({width: 390, height: 900})
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThan(3)
  if (process.env.CAPTURE) {
    await page.locator('.exportsSection').scrollIntoViewIfNeeded()
    await page.screenshot({path: 'test-results/exports-handover-390.png'})
  }
  const [handoverDownload] = await Promise.all([
    page.waitForEvent('download'),
    page.locator('.exportPreview').getByRole('button', {name: 'Download export'}).click(),
  ])
  expect(handoverDownload.suggestedFilename()).toBe('jasper-one-handover-CUS-000123.zip')
  expect(downloadBodies.at(-1)).toMatchObject({
    scope: 'handover',
    manifestRevision: 'synthetic-preview',
    format: 'zip',
    customer: customer.id,
  })

  await page.locator('input[name=export-scope][value=recovery]').check()
  await expect(page.locator('.exportScopeNote').first()).toContainText('separate backup and recovery')
  await page.getByRole('button', {name: 'Preview export', exact: true}).click()
  await expect(page.locator('.exportPreview')).toContainText('Recovery backup')
  await expect(page.locator('.exportPreview').getByRole('button', {name: 'Download export'})).toBeDisabled()

  for (const width of [320, 390, 768, 1440]) {
    await page.setViewportSize({width, height: 900})
    const menu = page.getByRole('button', {name: 'Menu', exact: true})
    if ((await menu.isVisible()) && (await menu.getAttribute('aria-expanded')) === 'false') {
      await menu.click()
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThan(3)
    if ((await menu.isVisible()) && (await menu.getAttribute('aria-expanded')) === 'true') {
      await menu.click()
    }
    if (process.env.CAPTURE) {
      await page.locator('.exportsSection').scrollIntoViewIfNeeded()
      await page.screenshot({path: `test-results/exports-${width}.png`})
    }
  }
  await page.emulateMedia({media: 'print'})
  await expect(page.locator('.exportsSection')).toBeHidden()
  await page.emulateMedia({media: 'screen'})
})

test('reporting exports show preview and download errors and retry', async ({page}) => {
  test.setTimeout(90000)
  await page.setViewportSize({width: 1440, height: 900})
  let previewCalls = 0
  let downloadCalls = 0
  await mockReports(page)
  await page.route('**/api/exports/preview*', (route) => {
    previewCalls += 1
    if (previewCalls === 1) {
      return route.fulfill({status: 503, json: {detail: 'Export preview unavailable.'}})
    }
    return route.fulfill({
      json: {
        generatedAt: stamp,
        businessDate: '2026-12-25',
        timezone: 'America/New_York',
        timezoneLabel: 'Eastern time',
        scopes,
        preview: internalPreview('pdf'),
      },
    })
  })
  await page.route('**/api/exports/download', (route) => {
    downloadCalls += 1
    if (downloadCalls === 1) {
      return route.fulfill({status: 409, json: {detail: 'Export blocked for review.'}})
    }
    return route.fulfill({
      status: 200,
      headers: {'Content-Type': 'application/pdf'},
      body: Buffer.from('%PDF-1.4 retry'),
    })
  })
  await signIn(page)
  await page.goto('/reports')
  await page.getByRole('tab',{name:'Exports'}).click()
  await page.getByRole('button', {name: 'Preview export', exact: true}).click()
  await expect(page.getByRole('alert')).toContainText('Export preview unavailable.')
  await page.getByRole('button', {name: 'Retry preview', exact: true}).click()
  await expect(page.locator('.exportPreview')).toContainText('Internal reporting export')
  await page.locator('.exportPreview').getByRole('button', {name: 'Download export'}).click()
  await expect(page.getByRole('alert')).toContainText('Export blocked for review.')
  const [retryDownload] = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('button', {name: 'Try download again', exact: true}).click(),
  ])
  expect(retryDownload.suggestedFilename()).toBe(
    'jasper-one-report-2026-12-25-2026-11-26-to-2026-12-25.pdf',
  )
  await expect(page.locator('.exportPreview').getByRole('status')).toContainText(
    'Download started:',
  )
})
