import {test,expect,type Page} from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
test.use({baseURL:'https://localhost:18443',ignoreHTTPSErrors:true,hasTouch:true,viewport:{width:390,height:844}})
async function pickUpFirstWidget(page:Page){
  const rows=page.locator('.widgetOrder li')
  const grip=rows.first().locator('.sortGrip')
  await grip.focus()
  // When the next row is below the viewport midpoint the keyboard sensor
  // can consume ArrowDown to scroll. Start with both rows in view.
  await rows.first().evaluate(el=>el.scrollIntoView({block:'start'}))
  await expect(rows.nth(1)).toBeInViewport({ratio:1})
  await page.keyboard.press('Space')
  await expect(rows.first()).toHaveAttribute('data-moving','true')
  await expect(grip).toHaveAttribute('aria-pressed','true')
  await expect(page.getByRole('status').filter({hasText:/^Action required, position 1 of /})).toBeAttached()
  // KeyboardSensor.attach queues the keydown listener with setTimeout(0).
  // The live region can update synchronously. Queue behind the listener on
  // the same task source, with no elapsed-time assumption.
  await page.evaluate(()=>new Promise<void>(resolve=>window.setTimeout(resolve,0)))
}

test('Work cold entry, return context, keyboard ordering and dialog semantics',async({page,browserName})=>{
  test.setTimeout(90000)
  await page.goto('/work')
  const button=(name:string)=>page.getByRole('button',{name,exact:true})
  await page.getByLabel('Username').fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  await button('Sign in').click()
  await page.locator('.workHome').waitFor()
  await page.reload()
  const roots=page.locator('.rootBar')
  await expect(roots.locator('[aria-current]')).toHaveText('Work')
  const shot=async(name:string)=>{
    if(process.env.EXPERIENCE)await page.screenshot({path:process.env.EXPERIENCE+'/'+browserName+'-'+name+'.png'})
  }
  async function audit(){
    const report=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21aa','wcag22aa']).analyze()
    console.log('ACCESS',JSON.stringify(report.violations.map(v=>[v.id,v.nodes.length,v.nodes[0].target])))
    expect(report.violations.filter(v=>v.impact==='critical')).toEqual([])
  }
  await audit()
  for(const width of [320,390,430,440,576,768,844,960,961,1024,1280,1440,2560]){
    await page.setViewportSize({width,height:width===844?390:844})
    await expect(page.locator('.workHome h1')).toBeVisible()
    expect(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)).toBeLessThanOrEqual(1)
    if(width<=960){
      const boxes=await roots.locator('a').evaluateAll(items=>items.map(x=>x.getBoundingClientRect()))
      expect(boxes).toHaveLength(4)
      expect(boxes.every(r=>r.width>=44&&r.height>=44&&r.bottom<=innerHeightForTest(width))).toBeTruthy()
    }
    await shot('work-'+width)
  }
  function innerHeightForTest(width:number){return width===844?390:844}
  await page.setViewportSize({width:390,height:844})
  await roots.getByText('Search').tap()
  const search=page.locator('#search-page-q')
  await search.fill('Service Fixture')
  await search.press('Enter')
  const hit=page.locator('.searchResult .searchOpen').first()
  await hit.waitFor()
  await hit.tap()
  await expect(page).toHaveURL(/customers\//)
  await page.goBack()
  await expect(search).toHaveValue('Service Fixture')
  await expect(hit).toBeFocused()
  await roots.getByText('Overview').tap()
  await button('Customize layout').click()
  const order=page.locator('.widgetOrder li')
  const grip=page.locator('.sortGrip').first()
  const name=await grip.getAttribute('aria-label')
  await pickUpFirstWidget(page)
  await page.keyboard.press('ArrowDown')
  await expect(order.nth(1)).toHaveAttribute('data-insertion','true')
  await page.keyboard.press('Space')
  await expect(order.nth(1).locator('.sortGrip')).toHaveAttribute('aria-label',name!)
  await button('Undo last move').click()
  await expect(grip).toHaveAttribute('aria-label',name!)
  await button('Cancel').click()
  await page.keyboard.press('Control+k')
  await shot('opening')
  await expect(page.locator('.command')).toBeVisible()
  await page.locator('.command').evaluate(el=>Promise.allSettled(el.getAnimations().map(a=>a.finished)).then(()=>{}))
  await audit()
  await page.keyboard.press('Escape')
  await expect(page.locator('.command')).toBeHidden()
  await roots.getByText('Search').tap()
  await expect(search).toHaveValue('Service Fixture')
})

