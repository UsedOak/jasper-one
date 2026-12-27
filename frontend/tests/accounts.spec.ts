import {test, expect, type Page} from '@playwright/test'
import {randomBytes} from 'node:crypto'
test.use({baseURL:'https://localhost:18443',ignoreHTTPSErrors:true,hasTouch:true})
async function login(p:Page,name:string,password:string){
  await p.goto('/')
  await p.getByLabel('Username',{exact:true}).fill(name)
  await p.getByLabel('Password',{exact:true}).fill(password)
  await p.getByRole('button',{name:'Sign in'}).click()
}
async function nav(p:Page,admin:boolean){
  for(const width of [320,390,768,1024,1440]){
    await p.setViewportSize({width,height:844})
    const menu=p.getByRole('button',{name:'Menu',exact:true})
    if(await menu.isVisible()&&await menu.getAttribute('aria-expanded')==='false')await menu.click()
    const links=p.getByRole('navigation')
    await expect(links.getByText('Workflows')).toBeVisible()
    for (const path of ['/business/settings','/reports','/vault'])
      await expect(links.locator('a[href="'+path+'"]')).toHaveCount(admin?1:0)
    await expect(links.getByText('Admin',{exact:true})).toHaveCount(admin?1:0)
    expect(await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth)).toBeLessThan(3)
    if(await menu.isVisible())await menu.click()
  }
}
test('Protected administration, independent business access and retirement',async({page,browser})=>{
  test.setTimeout(90000)
  const power=await browser.newPage({baseURL:'https://localhost:18443',ignoreHTTPSErrors:true})
  power.setDefaultTimeout(9000)
  page.setDefaultTimeout(9000)
  const temporary=randomBytes(24).toString('hex'), password=randomBytes(24).toString('hex')
  await login(page,'operator',process.env.TEST_PASSWORD!)
  await page.getByText('Recent activity').waitFor()
  await nav(page,true)
  await page.getByRole('link',{name:'Admin',exact:true}).click()
  await expect(page.getByText(/Protected Administrator/)).toBeVisible()
  await page.getByRole('button',{name:'Create Power User'}).click()
  const dialog=page.getByRole('dialog')
  for(const width of [320,820,1440]){
    await page.setViewportSize({width,height:760})
    expect(await dialog.evaluate(el=>el.scrollWidth-el.clientWidth)).toBeLessThan(3)
    if(process.env.CAPTURE)await page.screenshot({path:'test-results/qa-accounts-'+width+'.png'})
  }
  await dialog.getByLabel('Username').fill('ExampleTester')
  await dialog.getByLabel('Display name').fill('Synthetic Tester')
  await dialog.getByLabel('Temporary password').fill(temporary)
  await dialog.getByLabel('Confirm password').fill(temporary)
  await dialog.getByRole('button',{name:'Create Power User'}).click()
  const card=page.getByRole('article').filter({hasText:'Synthetic Tester'})
  await expect(card).toBeVisible()
  await login(power,'exampleTESTER',temporary)
  await power.getByLabel('Current password').fill(temporary)
  await power.getByLabel('New password').fill(password)
  await power.getByLabel('Confirm password').fill(password)
  await power.getByRole('button',{name:'Change password'}).click()
  await power.getByText('Recent activity').waitFor()
  await nav(power,false)
  for(const path of ['/business/settings','/reports','/vault']){
    await power.goto(path)
    await expect(power).toHaveURL('https://localhost:18443/')
    await expect(power.getByRole('heading',{name:'Overview',exact:true})).toBeVisible()
  }
  for(const path of ['/admin','/system','/api/admin/accounts','/api/files/storage']){
    expect((await power.request.get(path)).status()).toBe(403)
  }
  for(const path of ['customers','opportunities','equipment','files','forms','projects','business']){
    await power.goto('/'+path)
    await expect(power.getByRole('main').locator('h1').first()).toBeVisible()
    await expect(power.locator('a[href="/admin"],a[href="/system"]')).toHaveCount(0)
    if(path==='files')await expect(power.getByRole('button',{name:'Storage'})).toHaveCount(0)
  }
  await power.getByRole('button',{name:'New workflow'}).click()
  await expect(power.getByLabel('Workflow name')).toBeVisible()
  await power.getByRole('link',{name:'Your profile'}).click()
  await power.getByRole('combobox',{name:'Theme',exact:true}).selectOption('dark')
  await power.getByLabel('Show recent activity').uncheck()
  await power.getByRole('button',{name:'Save profile'}).click()
  await expect(power.getByText('Profile saved.')).toBeVisible()
  await power.goto('/')
  await expect(power.getByText('Action required')).toBeVisible()
  await expect(power.getByText('Recent activity')).toHaveCount(0)
  await expect(power.getByLabel('Use light theme')).toBeVisible()
  await page.reload()
  for(const action of ['Grant vault access','Remove vault access']){
    await card.getByRole('button',{name:action}).click()
    await dialog.getByLabel('I confirm this change').check()
    await dialog.getByRole('button',{name:action}).click()
    await expect(dialog).not.toBeVisible()
    await expect(card.getByRole('button',{name:action})).toHaveCount(0)
    await power.goto('/')
    await login(power,'exampleTESTER',password)
    await power.getByText('Action required').waitFor()
    await expect(power.locator('nav a[href="/vault"]')).toHaveCount(action.startsWith('Grant')?1:0)
  }
  await card.getByRole('button',{name:'Retire account'}).click()
  await dialog.getByLabel('I confirm this change').check()
  await dialog.getByRole('button',{name:'Retire account'}).click()
  await expect(card.getByText('Retired',{exact:true})).toBeVisible()
  expect((await power.request.get('/api/overview')).status()).toBe(403)
  await power.close()
})
