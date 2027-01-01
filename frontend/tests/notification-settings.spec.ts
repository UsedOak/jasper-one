import {test, expect, type Page} from '@playwright/test'

test.use({baseURL: 'https://localhost:18443', ignoreHTTPSErrors: true, hasTouch: true})

async function signIn(page: Page) {
  await page.goto('/')
  await page.getByLabel('Username', {exact: true}).fill('operator')
  await page.getByLabel('Password', {exact: true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button', {name: 'Sign in', exact: true}).click()
  await expect(page.getByRole('heading', {name: 'Overview', exact: true})).toBeVisible()
}

async function restoreDefaults(page: Page) {
  const status = await page.evaluate(async () => {
    const session = await fetch('/api/session', {cache: 'no-store'}).then((result) => result.json())
    const current = await fetch('/api/notifications/preferences', {cache: 'no-store'}).then((result) => result.json())
    const preferences = {
      push_enabled: false,
      categories: {
        task_ready: false,
        reminders: false,
        overdue: false,
        escalations: true,
        service_followups: false,
        correspondence: false,
      },
      priorities: {Critical: true, High: true, Standard: true, Informational: true},
      reminders: [1440, 60],
      quiet_hours: {enabled: false, start: '22:00', end: '07:00'},
      escalations: true,
    }
    const response = await fetch('/api/notifications/preferences', {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-CSRFToken': session.csrf},
      body: JSON.stringify({version: current.version, preferences}),
    })
    return response.status
  })
  expect(status).toBe(200)
}

test('personal notification settings save, reload, validate and adapt on phones', async ({
  page,
}) => {
  test.setTimeout(120000)
  await page.setViewportSize({width: 1440, height: 900})
  await signIn(page)

  const nav = page.getByRole('navigation')
  await nav.getByRole('link', {name: /Notifications/}).click()
  await expect(page.getByRole('heading', {name: 'Notifications', exact: true})).toBeVisible()
  await page.getByRole('link', {name: 'Notification settings', exact: true}).click()
  await expect(page).toHaveURL(/\/notifications\/settings$/)
  await expect(page.getByRole('heading', {name: 'Notification settings', exact: true})).toBeVisible()
  await expect(page.getByText('Quiet hours use', {exact: false})).toBeVisible()
  await expect(page.getByRole('heading', {name: 'Push devices', exact: true})).toBeVisible()
  await expect(page.getByText('No devices are registered for this account.')).toBeVisible()
  await expect(page.getByRole('button', {name: 'Send test notification', exact: true})).toBeDisabled()
  await expect(page.getByRole('button', {name: /Register this browser|Enable push notifications/})).toHaveCount(0)

  const push = page.getByRole('checkbox', {name: 'Enable push delivery', exact: true})
  const escalation = page.getByRole('checkbox', {name: 'Receive escalation notifications', exact: true})
  const followups = page.getByRole('checkbox', {name: /^Service follow-ups/})
  const high = page.getByRole('checkbox', {name: 'High priority', exact: true})
  const quiet = page.getByRole('checkbox', {name: 'Enable quiet hours', exact: true})
  const first = page.getByLabel('Reminder 1 amount')
  const second = page.getByLabel('Reminder 2 amount')
  await expect(push).not.toBeChecked()
  await expect(escalation).toBeChecked()
  await expect(followups).not.toBeChecked()
  await expect(high).toBeChecked()
  await expect(quiet).not.toBeChecked()
  await expect(first).toHaveValue('1')
  await expect(second).toHaveValue('1')
  await expect(page.getByLabel('Reminder 1 timing')).toHaveValue('3')
  await expect(page.getByLabel('Reminder 2 timing')).toHaveValue('2')
  await expect(page.getByLabel('Quiet start')).toHaveValue('22:00')
  await expect(page.getByLabel('Quiet end')).toHaveValue('07:00')
  if (process.env.CAPTURE) {
    await page.screenshot({path: 'test-results/notification-settings-1440.png'})
  }

  await followups.check()
  await high.uncheck()
  await push.check()
  await quiet.check()
  await page.getByLabel('Quiet start').fill('21:30')
  await page.getByLabel('Quiet end').fill('06:30')
  await second.fill('24')
  await page.getByRole('button', {name: 'Save notification settings', exact: true}).click()
  await expect(page.getByRole('alert')).toContainText('Choose each reminder offset once.')
  await expect(page.getByRole('status').filter({hasText: 'Notification settings saved.'})).toHaveCount(0)

  await page.getByLabel('Reminder 2 timing').selectOption('1')
  await second.fill('30')
  await page.getByLabel('Quiet end').fill('21:30')
  await page.getByRole('button', {name: 'Save notification settings', exact: true}).click()
  await expect(page.getByRole('alert')).toContainText('Quiet hours start and end must differ.')
  await page.getByLabel('Quiet end').fill('06:30')

  await page.getByRole('button', {name: 'Add reminder offset', exact: true}).click()
  const third = page.getByLabel('Reminder 3 amount')
  await expect(third).toHaveValue('15')
  await page.getByRole('button', {name: 'Remove reminder offset 3'}).click()
  await expect(third).toHaveCount(0)
  await first.fill('30')
  await page.getByRole('button', {name: 'Add reminder offset', exact: true}).click()
  await page.getByLabel('Reminder 3 timing').selectOption('0')
  await expect(third).toHaveCount(0)

  await page.getByRole('button', {name: 'Save notification settings', exact: true}).click()
  await expect(page.getByRole('status').filter({hasText: 'Notification settings saved.'})).toHaveCount(1)
  if (process.env.CAPTURE) {
    await page.screenshot({path: 'test-results/notification-settings-saved-1440.png'})
  }
  await page.reload()
  await expect(page.getByRole('heading', {name: 'Notification settings', exact: true})).toBeVisible()
  await expect(page.getByRole('checkbox', {name: 'Enable push delivery', exact: true})).toBeChecked()
  await expect(page.getByRole('checkbox', {name: /^Service follow-ups/})).toBeChecked()
  await expect(page.getByRole('checkbox', {name: 'High priority', exact: true})).not.toBeChecked()
  await expect(page.getByRole('checkbox', {name: 'Enable quiet hours', exact: true})).toBeChecked()
  await expect(page.getByLabel('Quiet start')).toHaveValue('21:30')
  await expect(page.getByLabel('Quiet end')).toHaveValue('06:30')
  await expect(page.getByLabel('Reminder 1 amount')).toHaveValue('30')
  await expect(page.getByLabel('Reminder 1 timing')).toHaveValue('3')
  await expect(page.getByLabel('Reminder 3 timing')).toHaveValue('0')
  await expect(page.getByLabel('Reminder 2 amount')).toHaveValue('30')

  await page.goto('/profile')
  await expect(page.getByRole('heading', {name: 'Your profile', exact: true})).toBeVisible()
  await page.getByRole('link', {name: 'Notification settings', exact: true}).click()
  await expect(page).toHaveURL(/\/notifications\/settings$/)
  await expect(page.getByRole('heading', {name: 'Notification settings', exact: true})).toBeVisible()

  await page.setViewportSize({width: 390, height: 844})
  await expect(page.getByRole('heading', {name: 'Notification settings', exact: true})).toBeVisible()
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  )
  expect(overflow).toBeLessThanOrEqual(1)
  const saveButton = page.getByRole('button', {name: 'Save notification settings', exact: true})
  await saveButton.scrollIntoViewIfNeeded()
  const box = await saveButton.boundingBox()
  expect(box?.height ?? 0).toBeGreaterThanOrEqual(44)
  if (process.env.CAPTURE) {
    await page.screenshot({path: 'test-results/notification-settings-390.png'})
  }

  await restoreDefaults(page)
  await page.reload()
  await expect(page.getByRole('checkbox', {name: 'Enable push delivery', exact: true})).not.toBeChecked()
  await expect(page.getByRole('checkbox', {name: /^Service follow-ups/})).not.toBeChecked()
})

test('push device states, registration, rename, remove and test push are guarded', async ({
  page,
}) => {
  test.setTimeout(120000)
  await page.setViewportSize({width: 1440, height: 900})
  await signIn(page)

  const keys = {
    p256dh:
      'BLc4xRzKlKORKWlbdgFaBrrPK3ydWAHo4M0gs0i1oEKgPQQRjQIS3wQKfq6W7Z0mP3f_4q8s3I3oD0j2m1n0aBc',
    auth: 'c2VjcmV0LTE2LWJ5dGVz',
  }
  const endpoint = 'https://push.example.test/browser'
  const initial = {
    available: true,
    reason: '',
    publicKey:
      'BLc4xRzKlKORKWlbdgFaBrrPK3ydWAHo4M0gs0i1oEKgPQQRjQIS3wQKfq6W7Z0mP3f_4q8s3I3oD0j2m1n0aBc',
    maxDevices: 10,
    devices: [],
    rateLimits: {testPerTenMinutes: 3},
    requirements: {
      secureContext: true,
      userGesture: true,
      serviceWorker: true,
      note: 'Browser push needs a trusted HTTPS origin, permission after a button click and the app service worker.',
    },
  }
  let devices = [
    {
      id: '11111111-1111-4111-8111-111111111111',
      label: 'Phone browser',
      created: '2026-12-24T10:00:00Z',
      lastSeen: '2026-12-24T10:00:00Z',
      lastSuccess: null,
      lastAttempt: null,
      failures: 0,
      active: true,
      disabledAt: null,
      failure: '',
      failureLabel: '',
      guidance: '',
      version: 1,
    },
  ]
  const posts: Record<string, unknown>[] = []
  await page.route('**/api/notifications/subscriptions', async (route) => {
    const request = route.request()
    if (request.method() === 'POST') {
      const body = request.postDataJSON() as Record<string, unknown>
      posts.push(body)
      if(body.action==='match'){
        await route.fulfill({json:{subscriptionId:devices[1]?.id}})
        return
      }
      if (body.action === 'subscribe') {
        devices = [
          ...devices,
          {
            id: '22222222-2222-4222-8222-222222222222',
            label: String(body.label || 'This browser'),
            created: '2026-12-24T11:00:00Z',
            lastSeen: '2026-12-24T11:00:00Z',
            lastSuccess: null,
            lastAttempt: null,
            failures: 0,
            active: true,
            disabledAt: null,
            failure: '',
            failureLabel: '',
            guidance: '',
            version: 1,
          },
        ]
        await route.fulfill({
          json: {...initial, devices, subscriptionId: '22222222-2222-4222-8222-222222222222'},
        })
        return
      }
      if (body.action === 'rename') {
        devices = devices.map((device) =>
          device.id === body.id ? {...device, label: String(body.label), version: device.version + 1} : device,
        )
        await route.fulfill({json: {...initial, devices, subscriptionId: String(body.id)}})
        return
      }
      if (body.action === 'remove') {
        devices = devices.map((device) =>
          device.id === body.id ? {...device, active: false, disabledAt: '2026-12-24T12:00:00Z'} : device,
        )
        await route.fulfill({json: {...initial, devices, subscriptionId: String(body.id)}})
        return
      }
      if (body.action === 'test') {
        await route.fulfill({json: {...initial, devices, queued: body.target==='all'?devices.filter((d) => d.active).length:1,
          test:{id:'22222222-2222-4222-8222-222222222222',seconds:3,devices:[{label:'Desktop browser',state:'Provider accepted',active:true,attempts:1}] }}})
        return
      }
    }
    await route.fulfill({json: {...initial, devices}})
  })

  await page.addInitScript(
    ({endpoint, keys, publicKey}) => {
      let registered=false
      let allowed=false
      Object.defineProperty(Notification, 'permission', {get: () => allowed?'granted':'default', configurable: true})
      Notification.requestPermission = async () => {allowed=true;return 'granted'}
      const fakeSubscription = {
        options:{applicationServerKey:Uint8Array.from(atob(publicKey.replace(/-/g,'+').replace(/_/g,'/')),v=>v.charCodeAt(0)).buffer},
        endpoint,
        toJSON: () => ({endpoint, keys}),
        unsubscribe: async () => true,
      }
      const fakeManager = {
        getSubscription: async () => registered?fakeSubscription:null,
        subscribe: async () => {registered=true;return fakeSubscription},
      }
      const fakeRegistration = {active:{},scope:location.origin+'/',pushManager: fakeManager}
      const fakeContainer = {
        getRegistration: async () => fakeRegistration,
        ready: Promise.resolve(fakeRegistration),
      }
      Object.defineProperty(navigator, 'serviceWorker', {value: fakeContainer, configurable: true})
    },
    {endpoint, keys,publicKey:initial.publicKey},
  )

  await page.goto('/notifications/settings')
  await expect(page.getByRole('heading', {name: 'Push devices', exact: true})).toBeVisible()
  await expect(page.getByText('Phone browser', {exact: true}).first()).toBeVisible()
  await expect(page.getByText('Last provider acceptance Never')).toBeVisible()
  await expect(page.getByRole('button', {name: 'Enable push notifications', exact: true})).toBeVisible()

  const labelInput = page.getByLabel('Device label', {exact: true})
  await labelInput.fill('Desktop browser')
  await page.getByRole('button', {name: 'Enable push notifications', exact: true}).click()
  await expect(page.getByText(/This device · Desktop browser · Checked/)).toBeVisible()
  await expect(page.getByText('Desktop browser', {exact: true}).first()).toBeVisible()
  await expect(page.getByText(/Device registered · regular alerts off/)).toBeVisible()
  expect(posts.some(body=>body.action==='test')).toBe(false)
  for(const width of [320,390,430,440,844,1024,1440]){
    await page.setViewportSize({width,height:width===844?390:900})
    await page.evaluate((width)=>{
      document.documentElement.style.fontSize=width===440?'200%':''
      document.querySelector('.app')?.classList.toggle('dark',width%3!==0)
    },width)
    expect(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)).toBeLessThanOrEqual(1)
    if(process.env.CAPTURE)await page.screenshot({path:process.env.CAPTURE+'/'+page.context().browser()?.browserType().name()+'-'+width+'.png'})
  }
  await page.getByRole('button',{name:'Select regular alerts'}).click()
  await expect(page.getByText(/Unsaved changes · Save notification/)).toBeVisible()
  const subscribePost = posts.find((body) => body.action === 'subscribe')
  expect(subscribePost).toMatchObject({
    action: 'subscribe',
    endpoint,
    keys,
    label: 'Desktop browser',
  })

  // Rename the existing device.
  const renameInput = page.getByLabel('Device label for Phone browser')
  await renameInput.fill('Tablet browser')
  await page.getByRole('button', {name: 'Save label for Phone browser'}).click()
  await expect(page.getByRole('status').filter({hasText: 'Device label saved.'})).toBeVisible()
  await expect(page.getByText('Tablet browser', {exact: true}).first()).toBeVisible()
  expect(posts.some((body) => body.action === 'rename' && body.label === 'Tablet browser')).toBe(true)

  // Test push requires explicit confirmation and sends only confirm:true.
  const testButton = page.getByRole('button', {name: 'Send test notification', exact: true})
  await expect(testButton).toBeDisabled()
  await page.getByRole('checkbox', {name: /Confirm sending a test notification now/}).check()
  await expect(testButton).toBeEnabled()
  await testButton.click()
  await expect(page.getByRole('status').filter({hasText: 'Test notification queued for 1 device.'})).toBeVisible()
  expect(posts.some((body) => body.action === 'test' && body.confirm === true && body.target===devices[1].id)).toBe(true)
  await expect(page.getByText(/Provider accepted/)).toBeVisible()
  await expect(page.getByText(/Device registered · regular alerts off/)).toBeVisible()
  await page.getByRole('button',{name:'No banner appeared'}).click()
  await expect(page.getByText(/any paired watch/)).toBeVisible()
  await expect(testButton).toBeDisabled()

  // Remove the phone device; server delivery is disabled for it.
  await page.getByRole('button', {name: 'Remove Tablet browser'}).click()
  await expect(page.getByRole('status').filter({hasText: 'Device removed.'})).toBeVisible()
  await expect(page.getByText('Removed', {exact: true})).toBeVisible()
  expect(posts.some((body) => body.action === 'remove')).toBe(true)

  if (process.env.CAPTURE) {
    await page.screenshot({path: 'test-results/notification-settings-devices-1440.png'})
  }
  await page.setViewportSize({width: 390, height: 844})
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  )
  expect(overflow).toBeLessThanOrEqual(1)
  if (process.env.CAPTURE) {
    await page.screenshot({path: 'test-results/notification-settings-devices-390.png'})
  }
})

