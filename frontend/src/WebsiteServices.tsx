import {RenewalExpense} from './Finance'
import {useWebsiteDraft} from './useWebsiteDraft'
import {useState,useMemo} from 'react'
import {useLocation,useSearchParams} from 'react-router-dom'
import {useQuery,useQueryClient} from '@tanstack/react-query'
import {AuditReason} from './AuditReason'
import {Button} from './Button'
import {RelationshipPicker,Select} from './Selection'
import {useTask,when} from './equipmentApi'
import {request} from './Projects'

type Site = {id:string;siteName:string;domain:string;metadata:Record<string,string>}
type Link = {id:string;name:string;included_through?:string}
type Decision = {followed_on?:string;follow_up?:string;id:string;due:string;purpose:string;state:string}
type Term = {
  id:string;version:number;state:string;category:string;provider:string;providerReview:boolean
  resource:string;expected_cents:number|null;sites:Link[];gap:number|null
  decisions:Decision[];history?:{renewal?:{id:string;category:string;provider:string;expected_cents:number|null};action:string;created:string;evidence:string;version:number}[]
  payer:string;renewer:string;decider:string;interval:string;auto_renew:string
  effective:string;renewal:string;expires:string;cancellation:string;included_through:string
  notes:string;agreement:string
}
type List = {more:boolean;canManageServices:boolean;items:Term[];today:string;bands:number[]}
type Props = {csrf:string;site:Site;disabled:boolean}
type Edit = {setup?:string;ending?:boolean;term?:Term;decision?:Decision}
const roles = ['Unknown','Jasper','Customer','Other','Not applicable']
const providerDates = {cancellation:'Decision or cancellation deadline',renewal:'Renewal date',expires:'Expiration date'}
const money = (n:number)=>Math.trunc(n/100)+'.'+String(n%100).padStart(2,'0')
function readable(day:string) {
  return day ? new Date(day+'T12:00:00Z').toLocaleDateString(undefined,{dateStyle:'medium',timeZone:'UTC'}) : 'Unknown'
}

