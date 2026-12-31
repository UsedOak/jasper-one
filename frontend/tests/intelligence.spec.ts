import {expect,test} from '@playwright/test'
import {randomUUID} from 'node:crypto'

const baseURL='https://localhost:18443'
test.use({baseURL,ignoreHTTPSErrors:true,hasTouch:true})
test('customer intelligence stays scoped across work, people, locations and evidence',async({page,browserName})=>{
  await page.goto('/')
  await page.getByLabel('Username').fill('operator')
  await page.getByLabel('Password',{exact:true}).fill(process.env.TEST_PASSWORD!)
  await page.getByRole('button',{name:'Sign in'}).click()
  await page.getByText('Recent activity').waitFor()
  const {csrf}=await (await page.request.get('/api/session')).json()
  async function post(path:string,data:object){
    const r=await page.request.post('/api/'+path,{headers:{'X-CSRFToken':csrf,Referer:baseURL+'/'},data})
    expect(r.ok(),r.status()+' '+path).toBeTruthy()
    return r.json()
  }
  let c=await post('customers',{data:{kind:'Business',name:'Oak Street Studio',status:'Client',industry:'Design',phone:'555-0100',email:'studio@example.test'}})
  const path='customers/'+c.id
  async function add(group:string,data:object){
    c=await post(path+'/'+group,{data,version:c.version})
  }
  await add('locations',{name:'Gallery',address:'10 Fiction Street',service_site:true,parking:'Rear entrance'})
  await add('locations',{name:'Atelier',address:'20 Fiction Street'})
  await add('contacts',{person:{name:'Morgan Lane',email:'morgan@example.test'},responsibilities:['primary','media'],locations:[c.locations[0].id]})
  await add('contacts',{person:{name:'Alex Reed'},responsibilities:['it'],provider:'Cedar Networks',affiliation:'external'})
  const today=(await (await page.request.get('/api/'+path+'/intelligence')).json()).day
  await add('opportunities',{name:'Spring collection',stage:'Consultation',next_step:'Review homepage draft',follow_up:today})
  for(const [i,siteName] of ['Gallery','Journal','Collective'].entries()){
    const site=await post('projects',{action:'registerSite',intent:randomUUID(),customer:c.id,kind:'Website',platform:'Static',siteName,
      subdomain:'oak'+i,domain:'oak-studio-'+i+'.example.org',aliases:[],lifecycle:'Planned'})
    if(i<2)await post('projects',{action:'maintenance',id:site.id,siteVersion:site.version,intent:randomUUID(),status:'Covered',through:'2037-06-30',source:'Studio terms'})
  }
  const start=Date.now()
  await page.goto('/'+path)
  await expect(page.getByText(/2 of 3 websites covered/)).toBeVisible()
  await expect(page.locator('.ciGlance')).toContainText('Review homepage draft')
  await expect(page.locator('.ciBalance')).toContainText('Unavailable')
  console.log('Profile to verified panels (ms)',Date.now()-start)
  for(const [width,height] of [[320,700],[430,900],[844,390],[680,1024],[820,1180],[960,780],[961,780],[2560,1440],[1440,900],[390,844]]){
    await page.setViewportSize({width,height})
    await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth-innerWidth),{message:String(width)}).toBeLessThanOrEqual(1)
    if(process.env.CAPTURE&&[390,1440].includes(width))await page.screenshot({path:'test-results/'+browserName+'-profile-'+width+'.png',fullPage:true})
  }
  await page.locator('.ciBalance').click()
  await expect(page.getByText('Recorded work and costs')).toBeVisible()
  await page.goBack()
  await page.locator('.ciPerson a').first().click()
  await page.getByRole('link',{name:'Gallery',exact:true}).click()
  await page.getByRole('link',{name:'Files · 0'}).first().click()
  await expect(page.getByLabel('File location',{exact:true})).toHaveValue(c.locations[0].id)
  await expect(page.getByText('Upload locations · Gallery')).toBeVisible()
  await page.goBack()
  await expect(page.getByText('Rear entrance')).toBeVisible()
})
