import {test,expect,type Page,type Browser} from '@playwright/test'
import {readFileSync,writeFileSync} from 'node:fs'
import AxeBuilder from '@axe-core/playwright'
const baseURL='https://localhost:18443', out=process.env.EXPERIENCE!
test.skip(!out||!process.env.IDENTITY,'Isolated 1.4 study data')
test.use({baseURL,ignoreHTTPSErrors:true})
const project='/projects/11000000-0000-4000-8000-000000000014'
const b=(p:Page,name:string)=>p.getByRole('button',{name,exact:true})
async function signIn(page:Page){
  await page.goto('/work')
  await page.getByLabel('Username').fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  await b(page,'Sign in').click()
  await page.locator('.workHome').waitFor()
}
async function film(browser:Browser,login:Page,width:number){
  await signIn(login)
  if(width===390){
    await login.goto(project)
    await login.locator('.quickChecks').waitFor()
    await login.waitForTimeout(450)
  }
  const viewport={width,height:width===390?844:900}
  const context=await browser.newContext({baseURL,viewport,hasTouch:width===390,ignoreHTTPSErrors:true,
    storageState:await login.context().storageState(),recordVideo:{dir:out,size:viewport}})
  const page=await context.newPage()
  return {page,finish:async()=>{
    await context.close()
    await page.video()!.saveAs(out+'/'+width+'.webm')
  }}
}
test('Work to checked launch, return, appearance and search',async({browser,page:login})=>{
  test.setTimeout(75000)
  const {page,finish}=await film(browser,login,390)
  const pause=(ms=750)=>page.waitForTimeout(ms)
  const shot=async(name:string)=>page.screenshot({path:out+'/phone-'+name+'.png'})
  await page.goto('/work')
  const card=page.locator('.returnCard').filter({hasText:'7 of 8'})
  await card.waitFor({timeout:6000})
  await pause()
  await shot('work')
  await card.tap()
  const row=page.getByRole('checkbox',{name:'Check all page links'})
  await row.waitFor()
  await pause()
  await shot('detail')
  await row.tap()
  await expect(page.locator('.checkCount')).toHaveText('7 of 8 complete')
  await pause()
  await shot('draft')
  await b(page,'Save changes').tap()
  await expect(page.locator('.checkCount')).toHaveText('8 of 8 complete')
  await expect(page.locator('.projectState')).toHaveText('Planning')
  await pause(310)
  await shot('burst')
  await pause(900)
  await shot('saved')
  await page.goBack()
  await expect(page.locator('.returnCard')).toContainText('Checklist complete')
  await pause()
  await b(page,'Use dark theme').tap()
  await pause()
  await shot('dark')
  await b(page,'Search Jasper One').tap()
  await pause()
  await page.keyboard.type('Oak',{delay:155})
  await page.locator('.commandResult').first().waitFor()
  await pause()
  await page.keyboard.press('ArrowDown')
  await pause(400)
  await page.keyboard.press('ArrowDown')
  await pause()
  await shot('results')
  await page.keyboard.press('Escape')
  await expect(page.locator('.command')).not.toBeVisible()
  await pause()
  await finish()
  await login.reload()
  await expect(login.locator('.checkCount')).toHaveText('8 of 8 complete')
  await audit(login,'project')
})

