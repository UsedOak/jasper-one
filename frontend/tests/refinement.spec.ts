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
  await page.getByRole('button',{name:'3 · Actions',exact:true}).click()
  await expect(page.locator('.actionCard')).toHaveCount(3)
  const previewCard=page.locator('.actionCard').filter({hasText:'Produce first customer design preview'})
  await expect(previewCard).toContainText('due 72 hours after the workflow trigger')
  await snap('workflow')
  const start=await measure()
  await page.getByRole('button',{name:'Edit Produce first customer design preview',exact:true}).click()
  const editor=page.getByRole('dialog',{name:'Edit action'})
  await expect(editor).toBeVisible()
  const amount=editor.getByLabel('Amount',{exact:true})
  await expect(amount).toHaveValue('72')
  await amount.click()
  await amount.fill('84')
  await expect(editor.locator('.deadlineSummary')).toContainText('due 84 hours after the workflow trigger')
  await snap('deadline')
  console.log(width,'deadline scroll delta',await measure()-start)
  await editor.getByRole('button',{name:'Cancel',exact:true}).click()
  await expect(page.getByRole('button',{name:'Edit Produce first customer design preview',exact:true})).toBeFocused()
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
test('Existing workflow round-trips through the builder with equivalent definitions and dependencies', async ({page})=>{
  const row=(data:object)=>({condition:'Always',type:'Action',unit:'Immediately',amount:1,priority:'Standard',party:'Operator',criteria:'Manual',anchor:'Activation',deps:[],base:'',fixed:'',notify:false,...data})
  const spec={name:'Fixture prepared',description:'Synthetic builder round-trip',trigger:'Deposit verified',module:'Projects',category:'Website',classification:'',completedName:'',condition:'Always',enabled:true,holidays:['2026-12-25'],rows:[
    row({key:'domain',title:'Purchase domain',priority:'High',condition:'Needs domain'}),
    row({key:'hosting',title:'Purchase hosting',priority:'High',condition:'Needs hosting'}),
    row({key:'preview',title:'Prepare first design preview',unit:'Hours',amount:72,anchor:'Event',deps:['domain','hosting']}),
    row({key:'review',title:'Review first preview',unit:'Business days',amount:2,anchor:'Prerequisite',base:'preview',deps:['domain','preview'],notify:true}),
    row({key:'archive',title:'Archive kickoff notes',unit:'Fixed',fixed:'2026-12-24T09:00'}),
  ]}
  const catalog={serviceTriggers:['Intake review','Ticket created','Ticket waiting','Follow-up scheduled','Order drafted','Authorization requested','Authorization verified','Order scheduled','Work completed','Billing review'],triggers:['Synthetic project kickoff','project.created','project.updated','project.equipment_linked','project.material_linked','Action completed','Deposit attested','Customer approval','Customer feedback','Work requested','Website release verified','Deposit verified','Agreement executed','Review requested','Preview ready','Revision requested','Handoff requested','Work recorded'],manual:['Deposit attested','Customer approval','Customer feedback','Work requested'],events:['Review requested','Preview ready','Revision requested','Handoff requested','Work recorded'],criteria:['Manual','Deposit verified','Agreement executed'],conditions:['Always','Needs domain','Has domain','Needs hosting','Has hosting','WordPress','Static','Other'],units:['Immediately','Hours','Calendar days','Business days','Weeks','Fixed','None'],priorities:['Critical','High','Standard','Informational'],parties:['Operator','Customer','External provider'],states:['Pending prerequisites','Ready','In progress','Waiting','On hold','Completed','Skipped','Cancelled'],timezone:'America/New_York'}
  let saved:any=null
  let recipes=[{id:'r1',series:'series1',version:1,spec,actor:'operator',at:'2026-12-21T12:00:00Z'}]
  await page.route('**/api/workflows',async route=>{
    const body=route.request().postDataJSON()
    if(body.action==='catalog') return route.fulfill({json:{...catalog,recipes}})
    if(body.action==='simulate') return route.fulfill({json:{simulation:[]}})
    if(body.action==='save'){
      saved=body
      recipes=[{id:'r2',series:'series1',version:2,spec:body.spec,actor:'operator',at:'2026-12-23T12:00:00Z'}]
      return route.fulfill({json:recipes[0]})
    }
    return route.continue()
  })
  await page.goto('/business')
  await page.getByLabel('Username',{exact:true}).fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button',{name:'Sign in'}).click()
  await expect(page.getByRole('button',{name:'Edit workflow',exact:true})).toBeVisible()
  await page.getByRole('button',{name:'Edit workflow',exact:true}).click()
  await expect(page.getByLabel('Workflow name',{exact:true})).toHaveValue('Fixture prepared')
  await expect(page.locator('.lockedField')).toContainText('Module')
  await expect(page.getByRole('combobox',{name:'Module'})).toHaveCount(0)
  await page.getByRole('button',{name:'3 · Actions',exact:true}).click()
  await expect(page.locator('.actionCard')).toHaveCount(5)
  for(const width of [320,390,768,1024,1440]){
    await page.setViewportSize({width,height:900})
    expect(await page.locator('.builder').evaluate(el=>el.scrollWidth-el.clientWidth)).toBeLessThan(3)
  }
  await page.setViewportSize({width:1280,height:720})
  await expect(page.locator('.actionCard').filter({hasText:'Review first preview'})).toContainText('Requires Purchase domain, Prepare first design preview')
  await page.getByRole('button',{name:'Move Prepare first design preview up',exact:true}).click()
  await expect(page.getByRole('alert')).toContainText('“Prepare first design preview” requires “Purchase hosting”')
  await page.getByRole('button',{name:'Edit Prepare first design preview',exact:true}).click()
  const editor=page.getByRole('dialog',{name:'Edit action'})
  await expect(editor.getByRole('combobox',{name:'Unit',exact:true})).toHaveValue('Hours')
  await expect(editor.getByRole('combobox',{name:'Starting point',exact:true})).toHaveValue('Event')
  await expect(editor.locator('.chipList')).toContainText('Purchase domain')
  await editor.getByLabel('Amount',{exact:true}).fill('84')
  await editor.getByRole('button',{name:'Apply changes',exact:true}).click()
  await expect(page.locator('.actionCard').filter({has:page.getByText('Prepare first design preview',{exact:true})})).toContainText('due 84 hours after the workflow trigger')
  await page.getByRole('button',{name:'Edit Review first preview',exact:true}).click()
  const reviewEditor=page.getByRole('dialog',{name:'Edit action'})
  await expect(reviewEditor.locator('.deadlineWarning')).toContainText('still incomplete')
  await reviewEditor.getByRole('button',{name:'Cancel',exact:true}).click()
  await page.getByRole('button',{name:'2 · Trigger',exact:true}).click()
  await expect(page.locator('.holidayEditor')).toContainText('Dec 25, 2026')
  await page.getByLabel('Add business holiday',{exact:true}).fill('2026-12-25')
  await page.getByRole('button',{name:'Add holiday',exact:true}).click()
  await expect(page.getByText('That date is already listed.')).toBeVisible()
  await page.getByLabel('Add business holiday',{exact:true}).fill('2026-12-31')
  await page.getByRole('button',{name:'Add holiday',exact:true}).click()
  await page.getByRole('button',{name:'4 · Review',exact:true}).click()
  await expect(page.getByRole('region',{name:'Review'})).toContainText('Changes in this revision')
  await expect(page.getByRole('region',{name:'Review'})).toContainText('84 hours after the workflow trigger')
  await page.getByRole('button',{name:'Run simulation',exact:true}).click()
  await expect(page.getByText('Simulation · No actions saved')).toBeVisible()
  await page.getByLabel('Reason for configuration',{exact:true}).fill('Synthetic deadline refinement')
  await page.getByLabel('I reviewed the workflow and its effects',{exact:true}).check()
  await page.getByRole('button',{name:'Save revision',exact:true}).click()
  await expect.poll(()=>saved?.spec?.rows?.find((item:any)=>item.key==='preview')?.amount).toBe(84)
  expect(saved.version).toBe(1)
  expect(saved.spec.name).toBe('Fixture prepared')
  expect(saved.spec.rows.map((item:any)=>item.key)).toEqual(['domain','hosting','preview','review','archive'])
  expect(saved.spec.rows.find((item:any)=>item.key==='domain').condition).toBe('Needs domain')
  expect(saved.spec.rows.find((item:any)=>item.key==='preview').deps).toEqual(['domain','hosting'])
  expect(saved.spec.rows.find((item:any)=>item.key==='preview').anchor).toBe('Event')
  expect(saved.spec.rows.find((item:any)=>item.key==='preview').unit).toBe('Hours')
  const reviewRow=saved.spec.rows.find((item:any)=>item.key==='review')
  expect(reviewRow.deps).toEqual(['domain','preview'])
  expect(reviewRow.anchor).toBe('Prerequisite')
  expect(reviewRow.base).toBe('preview')
  expect(reviewRow.unit).toBe('Business days')
  expect(reviewRow.notify).toBe(true)
  const archiveRow=saved.spec.rows.find((item:any)=>item.key==='archive')
  expect(archiveRow.unit).toBe('Fixed')
  expect(archiveRow.fixed).toBe('2026-12-24T09:00')
  expect(saved.spec.holidays).toEqual(['2026-12-25','2026-12-31'])
  expect(saved.spec.enabled).toBe(true)
})
