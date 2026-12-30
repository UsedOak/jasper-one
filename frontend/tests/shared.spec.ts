import {test,expect,type Page} from '@playwright/test'
import {mkdirSync} from 'node:fs'

test.use({baseURL:'https://localhost:18443',ignoreHTTPSErrors:true,hasTouch:true})
const capture=process.env.PASSE_CAPTURE

const longActionTitle=(n:number)=>`Coordinate the detailed synthetic deliverable ${n} with the customer and confirm the next step`
const row=(data:object)=>({condition:'Always',type:'Action',unit:'Immediately',amount:1,priority:'Standard',party:'Operator',criteria:'Manual',anchor:'Activation',deps:[],base:'',fixed:'',notify:false,...data})
function workflowMock(count=10){
  const rows=Array.from({length:count},(_,i)=>row({key:'step'+(i+1),title:longActionTitle(i+1),unit:i===0?'Immediately':'Hours',amount:i+1,priority:i%3===0?'High':'Standard'}))
  const spec={name:'Synthetic accessibility workflow with a deliberately long descriptive name',description:'Review keyboard access, long labels and many actions across widths and themes.',trigger:'Deposit verified',module:'Projects',category:'Website',classification:'',completedName:'',condition:'Always',enabled:true,holidays:[],rows}
  const catalog={serviceTriggers:[],triggers:['Deposit verified'],manual:['Work requested'],events:[],criteria:['Manual'],conditions:['Always'],units:['Immediately','Hours','Calendar days','Business days','Weeks','Fixed','None'],priorities:['Critical','High','Standard','Informational'],parties:['Operator','Customer','External provider'],states:['Pending prerequisites','Ready','In progress','Waiting','On hold','Completed','Skipped','Cancelled'],timezone:'America/New_York',recipes:[{id:'r1',series:'access-series',version:1,spec,actor:'operator',at:'2026-12-21T12:00:00Z'}]}
  const active={lanes:{overdue:[],ready:[],waiting:[],hold:[],upcoming:[]},failed:[],workflows:{'access-series':{active:0,projects:0,completed:0}},summary:{overdue:0,ready:0,waiting:0,hold:0,upcoming:0,failed:0},at:'2026-12-23T14:00:00Z'}
  return {catalog,active}
}
async function mockWorkflows(page:Page,count=10){
  const {catalog,active}=workflowMock(count)
  await page.route('**/api/workflows',async route=>{
    const body=route.request().postDataJSON()
    if(body.action==='catalog')return route.fulfill({json:catalog})
    if(body.action==='active')return route.fulfill({json:active})
    if(body.action==='kickoffs')return route.fulfill({json:{rows:[],more:false}})
    throw Error('Unexpected workflow action '+body.action)
  })
}
async function signIn(page:Page,keyboard=false){
  await page.goto('/')
  if(keyboard){
    await page.getByLabel('Username',{exact:true}).focus()
    await page.keyboard.type('operator')
    await page.keyboard.press('Tab')
    await expect(page.getByLabel('Password',{exact:true})).toBeFocused()
    await page.keyboard.type(process.env.TEST_PASSWORD!)
    await page.keyboard.press('Tab')
    await page.keyboard.press('Tab')
    await expect(page.getByRole('button',{name:'Sign in',exact:true})).toBeFocused()
    await page.keyboard.press('Enter')
  } else {
    await page.getByLabel('Username',{exact:true}).fill('operator')
    await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
    await page.getByRole('button',{name:'Sign in',exact:true}).click()
  }
  await expect(page.getByRole('heading',{name:'Overview',exact:true})).toBeVisible()
}
async function setTheme(page:Page,theme:'light'|'dark'){
  const dark=await page.locator('.app.dark').count()>0
  if(dark!==(theme==='dark')){
    await page.getByLabel(theme==='dark'?'Use dark theme':'Use light theme').click()
    await expect(page.locator('.app.dark')).toHaveCount(theme==='dark'?1:0)
  }
}
async function snap(page:Page,name:string,width:number,theme:string){
  if(!capture)return
  mkdirSync(capture,{recursive:true})
  await page.evaluate(()=>document.fonts.ready)
  await page.screenshot({path:`${capture}/${name}-${width}-${theme}.png`,fullPage:true,animations:'disabled'})
}
async function expectNoOverflow(page:Page,label:string){
  const issue=await page.evaluate(()=>{
    const root=document.documentElement
    const content=document.querySelector<HTMLElement>('.content')
    return {doc:root.scrollWidth-root.clientWidth,content:content?content.scrollWidth-content.clientWidth:0}
  })
  expect(issue.doc,label+' document').toBeLessThanOrEqual(1)
  expect(issue.content,label+' content').toBeLessThanOrEqual(1)
}
const controls='.theme button,.shell aside button,.shell aside nav a,.shell .menuToggle button,.content button,.content summary,.content select,.content input:not([type=checkbox]):not([type=radio]),.content textarea,.content .flowNav a,.content .back,.content .projectLine a,.content .tabs button'
async function expectTargets(page:Page,label:string,extra=''){
  // Preserve the press/release spring. Measure the resting target once the
  // actual scale transition has completed, including a reversed transition.
  await page.locator('.theme button').evaluateAll(async buttons=>{
    for(const button of buttons){
      getComputedStyle(button).scale
      await Promise.allSettled(button.getAnimations().filter(a=>a instanceof CSSTransition&&a.transitionProperty==='scale').map(a=>a.finished))
    }
  })
  const small=await page.evaluate(({sel,extra})=>{
    const found=[...document.querySelectorAll<HTMLElement>([sel,extra].filter(Boolean).join(','))]
    return found.flatMap(el=>{
      if(el.closest('details:not([open])')&&!el.matches('summary'))return []
      const rect=el.getBoundingClientRect(),style=getComputedStyle(el)
      if(rect.width<=0||rect.height<=0||style.visibility==='hidden'||style.display==='none')return []
      if(rect.height<43.5)return [`${el.tagName}.${el.className}:${(el.textContent||'').trim().slice(0,32)}:${Math.round(rect.height)}`]
      return []
    }).slice(0,8)
  },{sel:controls,extra})
  expect(small,label).toEqual([])
}

