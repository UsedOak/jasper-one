import {test,expect} from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
test.use({baseURL:'https://localhost:18443',ignoreHTTPSErrors:true,hasTouch:true,viewport:{width:390,height:844}})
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
  await grip.focus()
  await grip.scrollIntoViewIfNeeded()
  await page.keyboard.press('Space')
  await expect(order.first()).toHaveAttribute('data-moving','true')
  await page.keyboard.press('ArrowDown')
  await expect(order.nth(1)).toHaveAttribute('data-insertion','true')
  await page.keyboard.press('Space')
  await expect(order.nth(1).locator('.sortGrip')).toHaveAttribute('aria-label',name!)
  await button('Undo last move').click()
  await expect(grip).toHaveAttribute('aria-label',name!)
  await button('Cancel').click()
  await page.keyboard.press('Control+k')
  await shot('opening')
  await page.waitForTimeout(210)
  await audit()
  await page.keyboard.press('Escape')
  await expect(page.locator('.command')).toBeHidden()
  await roots.getByText('Search').tap()
  await expect(search).toHaveValue('Service Fixture')
})

test('copy reflects the clipboard outcome and cancelled drag keeps the draft',async({page})=>{
  await page.goto('/')
  const button=(name:string)=>page.getByRole('button',{name,exact:true})
  await page.getByLabel('Username').fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  await button('Sign in').click()
  await button('Customize layout').click()
  const handle=page.locator('.sortGrip').first()
  const initial=await handle.getAttribute('aria-label')
  await handle.focus()
  await page.keyboard.press('Space')
  await expect(handle).toHaveAttribute('aria-pressed','true')
  await page.keyboard.press('Escape')
  await expect(handle).toHaveAttribute('aria-label',initial!)
  await expect(page.getByText('Undo last move')).toHaveCount(0)
  await button('Cancel').click()
  const {csrf}=await (await page.request.get('/api/session')).json()
  const result=await page.request.post('/api/customers',{
    headers:{'X-CSRFToken':csrf,Referer:'https://localhost:18443/'},
    data:{data:{kind:'Business',status:'Client',name:'Contact Copy Studio',email:'contact@copy.example.test'}},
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
