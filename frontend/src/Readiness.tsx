import { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { ChevronRight, TriangleAlert } from 'lucide-react'
import { Button } from './Button'
import { useBusiness } from './business'
import './readiness.css'
let zone = 'America/New_York'

const labels = {
  quote: 'Quote', agreement: 'Service agreement', deposit: 'Deposit',
  balance: 'Final balance', acceptance: 'Project acceptance',
  invoice: 'Invoice', coverage: 'Service coverage',
}
type Kind = keyof typeof labels
type Row = {
  id:string; purpose:Kind; group?:string; enabled:boolean; checked:string|null
  stale:boolean; busy:boolean; problem:boolean|string; state?:string
  total?:number; credited?:number; remaining?:number
}
type Summary = {
  items: Row[]; testOnly:boolean; review:boolean; workflow:string|null
  trial:string|null; eligibleForTest:boolean; project:{id:string;status:string}|null
}
type Detail = Row & {
  valid:boolean; title?:string; detail?:string; created?:string; payments?:string[]
  history?:{at:string;detail?:string;state?:string}[]
}
type View = Kind | 'Billing' | 'Agreements'
const amount = (cents:number) => (cents/100).toLocaleString('en-US',{style:'currency',currency:'USD'})
const date = (value:string) => new Date(value).toLocaleString('en-US',{timeZone:zone,timeZoneName:'short'})
const kind = (item:Row):Kind => item.purpose==='agreement' && item.group==='Project acceptance' ? 'acceptance' : item.purpose
const states:Record<string,string> = {
  partially_paid:'Partially paid', paid:'Paid', accepted:'Accepted', completed:'Signed',
  draft:'Draft', pending:'Pending', sent:'Sent', declined:'Declined', expired:'Expired',
}
function warning(row:Row) {
  if(row.problem || ['declined','expired','void','cancelled','archived','rejected','refunded'].includes(row.state||'')) return 'Review required'
  if(!row.enabled) return 'Checks paused'
  if(row.busy) return 'Verifying'
  if(!row.checked) return 'Awaiting verification'
  if(row.stale) return 'Verification overdue'
  if(!row.state) return 'Status unavailable'
  return ''
}
export function statusName(purpose:string|null|undefined, state:string|null|undefined, group?:string) {
  if(!state) return 'Status unavailable'
  const label=states[state] || state.replaceAll('_',' ')
  if(purpose==='agreement' && ['sent','pending'].includes(state) && group!=='Project acceptance') return 'Waiting for signature'
  return label
}
function status(row:Row) {
  if(warning(row)) return warning(row)
  const state=statusName(row.purpose,row.state,row.group)
  if(row.total==null) return state
  if(row.credited==null || row.remaining==null) return state+' · '+amount(row.total)
  return amount(row.credited)+' of '+amount(row.total)+' received · '+amount(row.remaining)+' remaining'
}
export type RequirementState = {
  purpose?:string|null; group?:string
  enabled?:boolean; checked?:string|null; stale?:boolean; busy?:boolean
  problem?:boolean|string; state?:string|null; total?:number|null
  credited?:number|null; remaining?:number|null
}
// Reuse the opportunity readiness vocabulary on contextual project closeout rows.
export function requirementStatus(item:RequirementState) {
  const row:Row = {
    id:'', purpose:(item.purpose as Row['purpose'])||'quote', group:item.group,
    enabled:item.enabled!==false, checked:item.checked??null,
    stale:!!item.stale, busy:!!item.busy, problem:item.problem??false,
    state:item.state??undefined, total:item.total??undefined,
    credited:item.credited??undefined, remaining:item.remaining??undefined,
  }
  const text=status(row)
  if(!warning(row) && item.total!=null && item.credited!=null && item.remaining!=null) {
    const label=statusName(row.purpose,row.state,row.group)
    if(label && !text.startsWith(label)) return label+' · '+text
  }
  return text
}
async function read<T>(url:string,signal:AbortSignal):Promise<T> {
  const response=await fetch(url,{signal,cache:'no-store'})
  if(!response.ok) throw new Error('Unavailable')
  return response.json()
}
function Evidence({id,view,close}:{id:string;view:View;close:()=>void}) {
  const dialog=useRef<HTMLDialogElement>(null)
  useEffect(()=>{
    const node=dialog.current!
    node.showModal()
    return ()=>node.close()
  },[])
  const query=useQuery({
    queryKey:['provider-links','opportunity',id],
    queryFn:({signal})=>read<{items:Detail[]}>('/api/provider-links/opportunity/'+id,signal),
    retry:false,
  })
  const items=query.data?.items.filter(item=>item.valid && (view==='Billing'
    ? ['invoice','deposit','balance','quote'].includes(item.purpose)
    : view==='Agreements' ? ['agreement','coverage'].includes(item.purpose) : kind(item)===view))
  const title=view==='Billing'||view==='Agreements'?view:labels[view]
  return <dialog className="evidenceSheet" ref={dialog} aria-label={title} onCancel={event=>{event.preventDefault();close()}}>
    <header><h2>{title}</h2><Button onClick={close}>Close</Button></header>
    {query.isError?<p role="alert">Unable to verify details. <Button onClick={()=>query.refetch()}>Retry</Button></p>
      :query.isFetching||!items?<p>Loading details…</p>:!items.length?<p>No visible records. Check Manage links for available matches.</p>
      :items.map(item=><article key={item.id}>
        <strong>{labels[kind(item)]} · {['agreement','coverage'].includes(item.purpose)?'DocuSeal':'Inkvoice'}</strong>
        {item.title&&<p>{item.title}</p>}
        <p>{status(item)}</p>
        {item.problem&&<p role="alert">{item.problem}</p>}
        {item.created&&<small>Created {date(item.created)}</small>}
        {item.checked&&<p>Last verified {date(item.checked)}</p>}
        {item.detail&&<p>{warning(item)?'Last observation · ':''}{item.detail}</p>}
        {item.payments?.map((payment,i)=><p key={i}>Payment {i+1} · {payment}</p>)}
        {!!item.history?.length&&<details><summary>Verification history</summary>
          {item.history.map((event,i)=><p key={i}>{date(event.at)} · {event.state?.replaceAll('_',' ')} {event.detail}</p>)}
        </details>}
      </article>)}
  </dialog>
}

export function Readiness({id}:{id:string}) {
  const business = useBusiness()
  zone = business.calendar?.timezone || 'America/New_York'
  const [view,setView]=useState<View>()
  const origin=useRef<HTMLButtonElement|null>(null)
  function open(button:HTMLButtonElement, target:View) {
    origin.current=button
    setView(target)
  }
  useEffect(()=>{
    if(!view && origin.current) {
      origin.current.focus({preventScroll:true})
      origin.current=null
    }
  },[view])
  const query=useQuery({
    queryKey:['readiness',id], retry:false, refetchInterval:30000,
    queryFn:({signal})=>read<Summary>('/api/provider-links/opportunity/'+id+'?view=readiness',signal),
  })
  const data=query.data
  if(query.isError) return <p role="alert">Project readiness unavailable. <Button onClick={()=>query.refetch()}>Retry</Button></p>
  if(!data) return <p role="status">Checking project readiness…</p>
  const rows=(key:Kind)=>data.items.filter(item=>kind(item)===key)
  const requirements:Kind[]=['quote','agreement','deposit']
  const closeout:Kind[]=['balance','acceptance']
  const problem=data.items.find(item=>warning(item)==='Review required')||data.items.find(warning)
  const conflict=[...requirements,...closeout].find(key=>rows(key).length>1)
  const missing=requirements.find(key=>!rows(key).length)
  const deposit=rows('deposit')[0]
  const signing=rows('agreement')[0]
  const review=data.review||conflict||/review|hold|changed/i.test([data.trial,data.workflow].join(' '))
  const headline=review?'Review required':problem?warning(problem):data.project?'Project created'
    :data.eligibleForTest?'Eligible for test kickoff':missing?labels[missing]+' not linked'
    :data.workflow|| (deposit?.remaining && signing?.state==='completed'?'Deposit outstanding':'Tracking only')
  const next=conflict?'Check the linked records for '+labels[conflict].toLowerCase()+'.'
    :problem?labels[kind(problem)]+' · '+warning(problem)+(problem.checked?' · Last verified '+date(problem.checked):'')
    :data.review?'Check the opportunity and its linked records.'
    :data.trial|| (missing?'Check Manage links for a matching '+labels[missing].toLowerCase()+'.'
    :deposit?.remaining && signing?.state==='completed'?'Agreement signed. The deposit invoice has '+amount(deposit.remaining)+' remaining.'
    :!data.workflow?'Linked records are monitored. Automatic kickoff is off.':null)
  function manage() {
    const panel=document.getElementById(id)?.querySelector<HTMLDetailsElement>('.providerLinks')
    if(panel) {
      panel.open=true
      panel.querySelector('summary')?.focus()
      panel.scrollIntoView({block:'nearest'})
    }
  }
  function requirement(key:Kind) {
    const list=rows(key)
    return <button key={key} className="requirement" type="button" onClick={e=>open(e.currentTarget,key)}>
      <span>{labels[key]}</span>
      <strong>{list.length>1?list.length+' records · Review required':list.length?status(list[0]):'Not linked'}</strong>
      <ChevronRight aria-hidden size={18}/>
    </button>
  }
  return <section className="readiness" aria-label="Project readiness">
    <small>Project readiness{data.testOnly?' · Test only · No real work authorized':''}{!data.workflow && !data.project && headline!=='Tracking only'?' · Tracking only':''}</small>
    <h3>{(review||problem)&&<TriangleAlert aria-hidden size={18}/>}{headline}</h3>
    {next&&<p>{next}</p>}
    {data.workflow&&data.workflow!==headline&&<p>{data.workflow}</p>}
    {data.project&&<Button asChild variant="primary"><Link to={'/projects/'+data.project.id}>Open project · {data.project.status}</Link></Button>}
    {!data.project&&(review||problem||missing||data.eligibleForTest)&&<Button onClick={manage}>
      {review||problem?'Review linked evidence':data.eligibleForTest?'Review test kickoff':'Manage links'}
    </Button>}
    {requirements.map(requirement)}
    {closeout.some(key=>rows(key).length>0)&&<><small>Project closeout</small>{closeout.filter(key=>rows(key).length).map(requirement)}</>}
    <div><Button onClick={e=>open(e.currentTarget,'Billing')}>Billing</Button><Button aria-label="Agreements for this opportunity" onClick={e=>open(e.currentTarget,'Agreements')}>Agreements</Button></div>
    {view&&<Evidence id={id} view={view} close={()=>setView(undefined)}/>}
  </section>
}