test('shared shell, targets and module layouts hold at 320-1440 in both themes',async({page})=>{
  test.setTimeout(300000)
  await mockWorkflows(page,10)
  await page.setViewportSize({width:1440,height:900})
  await signIn(page,true)
  await page.evaluate(()=>{(document.activeElement as HTMLElement | null)?.blur()})
  await page.keyboard.press('Tab')
  const skip=page.getByRole('link',{name:'Skip to main content'})
  await expect(skip).toBeFocused()
  await expect(skip).toBeInViewport()
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL(/#main-content$/)
  await expect(page.locator('#main-content')).toBeFocused()
  await page.setViewportSize({width:390,height:844})
  const menu=page.getByRole('button',{name:'Menu',exact:true})
  await expect(menu).toBeVisible()
  await menu.focus()
  await page.keyboard.press('Enter')
  await expect(menu).toHaveAttribute('aria-expanded','true')
  await expect(page.locator('#navigation')).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(menu).toHaveAttribute('aria-expanded','false')
  await expect(menu).toBeFocused()
  await expect(page.locator('#navigation')).toBeHidden()
  await page.goto('/admin')
  await expect(page.getByRole('heading',{name:'User management',exact:true})).toBeVisible()
  await page.getByRole('link',{name:'System details',exact:true}).click()
  await expect(page.getByRole('heading',{name:'System details',exact:true})).toBeVisible()
  const systemBack=page.locator('.systemPage').getByRole('link',{name:'Admin',exact:true})
  await expect(systemBack).toBeVisible()
  await systemBack.focus()
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL(/\/admin$/)
  await page.getByRole('link',{name:'Integrations',exact:true}).click()
  await expect(page.getByRole('heading',{name:'Integrations',exact:true})).toBeVisible()
  const integrationBack=page.locator('section.identities > a').filter({hasText:'Admin'})
  await expect(integrationBack).toHaveAttribute('href','/admin')
  await integrationBack.focus()
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL(/\/admin$/)

  const modules=[
    {name:'overview',path:'/'},
    {name:'customers',path:'/customers'},
    {name:'opportunities',path:'/opportunities'},
    {name:'projects',path:'/projects'},
    {name:'workflows',path:'/business'},
    {name:'service',path:'/service'},
    {name:'equipment',path:'/equipment'},
    {name:'files',path:'/files'},
    {name:'admin',path:'/admin'},
    {name:'integrations',path:'/admin/integrations'},
    {name:'system',path:'/system'},
  ]
  for(const theme of ['light','dark'] as const){
    await setTheme(page,theme)
    const widths=theme==='light'?[320,390,768,1024,1440]:[390,1440]
    for(const width of widths){
      await page.setViewportSize({width,height:width<=390?844:width<=768?1024:900})
      for(const mod of modules){
        await page.goto(mod.path)
        await expect(page.locator('main.content h1, .systemPage h1').first()).toBeVisible()
        await page.waitForTimeout(120)
        const label=`${mod.name} ${width} ${theme}`
        await expectNoOverflow(page,label)
        await expectTargets(page,label)
        if(capture&&[390,1440].includes(width))await snap(page,mod.name,width,theme)
      }
    }
  }
  await setTheme(page,'light')
  await page.setViewportSize({width:720,height:450})
  for(const path of ['/','/customers','/business','/service','/admin/integrations','/system']){
    await page.goto(path)
    await expect(page.locator('main.content h1, .systemPage h1').first()).toBeVisible()
    await page.waitForTimeout(120)
    const label='200% zoom '+path
    await expectNoOverflow(page,label)
    await expectTargets(page,label)
  }
})

test('workflow builder keeps many actions usable by keyboard and touch',async({page})=>{
  test.setTimeout(180000)
  await mockWorkflows(page,10)
  await page.setViewportSize({width:1440,height:900})
  await signIn(page)
  await page.goto('/business')
  const card=page.locator('.workflowCard').filter({hasText:'Synthetic accessibility workflow'})
  await expect(card).toBeVisible()
  const edit=card.getByRole('button',{name:'Edit workflow',exact:true})
  await edit.focus()
  await page.keyboard.press('Enter')
  const builder=page.locator('.builder')
  await expect(builder).toBeVisible()
  const actionsTab=page.getByRole('button',{name:'3 · Actions',exact:true})
  await actionsTab.focus()
  await page.keyboard.press('Enter')
  await expect(page.locator('.actionCard')).toHaveCount(10)
  for(const theme of ['light','dark'] as const){
    await setTheme(page,theme)
    const widths=theme==='light'?[320,390,720,768,1024,1440]:[320,390,1440]
    for(const width of widths){
      await page.setViewportSize({width,height:width===720?450:900})
      const issue=await builder.evaluate(el=>({self:el.scrollWidth-el.clientWidth,doc:document.documentElement.scrollWidth-document.documentElement.clientWidth}))
      expect(issue.self,`builder ${width} ${theme}`).toBeLessThan(3)
      expect(issue.doc,`builder ${width} ${theme}`).toBeLessThan(3)
      await expectTargets(page,`builder ${width} ${theme}`,'.builderSections button,.dragHandle,.iconButton,.actionEdit,.actionMenu summary')
      if(capture&&[390,1440].includes(width))await snap(page,'builder-actions',width,theme)
    }
  }
  await page.setViewportSize({width:390,height:844})
  const firstTitle=longActionTitle(1)
  const editAction=page.getByRole('button',{name:'Edit '+firstTitle,exact:true})
  await editAction.focus()
  await page.keyboard.press('Enter')
  const dialog=page.getByRole('dialog',{name:'Edit action'})
  await expect(dialog).toBeVisible()
  await expect.poll(()=>page.evaluate(()=>!!document.activeElement?.closest('[role="dialog"]'))).toBe(true)
  for(let i=0;i<8;i++){
    await page.keyboard.press(i%2?'Shift+Tab':'Tab')
    expect(await page.evaluate(()=>!!document.activeElement?.closest('[role="dialog"]'))).toBe(true)
  }
  await page.keyboard.press('Escape')
  await expect(dialog).toHaveCount(0)
  await expect(editAction).toBeFocused()
  await page.emulateMedia({reducedMotion:'reduce'})
  const motion=await page.evaluate(()=>{
    const el=document.querySelector<HTMLElement>('.actionCard')!
    const style=getComputedStyle(el)
    return {transition:parseFloat(style.transitionDuration),animation:parseFloat(style.animationDuration)}
  })
  expect(motion.transition).toBeLessThan(0.01)
  expect(motion.animation).toBeLessThan(0.01)
})

test('long names, large amounts, return focus and 200% zoom stay readable',async({page})=>{
  test.setTimeout(180000)
  const checked='2026-12-21T14:00:00Z'
  const common={enabled:true,valid:true,checked,stale:false,busy:false,problem:'',version:1,history:[],payments:null,provider:'inkvoice'}
  const hugeQuote=123456789012
  const depositTotal=200000000000,credited=75000000000,remaining=125000000000
  const longTitle='Quote for Synthetic VeryLongProjectNameVeryLongProjectNameVeryLongProjectNameVeryLongProjectName Studio'
  const items=[
    {...common,id:'q',purpose:'quote',state:'accepted',total:hugeQuote,remaining:null,credited:null,title:longTitle,detail:'USD 1,234,567,890.12'},
    {...common,id:'d',purpose:'deposit',state:'partially_paid',total:depositTotal,credited,remaining,title:'Deposit invoice for Synthetic VeryLongProjectNameVeryLongProjectName Studio',detail:'USD 750,000,000.00 applied of 2,000,000,000.00'},
    {...common,id:'a',provider:'docuseal',purpose:'agreement',state:'sent',total:null,remaining:null,credited:null,title:'Scope of work with a deliberately long unbroken reference ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ',detail:'Scope of work'},
  ]
  await page.route('**/api/provider-links/opportunity/*',async route=>{
    expect(route.request().method()).toBe('GET')
    if(route.request().url().includes('view=readiness')){
      await route.fulfill({json:{testOnly:true,review:false,workflow:null,trial:null,eligibleForTest:false,project:null,items}})
      return
    }
    await route.fulfill({json:{items}})
  })
  await signIn(page)
  await page.goto('/service')
  const search=page.getByLabel('Find service records')
  await search.fill('Synthetic site project')
  await search.press('Enter')
  await page.locator('.svcCard').filter({hasText:'Synthetic site project'}).click()
  await page.getByRole('link',{name:'Open opportunity'}).click()
  const panel=page.getByRole('region',{name:'Project readiness'})
  await expect(panel).toContainText('$1,234,567,890.12')
  await expect(panel).toContainText('$750,000,000.00 of $2,000,000,000.00 received')
  await expect(panel).toContainText('$1,250,000,000.00 remaining')
  await expect(panel).toContainText('Waiting for signature')
  for(const theme of ['light','dark'] as const){
    await setTheme(page,theme)
    const widths=theme==='light'?[320,390,768,1024,1440]:[320,1440]
    for(const width of widths){
      await page.setViewportSize({width,height:width===320?640:900})
      const label=`readiness ${width} ${theme}`
      await expectNoOverflow(page,label)
      const clipped=await panel.evaluate(el=>{
        const list=[el,...Array.from(el.querySelectorAll<HTMLElement>('.requirement strong'))]
        return list.filter(node=>node.scrollWidth>node.clientWidth+1).map(node=>node.className)
      })
      expect(clipped,label).toEqual([])
      await expectTargets(page,label)
      if(capture&&[320,1440].includes(width))await snap(page,'readiness-long',width,theme)
    }
  }
  await setTheme(page,'light')
  await page.setViewportSize({width:390,height:844})
  const deposit=panel.getByRole('button',{name:/Deposit/})
  await deposit.scrollIntoViewIfNeeded()
  const before=await page.evaluate(()=>window.scrollY)
  await deposit.focus()
  await page.keyboard.press('Enter')
  const dialog=page.getByRole('dialog',{name:'Deposit',exact:true})
  await expect(dialog).toBeVisible()
  await expect(dialog).toContainText('$750,000,000.00 of $2,000,000,000.00 received')
  await expect(dialog).toContainText('$1,250,000,000.00 remaining')
  expect(await dialog.evaluate(el=>el.scrollWidth-el.clientWidth)).toBeLessThanOrEqual(1)
  await page.keyboard.press('Escape')
  await expect(dialog).toHaveCount(0)
  await expect(deposit).toBeFocused()
  await expect.poll(async()=>Math.abs(await page.evaluate(()=>window.scrollY)-before)).toBeLessThan(80)

  const {csrf}=await (await page.request.get('/api/session')).json()
  const headers={'X-CSRFToken':csrf,Referer:'https://localhost:18443/'}
  const longCustomer='Synthetic '+('VeryLongCustomerName'.repeat(6))+' Studio'
  const longProject='Synthetic '+('VeryLongProjectName'.repeat(6))+' Installation'
  const customer=await (await page.request.post('/api/customers',{headers,data:{data:{name:longCustomer,kind:'Business',status:'Prospect'}}})).json()
  expect(customer.id).toBeTruthy()
  const created=await page.request.post('/api/projects',{headers,data:{action:'create',customer:customer.id,kind:'Infrastructure',name:longProject,status:'Planning'}})
  expect(created.ok()).toBeTruthy()
  const project=await created.json()
  for(const theme of ['light','dark'] as const){
    await setTheme(page,theme)
    for(const width of theme==='light'?[320,390,768,1024,1440]:[390,1440]){
      await page.setViewportSize({width,height:width===320?640:900})
      await page.goto('/projects/'+project.id)
      await expect(page.getByRole('heading',{name:longProject,exact:true})).toBeVisible()
      const label=`project long ${width} ${theme}`
      await expectNoOverflow(page,label)
      const hero=page.locator('.projectHero')
      expect(await hero.evaluate(el=>el.scrollWidth-el.clientWidth),label).toBeLessThanOrEqual(1)
      await expectTargets(page,label)
      if(capture&&[390,1440].includes(width))await snap(page,'project-long',width,theme)
    }
  }
})
