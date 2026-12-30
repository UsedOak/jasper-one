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
