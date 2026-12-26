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
  const timing=previewCard.getByRole("button",{name:/Change timing for/})
  await timing.click()
  await expect(amount).toBeFocused()
  await expect(amount).toBeInViewport()
  await page.keyboard.press("Escape")
  await expect(timing).toBeFocused()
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
  await check([quote,deposit,{...agreement,state:'pending'}],'Waiting for signature')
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

test('Workflow directory, active work and testing stay separate', async ({page})=>{
  test.setTimeout(120000)
  const baseRow={condition:'Always',type:'Action',unit:'Immediately',amount:1,priority:'Standard',party:'Operator',criteria:'Manual',anchor:'Activation',deps:[],base:'',fixed:'',notify:false}
  const spec={name:'Website onboarding',description:'Onboard a new website customer.',trigger:'Deposit verified',module:'Projects',category:'Website',classification:'',completedName:'',condition:'Always',enabled:true,holidays:[],rows:[
    {...baseRow,key:'domain',title:'Purchase domain'},
    {...baseRow,key:'hosting',title:'Purchase hosting',deps:['domain']},
    {...baseRow,key:'design',title:'Prepare design',deps:['hosting']},
  ]}
  const templateSpec={name:'Website kickoff template',description:'Start a website job from a verified deposit.',trigger:'Synthetic project kickoff',module:'Projects',category:'Website',classification:'',completedName:'',condition:'Always',enabled:false,holidays:[],kickoff:{percent:25,platform:'Static'},rows:[{...baseRow,key:'scope',title:'Confirm scope'}]}
  const catalog={serviceTriggers:[],triggers:['Deposit verified'],manual:['Work requested'],events:[],criteria:['Manual'],conditions:['Always'],units:['Immediately'],priorities:['Critical','High','Standard','Informational'],parties:['Operator','Customer','External provider'],states:['Pending prerequisites','Ready','In progress','Waiting','On hold','Completed','Skipped','Cancelled'],timezone:'America/New_York'}
  const recipes=[
    {id:'r2',series:'deposit-series',version:2,spec,actor:'operator',at:'2026-12-22T12:00:00Z'},
    {id:'r1',series:'deposit-series',version:1,spec:{...spec,enabled:false},actor:'operator',at:'2026-12-20T12:00:00Z'},
    {id:'t1',series:'template-series',version:1,spec:templateSpec,actor:'operator',at:'2026-12-21T12:00:00Z'},
  ]
  const item=(data:object)=>({id:'i',title:'Item',state:'Ready',party:'Operator',priority:'Standard',timing:'Due today',deadline:'2026-12-23T18:00:00Z',original:'2026-12-23T18:00:00Z',activated:'2026-12-21T18:00:00Z',completed:'',event:'Deposit verified',origin:'Inkvoice',revision:2,type:'Action',criteria:'Manual',series:'deposit-series',version:1,signal:'s',project:'p1',projectName:'Oak Ridge project',projectStatus:'In progress',customerId:'c1',customerName:'Oak Ridge Services',opportunityId:'o1',opportunityName:'Essential website',workflow:'Website onboarding',lane:'ready',overdue:false,waitingFor:[],dependents:[],evidence:[],waitingReason:'',hold:null,test:false,...data})
  const activeData={
    lanes:{
      overdue:[item({id:'late',title:'Confirm hosting renewal',state:'On hold',overdue:true,timing:'Overdue',deadline:'2026-12-20T14:00:00Z',original:'2026-12-20T14:00:00Z',priority:'Critical',lane:'overdue',hold:{kind:'automatic',reason:'Workflow evidence needs review.'},evidence:['Waiting for full balance payment of USD 200.00.'],dependents:['Prepare design']})],
      ready:[item({id:'ready',title:'Purchase domain',priority:'High',lane:'ready'})],
      waiting:[item({id:'waiting',title:'Prepare design',state:'Pending prerequisites',timing:'Upcoming',lane:'waiting',waitingFor:['Purchase domain'],waitingReason:'Waiting for Purchase domain'})],
      hold:[item({id:'manual',title:'Call customer',state:'On hold',lane:'hold',hold:{kind:'manual',reason:'Set by an operator. Resume with a reason in the project.'}}),item({id:'auto-hold',title:'Review hold evidence',state:'On hold',lane:'hold',hold:{kind:'automatic',reason:'Workflow evidence needs review.'},evidence:['Waiting for full balance payment of USD 200.00.']})],
      upcoming:[item({id:'up',title:'Review launch',timing:'Upcoming',lane:'upcoming'})],
    },
    failed:[{id:'f1',name:'Work requested',project:'p1',projectName:'Oak Ridge project',customerId:'c1',customerName:'Oak Ridge Services',failures:2,retry:null,origin:'Synthetic test',series:'deposit-series',test:true,evidence:['Synthetic failure']}],
    workflows:{'deposit-series':{active:5,projects:1,completed:1},'template-series':{active:0,projects:0,completed:0}},
    summary:{overdue:1,ready:1,waiting:1,hold:2,upcoming:1,failed:1},
    at:'2026-12-23T14:00:00Z',
  }
  const simulation=[
    {config:{key:'domain',title:'Purchase domain'},state:'Skipped',deadline:null},
    {config:{key:'hosting',title:'Purchase hosting'},state:'Ready',deadline:'2026-12-24T14:00:00Z'},
  ]
  let simulateBody:any=null
  await page.route('**/api/workflows',async route=>{
    const body=route.request().postDataJSON()
    if(body.action==='catalog') return route.fulfill({json:{...catalog,recipes}})
    if(body.action==='active') return route.fulfill({json:activeData})
    if(body.action==='kickoffs') return route.fulfill({json:{rows:[],more:false}})
    if(body.action==='simulate'){
      simulateBody=body
      return route.fulfill({json:{simulation}})
    }
    throw Error('Unexpected workflow action '+body.action)
  })
  await page.setViewportSize({width:1440,height:900})
  await page.goto('/business')
  await page.getByLabel('Username',{exact:true}).fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button',{name:'Sign in'}).click()
  await expect(page.getByRole('heading',{level:1,name:'Workflows'})).toBeVisible()
  const nav=page.getByRole('navigation',{name:'Workflow workspace'})
  await expect(nav.getByRole('link',{name:'Workflows',exact:true})).toHaveAttribute('aria-current','page')
  const workflowCard=page.locator('.workflowCard').filter({hasText:'Website onboarding'})
  const templateCard=page.locator('.workflowCard').filter({hasText:'Website kickoff template'})
  await expect(workflowCard).toContainText('Website onboarding · v2')
  await expect(workflowCard).toContainText('Enabled')
  await expect(workflowCard).toContainText('Workflow')
  await expect(workflowCard).toContainText('Projects · Website · All services')
  await expect(workflowCard).toContainText('When the required deposit is verified, create three actions for Purchase domain, Purchase hosting and Prepare design.')
  await expect(workflowCard).toContainText('3 outcomes · 3 actions · 0 internal events · Version 2')
  await expect(workflowCard).toContainText('1 project · 5 open items')
  await expect(templateCard).toContainText('Kickoff template')
  await expect(templateCard).toContainText('25% deposit · Static · Synthetic only')
  await expect(templateCard).toContainText('Disabled')
  await page.evaluate(()=>document.fonts.ready)
  await page.screenshot({path:output!+'/directory-1440.png',fullPage:true,animations:'disabled'})
  const search=page.getByLabel('Search workflows',{exact:true})
  await search.fill('onboarding')
  await expect(workflowCard).toBeVisible()
  await expect(templateCard).toHaveCount(0)
  await page.reload()
  await expect(page.getByLabel('Search workflows',{exact:true})).toHaveValue('onboarding')
  await expect(workflowCard).toBeVisible()
  await page.getByLabel('Search workflows',{exact:true}).fill('')
  await page.getByLabel('Workflow state filter',{exact:true}).selectOption('disabled')
  await expect(templateCard).toBeVisible()
  await expect(workflowCard).toHaveCount(0)
  await page.getByLabel('Workflow state filter',{exact:true}).selectOption('all')
  await workflowCard.getByRole('button',{name:'History',exact:true}).click()
  const history=page.getByRole('region',{name:'Revision history for Website onboarding'})
  await expect(history).toContainText('Revision history (2)')
  await expect(history).toContainText('v2')
  await expect(history).toContainText('v1')
  await expect(history).toContainText('Current')
  await expect(history.locator('.wfRevision').filter({hasText:'v1'})).toContainText('Disabled')
  await expect(history).toContainText('Execution history stays with each linked project')
  await workflowCard.getByRole('button',{name:'History',exact:true}).click()
  await expect(history).toHaveCount(0)
  await workflowCard.locator('summary',{hasText:'More'}).click()
  await workflowCard.getByRole('button',{name:'View active work',exact:true}).click()
  await expect(page).toHaveURL(/view=active/)
  await expect(page).toHaveURL(/series=deposit-series/)
  await expect(page.getByRole('heading',{level:1,name:'Active work'})).toBeVisible()
  await expect(nav.getByRole('link',{name:'Active work',exact:true})).toHaveAttribute('aria-current','page')
  const summary=page.locator('.activeSummary')
  await expect(summary).toContainText('1 failed test event needs review')
  await expect(summary.locator('.testFailureNotice')).toContainText('Work requested · Oak Ridge project · 2 failed attempts')
  await expect(summary).toContainText('Workflow filter · Website onboarding')
  await expect(summary).toContainText('Test only · Synthetic')
  const overdue=page.getByRole('region',{name:'Overdue',exact:true})
  await expect(overdue).toContainText('Confirm hosting renewal')
  await expect(overdue).toContainText('Overdue and on hold — Automatic hold: Workflow evidence needs review.')
  await expect(overdue.locator('.lateTag')).toContainText('Overdue')
  await expect(overdue.locator('.typeTag').filter({hasText:'Automatic hold'})).toBeVisible()
  await overdue.locator('summary',{hasText:'Details & evidence'}).click()
  await expect(overdue).toContainText('Website onboarding v2 · Inkvoice · Manual')
  await expect(overdue).toContainText('Waiting for full balance payment of USD 200.00.')
  await expect(overdue).toContainText('Prepare design')
  await expect(overdue.getByRole('link',{name:'Essential website'})).toHaveAttribute('href','/customers/c1?tab=opportunities#o1')
  await expect(overdue).toContainText('Review the original evidence in Testing. Resuming held work requires an explicit reason and current evidence.')
  const ready=page.getByRole('region',{name:'Ready now',exact:true})
  await expect(ready).toContainText('Purchase domain')
  await expect(ready).toContainText('Next available action · ready now · High')
  const waiting=page.getByRole('region',{name:'Waiting or blocked',exact:true})
  await expect(waiting).toContainText('Prepare design')
  await expect(waiting).toContainText('Waiting for Purchase domain')
  await expect(waiting).toContainText('Responsible: Operator')
  const holds=page.getByRole('region',{name:'On hold',exact:true})
  await expect(holds).toContainText('Call customer')
  await expect(holds).toContainText('Manual hold · Set by an operator. Resume with a reason in the project.')
  await expect(holds).toContainText('Review hold evidence')
  await expect(holds).toContainText('Automatic hold · Workflow evidence needs review.')
  const upcoming=page.getByRole('region',{name:'Upcoming',exact:true})
  await expect(upcoming).toContainText('Review launch')
  await expect(upcoming).toContainText('Available now · upcoming deadline · Upcoming')
  const failed=page.getByRole('region',{name:'Failed event attempts',exact:true})
  await expect(failed).toContainText('Work requested')
  await expect(failed).toContainText('Test only · Synthetic')
  await expect(failed).toContainText('2 failed attempts · Needs review')
  await page.evaluate(()=>document.fonts.ready)
  await page.screenshot({path:output!+'/active-1440.png',fullPage:true,animations:'disabled'})
  await page.getByRole('button',{name:'Overdue · 1',exact:true}).click()
  await expect(page).toHaveURL(/group=overdue/)
  await expect(page.getByRole('region',{name:'Overdue',exact:true})).toBeVisible()
  await expect(page.getByRole('region',{name:'Ready now',exact:true})).toHaveCount(0)
  await page.reload()
  await expect(page.getByRole('region',{name:'Overdue',exact:true})).toBeVisible()
  await expect(page.getByRole('region',{name:'On hold',exact:true})).toHaveCount(0)
  await page.getByRole('button',{name:'All · 7',exact:true}).click()
  await page.getByRole('button',{name:'Clear workflow filter',exact:true}).click()
  await expect(summary).not.toContainText('Workflow filter')
  await expect(page.getByRole('region',{name:'On hold',exact:true})).toBeVisible()
  await nav.getByRole('link',{name:'Testing',exact:true}).click()
  await expect(page.getByRole('heading',{level:1,name:'Testing'})).toBeVisible()
  await expect(nav.getByRole('link',{name:'Testing',exact:true})).toHaveAttribute('aria-current','page')
  await expect(page.locator('.testNotice')).toContainText('Test only · Synthetic')
  await expect(page.locator('.testNotice')).toContainText('does not create real work, payments or signatures')
  const scenarios=page.getByRole('region',{name:'Synthetic scenarios'})
  await expect(scenarios).toContainText('Test only · Synthetic')
  await scenarios.getByLabel('Scenario workflow',{exact:true}).selectOption('deposit-series')
  await expect(scenarios).toContainText('Website onboarding · v2')
  await expect(scenarios).toContainText('When the required deposit is verified, create three actions')
  await scenarios.getByRole('button',{name:'Run synthetic simulation',exact:true}).click()
  await expect(scenarios).toContainText('Simulation · No actions saved')
  await expect(scenarios).toContainText('Purchase hosting · Ready')
  await expect(scenarios).toContainText('Purchase domain · Skipped · Condition not met')
  expect(simulateBody?.action).toBe('simulate')
  expect(simulateBody?.series).toBe('deposit-series')
  expect(simulateBody?.version).toBe(2)
  const enrollments=page.getByRole('region',{name:'Synthetic kickoffs'})
  await expect(enrollments).toContainText('Test only · Synthetic')
  await expect(enrollments).toContainText('No visible enrollments')
  const diagnostics=page.getByRole('region',{name:'Test diagnostics'})
  await expect(diagnostics).toContainText('Test only · Synthetic')
  await expect(diagnostics).toContainText('1 failed test event attempt needs review.')
  await expect(diagnostics).toContainText('Work requested · Oak Ridge project')
  await expect(diagnostics).toContainText('2 failed attempts · Needs review')
  await page.evaluate(()=>document.fonts.ready)
  await page.screenshot({path:output!+'/testing-1440.png',fullPage:true,animations:'disabled'})
  const noOverflow=async(label:string)=>{
    for(const width of [320,390,768,1440]){
      await page.setViewportSize({width,height:900})
      const issue=await page.evaluate(()=>{
        const root=document.documentElement
        const area=document.querySelector<HTMLElement>('.projectArea')
        return (root.scrollWidth>root.clientWidth+3?'document':null)||(area&&area.scrollWidth>area.clientWidth+3?'projectArea':null)
      })
      expect(issue,label+' '+width).toBeNull()
      if(width===390){
        await page.evaluate(()=>document.fonts.ready)
        await page.screenshot({path:output!+'/'+label+'-390.png',fullPage:true,animations:'disabled'})
      }
    }
    await page.setViewportSize({width:1440,height:900})
  }
  await noOverflow('testing')
  await nav.getByRole('link',{name:'Active work',exact:true}).click()
  await expect(page.getByRole('heading',{level:1,name:'Active work'})).toBeVisible()
  await noOverflow('active')
  await nav.getByRole('link',{name:'Workflows',exact:true}).click()
  await expect(workflowCard).toBeVisible()
  await noOverflow('directory')
  await page.getByLabel('Search workflows',{exact:true}).fill('hosting')
  await workflowCard.getByRole('button',{name:'Test',exact:true}).click()
  await expect(page).toHaveURL(/view=testing/)
  await expect(page).toHaveURL(/series=deposit-series/)
  await expect(page.getByRole('heading',{level:1,name:'Testing'})).toBeVisible()
  await expect(page.getByLabel('Scenario workflow',{exact:true})).toHaveValue('deposit-series')
  await page.reload()
  await expect(page.getByLabel('Scenario workflow',{exact:true})).toHaveValue('deposit-series')
  await expect(page.getByRole('region',{name:'Synthetic scenarios'})).toContainText('Website onboarding · v2')
  await page.goBack()
  await expect(page).toHaveURL(/q=hosting/)
  await expect(page.getByLabel('Search workflows',{exact:true})).toHaveValue('hosting')
  await expect(page.locator('.workflowCard').filter({hasText:'Website onboarding'})).toBeVisible()
  await expect(page.locator('.workflowCard').filter({hasText:'Website kickoff template'})).toHaveCount(0)
})

