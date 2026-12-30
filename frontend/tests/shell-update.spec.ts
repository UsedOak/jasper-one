import {test,expect} from '@playwright/test'
import {readFileSync,writeFileSync} from 'node:fs'
import {resolve} from 'node:path'

// Only run in a disposable copy of the browser harness. Never replace installed files.
test.use({baseURL:'https://localhost:18443',ignoreHTTPSErrors:true,serviceWorkers:'allow',
  hasTouch:true,viewport:{width:390,height:844}})
test('two tabs keep the expense draft through a static cache replacement',async({page,context,browserName})=>{
  const path=resolve('dist/sw.js')
  test.skip(browserName!=='chromium'||process.env.ISOLATED_WORKER!==path||!(path.includes('/logs/13/run')||path.includes('/logs/14/run')))
  test.setTimeout(90000)
  const original=readFileSync(path,'utf8')
  const cd=await context.newCDPSession(page)
  await cd.send('Emulation.setCPUThrottlingRate',{rate:4})
  await cd.send('Network.enable')
  await cd.send('Network.emulateNetworkConditions',{offline:false,latency:100,downloadThroughput:900000,uploadThroughput:400000})
  try{
    writeFileSync(path,original.replace(/const VERSION = '[^']+'/, "const VERSION = 'previous-fixture'"))
    await page.goto('/reports')
    await page.getByLabel('Username').fill('operator')
    await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
    await page.getByRole('button',{name:'Sign in'}).click()
    await page.getByRole('tab',{name:'Profitability'}).click()
    await page.getByRole('button',{name:'Add expense'}).first().click()
    const vendor=page.locator('[name=vendor]')
    await vendor.fill('Pending changes')
    await page.waitForFunction(()=>navigator.serviceWorker.controller)
    const other=await context.newPage()
    await other.goto('/work')
    await other.locator('.workHome').waitFor()
    writeFileSync(path,original)
    await other.evaluate(async()=>{await (await navigator.serviceWorker.ready).update()})
    const reload=other.getByRole('button',{name:'Reload to update'})
    await reload.waitFor()
    await Promise.all([other.waitForEvent('load'),reload.click()])
    await other.locator('.workHome').waitFor()
    await expect(vendor).toHaveValue('Pending changes')
    await expect(page.getByText('Reload to update')).toBeVisible()
    const urls=await other.evaluate(async()=>{
      const keys=await caches.keys()
      return {keys,paths:(await (await caches.open(keys[0])).keys()).map(r=>new URL(r.url).pathname)}
    })
    expect(urls.keys).toHaveLength(1)
    expect(urls.keys[0]).not.toContain('previous-fixture')
    expect(urls.paths.length).toBeGreaterThan(1)
    expect(urls.paths.every(p=>/^\/(index\.html$|assets\/|icons\/)/.test(p))).toBeTruthy()
    await context.setOffline(true)
    await other.reload()
    await other.locator('#root > *').first().waitFor()
    await expect(vendor).toHaveValue('Pending changes')
  }finally{writeFileSync(path,original)}
})
