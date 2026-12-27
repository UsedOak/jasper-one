import {test,expect} from '@playwright/test'
import {mkdirSync} from 'node:fs'
test.use({baseURL:'https://localhost:18443',ignoreHTTPSErrors:true,hasTouch:true})
for(const [width,height] of [[375,812],[440,956],[768,1024],[1440,900]])test('Administration '+width,async({page})=>{
  test.setTimeout(75000)
  await page.setViewportSize({width,height})
  await page.emulateMedia({colorScheme:width===375||width===768?'dark':'light'})
  await page.goto('/')
  await page.getByLabel('Username',{exact:true}).fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button',{name:'Sign in',exact:true}).click()
  await expect(page.locator('#main-content')).toBeVisible()
  await page.goto('/admin')
  const toggle=page.getByRole('button',{name:width===375||width===768?'Use dark theme':'Use light theme'})
  await expect(page.getByRole('heading',{name:'User management'})).toBeVisible()
  if(await toggle.isVisible()){
    await toggle.click()
    await expect(toggle).toHaveCount(0)
  }
  async function fit(name:string){
    await page.evaluate(()=>document.fonts.ready)
    expect(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)).toBeLessThan(3)
    if(process.env.PLATFORM_SHOTS){
      mkdirSync(process.env.PLATFORM_SHOTS,{recursive:true})
      await page.screenshot({path:process.env.PLATFORM_SHOTS+'/'+width+'-'+name+'.png',fullPage:true})
    }
  }
  await expect(page.getByRole('heading',{name:'User management'})).toBeVisible()
  await expect(page.getByText('Loading accounts…')).toHaveCount(0)
  await fit('admin')
  await page.route('**/api/admin/platform',async route=>{
    if(route.request().method()!=='GET')return route.continue()
    const result=await route.fetch()
    const json=await result.json()
    json.checks[0]={...json.checks[0],status:'stale',facts:{build:'a'.repeat(40),oldest_seconds:875}}
    await route.fulfill({response:result,json})
  })
  const system=page.getByRole('link',{name:'System details',exact:true})
  await system.focus()
  await page.keyboard.press('Enter')
  await expect(page.getByText('Running installation')).toBeVisible()
  await page.getByRole('button',{name:'Preview redacted diagnostics'}).click()
  await expect(page.getByLabel('Redacted diagnostics')).toBeVisible()
  await page.locator('summary').filter({hasText:'scheduler · stale'}).click()
  await expect(page.getByText(/Work may be delayed/)).toBeVisible()
  await fit('system')
  const refresh=page.getByRole('button',{name:'Check again'})
  if(await refresh.isEnabled())await refresh.click()
  await expect(page.getByText(/Last request · queued/)).toBeVisible()
  await page.getByRole('link',{name:'Global audit'}).click()
  await page.getByLabel('action',{exact:true}).fill('diagnostic.preview')
  await page.getByRole('button',{name:'Filter audit'}).click()
  await expect(page.locator('summary').first()).toContainText('diagnostic.preview')
  await page.locator('summary').first().click()
  await fit('audit')
  for(const [name,path,content] of [['Maintenance','maintenance','Review database retest'],['Backup & recovery','recovery','No independent restore recorded'],['Development Center','development','Installed manifest']]){
    await page.goto('/admin')
    await page.getByRole('link',{name,exact:true}).click()
    await expect(page.getByText(content,{exact:false}).first()).toBeVisible()
    await fit(path)
  }
})
