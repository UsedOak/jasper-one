import {useQuery} from '@tanstack/react-query'
import {Link,useSearchParams} from 'react-router-dom'
import {ArrowUpRight,CalendarClock,Layers,Mail,Phone,MapPin} from 'lucide-react'
import {Button} from './Button'
import {useAdministrator,useBusinessDate} from './business'
import {Cover} from './Identity'
import {Shield,useCoverageRefresh,type Contract,type Coverage} from './Maintenance'
import {labels} from './Responsibilities'
import type {Workspace} from './Customers'

type Profile={maintenance:Coverage,age:number,year:number,orders:number,active:number,completed:number,assets:number,referrals:number,mail?:string,
 projects:{id:string,photo:string,workflow?:{done:number,total:number},name:string,state:string,next?:string,done:number,total:number}[]}
type Task={id:string,kind:string,title:string,state:string,party:string,url:string,due?:string,priority:string,reason:string,held:boolean,timing:string}
type Work={agreements:string,count:number,items:Task[]}
type Money={invoiced:number|null,applied:number|null,outstanding:number|null,pastDue:number|null}
type Finance=Money&{floor?:string,oldest?:string,count:number,excluded:number,reason:string,allocated:number,labor:{running:number,seconds:number},miles:number,
 disputed:number,quoteCount:number,quotePending:number|null,quoteTotals:{state:string,count:number,total:number}[],
 quotes:{state:string,cents:number,title:string,url:string,checked:string}[],
 costCount:number,costReview:boolean,costs:{expense_id:string,expense__reference:string,expense__paid:string,expense__category:string,project__name:string,site__domain:string,amount:number}[],
 trend:{month:string,cents:number}[],
 invoices:{applications:number[],title:string,url:string,state:string,checked:string,total:number,applied:number,open:number}[],
 pipeline:{stage:string,count:number,known:number,total:string|null}[]}