test('denied browser permission shows steps and no register prompt loop', async ({page}) => {
  await page.route('**/api/notifications/subscriptions', async (route) => {
    await route.fulfill({
      json: {
        available: true,
        reason: '',
        publicKey: 'BLc4xRzKlKORKWlbdgFaBrrPK3ydWAHo4M0gs0i1oEKgPQQRjQIS3wQKfq6W7Z0mP3f_4q8s3I3oD0j2m1n0aBc',
        maxDevices: 10,
        devices: [],
        rateLimits: {testPerTenMinutes: 3},
        requirements: {
          secureContext: true,
          userGesture: true,
          serviceWorker: true,
          note: 'Browser push needs a trusted HTTPS origin, permission after a button click and the app service worker.',
        },
      },
    })
  })
  await page.addInitScript(() => {
    Object.defineProperty(Notification, 'permission', {get: () => 'denied', configurable: true})
    let asked = 0
    Notification.requestPermission = async () => {
      asked += 1
      return 'denied'
    }
    ;(window as unknown as {__asked?: () => number}).__asked = () => asked
  })
  await signIn(page)
  await page.goto('/notifications/settings')
  await expect(
    page.getByText('Notifications are blocked for this site. Allow notifications in your browser site settings', {
      exact: false,
    }),
  ).toBeVisible()
  await expect(page.getByRole('button', {name: /Register this browser|Enable push notifications/})).toHaveCount(0)
  const asked = await page.evaluate(() => (window as unknown as {__asked?: () => number}).__asked?.() ?? 0)
  expect(asked).toBe(0)
})

