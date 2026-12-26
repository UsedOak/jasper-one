import {test, expect, type Page} from '@playwright/test'

test.use({
  baseURL: 'https://localhost:18443',
  ignoreHTTPSErrors: true,
  hasTouch: true,
  serviceWorkers: 'allow',
})

async function signIn(page: Page) {
  await page.goto('/')
  await page.getByLabel('Username', {exact: true}).fill('operator')
  await page.getByLabel('Password', {exact: true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button', {name: 'Sign in', exact: true}).click()
  await expect(page.getByRole('heading', {name: 'Overview', exact: true})).toBeVisible()
}

async function waitForShell(page: Page) {
  await expect.poll(async () => page.evaluate(async () => {
    const keys = await caches.keys()
    for (const key of keys.filter(item => item.startsWith('jasper-shell-'))) {
      const cache = await caches.open(key)
      const rows = await cache.keys()
      if (rows.some(row => new URL(row.url).pathname === '/index.html')) return true
    }
    return false
  }), {timeout: 20000}).toBe(true)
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
    return found.flatMap(el => {
      if (el.closest('details:not([open])') && !el.matches('summary')) return []
      const rect = el.getBoundingClientRect(), style = getComputedStyle(el)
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

test('stage 8.3 APIs use no-store and keep business responses out of browser caches', async ({page, browserName}) => {
  test.setTimeout(120000)
  await page.setViewportSize({width: 1440, height: 900})
  await signIn(page)
  // Playwright WebKit does not register the shell worker on a self-signed dev certificate.
  if (browserName === 'chromium') await waitForShell(page)
  const query = `Stage83 closeout privacy ${Date.now()}`
  const responses = await page.evaluate(async ({query}) => {
    const session = await (await fetch('/api/session')).json()
    const get = async (path: string) => {
      const response = await fetch(path, {cache: 'no-store'})
      const text = await response.text()
      return {path, status: response.status, cache: response.headers.get('cache-control'), text}
    }
    const search = await fetch('/api/search', {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-CSRFToken': session.csrf},
      body: JSON.stringify({q: query}),
    })
    const searchText = await search.text()
    return [
      await get('/api/reports'),
      await get('/api/reports/history'),
      await get('/api/exports/preview?scope=internal&fileFormat=json&includeHistory=1'),
      await get('/api/search/library'),
      {path: '/api/search', status: search.status, cache: search.headers.get('cache-control'), text: searchText},
    ]
  }, {query})
  for (const response of responses) {
    expect(response.cache, response.path).toBe('no-store')
    expect(response.status, response.path).toBe(200)
    expect(response.text, response.path).not.toContain(process.env.TEST_PASSWORD!)
  }

  const searchHeaders = await page.evaluate(async (query) => {
    const session = await (await fetch('/api/session')).json()
    const response = await fetch('/api/search', {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-CSRFToken': session.csrf},
      body: JSON.stringify({q: query}),
    })
    const text = await response.text()
    return {status: response.status, cache: response.headers.get('cache-control'), text}
  }, query)
  expect(searchHeaders.status).toBe(200)
  expect(searchHeaders.cache).toBe('no-store')
  expect(searchHeaders.text).not.toContain(process.env.TEST_PASSWORD!)

  await page.goto('/reports')
  await page.getByRole('tab',{name:'Exports'}).click()
  await expect(page.getByRole('heading', {name: 'Reporting exports', exact: true})).toBeVisible()
  await page.getByRole('button', {name: 'Preview export', exact: true}).click()
  await expect(page.locator('.exportPreview')).toContainText('Internal reporting export')
  await expect(page.locator('.exportPreview')).toContainText('Ready: jasper-one-report-')

  await page.goto('/search')
  const input = page.locator('#search-page-q')
  await input.fill(query)
  await input.press('Enter')
  await expect(page.getByText('No matches. Try another name, reference or filter.')).toBeVisible()
  expect(new URL(page.url()).search).toBe('')
  const stored = await page.evaluate(() => ({
    local: Object.values(localStorage).join('\n'),
    session: Object.values(sessionStorage).join('\n'),
  }))
  expect(stored.local).not.toContain(query)
  expect(stored.session).not.toContain(query)

  const cachesState = await page.evaluate(async () => {
    const keys = await caches.keys()
    const entries: {cache: string; path: string; text: string}[] = []
    for (const key of keys) {
      const cache = await caches.open(key)
      for (const request of await cache.keys()) {
        const path = new URL(request.url).pathname
        const response = await cache.match(request)
        const text = path === '/index.html' ? await response!.text() : ''
        entries.push({cache: key, path, text})
      }
    }
    return {keys, entries}
  })
  if (browserName === 'chromium') expect(cachesState.keys.length).toBeGreaterThan(0)
  expect(cachesState.keys.every(key => key.startsWith('jasper-shell-'))).toBe(true)
  expect(cachesState.entries.every(entry =>
    entry.path === '/index.html' || entry.path === '/manifest.webmanifest'
    || entry.path.startsWith('/assets/') || entry.path.startsWith('/icons/'),
  )).toBe(true)
  expect(cachesState.entries.some(entry =>
    entry.path.startsWith('/api/') || entry.path.includes('download')
    || entry.path.includes('preview') || entry.path.includes('thumb')
    || entry.path.includes('logo') || entry.path === '/reports' || entry.path === '/search',
  )).toBe(false)
  for (const entry of cachesState.entries) {
    expect(entry.text, entry.path).not.toContain(process.env.TEST_PASSWORD!)
    expect(entry.text, entry.path).not.toContain(query)
  }

  for (const path of ['/reports', '/search', '/api/reports', '/api/exports/preview?scope=internal&fileFormat=json']) {
    const response = await page.request.get(path)
    expect(response.status(), path).toBe(200)
    expect(response.headers()['cache-control'], path).toBe('no-store')
  }
})

test('stage 8.3 reports, exports and search stay accessible across widths and themes', async ({page}) => {
  test.setTimeout(180000)
  await page.setViewportSize({width: 1440, height: 900})
  await signIn(page)
  await setTheme(page, 'light')
  const targets = '.historyRange input, .historyRange button, .exportsSection select, .exportsSection input:not([type=checkbox]):not([type=radio]), .exportScopes label, .exportsSection button, .searchPage button, .searchPage select, .searchPage input:not([type=checkbox]):not([type=radio])'
  for (const theme of ['light', 'dark'] as const) {
    await setTheme(page, theme)
    for (const width of [320, 390, 768, 1440]) {
      await page.setViewportSize({width, height: width <= 390 ? 844 : width <= 768 ? 1024 : 900})
      await page.goto('/reports')
      await expect(page.getByRole('heading', {name: 'Reports', exact: true})).toBeVisible()
      await page.getByRole('tab',{name:'History'}).click()
      await expect(page.getByRole('heading', {name: 'Reporting history', exact: true})).toBeVisible()
      await page.getByRole('tab',{name:'Exports'}).click()
      await expect(page.getByRole('heading', {name: 'Reporting exports', exact: true})).toBeVisible()
      await expect(page.locator('input[name=export-scope]:checked')).toBeVisible()
      await expect(page.locator('#export-format')).toBeVisible()
      await expect(page.locator('.exportCheck input')).toBeVisible()
      expect(await page.locator('.exportScopes:not(#export-format) legend').innerText()).toContain('Export scope')
      expect(await page.locator('#export-format legend').innerText()).toContain('Format')
      await expectNoOverflow(page, `reports ${width} ${theme}`)
      await expectTargets(page, targets, `reports ${width} ${theme}`)

      await page.goto('/search')
      await expect(page.getByRole('heading', {name: 'Search', exact: true})).toBeVisible()
      const input = page.locator('#search-page-q')
      await expect(input).toBeVisible()
      await input.fill('Service Fixture')
      await input.press('Enter')
      await expect(page.locator('.searchResult .searchOpen').filter({hasText: 'Service Fixture'}).first()).toBeVisible()
      await expectNoOverflow(page, `search ${width} ${theme}`)
      await expectTargets(page, targets, `search ${width} ${theme}`)
    }
  }
  await setTheme(page, 'light')
  await page.setViewportSize({width: 1440, height: 900})
  await page.goto('/reports')
  await page.getByRole('tab',{name:'Exports'}).click()
  await page.locator('input[name=export-scope]:checked').focus()
  await page.keyboard.press('Tab')
  await expect(page.locator('#export-format input:checked')).toBeFocused()
  await page.keyboard.press('Tab')
  await expect(page.locator('.exportCheck input')).toBeFocused()
})
