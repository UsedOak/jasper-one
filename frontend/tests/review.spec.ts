import { test, expect, type Page } from '@playwright/test'

test.use({ baseURL: 'https://localhost:18443', ignoreHTTPSErrors: true, hasTouch: true })
test.setTimeout(200000)
const sizes = [
  [390, 844],
  [430, 932],
  [768, 1024],
  [820, 1180],
  [1024, 768],
  [1180, 820],
  [1280, 800],
  [1440, 900],
  [1920, 1080],
  [2560, 1440],
  [3440, 1440],
]
const button = (p: Page, name: string) => p.getByRole('button', { name, exact: true })
async function signIn(page: Page) {
  await page.goto('/')
  await page.getByLabel('Username').fill('operator')
  await page.getByLabel('Password', { exact: true }).fill(process.env.TEST_PASSWORD!)
  await button(page, 'Sign in').click()
  await expect(page.getByText('Recent activity')).toBeVisible()
}
async function seed(page: Page) {
  const { csrf } = await (await page.request.get('/api/session')).json()
  async function post(path: string, data: object) {
    const res = await page.request.post('/api/' + path, {
      data,
      headers: { 'X-CSRFToken': csrf, Referer: 'https://localhost:18443/' },
    })
    expect(res.ok(), await res.text()).toBeTruthy()
    return res.json()
  }
  const ids = []
  for (let i = 0; i < 10; i++) {
    const c = await post('customers', {
      data: {
        name: 'Orchard House ' + i,
        industry: 'Bakery',
        kind: 'Business',
        tags: 'Local, Catering',
        status: 'Client',
      },
    })
    ids.push(c.id)
  }
  const a = await post('equipment', {
    action: 'create',
    customer: ids[0],
    name: 'Front office',
    manufacturer: 'Motorola',
    model: 'Wave',
    placement: 'Front desk',
  })
  return { customer: ids[0], asset: a.id }
}
test('owner review workflows', async ({ page }) => {
  page.setDefaultTimeout(8000)
  await signIn(page)
  const { customer, asset } = await seed(page)
  await button(page, 'Search Jasper One').tap()
  const palette = page.getByRole('dialog', { name: 'Command center' })
  await palette.getByRole('searchbox').fill('Bakery')
  await expect(palette.getByText('Industry: Bakery')).toHaveCount(8)
  await button(page, 'More Customers').tap()
  await expect(palette.getByText('Industry: Bakery')).toHaveCount(10)
  await page.keyboard.press('Escape')
  await page.goto('/customers/' + customer)
  await button(page, 'Edit customer').click()
  const dialog = page.getByRole('dialog')
  await expect(dialog.getByLabel('Find source')).toHaveCount(0)
  await dialog.getByLabel('Acquisition source').selectOption('Existing customer referral')
  await dialog.getByLabel('Source details').fill('Local chamber')
  await dialog.getByLabel('Referring customer (optional)').fill('Orchard House 1')
  await dialog.locator('.joResult').first().tap()
  await button(page, 'Save customer').click()
  await expect(page.getByText('Local chamber')).toBeVisible()
  await page.goto('/customers')
  await page.getByLabel('Acquisition filter').selectOption('Existing customer referral')
  await page.getByLabel('Industry filter').click()
  await page.getByLabel('Search industries').fill('bak')
  await page.locator('.industryMenu button').filter({ hasText: 'Bakery' }).click()
  await page.getByLabel('Tag filter').fill('Local')
  await expect(page.getByLabel('Relationship filter')).toContainText('Client (1)')
  await expect(page.locator('.customerCard')).toHaveCount(1)
  await expect(page.getByLabel('Acquisition filter')).toContainText('Existing customer referral (1)')
  await page.goto('/opportunities?deal=1')
  await page.getByLabel('Find customer').fill('Orchard House 1')
  await page.locator('.joResult').first().tap()
  await button(page, 'Continue').tap()
  await expect(page.getByRole('dialog').locator('[name=stage]')).toBeVisible()
  await button(page, 'Cancel').click()
  await page.goto('/equipment/' + asset)
  await button(page, 'Edit or move').click()
  await expect(page.locator('.inventory')).toHaveCount(0)
  const maker = page.getByLabel('Manufacturer', { exact: true })
  await maker.fill('M')
  await expect(page.getByRole('option', { name: 'Motorola' })).toBeVisible()
  await expect(maker).toHaveValue('M')
  await maker.press('ArrowDown')
  await maker.press('Enter')
  await expect(maker).toHaveValue('Motorola')
  await page.getByLabel('Equipment placement').fill('Room 203')
  await page.locator('[name=reason]').fill('Relocation')
  await page.getByLabel('Equipment type').selectOption('Server')
  await button(page, 'Add drive').tap()
  await button(page, 'Add drive').tap()
  await page.getByLabel('Capacity (GB)').first().fill('512')
  await page.getByLabel('Capacity (GB)').last().fill('2048')
  await page.getByLabel('Equipment type').selectOption('General equipment')
  await expect(page.locator('.inventory')).toHaveCount(0)
  await page.getByLabel('Equipment type').selectOption('Server')
  await expect(page.getByLabel('Capacity (GB)').last()).toHaveValue('2048')
  await button(page, 'Add memory').tap()
  await page.getByLabel('Capacity per module (GB)').fill('16')
  await page.getByLabel('Quantity').fill('2')
  await expect(page.getByText('Total installed memory: 32 GB')).toBeVisible()
  await button(page, 'Add drive').tap()
  await page.getByLabel('Storage capacity unit').last().selectOption('TB')
  await page.getByLabel('Capacity (TB)').fill('2')
  await button(page, 'Save equipment').tap()
  await expect(page.getByText(/Placement · Front desk/)).toBeVisible()
  await page.reload()
  await expect(page.getByText('Capacity (TB) · 2').first()).toBeVisible()
  await expect(page.getByText('Capacity (GB) · 2048').first()).toBeVisible()
  await page.goto('/equipment')
  await page.getByLabel('Search equipment').fill('Room 203')
  await expect(page.getByText('Front office')).toBeVisible()
})
test('fluid workspace sweep and comparable captures', async ({ page }) => {
  async function check(name: string, continuous = true) {
    await page.evaluate(() => document.fonts.ready)
    const steps = continuous
      ? [
          ...Array.from({ length: 63 }, (_, i) => [320 + 50 * i, 900]),
          ...[649, 650, 651, 679, 680, 681, 959, 960, 961, 1079, 1080, 1081].map((w) => [w, 800]),
        ]
      : []
    for (const [width, height] of [...steps, ...sizes]) {
      await page.setViewportSize({ width, height })
      const issue = await page.evaluate(() => {
        const root = document.documentElement
        if (root.scrollWidth > innerWidth + 1) return 'page width ' + root.scrollWidth
        for (const el of document.querySelectorAll<HTMLElement>(
          '.filters select,.eqForm fieldset,.assetSections>section,.suggest,.account,.panel,.tabs,.fmTools,.crm dialog[open] .editorBody',
        )) {
          if (el.clientWidth && el.scrollWidth > el.clientWidth + 3)
            return el.className + ' overflow ' + (el.scrollWidth - el.clientWidth)
        }
        const account = document.querySelector('.account')?.getBoundingClientRect(),
          theme = document.querySelector('.theme')?.getBoundingClientRect()
        if (account && theme && account.top < theme.bottom && account.right > theme.left) {
          const user = document.querySelector('.account>.profileLink')?.getBoundingClientRect()
          if (user && user.right > theme.left) return 'theme overlap'
        }
        const grid = document.querySelector('.assetSections .editPair')
        if (grid) {
          const count = getComputedStyle(grid).gridTemplateColumns.split(' ').length
          if ((innerWidth >= 1024 && count < 2) || (innerWidth <= 430 && count !== 1))
            return 'column count ' + count
        }
        return ''
      })
      expect(issue, name + ' ' + width).toBe('')
      if (
        process.env.CAPTURE &&
        sizes.some(([w, h]) => w === width && height === h) &&
        [390, 820, 1440, 3440].includes(width)
      ) {
        for (const theme of ['light', 'dark'] as const) {
          // Use the same explicit account setting as an operator.
          const toggle = page.getByLabel('Use ' + theme + ' theme')
          if (await toggle.isVisible()) {
            if (await page.locator('dialog[open]').count()) await toggle.dispatchEvent('click')
            else await toggle.click()
          }
          await expect(page.locator('.app.dark')).toHaveCount(theme === 'dark' ? 1 : 0)
          await page.evaluate(() => scrollTo(0, 0))
          await page.screenshot({
            path: 'test-results/qa-review-' + name + '-' + width + '-' + theme + '.png',
            animations: 'disabled',
            fullPage: true,
          })
        }
      }
    }
  }
  await page.goto('/')
  await page.getByLabel('Username').waitFor()
  await check('login')
  await signIn(page)
  await page.keyboard.press('Control+k')
  await page.getByRole('dialog').waitFor()
  await check('command')
  await page.keyboard.press('Escape')
  for (const [name, path] of [
    ['overview', '/'],
    ['directory', '/customers'],
    ['pipeline', '/customers?view=pipeline'],
    ['equipment', '/equipment'],
    ['files', '/files'],
    ['forms', '/forms'],
    ['system', '/system'],
  ]) {
    await page.goto(path)
    await page.locator('h1').first().waitFor()
    if (name === 'equipment') await page.locator('.eqCard').first().waitFor()
    await check(name)
    if (name === 'directory') {
      await button(page, 'New customer').tap()
      await page.getByRole('dialog').waitFor()
      await check('customer-editor')
      await page.keyboard.press('Escape')
      await page.locator('.customerCard').first().click()
      await page.locator('.profile').waitFor()
      await check('customer')
    }
    if (name === 'equipment') {
      await page.locator('.eqCard').first().click()
      await page.locator('.eqHero').waitFor()
      await check('asset')
      await button(page, 'Edit or move').click()
      await page.getByLabel('Equipment type').selectOption('Server')
      await button(page, 'Add processor').click()
      await button(page, 'Add drive').click()
      await check('inventory')
    }
  }
})
