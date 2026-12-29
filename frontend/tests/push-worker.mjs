// Execute the built worker with synthetic browser events. No service endpoint is contacted.
import {readFileSync} from 'node:fs'
import {runInNewContext} from 'node:vm'
import assert from 'node:assert/strict'
import {randomUUID} from 'node:crypto'

const handlers={},shown=[],opened=[],removed=[]
let windows=[],fail=false
const origin='https://fixture.test'
const self={
  location:{origin},
  addEventListener:(name,fn)=>{handlers[name]=fn},
  registration:{showNotification:async (title,options)=>{
    if(fail && options.icon)throw Error('Artwork unavailable')
    shown.push({title,...options})
  }},
  clients:{matchAll:async()=>windows,claim:async()=>{},openWindow:async url=>opened.push(url)},
}
const caches={keys:async()=>['jasper-shell-stock','unrelated'],delete:async key=>removed.push(key),match:async path=>path}
runInNewContext(readFileSync(new URL('../dist/sw.js',import.meta.url),'utf8'),{self,caches,URL,fetch:async()=>{throw Error('offline')}})
async function dispatch(name,options){
  let promise
  handlers[name]({...options,waitUntil:p=>{promise=p}})
  assert.ok(promise)
  await promise
}
await dispatch('activate',{})
assert.deepEqual(removed,['jasper-shell-stock'])
for(const path of ['/api/session','/manifest.webmanifest','/brand/icon/192.png','/api/brand/logo?v=a']){
  handlers.fetch({request:{url:origin+path,method:'GET'},respondWith:()=>assert.fail('private or stale cache')})
}
let offline
handlers.fetch({request:{url:origin+'/notifications',method:'GET',mode:'navigate'},respondWith:p=>{offline=p}})
assert.equal(await offline,'/index.html')
for(const kind of ['test','test','task_ready','reminder']){
  const id=randomUUID()
  await dispatch('push',{data:{json:()=>({kind,id,subject:'Private fixture'})}})
  const notice=shown.at(-1)
  assert.equal(notice.icon,'/brand/icon/192.png')
  assert.ok(!JSON.stringify(notice).includes('Private fixture'))
  await dispatch('notificationclick',{notification:{...notice,close(){}}})
  assert.equal(opened.at(-1),origin+'/notifications?focus='+id)
  windows=[{url:origin+'/locked',focus:async()=>{},navigate:async url=>opened.push(url)}]
}
assert.equal(new Set(shown.map(item=>item.tag)).size,4)
fail=true
for(const json of [()=>null,()=>{throw Error()},()=>({kind:'__proto__',id:'https://other.example'})]){
  await dispatch('push',{data:{json}})
  assert.equal(shown.at(-1).title,'Jasper One')
  await dispatch('notificationclick',{notification:{...shown.at(-1),close(){}}})
  assert.equal(opened.at(-1),origin+'/notifications')
}
assert.equal(shown.length,7)
console.log('Built worker display, click, recovery and offline cache checks passed')
