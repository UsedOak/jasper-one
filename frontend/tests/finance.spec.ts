import { test, expect } from '@playwright/test'
test.use({ baseURL: 'https://localhost:18443', ignoreHTTPSErrors: true, hasTouch: true })
test('private cost, receipt and work survive navigation without invented collections', async ({
  page,
  browserName,
}) => {
  test.setTimeout(100000)
  page.setDefaultTimeout(8000)
  await page.goto('/')
  await page.getByLabel('Username').fill('operator')
  await page.getByLabel('Password', { exact: true }).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByText('Recent activity').waitFor()
  const { csrf } = await (await page.request.get('/api/session')).json()
  const headers = { 'X-CSRFToken': csrf, Referer: 'https://localhost:18443/' }
  const c = await (
    await page.request.post('/api/customers', {
      headers,
      data: { data: { name: 'Synthetic Ledger', kind: 'Business', status: 'Prospect' } },
    })
  ).json()
  const p = await (
    await page.request.post('/api/projects', {
      headers,
      data: {
        action: 'create',
        customer: c.id,
        kind: 'Infrastructure',
        name: 'Ledger lab',
        status: 'Planning',
      },
    })
  ).json()
  await page.goto('/projects/' + p.id)
  const panel = page.locator('section.finance')
  const button = (name: string) => panel.getByRole('button', { name, exact: true })
  const field = (name: string) => panel.locator('[name="' + name + '"]')
  const layout = async (name: string, zoom = false) => {
    if (zoom) await page.evaluate(() => (document.documentElement.style.fontSize = '200%'))
    for (const [width, height] of [
      [320, 760],
      [390, 850],
      [430, 910],
      [440, 910],
      [844, 390],
      [820, 1024],
      [1440, 900],
    ]) {
      await page.setViewportSize({ width, height })
      await expect
        .poll(() => page.evaluate(() => document.documentElement.scrollWidth - innerWidth), {
          message: name + ' ' + width,
        })
        .toBeLessThanOrEqual(2)
      if (process.env.CAPTURE && [390, 1440].includes(width))
        await panel.screenshot({
          path: process.env.CAPTURE + '/' + browserName + '-' + name + '-' + width + '.png',
        })
    }
    if (zoom) await page.evaluate(() => document.documentElement.style.removeProperty('font-size'))
  }
  await expect(panel).toContainText('No hours logged')
  await button('Add expense').click()
  await field('vendor').fill('Synthetic ' + 'W'.repeat(120))
  await field('category').selectOption('Hosting')
  await field('amount').fill('48.00')
  await field('paid').fill('2026-01-15')
  const shares=panel.getByLabel('Share in USD')
  await expect(shares.first()).toHaveValue('48.00')
  await field('amount').fill('52.13')
  await expect(shares.first()).toHaveValue('52.13')
  await shares.first().fill('30')
  await button('Split cost').click()
  await shares.last().fill('12')
  await expect(panel).toContainText('Remaining $10.13')
  await field('amount').fill('48')
  await expect(panel).toContainText('Remaining $6.00')
  await shares.last().fill('18.01')
  await expect(panel).toContainText('Over by $0.01')
  await expect(button('Confirm and save')).toBeDisabled()
  await panel.getByRole('button',{name:'Remove share 2'}).click()
  await button('Full amount').click()
  await field('confirmed').check()
  await layout('expense')
  await button('Confirm and save').click()
  await expect(panel).toContainText('$48.00')
  await button('Expenses').click()
  await panel.getByText('Private receipts (0)').click()
  await panel
    .locator('input[type=file]')
    .setInputFiles({ name: 'receipt.txt', mimeType: 'text/plain', buffer: Buffer.from('Synthetic proof') })
  await button('Save receipt').click()
  await expect(panel.getByText(/Revision 1/)).toBeVisible()
  await button('Summary').click()
  await button('Log time').click()
  await field('day').fill('2026-01-15')
  await field('hours').fill('8')
  await button('Confirm and save').click()
  await expect(panel).toContainText('08:00:00')
  await button('Start timer').click()
  await button('Confirm and save').click()
  await expect(button('Stop timer')).toBeVisible()
  await page.reload()
  await expect(button('Stop timer')).toBeVisible()
  await expect(panel).toContainText('Timer running')
  await layout('project')
  await button('Stop timer').click()
  await expect(button('Start timer')).toBeVisible()
  await page.goto('/reports')
  await page.getByRole('tab', { name: 'Profitability' }).click()
  await panel.getByLabel('Business month').fill('2026-01')
  await expect(panel).toContainText('$48.00')
  await expect(panel).toContainText('Unavailable')
  const theme = page.getByLabel('Use dark theme')
  if (await theme.isVisible()) await theme.click()
  await layout('profitability', true)
  const download = page.waitForEvent('download')
  await button('Download CSV').click()
  expect((await download).suggestedFilename()).toBe('operating-report.csv')
  await button('Add expense').click()
  await expect(panel.getByLabel('Find customer')).toBeVisible()
  await expect(panel.getByLabel('Find website')).toBeVisible()
  await expect(field('vendor')).toHaveCSS('border-top-style','solid')
  await layout('report-expense')
  await panel.getByLabel('Find customer').fill('Synthetic Ledger')
  await panel.locator('.joResults button').first().click()
  await field('vendor').fill('Customer only')
  page.once('dialog', dialog=>dialog.dismiss())
  await page.evaluate(()=>history.back())
  await expect(field('vendor')).toHaveValue('Customer only')
  await field('amount').fill('10.00')
  await field('allowRemainder').check()
  await field('paid').fill('2026-01-15')
  await field('confirmed').check()
  await button('Confirm and save').click()
  await button('Expenses').click()
  await expect(panel.locator('article').filter({hasText:'Customer only'})).toContainText('Synthetic Ledger')
  await button('Add expense').click()
  await panel.getByLabel('Save as draft').check()
  await field('vendor').fill('Separate synthetic')
  await field('amount').fill('12.99')
  let initial=''
  let committed=''
  await page.route('**/api/finance',async route=>{
    const body=route.request().postDataJSON()
    if(body.action!=='expense')return route.continue()
    if(!initial){
      initial=body.intent
      return route.fulfill({status:409,json:{code:'possible_duplicate',detail:'Review match',
        candidates:[{id:'22222222-2222-4222-8222-222222222222',reference:'EXP-MATCH',status:'Draft'}]}})
    }
    expect(body.intent).not.toEqual(initial)
    expect(body.duplicateReason).toEqual('Second site')
    expect(committed).toBe('')
    committed=body.intent
    const response=await route.fetch()
    expect(response.ok()).toBeTruthy()
    await route.abort()
  })
  await button('Save draft').click()
  await expect(panel.getByText(/Open existing draft/)).toBeVisible()
  await expect(field('amount')).toHaveValue('12.99')
  await field('duplicateReason').fill('Second site')
  await layout('duplicate',true)
  await button('Save draft').click()
  await expect.poll(()=>committed).not.toBe('')
  await expect(button('Save draft')).toBeEnabled()
  await field('amount').fill('13.00')
  await button('Save draft').click()
  await expect(panel.getByText(/earlier submission was saved/)).toBeVisible()
  await expect(field('amount')).toHaveValue('13.00')
  page.once('dialog',dialog=>dialog.accept())
  await button('Cancel').click()
  await expect(button('Save draft')).toHaveCount(0)
  await page.getByRole('button',{name:'Sign out',exact:true}).click()
  await expect(page.getByLabel('Username')).toBeVisible()
  await page.goBack()
  await expect(page.getByLabel('Username')).toBeVisible()
  await expect(page.locator('.finance')).toHaveCount(0)
  expect((await page.request.post('/api/finance',{headers,data:{action:'register'}})).status()).toBe(403)
})
