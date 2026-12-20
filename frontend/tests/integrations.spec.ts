import { test, expect } from '@playwright/test'
import { randomBytes } from 'node:crypto'
test.use({ baseURL: 'https://localhost:18443', ignoreHTTPSErrors: true, hasTouch: true })

test('Administrator can stage and clear encrypted profiles without connecting', async ({ page }) => {
  test.setTimeout(60000)
  const outside: string[] = []
  await page.route('**/*', (route) => {
    const url = new URL(route.request().url())
    if (url.hostname !== 'localhost') {
      outside.push(url.hostname)
      return route.abort()
    }
    return route.continue()
  })
  const button = (name: string) => page.getByRole('button', { name, exact: true })
  const label = (name: string) => page.getByLabel(name, { exact: true })
  await page.goto('/')
  await label('Username').fill('operator')
  await label('Password').fill(process.env.TEST_PASSWORD!)
  await button('Sign in').click()
  await page.getByText('Recent activity').waitFor()
  await page.goto('/admin')
  await page.getByRole('link', { name: 'Integrations', exact: true }).click()
  for (const [i, name] of ['Gmail', 'Inkvoice', 'DocuSeal'].entries()) {
    await page.emulateMedia({ colorScheme: i === 1 ? 'dark' : 'light' })
    await page.setViewportSize({ width: [320, 820, 1440][i], height: 890 })
    await button('Set up ' + name).click()
    const dialog = page.getByRole('dialog')
    await expect(dialog).toBeVisible()
    const secret = randomBytes(24).toString('hex')
    if (i === 0) {
      await label('Test mailbox').fill('synthetic@fixture.test')
      await label('OAuth client ID').fill(randomBytes(12).toString('hex'))
    } else
      await expect(label('HTTPS site origin')).toHaveValue(
        i === 1 ? 'https://billing.jasperitfl.com' : 'https://sign.jasperitfl.com',
      )
    await label(['OAuth client secret', 'Inkvoice API token', 'DocuSeal API key'][i]).fill(secret)
    await label('Reason for change').fill('Synthetic test')
    await label('Current Administrator password').fill(process.env.TEST_PASSWORD!)
    expect(await dialog.evaluate((d) => d.scrollWidth - d.clientWidth)).toBeLessThan(2)
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThan(2)
    await button('Save locally').click()
    await expect(button('Replace ' + name)).toBeVisible()
    if (i > 0) {
      await button('Connect ' + name).click()
      await expect(dialog).toContainText('No business records')
      await button('Cancel').click()
    }
    await page.reload()
    await button('Replace ' + name).click()
    await expect(
      label(['OAuth client secret', 'Inkvoice API token', 'DocuSeal API key'][i]),
    ).toHaveValue('')
    await page.keyboard.press('Escape')
    await expect(dialog).toBeHidden()
    expect(
      await page.evaluate((s) => JSON.stringify([localStorage, sessionStorage]).includes(s), secret),
    ).toBe(false)
    await button('Clear ' + name).click()
    await label('Reason for change').fill('Fixture complete')
    await label('Current Administrator password').fill(process.env.TEST_PASSWORD!)
    await button('Clear local settings').click()
    await expect(button('Set up ' + name)).toBeVisible()
  }
  expect(outside).toEqual([])
})

