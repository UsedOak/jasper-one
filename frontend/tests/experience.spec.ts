import {test,expect} from '@playwright/test'
import {writeFileSync} from 'node:fs'

const dir=process.env.EXPERIENCE
const project='/projects/11000000-0000-4000-8000-000000000002'
test.skip(!dir,'Use EXPERIENCE with the isolated browser fixture')
test.use({baseURL:'https://localhost:18443',ignoreHTTPSErrors:true,timezoneId:'America/New_York',hasTouch:true})
for (const width of [390,1440]) test('experience '+width,async({browser,page,browserName})=>{
  test.setTimeout(240000)
  page.setDefaultTimeout(5000)
  const viewport={width,height:width===390?844:900}
  const file=dir+'/'+browserName+'-'+width
  const samples:Record<string,number[]>={}
  const add=(key:string,v:number)=>(samples[key]??=[]).push(Math.round(v*10)/10)
  const shot=async(name:string)=>{
    await page.waitForTimeout(260)
    await page.screenshot({path:file+'-'+name+'.png'})
  }
  const b=(name:string)=>page.getByRole('button',{name,exact:true})
  const tick=()=>page.evaluate(()=>new Promise<number>(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(performance.now())))))
  const start=()=>page.evaluate(()=>performance.now())
  await page.setViewportSize(viewport)
  await page.clock.setFixedTime(new Date('2026-12-30T14:00Z'))
  const bench=!!process.env.MEASURE
  const diagnostics:unknown[]=[]
  if(bench)await page.addInitScript(()=>{
    const observations:PerformanceEntry[]=[]
    if(PerformanceObserver.supportedEntryTypes.includes('longtask')){
      new PerformanceObserver(list=>observations.push(...list.getEntries())).observe({type:'longtask'})
    }
    Object.assign(window,{observations})
  })
  const cdp=bench&&browserName==='chromium'?await page.context().newCDPSession(page):undefined
  await cdp?.send('Performance.enable')
  async function metrics(label:string){
    if(!cdp)return
    await cdp.send('HeapProfiler.collectGarbage')
    const {metrics}=await cdp.send('Performance.getMetrics')
    diagnostics.push({label,...Object.fromEntries(metrics.filter(m=>
      ['LayoutCount','JSHeapUsedSize','JSEventListeners','Nodes','TaskDuration','LayoutDuration'].includes(m.name)
    ).map(m=>[m.name,m.value]))})
  }
  if(bench)for(let i=0;i<5;i++){
    const ctx=await browser.newContext({viewport,ignoreHTTPSErrors:true,serviceWorkers:'allow',hasTouch:true})
    const p=await ctx.newPage()
    for(const label of ['cold','warm']){
      await p.goto('https://localhost:18443/',{waitUntil:'commit'})
      await p.getByLabel('Username').waitFor()
      add(label,await p.evaluate(()=>performance.now()))
      await p.evaluate(()=>Promise.race([navigator.serviceWorker.ready,new Promise((_,reject)=>setTimeout(()=>reject(Error('SW readiness')),8000))]))
      add(label+'Ready',await p.evaluate(()=>performance.now()))
      await p.evaluate(()=>navigator.serviceWorker.getRegistration().then(r=>r?.update()))
      add(label+'Update',await p.evaluate(()=>performance.now()))
    }
    await ctx.setOffline(true)
    await p.reload({waitUntil:'domcontentloaded'})
    await p.locator('#root > *').first().waitFor()
    add('offline',await p.evaluate(()=>performance.now()))
    await ctx.setOffline(false)
    await p.goto('https://localhost:18443/')
    await p.getByLabel('Username').fill('operator')
    await p.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
    const login=await p.evaluate(()=>performance.now())
    await p.getByRole('button',{name:'Sign in'}).click()
    const layout=p.getByRole('button',{name:'Customize layout'})
    await layout.waitFor()
    add('loginToAction',await p.evaluate(()=>performance.now())-login)
    const editor=await p.evaluate(()=>performance.now())
    await layout.click()
    await p.locator('.widgetOrder').waitFor()
    add('firstLayout',await p.evaluate(()=>performance.now())-editor)
    await ctx.close()
  }
  await page.goto('/')
  await page.getByLabel('Username').waitFor()
  await shot('login')
  await page.getByLabel('Username').fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  await b('Sign in').click()
  await b('Customize layout').waitFor()
  await shot('overview')
  await metrics('overview')
  let responseAt=0
  async function sample(key:string,fn:()=>Promise<unknown>,ready?:()=>Promise<unknown>){
    const t=await start()
    await fn()
    const end=await tick()
    add(key,end-t)
    if(ready){
      await ready()
      const usable=await tick()
      add(key+'Ready',usable-t)
      if(key==='save'&&responseAt)add('afterResponse',usable-responseAt)
    }
    if(bench)diagnostics.push(await page.evaluate(({key,t,end})=>({
      key,frames:end-t,animations:document.getAnimations().length,
      longTasks:(window as Window & {observations:PerformanceEntry[]}).observations.filter(x=>x.startTime>=t).length,
    }),{key,t,end}))
  }
  const times=bench?22:2
  for(let i=0;i<times;i++){
    await sample('modal',()=>page.keyboard.press('Control+k'))
    if(!i) await shot('command')
    await sample('close',()=>page.keyboard.press('Escape'))
    await sample('resume',()=>page.evaluate(()=>document.dispatchEvent(new Event('visibilitychange'))))
    if(width===390){
      if(await page.locator('.rootBar').isVisible()){
        await sample('menu',()=>page.locator('.rootBar a').nth(1).evaluate(e=>e.click()))
        await page.locator('.rootBar a').first().evaluate(e=>e.click())
      }else{
        await sample('menu',()=>b('Menu').evaluate(e=>e.click()))
        await b('Menu').evaluate(e=>e.click())
      }
    }
  }
  await metrics('after navigation')
  await b('Customize layout').click()
  await page.locator('.widgetOrder').scrollIntoViewIfNeeded()
  await shot('layout')
  for(let i=0;i<times;i++){
    await sample('move',()=>page.locator('.widgetOrder li').first().getByText('Move down').evaluate(e=>e.click()))
    if(await page.locator('.sortGrip').count()){
      await page.locator('.sortGrip').first().focus()
      await sample('pickup',()=>page.keyboard.press('Space'))
      await page.keyboard.press('ArrowDown')
      await sample('drop',()=>page.keyboard.press('Space'))
    }
  }
  await metrics('after ordering')
  await b('Close layout editor').click()
  await page.goto('/search')
  const search=page.locator('#search-page-q')
  await search.waitFor()
  for(let i=0;i<times;i++){
    await sample('typing',()=>search.fill(i%2?'Oak Street':'Oak'))
    await sample('search',()=>search.press('Enter'),()=>page.locator('.searchMain').filter({hasText:'Oak Street'}).first().waitFor())
  }
  await shot('search')
  const styles=await page.locator('.searchSubmit,.launch').evaluateAll(es=>es.map(e=>{
    const s=getComputedStyle(e)
    return [e.className,s.backgroundColor,s.color,s.display,e.clientHeight]
  }))
  console.log('controls',styles)
  await page.goto(project)
  await b('Edit project').waitFor()
  await shot('project')
  for(let i=0;i<times;i++){
    await sample('section',()=>page.locator('.tabs button').nth(i%2?0:1).evaluate(e=>e.click()))
  }
  await page.locator('.tabs button').first().click()
  for(let i=0;i<times;i++){
    await b('Edit project').click()
    await page.locator('.repeatLine input[type=checkbox]').nth(5).click()
    await expect(b('Save project')).toBeEnabled()
    const response=page.waitForResponse(r=>r.url().endsWith('/api/projects')&&r.request().postData()?.includes('"edit"')===true)
    const received=response.then(async result=>{
      expect(result.ok()).toBeTruthy()
      if(bench){
        await result.finished()
        responseAt=await start()
        const {requestStart,responseEnd}=result.request().timing()
        if(responseEnd>=requestStart&&requestStart>=0)add('request',responseEnd-requestStart)
      }
    })
    await sample('save',()=>b('Save project').evaluate(e=>e.click()),async()=>{
      await received
      await b('Edit project').waitFor()
    })
    if(i===0)await shot('six')
  }
  await metrics('after saves')
  await shot('saved')
  await b('Edit project').click()
  await shot('edit')
  await b('Cancel').first().click()
  for(const route of ['work','files','profile','reports']){
    await page.goto('/'+route)
    await page.waitForTimeout(600)
    await shot(route)
  }
  await page.goto('/reports')
  await page.getByRole('tab',{name:'Profitability'}).click()
  await b('Add expense').first().click()
  for(let i=0;i<times;i++)await sample('finance',()=>page.locator('[name=vendor]').fill('Studio supply '+i))
  await shot('finance')
  page.on('dialog',d=>d.accept())
  await page.goto('/notifications')
  await page.getByRole('heading',{name:'Notifications',exact:true}).first().waitFor()
  await shot('inbox')
  for(let i=0;i<times;i++)await sample('scroll',()=>page.evaluate(()=>scrollBy(0,scrollY>550?-550:200)))
  writeFileSync(file+'.json',JSON.stringify({version:browser.version(),samples,styles,diagnostics},null,2))
  for(const c of styles)expect(c[0]).toContain('inline-flex')
})

