import {test, expect, type Page} from '@playwright/test'

test.use({baseURL: 'https://localhost:18443', ignoreHTTPSErrors: true, hasTouch: true})

async function signIn(page: Page) {
  await page.goto('/')
  await page.getByLabel('Username', {exact: true}).fill('operator')
  await page.getByLabel('Password', {exact: true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button', {name: 'Sign in', exact: true}).click()
  await expect(page.getByRole('heading', {name: 'Overview', exact: true})).toBeVisible()
}

async function restoreDefaults(page: Page) {
  const status = await page.evaluate(async () => {
    const session = await fetch('/api/session', {cache: 'no-store'}).then((result) => result.json())
    const current = await fetch('/api/notifications/preferences', {cache: 'no-store'}).then((result) => result.json())
    const preferences = {
      push_enabled: false,
      categories: {
        task_ready: false,
        reminders: false,
        overdue: false,
        escalations: true,
        service_followups: false,
      },
      priorities: {Critical: true, High: true, Standard: true, Informational: true},
      reminders: [1440, 60],
      quiet_hours: {enabled: false, start: '22:00', end: '07:00'},
      escalations: true,
    }
    const response = await fetch('/api/notifications/preferences', {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-CSRFToken': session.csrf},
      body: JSON.stringify({version: current.version, preferences}),
    })
    return response.status
  })
  expect(status).toBe(200)
}

test('personal notification settings save, reload, validate and adapt on phones', async ({
  page,
}) => {
  test.setTimeout(120000)
  await page.setViewportSize({width: 1440, height: 900})
  await signIn(page)

  const nav = page.getByRole('navigation')
  await nav.getByRole('link', {name: /Notifications/}).click()
  await expect(page.getByRole('heading', {name: 'Notifications', exact: true})).toBeVisible()
  await page.getByRole('link', {name: 'Notification settings', exact: true}).click()
  await expect(page).toHaveURL(/\/notifications\/settings$/)
  await expect(page.getByRole('heading', {name: 'Notification settings', exact: true})).toBeVisible()
  await expect(page.getByText('Quiet hours use', {exact: false})).toBeVisible()

  const push = page.getByRole('checkbox', {name: 'Enable push delivery', exact: true})
  const escalation = page.getByRole('checkbox', {name: 'Receive escalation notifications', exact: true})
  const followups = page.getByRole('checkbox', {name: /^Service follow-ups/})
  const high = page.getByRole('checkbox', {name: 'High priority', exact: true})
  const quiet = page.getByRole('checkbox', {name: 'Enable quiet hours', exact: true})
  const first = page.getByLabel('Reminder offset 1 (minutes before deadline)')
  const second = page.getByLabel('Reminder offset 2 (minutes before deadline)')
  await expect(push).not.toBeChecked()
  await expect(escalation).toBeChecked()
  await expect(followups).not.toBeChecked()
  await expect(high).toBeChecked()
  await expect(quiet).not.toBeChecked()
  await expect(first).toHaveValue('1440')
  await expect(second).toHaveValue('60')
  await expect(page.getByLabel('Quiet start')).toHaveValue('22:00')
  await expect(page.getByLabel('Quiet end')).toHaveValue('07:00')
  if (process.env.CAPTURE) {
    await page.screenshot({path: 'test-results/notification-settings-1440.png'})
  }

  await followups.check()
  await high.uncheck()
  await push.check()
  await quiet.check()
  await page.getByLabel('Quiet start').fill('21:30')
  await page.getByLabel('Quiet end').fill('06:30')
  await second.fill('1440')
  await page.getByRole('button', {name: 'Save notification settings', exact: true}).click()
  await expect(page.getByRole('alert')).toContainText('Choose each reminder offset once.')
  await expect(page.getByRole('status').filter({hasText: 'Notification settings saved.'})).toHaveCount(0)

  await second.fill('30')
  await page.getByLabel('Quiet end').fill('21:30')
  await page.getByRole('button', {name: 'Save notification settings', exact: true}).click()
  await expect(page.getByRole('alert')).toContainText('Quiet hours start and end must differ.')
  await page.getByLabel('Quiet end').fill('06:30')

  await page.getByRole('button', {name: 'Add reminder offset', exact: true}).click()
  const third = page.getByLabel('Reminder offset 3 (minutes before deadline)')
  await expect(third).toHaveValue('15')
  await page.getByRole('button', {name: 'Remove reminder offset 3'}).click()
  await expect(third).toHaveCount(0)
  await expect(page.getByRole('button', {name: 'Add reminder offset', exact: true})).toBeEnabled()

  await page.getByRole('button', {name: 'Save notification settings', exact: true}).click()
  await expect(page.getByRole('status')).toHaveText('Notification settings saved.')
  if (process.env.CAPTURE) {
    await page.screenshot({path: 'test-results/notification-settings-saved-1440.png'})
  }
  await page.reload()
  await expect(page.getByRole('heading', {name: 'Notification settings', exact: true})).toBeVisible()
  await expect(page.getByRole('checkbox', {name: 'Enable push delivery', exact: true})).toBeChecked()
  await expect(page.getByRole('checkbox', {name: /^Service follow-ups/})).toBeChecked()
  await expect(page.getByRole('checkbox', {name: 'High priority', exact: true})).not.toBeChecked()
  await expect(page.getByRole('checkbox', {name: 'Enable quiet hours', exact: true})).toBeChecked()
  await expect(page.getByLabel('Quiet start')).toHaveValue('21:30')
  await expect(page.getByLabel('Quiet end')).toHaveValue('06:30')
  await expect(page.getByLabel('Reminder offset 1 (minutes before deadline)')).toHaveValue('1440')
  await expect(page.getByLabel('Reminder offset 2 (minutes before deadline)')).toHaveValue('30')

  await page.goto('/profile')
  await expect(page.getByRole('heading', {name: 'Your profile', exact: true})).toBeVisible()
  await page.getByRole('link', {name: 'Notification settings', exact: true}).click()
  await expect(page).toHaveURL(/\/notifications\/settings$/)
  await expect(page.getByRole('heading', {name: 'Notification settings', exact: true})).toBeVisible()

  await page.setViewportSize({width: 390, height: 844})
  await expect(page.getByRole('heading', {name: 'Notification settings', exact: true})).toBeVisible()
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  )
  expect(overflow).toBeLessThanOrEqual(1)
  const saveButton = page.getByRole('button', {name: 'Save notification settings', exact: true})
  await saveButton.scrollIntoViewIfNeeded()
  const box = await saveButton.boundingBox()
  expect(box?.height ?? 0).toBeGreaterThanOrEqual(44)
  if (process.env.CAPTURE) {
    await page.screenshot({path: 'test-results/notification-settings-390.png'})
  }

  await restoreDefaults(page)
  await page.reload()
  await expect(page.getByRole('checkbox', {name: 'Enable push delivery', exact: true})).not.toBeChecked()
  await expect(page.getByRole('checkbox', {name: /^Service follow-ups/})).not.toBeChecked()
})