async function audit(page:Page,name:string){
  const report=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21aa','wcag22aa']).analyze()
  const problems=report.violations.map(v=>[v.id,v.nodes.map(n=>[n.target,n.failureSummary])])
  writeFileSync(out+'/'+name+'-axe.json',JSON.stringify(problems))
  expect.soft(problems.map(p=>p[0]),name).toEqual([])
}
test('Desktop launcher, keyboard, transfer, photo, report and appearance',async({browser,page:login})=>{
  test.setTimeout(95000)
  const {page,finish}=await film(browser,login,1440)
  page.setDefaultTimeout(7000)
  const pause=(ms=700)=>page.waitForTimeout(ms)
  const shot=async(name:string)=>page.screenshot({path:out+'/desktop-'+name+'.png'})
  await page.goto('/work')
  await page.locator('.pinDeck').waitFor()
  await pause()
  await shot('work')
  for(const item of await page.locator('.pinDeck a').all()){await item.hover();await pause(340)}
  await page.keyboard.press('Control+k')
  await pause()
  await page.keyboard.type('Oak',{delay:160})
  await page.locator('.commandResult').first().waitFor()
  await pause()
  await page.keyboard.press('ArrowDown')
  await pause(500)
  await page.keyboard.press('ArrowDown')
  await pause()
  await shot('command')
  await page.keyboard.press('Escape')
  await expect(page.locator('.command')).not.toBeVisible()
  const visit=async(path:string)=>{
    const link=page.locator('aside a[href="'+path+'"]').first()
    await link.hover()
    await pause(340)
    await link.click()
    await pause()
  }
  await visit('/files')
  const main=page.locator('.fmMain')
  const dataTransfer=await page.evaluateHandle(data=>{
    const dt=new DataTransfer()
    for(const [name,bytes] of data)dt.items.add(new File([Uint8Array.from(atob(bytes),c=>c.charCodeAt(0))],name,{type:'image/png'}))
    return dt
  },['Wave.png','Canopy.png'].map(n=>[n,readFileSync(process.env.SAMPLES+'/'+n,'base64')]))
  // Use a slow network with the unmodified endpoint so XHR upload progress remains observable.
  const network=page.context().browser()?.browserType().name()==='chromium'?await page.context().newCDPSession(page):null
  const delay=(latency:number)=>network?.send('Network.emulateNetworkConditions',{offline:false,latency,downloadThroughput:-1,uploadThroughput:-1})
  await network?.send('Network.enable')
  await delay(1300)
  for(const event of ['dragenter','dragover'])await main.dispatchEvent(event,{dataTransfer})
  await pause()
  await shot('drop')
  await main.dispatchEvent('drop',{dataTransfer})
  await expect(page.locator('.fmQueue')).toBeVisible()
  if(network){
    await page.getByText(/verifying storage/i).first().waitFor()
    await shot('verify')
  }
  await expect(page.locator('.fmQueue strong')).toContainText('2 of 2 saved')
  await pause()
  await delay(0)
  await expect(b(page,'Enlarge Wave.png')).toBeVisible()
  await shot('saved')
  await b(page,'Enlarge Wave.png').click()
  await page.locator('.viewerStage img').evaluate((el:HTMLImageElement)=>el.decode())
  await pause()
  await shot('viewer')
  await page.keyboard.press('ArrowRight')
  await pause()
  await b(page,'Zoom in').click()
  await pause(900)
  await page.keyboard.press('ArrowLeft')
  await pause(500)
  await page.keyboard.press('Escape')
  await expect(b(page,'Enlarge Wave.png')).toBeFocused()
  await pause()
  await visit('/reports')
  const bars=page.locator('.pipelinePlot button')
  await bars.first().scrollIntoViewIfNeeded()
  await bars.first().click()
  await pause()
  await page.keyboard.press('ArrowRight')
  await pause()
  await shot('report')
  await page.keyboard.press('ArrowRight')
  await pause()
  await page.locator('a[href="/profile"]').first().click()
  await page.locator('.appearance').evaluate(el=>el.scrollIntoView({block:'center'}))
  await pause()
  await page.getByRole('radio',{name:'Violet'}).check()
  await pause()
  await shot('profile')
  await finish()
  for(const [name,path,selector] of [['chart','/reports','.pipelinePlot'],['profile','/profile','.appearance'],['gallery','/files','.photoExpand']]){
    await login.goto(path)
    await login.locator(selector).first().waitFor()
    if(name==='gallery')await login.locator(selector).first().click()
    await audit(login,name)
  }
})

test('Module gallery and viewport review',async({page,browserName})=>{
  test.setTimeout(220000)
  await page.setViewportSize({width:390,height:844})
  await signIn(page)
  const capture=async(key:string)=>{
    await page.waitForTimeout(480)
    expect.soft(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth),key).toBeLessThanOrEqual(1)
    await page.screenshot({path:out+'/'+key+'.png'})
  }
  const routes=['/work','/','/customers','/opportunities','/projects','/websites','/business','/service','/equipment','/equipment?scan=1','/files','/forms','/notifications','/vault','/admin','/business/settings','/system','/profile','/reports','/search']
  for(const width of [390,1440]){
    await page.setViewportSize({width,height:width===390?844:900})
    for(const route of routes){
      await page.goto(route)
      await page.locator('.shell').waitFor()
      await capture('view-'+width+'-'+(route.slice(1).replace(/[^a-z]+/g,'-')||'overview'))
      if(route==='/reports'){
        await page.getByRole('tab',{name:'Profitability'}).click()
        await capture('view-'+width+'-finance')
      }
    }
  }
  await page.goto('/work')
  await page.emulateMedia({reducedMotion:'reduce'})
  for(const width of [320,430,768,844,960,961,1024,1920,2560]){
    await page.setViewportSize({width,height:width===844?390:900})
    await capture('width-'+width)
  }
  await page.setViewportSize({width:430,height:900})
  if(browserName==='chromium')await page.emulateMedia({forcedColors:'active'})
  await page.evaluate(()=>document.documentElement.style.fontSize='200%')
  await capture('large')
  for(let i=0;i<10;i++){
    await page.keyboard.press('Control+k')
    await page.keyboard.press('Escape')
  }
  await expect(page.locator('dialog[open]')).toHaveCount(0)
})

