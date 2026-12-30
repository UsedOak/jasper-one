import {test, expect, type Page} from '@playwright/test'

test.use({baseURL: 'https://localhost:18443', ignoreHTTPSErrors: true, hasTouch: true})

async function signIn(page: Page) {
  await page.goto('/')
  await page.getByLabel('Username', {exact: true}).fill('operator')
  await page.getByLabel('Password', {exact: true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button', {name: 'Sign in', exact: true}).click()
  await expect(page.getByRole('heading', {name: 'Overview', exact: true})).toBeVisible()
}

async function call(page: Page, path: string, body: object) {
  return page.evaluate(
    async ({path, body}) => {
      const session = await (await fetch('/api/session', {cache: 'no-store'})).json()
      const res = await fetch('/api/' + path, {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-CSRFToken': session.csrf},
        body: JSON.stringify(body),
      })
      let data: any = null
      try {
        data = await res.json()
      } catch {
        data = null
      }
      return {status: res.status, data}
    },
    {path, body},
  )
}

async function createCritical(page: Page, title: string) {
  const result = await call(page, 'service', {
    action: 'new',
    key: crypto.randomUUID(),
    title,
    description: 'Synthetic test only',
    priority: 'Critical',
  })
  expect(result.status).toBe(200)
  return result.data as {id: string; version: number}
}

async function cleanup(page: Page, ticket: {id: string; version: number}) {
  const result = await call(page, 'service', {
    action: 'status',
    id: ticket.id,
    version: ticket.version,
    status: 'Cancelled',
    reason: 'Synthetic test cleanup',
  })
  expect(result.status).toBe(200)
}

async function readService(page: Page, id: string) {
  return page.evaluate(async (id) => {
    const res = await fetch('/api/service?id=' + id, {cache: 'no-store'})
    return res.json()
  }, id)
}

test('required alert banner persists across routes and override keeps source unchanged', async ({
  page,
}) => {
  test.setTimeout(90000)
  await page.setViewportSize({width: 1440, height: 900})
  await signIn(page)
  const title = 'Synthetic critical alert ' + Date.now()
  const ticket = await createCritical(page, title)
  try {
    await page.reload()
    await expect(page.getByRole('heading', {name: 'Overview', exact: true})).toBeVisible()
    const banner = page.getByRole('region', {name: 'Required alerts'})
    await expect(banner).toBeVisible()
    if (process.env.CAPTURE) await page.screenshot({path: 'test-results/alerts-banner-1440.png'})
    await banner.locator('summary').click()
    const row = banner.getByRole('listitem').filter({hasText: title})
    await expect(row).toBeVisible()
    await expect(row.getByRole('link', {name: /Open service record/})).toHaveAttribute(
      'href',
      '/service/' + ticket.id,
    )
    await expect(page.getByRole('navigation').locator('.navCount')).toHaveText('1')

    await page.goto('/customers')
    await expect(page.getByRole('region', {name: 'Required alerts'})).toContainText(title)
    await page.goto('/')
    await expect(page.getByRole('region', {name: 'Required alerts'})).toContainText(title)

    const before = await readService(page, ticket.id)
    await banner.locator('summary').click()
    const target = page
      .getByRole('region', {name: 'Required alerts'})
      .getByRole('listitem')
      .filter({hasText: title})
    const trigger = target.getByRole('button', {name: /Override alert/})
    const dialog = page.getByRole('dialog', {name: 'Override alert'})
    await trigger.click()
    await expect(dialog).toBeVisible()
    if (process.env.CAPTURE) await page.screenshot({path: 'test-results/alerts-dialog-1440.png'})
    await expect(dialog.getByLabel('Reason')).toBeFocused()
    await expect(dialog.getByLabel('Reason')).not.toHaveAttribute('required','')
    await expect(dialog).toBeVisible()
    await page.keyboard.press('Escape')
    await expect(dialog).toBeHidden()
    await expect(trigger).toBeFocused()

    await trigger.click()
    await dialog.getByLabel('Reason').fill('Synthetic owner reviewed condition')
    const response = page.waitForResponse(
      (res) => res.url().endsWith('/api/alerts') && res.request().method() === 'POST',
    )
    await dialog.getByRole('button', {name: 'Save override'}).click()
    expect((await response).status()).toBe(200)
    await expect(dialog).toBeHidden()
    await expect(page.getByRole('region', {name: 'Required alerts'})).toHaveCount(0)

    const after = await readService(page, ticket.id)
    expect(after.status).toBe('New')
    expect(after.version).toBe(before.version)
    await page.reload()
    await expect(page.getByRole('heading', {name: 'Overview', exact: true})).toBeVisible()
    await expect(page.getByRole('region', {name: 'Required alerts'})).toHaveCount(0)
  } finally {
    await cleanup(page, ticket)
  }
})

test('action center separates actionable, waiting and blocked work across widths and themes', async ({
  page,
}) => {
  test.setTimeout(90000)
  await page.setViewportSize({width: 1440, height: 900})
  await signIn(page)
  const base = {
    key: '00000000-0000-5000-8000-000000000001',
    sourceType: 'task',
    sourceId: '00000000-0000-4000-8000-000000000001',
    condition: 'task_urgent',
    summary: 'Synthetic critical deliverable',
    reference: 'PRJ-000777',
    priority: 'Critical',
    urgency: 'Critical priority',
    timing: 'Due today',
    deadline: new Date().toISOString(),
    state: 'Ready',
    lane: 'actionable',
    reason: '',
    nextAction: {label: 'Complete action', url: '/projects/', blocked: false, reason: ''},
    fingerprint: 'a'.repeat(64),
  }
  const actionable = {...base}
  const waiting = {
    ...base,
    key: '00000000-0000-5000-8000-000000000002',
    summary: 'Waiting customer approval',
    reference: 'PRJ-000778',
    priority: 'High',
    urgency: '',
    timing: 'No deadline',
    deadline: null,
    state: 'Ready',
    lane: 'waiting',
    reason: 'Waiting on Customer.',
    nextAction: {label: 'Waiting on Customer', url: '', blocked: true, reason: 'Waiting on Customer.'},
  }
  const blocked = {
    ...base,
    key: '00000000-0000-5000-8000-000000000003',
    summary: 'Held critical action',
    reference: 'PRJ-000779',
    urgency: 'Critical priority · Overdue',
    timing: 'Overdue',
    state: 'On hold',
    lane: 'blocked',
    reason: 'Action is on hold.',
    nextAction: {label: 'Resume action', url: '', blocked: true, reason: 'Action is on hold.'},
  }
  await page.route('**/api/overview', async (route) => {
    const response = await route.fetch()
    const data = await response.json()
    data.alerts = [base]
    data.alertCount = 1
    data.actionCenter = {actionable: [actionable], waiting: [waiting], blocked: [blocked]}
    await route.fulfill({response, json: data})
  })
  await page.route('**/api/alerts', async (route) => {
    if (route.request().method() === 'GET')
      return route.fulfill({json: {alerts: [base], count: 1}})
    await route.continue()
  })
  await page.reload()
  await expect(page.getByRole('heading', {name: 'Overview', exact: true})).toBeVisible()
  const primary = page.locator('.actionBoard .actionPrimary')
  await expect(primary.getByRole('heading', {name: 'Action required', exact: true})).toBeVisible()
  const headings = await primary.locator('h3').allTextContents()
  await expect(page.getByRole('region', {name: 'Required alerts'})).toContainText(base.summary)
  await expect(primary.locator('.actionRow').filter({hasText: base.summary})).toHaveCount(1)
  expect(headings[0]).toContain('Actionable now')
  expect(headings[1]).toContain('Waiting')
  expect(headings[2]).toContain('Blocked or held')
  await expect(primary.getByText('Synthetic critical deliverable').first()).toBeVisible()
  const link = primary
    .locator('a.actionRow')
    .filter({hasText: 'Synthetic critical deliverable'})
    .first()
  await expect(link).toHaveAttribute('href', '/projects/')
  const waitingRow = primary.locator('.actionRow').filter({hasText: 'Waiting customer approval'})
  await expect(waitingRow.locator('a')).toHaveCount(0)
  await expect(waitingRow.getByText('Waiting on Customer.', {exact: true})).toBeVisible()
  const blockedRow = primary.locator('.actionRow').filter({hasText: 'Held critical action'})
  await expect(blockedRow.locator('a')).toHaveCount(0)
  await expect(blockedRow.getByText('Action is on hold.', {exact: true})).toBeVisible()
  const sections = await page.locator('.actionBoard > .panel > h2').allTextContents()
  expect(sections.slice(0, 5)).toEqual([
    'Action required',
    'Active sales pipeline',
    'Active project work',
    'Upcoming commitments',
    'Relationships',
  ])

  if (await page.getByLabel('Use dark theme').isVisible())
    await page.getByLabel('Use dark theme').click()
  for (const width of [320, 390, 1440]) {
    await page.setViewportSize({width, height: width <= 390 ? 844 : 900})
    await expect(page.getByRole('region', {name: 'Required alerts'})).toBeVisible()
    if(process.env.ADMIN_SHOTS)await page.screenshot({path:process.env.ADMIN_SHOTS+'/urgent-'+width+'.png'})
    if (width === 1440) {
      const headingColor = await primary
        .getByRole('heading', {name: 'Action required', exact: true})
        .evaluate((el) => getComputedStyle(el).color)
      expect(headingColor, 'dark heading contrast').toBe('rgb(250, 249, 255)')
      await expect(primary.getByText('Critical priority · Critical priority')).toHaveCount(0)
    }
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth - innerWidth),
    ).toBeLessThanOrEqual(1)
    const small = await page.evaluate(() =>
      [...document.querySelectorAll<HTMLElement>('.alertBanner button, .actionBoard a')]
        .filter((el) => {
          const rect = el.getBoundingClientRect()
          return rect.width > 0 && rect.height > 0 && rect.height < 43.5
        })
        .map((el) => (el.textContent || '').trim().slice(0, 30)),
    )
    expect(small, 'touch targets at ' + width).toEqual([])
    if (process.env.CAPTURE && width !== 320)
      await page.screenshot({path: `test-results/overview-alerts-${width}.png`})
  }
})