test('Project workspace leads with work, separates holds and shows closeout requirements', async ({page})=>{
  test.setTimeout(120000)
  await page.setViewportSize({width:1440,height:900})
  await page.goto('/business')
  await page.getByLabel('Username',{exact:true}).fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button',{name:'Sign in'}).click()
  await expect(page.getByRole('heading',{level:1,name:'Workflows'})).toBeVisible()
  const {csrf}=await (await page.request.get('/api/session')).json()
  const headers={'X-CSRFToken':csrf,Referer:'https://localhost:18443/'}
  const customer=await (await page.request.post('/api/customers',{headers,data:{data:{name:'Synthetic Workspace Customer',kind:'Business',status:'Prospect'}}})).json()
  expect(customer.id).toBeTruthy()
  const created=await (await page.request.post('/api/projects',{headers,data:{action:'create',customer:customer.id,kind:'Infrastructure',name:'Workspace project',status:'Planning'}})).json()
  expect(created.id).toBeTruthy()
  const edited=await page.request.post('/api/projects',{headers,data:{action:'edit',id:created.id,version:created.version,name:'Workspace project',status:'In progress',description:'Synthetic workspace',scope:'Replace the website',notes:'',milestones:[{name:'Review mockups',expected:'2026-12-30',actual:''}],checklist:[{name:'Confirm equipment list',done:false}],network:[]}})
  expect(edited.ok()).toBeTruthy()
  const project=await edited.json()
  expect(project.status).toBe('In progress')
  const baseRow={condition:'Always',type:'Action',unit:'Immediately',amount:1,priority:'Standard',party:'Operator',criteria:'Manual',anchor:'Activation',deps:[],base:'',fixed:'',notify:false}
  const catalog={serviceTriggers:[],triggers:['Deposit verified'],manual:['Work requested'],events:[],criteria:['Manual'],conditions:['Always'],units:['Immediately'],priorities:['Critical','High','Standard','Informational'],parties:['Operator','Customer','External provider'],states:['Pending prerequisites','Ready','In progress','Waiting','On hold','Completed','Skipped','Cancelled'],timezone:'America/New_York',recipes:[{id:'r2',series:'workspace-series',version:2,spec:{name:'Workspace flow',description:'',trigger:'Deposit verified',module:'Projects',category:'Website',classification:'',completedName:'',condition:'Always',enabled:true,holidays:[],rows:[{...baseRow,key:'domain',title:'Purchase domain'}]},actor:'operator',at:'2026-12-21T12:00:00Z'}]}
  const task=(data:object)=>({id:'t',title:'Action',state:'Ready',party:'Operator',priority:'Standard',timing:'Due today',deadline:'2026-12-23T18:00:00Z',original:'2026-12-23T18:00:00Z',activated:'2026-12-21T18:00:00Z',completed:'',event:'Deposit verified',origin:'Inkvoice',revision:2,type:'Action',criteria:'Manual',series:'workspace-series',signal:'sig',project:project.id,projectName:'Workspace project',version:2,waitingFor:[],dependents:[],evidence:[],hold:null,...data})
  let board:any={
    tasks:[
      task({id:'t1',title:'Renew hosting',state:'On hold',priority:'Critical',timing:'Overdue',deadline:'2026-12-20T14:00:00Z',original:'2026-12-20T14:00:00Z',activated:'2026-12-18T14:00:00Z',hold:{kind:'automatic',reason:'Workflow evidence needs review.'},dependents:['Prepare design']}),
      task({id:'t2',title:'Purchase domain',priority:'High',version:1,dependents:['Prepare design']}),
      task({id:'t3',title:'Prepare design',timing:'Upcoming',deadline:'2026-12-28T15:00:00Z',original:'2026-12-28T15:00:00Z',version:1}),
      task({id:'t4',title:'Collect brand files',state:'Waiting',party:'Customer',priority:'High',timing:'Upcoming',deadline:'2026-12-27T15:00:00Z',original:'2026-12-27T15:00:00Z',version:1}),
      task({id:'t5',title:'Call customer',state:'On hold',hold:{kind:'manual',reason:'Set by an operator.'},version:1}),
      task({id:'t6',title:'Confirm scope',state:'Completed',timing:'',completed:'2026-12-22T12:00:00Z',version:1}),
    ],
    history:[{id:'h1',at:'2026-12-22T12:00:00Z',actor:'operator',action:'completed',event:'Deposit verified',origin:'Inkvoice',before:{state:'Ready',priority:'Standard',deadline:'2026-12-22T12:00:00Z'},after:{title:'Confirm scope',state:'Completed',priority:'Standard',deadline:'2026-12-22T12:00:00Z'},reason:'Done'}],
    failures:[{id:'f1',name:'Work requested',failures:2,retry:null}],
    execution:{version:1,enabled:true,status:'In progress',paused:false,held:false,change:false,approval:false,issues:[]},
    test:true,projectStatus:'In progress',editable:true,
  }
  let providerItems:any[]=[
    {id:'scope',purpose:'agreement',group:'Scope of work',state:'completed',enabled:true,checked:'2026-12-23T12:00:00Z',stale:false,busy:false,problem:'',valid:true,detail:'Scope of work'},
    {id:'bal',purpose:'balance',state:'partially_paid',enabled:true,checked:'2026-12-23T12:00:00Z',stale:false,busy:false,problem:'',valid:true,total:60000,credited:30000,remaining:30000,detail:'USD 300.00 applied of 600.00'},
  ]
  await page.route('**/api/workflows',async route=>{
    const body=route.request().postDataJSON()
    if(body.action==='catalog') return route.fulfill({json:catalog})
    if(body.action==='list') return route.fulfill({json:board})
    throw Error('Unexpected workflow action '+body.action)
  })
  await page.route('**/api/provider-links/project/*',async route=>{
    expect(route.request().method()).toBe('GET')
    await route.fulfill({json:{items:providerItems}})
  })
  await page.goto('/projects/'+project.id)
  const hero=page.locator('.projectHero')
  await expect(hero).toContainText('Workspace project')
  await expect(hero.getByRole('link',{name:'Synthetic Workspace Customer'})).toHaveAttribute('href','/customers/'+customer.id+'?tab=projects')
  await expect(hero.locator('.projectState')).toHaveText('In progress')
  await expect(hero).toContainText('Health · Needs attention')
  await expect(hero).toContainText('Test project · Synthetic only')
  await expect(hero.getByRole('button',{name:'Edit project',exact:true})).toBeVisible()
  const closeout=page.getByRole('region',{name:'Project closeout'})
  await expect(closeout).toContainText('Test only · Synthetic')
  await expect(closeout).toContainText('Final payment and signed project acceptance are separate closeout requirements. A scope signature does not count as final acceptance.')
  const balanceRow=closeout.locator('.closeoutRow').filter({hasText:'Final payment'})
  await expect(balanceRow).toContainText('Partially paid · $300.00 of $600.00 received · $300.00 remaining')
  const acceptanceRow=closeout.locator('.closeoutRow').filter({hasText:'Signed project acceptance'})
  await expect(acceptanceRow).toContainText('Not linked')
  await expect(closeout).toContainText('A scope agreement is linked separately. It does not satisfy signed project acceptance.')
  providerItems=[...providerItems,{id:'acc',purpose:'agreement',group:'Project acceptance',state:'pending',enabled:true,checked:'2026-12-23T12:00:00Z',stale:false,busy:false,problem:'',valid:true}]
  await page.reload()
  await expect(closeout.locator('.closeoutRow').filter({hasText:'Signed project acceptance'})).toContainText('Pending')
  await expect(closeout.locator('.closeoutRow').filter({hasText:'Final payment'})).toContainText('Partially paid')
  providerItems=providerItems.map(item=>item.id==='acc'?{...item,state:'completed'}:item)
  await page.reload()
  await expect(closeout.locator('.closeoutRow').filter({hasText:'Signed project acceptance'})).toContainText('Signed')
  await expect(balanceRow).toContainText('Partially paid')
  const work=page.locator('#project-work')
  await expect(work.getByRole('heading',{name:'Project actions',exact:true})).toBeVisible()
  const summary=work.locator('.workSummary')
  await expect(summary).toContainText('Urgent blocked work')
  await expect(summary).toContainText('Renew hosting · Automatic hold · Workflow evidence needs review. · Responsible: Operator')
  await expect(summary).not.toContainText('Manage')
  const workOrder=await work.locator('.workGroup > h3').allTextContents()
  expect(workOrder.slice(0,4)).toEqual(['Overdue','Ready work','Upcoming deadlines','Blocked or waiting'])
  expect(workOrder.slice(4)).toEqual(['History'])
  const overdue=work.getByRole('region',{name:'Overdue',exact:true})
  await expect(overdue).toContainText('Renew hosting')
  await expect(overdue).toContainText('Overdue')
  await expect(overdue).toContainText('Automatic hold · Workflow evidence needs review. · Responsible: Operator')
  const ready=work.getByRole('region',{name:'Ready work',exact:true})
  await expect(ready).toContainText('Purchase domain')
  await expect(ready.getByRole('button',{name:'Manage',exact:true})).toBeVisible()
  const upcoming=work.getByRole('region',{name:'Upcoming deadlines',exact:true})
  await expect(upcoming).toContainText('Prepare design')
  const blocked=work.getByRole('region',{name:'Blocked or waiting',exact:true})
  await expect(blocked).toContainText('Collect brand files')
  await expect(blocked).toContainText('Marked Waiting · Responsible: Customer')
  await expect(blocked).toContainText('Call customer')
  await expect(blocked).toContainText('Manual hold · Set by an operator. · Responsible: Operator')
  const failure=work.getByRole('alert').filter({hasText:'Work requested'})
  await expect(failure).toContainText('Test only · Synthetic')
  await expect(failure).toContainText('2 failed attempts · Needs review')
  const execution=page.getByRole('region',{name:'Synthetic project execution'})
  await expect(execution).toContainText('Test only · Synthetic')
  await expect(execution).toContainText('Change requests and approval holds pause this project. Closeout requires payment in full and a Project Acceptance signed after review begins.')
  await page.evaluate(()=>document.fonts.ready)
  await page.screenshot({path:output!+'/project-1440.png',fullPage:true,animations:'disabled'})
  const closed=work.locator('details.projectDetails').filter({hasText:'Closed outcomes'})
  await expect(closed).not.toHaveAttribute('open','')
  await closed.locator('summary').click()
  await expect(closed).toContainText('Confirm scope')
  const activity=work.locator('details.projectDetails').filter({hasText:'Workflow activity'})
  await expect(activity).not.toHaveAttribute('open','')
  await activity.locator('summary').click()
  await expect(activity).toContainText('Done')
  const plan=page.locator('.projectPlan details')
  await expect(plan).not.toHaveAttribute('open','')
  await expect(plan.locator('summary')).toContainText('Milestones & checklist · 1 milestone · 1 checklist open')
  await plan.locator('summary').click()
  await expect(plan).toContainText('Review mockups')
  await expect(plan).toContainText('Confirm equipment list')
  const readyManage=ready.getByRole('button',{name:'Manage',exact:true})
  await readyManage.click()
  const form=work.locator('form.projectForm')
  await expect(form).toBeVisible()
  await form.getByRole('combobox',{name:'Action status',exact:true}).selectOption('Completed')
  await expect(form).toContainText('Completing this action releases eligible dependents.')
  await expect(form).toContainText('Dependent outcomes: Prepare design. They become eligible after completion.')
  await form.getByRole('button',{name:'Cancel',exact:true}).click()
  await expect(form).toHaveCount(0)
  await expect(readyManage).toBeFocused()
  for(const width of [320,390,768,1440]){
    await page.setViewportSize({width,height:900})
    const issue=await page.evaluate(()=>{
      const root=document.documentElement
      const area=document.querySelector<HTMLElement>('.projectArea')
      return (root.scrollWidth>root.clientWidth+3?'document':null)||(area&&area.scrollWidth>area.clientWidth+3?'projectArea':null)
    })
    expect(issue,'project '+width).toBeNull()
    if(width===768){
      const tabletManage=ready.getByRole('button',{name:'Manage',exact:true})
      await tabletManage.click()
      const tabletForm=work.locator('form.projectForm')
      await expect(tabletForm).toBeVisible()
      await tabletForm.getByRole('button',{name:'Cancel',exact:true}).click()
      await expect(tabletForm).toHaveCount(0)
      await expect(tabletManage).toBeFocused()
    }
    if(width===390){
      await page.evaluate(()=>document.fonts.ready)
      await page.screenshot({path:output!+'/project-390.png',fullPage:true,animations:'disabled'})
    }
  }
  await page.setViewportSize({width:1440,height:900})
  board={...board,execution:{...board.execution,paused:true,change:true,status:'On hold'}}
  await page.reload()
  await expect(hero).toContainText('Health · On hold')
  await expect(hero.getByRole('button',{name:'Review holds',exact:true})).toBeVisible()
  await expect(work.locator('.workHeadline')).toContainText('Project paused · Automatic hold')
})