test('copy reflects the clipboard outcome and cancelled drag keeps the draft',async({page},testInfo)=>{
  await page.goto('/')
  const button=(name:string)=>page.getByRole('button',{name,exact:true})
  await page.getByLabel('Username').fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  await button('Sign in').click()
  await button('Customize layout').click()
  const handle=page.locator('.sortGrip').first()
  const initial=await handle.getAttribute('aria-label')
  await pickUpFirstWidget(page)
  await page.keyboard.press('Escape')
  await expect(page.locator('[data-moving]')).toHaveCount(0)
  await expect(handle).not.toHaveAttribute('aria-pressed','true')
  await expect(handle).toHaveAttribute('aria-label',initial!)
  await expect(page.getByText('Undo last move')).toHaveCount(0)
  await button('Cancel').click()
  const {csrf}=await (await page.request.get('/api/session')).json()
  const result=await page.request.post('/api/customers',{
    headers:{'X-CSRFToken':csrf,Referer:'https://localhost:18443/'},
    data:{data:{kind:'Business',status:'Client',name:'Contact Copy Studio '+testInfo.repeatEachIndex,email:'contact'+testInfo.repeatEachIndex+'@copy.example.test'}},
  })
  expect(result.ok()).toBeTruthy()
  await page.goto('/customers/'+(await result.json()).id)
  const copy=button('Copy email').first()
  await page.evaluate(()=>Object.defineProperty(navigator,'clipboard',{
    configurable:true,value:{writeText:async()=>{throw Error('Denied')}},
  }))
  await copy.click()
  await expect(page.getByText('Select the text and copy manually.')).toBeVisible()
  await page.evaluate(()=>Object.defineProperty(navigator,'clipboard',{
    configurable:true,value:{writeText:async()=>{}},
  }))
  await copy.click()
  await expect(copy).toHaveText('Copied')
})

test('large type, reduced motion and a handle drop only change the draft',async({page,browserName})=>{
  test.setTimeout(90000)
  await page.emulateMedia({colorScheme:'dark',reducedMotion:'reduce',contrast:'more'})
  await page.goto('/work')
  await page.getByLabel('Username').fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  const button=(name:string)=>page.getByRole('button',{name,exact:true})
  await button('Sign in').click()
  await page.locator('.workHome').waitFor()
  await page.setViewportSize({width:320,height:720})
  await page.evaluate(()=>document.documentElement.style.fontSize='200%')
  await page.locator('.workHome a').last().scrollIntoViewIfNeeded()
  expect(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)).toBeLessThanOrEqual(1)
  const links=page.locator('.rootBar a')
  expect((await links.nth(2).boundingBox())!.y).toBeGreaterThan((await links.first().boundingBox())!.y)
  if(process.env.EXPERIENCE)await page.screenshot({path:process.env.EXPERIENCE+'/'+browserName+'-large.png'})
  await page.evaluate(()=>document.documentElement.style.fontSize='')
  await page.setViewportSize({width:390,height:844})
  await page.locator('.rootBar').getByText('Overview').tap()
  await button('Customize layout').click()
  const grips=page.locator('.sortGrip')
  const initial=await grips.first().getAttribute('aria-label')
  await grips.first().evaluate(e=>e.scrollIntoView({block:'center'}))
  const a=(await grips.first().boundingBox())!
  const b=(await grips.nth(1).boundingBox())!
  const point=(p:typeof a)=>({x:p.x+p.width/2,y:p.y+p.height/2})
  if(browserName==='chromium'){
    const cd=await page.context().newCDPSession(page)
    await cd.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[point(a)]})
    for(const p of [{...point(a),y:a.y+38},point(b)]){
      await cd.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[p]})
    }
    await expect(page.locator('[data-insertion=true]')).toHaveCount(1)
    await cd.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]})
  }else{
    await page.mouse.move(point(a).x,point(a).y)
    await page.mouse.down()
    await page.mouse.move(point(b).x,point(b).y,{steps:12})
    await page.mouse.up()
  }
  await expect(grips.nth(1)).toHaveAttribute('aria-label',initial!)
  await expect(page.locator('[data-moving]')).toHaveCount(0)
  // After a pointer drop dnd-kit briefly captures the trailing click at document.
  // A non-bubbling Event on <html> tests propagation outside React. It cannot
  // activate a control. Send the single real Cancel click only once it passes.
  await page.waitForFunction(()=>{
    const root=document.documentElement
    let reached=false
    const mark=()=>{reached=true}
    root.addEventListener('click',mark)
    root.dispatchEvent(new Event('click'))
    root.removeEventListener('click',mark)
    return reached
  })
  await button('Cancel').click()
  await expect(page.locator('.widgetOrder')).toHaveCount(0)
  await button('Customize layout').click()
  await expect(grips.first()).toHaveAttribute('aria-label',initial!)
})

test('First sign-in offers suggested shortcuts and an honest empty workspace',async({page})=>{
  test.skip(!process.env.CLEAN_START||!process.env.EXPERIENCE)
  await page.goto('/work')
  await page.getByLabel('Username').fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button',{name:'Sign in'}).click()
  await expect(page.locator('.workHome')).toBeVisible()
  for(const width of [390,1440]){
    await page.setViewportSize({width,height:width===390?844:900})
    for(const theme of ['light','dark'] as const){
      await page.emulateMedia({colorScheme:theme})
      for(const route of ['work','overview']){
        await page.goto(route==='work'?'/work':'/')
        if(route==='work'){
          await expect(page.getByText('Suggested shortcuts')).toBeVisible()
          await expect(page.locator('.returnCard')).toHaveAttribute('href','/projects')
          await expect(page.locator('.returnCard')).toContainText('Browse projects')
          await expect(page.locator('.miniRing')).toHaveCount(0)
        }else await expect(page.locator('.openSky')).toBeVisible()
        await page.waitForTimeout(480)
        await page.screenshot({path:process.env.EXPERIENCE+'/empty-'+route+'-'+theme+'-'+width+'.png'})
      }
    }
  }
})
