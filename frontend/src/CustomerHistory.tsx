import {useState,useMemo} from 'react'
import {useQuery,useQueryClient} from '@tanstack/react-query'
import {Link,useSearchParams} from 'react-router-dom'
import {Pin,History,NotebookPen} from 'lucide-react'
import {useWebsiteDraft} from './useWebsiteDraft'
import {Button} from './Button'
import {Tile} from './Identity'
import {RelationshipPicker} from './Selection'
import {labels} from './Responsibilities'
import {AuditReason} from './AuditReason'
import {useAdministrator,useBusinessDate} from './business'
import type {Workspace} from './Customers'

type Props={c:Workspace,limit?:number}
type Choice={id:string,label:string}
function Lookup({c,type,value,set}:{c:Workspace,type:string,value:Choice|null,set:(v:Choice|null)=>void}){
  const search=useMemo(()=>async(q:string,page:number,signal:AbortSignal)=>{
    const r=await fetch('/api/customers/'+c.id+'/timeline?'+new URLSearchParams({lookup:type,page:String(page),q}),{signal,cache:'no-store'})
    if(!r.ok)throw Error()
    return r.json()
  },[c.id,type])
  return <RelationshipPicker<Choice> compact label={type==='project'?'Project':'Website'} hint="Search by name" search={search}
    render={x=><strong>{x.label}</strong>} selected={value} onSelect={set}/>
}

function useHistoryPanel<T>(c:Workspace,path:string,editingVersion?:number){
  const admin=useAdministrator()
  return useQuery<T>({queryKey:['customerHistory',c.id,editingVersion??c.version,admin,path],enabled:editingVersion===undefined,gcTime:0,retry:false,
    queryFn:async({signal})=>{
      const r=await fetch('/api/customers/'+c.id+'/'+path,{cache:'no-store',signal:AbortSignal.any([signal,AbortSignal.timeout(15000)])})
      if(!r.ok)throw Error(r.status===403?'Access denied':r.status===400?'Filters changed. Reset filters to continue.':'History unavailable')
      return r.json()
    }})
}

type Event=Workspace['activity'][number]&{kind:string,url?:string,local:string,basis:string}
type Stream={items:Event[],kinds:string[],missing:string[],after?:string,selected:string,zone:string}
const glyph:Record<string,string>={Service:'/service',Workflow:'/workflows',Project:'/projects',Equipment:'/equipment',Mail:'/notifications',
  Website:'/websites',Renewal:'/websites',Expense:'/reports',Invoice:'/reports',Quote:'/opportunities',Agreement:'/forms'}
export function Timeline({c,limit}:Props){
  const [q,set]=useSearchParams()
  const keys=['project','site','place','contact']
  const key=keys.find(k=>q.get(k))||q.get('link')||''
  const active=new URLSearchParams()
  if(limit)active.set('preview','1')
  else for(const k of ['kind','day','after',...keys])if(q.get(k))active.set(k,q.get(k)!)
  const {data,error,refetch}=useHistoryPanel<Stream>(c,'timeline?'+active)
  function change(k:string,v:string){
    const next=new URLSearchParams(active)
    next.delete('after')
    if(k==='link')keys.forEach(i=>next.delete(i))
    if(v)next.set(k,v);else next.delete(k)
    next.set('tab','activity')
    set(next)
  }
  return <>
    {!limit&&<><div className="shortcuts"><Link to="?tab=activity&view=knowledge">Customer knowledge</Link>
      <Link to="?tab=activity&view=work">Work history</Link><Link to="?tab=activity">Reset filters</Link></div>
      <div className="ciTools">
        <label>Activity type<select value={q.get('kind')||''} onChange={e=>change('kind',e.target.value)}>
          <option value="">All activity</option>{data?.kinds.map(x=><option key={x}>{x}</option>)}</select></label>
        <label>Business date<input type="date" value={q.get('day')||''} onChange={e=>change('day',e.target.value)}/></label>
        <label>Related to<select value={key} onChange={e=>change('link',e.target.value)}>
          <option value="">All records</option><option value="contact">Person</option><option value="place">Location</option>
          <option value="project">Project</option><option value="site">Website</option></select></label>
        {['place','contact'].includes(key)&&<label>{key==='place'?'Location':'Person'}<select value={q.get(key)||''} onChange={e=>change(key,e.target.value)}>
          <option value="">Choose…</option>{c[key==='place'?'locations':'contacts'].map(x=><option key={x.id} value={x.id}>{x.person?.name||x.name}{x.archived?' · Archived':''}</option>)}</select></label>}
        {['project','site'].includes(key)&&<Lookup key={key} c={c} type={key} set={x=>x?change(key,x.id):change('link',key)}
          value={q.get(key)&&data?{id:q.get(key)!,label:data.selected}:null}/>}
      </div></>}
    {error?<p role="alert">{error.message} <Button onClick={()=>refetch()}>Retry</Button></p>:!data?<p role="status">Loading activity…</p>:<>
      {!limit&&<small>{data.zone} · Provider checks show observations only. {data.missing.length>0?'Incomplete or unavailable · '+data.missing.join(', '):''}</small>}
      {!data.items.length&&<p>No matching activity.</p>}
      <ol className="timeline">{data.items.map((event,i)=>{
        const subject=[...c.contacts,...c.locations,...c.opportunities].find(r=>r.id===event.subject)
        const day=event.local.slice(0,10)
        return <li key={event.kind+event.id}><Tile of={glyph[event.kind]||(subject?.stage?'/opportunities':'/customers')} size={28}/><div>
          {!limit&&day!==data.items[i-1]?.local.slice(0,10)&&<h3>{new Date(day+'T12:00:00').toLocaleDateString('en-US',{dateStyle:'full'})}</h3>}
          <strong>{event.action}</strong>
          {event.correspondence&&<p><Link className="mailActivity" to={'/correspondence?inbox=linked&message='+event.subject}>View correspondence</Link></p>}
          {subject&&<p>{subject.person?.name||subject.name}</p>}
          {Object.entries(event.changes).map(([k,v])=>Array.isArray(v)&&v[0]!==null&&k!=='archived'?
            <p key={k}>{k==='status'?'Relationship':k==='stage'?'Stage':k==='kind'?'Type':'Billing'} · {String(v[0])} → {String(v[1])}</p>:null)}
          <small>{event.kind} · {event.basis} {limit?day+' ':''}{event.local.slice(11,16)} · {event.actor}</small>
          {event.url&&<Link className="ciSource" to={event.url}>Open source</Link>}
          {!limit&&<details><summary>Event details</summary>{event.origin||c.number} · {event.local}
            {event.version&&' #'+event.version}<p>{Object.keys(event.changes).filter(k=>event.changes[k]===true).map(k=>k.replaceAll('_',' ')).join(', ')}</p>
            {event.reason&&<p>{event.reason}</p>}</details>}
        </div></li>
      })}</ol>
      {!limit&&data.after&&<Button onClick={()=>change('after',data.after!)}>Older activity</Button>}
      {!limit&&q.has('after')&&<Button onClick={()=>change('after','')}>Newest activity</Button>}
    </>}
  </>
}

