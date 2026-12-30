import {expect,test} from '@playwright/test'
test.use({baseURL:'https://localhost:18443',ignoreHTTPSErrors:true,hasTouch:true})
test.skip(!process.env.EXPERIENCE,'Isolated comparison data')
for(const pending of [true,false])test(pending?'busy label never blanks':'cancel consumes project receipt',async({page})=>{
  const b=(name:string)=>page.getByRole('button',{name,exact:true})
  await page.goto('/projects/11000000-0000-4000-8000-000000000002')
  await page.getByLabel('Username').fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  await b('Sign in').click()
  await b('Edit project').click()
  const check=page.locator('.repeatLine input[type=checkbox]').nth(5)
  await check.click()
  if(pending){
    let calls=0
    await page.route('**/api/projects',async r=>{
      if(r.request().postDataJSON().action!=='edit')return r.continue()
      calls++;await new Promise(resolve=>setTimeout(resolve,650))
      await r.fulfill({status:409,json:{detail:'Changed elsewhere'}})
    })
    const save=b('Save project')
    await save.tap()
    await expect(save).toHaveAttribute('aria-busy','true')
    expect(await save.evaluate(el=>getComputedStyle(el.querySelector('.pendingLabel')||el).opacity)).toBe('1')
    await save.evaluate(el=>el.click())
    await expect(page.getByText('Changed elsewhere')).toBeVisible()
    expect(calls).toBe(1)
  }else{
    await b('Save project').click()
    await expect(page.getByText('Project saved',{exact:true})).toBeVisible()
    await b('Edit project').click()
    await check.click()
    await b('Cancel').click()
    await expect(page.getByText('Project saved',{exact:true})).toHaveCount(0)
  }
})

test('Checklist keeps draft through a conflict, guards rapid saves and celebrates only a real finish',async({page})=>{
  test.skip(!process.env.IDENTITY)
  test.setTimeout(65000)
  const b=(name:string)=>page.getByRole('button',{name,exact:true})
  const project='/projects/11000000-0000-4000-8000-000000000014'
  await page.goto(project)
  await page.getByLabel('Username').fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  await b('Sign in').click()
  const last=page.getByRole('checkbox',{name:'Check all page links'})
  const receipt=page.getByText('Project saved',{exact:true})
  const burst=page.locator('.savedRing.finish')
  const count=page.locator('.checkCount')
  const save=b('Save changes')
  await page.locator('.quickChecks').waitFor()
  await b('Show all 8').click()
  await last.waitFor()
  if(await last.isChecked()){
    await last.uncheck()
    await save.click()
    await expect(receipt).toBeVisible()
  }
  await expect(count).toHaveText('7 of 8 complete')
  let calls=0
  await page.route('**/api/projects',async route=>{
    if(route.request().postDataJSON().action!=='checklist')return route.continue()
    const delay=[0,80,300,650][calls++]
    if(delay===undefined)return route.continue()
    await new Promise(resolve=>setTimeout(resolve,delay))
    await route.fulfill({status:409,json:{detail:'Changed by another user'}})
  })
  for(const [i,input] of ['mouse','enter','touch','repeat'].entries()){
    await last.check()
    await expect(receipt).toHaveCount(0)
    await expect(count).toHaveText('7 of 8 complete')
    await expect(b('Edit project')).toBeDisabled()
    if(input==='mouse')await save.click()
    if(input==='enter')await save.press('Enter')
    if(input==='touch')await save.tap()
    if(input==='repeat'){
      await save.evaluate(el=>{el.click();el.click()})
      await expect(save).toBeDisabled()
      await expect(save.locator('.pendingLabel')).toHaveCSS('opacity','1')
    }
    await expect(page.getByText('Changed by another user')).toBeVisible()
    expect(calls).toBe(i+1)
    await expect(last).toBeChecked()
    await expect(burst).toHaveCount(0)
    await b('Cancel').first().click()
    await expect(last).not.toBeChecked()
    await expect(receipt).toHaveCount(0)
  }
  for(const completed of [true,false,true]){
    await last.setChecked(completed)
    await save.click()
    await expect(receipt).toBeVisible()
    await expect(count).toHaveText((completed?'8':'7')+' of 8 complete')
    await expect(burst).toHaveCount(completed?1:0)
    await expect(burst).toHaveCount(0)
  }
  await page.reload()
  await expect(count).toHaveText('8 of 8 complete')
  await expect(receipt).toHaveCount(0)
  await expect(burst).toHaveCount(0)
  await page.goto('/projects/11000000-0000-4000-8000-000000000002')
  await count.waitFor()
  await expect(receipt).toHaveCount(0)
})

test('Removing incomplete rows and leaving during save never replay a finish',async({page})=>{
  test.setTimeout(45000)
  const b=(name:string)=>page.getByRole('button',{name,exact:true})
  const detail='/projects/11000000-0000-4000-8000-000000000002'
  await page.goto(detail)
  await page.getByLabel('Username').fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  await b('Sign in').click()
  await b('Edit project').click()
  const checks=page.locator('.repeatLine input[type=checkbox]')
  for(let i=await checks.count();i>0;i--){
    if(!(await checks.nth(i-1).isChecked()))await b('Remove checklist item '+i).click()
  }
  await b('Save project').click()
  const receipt=page.getByText('Project saved',{exact:true})
  await expect(receipt).toBeVisible()
  await expect(page.locator('.savedRing.finish')).toHaveCount(0)
  await expect(page.locator('.checklistSummary')).toContainText('Checklist complete')
  await page.locator('.quickChecks input').first().uncheck()
  let release!:()=>void,committed!:()=>void
  const gate=new Promise<void>(resolve=>{release=resolve})
  const stored=new Promise<void>(resolve=>{committed=resolve})
  await page.route('**/api/projects',async route=>{
    if(route.request().postDataJSON().action!=='checklist')return route.continue()
    const response=await route.fetch()
    expect(response.ok()).toBeTruthy()
    committed()
    await gate
    await route.fulfill({response})
  })
  try{
    await b('Save changes').click()
    await stored
    await expect(receipt).toHaveCount(0)
    page.once('dialog',dialog=>dialog.accept())
    await page.locator('.projectLine a[href="/projects"]').click()
    await expect(page).toHaveURL(/\/projects$/)
  }finally{release()}
  await page.unrouteAll({behavior:'wait'})
  await expect(receipt).toHaveCount(0)
  await page.goBack()
  await expect(page.locator('.checklistSummary')).toContainText('Next')
  await expect(receipt).toHaveCount(0)
  await expect(page.locator('.savedRing.finish')).toHaveCount(0)
})
