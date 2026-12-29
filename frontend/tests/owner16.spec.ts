import {test, expect, type Page} from '@playwright/test'
import {readFileSync} from 'node:fs'

test.use({baseURL:'https://localhost:18443', ignoreHTTPSErrors:true, hasTouch:true})

async function login(page:Page,path='/') {
  await page.goto(path)
  await page.getByLabel('Username',{exact:true}).fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button',{name:'Sign in',exact:true}).click()
  await expect(page.locator('#main-content')).toBeVisible()
}

test('Overview is local, preserves edits on failure and clears on revoked access', async({page})=>{
  let status=503
  await page.route('**/api/overview',route=>status===200 ? route.continue() : route.fulfill({status,json:{}}))
  await login(page,'/business?view=testing')
  await expect(page.getByRole('heading',{name:'Workflows',exact:true})).toBeVisible()
  await expect(page.getByRole('link',{name:'Testing'})).toHaveCount(0)
  await page.locator('#navigation a[href="/"]').click()
  await page.waitForLoadState('networkidle')
  await expect(page.getByText('Overview unavailable.',{exact:false})).toBeVisible()
  status=200
  await page.getByRole('button',{name:'Retry',exact:true}).first().click()
  await expect(page.getByText('Recent activity')).toBeVisible()
  status=503
  const online=()=>page.evaluate(()=>window.dispatchEvent(new Event('online')))
  await online()
  await expect(page.getByText(/Showing earlier data/)).toBeVisible()
  await page.locator('#navigation a[href="/service"]').click()
  await page.getByRole('link',{name:'New ticket'}).click()
  const title=page.getByLabel('Issue summary',{exact:true})
  await title.fill('Synthetic draft')
  const failure=page.waitForResponse(r=>r.url().endsWith('/api/overview')&&r.status()===503)
  await online()
  await failure
  await expect(title).toHaveValue('Synthetic draft')
  let release!:()=>void
  const pending=new Promise<void>(resolve=>{release=resolve})
  await page.route('**/api/session',async route=>{await pending; await route.fulfill({status:403,json:{}})})
  const slow=page.waitForRequest('**/api/session')
  await online()
  await slow
  await expect(title).toHaveValue('Synthetic draft')
  release()
  await expect(page.getByText(/Session check unavailable/)).toBeVisible()
  await expect(title).toHaveCount(0)
  await page.unroute('**/api/session')
  status=200
  await page.getByRole('button',{name:'Retry'}).click()
  await expect(page.locator('#main-content')).toBeVisible()
})

test('build labeling, mobile logo and report scope stay in the page',async({page})=>{
  await page.setViewportSize({width:430,height:920})
  await page.goto('/')
  const version=readFileSync('../VERSION','utf8').trim()
  const label=version.includes('-rc.')?'Release Candidate':version.includes('-dev.')?'Development Build':'Version'
  await expect(page.getByText('Internal access · '+label+' '+version)).toBeVisible()
  for(const [sample,caption] of [['0.10.0-dev.4','Development Build'],['1.0.0-rc.1','Release Candidate']]){
    await page.route('**/api/brand',route=>route.fulfill({json:{display_name:'Synthetic',version:sample}}),{times:1})
    await page.reload()
    await expect(page.getByText('Internal access · '+caption+' '+sample)).toBeVisible()
  }
  await page.route('**/api/brand',route=>route.fulfill({json:{display_name:'Synthetic',version:'1.0.0',logo:'/mock-logo.svg'}}))
  await page.route('**/mock-logo.svg',route=>route.fulfill({contentType:'image/svg+xml',body:'<svg xmlns="http://www.w3.org/2000/svg" width="80" height="40"><circle r="20"/></svg>'}))
  await page.reload()
  await expect(page.getByText('Internal access · Version 1.0.0')).toBeVisible()
  await expect(page.locator('.brand:visible img')).toHaveCount(1)
  await login(page,'/reports')
  await expect(page.locator('aside .brand img')).toBeVisible()
  await page.getByRole('tab',{name:'Exports'}).click()
  const scope=page.locator('input[name=export-scope]').first()
  await scope.focus()
  await page.keyboard.press('ArrowRight')
  await page.evaluate(()=>scrollBy(0,350))
  for(const width of [375,820,1440]){
    await page.setViewportSize({width,height:780})
    await expect(page.locator('input[name=export-scope]').nth(1)).toBeChecked()
    expect(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)).toBeLessThan(2)
  }
})

test('selected and all alert overrides report partial conflicts',async({page})=>{
  const posted:string[]=[]
  const alerts=['one','two'].map(key=>({key,fingerprint:key,summary:key,urgency:'Critical priority',reference:key,priority:'Critical',lane:'blocked'}))
  await page.route('**/api/alerts',route=>{
    if(route.request().method()==='GET')return route.fulfill({json:{count:2,alerts}})
    const key=route.request().postDataJSON().key
    posted.push(key)
    return route.fulfill({status:key==='one'?200:409,json:{detail:'Condition changed'}})
  })
  await login(page,'/service')
  page.on('dialog',dialog=>dialog.accept())
  await page.locator('.alertBanner summary').click()
  await page.getByLabel('Select one',{exact:true}).check()
  await page.getByRole('button',{name:'Override selected (1)'}).click()
  await expect(page.getByText(/1 of 1 overrides confirmed/)).toBeVisible()
  await page.getByRole('button',{name:'Override all (2)'}).click()
  await expect(page.getByText(/1 of 2 overrides confirmed/)).toBeVisible()
  expect(posted).toEqual(['one','one','two'])
})

