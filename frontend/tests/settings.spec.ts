import {test, expect} from '@playwright/test'
test.use({baseURL:'https://localhost:18443', ignoreHTTPSErrors:true, hasTouch:true})

for (const [name, width, height, scheme] of [
  ['desktop', 1440, 900, 'light'],
  ['mobile', 390, 844, 'dark'],
] as const) {
  test('Business settings screen ' + name, async ({page}) => {
    test.setTimeout(60000)
    page.setDefaultTimeout(8000)
    const errors: string[] = []
    page.on('pageerror', error => errors.push(error.message))
    await page.setViewportSize({width, height})
    await page.emulateMedia({colorScheme: scheme})
    await page.goto('/business/settings')
    await page.getByLabel('Username', {exact: true}).fill('operator')
    await page.getByLabel('Password', {exact: true}).fill(process.env.TEST_PASSWORD!)
    await page.getByRole('button', {name: 'Sign in'}).click()
    await expect(page.getByRole('heading', {name: 'Business settings', exact: true})).toBeVisible()
    await expect(page.locator('nav a[href="/business/settings"]')).toHaveCount(1)
    const menu = page.locator('.menuToggle button')
    if (await menu.isVisible()) {
      await menu.click()
      await expect(page.getByRole('navigation').getByRole('link', {name: 'Business settings'})).toBeVisible()
      await menu.click()
    }
    const fits = async () =>
      expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThan(3)
    const shot = async (file: string) => {
      if (!process.env.CAPTURE) return
      await page.evaluate(() => document.fonts.ready)
      await page.screenshot({path: `test-results/${file}-${width}.png`, fullPage: true})
    }
    await fits()
    const tabs = page.locator('.settingsTabs button')
    await expect(tabs).toHaveCount(9)
    expect(
      await tabs.evaluateAll(items => items.every(item => item.getBoundingClientRect().height >= 44)),
    ).toBe(true)
    await expect(page.getByLabel('Display name')).toHaveValue('Jasper IT Solutions')
    await shot('settings-business')
    const sections: [string, string[]][] = [
      ['Branding', ['Branding']],
      ['Hours & calendar', ['Hours & calendar']],
      ['Service & pricing defaults', ['Service & pricing defaults']],
      ['Numbering', ['Numbering']],
      ['Categories & tags', ['Categories', 'Tags']],
      ['Typed fields', ['Typed fields']],
      ['Portable configuration', ['Portable configuration']],
      ['History', ['Settings history']],
      ['Business', ['Business details']],
    ]
    for (const [tab, headings] of sections) {
      await page.locator('.settingsTabs button').filter({hasText: new RegExp('^' + tab.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '$')}).click()
      for (const heading of headings) {
        await expect(page.getByRole('heading', {name: heading, exact: true})).toBeVisible()
      }
      await fits()
      if (tab === 'Branding') await expect(page.getByRole('heading', {name: 'Business logo', exact: true})).toBeVisible()
      if (tab === 'Categories & tags') await shot('settings-definitions')
      if (tab === 'Portable configuration') await shot('settings-portable')
      if (tab === 'History') await shot('settings-history')
    }
    const theme = page.locator('.theme button')
    if (await theme.isVisible()) {
      await theme.click()
      await fits()
      await expect(page.getByRole('heading', {name: 'Business settings', exact: true})).toBeVisible()
    }
    await page.getByLabel('Display name').fill('Synthetic Settings Studio')
    await page.getByRole('button', {name: 'Review changes'}).click()
    const review = page.locator('#settings-review')
    await expect(review).toBeVisible()
    await expect(review.getByRole('heading', {name: 'Review settings changes'})).toBeVisible()
    await expect(review.getByText('Synthetic Settings Studio')).toBeVisible()
    await expect(review.getByText('Numbering examples (not reservations)')).toBeVisible()
    await expect(review.getByRole('button', {name: 'Save settings'})).toBeDisabled()
    await fits()
    await shot('settings-review')
    await review.getByRole('button', {name: 'Cancel'}).click()
    await expect(review).toHaveCount(0)
    expect(errors).toEqual([])
  })
}

test('Business settings saves and restores through the review panel', async ({page}) => {
  test.setTimeout(90000)
  page.setDefaultTimeout(9000)
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  await page.setViewportSize({width: 1440, height: 900})
  await page.goto('/business/settings')
  await page.getByLabel('Username', {exact: true}).fill('operator')
  await page.getByLabel('Password', {exact: true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button', {name: 'Sign in'}).click()
  await expect(page.getByRole('heading', {name: 'Business settings', exact: true})).toBeVisible()
  const display = page.getByLabel('Display name')
  await display.fill('Synthetic Settings Studio')
  await page.locator('.settingsTabs button').filter({hasText:/Hours/}).click()
  await page.locator('input[list="settings-timezones"]').fill('America/Los_Angeles')
  await page.getByRole('button', {name: 'Review changes'}).click()
  const review = page.locator('#settings-review')
  await expect(review).toBeVisible()
  await review.getByLabel('Reason for this change').fill('Browser check of the settings save flow')
  await review.getByLabel('I reviewed these changes and confirm this revision').check()
  await review.getByRole('button', {name: 'Save settings'}).click()
  await expect(page.getByText('Settings saved as version 2.')).toBeVisible()
  await expect(page).toHaveTitle(/Synthetic Settings Studio/)
  await page.getByRole('link', {name:'Service',exact:true}).click()
  await page.getByRole('link', {name:'New ticket'}).click()
  await page.getByLabel('Issue summary', {exact:true}).fill('Synthetic timezone trial')
  await page.getByLabel('Issue description', {exact:true}).fill('Synthetic only')
  await page.getByRole('button', {name:'Create ticket'}).click()
  await page.getByRole('button', {name:'Schedule follow-up'}).click()
  await expect(page.getByLabel('Follow-up time (Pacific)')).toBeVisible()
  await page.getByRole('link', {name:'Business settings'}).click()
  await expect(page.getByText('Version 2', {exact: true})).toBeVisible()
  await page.locator('.settingsTabs button').filter({hasText: /^History$/}).click()
  await expect(page.getByRole('heading', {name: 'Settings history', exact: true})).toBeVisible()
  await expect(page.getByText('Browser check of the settings save flow')).toBeVisible()
  await page.getByRole('button', {name: 'Preview restore'}).click()
  const restore = page.locator('#settings-review')
  await expect(restore.getByRole('heading', {name: /Review restore of version 1/})).toBeVisible()
  await restore.getByLabel('Reason for this change').fill('Browser check of the settings restore flow')
  await restore.getByLabel('I reviewed these changes and confirm this revision').check()
  await restore.getByRole('button', {name: 'Restore revision'}).click()
  await expect(page.getByText('Revision restored as version 3.')).toBeVisible()
  await page.locator('.settingsTabs button').filter({hasText: /^Business$/}).click()
  await expect(page.getByLabel('Display name')).toHaveValue('Jasper IT Solutions')
  expect(errors).toEqual([])
})
