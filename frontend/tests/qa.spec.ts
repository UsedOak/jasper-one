import {test,expect,type Locator,type Page} from '@playwright/test'

test.use({baseURL:'https://localhost:18443',ignoreHTTPSErrors:true,locale:'en-US'})
test.setTimeout(75000)

const fixture='QA Tideglass & Co.'
const email='tideglass.qa@example.test'
const parentNotes='Customer note must stay on this profile'
const button=(page:Page,name:string)=>page.getByRole('button',{name,exact:true})
const field=(page:Page,key:string)=>page.locator('dialog [name="'+key+'"]')
const dialog=(page:Page)=>page.getByRole('dialog')
const submit=(page:Page)=>dialog(page).locator('footer button:not([type=button])')

async function login(page:Page){
  await page.goto('/customers')
  await page.getByLabel('Username').fill('oPerATOR')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  await button(page,'Sign in').click()
  await expect(button(page,'New customer')).toBeVisible()
}

async function customer(page:Page,name:string,mail:string){
  await field(page,'name').fill(name)
  await field(page,'email').fill(mail)
  await field(page,'kind').selectOption('Business')
  await field(page,'status').selectOption('Prospect')
}

async function visibleBetweenActions(element:Locator){
  await expect(element).toBeVisible()
  await expect.poll(()=>element.evaluate(node=>{
    const rect=node.getBoundingClientRect()
    const frame=node.closest('dialog')!
    const top=frame.querySelector('header')!.getBoundingClientRect().bottom
    const bottom=frame.querySelector('footer')!.getBoundingClientRect().top
    const hit=document.elementFromPoint(rect.x+rect.width/2,rect.y+rect.height/2)
    return rect.top>=Math.max(0,top)-1 && rect.bottom<=Math.min(innerHeight,bottom)+1 &&
      rect.left>=0 && rect.right<=innerWidth && node.contains(hit)
  })).toBe(true)
}

async function invalid(page:Page,key:string){
  const input=field(page,key)
  await expect(input).toBeFocused()
  await expect(input).toHaveAttribute('aria-invalid','true')
  await expect(input).toHaveAttribute('aria-describedby','error-'+key)
  await visibleBetweenActions(input.locator('..'))
  await visibleBetweenActions(input)
  await visibleBetweenActions(page.locator('#error-'+key))
}

for(const [width,height] of [[1280,800],[390,844],[320,700],[768,1024]]){
  test('dialog and related defaults '+width,async({page})=>{
    await page.setViewportSize({width,height})
    await page.emulateMedia({colorScheme:width===390?'dark':'light'})
    await login(page)
    // Created through the normal UI in the disposable cluster only.
    const name=fixture+' '+width
    const mail=width+'-'+email
    await button(page,'New customer').click()
    await submit(page).click()
    await invalid(page,'name')
    await customer(page,name,'bad-email')
    await submit(page).click()
    await invalid(page,'email')
    await field(page,'email').fill(mail)
    for(const value of ['abc','()-..']){
      await field(page,'phone').fill(value)
      await submit(page).click()
      await invalid(page,'phone')
    }
    await field(page,'phone').fill('(352) 555-0142')
    await field(page,'notes').fill(parentNotes)
    await field(page,'tags').fill('QA, QA, coastal, qa')
    await submit(page).click()
    await expect(page.getByRole('heading',{name})).toBeVisible()
    const path=page.url()
    const number=(await page.locator('.profile .eyebrow').innerText()).split(' ')[0]
    await page.reload()
    await expect(page.locator('.reach a[href="tel:3525550142"]')).toBeVisible()
    await expect(page.getByText('QA, coastal',{exact:true})).toBeVisible()

    for(const [tab,label] of [['Contacts','contact'],['Locations','location'],['Opportunities','opportunity']]){
      if (tab === 'Locations' && await button(page, 'More sections').isVisible()) await button(page, 'More sections').click()
      await button(page,tab).click()
      await button(page,'Add '+label).click()
      await expect(dialog(page).getByText(name,{exact:false})).toBeVisible()
      for(const key of ['name','notes',...(label==='contact'?['email','phone']:[])]){
        await expect(field(page,key)).toHaveValue('')
      }
      await submit(page).click()
      await invalid(page,'name')
      if(label==='contact'){
        await button(page,'Copy customer email and phone').click()
        await expect(field(page,'email')).toHaveValue(mail)
        await expect(field(page,'phone')).toHaveValue('(352) 555-0142')
        await expect(field(page,'name')).toHaveValue('')
        await expect(field(page,'notes')).toHaveValue('')
        await field(page,'name').fill('Mira Quill QA')
        await field(page,'phone').fill('+44 20 7946 0958')
        await field(page,'notes').fill('Only the contact')
        await submit(page).click()
        await expect(page.locator('.reach a[href="tel:+442079460958"]')).toBeVisible()
        await button(page,'Edit').click()
        await expect(field(page,'name')).toHaveValue('Mira Quill QA')
        await expect(field(page,'notes')).toHaveValue('Only the contact')
      }
      await button(page,'Cancel').click()
    }
    await page.goto(path)
    await button(page,'Edit customer').click()
    await expect(field(page,'name')).toHaveValue(name)
    await expect(field(page,'notes')).toHaveValue(parentNotes)
    await expect(field(page,'email')).toHaveValue(mail)
    await expect(field(page,'phone')).toHaveValue('(352) 555-0142')
    await button(page,'Cancel').click()
    await page.locator('.back').click()
    for(const view of ['Directory','Pipeline']){
      await button(page,view).click()
      await button(page,'New customer').click()
      await customer(page,name,mail)
      await field(page,'notes').fill('Retain my draft')
      const response=page.waitForResponse(r=>r.url().endsWith('/api/customers')&&r.request().method()==='POST')
      if(view==='Directory')await submit(page).click()
      else await field(page,'email').press('Enter')
      expect((await response).status()).toBe(409)
      const alert=dialog(page).getByRole('alert')
      await expect(alert).toBeFocused()
      await visibleBetweenActions(alert)
      const link=alert.getByRole('link',{name:'Open '+number})
      await visibleBetweenActions(link)
      await expect(link).toHaveAttribute('href',new URL(path).pathname)
      await expect(field(page,'name')).toHaveValue(name)
      await expect(field(page,'email')).toHaveValue(mail)
      await expect(field(page,'notes')).toHaveValue('Retain my draft')
      if(process.env.CAPTURE)await page.screenshot({path:'test-results/duplicate-'+width+'.png'})
      await button(page,'Cancel').click()
    }
    await button(page,'Directory').click()
    await page.getByRole('searchbox').fill(mail)
    await expect(button(page,'Directory')).toHaveAttribute('aria-pressed','true')
    await expect(page.getByText('1 customer · Development data only')).toBeVisible()
    // Simulate old bad data without inserting invalid records.
    const profilePath='/api'+new URL(path).pathname
    await page.route(url=>url.pathname===profilePath,async route=>{
      const response=await route.fetch()
      await route.fulfill({response,json:{...await response.json(),phone:'abc'}})
    })
    await page.goto(path)
    await expect(page.locator('.reach').getByText('abc')).toBeVisible()
    await expect(page.locator('a[href^="tel:"]')).toHaveCount(0)
    await page.unrouteAll({behavior:'wait'})
  })
}

