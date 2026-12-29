import { test, expect } from '@playwright/test'
import { join } from 'node:path'
test.use({ baseURL: 'https://localhost:18443', ignoreHTTPSErrors: true, hasTouch: true })
test('project workflows and exact drive totals', async ({ page }) => {
  test.setTimeout(130000)
  page.setDefaultTimeout(7000)
  const button = (name: string) => page.getByRole('button', { name, exact: true })
  const field = (k: string) => page.locator('[name="' + k + '"]')
  async function sweep(screen: string) {
    for (const width of [...Array.from({ length: 39 }, (_, i) => 320 + i * 80), 390, 820, 1440, 3440]) {
      await page.setViewportSize({ width, height: 900 })
      const issue = await page.evaluate(
        () =>
          [
            document.documentElement,
            ...document.querySelectorAll<HTMLElement>(
              '.projectForm,.projectCard,.projectFields,.projectHero,.repeatLine,.tabs',
            ),
          ].find((x) => x.scrollWidth > x.clientWidth + 3)?.className ?? null,
      )
      expect(issue, screen + ' ' + width).toBeNull()
      if (process.env.CAPTURE && [390, 820, 1440, 3440].includes(width)) {
        for (const theme of ['light', 'dark']) {
          const toggle = page.getByLabel('Use ' + theme + ' theme')
          if (await toggle.isVisible()) await toggle.click()
          await expect(page.locator('.app.dark')).toHaveCount(theme === 'dark' ? 1 : 0)
          await page.screenshot({
            path: 'test-results/qa-stage5-' + screen + '-' + width + '-' + theme + '.png',
            fullPage: true,
            animations: 'disabled',
          })
        }
      }
    }
  }
  await page.goto('/')
  await page.getByLabel('Username').fill('operator')
  await page.getByLabel('Password', { exact: true }).fill(process.env.TEST_PASSWORD!)
  await button('Sign in').click()
  await page.getByText('Recent activity').waitFor()
  const { csrf } = await (await page.request.get('/api/session')).json()
  const r = await page.request.post('/api/customers', {
    data: { data: { name: 'Synthetic Meadow Studio', kind: 'Business', status: 'Prospect' } },
    headers: { 'X-CSRFToken': csrf, Referer: 'https://localhost:18443/' },
  })
  expect(r.ok()).toBeTruthy()
  const c = await r.json()
  await page.getByRole('link', { name: 'New Project' }).click()
  await page.getByLabel('Find customer').fill('Synthetic Meadow')
  await page.locator('.joResult').first().click()
  await field('name').fill('Meadow redesign')
  await field('siteName').fill('Meadow online')
  await field('domain').fill('example.org')
  await field('platformType').selectOption('WordPress')
  await expect(field('subdomain')).toHaveCount(0)
  await field('platformType').selectOption('Other')
  await expect(field('platform')).toBeVisible()
  await field('platformType').selectOption('Static')
  await field('subdomain').fill('meadow')
  await button('Add milestone').click()
  await page.getByLabel('Milestone name').fill('Review mockups')
  await page.getByLabel('Expected date').fill('2026-01-01')
  await sweep('website-form')
  // Hold the detail refetch that follows creation until after the first preview change.
  let release!: () => void
  const held = new Promise<void>((resolve) => { release = resolve })
  let waiting = false
  await page.route('**/api/projects', async (route) => {
    if (waiting || route.request().postDataJSON()?.action !== 'detail') return route.continue()
    const old = await route.fetch()
    waiting = true
    await held
    await route.fulfill({response: old})
  })
  await button('Create project').tap()
  await expect.poll(() => waiting).toBe(true)
  await button('Website').click()
  await button('Publish').click()
  await expect(page.getByText(/Last request/)).toContainText('Blocked')
  const received = page.waitForResponse(r => r.url().endsWith('/api/projects') && r.request().postDataJSON()?.action === 'detail')
  release()
  await received
  await button('Remove Preview').click()
  await expect(page.getByText(/Last request/)).toContainText('remove')
  await expect(button('Test')).toBeDisabled()
  await sweep('website')
  await button('Files & gallery').click()
  await button('Upload or manage customer files').click()
  await page.getByLabel('Choose files').setInputFiles(join(process.env.SAMPLES!, 'Wave.png'))
  await expect(page.locator('.fmQueue strong')).toContainText('1 of 1 saved')
  await button('Choose uploaded files').click()
  await field('node').selectOption({ index: 1 })
  await field('role').selectOption('Screenshot')
  await button('Link revision').click()
  await expect(page.locator('.projectHero img')).toBeVisible()
  await field('role').selectOption('Deliverable')
  await button('Link revision').click()
  await page.getByLabel('Include in handover').check()
  const download = page.waitForEvent('download')
  await button('Download handover (1)').click()
  expect((await download).suggestedFilename()).toContain('-handover.zip')
  await page.goto('/projects?new=1&customer=' + c.id)
  await page.getByLabel('Project type').selectOption('Infrastructure')
  await field('name').fill('Meadow installation')
  await button('Add connection').click()
  for(const side of ['Source','Destination']){
    await page.getByLabel(side+' description if unregistered').fill(side+' device')
    await page.getByLabel(side+' port').fill('LAN 1')
  }
  await button('Add network').click()
  await page.getByLabel('VLAN ID').fill('15')
  await page.getByLabel('Subnet / prefix').fill('192.0.2.0/24')
  await sweep('infrastructure-form')
  await button('Create project').click()
  await expect(page.getByText('VLAN ID · 15')).toBeVisible()
  await button('Equipment').click()
  await button('Register new equipment').click()
  await field('name').fill('Meadow workstation')
  await field('category').selectOption('Desktop computer')
  for (const [amount, unit] of [
    ['1', 'TB'],
    ['500', 'GB'],
    ['4', 'TB'],
    ['256', 'GB'],
  ]) {
    await button('Add drive').click()
    await expect(page.locator('.rawTotal')).toContainText('Incomplete')
    await page.getByLabel('Storage capacity unit').last().selectOption(unit)
    await page
      .getByLabel('Capacity (' + unit + ')', { exact: true })
      .last()
      .fill(amount)
  }
  await expect(page.locator('.rawTotal')).toContainText('5.76 TB')
  await button('Add drive').click()
  await page.getByLabel('Capacity (GB)', { exact: true }).last().fill('244.01')
  await expect(page.locator('.rawTotal')).toContainText('6 TB')
  await button('Remove drive 5').click()
  await expect(page.locator('.rawTotal')).toContainText('5.76 TB')
  await button('Save equipment').tap()
  await page.getByText('Equipment record').click()
  await expect(page.locator('.rawTotal').first()).toContainText('5.76 TB')
  await page
    .getByRole('link', { name: /Meadow installation/ })
    .first()
    .click()
  await button('Edit project').click()
  await field('notes').fill('Internal only')
  await button('Save project').click()
  await expect(page.getByText('Internal only')).toBeVisible()
  await page.goto('/projects')
  await page.getByText('Meadow redesign').waitFor()
  await page.getByLabel('Search projects').fill('nonexistent-project-fixture')
  await expect(page.getByText('No matching projects')).toBeVisible()
  await button('Clear filters').click()
  await expect(page.getByText('Meadow redesign')).toBeVisible()
  await sweep('directory')
  await expect(button('Websites')).toHaveCount(0)
  await page.setViewportSize({width:1440,height:900})
  await page.locator('nav a[href="/websites"]').click()
  await expect(page.getByText('Meadow online')).toBeVisible()
  await page.getByText('Meadow online').click()
  await page.getByRole('link', {name:'Associated projects'}).click()
  await expect(page.getByText('Meadow redesign')).toBeVisible()
  await page.goto('/')
  await expect(page.getByText('Review mockups').first()).toBeVisible()
})

