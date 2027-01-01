import { test, expect } from '@playwright/test'
import { randomBytes } from 'node:crypto'
test.use({ baseURL: 'https://localhost:18443', ignoreHTTPSErrors: true, hasTouch: true })

test('Administrator can stage and clear encrypted profiles without connecting', async ({
  page,
}) => {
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
    if(i>0){
      await expect(page.getByRole('article').filter({has:page.getByRole('heading',{name,exact:true})})).toContainText('Address required')
      await expect(button('Set up '+name)).toHaveCount(0)
      await page.getByRole('link',{name:'Configure '+name+' address'}).click()
      await button('Configure '+name).click()
      const host=i===1?'billing.example.test':'sign.example.test'
      await page.getByLabel(name+' hostname').fill(host)
      await button('Review address').click()
      await button('Apply change').click()
      await expect(page.getByText('https://'+host,{exact:true})).toBeVisible()
      await page.goto('/admin/integrations')
    }
    await button('Set up ' + name).click()
    const dialog = page.getByRole('dialog')
    await expect(dialog).toBeVisible()
    const secret = randomBytes(24).toString('hex')
    if (i === 0) {
      await label('Test mailbox').fill('synthetic@fixture.test')
      await label('OAuth client ID').fill(randomBytes(12).toString('hex'))
    } else
      await expect(label('HTTPS site origin')).toHaveValue(
        i === 1 ? 'https://billing.example.test' : 'https://sign.example.test',
      )
    await label(['OAuth client secret', 'Inkvoice API token', 'DocuSeal API key'][i]).fill(secret)
    await label('Reason for change (optional)').fill('Synthetic test')
    await label('Current Administrator password').fill(process.env.TEST_PASSWORD!)
    expect(await dialog.evaluate((d) => d.scrollWidth - d.clientWidth)).toBeLessThan(2)
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth - innerWidth),
    ).toBeLessThan(2)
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
      await page.evaluate(
        (s) => JSON.stringify([localStorage, sessionStorage]).includes(s),
        secret,
      ),
    ).toBe(false)
    await button('Clear ' + name).click()
    await label('Reason for change (optional)').fill('Fixture complete')
    await label('Current Administrator password').fill(process.env.TEST_PASSWORD!)
    await button('Clear local settings').click()
    await expect(button('Set up ' + name)).toBeVisible()
    if(i>0){
      await page.goto('/admin/network')
      await button('Edit '+name).click()
      await button('Remove address').click()
      await button('Apply change').click()
      await expect(button('Configure '+name)).toBeVisible()
      await page.goto('/admin/integrations')
      await expect(page.getByRole('link',{name:'Configure '+name+' address'})).toBeVisible()
    }
  }
  expect(outside).toEqual([])
})

