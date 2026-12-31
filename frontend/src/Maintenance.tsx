import {AlarmClock,ShieldCheck,ShieldQuestion} from 'lucide-react'
import {useQueryClient} from '@tanstack/react-query'
import {useState,useEffect} from 'react'
import {Button} from './Button'
import {AuditReason} from './AuditReason'
import {useAdministrator,useBusiness} from './business'

export type Contract={status:string,through?:string,soon?:boolean,source?:string}
export type Coverage={total:number,one?:Contract,covered:number,expired:number,unverified:number,next?:string}
const date=(s?:string)=>s?s.slice(5,7)+'/'+s.slice(8)+'/'+s.slice(0,4):''
export function Shield({fact,summary}:{fact?:Contract,summary?:Coverage}){
  const item=fact||summary?.one
  const good=item?.status==='Covered'
  const Icon=item?.soon?AlarmClock:good||summary?.covered?ShieldCheck:ShieldQuestion
  const label=item? (good?'Good through '+date(item.through):item.status==='Expired'?'Expired '+date(item.through):item.status)
    :!summary?'Unavailable':!summary.total?'No websites':
      [summary.covered+' of '+summary.total+' websites covered',summary.next&&'Next expiration '+date(summary.next),
        summary.unverified?summary.unverified+' unverified':'',summary.expired?summary.expired+' expired':''].filter(Boolean).join(' · ')
  return <span className="ciShield" data-soon={item?.soon||item?.status==='Expired'}><Icon aria-hidden/><span>Maintenance Contract: {label}{item?.soon?' · Expiring soon':''}</span></span>
}
export function Maintenance({fact,disabled,save}:{fact:Contract,disabled:boolean,save:(data:object)=>Promise<void>}){
  const admin=useAdministrator()
  const [editing,edit]=useState(false),[busy,setBusy]=useState(false),[error,fail]=useState('')
  const current=fact?.status==='Expired'?'Covered':fact?.status||'Unverified'
  const [status,change]=useState(current)
  const [intent,reset]=useState(()=>crypto.randomUUID())
  return <div className="ciContract">
    <Shield fact={fact}/>
    {fact?.source&&<small>Recorded manually · {fact.source}</small>}
    {admin&&!disabled&&!editing&&<Button onClick={()=>{change(current);edit(true)}}>Record maintenance</Button>}
    {editing&&<form className="projectForm" onSubmit={async e=>{
      e.preventDefault()
      if(busy)return
      const data=Object.fromEntries(new FormData(e.currentTarget))
      setBusy(true);fail('')
      try{await save({...data,intent});reset(crypto.randomUUID());edit(false)}
      catch(e){fail(e instanceof Error?e.message:'Could not save. Check the current website version.')}
      finally{setBusy(false)}
    }}>
      <label>Recorded coverage<select disabled={busy} name="status" value={status} onChange={e=>change(e.target.value)}>
        <option>Unverified</option><option>No</option><option>Covered</option></select></label>
      {status==='Covered'&&<label>Covered through<input required type="date" name="through" defaultValue={fact?.through||''}/></label>}
      <label>Agreement reference<input name="source" maxLength={180} defaultValue={fact?.source}/></label>
      <label>Reason<AuditReason maxLength={500}/></label>
      {error&&<p role="alert">{error}</p>}
      <div className="projectLine"><Button type="button" disabled={busy} onClick={()=>edit(false)}>Cancel</Button>
      <Button variant="primary" disabled={busy}>Save coverage</Button></div>
    </form>}
  </div>
}

// Resolve midnight against the configured zone, including offset changes and skipped hours.
export function useCoverageRefresh(){
  const {calendar}=useBusiness()
  const cache=useQueryClient()
  useEffect(()=>{
    const format=new Intl.DateTimeFormat('en-CA',{timeZone:calendar.timezone})
    let timer:number
    function schedule(refresh=false){
      window.clearTimeout(timer)
      if(refresh)for(const key of ['customerIntel','managedSite','project','projects']){
        void cache.invalidateQueries({queryKey:[key]})
      }
      let low=Date.now(),high=low+36*3600000
      const date=format.format(low)
      while(high-low>100){
        const middle=Math.floor((high+low)/2)
        if(format.format(middle)===date)low=middle
        else high=middle
      }
      timer=window.setTimeout(()=>schedule(true),high-Date.now())
    }
    function resume(){if(!document.hidden)schedule(true)}
    schedule()
    document.addEventListener('visibilitychange',resume)
    return ()=>{window.clearTimeout(timer);document.removeEventListener('visibilitychange',resume)}
  },[calendar.timezone,cache])
}