function usePanel<T>(c:Workspace,panel:string,query=''){
  return useQuery<T>({queryKey:['customerIntel',c.id,c.version,panel,query],gcTime:0,retry:false,
    queryFn:async({signal})=>{
      const response=await fetch('/api/customers/'+c.id+'/intelligence?panel='+panel+query,
        {signal:AbortSignal.any([signal,AbortSignal.timeout(15000)]),cache:'no-store'})
      if(!response.ok)throw new Error(response.status===403?'Access denied':'Unavailable')
      return response.json()
    }})
}
function Pending({result,name}:{result:{error:Error|null,refetch:()=>unknown},name:string}){
  return result.error?<div role="alert">{name} · {result.error.message} <Button onClick={()=>result.refetch()}>Retry</Button></div>
    :<small role="status">Loading {name}…</small>
}
function Pager({page,count}:{page:number,count:number}){
  const [q,set]=useSearchParams()
  const go=(n:number)=>{q.set('page',String(n));set(q)}
  return page>1||count>20?<div className="pager"><Button disabled={page<=1} onClick={()=>go(page-1)}>Previous</Button>
    {page} / {Math.ceil(count/20)}<Button disabled={page*20>=count} onClick={()=>go(page+1)}>Next</Button></div>:null
}
const day=(s:string)=>s.slice(5,7)+'/'+s.slice(8,10)+'/'+s.slice(0,4)
export function IdentityFacts({c,dial}:{c:Workspace,dial:string}){
  useCoverageRefresh()
  const result=usePanel<Profile>(c,'summary')
  const data=result.data
  const places=c.locations.filter(l=>!l.archived&&l.address)
  const primary=c.contacts.filter(x=>!x.archived&&x.responsibilities?.includes('primary'))
  const when=useBusinessDate()
  if(!data||result.error)return <div className="ciFacts"><Pending name="Maintenance and relationship" result={result}/></div>
  return <div className="ciFacts">
    <Link to="?tab=websites"><Shield summary={data.maintenance}/></Link>
    <small>Customer record created {when(c.created).split(',')[0]} · {data.age} {data.age===1?'day':'days'}
      {primary.length>0&&<> · <Link to={'?tab=contacts'+(primary.length===1?'#'+primary[0].id:'')}>{primary.length===1?primary[0].person?.name:'Choose primary contact'}</Link></>}
      {c.preferences&&<> · {c.preferences}</>}{data.mail&&<> · <Link to="?tab=correspondence">Latest linked mail · {when(data.mail)}</Link></>}</small>
    {!['Archived','Do Not Engage'].includes(c.status)&&<div className="ciQuick">
      {dial&&<a href={'tel:'+dial}><Phone/>Call</a>}
      {c.email&&<a href={'mailto:'+c.email}><Mail/>Email</a>}
      {places.length===1?<a target="_blank" rel="noreferrer" href={'https://maps.apple.com/?q='+encodeURIComponent(
        [places[0].address,places[0].city,places[0].region,places[0].postal,places[0].country].filter(Boolean).join(', '))}><MapPin/>Directions</a>:
        places.length>1&&<Link to="?tab=locations"><MapPin/>Choose location</Link>}
    </div>}
  </div>
}
function Row({item:r}:{item:Task}){
  return <Link className="ciLine" to={r.url}>
    <span><small>{[r.kind,r.priority!=='Standard'&&r.priority,r.held&&'Held',r.timing,r.due&&day(r.due)].filter(Boolean).join(' · ')}</small>
    <strong>{r.title}</strong><small>{[r.party,r.state,r.reason].filter(Boolean).join(' · ')}</small></span><ArrowUpRight aria-hidden/></Link>
}
export function Commitments({c}:{c:Workspace}){
  const [q,set]=useSearchParams()
  const page=Number(q.get('page')||1),party=q.get('party')||''
  const result=usePanel<Work>(c,'commitments','&page='+page+'&party='+encodeURIComponent(party))
  const groups={'':'All',Jasper:'We owe them',Customer:'Waiting on customer',Other:'Other or uncertain'}
  return <section className="panel ciStack"><h2>Commitments</h2>
    <div className="ciChips">{Object.entries(groups).map(([k,title])=><Button key={k} aria-pressed={party===k}
      onClick={()=>set({tab:'commitments',party:k})}>{title}</Button>)}</div>
    {!result.data||result.error?<Pending result={result} name="Commitments"/>:<>
      {result.data.agreements!=='Current'&&<small>Signature evidence · {result.data.agreements}</small>}
      {result.data.items.map(r=><Row key={r.kind+r.id} item={r}/>)}
      {!result.data.items.length&&<p>No matching recorded commitments.</p>}
      <small>Linked work only. Check correspondence directly for requests.</small>
      <Pager page={page} count={result.data.count}/></>}
  </section>
}
const usd=(cents:number|null)=>cents===null?'Unavailable':(cents<0?'−':'')+'$'+Math.floor(Math.abs(cents)/100).toLocaleString('en-US')+'.'+String(Math.abs(cents)%100).padStart(2,'0')
function Balances({c,compact=false}:{c:Workspace,compact?:boolean}){
  const [q]=useSearchParams(),when=useBusinessDate()
  const page=compact?1:Number(q.get('page')||1)
  const section=compact?'invoices':q.get('section')||'invoices'
  const result=usePanel<Finance>(c,'financial','&page='+page+'&section='+encodeURIComponent(section))
  const d=result.data
  if(!d||result.error)return <Pending name="Financials" result={result}/>
  const facts=<><small>{d.excluded?'Partial · '+d.excluded+' excluded · ':''}{d.floor?'Invoice evidence since '+when(d.floor).split(',')[0]:'No eligible invoice history'}</small>
    {d.invoiced!==null&&<div className="ciAmounts">{Object.entries({Invoiced:d.invoiced,Applied:d.applied,Outstanding:d.outstanding,...(!compact?{'Past due':d.pastDue}:{})}).map(([label,n])=>
      <span key={label}><small>{label}</small><strong>{usd(n)}</strong></span>)}</div>}
    {d.invoiced===null&&<strong>Financials · Unavailable</strong>}</>
  if(compact)return <Link className="ciBalance" to="?tab=financial">{facts}</Link>
  return <div className="ciStack"><section className="panel ciStack"><h2>Financials · USD</h2>{facts}
    {d.reason&&<p>{d.reason}</p>}{d.oldest&&<small>Oldest contributing verification · {when(d.oldest)}</small>}
    <p>Outstanding is invoiced less verified applications. Due dates and credit adjustments are unavailable.</p>
    {!!d.disputed&&<p role="alert">{d.disputed} inconsistent invoice records excluded.</p>}
    <div className="ciChips">{[['invoices','Invoices',d.count],['quotes','Quotes',d.quoteCount],['costs','Posted shares',d.costCount]].map(([k,label,count])=>
      <Link key={k} aria-current={section===k?'page':undefined} to={'?tab=financial&section='+k}>{label} · {count}</Link>)}</div>
    {d.costs.map((s,i)=><Link className="ciLine" key={i} to={'/reports?expense='+s.expense_id}><span>
      <strong>{s.expense__reference} · {usd(s.amount)}</strong>{s.project__name||s.site__domain}
      <small>{s.expense__category} · {day(s.expense__paid)}</small></span><ArrowUpRight/></Link>)}
    {d.quotes.map((s,i)=><Link className="ciLine" key={i} to={s.url}><span><strong>{s.title} · {usd(s.cents)}</strong>
      <small>{s.state} · Verified {when(s.checked)}</small></span><ArrowUpRight/></Link>)}
    {d.invoices.map((i,k)=><Link key={k} className="ciLine" to={i.url}><span><strong>{i.title} · {i.state}</strong>
      {usd(i.total)} invoiced · {usd(i.applied)} applied · {usd(i.open)} open<small>Verified {when(i.checked)}</small>
      {i.applications.length>0&&<small>Applications · {i.applications.map(usd).join(' + ')}</small>}</span><ArrowUpRight/></Link>)}
    <Pager page={page} count={section==='quotes'?d.quoteCount:section==='costs'?d.costCount:d.count}/>
    <details><summary>Collections, trends and payment speed · Unavailable</summary>
      <p>Inkvoice applications don’t establish cash receipts. Invoice dates, settlement dates, refunds, chargebacks, fees and taxes are missing. Period comparisons, payment timing and contribution need this evidence.</p></details>
  </section>
  <section className="panel ciStack"><h2>Recorded work and costs</h2>
    <div className="ciAmounts"><span><small>Posted allocations</small><strong>{usd(d.allocated)}</strong></span>
      <span><small>Logged time</small><strong>{Math.floor(d.labor.seconds/3600)}h {Math.floor(d.labor.seconds%3600/60)}m {d.labor.seconds%60}s</strong>{!!d.labor.running&&'Timer running'}</span>
      <span><small>Recorded miles</small><strong>{(d.miles/100).toFixed(2)}</strong></span></div>
    <small>All recorded dates · Project and website shares less credits. Unallocated costs and projections excluded.</small>
    {d.costReview&&<p>Partial · Conflicting allocations excluded pending ownership review.</p>}
    {!!d.trend.length&&<details><summary>Allocated costs · Last {d.trend.length} months with entries</summary>
      <table className="ciTrend"><thead><tr><th>Paid month</th><th>Net cost</th></tr></thead>
        <tbody>{d.trend.map(t=><tr key={t.month}><td>{t.month.slice(0,7)}</td>
          <td><Link to="?tab=financial&section=costs">{usd(t.cents)}</Link>
          <meter aria-label={'Magnitude '+t.month} value={Math.abs(t.cents)} max={Math.max(1,...d.trend.map(r=>Math.abs(r.cents)))}/></td></tr>)}</tbody></table>
    </details>}
    <Link to="?tab=projects">Review projects</Link></section>
  <section className="panel ciStack"><h2>Quotes and open opportunities</h2>
    {d.quotePending===null?<p>Verified quotes unavailable.</p>:<>{d.quoteTotals.map(t=>
      <Link key={t.state} to="?tab=financial&section=quotes">{t.state==='sent'?'Pending':'Accepted'} quotes · {t.count} · {usd(t.total)}</Link>)}
      {!d.quoteCount&&<p>No eligible open or accepted quotes.</p>}{!!d.quotePending&&<p>{d.quotePending} unverified quotes excluded.</p>}</>}
    <small>Estimates by stage · Kept separate from invoices and applications</small>
    {d.pipeline.map(row=><Link key={row.stage} to="?tab=opportunities">{row.stage} · {row.count} · {row.known?'$'+row.total:'Unknown'} {row.known<row.count&&' · Incomplete'}</Link>)}
    {!d.pipeline.length&&<p>No open opportunities recorded.</p>}<Link to="?tab=agreements">Review agreements</Link>
  </section></div>
}
export function Financials({c}:{c:Workspace}){
  const admin=useAdministrator()
  return admin?<Balances c={c}/>:<p role="alert">Access denied</p>
}
export function Glance({c}:{c:Workspace}){
  const admin=useAdministrator()
  const result=usePanel<Work>(c,'commitments')
  const items=result.data?.items.filter(x=>!x.held)
  return <section className="panel ciGlance"><div>
    {!items||result.error?<Pending result={result} name="Priorities"/>:
      items.length?<Row item={items[0]}/>:<Link className="ciLine" to="?tab=commitments"><CalendarClock/>Review commitments · {result.data?.count}</Link>}
    </div>{admin&&<Balances c={c} compact/>}</section>
}
type Environment={
  websites:{id:string,domain:string,name:string,photo:string,platform:string,hosting?:string,maintenance:Contract,https?:{checked:string,category:string,status:number|null}}[],
  equipment:{id:string,name:string,model:string,photo:string,location:string,coverage:string[]}[]
}
function EnvironmentPreview({c}:{c:Workspace}){
  const result=usePanel<Environment>(c,'environment'),when=useBusinessDate()
  const d=result.data
  if(!d||result.error)return <Pending result={result} name="Environment"/>
  return <div className="ciPreviews">{d.websites.map(s=><Link key={s.id} to={'/websites/'+s.id}>
    <div className="projectArt siteWindow">{s.photo?<img src={s.photo} alt="" loading="lazy"/>:<Cover seed={s.id} scene="sea"/>}</div>
    <strong>{s.domain}</strong><small>{s.platform} · Hosting {s.hosting||'unknown'}</small>
    <Shield fact={s.maintenance}/><small>HTTPS · {s.https?[s.https.category,s.https.status,when(s.https.checked)].filter(Boolean).join(' · '):'No current observation'}</small>
  </Link>)}
    {d.equipment.map(a=><Link key={a.id} to={'/equipment/'+a.id}>
      <div className="projectArt">{a.photo?<img src={a.photo} loading="lazy" alt=""/>:<Cover seed={a.id} scene="city"/>}</div>
      <strong>{a.name}</strong><small>{a.model} · {a.location}</small>
      <small>{a.coverage.join(' · ')||'No coverage recorded'}</small></Link>)}</div>
}
export function WorkSummary({c}:{c:Workspace}){
  const result=usePanel<Profile>(c,'summary'),work=usePanel<Work>(c,'commitments'),when=useBusinessDate()
  const d=result.data
  if(!d||result.error)return <Pending name="Active work" result={result}/>
  return <>
    <section className="panel ciStack"><h2><Layers/> In progress</h2>
      {d.projects.map(p=><Link key={p.id} className="ciLine ciProject" to={'/projects/'+p.id}>
        <span className="projectArt">{p.photo?<img alt="" src={p.photo}/>:<Cover seed={p.id}/>}</span><span><strong>{p.name}</strong>
        <small>{p.state}{p.next&&' · Next milestone · '+p.next}</small>
        {p.workflow&&<small>Workflow · {p.workflow.done} of {p.workflow.total} completed</small>}</span>
        {p.total>0&&<span className="ciRing" style={{background:'conic-gradient(var(--accent) '+100*p.done/p.total+'%,var(--edge) 0)'}}><span aria-label="Checklist">{p.done}/{p.total}</span></span>}</Link>)}
      <div className="ciChips"><Link to="?tab=projects">{d.active} active · {d.completed} completed projects</Link>
        <Link to="?tab=service">{d.orders} open service records</Link></div>
      {work.data&&!work.error&&<><Link to="?tab=commitments">All commitments · {work.data.count}</Link>
        {work.data.items.filter(r=>r!==work.data?.items.find(x=>!x.held)).slice(0,2).map(r=><Row item={r} key={r.kind+r.id}/>)}</>}
    </section>
    <section className="panel ciStack"><h2>Environment</h2>{(d.assets>0||d.maintenance.total>0)&&<EnvironmentPreview c={c}/>}<div className="ciChips">
      <Link to="?tab=websites">{d.maintenance.total} managed websites</Link><Link to="?tab=equipment">{d.assets} equipment items</Link>
      <Link to="?tab=locations">{c.locations.filter(l=>!l.archived).length} locations</Link></div>
      <Link to="?tab=activity&view=work">Browse work history</Link>
      <Link to="?tab=service">{d.year} service records opened in the last 365 days</Link>
      <Link to="?tab=correspondence">{d.mail?'Latest Gmail record · '+when(d.mail):'Review correspondence'}</Link>
      {!!d.referrals&&<small>Recorded referrals · {d.referrals}</small>}
    </section>
  </>
}
export function People({c}:{c:Workspace}){
  const names=labels(c.responsibilityGroups)
  const roles=[...new Set(['primary','agreements','billing','media','it',...Object.keys(names)])].map(key=>({
    key,people:c.contacts.filter(p=>!p.archived&&p.responsibilities?.includes(key))
  })).filter(r=>r.people.length)
  return <section className="panel ciStack"><h2>Who handles what</h2>
    {roles.slice(0,3).map(({key,people})=><div key={key}><small>{names[key]}</small>
      {people.length>1&&<Link to={'?tab=contacts&duty='+key}>Choose from {people.length} contacts</Link>}
      {people.slice(0,2).map(p=><div key={p.id} className="ciPerson"><Link to={'?tab=contacts#'+p.id}>{p.person?.name}{p.provider&&' · '+p.provider}{key==='other'&&' · '+p.other}</Link>
        {!['Do Not Engage','Archived'].includes(c.status)&&<>
        {p.person?.phone&&/^[+() .0-9-]+$/.test(p.person.phone)&&<a href={'tel:'+p.person.phone.replace(/[^+0-9]/g,'')} aria-label={'Call '+p.person.name}><Phone/></a>}
        {p.person?.email&&<a href={'mailto:'+p.person.email} aria-label={'Email '+p.person.name}><Mail/></a>}</>}</div>)}</div>)}
    <Link to="?tab=contacts">{roles.length?'View all contacts · '+c.contacts.filter(x=>!x.archived).length:'Assign responsibilities'}</Link></section>
}