test('Review a message and read its text only inside the conversation', async ({ page }) => {
  const button = (name: string) => page.getByRole('button', { name, exact: true })
  await page.goto('/')
  await page.getByLabel('Username', { exact: true }).fill('operator')
  await page.getByLabel('Password', { exact: true }).fill(process.env.TEST_PASSWORD!)
  await button('Sign in').click()
  await page.getByText('Recent activity').waitFor()
  await page.setViewportSize({ width: 375, height: 820 })
  await page.goto('/service?inbox=open')
  await expect(page).toHaveURL(/\/correspondence\?inbox=open$/)
  await expect(page.getByText(/Fixture correspondence/)).toBeVisible()
  await expect(page.getByText('Private', { exact: true })).toHaveCount(0)
  const conversation = page.getByRole('link', {name:'View conversation'})
  await conversation.click()
  await expect(page.getByRole('region',{name:'Message',exact:true})).toHaveText('Private')
  await expect(conversation).toHaveCount(0)
  if(process.env.MAIL_CAPTURE) await page.screenshot({path:process.env.MAIL_CAPTURE+'/thread.png'})
  await button('Back to Needs review').click()
  await expect(conversation).toBeVisible()
  await expect(page.getByText('Private', {exact:true})).toHaveCount(0)
  await button("Create opportunity").click()
  await expect(page.getByLabel("Opportunity name")).toBeVisible()
  if(process.env.MAIL_CAPTURE) await page.screenshot({path:process.env.MAIL_CAPTURE+"/phone.png",fullPage:true})
  await button("Cancel").click()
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
  await page.route('**/api/customer-sync/*', async (route) => {
    if (route.request().method() === 'POST') {
      expect(route.request().postDataJSON().role).toBe('Buyer')
      return route.fulfill({
        json: { role: 'Buyer', name: 'Alex Example', email: 'buyer@example.test' },
      })
    }
    return route.fulfill({
      json: {
        enabled: true,
        version: 1,
        roles: ['Buyer'],
        recipients: [{ id: 'p', name: 'Alex Example', email: 'buyer@example.test' }],
        job: null,
      },
    })
  })
  await page.goto('/customers/' + customer.id)
  await page.getByText('Prepare DocuSeal recipient').click()
  await page.getByRole('combobox', { name: 'Template role' }).selectOption('Buyer')
  await page.getByRole('button', { name: 'Preview recipient' }).click()
  await expect(page.locator('.customerSync output')).toContainText('Alex Example')
  for (const width of [320, 768, 1440]) {
    await page.setViewportSize({ width, height: 900 })
    expect(
      await page.locator('.customerSync').evaluate((el) => el.scrollWidth - el.clientWidth),
    ).toBeLessThan(3)
  }
  await expect(page.getByText('Email linked', { exact: true })).toBeVisible()
  await page.getByRole('group', {name:'Record sections', exact:true}).waitFor()
  if (await page.getByRole('button', {name:'More sections'}).isVisible()) await page.getByRole('button', {name:'More sections'}).click()
  await page.getByRole('button', { name: 'Activity', exact: true }).click()
  await expect(page.getByText(/Fixture correspondence/)).toHaveCount(0)
  await page.getByRole('link', { name: 'View correspondence' }).click()
  await expect(page).toHaveURL(new RegExp('message=' + row.id))
  await page.getByRole('link', { name: 'Customer correspondence' }).click()
  await expect(page.getByRole('heading', { name: 'Customer correspondence' })).toBeVisible()
  await page.getByRole('link', { name: 'View conversation' }).click()
  await expect(page.getByRole('heading', { name: 'Conversation', exact: true })).toBeVisible()
  await expect(page.getByText(/Fixture correspondence/)).toBeVisible()
  await expect(page.getByRole('region',{name:'Message',exact:true})).toHaveText('Private')
  await button('Create opportunity').click()
  await page.getByLabel('Opportunity name').fill('Website inquiry from mail')
  await button('Save new inquiry').click()
  await expect(page.getByRole('heading',{name:'Website inquiry from mail',exact:true})).toBeVisible()
  await page.setViewportSize({width:1440,height:900})
  await page.locator('nav a[href="/correspondence"]').click()
  await button('Linked').click()
  await expect(page.getByRole('link',{name:'Open opportunity'})).toBeVisible()
  await page.setViewportSize({width:375,height:820})
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThan(
    2,
  )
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
      route.request().postDataJSON().action === 'callback' &&
      !!route.request().headers()['x-csrftoken']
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
  await expect(page.getByRole('dialog')).toContainText('fictional data')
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

test('Fictional provider links stay scoped to the opportunity', async ({ page, browserName }) => {
  const withTemplate = browserName === 'chromium'
  await page.goto('/service')
  await page.getByLabel('Username', { exact: true }).fill('operator')
  await page.getByLabel('Password', { exact: true }).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByLabel('Find service records').fill('Synthetic site project')
  await page.getByLabel('Find service records').press('Enter')
  await page.locator('.svcCard').filter({ hasText: 'Synthetic site project' }).click()
  await page.getByRole('link', { name: 'Open opportunity' }).click()
  const panel = page.locator('.providerLinks').first()
  await panel.locator('summary').click()
  await expect(panel).toContainText('No linked records yet')
  await panel.locator('summary').click()
  const actions: string[] = []
  await page.route('**/api/provider-links/opportunity/*', async (route) => {
    const request = route.request()
    if (request.method() === 'POST') {
      const data = request.postDataJSON()
      actions.push(data.action)
      expect(data.reason).toBe('Synthetic check')
      if (data.action === 'review') expect(data.candidate).toBe('candidate')
      if (data.action === 'synthetic') {
        expect(data.revision).toBe('fixture-version')
        expect(data.template).toBe(withTemplate ? 'example-plan' : undefined)
      }
    }
    await route.fulfill({
      json: {
        templates: withTemplate ? [{id:'example-plan',name:'Planning',platform:'Infrastructure',version:2,percent:25}] : null,
        activation: actions.length === 1 ? 'fixture-version' : null,
        syntheticProject: actions.includes('synthetic') ? 'test-id' : null,
        trial: 'Drafts recorded. Waiting for quote acceptance.',
        providers: ['inkvoice', 'docuseal'],
        discovery: ['inkvoice', 'docuseal'],
        candidates: actions.length
          ? []
          : [
              {
                id: 'agreement',
                provider: 'docuseal',
                kind: 'submission',
                title: 'Agreement · Example',
                documents: ['Studio scope of work.pdf'],
                purposes: ['agreement', 'coverage'],
              },
              {
                id: 'candidate',
                provider: 'inkvoice',
                purposes: ['invoice', 'deposit', 'balance'],
                why: 'Check the exact opportunity title.',
                kind: 'invoice',
                title: 'Invoice INV-1 · Studio · USD 200',
              },
            ],
        items:
          actions.length && actions.at(-1) !== 'unlink'
            ? [
                {
                  id: 'fixture',
                  version: 1,
                  provider: 'inkvoice',
                  payments: ['USD 100.00'],
                  purpose: 'deposit',
                  valid: true,
                  history: [
                    {
                      at: new Date().toISOString(),
                      action: 'sync.observed',
                      state: 'partially_paid',
                      detail: 'USD 100.00 applied of 200.00',
                    },
                  ],
                  key: 'a'.repeat(32),
                  enabled: true,
                  checked: new Date().toISOString(),
                  state: 'partially_paid',
                  detail: 'USD 100.00 applied of 200.00',
                },
              ]
            : [],
      },
    })
  })
  await page.reload()
  await panel.locator('summary').click()
  await panel.getByText(/Review unmatched DocuSeal agreements/).click()
  await panel.getByLabel('Unmatched DocuSeal document').selectOption('agreement')
  await expect(panel.getByText('Studio scope of work.pdf')).toBeVisible()
  await panel.getByRole('combobox', { name: 'Document type' }).selectOption('scope')
  await expect(panel.getByLabel('DocuSeal purpose').locator('option')).toHaveText([
    'Agreement',
    'Service coverage',
  ])
  await expect(panel.getByLabel('Unmatched DocuSeal document').locator('option')).toHaveCount(2)
  await panel.getByRole('button', { name: 'Cancel' }).click()
  await panel.getByText(/Review unmatched Inkvoice billing records/).click()
  await expect(panel.getByLabel('Unmatched Inkvoice document').locator('option')).toHaveCount(2)
  await panel.getByLabel('Unmatched Inkvoice document').selectOption('candidate')
  await expect(panel.getByLabel('Inkvoice purpose').locator('option')).toHaveText([
    'Invoice',
    'Deposit invoice',
    'Balance invoice',
  ])
  await expect(panel.getByText('Check the exact opportunity title.')).toBeVisible()
  await page.setViewportSize({ width: 1440, height: 900 })
  await expect.poll(() => panel.evaluate((el) => el.clientWidth)).toBeGreaterThan(600)
  await panel.getByLabel('Inkvoice purpose').selectOption('deposit')
  for (const name of ['Confirm match', 'Queue check', 'Confirm unlink']) {
    if (name === 'Queue check') {
      const progress = panel.getByRole('region', { name: 'Opportunity progress' })
      await expect(progress).toContainText('Tracking only')
      for (const width of [320, 768, 1024, 1440]) {
        await page.setViewportSize({ width, height: 900 })
        await expect(progress.getByRole('status')).toContainText('Drafts recorded')
        await expect.poll(() => progress.evaluate((el) => el.scrollWidth <= el.clientWidth)).toBe(true)
      }
      await expect(progress.locator('dd')).toHaveText(['Not linked', 'Not linked', 'Partially paid'])
      await expect(panel.getByRole('button', {name:'Enable synthetic kickoff'})).toHaveCount(0)
      await panel.getByText('Payments (1)').click()
      await expect(panel.getByRole('listitem')).toHaveText(['USD 100.00'])
      await panel.getByText('Recent checks and changes').click()
      await expect(panel.getByText(/100.00 applied/)).toHaveCount(2)
    }
    if (name === 'Queue check') await panel.getByText('Refresh', { exact: true }).click()
    if (name === 'Confirm unlink') await panel.getByText('Unlink', { exact: true }).click()
    await panel.getByLabel('Reason for this change').fill('Synthetic check')
    for (const width of [320, 390, 768, 1440]) {
      await page.setViewportSize({ width, height: 900 })
      expect(await panel.evaluate((el) => el.scrollWidth - el.clientWidth)).toBeLessThan(3)
    }
    await panel.getByRole('button', { name }).click()
    await expect(panel.locator('form')).toHaveCount(0)
  }
  expect(actions).toEqual(['review', 'refresh', 'unlink'])
  await expect(panel).toContainText('History retained')
  let category = 'auto'
  await page.route('**/api/provider-links/opportunity/*', async (route) => {
    if (route.request().method() === 'POST') {
      const change = route.request().postDataJSON()
      expect(change.action).toBe('classify')
      category = change.category
    }
    await route.fulfill({
      json: {
        providers: ['docuseal'],
        discovery: ['docuseal'],
        candidates: [],
        items: [
          {
            id: 'doc',
            version: 1,
            provider: 'docuseal',
            purpose: 'agreement',
            title: 'Synthetic site',
            documents: ['Site.pdf'],
            group: category === 'auto' ? 'Unclassified' : 'Project acceptance',
            category,
            valid: true,
            enabled: true,
          },
        ],
      },
    })
  })
  await page.reload()
  await panel.locator('summary').click()
  await panel.getByText('Set document type').click()
  await panel.getByRole('combobox', { name: 'Document type' }).selectOption('acceptance')
  await panel.getByLabel('Reason for this change').fill('Verified test scope')
  await panel.getByText('Save type').click()
  await expect(panel).toContainText('Project acceptance')
  await page.route('**/api/customer-agreements/*', async (route) =>
    route.fulfill({
      json: {
        more: false,
        items: ['North site', 'South site'].map((context, i) => ({
          context,
          id: String(i),
          subject: 'project',
          target: String(i),
          title: 'Website scope',
          group: 'Scope of work',
          documents: ['Site.pdf'],
          state: 'pending',
        })),
      },
    }),
  )
  await page.getByRole('group', {name:'Record sections', exact:true}).waitFor()
  if (await page.getByRole('button', {name:'More sections'}).isVisible()) await page.getByRole('button', {name:'More sections'}).click()
  await page.getByRole('button', { name: 'Agreements', exact: true }).click()
  await expect(page.locator('.agreementGroups article')).toHaveCount(2)
  await expect(page.getByRole('heading', { name: 'Scope of work' })).toHaveCount(1)
  for (const width of [320, 390, 768, 1440]) {
    await page.setViewportSize({ width, height: 900 })
    expect(
      await page.locator('.agreementGroups').evaluate((el) => el.scrollWidth - el.clientWidth),
    ).toBeLessThan(3)
  }
})

test('Administrator opts into each provider independently', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('Username', { exact: true }).fill('operator')
  await page.getByLabel('Password', { exact: true }).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByText('Recent activity').waitFor()
  const enabled = new Set<string>()
  let publishing = false
  let utc = false
  const discovering = new Set<string>()
  function profile(provider: string) {
    return {
      provider,
      version: 3,
      saved: true,
      publishing,
      verified: new Date().toISOString(),
      readable: true,
      origin: 'https://fixture.test',
      monitor: enabled.has(provider)
        ? {
            utc,
            discovery: discovering.has(provider) ? {
              reviews: 1,
              scans: provider === 'inkvoice' ? [{
                kind: 'quote', checked: null, problem: 'Provider temporarily unavailable.',
                failures: 3, due: '2027-01-01T18:40:00Z',
              }] : [],
            } : null,
            count: 1,
            since: new Date().toISOString(),
            issues: 0,
          }
        : null,
    }
  }
  await page.route('**/api/admin/integrations', async (route) => {
    if (route.request().method() === 'GET')
      return route.fulfill({ json: ['inkvoice', 'docuseal'].map(profile) })
    const { provider, action, settings } = route.request().postDataJSON()
    expect(settings).toEqual(
      action === 'roles'
        ? { roles: 'Client, Owner' }
        : action === 'confirmUTC'
          ? { utc: 'on' }
          : {},
    )
    if (action === 'roles') expect(provider).toBe('docuseal')
    else if (action === 'confirmUTC') utc = true
    else if (action === 'publishCustomers' || action === 'stopPublishing')
      publishing = action === 'publishCustomers'
    else if (action === 'discover') discovering.add(provider)
    else if (action === 'enable') enabled.add(provider)
    else enabled.delete(provider)
    await route.fulfill({ json: profile(provider) })
  })
  await page.goto('/admin/integrations')
  for (const [provider, width] of [
    ['Inkvoice', 320],
    ['DocuSeal', 820],
  ] as const) {
    await page.setViewportSize({ width, height: 870 })
    const card = page.locator('.setupCards article').filter({ hasText: provider })
    for (const name of [
      'Enable automatic sync',
      'Start discovery',
      ...(provider === 'Inkvoice'
        ? ['Confirm UTC', 'Enable customer sync', 'Pause customer sync']
        : ['Signer roles']),
      'Pause automatic sync',
    ]) {
      await card.getByRole('button', { name }).click()
      const dialog = page.getByRole('dialog')
      if (name === 'Signer roles')
        await dialog.getByLabel('Customer signer roles').fill('Client, Owner')
      if (name === 'Confirm UTC') await dialog.getByRole('checkbox').check()
      if (provider === 'Inkvoice' && name === 'Enable automatic sync')
        await expect(dialog.getByRole('checkbox')).not.toBeChecked()
      await dialog.getByLabel('Reason for change').fill('Synthetic records')
      await dialog
        .getByLabel('Current Administrator password')
        .fill(randomBytes(16).toString('hex'))
      expect(await dialog.evaluate((el) => el.scrollWidth - el.clientWidth)).toBeLessThan(3)
      await dialog.getByRole('button', { name }).click()
      await expect(dialog).toBeHidden()
      if (name === 'Start discovery' && provider === 'Inkvoice') {
        await expect(card).toContainText('Automatic retry')
        expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThan(3)
        if (process.env.CAPTURE) await page.screenshot({path:'test-results/qa-discovery.png',fullPage:true})
      }
      await expect(card).toContainText(
        name.startsWith('Enable') || name === 'Pause customer sync'
          ? '1 linked'
          : name === 'Start discovery' || name === 'Signer roles'
            ? 'awaiting review'
            : name === 'Confirm UTC'
              ? 'confirmed as UTC'
              : 'sync · Off',
      )
    }
  }
})

test('Obsolete testing link opens the workflow directory without enrollment actions',async({page})=>{
  await page.goto('/business?view=testing')
  await page.getByLabel('Username',{exact:true}).fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button',{name:'Sign in'}).click()
  await expect(page.getByRole('button',{name:'New workflow',exact:true})).toBeVisible()
  await expect(page.getByRole('link',{name:'Testing',exact:true})).toHaveCount(0)
  await expect(page.getByRole('button',{name:'New kickoff template'})).toHaveCount(0)
})
test('Project exposes no synthetic execution controls', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('Username', { exact: true }).fill('operator')
  await page.getByLabel('Password', { exact: true }).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByText('Recent activity').waitFor()
  const {csrf}=await (await page.request.get('/api/session')).json()
  const headers={'X-CSRFToken':csrf,Referer:'https://localhost:18443/'}
  const customer=await (await page.request.post('/api/customers',{headers,data:{data:{name:'Execution Lab',kind:'Business',status:'Prospect'}}})).json()
  const project=await (await page.request.post('/api/projects',{headers,data:{action:'create',customer:customer.id,kind:'Infrastructure',name:'Execution sample',status:'Planning'}})).json()
  const info={version:1,enabled:false,status:'Planning',approval:false,change:false,held:false,paused:false,issues:[] as string[]}
  await page.route('**/api/workflows',async route=>{
    const body=route.request().postDataJSON()
    if(body.action==='catalog')return route.continue()
    if(body.action==='execution'){
      expect(body.version).toBe(info.version)
      expect(body.reason).toBe('Synthetic review')
      expect(body.confirmed).toBe(true)
      info.version++
      info.enabled=true
      if(body.operation==='change')info.change=body.open
      if(body.operation==='approval')info.approval=body.open
      info.paused=info.approval||info.change
      info.status=info.paused?'On hold':'In review'
      info.issues=info.paused?['Review hold']:['Waiting for full balance payment of USD 600.00.']
    }
    return route.fulfill({json:{execution:info,editable:true,tasks:[],failures:[],history:[]}})
  })
  await page.goto('/projects/'+project.id)
  const panel=page.getByRole('region',{name:'Synthetic project execution'})
  await expect(page.getByRole('heading',{name:project.name,exact:true})).toBeVisible()
  await expect(panel).toHaveCount(0)
  await expect(page.getByRole('button',{name:'Enable automated execution'})).toHaveCount(0)
  await expect(page.getByRole('button',{name:'Add action',exact:true})).toBeVisible()
})