test('confirmation follows persistence and a failed attempt keeps the editor',async({page})=>{
  await page.emulateMedia({reducedMotion:'reduce'})
  await page.goto(project)
  await page.getByLabel('Username').fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  const button=(name:string)=>page.getByRole('button',{name,exact:true})
  await button('Sign in').click()
  const count=page.locator('.checkCount')
  await expect(count).toHaveText('5 of 8 complete')
  let attempts=0
  await page.route('**/api/projects',async route=>{
    if(route.request().postDataJSON().action!=='edit')return route.continue()
    attempts++
    if(attempts===1)return route.fulfill({status:409,json:{detail:'Review this version.'}})
    await new Promise(r=>setTimeout(r,300))
    await route.continue()
  })
  for(const index of [5,6,7]){
    await button('Edit project').click()
    const row=page.locator('.repeatLine input[type=checkbox]').nth(index)
    await row.check()
    if(index===5){
      await button('Save project').click()
      await expect(page.getByRole('alert').filter({hasText:'Review this version'})).toBeVisible()
      await expect(row).toBeChecked()
      await expect(count).toHaveCount(0)
    }
    await button('Save project').evaluate(e=>{e.click();e.click()})
    await expect(button('Save project')).toHaveAttribute('aria-busy','true')
    await expect(count).toHaveText((index+1)+' of 8 complete')
    await expect(page.locator('.projectReceipt')).toBeFocused()
    expect(attempts).toBe(index-3)
  }
  await expect(page.locator('.checklistSummary')).toContainText('Checklist complete')
  await expect(page.locator('.projectState')).toHaveText('Planning')
})
