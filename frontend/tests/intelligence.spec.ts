import {expect,test} from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import {randomUUID} from 'node:crypto'

const baseURL='https://localhost:18443'
test.use({baseURL,ignoreHTTPSErrors:true,hasTouch:true})
test('customer intelligence stays scoped across work, people, locations and evidence',async({page,browserName,browser})=>{
  await page.goto('/')
  await page.getByLabel('Username').fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button',{name:'Sign in'}).click()
  await page.getByText('Recent activity').waitFor()
  const {csrf}=await (await page.request.get('/api/session')).json()
  async function post(path:string,data:object){
    const r=await page.request.post('/api/'+path,{headers:{'X-CSRFToken':csrf,Referer:baseURL+'/'},data})
    expect(r.ok(),r.status()+' '+path).toBeTruthy()
    return r.json()
  }
  let c=await post('customers',{data:{kind:'Business',name:'Oak Street Studio',status:'Client',industry:'Design',phone:'555-0100',email:'studio@example.test'}})
  const path='customers/'+c.id
  async function add(group:string,data:object){
    c=await post(path+'/'+group,{data,version:c.version})
  }
  await add('locations',{name:'Gallery',address:'10 Fiction Street',service_site:true,parking:'Rear entrance'})
  await add('locations',{name:'Atelier',address:'20 Fiction Street'})
  await add('contacts',{person:{name:'Morgan Lane',email:'morgan@example.test'},responsibilities:['primary','media'],locations:[c.locations[0].id]})
  await add('contacts',{person:{name:'Alex Reed'},responsibilities:['it'],provider:'Cedar Networks',affiliation:'external'})
  const today=(await (await page.request.get('/api/'+path+'/intelligence')).json()).day
  await add('opportunities',{name:'Spring collection',stage:'Consultation',next_step:'Review homepage draft',follow_up:today})
  for(const [i,siteName] of ['Gallery','Journal','Collective'].entries()){
    const site=await post('projects',{action:'registerSite',intent:randomUUID(),customer:c.id,kind:'Website',platform:'Static',siteName,
      subdomain:'oak'+i,domain:'oak-studio-'+i+'.example.org',aliases:[],lifecycle:'Planned'})
    if(i<2)await post('projects',{action:'maintenance',id:site.id,siteVersion:site.version,intent:randomUUID(),status:'Covered',through:'2037-06-30',source:'Studio terms'})
  }
  // Hold the coverage response so even fast browsers exercise the phone skeleton.
  await page.setViewportSize({width:320,height:700})
  let release!:()=>void
  const ready=new Promise<void>(resolve=>{release=resolve})
  await page.route('**/intelligence?panel=summary',async r=>{await ready;await r.continue()},{times:1})
  await page.goto('/'+path+'?tab=files')
  await expect(page.locator('.ciIdentity [role=status]')).toBeVisible()
  // Chromium reserves a scrollbar gutter. Check both content boxes directly.
  expect(await page.evaluate(()=>innerWidth)).toBe(320)
  for(const element of [page.locator('html'),page.locator('.ciIdentity')]){
    expect(await element.evaluate(el=>el.scrollWidth-el.clientWidth)).toBeLessThanOrEqual(0)
  }
  release()
  await expect(page.getByText(/2 of 3 websites covered/)).toBeVisible()
  const start=Date.now()
  await page.goto('/'+path)
  await expect(page.getByText(/2 of 3 websites covered/)).toBeVisible()
  await expect(page.locator('.ciGlance')).toContainText('Review homepage draft')
  await expect(page.locator('.ciBalance')).toContainText('Unavailable')
  console.log('Profile to verified panels (ms)',Date.now()-start)
  for(const [width,height] of [[320,700],[430,900],[844,390],[680,1024],[820,1180],[960,780],[961,780],[2560,1440],[1440,900],[390,844]]){
    await page.setViewportSize({width,height})
    await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth-innerWidth),{message:String(width)}).toBeLessThanOrEqual(1)
    if(process.env.CAPTURE&&[390,1440].includes(width))await page.screenshot({path:'test-results/'+browserName+'-profile-'+width+'.png',fullPage:true})
  }
  await expect(page.locator('.ciPreviews')).toContainText('oak-studio-0.example.org')
  const audit=await new AxeBuilder({page}).include('.ciOverview').include('.ciIdentity').include('.ciGlance')
    .withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa']).analyze()
  expect(audit.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
  await page.emulateMedia({reducedMotion:'reduce',contrast:'more'})
  await page.evaluate(()=>document.documentElement.style.fontSize='200%')
  await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)).toBeLessThanOrEqual(1)
  await page.evaluate(()=>document.documentElement.style.removeProperty('font-size'))
  await page.locator('.ciBalance').click()
  await expect(page.getByText('Recorded work and costs')).toBeVisible()
  await page.goBack()
  await page.locator('.ciPerson a').first().click()
  await page.getByRole('link',{name:'Gallery',exact:true}).click()
  await page.getByRole('link',{name:'Files · 0'}).first().click()
  await expect(page.getByLabel('File location',{exact:true})).toHaveValue(c.locations[0].id)
  await expect(page.getByText('Upload locations · Gallery')).toBeVisible()
  await page.goBack()
  await expect(page.getByText('Rear entrance')).toBeVisible()
  await page.getByRole('link',{name:'Equipment and service history'}).first().click()
  await expect(page.getByLabel('Work location')).toHaveValue(c.locations[0].id)
  const out=process.env.CUSTOMER_EVIDENCE
  if(!out)return
  test.setTimeout(90000)
  for(const width of [390,1440]){
    const viewport={width,height:width===390?844:900}
    const context=await browser.newContext({baseURL,viewport,hasTouch:width===390,ignoreHTTPSErrors:true,
      storageState:await page.context().storageState(),recordVideo:{dir:out,size:viewport}})
    const screen=await context.newPage()
    const frame=async(name:string)=>{
      // Dwell only during explicitly requested demonstration filming.
      await screen.waitForTimeout(900)
      await screen.screenshot({path:out+'/'+width+'-'+name+'.png'})
    }
    try{
      await screen.goto('/'+path)
      await screen.locator('.ciPreviews').waitFor()
      await frame('summary')
      await screen.locator('.ciPreviews').scrollIntoViewIfNeeded()
      await frame('environment')
      await screen.locator('.ciPerson a').first().click()
      await screen.getByRole('button',{name:'Add contact'}).click()
      const chooser=screen.getByRole('dialog').getByRole('combobox',{name:'Responsibilities',exact:true})
      await chooser.selectOption('it')
      await chooser.selectOption('other')
      await screen.getByLabel('Describe other responsibility').fill('Studio liaison')
      await frame('roles')
      await screen.getByRole('button',{name:'Remove Other'}).click()
      await expect(screen.getByLabel('Describe other responsibility')).toHaveCount(0)
      await screen.getByRole('dialog').getByRole('button',{name:'Cancel'}).click()
      await screen.getByRole('link',{name:'Gallery',exact:true}).click()
      await screen.getByRole('link',{name:'Upload here'}).first().click()
      await screen.getByText('Upload locations · Gallery').scrollIntoViewIfNeeded()
      await frame('files')
      await screen.goto('/'+path+'?tab=financial')
      await screen.getByText('Financials · USD').scrollIntoViewIfNeeded()
      await frame('finance')
      await screen.goto('/'+path)
      await screen.locator('.profile h1').waitFor()
      await screen.keyboard.press('Control+k')
      await screen.getByText('New Service Request',{exact:true}).waitFor()
      await frame('command')
      await screen.keyboard.press('Escape')
    }finally{
      await context.close()
      await screen.video()!.saveAs(out+'/'+width+'.webm')
    }
  }
})