export function WebsiteServices({csrf,site,disabled}:Props) {
  const route=useLocation()
  const [params,navigate] = useSearchParams()
  const page=Math.min(100000,Math.max(1,parseInt(params.get('termsPage')||'1',10)||1))
  function go(n:number){
    const next=new URLSearchParams(params)
    next.set('termsPage',String(n))
    next.delete('term')
    navigate(next,{replace:true,state:route.state})
  }
  const focus = params.get('decision')
  const setup = ['Domain','Hosting'].find(k=>k===params.get('setup'))
  const opened=params.get("term")
  function open(id:string){
    const next=new URLSearchParams(params)
    if(id)next.set("term",id)
    else next.delete("term")
    navigate(next,{replace:true,state:route.state})
  }
  const [editing,edit] = useState<Edit>()
  useWebsiteDraft(!!editing)
  const query = useQuery({queryKey:['websiteTerms',site.id,page,focus],
    queryFn:()=>request<List>(csrf,{action:'terms',site:site.id,page,focus}), retry:false})
  if(query.isError&&!query.data)return <p role="alert">Services unavailable. <Button onClick={()=>query.refetch()}>Retry</Button></p>
  if(!query.data)return <p role="status">Loading services…</p>
  const {items,canManageServices} = query.data
  if(editing)return <ServiceForm timing={query.data} {...editing} site={site} csrf={csrf} canManageServices={canManageServices} close={()=>{open(editing.term?.id||"");edit(undefined)}}/>
  return <section className="websiteServices">
    <div className="projectLine"><h2>Hosting and services</h2>
      {canManageServices&&!disabled&&<Button onClick={()=>edit({setup})}>{setup?'Add '+setup.toLowerCase()+' service':'Add service'}</Button>}
    </div>
    {!items.length&&<p>No services recorded.</p>}
    {focus&&page===1&&!items.some(t=>t.decisions.some(r=>r.id===focus))&&<p role="status">This decision is no longer open.</p>}
    {query.isRefetchError&&<p role="alert">Refresh unavailable. Showing earlier service terms. <Button onClick={()=>query.refetch()}>Retry</Button></p>}
    {items.map(t=><article className="panel projectCard" key={t.id}>
      <h3>{t.category} · {t.provider||'Provider unknown'}</h3>
      {['Transferred','Discontinued'].includes(t.state)&&<strong>{t.state}</strong>}
      {t.state==='Active'&&t.renewer==='Unknown'&&<p>Clarify who will renew this service.</p>}
      {t.state==='Active'&&t.auto_renew==='Yes'&&<p>Verify the provider’s renewal outcome.</p>}
      {t.state==='Active'&&!t.decisions.some(r=>r.purpose==='Provider')&&<p>No provider deadline recorded.</p>}
      <p>Paid by {t.payer} · Renewed by {t.renewer} · Decision by {t.decider}</p>
      {t.state==='Draft'&&<strong>Review existing coverage before reminders start.</strong>}
      {t.gap!==null&&t.gap>0&&<strong role="alert">Provider coverage ends {t.gap} days before the customer promise.</strong>}
      {[...t.decisions].sort((a,b)=>a.due.localeCompare(b.due)).map(r=><div className="projectLine" key={r.id}>
        <strong>{r.id===focus?'Selected · ':''}{r.purpose} · {readable(r.due)} · {r.state}{r.follow_up && r.follow_up<=query.data!.today && r.state==='On hold'?' · Follow-up due · on hold':
          r.follow_up?' · Follow-up '+readable(r.follow_up):r.followed_on===query.data!.today?' · Follow up today':''}</strong>
        {!disabled&&(canManageServices||t.providerReview||r.purpose==='Coverage')&&
          <Button variant="primary" onClick={()=>edit({term:t,decision:r})}>Review renewal</Button>}
      </div>)}
      <details open={opened===t.id||(opened===null&&t.decisions.some(r=>r.id===focus))}
        onToggle={e=>{
          if(e.currentTarget.open && opened!==t.id)open(t.id)
          else if(!e.currentTarget.open && opened===t.id)open('')
        }}><summary>Dates and coverage</summary>
        <p>Effective · {readable(t.effective)}</p>
        {Object.entries(providerDates).map(([k,label])=><p key={k}>{label} · {readable(t[k as keyof typeof providerDates])}</p>)}
        <p>Customer included through · {readable(t.included_through)}</p>
        <p>Auto-renew · {t.auto_renew}</p>
        {canManageServices&&t.expected_cents!=null&&<p>Expected provider cost · ${money(t.expected_cents)}</p>}
        {t.history?.map(h=><div key={h.version}><p>{when(h.created)} · {h.action} {h.evidence}</p>{h.renewal&&<RenewalExpense domain={site.domain} csrf={csrf} site={site.id} renewal={h.renewal}/>}</div>)}
      </details>
      {canManageServices&&!disabled&&['Draft','Active'].includes(t.state)&&<Button onClick={()=>edit({term:t})}>
        {t.state==='Draft'?'Review existing coverage':'Edit service'}</Button>}
      {canManageServices&&!disabled&&!t.included_through&&['Draft','Active'].includes(t.state)&&
        <Button onClick={()=>edit({term:t,ending:true})}>End site coverage</Button>}
    </article>)}
    <div className="projectLine">
      {page>1&&<Button onClick={()=>go(page-1)}>Previous services</Button>}
      {query.data.more&&<Button onClick={()=>go(page+1)}>More services</Button>}
    </div>
  </section>
}