type Note={note:string,revision:number,category:string,body:string,pinned:boolean,duties:string[],person:string|null,
  location:string|null,site:string|null,siteLabel:string,author:string,created:string,origin:string,inherited:boolean}
type Notes={categories:string[],total:number,items:Note[]}
type Edit={operation:'pin'|'unpin'|'create'|'edit',row?:Note,version:number}
export function Knowledge({c,limit,csrf}:Props&{csrf:string}){
  const [q,set]=useSearchParams()
  const page=limit?1:Number(q.get('page')||1)
  const note=limit?'':q.get('note')||''
  const [edit,open]=useState<Edit>()
  const {data,error,refetch}=useHistoryPanel<Notes>(c,'knowledge?'+new URLSearchParams({page:String(page),...(limit?{preview:'1'}:{}),...(note?{note}:{})}),edit?.version)
  useWebsiteDraft(!!edit,true)
  const [site,choose]=useState<Choice|null>(null)
  const [problem,fail]=useState('')
  const [busy,lock]=useState(false)
  const cache=useQueryClient()
  const when=useBusinessDate()
  const canWrite=!limit&&!note&&!['Do Not Engage','Archived'].includes(c.status)
  const names=labels(c.responsibilityGroups)
  const row=edit?.row
  const writing=edit?.operation==='create'||edit?.operation==='edit'
  const all='?tab=activity&view=knowledge'
  function begin(operation:Edit['operation'],row?:Note){
    open({operation,row,version:c.version})
    choose(row?.site?{id:row.site,label:row.siteLabel}:null)
    fail('')
  }
  return <section className="panel ciKnowledge">
    <div className="fmRow"><h2><NotebookPen aria-hidden/> {note?'Guidance history':'Customer knowledge'}</h2>
      {canWrite&&!edit&&<Button onClick={()=>begin('create')}>Add guidance</Button>}</div>
    {!limit&&<Link to={note?all:'?tab=activity'}>{note?'All guidance':'Activity timeline'}</Link>}
    {error?<p role="alert">{error.message} <Button onClick={()=>refetch()}>Retry</Button></p>:!data?<p role="status">Loading guidance…</p>:<>
      {edit&&<form className="ciEditor" onSubmit={async e=>{
        e.preventDefault()
        if(busy)return
        if(writing&&row&&((row.person&&!c.contacts.some(x=>x.person?.id===row.person&&!x.archived))||
            (row.location&&!c.locations.some(x=>x.id===row.location&&!x.archived))||(!row.site&&row.siteLabel))&&
            !confirm('An original link is unavailable. Save with the currently visible relationships?'))return
        const f=new FormData(e.currentTarget)
        const payload={version:edit.version,operation:edit.operation,note:row?.note,revision:row?.revision,reason:f.get('reason'),
          ...(writing?{category:f.get('category'),body:f.get('body'),person:f.get('person')||null,location:f.get('location')||null,
            site:site?.id||null,duties:f.getAll('duty')}:{})}
        lock(true);fail('')
        try{
          const r=await fetch('/api/customers/'+c.id+'/knowledge',{method:'POST',headers:{'X-CSRFToken':csrf,'Content-Type':'application/json'},body:JSON.stringify(payload)})
          if(!r.ok){fail(r.status===409?'Customer changed. Copy your edits and reload before saving.':r.status===403?'Access denied.':'Check the text, reason and linked records.');return}
          open(undefined)
          await cache.invalidateQueries({queryKey:['customer',c.id]})
          await cache.invalidateQueries({queryKey:['customerHistory',c.id]})
        }catch{fail('Connection interrupted. Check history before trying again.')}finally{lock(false)}
      }}>
        {writing?<><label>Category<select name="category" defaultValue={row?.category||'General reference'}>{data.categories.map(x=><option key={x}>{x}</option>)}</select></label>
          <label>Guidance<textarea name="body" rows={4} maxLength={2000} defaultValue={row?.body} required/></label>
          <details open={!!row?.duties.length}><summary>Follow current responsibilities</summary><div className="ciFilters">
            {Object.entries(names).filter(([k])=>k!=='other').map(([k,v])=><label key={k}><input type="checkbox" name="duty" value={k} defaultChecked={row?.duties.includes(k)}/>{v}</label>)}</div></details>
          <div className="ciTools"><label>Specific person<select name="person" defaultValue={row?.person||''}><option value="">None</option>
            {c.contacts.map(x=><option key={x.id} value={x.person!.id} disabled={x.archived}>{x.person!.name}{x.archived?' · Archived':''}</option>)}</select></label>
          <label>Location<select name="location" defaultValue={row?.location||''}><option value="">None</option>
            {c.locations.map(x=><option key={x.id} value={x.id} disabled={x.archived}>{x.name}{x.archived?' · Archived':''}</option>)}</select></label>
          <Lookup c={c} type="active" value={site} set={choose}/></div></>:<p>{edit.operation==='pin'?'Pin':'Unpin'} “{row?.body}”?</p>}
        {edit.version!==c.version&&<p role="alert">Customer changed. Copy your guidance before reloading the latest version.</p>}
        <label>Reason<AuditReason maxLength={500}/></label>
        {problem&&<p role="alert">{problem}</p>}
        <div className="shortcuts"><Button disabled={busy} type="button" onClick={()=>open(undefined)}>Cancel</Button>
          <Button type="submit" disabled={busy||edit.version!==c.version} variant="primary">{writing?'Save guidance':'Confirm '+edit.operation}</Button></div>
      </form>}
      {limit&&!data.items.some(x=>x.pinned)&&<p>No pinned guidance.</p>}
      {!limit&&!data.total&&!edit&&<p>No guidance recorded.</p>}
      {data.items.filter(x=>!limit||x.pinned).map(x=>{
        const person=c.contacts.find(p=>p.person?.id===x.person)
        const place=c.locations.find(p=>p.id===x.location)
        return <article key={x.note+x.revision}>
          <strong>{x.pinned&&<><Pin aria-hidden/> {x.inherited?'Previously pinned':'Pinned'} · </>}{x.category}</strong>
          <p>{limit&&x.body.length>150?x.body.slice(0,150)+'…':x.body}</p>
          {x.inherited&&<small>Retired record · {x.origin} · Review relationships before reuse</small>}
          {!limit&&<>
            {x.duties.map(k=><p key={k}>{names[k]} · {x.inherited?'Original assignment unavailable':c.contacts.filter(p=>!p.archived&&p.responsibilities?.includes(k)).map(p=>p.person?.name).join(', ')||'Unassigned'}</p>)}
            {x.person&&<p>Person · {person?.person?.name||'Unavailable'} {person?.archived&&'· Archived'}</p>}
            {x.location&&<p>Location · {place?.name||'Unavailable'} {place?.archived&&'· Archived'}</p>}
            {x.siteLabel&&<p>Website · {x.siteLabel}</p>}
            <small>{x.author} · {when(x.created)} · Revision {x.revision}</small>
            {!edit&&!note&&<div className="shortcuts">
              {canWrite&&!x.inherited&&<><Button onClick={()=>begin(x.pinned?'unpin':'pin',x)}>{x.pinned?'Unpin':'Pin'}</Button>
                <Button onClick={()=>begin('edit',x)}>Edit guidance</Button></>}
              <Link to={all+'&note='+x.note}><History/> History</Link></div>}
          </>}
        </article>
      })}
      {limit?<Link className="ciSource" to={all}>View all guidance ({data.total})</Link>:!edit&&[page-1,page+1].map(n=>n>0&&(n-1)*20<data.total&&
        <Button key={n} onClick={()=>set({tab:'activity',view:'knowledge',page:String(n),...(note?{note}:{})})}>{n<page?'Previous':'Next'}</Button>)}
    </>}
  </section>
}
