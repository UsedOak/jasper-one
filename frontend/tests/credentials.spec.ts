import {test, expect, type Page} from '@playwright/test'

test.use({baseURL: 'https://localhost:18443', ignoreHTTPSErrors: true, hasTouch: true})

const TITLE = 'Synthetic Router Login'
const USERNAME = 'stage84-user-marker-Q7'
const SECRET = 'stage84-secret-marker-Z3!'

async function signIn(page: Page) {
  await page.goto('/')
  await page.getByLabel('Username', {exact: true}).fill('operator')
  await page.getByLabel('Password', {exact: true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button', {name: 'Sign in', exact: true}).click()
  await expect(page.getByRole('heading', {name: 'Overview', exact: true})).toBeVisible()
}

async function expectNoOverflow(page: Page, label: string) {
  const issue = await page.evaluate(() => ({
    doc: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    content: (() => {
      const node = document.querySelector<HTMLElement>('.content')
      return node ? node.scrollWidth - node.clientWidth : 0
    })(),
  }))
  expect(issue.doc, label + ' document').toBeLessThanOrEqual(1)
  expect(issue.content, label + ' content').toBeLessThanOrEqual(1)
}

async function expectTargets(page: Page, selector: string, label: string) {
  const small = await page.evaluate((sel) => {
    const found = [...document.querySelectorAll<HTMLElement>(sel)]
    return found.flatMap((el) => {
      if (el.closest('details:not([open])') && !el.matches('summary')) return []
      const rect = el.getBoundingClientRect()
      const style = getComputedStyle(el)
      if (rect.width <= 0 || rect.height <= 0 || style.visibility === 'hidden' || style.display === 'none') return []
      if (rect.height < 43.5) return [`${el.tagName}.${el.className}:${(el.textContent || '').trim().slice(0, 32)}:${Math.round(rect.height)}`]
      return []
    }).slice(0, 8)
  }, selector)
  expect(small, label).toEqual([])
}

async function setTheme(page: Page, theme: 'light' | 'dark') {
  const dark = await page.locator('.app.dark').count() > 0
  if (dark !== (theme === 'dark')) {
    await page.getByLabel(theme === 'dark' ? 'Use dark theme' : 'Use light theme').click()
    await expect(page.locator('.app.dark')).toHaveCount(theme === 'dark' ? 1 : 0)
  }
}

test('credential vault masks, reveals, copies, archives, locks and keeps values out of browser storage', async ({page}) => {
  test.setTimeout(120000)
  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: {
        writeText: async (text: string) => {
          (window as unknown as {__copied?: string}).__copied = text
        },
      },
    })
  })
  await page.setViewportSize({width: 1440, height: 900})
  await signIn(page)
  const nav = page.getByRole('navigation')
  await expect(nav.getByRole('link', {name: 'Vault', exact: true})).toBeVisible()
  await nav.getByRole('link', {name: 'Vault', exact: true}).click()
  await expect(page.getByRole('heading', {name: 'Credential vault', exact: true})).toBeVisible()
  await expect(page.getByRole('heading', {name: 'Unlock the vault', exact: true})).toBeVisible()

  await page.getByLabel('Confirm password').fill('wrong-synthetic-password')
  await page.getByRole('button', {name: 'Unlock for 3 minutes', exact: true}).click()
  await expect(page.getByRole('alert')).toContainText('Password verification failed.')
  await page.getByLabel('Confirm password').fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button', {name: 'Unlock for 3 minutes', exact: true}).click()
  await expect(page.getByText('Vault unlocked for this session').first()).toBeVisible()

  await page.getByRole('button', {name: 'New credential', exact: true}).click()
  await page.getByLabel('Title', {exact: true}).fill(TITLE)
  await page.getByLabel('Category', {exact: true}).selectOption('Network')
  await page.locator('.credCustomer input[type="search"]').fill('Service Fixture')
  await page.getByRole('button', {name: /Service Fixture/}).first().click()
  await expect(page.getByLabel('Site', {exact: true})).toBeVisible()
  await page.getByLabel('Site', {exact: true}).selectOption({label: 'Service studio'})
  await page.getByLabel('Expiry date', {exact: true}).fill('2027-01-10')
  const rows = page.locator('.credFieldRow')
  await rows.nth(0).getByLabel('Field label', {exact: true}).fill('Username')
  await rows.nth(0).getByLabel('Value', {exact: true}).fill(USERNAME)
  await rows.nth(1).getByLabel('Field label', {exact: true}).fill('Password')
  await rows.nth(1).getByLabel('Value', {exact: true}).fill(SECRET)
  await page.getByRole('button', {name: 'Add field', exact: true}).click()
  await rows.nth(2).getByLabel('Field label', {exact: true}).fill('Billing')
  await rows.nth(2).getByLabel('Field type', {exact: true}).selectOption('billing')
  await rows.nth(2).getByLabel('Value', {exact: true}).fill('•••• 4421')
  await page.getByRole('button', {name: 'Save credential', exact: true}).click()

  const card = page.locator('.credCard').filter({hasText: TITLE})
  await expect(card).toBeVisible()
  await expect(card).toContainText('Service Fixture')
  await expect(card).toContainText('Service studio')
  await expect(card).toContainText('••••••••')
  await expect(card).toContainText('•••• 4421')
  await expect(card).not.toContainText(USERNAME)
  await expect(card).not.toContainText(SECRET)
  expect(await page.content()).not.toContain(USERNAME)
  expect(await page.content()).not.toContain(SECRET)

  const userRow = card.locator('.credField').filter({hasText: 'Username'})
  await userRow.getByRole('button', {name: /^Reveal/}).click()
  await expect(userRow.locator('.credValue')).toHaveText(USERNAME)
  await expect(page.getByRole('status').filter({hasText: 'Revealed Username'})).toBeVisible()
  await userRow.getByRole('button', {name: /^Hide/}).click()
  await expect(card).not.toContainText(USERNAME)

  const passRow = card.locator('.credField').filter({hasText: 'Password'})
  await passRow.getByRole('button', {name: /^Copy/}).click()
  await expect(page.getByRole('status').filter({hasText: 'Copied Password'})).toBeVisible()
  expect(await page.evaluate(() => (window as unknown as {__copied?: string}).__copied)).toBe(SECRET)
  await page.evaluate(() => {
    ;(window as unknown as {__copied?: string}).__copied = ''
  })
  expect(await page.content()).not.toContain(SECRET)

  const billingRow = card.locator('.credField').filter({hasText: 'Masked billing reference'})
  await expect(billingRow.getByRole('button', {name: /^Reveal/})).toHaveCount(0)
  await billingRow.getByRole('button', {name: /^Copy/}).click()
  await expect(page.getByRole('status').filter({hasText: 'Copied Billing'})).toBeVisible()
  expect(await page.evaluate(() => (window as unknown as {__copied?: string}).__copied)).toBe('•••• 4421')

  await card.getByRole('button', {name: /^Archive/}).click()
  await expect(page.locator('.credList[aria-label="Stored credentials"] .credCard').filter({hasText: TITLE})).toHaveCount(0)
  await page.getByLabel('Show archived', {exact: true}).check()
  const archived = page.locator('.credList[aria-label="Archived credentials"] .credCard').filter({hasText: TITLE})
  await expect(archived).toBeVisible()
  await archived.getByRole('button', {name: /^Restore/}).click()
  await expect(archived).toHaveCount(0)
  await page.getByLabel('Show archived', {exact: true}).uncheck()
  await expect(page.locator('.credList[aria-label="Stored credentials"] .credCard').filter({hasText: TITLE})).toBeVisible()

  const stored = await page.evaluate(() => ({
    local: JSON.stringify({...localStorage}),
    session: JSON.stringify({...sessionStorage}),
    url: location.href,
  }))
  expect(JSON.stringify(stored)).not.toContain(SECRET)
  expect(JSON.stringify(stored)).not.toContain(USERNAME)
  const api = await page.evaluate(async () => {
    const session = await (await fetch('/api/session')).json()
    const response = await fetch('/api/credentials', {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-CSRFToken': session.csrf},
      body: JSON.stringify({action: 'list'}),
      cache: 'no-store',
    })
    const text = await response.text()
    return {status: response.status, cache: response.headers.get('cache-control'), text}
  })
  expect(api.status).toBe(200)
  expect(api.cache).toBe('no-store')
  expect(api.text).not.toContain(SECRET)
  expect(api.text).not.toContain(USERNAME)
  const cached = await page.evaluate(async () => {
    const urls: string[] = []
    for (const key of await caches.keys()) {
      const cache = await caches.open(key)
      for (const request of await cache.keys()) urls.push(request.url)
    }
    return urls.join('\n')
  })
  expect(cached).not.toContain('/api/credentials')
  expect(cached).not.toContain(SECRET)

  await page.getByRole('button', {name: 'Lock vault', exact: true}).click()
  await expect(page.getByRole('heading', {name: 'Unlock the vault', exact: true})).toBeVisible()
  expect(await page.content()).not.toContain(SECRET)
  expect(await page.content()).not.toContain(USERNAME)
  const locked = await page.evaluate(async () => {
    const session = await (await fetch('/api/session')).json()
    const response = await fetch('/api/credentials', {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-CSRFToken': session.csrf},
      body: JSON.stringify({action: 'list'}),
      cache: 'no-store',
    })
    return response.status
  })
  expect(locked).toBe(403)
})