test('setup distinguishes a tab, unavailable worker, dismissed permission and stale identity',async({page})=>{
  await signIn(page)
  const actions:string[]=[]
  await page.route('**/api/notifications/subscriptions',async route=>{
    if(route.request().method()==='POST')actions.push(route.request().postDataJSON().action)
    await route.fulfill({json:{available:true,publicKey:'AQID',requirements:{note:'Synthetic setup'},devices:[],rateLimits:{testPerTenMinutes:3}}})
  })
  await page.addInitScript(()=>{
    const mode=location.hash
    if(mode==='#tab')Object.defineProperty(navigator,'userAgent',{value:'iPhone'})
    if(mode==='#http')Object.defineProperty(window,'isSecureContext',{value:false})
    Object.defineProperty(Notification,'permission',{get:()=>mode==='#dismiss'?'default':'granted',configurable:true})
    Notification.requestPermission=async()=>'default'
    Object.defineProperty(navigator,'serviceWorker',{value:{
      getRegistration:async()=>({active:mode!=='#absent',scope:location.origin+'/',waiting:mode==='#old',
        pushManager:{getSubscription:async()=>mode==='#key'?{options:{applicationServerKey:new Uint8Array([9]).buffer}}:null}})
    },configurable:true})
  })
  for(const [mode,text] of [['tab','Add to Home Screen'],['http','trusted HTTPS connection'],['old','app service worker'],['absent','app service worker'],['key','Signing identity changed'],['dismiss','ask this browser']]){
    await page.goto('/notifications/settings#'+mode)
    await page.reload()
    await expect(page.getByText(text,{exact:false}).first()).toBeVisible()
  }
  await page.getByRole('button',{name:'Enable push notifications'}).click()
  await expect(page.getByText(/permission was not granted/)).toBeVisible()
  expect(actions).toEqual([])
})