function ServiceForm({csrf,site,term:t,decision,canManageServices,close,ending,setup,timing}:Omit<Props,'disabled'>&Edit&{canManageServices:boolean;close:()=>void;timing:List}) {
  const cache = useQueryClient()
  const task = useTask()
  const [intent] = useState(()=>crypto.randomUUID())
  const [sites,setSites] = useState<Link[]>(t?.sites||[{id:site.id,name:site.siteName}])
  const [outcome,setOutcome] = useState('')
  const [preview,show] = useState<Record<string,string>>()
  const search = useMemo(()=>(q:string,page:number)=>request<{items:Site[];count:number}>(csrf,{action:'websites',q,page}),[csrf])
  const dates = Object.entries(providerDates).map(([key,label])=><label key={key}>{label}
    <input name={key} type="date" defaultValue={decision&&outcome==='Renewed'?'':t?.[key as keyof typeof providerDates]||(!t&&setup&&key==='renewal'?site.metadata[setup==='Domain'?'domainRenewal':'hostingRenewal']:'')}/></label>)
  const next = ['Renewed','Corrected'].includes(outcome)
  const evidence = next||['Transferred','Discontinued'].includes(outcome)
  return <form data-website-draft className="panel projectForm" onChange={()=>show(undefined)} onSubmit={e=>{
    e.preventDefault()
    const data = Object.fromEntries(new FormData(e.currentTarget)) as Record<string,string>
    if(!preview||JSON.stringify(data)!==JSON.stringify(preview)){show(data);return}
    task.run(async()=>{
      await request<List>(csrf,{...data,site:site.id,service:t?.id,version:t?.version,intent,
        sites:sites.map(s=>({id:s.id,included_through:data['through'+s.id]||''})),
        action:ending?'endCoverage':decision?'reviewRenewal':'saveTerm',decision:decision?.id})
      for(const k of ['websiteTerms','projects','overview','notifications','alerts','notificationSummary','finance']) cache.invalidateQueries({queryKey:[k]})
      close()
    })
  }}>
    <h2>{ending?'End site coverage':decision?'Review renewal':t?'Review service':'Add service'}</h2>
    {ending?<><p>{(t?.sites.length||0)>1?'Only this site will leave the shared service.':'This ends the service for its last covered website.'}</p>
      <label>Outcome<Select required name="outcome" value={outcome} onChange={e=>setOutcome(e.target.value)}>
        <option value="">Choose outcome</option><option>Transferred</option><option>Discontinued</option>
      </Select></label>
      <label>Disposition evidence<textarea name="evidence" maxLength={1000} required/></label>
    </>:decision?<><p>{t?.provider} · {decision.purpose} · {readable(decision.due)}</p>
      <label>Outcome<Select required name="outcome" value={outcome} onChange={e=>setOutcome(e.target.value)}>
        <option value="">Choose outcome</option>
        {['Waiting for customer','On hold','Resume','Remind me later',...(canManageServices?['Renewed','Corrected','Transferred','Discontinued']:[])].map(x=><option key={x} value={x}>{x==='Renewed'?'Confirm renewal':x==='Corrected'?'Correct dates':x}</option>)}
      </Select></label>
      {outcome==='Remind me later'&&<label>Follow-up date<input required type="date" name="follow_up" min={new Date(Date.parse(timing.today)+86400000).toISOString().slice(0,10)}/></label>}
      {next&&(decision.purpose==='Coverage'?<label>Updated customer coverage through<input type="date" name="included_through" required/></label>:
        <div className="projectFields" key={outcome}>{dates}</div>)}
      {evidence&&<label>Evidence and actual outcome<textarea name="evidence" maxLength={1000} required/></label>}
    </>:<>
      <div className="projectFields">
        <label>Service<Select name="category" defaultValue={t?.category||setup}>{['Domain','Hosting','SSL','Maintenance','Other'].map(x=><option key={x}>{x}</option>)}</Select></label>
        <label>Provider<input name="provider" maxLength={180} defaultValue={t?.provider??(setup==='Hosting'?site.metadata.hosting:setup==='Domain'?site.metadata.registrar:'')}/></label>
        <label>Covered resource<input name="resource" required defaultValue={t?.resource||site.domain}/></label>
      </div>
      <h3>Service dates</h3>
      <div className="projectFields">
        <label>Effective date<input name="effective" type="date" defaultValue={t?.effective||''}/></label>
        {dates}
      </div>
      <h3>Responsibilities</h3>
      <div className="projectFields">
        {(['payer','renewer','decider','auto_renew'] as const).map((key,i)=><label key={key}>{['Who pays','Who renews','Who decides','Auto-renew'][i]}
          <Select name={key} defaultValue={t?.[key]}>{(i===3?['Unknown','Yes','No','Not applicable']:roles).map(x=><option key={x}>{x}</option>)}</Select></label>)}
      </div>
      <h3>Billing and agreement</h3>
      <div className="projectFields">
        <label>Expected cost in USD<input name="cost" inputMode="decimal" defaultValue={t?.expected_cents!=null?money(t.expected_cents):''}/></label>
        <label>Billing interval<input name="interval" defaultValue={t?.interval}/></label>
        <label>Agreement reference<input name="agreement" defaultValue={t?.agreement}/></label>
      </div>
      <label>Private notes<textarea name="notes" defaultValue={t?.notes}/></label>
      {t?.state==='Active'&&<label>Evidence for corrected dates<textarea name="evidence" maxLength={1000}/></label>}
      <h3>Customer coverage</h3>
      {sites.map(s=><label key={s.id}>{s.name} · Included through<input type="date" name={'through'+s.id} defaultValue={s.included_through||''}/></label>)}
      <RelationshipPicker compact label="Add covered website" hint="Search by name or domain" search={search} selected={null}
        render={s=>s.siteName+' · '+s.domain} onSelect={s=>{if(s&&!sites.some(x=>x.id===s.id)){show(undefined);setSites([...sites,{id:s.id,name:s.siteName}])}}}/>
    </>}
    <label>Reason<AuditReason substantive={outcome==='Remind me later'} maxLength={500}/></label>
    {preview&&<section role="status">
      <h3>{outcome||'Confirm coverage'}</h3>
      {decision&&<p>Current deadline · {readable(decision.due)}</p>}
      {preview.follow_up&&decision&&<>
        <p>Follow-up · {readable(preview.follow_up)}. Contract dates stay unchanged.</p>
        {decision.state==='On hold'&&<p>While on hold, due follow-ups stay visible. Delivery waits for Resume.</p>}
        {(decision.due<=timing.today||preview.follow_up>=decision.due)&&<strong role="alert">The deadline is due or falls before this follow-up. Escalations continue.</strong>}
      </>}
      {decision&&t&&<p>Paid by {t.payer} · Renewed by {t.renewer} · Expiry {readable(t.expires)} · Promised through {readable(t.included_through)}{t.gap?' · '+t.gap+' days uncovered':''}</p>}
      {decision?.purpose==='Provider'&&sites.map(s=><p key={s.id}>{s.name} · Included through {readable(s.included_through||'')}</p>)}
      {('renewal' in preview)&&<ReminderPlan label="First provider decision" timing={timing}
        day={[preview.renewal,preview.expires,preview.cancellation].filter(Boolean).sort()[0]}/>}
      {('included_through' in preview)&&<ReminderPlan label="Customer included through" day={preview.included_through} timing={timing}/>}
      {sites.map(s=>'through'+s.id in preview&&<ReminderPlan key={s.id} label={s.name+' included through'}
        day={preview['through'+s.id]} timing={timing}/>)}
      {('expires' in preview)&&sites.map(s=>{
        const promised=preview['through'+s.id]??s.included_through
        if(!promised||!preview.expires||promised<=preview.expires)return null
        const days=(Date.parse(promised)-Date.parse(preview.expires))/86400000
        return <p key={s.id} role="alert">{s.name} · {days} days uncovered after {readable(preview.expires)}</p>
      })}
      {decision?.purpose==='Provider'&&<p>Customer promises stay unchanged.</p>}
      {decision?.purpose==='Coverage'&&<p>Provider dates stay unchanged.</p>}
      <p>No provider changes or payments will be made.</p>
    </section>}
    {task.error&&<p role="alert">{task.error}</p>}
    <div className="projectLine"><Button type="button" disabled={task.busy} onClick={()=>{if(confirm('Discard changes?'))close()}}>Cancel</Button>
      <Button variant="primary" pending={task.busy}>{preview?'Confirm and save':'Preview changes'}</Button></div>
  </form>
}

function ReminderPlan({label,day,timing}:{label:string;day:string;timing:List}) {
  if(!day)return <p>{label} · Unknown. No scheduled reminder.</p>
  const dates = timing.bands.map(b=>{
    const date = new Date(day+'T12:00:00Z')
    date.setUTCDate(date.getUTCDate()-b)
    return date.toISOString().slice(0,10)
  })
  const upcoming = dates.filter(d=>d>timing.today)
  return <div><p>{label} · {readable(day)}</p>
    <small>Reminder dates · {[...(upcoming.length<dates.length?['Current checkpoint']:[]),
      ...upcoming.map(readable)].join(', ')}</small></div>
}
