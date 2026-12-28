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
  let profile:Record<string,unknown>={}
  await page.route('**/api/admin/destination',async route=>{
    if(route.request().method()==='POST'){
      const {action,kind,host,path,user,port,independent,fingerprint}=route.request().postDataJSON()
      if(action==='prepare')profile={kind,host,path,user,port,public:'ssh-ed25519 '+'A'.repeat(68),fingerprint:'SHA256:'+'A'.repeat(42),revision:'1'}
      if(action==='test'&&fingerprint===profile.fingerprint)profile={...profile,repository:'b'.repeat(64),revision:'2'}
      if(action==='enable'&&independent)profile={...profile,enabled:true}
    }
    await route.fulfill({json:profile})
  })
  for(const [name,path,content] of [['Maintenance','maintenance','Review database retest'],['Backup & recovery','recovery','No independent restore recorded'],['Development Center','development','Installed manifest']]){
    await page.goto('/admin')
    await page.getByRole('link',{name,exact:true}).click()
    await expect(page.getByText(content,{exact:false}).first()).toBeVisible()
    await fit(path)
    if(path==='recovery'){
      await page.getByLabel('Destination type').selectOption('mount')
      await expect(page.getByText(/grant jasperbackup/)).toBeVisible()
      await page.getByLabel('Destination type').selectOption('sftp')
      await page.getByLabel('Hostname or IPv4 address').fill('backup.invalid')
      await page.getByLabel('SSH username').fill('tester')
      await page.getByLabel('Existing repository directory').fill('/backup/jasper')
      const submit=async(name:string)=>{
        await page.getByLabel('Administrator password',{exact:true}).fill('fixture')
        await page.getByRole('button',{name,exact:true}).click()
      }
      await submit('Prepare destination')
      await page.getByLabel(/I installed the public key/).check()
      await fit('fingerprint')
      await page.getByLabel(/Repository passphrase ·/).fill('synthetic passphrase')
      await submit('Test existing repository')
      await page.getByLabel(/I verified storage/).check()
      await submit('Enable daily backup')
      await expect(page.getByRole('heading',{name:'Backup destination'})).toBeVisible()
    }
  }
})

for(const risk of [true,false]) test(`Admin confirms activation with backup risk ${risk}`,async({page})=>{
  let setup=true, attempts=0
  await page.route('**/api/session',async route=>{
    const response=await route.fetch()
    await route.fulfill({response,json:{...await response.json(),production:true,setup}})
  })
  await page.route('**/api/admin/activate',async route=>{
    const data=route.request().postData()
    if(data==='confirm=review')return route.fulfill({json:{backupRisk:risk}})
    expect(data).toBe(risk?'confirm=activate&backupRisk=accept':'confirm=activate')
    attempts++
    setup=false
    await route.fulfill({json:{activated:new Date().toISOString()}})
  })
  await page.goto('/')
  await page.getByLabel('Username',{exact:true}).fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button',{name:'Sign in',exact:true}).click()
  await page.getByRole('link',{name:'Admin',exact:true}).click()
  const activate=page.getByRole('button',{name:'Activate Jasper One'})
  for(const width of [320,390,768,1440]){
    await page.setViewportSize({width,height:740})
    await expect(activate).toBeInViewport({ratio:1})
  }
  await page.setViewportSize({width:390,height:740})
  await activate.click()
  const warning=page.getByRole('alert').filter({hasText:'independent backup'})
  const confirm=page.getByRole('button',{name:risk?'Accept risk and activate':'Confirm activation'})
  await expect(confirm).toBeInViewport()
  await expect(warning).toHaveCount(risk?1:0)
  if(risk) await expect(warning).toHaveCSS('color',/rgb\(180, 35, 24\)|rgb\(255, 148, 148\)/)
  await page.getByRole('button',{name:'Cancel'}).click()
  await expect(warning).toHaveCount(0)
  expect(attempts).toBe(0)
  await activate.click()
  await confirm.click()
  await expect(page.getByRole('heading',{name:'User management'})).toBeVisible()
  await expect(activate).toHaveCount(0)
  await page.reload()
  await expect(page.getByRole('heading',{name:'User management'})).toBeVisible()
  await expect(activate).toHaveCount(0)
  expect(attempts).toBe(1)
})