test('Business configuration dry run, navigation and delayed project action',async({page})=>{
  await page.goto('/')
  await page.getByLabel('Username').fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button',{name:'Sign in'}).click()
  await page.getByText('Recent activity').waitFor()
  await page.getByRole('link',{name:'Workflows',exact:true}).click()
  await page.getByRole('button',{name:'New workflow'}).click()
  await page.getByRole('button',{name:'4 · Review',exact:true}).click()
  await page.getByLabel('Existing domain').check()
  await page.getByRole('button',{name:'Run simulation'}).click()
  await expect(page.getByText('Purchase domain · Skipped')).toBeVisible()
  for(let width=390;width<=1740;width+=75){
    await page.setViewportSize({width,height:760})
    expect(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)).toBeLessThan(4)
  }
  await page.evaluate(()=>window.scrollTo(0,document.body.scrollHeight))
  await expect(page.locator('.shell>aside')).toBeInViewport()
  const {csrf}=await (await page.request.get('/api/session')).json()
  const headers={'X-CSRFToken':csrf,Referer:'https://localhost:18443/'}
  const c=await (await page.request.post('/api/customers',{headers,data:{data:{name:'Synthetic Flow Lab',kind:'Business',status:'Prospect'}}})).json()
  const p=await (await page.request.post('/api/projects',{headers,data:{action:'create',customer:c.id,kind:'Infrastructure',name:'Flow lab',status:'Planning'}})).json()
  await page.goto('/projects/'+p.id)
  await expect(page.getByRole('region',{name:'Synthetic project execution'})).toHaveCount(0)
  await expect(page.getByRole('button',{name:'Record event',exact:true})).toHaveCount(0)
  await page.getByRole('button',{name:'Add action',exact:true}).click()
  await page.getByLabel('Action name').fill('Inspect link')
  await page.getByRole('combobox',{name:'Priority',exact:true}).selectOption('Critical')
  await page.getByLabel('Reason or evidence').fill('Fixture')
  await page.locator('.flow').getByRole('button',{name:'Save changes'}).click()
  await expect(page.locator('.workLine')).toContainText('Inspect link')
  await page.reload()
  await page.locator('.workLine').getByRole('button',{name:'Manage'}).click()
  await page.getByRole('combobox',{name:'Action status',exact:true}).selectOption('Waiting')
  await page.getByRole('combobox',{name:'Responsible',exact:true}).selectOption('Customer')
  await page.getByLabel('Reason or evidence').fill('Awaiting confirmation')
  await page.locator('.flow').getByRole('button',{name:'Save changes'}).click()
  await expect(page.locator('.workLine')).toContainText('Waiting · Customer')
  await page.goto('/')
  await expect(page.locator('.actionBoard')).toContainText('Inspect link')
  const waitingRow = page.locator('.actionBoard .actionRow').filter({hasText:'Inspect link'}).first()
  await expect(waitingRow).toContainText('Waiting on Customer.')
  await expect(waitingRow.locator('a')).toHaveCount(0)
})
