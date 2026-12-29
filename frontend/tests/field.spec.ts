import {test, expect, type Page} from '@playwright/test'
import {join} from 'node:path'

test.use({
  baseURL: 'https://localhost:18443',
  ignoreHTTPSErrors: true,
  serviceWorkers: 'allow',
})

const button = (page: Page, name: string) => page.getByRole('button', {name, exact: true})
const label = (page: Page, name: string) => page.getByLabel(name, {exact: true})
const sample = () => join(process.env.SAMPLES!, 'Wave.png')

async function signIn(page: Page) {
  await page.goto('/')
  await label(page, 'Username').fill('operator')
  await label(page, 'Password').fill(process.env.TEST_PASSWORD!)
  await button(page, 'Sign in').click()
  await expect(page.locator('.shell')).toBeVisible()
}

async function newTicket(page: Page, title: string, match = true) {
  await page.goto('/service/new')
  await label(page, 'Issue summary').fill(title)
  await label(page, 'Issue description').fill('Synthetic field work test only')
  await button(page, 'Create ticket').click()
  await expect(page.getByRole('heading', {name: title})).toBeVisible()
  if (match) {
    await button(page, 'Link customer').click()
    await label(page, 'Customer').fill('Service Fixture')
    await page.locator('.joResults button').filter({hasText: 'Service Fixture'}).click()
    await label(page, 'Reason or resolution').fill('Synthetic match')
    await button(page, 'Link customer').click()
    await expect(page.locator('.svc .svcLine').filter({hasText: 'Service Fixture'}).first()).toBeVisible()
  }
  return new URL(page.url()).pathname.split('/').pop()!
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

test('PWA shell cache, manifest and quick field note with photo are retry-safe', async ({page}) => {
  test.setTimeout(90000)
  page.setDefaultTimeout(10000)
  await page.setViewportSize({width: 390, height: 844})
  await signIn(page)

  await expect(page.locator('link[rel="manifest"]')).toHaveAttribute('href', /^\/manifest\.webmanifest\?v=/)
  await expect(page.locator('link[rel="apple-touch-icon"]')).toHaveAttribute('href', /^\/brand\/icon\/180\.png\?v=/)
  await expect(page.locator('meta[name="theme-color"]')).toHaveAttribute('content', '#155de0')

  const sw = await page.request.get('/sw.js')
  expect(sw.status()).toBe(200)
  expect(sw.headers()['cache-control']).toBe('no-cache')
  expect(sw.headers()['content-type']).toContain('javascript')
  expect(sw.headers()['content-security-policy']).toContain("worker-src 'self'")
  const swText = await sw.text()
  expect(swText).toContain('notificationclick')
  expect(swText).toContain('/notifications?focus=')
  expect(swText).toContain('pushsubscriptionchange')

  const manifest = await page.request.get('/manifest.webmanifest')
  expect(manifest.status()).toBe(200)
  expect(manifest.headers()['cache-control']).toBe('no-cache')
  expect(manifest.headers()['content-type']).toContain('application/manifest+json')
  const manifestBody = await manifest.json()
  expect(manifestBody.name).toBe('Jasper One')
  expect(manifestBody.display).toBe('standalone')
  expect(manifestBody.icons.map((icon: {sizes: string; purpose: string}) => icon.sizes + ':' + icon.purpose))
    .toEqual(['192x192:any', '512x512:any', '512x512:maskable'])
  for (const path of ['/icons/icon-192.png', '/icons/icon-512.png', '/icons/maskable-512.png', '/icons/apple-touch-icon.png']) {
    const icon = await page.request.get(path)
    expect(icon.status()).toBe(200)
    expect(icon.headers()['content-type']).toContain('image/png')
    expect((await icon.body()).length).toBeGreaterThan(100)
  }

  await waitForShell(page)
  const cached = await page.evaluate(async () => {
    const keys = await caches.keys()
    const result: string[] = []
    for (const key of keys.filter(item => item.startsWith('jasper-shell-'))) {
      const cache = await caches.open(key)
      for (const request of await cache.keys()) result.push(new URL(request.url).pathname)
    }
    return result
  })
  expect(cached.some(path => path === '/index.html')).toBe(true)
  expect(cached.some(path => path.startsWith('/assets/'))).toBe(true)
  expect(cached.every(path => path === '/index.html' || path === '/manifest.webmanifest'
    || path.startsWith('/assets/') || path.startsWith('/icons/'))).toBe(true)
  expect(cached.some(path => path.startsWith('/api/') || path.includes('download') || path.includes('logo'))).toBe(false)

  const title = 'Synthetic field visit ' + Date.now()
  const id = await newTicket(page, title)
  await button(page, 'Quick note').click()
  const noteDialog = page.getByRole('dialog')
  await expect(noteDialog.getByRole('heading', {name: 'Quick note'})).toBeVisible()
  await expect(noteDialog.locator('input[capture="environment"]')).toHaveCount(1)
  await expect(noteDialog.locator('input[type=file]')).toHaveCount(2)
  await label(page, 'Field note').fill('Synthetic field note one')
  await label(page, 'Choose photos').setInputFiles(sample())
  await expect(noteDialog.locator('.quickPhotos li')).toHaveCount(1)
  await button(page, 'Save note').click()
  await expect(page.locator('.fieldDraft')).toContainText('Saved')
  await expect(page.locator('.fieldDraft')).toContainText('Local note and photo copies are cleared')
  await expect(page.locator('.svcEvent').filter({hasText: 'Synthetic field note one'})).toHaveCount(1)
  await expect(page.getByRole('link', {name: new RegExp('field-tkt-.*\\.png')}).first()).toBeVisible()
  await button(page, 'Clear').click()
  await expect(page.locator('.fieldDraft')).toHaveCount(0)

  await page.reload()
  await expect(page.getByRole('heading', {name: title})).toBeVisible()
  await expect(page.locator('.svcEvent').filter({hasText: 'Synthetic field note one'})).toHaveCount(1)
  expect(new URL(page.url()).pathname).toBe('/service/' + id)
})

test('offline shell keeps local draft and photo across reload, then chooses record and syncs on reconnect', async ({page}) => {
  test.setTimeout(120000)
  page.setDefaultTimeout(12000)
  await page.setViewportSize({width: 390, height: 844})
  await signIn(page)
  const title = 'Synthetic offline target ' + Date.now()
  const id = await newTicket(page, title)
  await waitForShell(page)
  await page.waitForFunction(() => !!localStorage.getItem('jasper.field.accountId'))

  await page.context().setOffline(true)
  await page.reload()
  await expect(page.getByRole('heading', {name: 'Jasper One is offline'})).toBeVisible()
  await button(page, 'New local draft').click()
  const noteDialog = page.getByRole('dialog')
  await label(page, 'Field note').fill('Synthetic offline draft')
  await label(page, 'Choose photos').setInputFiles(sample())
  await button(page, 'Save note').click()
  await expect(page.locator('.offlineDrafts')).toContainText('Synthetic offline draft')
  await expect(page.locator('.offlineDrafts')).toContainText('No Service record selected')
  await expect(page.locator('.offlineDrafts')).toContainText('Draft on this device')
  await expect(page.locator('.offlineDrafts')).toContainText('1 photo saved on this device')

  await page.reload()
  await expect(page.getByRole('heading', {name: 'Jasper One is offline'})).toBeVisible()
  await expect(page.locator('.offlineDrafts')).toContainText('Synthetic offline draft')
  await expect(page.locator('.offlineDrafts')).toContainText('No Service record selected')

  await page.context().setOffline(false)
  await expect(page.locator('.shell')).toBeVisible()
  await page.goto('/service')
  await expect(page.getByRole('link', {name: 'New ticket'})).toBeVisible()
  const panel = page.locator('.fieldDrafts')
  await expect(panel).toContainText('Synthetic offline draft')
  await expect(panel).toContainText('No Service record selected')
  await button(page, 'Choose record').click()
  const picker = page.getByRole('dialog')
  await expect(picker.getByRole('heading', {name: 'Choose a Service record'})).toBeVisible()
  await label(page, 'Search Service records').fill(title)
  await button(page, 'Search').click()
  await picker.locator('.recordResults button').filter({hasText: title}).click()
  await expect(panel.locator('.fieldDraft')).toContainText('Saved', {timeout: 30000})
  await expect(panel.locator('.fieldDraft')).toContainText('Local note and photo copies are cleared')
  await button(page, 'Clear saved and discarded').click()
  await expect(panel.locator('.fieldDraft')).toHaveCount(0)

  await page.goto('/service/' + id)
  await expect(page.locator('.svcEvent').filter({hasText: 'Synthetic offline draft'})).toHaveCount(1)
  await expect(page.getByRole('link', {name: new RegExp('field-tkt-.*\\.png')}).first()).toBeVisible()
})

test('conflict review keeps, adds to latest and discards without silent retry', async ({page}) => {
  test.setTimeout(120000)
  page.setDefaultTimeout(12000)
  await page.setViewportSize({width: 390, height: 844})
  await signIn(page)
  const title = 'Synthetic conflict record ' + Date.now()
  const id = await newTicket(page, title)
  const csrf = await page.evaluate(async () => (await (await fetch('/api/session')).json()).csrf)
  let detail = await page.evaluate(async recordId => {
    const response = await fetch('/api/service?id=' + encodeURIComponent(recordId))
    return response.json()
  }, id)

  await page.context().setOffline(true)
  await button(page, 'Quick note').click()
  await label(page, 'Field note').fill('Synthetic conflict draft')
  await button(page, 'Save note').click()
  const panel = page.locator('.fieldDrafts')
  await expect(panel.locator('.fieldDraft')).toContainText('Pending sync')

  const serverChange = await page.request.post('/api/service', {
    headers: {'X-CSRFToken': csrf, Origin: 'https://localhost:18443', Referer: 'https://localhost:18443/service/' + id},
    data: {action: 'note', id, version: detail.version, reason: 'Synthetic server update'},
  })
  expect(serverChange.status(), await serverChange.text()).toBe(200)

  await page.context().setOffline(false)
  await expect(panel.locator('.fieldDraft')).toContainText('Conflict review', {timeout: 20000})
  await button(page, 'Review conflict').click()
  const dialog = page.getByRole('dialog')
  await expect(dialog.getByRole('heading', {name: 'Review before saving'})).toBeVisible()
  await expect(dialog).toContainText('Synthetic conflict draft')
  await expect(dialog).toContainText('Synthetic server update')
  await button(page, 'Keep draft').click()
  await expect(dialog).not.toBeVisible()
  await expect(panel.locator('.fieldDraft')).toContainText('Conflict review')
  await button(page, 'Review conflict').click()
  await button(page, 'Add to latest version').click()
  await expect(panel.locator('.fieldDraft')).toContainText('Saved', {timeout: 20000})
  await expect(page.locator('.svcEvent').filter({hasText: 'Synthetic conflict draft'})).toHaveCount(1)
  await expect(page.locator('.svcEvent').filter({hasText: 'Synthetic server update'})).toHaveCount(1)
  await button(page, 'Clear saved and discarded').click()

  detail = await page.evaluate(async recordId => {
    const response = await fetch('/api/service?id=' + encodeURIComponent(recordId))
    return response.json()
  }, id)
  await page.context().setOffline(true)
  await button(page, 'Quick note').click()
  await label(page, 'Field note').fill('Synthetic discarded conflict draft')
  await button(page, 'Save note').click()
  await expect(panel.locator('.fieldDraft')).toContainText('Pending sync')
  const secondChange = await page.request.post('/api/service', {
    headers: {'X-CSRFToken': csrf, Origin: 'https://localhost:18443', Referer: 'https://localhost:18443/service/' + id},
    data: {action: 'note', id, version: detail.version, reason: 'Synthetic second server update'},
  })
  expect(secondChange.status(), await secondChange.text()).toBe(200)
  await page.context().setOffline(false)
  await expect(panel.locator('.fieldDraft')).toContainText('Conflict review', {timeout: 20000})
  await button(page, 'Review conflict').click()
  await button(page, 'Discard draft').click()
  await expect(panel.locator('.fieldDraft')).toContainText('Discarded')
  await button(page, 'Clear').click()
  await expect(panel.locator('.fieldDraft')).toHaveCount(0)
  await expect(page.locator('.svcEvent').filter({hasText: 'Synthetic discarded conflict draft'})).toHaveCount(0)
})

test('QR permission fallback, internal share, print and pending draft sign-out cleanup', async ({page}) => {
  test.setTimeout(120000)
  page.setDefaultTimeout(12000)
  await page.setViewportSize({width: 390, height: 844})
  await page.addInitScript(() => {
    Object.defineProperty(navigator.mediaDevices, 'getUserMedia', {
      configurable: true,
      value: async () => {
        throw new DOMException('Permission denied', 'NotAllowedError')
      },
    })
    Object.defineProperty(navigator, 'share', {
      configurable: true,
      value: async (data: {title?: string; url?: string}) => {
        ;(window as unknown as {__shared?: unknown[]}).__shared ??= []
        ;(window as unknown as {__shared: unknown[]}).__shared.push(data)
      },
    })
  })
  await signIn(page)

  await page.goto('/equipment?scan=1')
  await expect(page.getByRole('heading', {name: 'QR identification'})).toBeVisible()
  expect(new URL(page.url()).pathname).toBe('/equipment')
  await button(page, 'Use camera').click()
  await expect(page.getByText('Camera permission was denied. Allow camera access in your browser, or choose an image or enter the QR value.')).toBeVisible()
  await expect(page.getByRole('textbox', {name: 'QR value'})).toBeEnabled()
  await expect(label(page, 'Import QR image')).toBeEnabled()

  const title = 'Synthetic share print record ' + Date.now()
  const id = await newTicket(page, title, false)
  await expect(page.locator('.shareControl')).toBeVisible()
  await button(page, 'Share internal link').click()
  const shared = await page.evaluate(() => (window as unknown as {__shared: {url: string}[]}).__shared)
  expect(shared).toHaveLength(1)
  expect(new URL(shared[0].url).pathname).toBe('/service/' + id)
  expect(new URL(shared[0].url).origin).toBe(new URL(page.url()).origin)

  await page.emulateMedia({media: 'print'})
  expect(await page.locator('.shell > aside').evaluate(node => getComputedStyle(node).display)).toBe('none')
  expect(await page.locator('.shareControl').evaluate(node => getComputedStyle(node).display)).toBe('none')
  expect(await page.locator('.fieldDrafts').evaluateAll(nodes => nodes.every(node => getComputedStyle(node).display === 'none'))).toBe(true)
  expect(await page.getByRole('heading', {name: title}).evaluate(node => getComputedStyle(node).display)).not.toBe('none')
  await page.emulateMedia({media: 'screen'})

  await page.goto('/service')
  await expect(page.getByRole('heading',{name:title})).toBeVisible()
  await expect(page.getByText('No local drafts yet.')).toBeVisible()
  await button(page, 'New field draft').click()
  await label(page, 'Field note').fill('Synthetic unsaved field draft')
  await button(page, 'Save note').click()
  await expect(page.locator('.fieldDraft')).toContainText('Synthetic unsaved field draft')
  await expect(page.locator('.fieldDraft')).toContainText('No Service record selected')

  async function signOut(accept: boolean) {
    const dialogPromise = page.waitForEvent('dialog')
    const click = button(page, 'Sign out').click()
    const dialog = await dialogPromise
    if (accept) await dialog.accept()
    else await dialog.dismiss()
    await click
  }
  await signOut(false)
  await expect(page.getByRole('heading', {name: 'Service'})).toBeVisible()
  await expect(page.locator('.fieldDraft')).toContainText('Synthetic unsaved field draft')

  await signOut(true)
  await expect(label(page, 'Username')).toBeVisible()
  const remaining = await page.evaluate(async () => {
    const drafts = await new Promise<number>((resolve, reject) => {
      const open = indexedDB.open('jasper-field', 1)
      open.onerror = () => reject(open.error)
      open.onsuccess = () => {
        const db = open.result
        if (!db.objectStoreNames.contains('drafts')) return resolve(0)
        const request = db.transaction('drafts', 'readonly').objectStore('drafts').getAll()
        request.onsuccess = () => resolve(request.result.length)
        request.onerror = () => reject(request.error)
      }
    })
    const cacheKeys = (await caches.keys()).filter(key => key.startsWith('jasper-shell-'))
    return {drafts, cacheKeys, active: localStorage.getItem('jasper.field.accountId')}
  })
  expect(remaining.drafts).toBe(0)
  expect(remaining.cacheKeys).toEqual([])
  expect(remaining.active).toBeNull()
})

test('notification focus link keeps target through signed-out sign-in', async ({page}) => {
  test.setTimeout(90000)
  page.setDefaultTimeout(10000)
  await signIn(page)
  const target = await page.evaluate(async () => {
    const response = await fetch('/api/notifications?view=all&q=' + encodeURIComponent('Synthetic queue item 01'))
    const data = await response.json()
    return data.items.find((item: {subject: string}) => item.subject === 'Synthetic queue item 01')
  })
  expect(target?.id).toBeTruthy()
  await button(page, 'Sign out').click()
  await expect(label(page, 'Username')).toBeVisible()
  await page.goto('/notifications?focus=' + target.id)
  await label(page, 'Username').fill('operator')
  await label(page, 'Password').fill(process.env.TEST_PASSWORD!)
  await button(page, 'Sign in').click()
  const dialog = page.getByRole('dialog', {name: 'Notification detail'})
  await expect(dialog.getByRole('heading', {name: 'Synthetic queue item 01'})).toBeVisible()
  expect(new URL(page.url()).searchParams.get('focus')).toBe(target.id)
  await page.getByRole('button', {name: 'Close notification detail'}).click()
  await expect(dialog).not.toBeVisible()
  await expect.poll(() => new URL(page.url()).searchParams.get('focus')).toBeNull()
})
