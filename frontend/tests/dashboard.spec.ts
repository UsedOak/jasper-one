import {test, expect, type Page} from '@playwright/test'

test.use({baseURL: 'https://localhost:18443', ignoreHTTPSErrors: true, hasTouch: true})

const defaultLayout = {
  widgets: [
    {key: 'actions', visible: true},
    {key: 'opportunities', visible: true},
    {key: 'projects', visible: true},
    {key: 'upcoming', visible: true},
    {key: 'relationships', visible: true},
    {key: 'activity', visible: true},
  ],
  density: 'comfortable',
  favorites: [],
}

async function signIn(page: Page) {
  await page.goto('/')
  await page.getByLabel('Username', {exact: true}).fill('operator')
  await page.getByLabel('Password', {exact: true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button', {name: 'Sign in', exact: true}).click()
  await expect(page.getByRole('heading', {name: 'Overview', exact: true})).toBeVisible()
}

async function saveProfile(
  page: Page,
  overrides: {landing?: string; dashboard?: object},
) {
  return page.evaluate(
    async ({landing, dashboard}) => {
      const session = await (await fetch('/api/session', {cache: 'no-store'})).json()
      const a = session.account
      const form = new FormData()
      form.set('version', String(a.version))
      form.set('display', a.display)
      form.set('email', a.email || '')
      form.set('theme', a.theme)
      form.set('landing', landing ?? a.landing)
      if (dashboard) form.set('dashboard', JSON.stringify(dashboard))
      const res = await fetch('/api/profile', {
        method: 'POST',
        headers: {'X-CSRFToken': session.csrf},
        body: form,
      })
      return res.status
    },
    overrides,
  )
}

test('dashboard layout edits order, visibility, density and favorites without hiding required actions', async ({
  page,
}) => {
  test.setTimeout(120000)
  await page.setViewportSize({width: 1440, height: 900})
  await signIn(page)
  try {
    await expect(page.locator('.overview')).toHaveClass(/density-comfortable/)
    await page.getByRole('button', {name: 'Customize layout'}).click()
    const editor = page.locator('#layout-panel')
    await expect(editor).toBeVisible()
    const actionsBox = editor.getByLabel('Show Action required')
    await expect(actionsBox).toBeChecked()
    await expect(actionsBox).toBeDisabled()
    await editor.getByLabel('Show Relationships').uncheck()
    await editor.getByRole('button', {name: 'Move Upcoming commitments up'}).click()
    await editor.getByRole('button', {name: 'Move Upcoming commitments up'}).click()
    await editor.getByLabel('Dashboard density').selectOption('compact')
    await editor.getByLabel('Favorite Customers').check()
    await editor.getByLabel('Favorite Projects').check()
    const response = page.waitForResponse(
      (res) => res.url().endsWith('/api/profile') && res.request().method() === 'POST',
    )
    await editor.getByRole('button', {name: 'Save layout'}).click()
    expect((await response).status()).toBe(200)
    await expect(editor.getByRole('status')).toHaveText('Layout saved.')
    await expect(page.locator('.overview')).toHaveClass(/density-compact/)
    const favorites = page.getByRole('navigation', {name: 'Favorite destinations'})
    await expect(favorites.getByRole('link', {name: 'Customers'})).toHaveAttribute('href', '/customers')
    await expect(favorites.getByRole('link', {name: 'Projects'})).toHaveAttribute('href', '/projects')
    const headings = await page.locator('.actionBoard > .panel > h2').allTextContents()
    expect(headings).not.toContain('Relationships')
    expect(headings.indexOf('Upcoming commitments')).toBeLessThan(
      headings.indexOf('Active project work'),
    )
    expect(headings).toContain('Equipment and warranty')
    expect(headings).toContain('Recent activity')
    await page.reload()
    await expect(page.getByRole('heading', {name: 'Overview', exact: true})).toBeVisible()
    await expect(page.locator('.overview')).toHaveClass(/density-compact/)
    expect(await page.locator('.actionBoard > .panel > h2').allTextContents()).not.toContain(
      'Relationships',
    )
    await expect(page.getByRole('navigation', {name: 'Favorite destinations'})).toContainText(
      'Customers',
    )
    await page.setViewportSize({width: 390, height: 844})
    await expect(
      page.getByRole('region', {name: 'Required alerts'}),
    ).toHaveCount(0)
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth - innerWidth),
    ).toBeLessThanOrEqual(1)
    await page.getByRole('button', {name: 'Customize layout'}).click()
    const compactEditor = page.locator('#layout-panel')
    expect(
      await page.evaluate(() =>
        [...document.querySelectorAll<HTMLElement>('.layoutPanel label.tick, .layoutPanel button')]
          .filter((el) => {
            const rect = el.getBoundingClientRect()
            return rect.width > 0 && rect.height > 0 && rect.height < 43.5
          })
          .map((el) => (el.textContent || '').trim().slice(0, 30)),
      ),
    ).toEqual([])
    if (process.env.CAPTURE) await page.screenshot({path: 'test-results/layout-390.png'})
    await compactEditor.getByRole('button', {name: 'Reset to defaults'}).click()
    await compactEditor.getByRole('button', {name: 'Save layout'}).click()
    await expect(compactEditor.getByRole('status')).toHaveText('Layout saved.')
    await expect(page.locator('.overview')).toHaveClass(/density-comfortable/)
    await expect(page.getByRole('navigation', {name: 'Favorite destinations'})).toHaveCount(0)
    expect(await page.locator('.actionBoard > .panel > h2').allTextContents()).toContain(
      'Relationships',
    )
  } finally {
    await saveProfile(page, {landing: '/', dashboard: defaultLayout})
  }
})

test('profile shows expanded landing choices and saves dashboard preference', async ({page}) => {
  test.setTimeout(120000)
  await page.setViewportSize({width: 1440, height: 900})
  await signIn(page)
  try {
    await page.getByRole('link', {name: 'Your profile'}).click()
    await expect(page.getByRole('heading', {name: 'Your profile', exact: true})).toBeVisible()
    const landing = page.getByLabel('Start after sign-in')
    const options = await landing.locator('option').allTextContents()
    expect(options).toEqual(
      expect.arrayContaining(['Overview', 'Service', 'Forms', 'Business settings', 'Notifications']),
    )
    await landing.selectOption('/service')
    await page.getByLabel('Dashboard density').selectOption('compact')
    await page.getByLabel('Favorite Service').check()
    await page.getByLabel('Favorite Notifications').check()
    await page.getByLabel('Show Relationships').uncheck()
    await page.getByRole('button', {name: 'Save profile'}).click()
    await expect(page.getByText('Profile saved.')).toBeVisible()
    await page.reload()
    await expect(page.getByRole('heading', {name: 'Your profile', exact: true})).toBeVisible()
    await expect(page.getByLabel('Start after sign-in')).toHaveValue('/service')
    await expect(page.getByLabel('Dashboard density')).toHaveValue('compact')
    await expect(page.getByLabel('Favorite Service')).toBeChecked()
    await expect(page.getByLabel('Favorite Notifications')).toBeChecked()
    await expect(page.getByLabel('Show Relationships')).not.toBeChecked()
    await expect(page.getByLabel('Show Action required')).toBeDisabled()
    if (process.env.CAPTURE)
      await page.screenshot({path: 'test-results/profile-layout-1440.png'})
  } finally {
    await saveProfile(page, {landing: '/', dashboard: defaultLayout})
  }
})