test('Personal appearance drafts, failed save, system update and reduced motion',async({page})=>{
  test.setTimeout(65000)
  await page.emulateMedia({colorScheme:'light'})
  await signIn(page)
  await page.goto('/profile')
  page.setDefaultTimeout(8000)
  const option=(name:string)=>page.getByRole('radio',{name,exact:true})
  const cancel=page.locator('form').filter({has:option('Violet')}).getByRole('button',{name:'Cancel',exact:true})
  const save=b(page,'Save profile')
  await option('Violet').check()
  await option('Reduced').check()
  await cancel.click()
  await expect(option('Business default')).toBeChecked()
  await option('Teal').check()
  await option('Gentle').check()
  await option('System').check()
  await page.route('**/api/profile',r=>r.abort(),{times:1})
  await save.click()
  await expect(page.locator('.identities').getByRole('alert')).toContainText('Changes not saved')
  await expect(option('Teal')).toBeChecked()
  await save.click()
  await expect(page.getByText('Profile saved.')).toBeVisible()
  await page.reload()
  await expect(option('Teal')).toBeChecked()
  await expect(option('Gentle')).toBeChecked()
  await expect(page.locator('.app')).not.toHaveClass(/dark/)
  await page.emulateMedia({colorScheme:'dark',reducedMotion:'reduce'})
  await expect(page.locator('html')).toHaveAttribute('data-still','')
  await expect(page.locator('.app')).toHaveClass(/dark/)
  await page.goto('/work')
  await page.locator('.returnCard').waitFor()
  await page.screenshot({path:out+'/still.png'})
  await page.route('**/api/profile',r=>r.fulfill({status:409,json:{detail:'Review changes.'}}),{times:1})
  await b(page,'Use light theme').click()
  await expect(page.getByText('Theme could not be saved.')).toBeVisible()
  await expect(page.locator('.app')).toHaveClass(/dark/)
})

test('Active upload progress is accessible before the server responds',async({page})=>{
  await signIn(page)
  await page.goto('/files')
  let release!:()=>void
  const gate=new Promise<void>(resolve=>{release=resolve})
  await page.route('**/api/files/upload*',async route=>{
    await gate
    await route.continue()
  },{times:1})
  try{
    await page.getByLabel('Choose files',{exact:true}).setInputFiles(process.env.SAMPLES+'/Lagoon.png')
    await expect(page.getByRole('progressbar',{name:'Lagoon.png'})).toBeVisible()
    await expect(page.locator('.fmQueue strong')).toContainText('0 of 1 saved')
    await audit(page,'upload')
  }finally{
    release()
  }
  await expect(page.locator('.fmQueue strong')).toContainText('1 of 1 saved')
})

