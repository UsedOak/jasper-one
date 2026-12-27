import {test, expect, type Page} from '@playwright/test'
import {randomBytes} from 'node:crypto'

test.use({baseURL: 'https://localhost:18443', ignoreHTTPSErrors: true, hasTouch: true})

async function signIn(page: Page) {
  await page.goto('/')
  await page.getByLabel('Username', {exact: true}).fill('operator')
  await page.getByLabel('Password', {exact: true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button', {name: 'Sign in', exact: true}).click()
  await expect(page.getByText('Recent activity')).toBeVisible()
}

async function createCustomer(page: Page, name: string) {
  const sessionResponse = await page.request.get('/api/session')
  expect(sessionResponse.ok()).toBeTruthy()
  const session = await sessionResponse.json()
  const response = await page.request.post('/api/customers', {
    headers: {'X-CSRFToken': session.csrf, Referer: 'https://localhost:18443/'},
    data: {data: {name, kind: 'Business', status: 'Prospect'}},
  })
  expect(response.ok()).toBeTruthy()
  return (await response.json()) as {id: string; name: string}
}

test('search screen filters, saved searches, bookmarks, recent items and responsive layout', async ({
  page,
}) => {
  test.setTimeout(120000)
  await page.setViewportSize({width: 1440, height: 900})
  await signIn(page)
  const suffix = randomBytes(4).toString('hex')
  const name = `Quartz Screen ${suffix}`
  const customer = await createCustomer(page, name)
  await page
    .getByRole('navigation')
    .getByRole('link', {name: 'Search', exact: true})
    .click()
  await expect(page.getByRole('heading', {name: 'Search', exact: true})).toBeVisible()
  const recentSection = page.getByRole('region', {name: 'Recent items'})
  const savedSection = page.getByRole('region', {name: 'Saved searches'})
  const bookmarksSection = page.getByRole('region', {name: 'Bookmarks'})
  await expect(recentSection).toBeVisible()
  await expect(savedSection).toBeVisible()
  await expect(bookmarksSection).toBeVisible()

  const input = page.locator('#search-page-q')
  await input.fill(name)
  await input.press('Enter')
  const result = page.locator('.searchResult .searchOpen').filter({hasText: name}).first()
  await expect(result).toBeVisible()
  expect(new URL(page.url()).search).toBe('')
  await page.getByRole('button', {name: `Bookmark ${name}`, exact: true}).click()
  await expect(page.getByRole('status').filter({hasText: 'Bookmark added.'})).toBeVisible()
  await expect(page.locator(".searchResult").getByRole('button', {name: `Remove bookmark ${name}`, exact: true})).toHaveAttribute(
    'aria-pressed',
    'true',
  )
  await result.click()
  await expect(page.locator('.profile h1')).toHaveText(name)
  await page.goto('/search')
  await expect(recentSection.getByRole('link').filter({hasText: name})).toBeVisible()
  await expect(bookmarksSection.getByRole('link').filter({hasText: name})).toBeVisible()

  await input.fill(name)
  await input.press('Enter')
  await expect(result).toBeVisible()
  await page.getByRole('button', {name: 'Save search', exact: true}).click()
  const saveForm = page.locator('.searchSaveForm')
  await expect(saveForm).toBeVisible()
  const savedName = `Saved Quartz ${suffix}`
  await saveForm.getByLabel('Saved search name').fill(savedName)
  await saveForm.getByRole('button', {name: 'Save search', exact: true}).click()
  await expect(page.getByRole('status').filter({hasText: 'Search saved.'})).toBeVisible()
  await page.getByRole('button', {name: 'Clear search and filters', exact: true}).click()
  await expect(savedSection.getByRole('button', {name: `Apply saved search ${savedName}`})).toBeVisible()
  await savedSection.getByRole('button', {name: `Apply saved search ${savedName}`}).click()
  await expect(result).toBeVisible()
  await expect(page.getByRole('status').filter({hasText: `Applied saved search “${savedName}”.`})).toBeVisible()

  await page.getByRole('button', {name: 'Clear search and filters', exact: true}).click()
  await page.getByLabel('Record type').selectOption('Customers')
  await page.getByLabel('Linked customer').fill(name)
  const choice = page.locator('.searchCustomer .joResult').filter({hasText: name}).first()
  await expect(choice).toBeVisible()
  await choice.click()
  await expect(page.locator('.searchResult .searchOpen').filter({hasText: name})).toBeVisible()
  await expect(page.locator('.searchResult')).toHaveCount(1)
  await page.getByRole('button', {name: 'Clear search and filters', exact: true}).click()
  await expect(savedSection).toBeVisible()

  const removal = page.waitForResponse(response =>
    response.url().endsWith('/api/search/library') && response.request().method() === 'POST' &&
    response.request().postDataJSON()?.action === 'unbookmark')
  await bookmarksSection.getByRole('button', {name: `Remove bookmark ${name}`, exact: true}).click()
  expect((await removal).ok()).toBeTruthy()
  await expect(page.getByRole('status').filter({hasText: 'Bookmark removed.'})).toBeVisible()
  await expect(bookmarksSection).toContainText('Use Bookmark on a search result to keep a record here.')
  await page.reload()
  await expect(bookmarksSection).toContainText('Use Bookmark on a search result to keep a record here.')
  await recentSection.getByRole('button', {name: 'Clear recent', exact: true}).click()
  await expect(recentSection).toContainText('Records you open from search results appear here.')

  await input.fill(name)
  await input.press('Enter')
  await expect(result).toBeVisible()
  for (const width of [320, 390, 768, 1440]) {
    await page.setViewportSize({width, height: 900})
    const menu = page.getByRole('button', {name: 'Menu', exact: true})
    if ((await menu.isVisible()) && (await menu.getAttribute('aria-expanded')) === 'false') {
      await menu.click()
    }
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth - innerWidth),
    ).toBeLessThan(3)
    if ((await menu.isVisible()) && (await menu.getAttribute('aria-expanded')) === 'true') {
      await menu.click()
    }
    if (process.env.CAPTURE) {
      await page.screenshot({path: `test-results/search-${width}.png`})
    }
  }
  expect(customer.name).toBe(name)
})

test('search screen shows an error and retries', async ({page}) => {
  test.setTimeout(60000)
  await page.setViewportSize({width: 1440, height: 900})
  await signIn(page)
  let calls = 0
  await page.route('**/api/search', (route) => {
    calls += 1
    if (calls === 1) {
      return route.fulfill({
        status: 503,
        contentType: 'application/json',
        body: JSON.stringify({detail: 'Search unavailable.'}),
      })
    }
    return route.continue()
  })
  await page.goto('/search')
  await page.locator('#search-page-q').fill('ZZZ999NoSearchMatch')
  await page.locator('#search-page-q').press('Enter')
  await expect(page.getByRole('alert')).toContainText('Search unavailable.')
  await page.getByRole('button', {name: 'Retry', exact: true}).click()
  await expect(page.getByText('No matches. Try another name, reference or filter.')).toBeVisible()
})
