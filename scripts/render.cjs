// PrivateNetwork denies direct internet access. The broker supplies bounded anonymous GETs.
const {chromium} = require('./playwright-core')
const lines = require('node:readline').createInterface({input:process.stdin})[Symbol.asyncIterator]()
async function receive() {
  const {value} = await lines.next()
  const reply = JSON.parse(value)
  if (!reply) throw Error('Unavailable')
  return reply
}
async function capture() {
  const first = await receive()
  const address = new URL(first.url)
  address.hash = ''
  first.url = address.href
  const browser = await chromium.launch({chromiumSandbox:true, args:['--disable-gpu','--disable-background-networking']})
  try {
    const context = await browser.newContext({viewport:{width:1440,height:900}, serviceWorkers:'block',acceptDownloads:false})
    const page = await context.newPage()
    let initial = true
    let chain = Promise.resolve()
    await context.route('**/*', async route => {
      const request = route.request()
      try {
        const url = new URL(request.url())
        if (url.protocol !== 'https:' || url.username || url.password || request.method() !== 'GET')
          return route.abort()
        let asset
        if (initial && request.isNavigationRequest() && request.url() === first.url) {
          initial = false
          asset = first
        } else {
          if (request.isNavigationRequest() || !['stylesheet','script','font','image','fetch','xhr'].includes(request.resourceType()))
            return route.abort()
          // Match each reply to one outstanding request on the inherited socket.
          const result = chain.then(async () => {
            process.stdout.write(JSON.stringify({get:request.url()})+'\n')
            return receive()
          })
          chain = result.catch(()=>{})
          asset = await result
        }
        await route.fulfill({status:200, headers:asset.headers, body:Buffer.from(asset.data,'base64')})
      } catch { await route.abort().catch(()=>{}) }
    })
    await page.goto(first.url,{waitUntil:'domcontentloaded',timeout:18000})
    await page.waitForLoadState('load',{timeout:7000}).catch(()=>{})
    await page.waitForLoadState('networkidle',{timeout:2500}).catch(()=>{})
    await page.evaluate(()=>Promise.race([
      Promise.allSettled([document.fonts.ready,...Array.from(document.images,i=>i.decode())]),
      new Promise(resolve=>setTimeout(resolve,3000))
    ]))
    await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))))
    if (initial || new URL(page.url()).origin !== new URL(first.url).origin ||
        await page.locator('input[type=password],#challenge-running,#challenge-form').count() ||
        /just a moment|verify you are human|access denied|security verification|^sign in$|^log in$/i.test(await page.title()))
      throw Error('Restricted')
    const session = await context.newCDPSession(page)
    const {data} = await session.send('Page.captureScreenshot',{format:'webp',quality:78,captureBeyondViewport:false})
    await new Promise(resolve=>process.stdout.write(JSON.stringify({image:data})+'\n',resolve))
  } finally { await browser.close() }
}
capture().then(()=>process.exitCode=0).catch(()=>{process.stdout.write('null\n');process.exitCode=1}).finally(()=>process.stdin.destroy())