test('Real pointer and keyboard timings under normal and constrained conditions',async({page,browserName})=>{
  test.skip(!process.env.MEASURE||browserName!=='chromium')
  test.setTimeout(240000)
  page.setDefaultTimeout(12000)
  const cdp=await page.context().newCDPSession(page)
  await cdp.send('Performance.enable')
  await cdp.send('Network.enable')
  await page.setViewportSize({width:1440,height:900})
  await signIn(page)
  await page.goto(project)
  await page.locator('.quickChecks').waitFor()
  await page.waitForTimeout(450)
  const results:Record<string,number[]>={}
  const snapshots:unknown[]=[]
  async function measure(label:string,action:()=>Promise<unknown>){
    await page.evaluate(()=>{
      const root=document.documentElement
      root.dataset.begin=String(performance.now())
      root.dataset.input=''
      const mark=()=>{
        root.dataset.input=String(performance.now())
        window.removeEventListener('click',mark,true)
        window.removeEventListener('keydown',mark,true)
      }
      window.addEventListener('click',mark,{once:true,capture:true})
      window.addEventListener('keydown',mark,{once:true,capture:true})
    })
    await action()
    const [fromInput,total]=await page.evaluate(()=>new Promise<number[]>(resolve=>requestAnimationFrame(()=>{
      const {input,begin}=document.documentElement.dataset
      resolve([input?performance.now()-Number(input):-1,performance.now()-Number(begin)])
    })))
    if(fromInput>=0)(results[label]??=[]).push(Math.round(fromInput))
    ;(results[label+'WithDriver']??=[]).push(Math.round(total))
  }
  await page.evaluate(()=>{
    const w=window as Window & {framesMs?:number[],tasksMs?:number[]}
    w.framesMs=[];w.tasksMs=[]
    new PerformanceObserver(list=>w.tasksMs!.push(...list.getEntries().map(e=>e.duration))).observe({type:'longtask'})
    let last=0
    function record(now:number){
      if(last)w.framesMs!.push(Math.round(now-last))
      last=now;requestAnimationFrame(record)
    }
    requestAnimationFrame(record)
  })
  async function snapshot(phase:string){
    await cdp.send('HeapProfiler.collectGarbage')
    const {metrics}=await cdp.send('Performance.getMetrics')
    const counts=Object.fromEntries(metrics.filter(m=>['JSHeapUsedSize','Nodes','Documents'].includes(m.name)).map(m=>[m.name,m.value]))
    snapshots.push({phase,...counts,dialogs:await page.locator('dialog[open]').count()})
  }
  await snapshot('before')
  for(let i=0;i<22;i++){
    await measure('work',async()=>{
      await page.locator('aside a[href="/work"]').click()
      await page.locator('.returnCard[href="'+project+'"]').waitFor()
    })
    await measure('return',async()=>{
      await page.locator('.returnCard').click()
      await page.locator('.quickChecks').waitFor()
    })
    await measure('draft',()=>page.locator('.quickChecks input').first().click())
    await b(page,'Cancel').first().click()
    await measure('theme',async()=>{
      await page.locator('.theme button').click()
      await page.locator('.theme button:enabled').waitFor()
    })
  }
  await snapshot('after reversals')
  await page.locator('aside a[href="/"]').click()
  await b(page,'Customize layout').click()
  const grip=page.locator('.sortGrip').first()
  for(let i=0;i<22;i++){
    await grip.focus()
    await page.keyboard.press('Space')
    await measure('drag',async()=>{
      await page.keyboard.press('ArrowDown')
      await page.locator('[data-insertion]').first().waitFor()
    })
    await page.keyboard.press('Escape')
  }
  await b(page,'Cancel').first().click()
  await page.locator('aside a[href="/files"]').click()
  await page.getByLabel('Choose files',{exact:true}).setInputFiles(process.env.SAMPLES+'/Wave.png')
  const photo=b(page,'Enlarge Wave.png')
  await photo.waitFor()
  for(let i=0;i<22;i++){
    await measure('gallery',async()=>{
      await photo.click()
      await page.locator('.viewerStage img').evaluate((el:HTMLImageElement)=>el.decode())
    })
    await page.keyboard.press('Escape')
    await expect(photo).toBeFocused()
  }
  await page.locator('aside a[href="/reports"]').click()
  await page.locator('.pipelinePlot button').first().focus()
  for(let i=0;i<22;i++)await measure('inspect',()=>page.keyboard.press('ArrowRight'))
  await snapshot('after 22 viewers')
  const pacing=await page.evaluate(()=>{
    const w=window as Window & {framesMs?:number[],tasksMs?:number[]}
    return {frames:w.framesMs,tasks:w.tasksMs}
  })
  for(const mode of ['cpu4','delay400']){
    await cdp.send('Emulation.setCPUThrottlingRate',{rate:mode==='cpu4'?4:1})
    await cdp.send('Network.emulateNetworkConditions',{offline:false,latency:mode==='delay400'?400:0,downloadThroughput:-1,uploadThroughput:-1})
    for(let i=0;i<5;i++){
      await measure(mode+'Open',()=>page.keyboard.press('Control+k'))
      await page.keyboard.type('Oak')
      await page.locator('.commandResult').first().waitFor()
      await page.keyboard.press('Escape')
      await expect(page.locator('.command')).toBeHidden()
    }
  }
  await snapshot('constrained')
  writeFileSync(out+'/interactions.json',JSON.stringify({results,pacing,snapshots}))
})
