import {test,expect} from '@playwright/test'
import {mkdirSync} from 'node:fs'
test.use({baseURL:'https://localhost:18443',ignoreHTTPSErrors:true})
test('adaptive workspaces',async({page})=>{
 test.setTimeout(180000)
 const dir=process.env.WIDE_CAPTURE
 if(dir)mkdirSync(dir,{recursive:true})
 await page.route('**/api/alerts',r=>r.fulfill({json:{alerts:[{urgency:'High priority',priority:'High',lane:'waiting',fingerprint:'sample',summary:'Oak Ridge website',key:'sample'}],count:1}}))
 await page.route('**/api/projects',async route=>{
   if(route.request().postDataJSON()?.action!=='list') return route.continue()
   const items=[1,2].map(id=>({id,code:'PRJ-00000'+id,kind:'Infrastructure',name:'Office installation '+id,
     customer:{name:'Synthetic studio',status:'Active'},status:'Planning'}))
   await route.fulfill({json:{exists:true,items,count:items.length}})
 })
 await page.goto('/')
 await page.getByLabel('Username',{exact:true}).fill('operator')
 await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
 await page.getByRole('button',{name:'Sign in',exact:true}).click()
 await expect(page.locator('#main-content')).toBeVisible()
 const desktopPositions = new Map<number,number[]>()
 for(const path of ['search','projects','vault','business','business/settings','reports','notifications','','customers','opportunities','service','equipment','files','forms','notifications/settings','profile','admin','admin/integrations','admin/audit','admin/maintenance','admin/recovery','admin/development','system']){
   await page.setViewportSize({width:2560,height:1200})
   await page.goto('/'+path)
   await expect(page.locator('main h1').first()).toBeVisible()
   const alert=page.locator('.alertBanner')
   await expect(alert).toContainText('Oak Ridge website')
   if(path==='projects') await expect(page.locator('.projectGrid a.projectCard')).toHaveCount(2)
   await page.evaluate(()=>document.fonts.ready)
   const main=page.locator('main.content')
   const center=await main.evaluate(el=>{
     const {marginLeft,marginRight}=getComputedStyle(el)
     return Math.abs(parseFloat(marginLeft)-parseFloat(marginRight))
   })
   expect(center,path).toBeLessThan(2)
   expect((await main.boundingBox())!.width).toBeLessThanOrEqual(1928)
   expect((await alert.boundingBox())!.height,path).toBeLessThanOrEqual(60)
   if(path==='search'){
     const form=(await page.locator('.searchForm').boundingBox())!
     const library=(await page.locator('.searchLibrary').boundingBox())!
     expect(library.x).toBeGreaterThan(form.x+form.width)
     await alert.locator('summary').press('Enter')
     await expect(alert.locator('details')).toHaveAttribute('open','')
     await alert.locator('summary').press('Space')
   }
   if(path==='vault'){
     const vault=(await page.locator('.credentialsPage').boundingBox())!
     const box=(await main.boundingBox())!
     expect(vault.width).toBeLessThanOrEqual(560)
     expect(Math.abs(vault.x+vault.width/2-box.x-box.width/2)).toBeLessThan(1)
   }
   if(dir)await page.screenshot({path:dir+'/'+(path||'home').replace('/','-')+'.png'})
   for(const width of [320,375,390,430,440,768,1024,1366,1440,1920,2560,3440,3840]){
     await page.setViewportSize({width,height:900})
     if(width===2560 || width===3840){
       const positions=await page.evaluate(()=>['main.content','.account .launch','.profileLink','.theme button'].map(selector=>{
         const box=document.querySelector(selector)!.getBoundingClientRect()
         return Math.round(box.x)
       }))
       if(!desktopPositions.has(width)) desktopPositions.set(width,positions)
       expect.soft(positions,path+' header at '+width).toEqual(desktopPositions.get(width))
       expect.soft((await main.boundingBox())!.width,path).toBeCloseTo(1928,0)
     }
     const overflow=await main.evaluate(el=>Math.max(document.documentElement.scrollWidth-innerWidth,el.scrollWidth-el.clientWidth))
     expect.soft(overflow,path+' at '+width).toBeLessThanOrEqual(1)
   }
 }
})