test('Review a message without exposing its body or sending mail', async ({ page }) => {
  const button = (name: string) => page.getByRole('button', { name, exact: true })
  await page.goto('/')
  await page.getByLabel('Username', { exact: true }).fill('operator')
  await page.getByLabel('Password', { exact: true }).fill(process.env.TEST_PASSWORD!)
  await button('Sign in').click()
  await page.getByText('Recent activity').waitFor()
  await page.setViewportSize({ width: 375, height: 820 })
  await page.goto('/service?inbox=open')
  await expect(page.getByText(/Fixture correspondence/)).toBeVisible()
  await expect(page.getByText('Private', { exact: true })).toHaveCount(0)
  await button('Dismiss').click()
  await page.getByLabel('Reason to dismiss this message').fill('No association')
  await button('Save review').click()
  await expect(page.getByText(/No correspondence in this queue/)).toBeVisible()
  await button('Dismissed').click()
  await button('Reopen').click()
  await page.getByLabel('Reason to reopen this message').fill('Check relationship')
  await button('Save review').click()
  await expect(page.getByText('Review saved.')).toBeVisible()
  await button('Needs review').click()
  await button('Link customer').click()
  await page.getByPlaceholder('Find a customer by name').fill('Service Fixture')
  await page
    .getByRole('button', { name: /Service Fixture/ })
    .first()
    .click()
  await page.getByLabel('Reason to link this message').fill('Confirmed test sender')
  await button('Save review').click()
  await expect(page.getByText('Review saved.')).toBeVisible()
  await button('Linked').click()
  await expect(page.getByText('Linked to Service Fixture')).toBeVisible()
  const row = (await (await page.request.get('/api/inbox?group=linked')).json()).items.find(
    (item: { title: string }) => item.title.includes('Fixture correspondence'),
  )
  const customers = await (await page.request.get('/api/customers?q=Service%20Fixture')).json()
  const customer = customers.items.find((item: { name: string }) => item.name === 'Service Fixture')
  await page.goto('/customers/' + customer.id)
  await expect(page.getByText('Email linked', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Activity', exact: true }).click()
  await expect(page.getByText(/Fixture correspondence/)).toHaveCount(0)
  await page.getByRole('link', { name: 'View correspondence' }).click()
  await expect(page).toHaveURL(new RegExp('message=' + row.id))
  await page.getByRole("link", {name: "Customer correspondence"}).click()
  await expect(page.getByRole("heading", {name: "Customer correspondence"})).toBeVisible()
  await page.getByRole("link", {name: "View conversation"}).click()
  await expect(page.getByRole("heading", {name: "Conversation",exact:true})).toBeVisible()
  await expect(page.getByText(/Fixture correspondence/)).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThan(2)
})

test('Google return strips the query and uses the signed-in session', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('Username', { exact: true }).fill('operator')
  await page.getByLabel('Password', { exact: true }).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await page.getByText('Recent activity').waitFor()
  let posted = false
  await page.route('**/api/admin/integrations', async (route) => {
    if (route.request().method() !== 'POST') return route.continue()
    posted =
      route.request().postDataJSON().action === 'callback' && !!route.request().headers()['x-csrftoken']
    await route.fulfill({ json: { verified: 'fixture' } })
  })
  await page.goto('/oauth/google?state=fixture&code=fixture')
  await expect(page).toHaveURL(/integrations\?consent=complete$/)
  expect(posted).toBe(true)
})

test('Gmail renewal and client switching preserve the existing setup until confirmed', async ({
  page,
}) => {
  await page.goto('/')
  await page.getByLabel('Username', { exact: true }).fill('operator')
  await page.getByLabel('Password', { exact: true }).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await page.getByText('Recent activity').waitFor()
  let changes = 0
  await page.route('**/api/admin/integrations', async (route) => {
    if (route.request().method() !== 'GET') changes++
    await route.fulfill({
      json: [
        {
          provider: 'gmail',
          saved: true,
          verified: new Date().toISOString(),
          authorized: true,
          readable: true,
          version: 4,
          origin: new URL('/oauth/google', page.url()).href,
        },
      ],
    })
  })
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/admin/integrations')
  await page.getByRole('button', { name: 'Enable automatic sync' }).click()
  await expect(page.getByRole('dialog')).toContainText('synthetic data')
  await page.getByRole('dialog').getByText('Cancel').click()
  await page.getByText('Keep Gmail connected').click()
  await page.getByRole('button', { name: 'Renew Gmail consent' }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog).toContainText('read-only access')
  await dialog.getByText('Cancel').click()
  await page.getByRole('button', { name: 'Switch Google client' }).click()
  await expect(dialog.getByLabel('New OAuth client ID')).toHaveValue('')
  await expect(dialog.getByLabel('New OAuth client secret')).toHaveAttribute('type', 'password')
  await expect(dialog.getByLabel('Test mailbox')).toHaveCount(0)
  await dialog.getByText('Cancel').click()
  expect(changes).toBe(0)
})
