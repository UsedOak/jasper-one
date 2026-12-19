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
    } else await label('HTTPS site origin').fill('https://example.test')
    await label(['OAuth client secret', 'Inkvoice API token', 'DocuSeal API key'][i]).fill(secret)
    await label('Reason for change').fill('Synthetic test')
    await label('Current Administrator password').fill(process.env.TEST_PASSWORD!)
    expect(await dialog.evaluate((d) => d.scrollWidth - d.clientWidth)).toBeLessThan(2)
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThan(2)
    await button('Save locally').click()
    await expect(button('Replace ' + name)).toBeVisible()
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