for(const [width,height,timezoneId] of [[320,700,'America/Los_Angeles'],[390,844,'Pacific/Kiritimati']] as const){
  test.describe('pipeline '+width,()=>{
    test.use({timezoneId})
    test('filter legibility, private navigation and date-only follow-up',async({page})=>{
      await page.setViewportSize({width,height})
      await login(page)
      const name='Tideglass pipeline '+width
      const mail='pipeline-'+width+'@example.test'
      await button(page,'New customer').click()
      await customer(page,name,mail)
      await submit(page).click()
      await button(page,'Opportunities').click()
      await button(page,'Add opportunity').click()
      await field(page,'name').fill('QA Coastal redesign')
      await field(page,'stage').selectOption('Consultation')
      await field(page,'value').fill('425.75')
      await field(page,'follow_up').fill('2026-12-18')
      await submit(page).click()
      await expect(page.getByText('Estimate · $425.75')).toBeVisible()
      await expect(page.getByText('12/18/2026',{exact:true})).toBeVisible()
      await page.locator('.back').click()
      await button(page,'Pipeline').click()
      const search=page.getByRole('searchbox',{name:'Search customers and opportunities'})
      await search.fill('Missing-'+mail)
      await expect(page.getByText('No matching opportunities')).toBeVisible()
      const stage=page.getByLabel('Opportunity filter')
      const status=page.getByLabel('Relationship filter')
      for(const filter of [stage,status]){
        for(const value of await filter.locator('option').allTextContents()){
          await filter.selectOption({label:value})
          const space=await filter.evaluate((el:HTMLSelectElement)=>{
            const canvas=document.createElement('canvas').getContext('2d')!
            canvas.font=getComputedStyle(el).font
            return el.clientWidth-44-canvas.measureText(el.selectedOptions[0].text).width
          })
          expect(space,value).toBeGreaterThanOrEqual(0)
        }
        await filter.selectOption('')
      }
      await stage.selectOption('Consultation')
      await search.fill(mail)
      const match=page.getByRole('link',{name:/QA Coastal redesign/})
      await expect(match).toHaveCount(1)
      await expect(match).toContainText('$425.75')
      await expect(match).toContainText('12/18/2026')
      for(const edit of [false,true]){
        await match.click()
        await expect(button(page,'Edit')).toBeVisible()
        if(edit){
          await button(page,'Edit').click()
          await expect(field(page,'follow_up')).toHaveValue('2026-12-18')
          await field(page,'stage').selectOption('Scope Development')
          await submit(page).click()
          await expect(dialog(page)).toHaveCount(0)
        }
        await page.goBack()
        await expect(search).toHaveValue(mail)
        await expect(stage).toHaveValue('Consultation')
        expect(decodeURIComponent(page.url())).not.toContain(mail)
        if(edit)await expect(page.getByText('No matching opportunities')).toBeVisible()
        else await expect(match).toBeVisible()
      }
      await stage.selectOption('Scope Development')
      await expect(match).toHaveCount(1)
      await expect(search).toHaveValue(mail)
    })
  })
}