test('knowledge, scoped activity and contextual service shortcuts',async({page})=>{
  await page.setViewportSize({width:390,height:844})
  await page.goto('/')
  await page.getByLabel('Username').fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  const click=(name:string)=>page.getByRole('button',{name,exact:true}).click()
  await click('Sign in')
  await page.getByText('Recent activity').waitFor()
  const {csrf}=await (await page.request.get('/api/session')).json()
  const post=async(path:string,body:object)=>{
    const r=await page.request.post('/api/'+path,{headers:{'X-CSRFToken':csrf,Referer:baseURL+'/'},data:body})
    expect(r.ok()).toBeTruthy()
    return r.json()
  }
  const name='Bluebell Workshop'
  let c=await post('customers',{data:{name,status:'Client',kind:'Business'}})
  const path='customers/'+c.id
  c=await post(path+'/contacts',{version:c.version,data:{person:{name:'Lee Woods'},responsibilities:['media']}})
  await page.goto('/'+path)
  await page.getByText('View all guidance (0)').click()
  await click('Add guidance')
  await page.locator('[name=body]').fill('Request originals before publication.')
  await page.getByText('Follow current responsibilities').click()
  await page.locator('[value=media]').check()
  await page.locator('select[name=person]').selectOption(c.contacts[0].person.id)
  await click('Save guidance')
  await click('Pin')
  await click('Confirm pin')
  await expect(page.getByRole('button',{name:'Unpin'})).toBeVisible()
  await expect(page.locator('.ciKnowledge article')).toContainText('Lee Woods')
  await page.getByRole('link',{name:'Activity timeline'}).click()
  await page.getByLabel('Activity type').selectOption('Guidance')
  await expect(page.getByText('Guidance pinned',{exact:true})).toBeVisible()
  await page.locator('.timeline a').first().click()
  await expect(page.locator('.ciKnowledge article')).toHaveCount(2)
  await page.goBack()
  await expect(page.getByLabel('Activity type')).toHaveValue('Guidance')
  const shortcut=async(label:string)=>{
    await page.keyboard.press('Control+k')
    const palette=page.getByRole('dialog',{name:'Command center'})
    await expect(palette).toContainText(name)
    await palette.getByText(label,{exact:true}).click()
  }
  await shortcut('New Service Request')
  await expect(page.locator('.svcEditor .joChoice')).toContainText(name)
  await page.getByLabel('Issue summary').fill('Studio support')
  await page.getByLabel('Issue description').fill('Check the gallery screen')
  await click('Create ticket')
  await expect(page.getByRole('heading',{name:'Studio support'})).toBeVisible()
  await page.goto('/'+path)
  await expect(page.locator('.ciKnowledge')).toContainText('Request originals')
  await shortcut('Quick Note')
  await page.getByRole('button',{name:/Studio support/}).click()
  await expect(page.locator('.quickRecord')).toContainText('Studio support')
  await click('Close quick note')
  await expect(page.getByLabel('Field note')).toHaveCount(0)
})