test('blank search makes no lookup, clearing discards a pending search',async({page})=>{
  const calls:string[]=[]
  let release!:()=>void
  const pending=new Promise<void>(resolve=>{release=resolve})
  await page.route(/\/api\/(customers\/)?search(\?|$)/,async route=>{
    calls.push(route.request().url())
    await pending
    await route.fulfill({json:[]}).catch(()=>{})
  })
  await login(page,'/search')
  const term=page.locator('#search-page-q')
  await term.fill('  ')
  await term.press('Enter')
  await term.fill('Synthetic')
  await page.waitForTimeout(350) // Beyond both debounce timers.
  expect(calls).toEqual([])
  await term.press('Enter')
  await expect.poll(()=>calls.length).toBe(1)
  await page.getByRole('button',{name:'Clear search and filters'}).click()
  release()
  await expect(term).toHaveValue('')
  await expect(page.locator('.searchResult')).toHaveCount(0)
  await expect(page.getByText(/No matches/)).toHaveCount(0)
})

test('vault expiry warning and local masking use original unlock time',async({page})=>{
  await login(page,'/vault')
  await page.clock.install()
  await page.getByLabel('Confirm password').fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button',{name:'Unlock for 30 minutes'}).click()
  await expect(page.getByRole('button',{name:'New credential'})).toBeVisible()
  await page.clock.fastForward(29*60*1000+3000)
  await expect(page.getByText(/Vault locks in less/).last()).toBeVisible()
  await page.clock.fastForward(60000)
  await expect(page.getByLabel('Confirm password')).toBeVisible()
  await expect(page.locator('.credCard')).toHaveCount(0)
})

test('Administrator logo changes update navigation and retain history on removal',async({page})=>{
  await page.setViewportSize({width:390,height:844})
  await login(page,'/business/settings')
  await page.locator('.settingsTabs button').filter({hasText:'Branding'}).click()
  const logo=page.locator('aside .brand img')
  const upload=async(color:string)=>{
    const png=await page.evaluate(fill=>{
      const canvas=document.createElement('canvas')
      canvas.width=100
      canvas.height=50
      const ctx=canvas.getContext('2d')!
      ctx.fillStyle=fill
      ctx.fillRect(10,5,80,40)
      return canvas.toDataURL().split(',')[1]
    },color)
    await page.getByLabel(/Logo image/).setInputFiles({name:'test.png',mimeType:'image/png',buffer:Buffer.from(png,'base64')})
    const response=page.waitForResponse('**/api/business/settings/logo')
    await page.getByRole('button',{name:'Upload logo'}).click()
    const saved=await (await response).json()
    await expect(logo).toHaveAttribute('src',saved.brand.logo)
    const preview=page.getByAltText('Home Screen icon preview')
    await expect(preview).toHaveAttribute('src',saved.brand.logo.replace('/api/brand/logo','/brand/icon/180.png'))
    if(process.env.CAPTURE)await preview.screenshot({path:process.env.CAPTURE+'/'+page.context().browser()?.browserType().name()+'-preview.png'})
    await expect(page.locator('link[rel=icon]')).toHaveAttribute('href',saved.brand.logo.replace('/api/brand/logo','/brand/icon/64.png'))
    await expect.poll(()=>logo.evaluate((node:HTMLImageElement)=>node.naturalWidth)).toBe(100)
    return saved
  }
  const before=await upload('blue')
  await page.setViewportSize({width:1440,height:900})
  await page.locator('.theme button').click()
  const after=await upload('green')
  expect(before.brand.logo).not.toBe(after.brand.logo)
  page.once('dialog',dialog=>dialog.accept())
  await page.getByRole('button',{name:'Remove logo'}).click()
  await expect(page.locator('link[rel=icon]')).toHaveAttribute('href','/brand/icon/64.png?v=default')
  await expect(page.locator('aside .brand svg')).toBeVisible()
  expect((await page.request.get(after.logo.url)).status()).toBe(200)
  await page.reload()
  await expect(page.locator('aside .brand svg')).toBeVisible()
  expect((await (await page.request.get('/api/brand')).json()).logo).toBeNull()
})

test('session retry and sign-in fallbacks keep transient errors local',async({page})=>{
  let failing=true
  await page.route('**/api/session',route=>failing ? route.fulfill({status:503,json:{}}) : route.continue())
  await page.route('**/api/brand',route=>route.fulfill({json:{display_name:'Synthetic',logo:'/missing-logo.png'}}))
  await page.route('**/missing-logo.png',route=>route.fulfill({status:404}))
  await page.goto('/service/new')
  const retry=page.getByRole('button',{name:'Retry',exact:true})
  await expect(retry).toBeVisible()
  failing=false
  await retry.click()
  await expect(page.locator('.brand:visible svg')).toHaveCount(1)
  await expect(page.getByText('Internal access',{exact:true})).toBeVisible()
  await page.getByLabel('Username',{exact:true}).fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button',{name:'Sign in',exact:true}).click()
  const draft=page.getByLabel('Issue summary',{exact:true})
  await draft.fill('Temporary network interruption')
  await page.waitForLoadState('networkidle')
  failing=true
  await page.evaluate(()=>window.dispatchEvent(new Event('online')))
  await expect(page.getByText(/Session check unavailable/)).toBeVisible()
  await expect(draft).toHaveValue('Temporary network interruption')
  failing=false
  await retry.click()
  await expect(retry).toHaveCount(0)
  await expect(draft).toHaveValue('Temporary network interruption')
})