test('credential vault stays usable across widths, themes, keyboard and print', async ({page}) => {
  test.setTimeout(120000)
  await page.setViewportSize({width: 1440, height: 900})
  await signIn(page)
  await page.evaluate(async (password) => {
    const session = await (await fetch('/api/session')).json()
    const headers: Record<string, string> = {'Content-Type': 'application/json', 'X-CSRFToken': session.csrf}
    const post = async (body: object) => {
      const response = await fetch('/api/credentials', {method: 'POST', headers, body: JSON.stringify(body)})
      if (!response.ok) throw Error('vault setup failed')
      return response.json()
    }
    await post({action: 'unlock', password})
    const listed = await (await fetch('/api/customers/search?page=1', {
      method: 'POST',
      headers,
      body: JSON.stringify({q: 'Service Fixture'}),
    })).json()
    const customer = listed.items[0].id
    const options = await (await fetch('/api/credentials/options?customer=' + customer)).json()
    await post({
      action: 'create',
      customer,
      location: options.locations[0]?.id || null,
      title: 'Accessibility credential',
      category: 'Account',
      expiry: '2027-03-01',
      fields: [
        {label: 'Username', kind: 'username', value: 'stage84-a11y-user'},
        {label: 'Password', kind: 'password', value: 'stage84-a11y-secret'},
        {label: 'Billing', kind: 'billing', value: '•••• 9900'},
      ],
    })
    await post({action: 'lock'})
  }, process.env.TEST_PASSWORD!)
  await page.goto('/vault')
  await expect(page.getByRole('heading', {name: 'Unlock the vault', exact: true})).toBeVisible()
  await page.getByLabel('Confirm password').fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button', {name: 'Unlock for 3 minutes', exact: true}).click()
  await expect(page.locator('.credCard').filter({hasText: 'Accessibility credential'}).first()).toBeVisible()

  await setTheme(page, 'dark')
  await setTheme(page, 'light')
  for (const theme of ['light', 'dark'] as const) {
    await setTheme(page, theme)
    for (const width of [1440, 768, 390, 320]) {
      await page.setViewportSize({width, height: 900})
      await expectNoOverflow(page, `${theme}-${width}`)
      await expectTargets(page, '.credentialsPage button, .credentialsPage input:not([type="checkbox"]), .credentialsPage select', `${theme}-${width}`)
    }
  }
  await page.setViewportSize({width: 390, height: 900})
  await page.getByRole('button', {name: 'New credential', exact: true}).click()
  await expectNoOverflow(page, 'form-390')
  await expectTargets(page, '.credentialsPage button, .credentialsPage input:not([type="checkbox"]), .credentialsPage select', 'form-390')
  await page.getByLabel('Title', {exact: true}).focus()
  await page.keyboard.press('Tab')
  await expect(page.locator('#cred-category')).toBeFocused()
  await page.keyboard.press('Tab')
  await expect(page.locator('.credCustomer input[type="search"]')).toBeFocused()
  await page.getByRole('button', {name: 'Cancel', exact: true}).click()

  await page.emulateMedia({media: 'print'})
  await expect(page.locator('.credentialsPage')).toBeHidden()
  await page.emulateMedia({media: 'screen'})
  await expect(page.locator('.credentialsPage')).toBeVisible()
  await page.getByRole('button', {name: 'Lock vault', exact: true}).click()
  await expect(page.getByRole('heading', {name: 'Unlock the vault', exact: true})).toBeVisible()
})