test('Admin links and provider health at phone, tablet and desktop widths', async ({page}) => {
  await page.goto('/')
  await page.getByLabel('Username',{exact:true}).fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button',{name:'Sign in',exact:true}).click()
  await page.getByText('Recent activity').waitFor()
  await page.goto('/admin')
  const links=page.getByRole('navigation',{name:'Administration'})
  await expect(links.getByRole('link')).toHaveCount(7)
  await expect(links.getByRole('link',{name:'Network access'})).toHaveAttribute('href','/admin/network')
  await expect(links.locator('a > .gem[aria-hidden=true] > svg')).toHaveCount(7)
  await expect(links.locator('svg:not(.gem > svg)')).toHaveCount(0)
  for(const link of await links.getByRole('link').all())await expect(link).toHaveAccessibleName(/\S/)
  async function widths(screen:string){
    for(const width of [375,768,1440]){
      await page.setViewportSize({width,height:900})
      await page.evaluate(()=>document.fonts.ready)
      if(screen==='links')for(const icon of await links.locator('svg').all())await expect(icon).toBeVisible()
      expect(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)).toBeLessThan(2)
      if(process.env.ADMIN_SHOTS)await page.screenshot({path:process.env.ADMIN_SHOTS+'/'+screen+width+'.png'})
    }
  }
  await widths('links')
  await page.route('**/api/admin/integrations',async route=>{
    const response=await route.fetch()
    const rows=await response.json()
    const health=[['healthy','Recently connected'],['warning','Sync needs attention'],['offline','Connection failed']]
    await route.fulfill({response,json:rows.map((r:any,i:number)=>({...r,origin:r.origin||'https://'+r.provider+'.example.test',health:{tone:health[i][0],label:health[i][1]}}))})
  })
  await links.getByRole('link',{name:'Integrations'}).click()
  for(const tone of ['healthy','warning','offline']){
    const badge=page.locator('[data-health="'+tone+'"]')
    await expect(badge).toBeVisible()
    expect(await badge.evaluate(e=>getComputedStyle(e,'::before').width)).not.toEqual('0px')
  }
  await widths('health')
})
