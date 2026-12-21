import { expect, test } from '@playwright/test'
import { mkdirSync } from 'node:fs'

test.use({baseURL:'https://localhost:18443',ignoreHTTPSErrors:true,hasTouch:true})
const output = process.env.REFINEMENT_CAPTURE
test.skip(!output, 'Set REFINEMENT_CAPTURE to an absolute directory for isolated usability captures')
for(const width of [390,1440]) test('Readiness and design deadline baseline '+width,async({page})=>{
  await page.setViewportSize({width,height:width===390?844:900})
  const dir=output+'/'+width
  mkdirSync(dir,{recursive:true})
  const snap=async(name:string)=>{
    await page.evaluate(()=>document.fonts.ready)
    await page.screenshot({path:dir+'/'+name+'.png',animations:'disabled'})
  }
  const checked='2026-12-21T14:00:00Z'
  const common={enabled:true,valid:true,checked,version:1,history:[],payments:null,provider:'inkvoice'}
  await page.route('**/api/provider-links/opportunity/*',async route=>{
    expect(route.request().method()).toBe('GET')
    await route.fulfill({json:{providers:['inkvoice','docuseal'],discovery:[],candidates:[],items:[
      {...common,id:'q',purpose:'quote',state:'accepted',detail:'USD 400.00'},
      {...common,id:'d',purpose:'deposit',state:'partially_paid',detail:'USD 75.00 applied of 200.00',payments:['USD 75.00']},
      {...common,id:'s',provider:'docuseal',purpose:'agreement',state:'completed',detail:'Scope of work'},
    ]}})
  })
  await page.goto('/service')
  await page.getByLabel('Username',{exact:true}).fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button',{name:'Sign in'}).click()
  const search=page.getByLabel('Find service records')
  await search.fill('Synthetic site project')
  await search.press('Enter')
  await page.locator('.svcCard').filter({hasText:'Synthetic site project'}).click()
  await page.getByRole('link',{name:'Open opportunity'}).click()
  const panel=page.locator('.providerLinks').first()
  await expect(panel).toBeVisible()
  await snap('opportunity')
  const measure=async()=>page.evaluate(()=>window.scrollY)
  const origin=await measure()
  await panel.locator('summary').click()
  const paid=panel.getByText('USD 75.00 applied of 200.00',{exact:true})
  await expect(paid).toBeVisible()
  await paid.scrollIntoViewIfNeeded()
  await snap('deposit')
  console.log(width,'deposit scroll delta',await measure()-origin)
  await page.goto('/business')
  await page.getByRole('button',{name:'New workflow',exact:true}).click()
  const interval=page.getByLabel('Interval',{exact:true}).last()
  await expect(interval).toHaveValue('72')
  await snap('workflow')
  const start=await measure()
  await interval.click()
  await interval.fill('84')
  await snap('deadline')
  console.log(width,'deadline scroll delta',await measure()-start)
})
