import {test, expect, type Page} from '@playwright/test'

test.use({baseURL: 'https://localhost:18443', ignoreHTTPSErrors: true, hasTouch: true})

async function signIn(page: Page) {
  await page.goto('/')
  await page.getByLabel('Username', {exact: true}).fill('operator')
  await page.getByLabel('Password', {exact: true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button', {name: 'Sign in', exact: true}).click()
  await expect(page.getByRole('heading', {name: 'Overview', exact: true})).toBeVisible()
}

async function readSource(page: Page, path: string) {
  return page.evaluate(async (path) => {
    const id = path.split('/')[2]
    const res = await fetch('/api/service?id=' + id, {cache: 'no-store'})
    return res.json()
  }, path)
}

test('notification center search, pagination, read, dismiss, restore and source safety', async ({
  page,
}) => {
  test.setTimeout(120000)
  await page.setViewportSize({width: 1440, height: 900})
  await signIn(page)
  const nav = page.getByRole('navigation')
  const noticeLink = nav.getByRole('link', {name: /Notifications/})
  await expect(noticeLink).toBeVisible()
  await expect(noticeLink.locator('.unreadCount')).toHaveText('2')
  await noticeLink.click()
  await expect(page).toHaveURL(/\/notifications$/)
  await expect(page.getByRole('heading', {name: 'Notifications', exact: true})).toBeVisible()
  await expect(
    page.getByText('Reading or dismissing a notification does not close work.', {exact: false}),
  ).toBeVisible()
  await expect(page.locator('.noticeCounts')).toContainText('26 notifications')
  await expect(page.locator('.noticeCounts')).toContainText('2 unread')
  await expect(page.locator('.noticeRow')).toHaveCount(24)
  await expect(page.getByText('Page 1 of 2')).toBeVisible()
  await expect(page.locator('.noticeRow').filter({hasText: 'Synthetic resolved record'})).toHaveCount(0)
  await expect(page.locator('.noticeRow').filter({hasText: 'Synthetic dismissed note'})).toHaveCount(0)
  if (process.env.CAPTURE) await page.screenshot({path: 'test-results/notifications-center-1440.png'})

  await page.getByRole('button', {name: 'Next page'}).click()
  await expect(page.getByText('Page 2 of 2')).toBeVisible()
  await expect(page.locator('.noticeRow')).toHaveCount(2)
  await page.getByRole('button', {name: 'Previous page'}).click()
  await expect(page.getByText('Page 1 of 2')).toBeVisible()

  const search = page.getByLabel('Search notifications')
  await search.fill('alpha')
  await expect(page.locator('.noticeRow')).toHaveCount(1)
  const alphaRow = page.locator('.noticeRow').filter({hasText: 'Synthetic unread alpha'})
  await expect(alphaRow).toBeVisible()
  const sourceLink = alphaRow.getByRole('link', {name: /Open service record/})
  await expect(sourceLink).toHaveAttribute('href', /^\/service\//)
  const sourcePath = await sourceLink.getAttribute('href')
  expect(sourcePath).toBeTruthy()
  const before = await readSource(page, sourcePath!)
  expect(before.version).toBeGreaterThan(0)
  expect(before.archived).toBe(false)

  const opener = alphaRow.getByRole('button', {name: /Open notification: Synthetic unread alpha/})
  await opener.click()
  const dialog = page.getByRole('dialog', {name: 'Notification detail'})
  await expect(dialog).toBeVisible()
  await expect(dialog.getByRole('heading', {name: 'Synthetic unread alpha'})).toBeVisible()
  await expect(dialog.getByText('Read', {exact: true}).first()).toBeVisible()
  await expect(dialog.getByText('Unread', {exact: true})).toHaveCount(0)
  await expect(nav.locator('.unreadCount')).toHaveText('1')
  await expect(dialog.getByRole('link', {name: /Open service record/})).toHaveAttribute(
    'href',
    sourcePath!,
  )
  if (process.env.CAPTURE) await page.screenshot({path: 'test-results/notifications-detail-1440.png'})
  await page.keyboard.press('Escape')
  await expect(dialog).toBeHidden()
  await expect(opener).toBeFocused()
  const afterRead = await readSource(page, sourcePath!)
  expect(afterRead.version).toBe(before.version)
  expect(afterRead.status).toBe(before.status)

  await search.fill('beta')
  await expect(page.locator('.noticeRow')).toHaveCount(1)
  const betaRow = page.locator('.noticeRow').filter({hasText: 'Synthetic unread beta'})
  await betaRow.getByRole('button', {name: 'Dismiss'}).click()
  await expect(page.locator('.noticeRow').filter({hasText: 'Synthetic unread beta'})).toHaveCount(0)
  await expect(nav.locator('.unreadCount')).toHaveCount(0)
  const afterDismiss = await readSource(page, sourcePath!)
  expect(afterDismiss.version).toBe(before.version)
  expect(afterDismiss.status).toBe(before.status)

  await page.getByLabel('View').selectOption('dismissed')
  await expect(page.locator('.noticeRow')).toHaveCount(1)
  const dismissedRow = page.locator('.noticeRow').filter({hasText: 'Synthetic unread beta'})
  await expect(dismissedRow).toContainText('Dismissed')
  await dismissedRow.getByRole('button', {name: 'Restore'}).click()
  await expect(page.locator('.noticeRow')).toHaveCount(0)
  await expect(nav.locator('.unreadCount')).toHaveText('1')

  await search.fill('')
  await page.getByLabel('View').selectOption('open')
  await search.fill('beta')
  await expect(page.locator('.noticeRow').filter({hasText: 'Synthetic unread beta'})).toBeVisible()

  await search.fill('')
  await page.getByLabel('View').selectOption('resolved')
  await expect(page.locator('.noticeRow')).toHaveCount(1)
  await expect(page.locator('.noticeRow')).toContainText('Synthetic resolved record')
  await expect(page.locator('.noticeRow')).toContainText('Resolved')
  await expect(page.locator('.noticeRow')).toContainText('Source closed')
  await expect(page.locator('.noticeRow a')).toHaveCount(0)

  await page.getByLabel('View').selectOption('dismissed')
  await expect(page.locator('.noticeRow')).toHaveCount(1)
  await expect(page.locator('.noticeRow')).toContainText('Synthetic dismissed note')
  await expect(page.locator('.noticeRow')).toContainText('Dismissed')

  await page.getByLabel('View').selectOption('unread')
  await expect(page.locator('.noticeRow')).toHaveCount(1)
  await expect(page.locator('.noticeRow')).toContainText('Synthetic unread beta')
  await page.getByRole('button', {name: 'Read all'}).click()
  await expect(nav.locator('.unreadCount')).toHaveCount(0)
  await expect(page.locator('.noticeRow')).toHaveCount(0)
  await expect(page.locator('.noticeEmpty')).toHaveText('No unread notifications.')

  await page.getByLabel('View').selectOption('open')
  await expect(page.locator('.noticeCounts')).toContainText('0 unread')
  await expect(page.locator('.noticeRow')).toHaveCount(24)
  await page.getByLabel('Priority').selectOption('Critical')
  await expect(page.locator('.noticeRow')).toHaveCount(1)
  await expect(page.locator('.noticeRow')).toContainText('Synthetic unread beta')
  await page.getByLabel('Priority').selectOption('')
  await page.getByLabel('Kind').selectOption('overdue')
  await expect(page.locator('.noticeRow')).toHaveCount(1)
  await page.getByLabel('Kind').selectOption('')
  await search.fill('zzzz-no-match')
  await expect(page.locator('.noticeRow')).toHaveCount(0)
  await expect(page.locator('.noticeEmpty')).toHaveText('No notifications match these filters.')
  await search.fill('')

  const afterAll = await readSource(page, sourcePath!)
  expect(afterAll.version).toBe(before.version)
  expect(afterAll.status).toBe(before.status)
  await page.reload()
  await expect(page.getByRole('heading', {name: 'Notifications', exact: true})).toBeVisible()
  await expect(page.locator('.noticeCounts')).toContainText('0 unread')
  await expect(nav.locator('.unreadCount')).toHaveCount(0)
})

test('notification detail respects restricted state, keyboard focus and phone layout', async ({
  page,
}) => {
  test.setTimeout(120000)
  await page.setViewportSize({width: 1440, height: 900})
  await signIn(page)
  const notice = {
    id: '00000000-0000-4000-8000-000000000101',
    kind: 'overdue',
    kindLabel: 'Overdue',
    priority: 'Critical',
    subject: 'Synthetic restricted notice',
    reference: 'PRJ-000777',
    sourceType: 'task',
    sourceId: '00000000-0000-4000-8000-000000000102',
    created: new Date().toISOString(),
    read: true,
    readAt: new Date().toISOString(),
    dismissed: false,
    dismissedAt: null,
    resolved: false,
    resolvedAt: null,
    resolution: '',
    resolutionLabel: '',
    state: 'Ready',
    timing: 'Overdue',
    urgency: 'Critical priority · Overdue',
    reason: 'Customer is Do Not Engage. Review only. Work remains open.',
    nextAction: {
      label: 'Unavailable',
      url: '',
      blocked: true,
      reason: 'Customer is Do Not Engage. Review only. Work remains open.',
    },
    version: 1,
    delivery: {
      summary: 'Failed on 1 device · Queued on 1 device',
      devices: [
        {
          label: 'Synthetic phone',
          status: 'failed',
          statusLabel: 'Failed',
          failure: 'expired',
          failureLabel: 'Expired',
          guidance: 'This subscription expired. Register the device again.',
        },
        {
          label: 'Synthetic laptop',
          status: 'queued',
          statusLabel: 'Queued',
          failure: '',
          failureLabel: '',
          guidance: 'Queued for a later delivery run when permitted by the delivery window.',
        },
      ],
    },
  }
  await page.route('**/api/notifications**', async (route) => {
    const request = route.request()
    const path = new URL(request.url()).pathname
    if (request.method() !== 'GET') return route.continue()
    if (path === '/api/notifications/summary') {
      return route.fulfill({json: {unread: 1, open: 1, urgent: 1}})
    }
    if (path === '/api/notifications') {
      return route.fulfill({
        json: {
          items: [notice],
          page: 1,
          pages: 1,
          total: 1,
          more: false,
          counts: {open: 1, unread: 1, all: 1, resolved: 0, dismissed: 0},
          view: 'open',
        },
      })
    }
    return route.continue()
  })
  await page.goto('/notifications')
  await expect(page.getByRole('heading', {name: 'Notifications', exact: true})).toBeVisible()
  const row = page.locator('.noticeRow').filter({hasText: 'Synthetic restricted notice'})
  await expect(row).toBeVisible()
  await expect(row.locator('a')).toHaveCount(0)
  await expect(row).toContainText('Do Not Engage')
  await expect(row).toContainText('Failed on 1 device · Queued on 1 device')
  const opener = row.getByRole('button', {name: /Open notification: Synthetic restricted notice/})
  const dialog = page.getByRole('dialog', {name: 'Notification detail'})

  for (const [width, height] of [
    [1440, 900],
    [390, 844],
    [320, 640],
  ] as const) {
    await page.setViewportSize({width, height})
    if (width === 390) await page.emulateMedia({colorScheme: 'dark'})
    await opener.click()
    await expect(dialog).toBeVisible()
    await expect(dialog.locator('a')).toHaveCount(0)
    await expect(dialog.getByText('Do Not Engage', {exact: false}).first()).toBeVisible()
    await expect(dialog).toContainText('Synthetic phone')
    await expect(dialog).toContainText('Failed · Expired')
    await expect(dialog).toContainText('This subscription expired. Register the device again.')
    await expect(dialog).toContainText('Queued')
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth - innerWidth),
    ).toBeLessThanOrEqual(2)
    if (width <= 390) {
      const box = await dialog.boundingBox()
      expect(box).not.toBeNull()
      expect(Math.abs(box!.width - width)).toBeLessThanOrEqual(1)
      expect(Math.abs(box!.height - height)).toBeLessThanOrEqual(1)
    }
    const small = await page.evaluate(() =>
      [...document.querySelectorAll<HTMLElement>('.notificationsPage button, .notificationsPage a')]
        .filter((el) => {
          const rect = el.getBoundingClientRect()
          return rect.width > 0 && rect.height > 0 && rect.height < 43.5
        })
        .map((el) => (el.textContent || '').trim().slice(0, 30)),
    )
    expect(small, 'touch targets at ' + width).toEqual([])
    if (process.env.CAPTURE && width !== 320) {
      await page.screenshot({path: `test-results/notifications-detail-${width}.png`})
    }
    await page.keyboard.press('Escape')
    await expect(dialog).toBeHidden()
    await expect(opener).toBeFocused()
  }
})

test('notification center shows error and empty states with retry', async ({page}) => {
  test.setTimeout(60000)
  await page.setViewportSize({width: 1440, height: 900})
  await signIn(page)
  let listMode = 'error'
  await page.route('**/api/notifications**', async (route) => {
    const request = route.request()
    const path = new URL(request.url()).pathname
    if (request.method() !== 'GET') return route.continue()
    if (path === '/api/notifications/summary') {
      return route.fulfill({json: {unread: 0, open: 0, urgent: 0}})
    }
    if (path === '/api/notifications') {
      if (listMode === 'error') {
        return route.fulfill({status: 503, json: {detail: 'Notifications unavailable.'}})
      }
      return route.fulfill({
        json: {
          items: [],
          page: 1,
          pages: 1,
          total: 0,
          more: false,
          counts: {open: 0, unread: 0, all: 0, resolved: 0, dismissed: 0},
          view: 'open',
        },
      })
    }
    return route.continue()
  })
  await page.goto('/notifications')
  await expect(page.getByRole('alert')).toContainText('Notifications unavailable.')
  listMode = 'empty'
  await page.getByRole('button', {name: 'Retry'}).click()
  await expect(page.locator('.noticeEmpty')).toHaveText(
    'No open notifications. New work alerts and reminders appear here.',
  )
})