test('location and website commands reuse only the current relationship',async({page})=>{
  await page.setViewportSize({width:320,height:790})
  await page.goto('/')
  await page.getByLabel('Username').fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button',{name:'Sign in'}).click()
  await page.getByText('Recent activity').waitFor()
  const {csrf}=await (await page.request.get('/api/session')).json()
  async function post(path:string,data:object){
    const r=await page.request.post('/api/'+path,{headers:{'X-CSRFToken':csrf,Referer:baseURL+'/'},data})
    expect(r.ok()).toBeTruthy()
    return r.json()
  }
  const name='Alder & Finch'
  const c=await post('customers',{data:{name,status:'Client',kind:'Business'}})
  const path='customers/'+c.id
  const places=await post(path+'/locations',{version:c.version,data:{name:'Annex',address:'1 Test Road'}})
  const place=places.locations[0]
  const site=await post('projects',{action:'registerSite',intent:randomUUID(),customer:c.id,kind:'Website',
    platform:'Static',siteName:'Storefront',subdomain:'alder-shop',domain:'alder-shop.example.org',aliases:[],lifecycle:'Planned'})
  const palette=page.getByRole('dialog',{name:'Command center'})
  await page.goto('/'+path+'?tab=locations#'+place.id)
  await page.getByRole('link',{name:'Upload here'}).waitFor()
  await page.keyboard.press('Control+k')
  await expect(palette).toContainText('Annex')
  await palette.getByText('Upload File').click()
  await expect(page.getByText('Upload locations · Annex')).toBeVisible()
  await page.goto('/websites/'+site.id)
  await page.getByRole('button',{name:'Edit website'}).waitFor()
  await page.keyboard.press('Control+k')
  await expect(palette).toContainText('alder-shop.example.org')
  await expect(palette).not.toContainText('Annex')
  await palette.getByText('New Project').click()
  await expect(page.locator('.projectForm select').filter({has:page.locator('option[value="'+site.id+'"]')})).toHaveValue(site.id)
  await expect(page.locator('.projectForm .joChoice')).toContainText(name)
  await page.goto('/customers')
  await page.getByRole('button',{name:'New customer'}).waitFor()
  await page.keyboard.press('Control+k')
  await expect(palette).not.toContainText(name)
  await expect(palette.getByText('New Project')).toHaveAttribute('href','/projects?new=1')
})
