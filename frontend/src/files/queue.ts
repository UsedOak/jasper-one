import {useEffect,useRef,useState} from 'react'
import type {CollectedUpload} from './collectUploadEntries'

export function message(body:any){
  return body?.detail||body?.[0]||'Access denied or session expired. Refresh and try again.'
}

type Job={file:File,path:string,name:string,nonce:string,fields:Record<string,string>,
  progress:number,status:string,error?:string,abort?:()=>void}

export function useUploads(csrf:string,scope:string,refresh:()=>void){
  const [jobs,set]=useState<Job[]>([])
  const pending=useRef<Job[]>([])
  const running=useRef(0)
  const live=useRef(true)
  function draw(){if(live.current)set([...pending.current])}
  useEffect(()=>{
    live.current=true
    function warn(e:BeforeUnloadEvent){
      if(pending.current.some(j=>j.status==='Waiting'||j.abort)){e.preventDefault();e.returnValue=true}
    }
    window.addEventListener('beforeunload',warn)
    return ()=>{
      live.current=false
      window.removeEventListener('beforeunload',warn)
      for(const j of pending.current)j.abort?.()
    }
  },[])
  async function upload(j:Job){
    running.current++
    const xhr=new XMLHttpRequest()
    let cancelled=false
    j.abort=()=>{cancelled=true;xhr.abort()}
    j.status='Checking'
    try{
      if(!j.file.size||j.file.size>64*1024*1024)throw Error('Choose a nonempty file up to 64 MiB.')
      const hash=new Uint8Array(await crypto.subtle.digest('SHA-256',await j.file.arrayBuffer()))
      if(cancelled)throw Error()
      const data=new FormData()
      for(const [key,value] of Object.entries({...j.fields,path:j.path,original:j.file.name,
        name:j.name,nonce:j.nonce,digest:Array.from(hash,b=>b.toString(16).padStart(2,'0')).join('')}))data.append(key,value)
      data.append('file',j.file)
      await new Promise<void>((resolve,reject)=>{
        xhr.open('POST','/api/files/upload'+scope)
        xhr.setRequestHeader('X-CSRFToken',csrf)
        xhr.responseType='json'
        xhr.timeout=300000
        xhr.upload.onprogress=e=>{
          j.progress=e.total?Math.floor(100*e.loaded/e.total):0
          j.status=j.progress===100?'Verifying':'Uploading'
          draw()
        }
        xhr.onload=()=>xhr.status>=200&&xhr.status<300&&xhr.response?.id?resolve():reject(Error(message(xhr.response)))
        xhr.onabort=xhr.onerror=xhr.ontimeout=()=>reject(Error('Connection lost. Retry to check the result.'))
        xhr.send(data)
      })
      j.status='Saved'
      refresh()
    }catch(e){
      j.status='Stopped'
      j.error=cancelled?'Canceled. Refresh to check for a completed save.':String(e)
    }finally{
      delete j.abort
      running.current--
      pump()
    }
  }
  function pump(){
    if(!live.current)return
    for(const job of pending.current){
      if(running.current>=2)break
      if(job.status==='Waiting')void upload(job)
    }
    draw()
  }
  function add(entries:CollectedUpload,fields:Record<string,string>){
    for(const {file,relativePath} of entries.files){
      pending.current.push({file,path:relativePath.slice(0,Math.max(0,relativePath.lastIndexOf('/'))),
        name:file.name,fields,nonce:crypto.randomUUID(),progress:0,status:'Waiting'})
    }
    pump()
  }
  return {jobs,add,clear(){pending.current=pending.current.filter(j=>j.abort||j.status==='Waiting');draw()},
    cancel(j:Job){if(j.abort)j.abort();else{j.status='Stopped';j.error='Canceled';draw()}},
    retry(j:Job,name:string){
      if(j.name!==name){j.name=name;j.nonce=crypto.randomUUID()}
      j.status='Waiting';j.error=undefined;j.progress=0;pump()
    }}
}
