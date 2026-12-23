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
    if(route.request().url().includes('view=readiness')) {
      await route.fulfill({json:{testOnly:true,items:[
        {...common,id:'q',purpose:'quote',state:'accepted',total:40000},
        {...common,id:'d',purpose:'deposit',state:'partially_paid',total:20000,credited:7500,remaining:12500},
        {...common,id:'s',purpose:'agreement',state:'completed'},
      ]}})
      return
    }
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
  const deposit=page.getByRole('button',{name:/Deposit .*125.00 remaining/})
  await expect(deposit).toBeVisible()
  await snap('opportunity')
  const measure=async()=>page.evaluate(()=>window.scrollY)
  const origin=await measure()
  await deposit.click()
  const paid=page.getByRole('dialog').getByText('USD 75.00 applied of 200.00',{exact:true})
  await expect(paid).toBeVisible()
  await paid.scrollIntoViewIfNeeded()
  await snap('deposit')
  console.log(width,'deposit scroll delta',await measure()-origin)
  await page.keyboard.press('Escape')
  await expect(deposit).toBeFocused()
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

test('Readiness never promotes missing or uncertain evidence', async ({page})=>{
  const common={enabled:true,valid:true,checked:'2026-12-21T13:00:00Z',state:'paid'}
  const quote={...common,id:'q',purpose:'quote',state:'accepted',total:40000}
  const deposit={...common,id:'d',purpose:'deposit',total:20000,credited:20000,remaining:0}
  const agreement={...common,id:'s',purpose:'agreement',state:'completed'}
  let response:object={items:[]}
  let status=200
  await page.route('**/api/provider-links/opportunity/*',async route=>{
    expect(route.request().method()).toBe('GET')
    expect(route.request().url()).toContain('view=readiness')
    await route.fulfill({status,json:response})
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
  const panel=page.getByRole('region',{name:'Project readiness'})
  await expect(panel).toContainText('Quote not linked')
  await expect(panel).not.toContainText('$')
  async function check(items:object[],text:string,extra={}) {
    response={items,...extra}
    await page.reload()
    await expect(panel).toContainText(text)
  }
  await check([quote],'Service agreement not linked')
  await check([quote,agreement,{...deposit,purpose:'balance'}],'Deposit not linked')
  await check([quote,deposit,{...agreement,state:'pending'}],'Pending')
  await check([quote,agreement,{...deposit,stale:true}],'Verification overdue')
  await expect(panel).not.toContainText('$0.00 remaining')
  await check([quote,agreement,{...deposit,enabled:false}],'Checks paused')
  await check([quote,agreement,deposit,{...deposit,id:'d2'}],'2 records · Review required')
  await check([quote,agreement,{...deposit,problem:true}],'Review required',{project:{id:'fixture',status:'On hold'}})
  await expect(panel.getByRole('link',{name:/Open project/})).toHaveAttribute('href','/projects/fixture')
  status=403
  await page.reload()
  await expect(page.getByText(/Project readiness unavailable/)).toBeVisible()
  await expect(panel).toHaveCount(0)
})