type Archive={count:number,items:{identity:string,category:string,label:string,outcome:string,recorded:string,url:string,archived:boolean}[]}
export function WorkHistory({c}:{c:Workspace}){
  const [q,set]=useSearchParams(),when=useBusinessDate()
  const page=Number(q.get('page')||1),place=q.get('place')||'',kind=q.get('kind')||''
  const result=usePanel<Archive>(c,'work','&'+new URLSearchParams({page:String(page),kind,place}))
  const data=result.data
  return <section className="panel ciStack"><h2>Work history</h2>
    <div className="ciFilters">
      <select aria-label="Work category" value={kind} onChange={e=>set({tab:'activity',view:'work',place,kind:e.target.value})}>
        <option value="">All work</option>
        {['Project','Service','Equipment','Installation','Fulfilled',...(!place?['Maintenance']:[])].map(k=><option key={k}>{k}</option>)}
      </select>
      <select aria-label="Work location" value={place} onChange={e=>set({tab:'activity',view:'work',place:e.target.value,kind:kind==='Maintenance'?'':kind})}>
        <option value="">All locations</option>
        {c.locations.map(p=><option key={p.id} value={p.id}>{p.name}{p.archived?' · Archived':''}</option>)}
      </select>
    </div>
    {!data||result.error?<Pending result={result} name="Work history"/>:<>
      <small>{data.count} records · Current state by record date. Fulfilled actions use completion time.</small>
      {data.items.map(r=><Link className="ciLine" key={r.category+r.identity} to={r.url}>
        <span><small>{r.category} · {when(r.recorded)}</small><strong>{r.label}</strong>{r.outcome}{r.archived?' · Archived':''}</span>
        <ArrowUpRight/></Link>)}
      <Pager page={page} count={data.count}/></>}
  </section>
}
