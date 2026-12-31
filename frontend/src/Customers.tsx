import {useAdministrator} from './business'
import {WorkHistory,IdentityFacts,Glance,WorkSummary,People,Financials,Commitments} from './CustomerIntelligence'
import {Responsibilities,labels as dutyLabels,type Catalog,type Duties,type Place} from './Responsibilities'
import './intelligence.css'
import {Tile} from './Identity'
import {AuditReason} from './AuditReason'
import {Readiness} from './Readiness'
import {CustomerSync} from './CustomerSync'
import {ProviderLinks,Agreements} from './ProviderLinks'
import {useMemo} from 'react'
import {Copy as ContactCopyIcon,Check as ContactCheckIcon} from 'lucide-react'
import {useRemembered} from './Navigation'
import {RelationshipPicker,customerLabel,customerSearch,type CustomerOption} from './Selection'
import {RecordHeader,RecordTabs} from './Overview'
import {RecordExtras} from './RecordExtras'
import {useEffect, useLayoutEffect, useRef, useState, type FormEvent} from 'react'
import {useQuery, useQueryClient} from '@tanstack/react-query'
import {Link, useLocation, useNavigate, useParams, useSearchParams} from 'react-router-dom'
import {Archive, ArrowLeft, ArrowRight, Building2, CalendarDays, ChevronRight, History,
  Mail, MapPin, Pencil, Phone, Plus, RotateCcw, Search, Target, UserRound, Users, X} from 'lucide-react'
import {Button} from './Button'
import './customers.css'
import {normalizeWebsite} from './website'

import {Suggest} from './Suggest'
type Options={acquisitions:string[],statuses:string[],kinds:string[],stages:string[]}
import {CustomerOrders} from './Service'
import {Equipment} from './Equipment'
import {Files} from './files/Files'
type Card={photo?:string,id:string,name:string,number:string,status:string,kind:string,email:string,phone:string,industry:string}
type Person={id:string,name:string,email:string,phone:string}
type Child=Duties & {fileCount?:number,id:string,name:string,archived:boolean,person?:Person,shared?:boolean,role?:string,
  hours?:string,service_site?:boolean,arrival?:string,parking?:string,access?:string,billing?:boolean,notes:string,address?:string,city?:string,region?:string,postal?:string,country?:string,
  stage?:string,value?:string,next_step?:string,follow_up?:string}
type Group='contacts'|'locations'|'opportunities'
import {ProjectList,SiteGallery} from './Projects'
import {Inbox} from './Inbox'
type Tab='commitments'|'financial'|'agreements'|'correspondence'|'projects'|'service'|'summary'|Group|'activity'|'files'|'equipment'|'websites'
type Event={correspondence?:boolean,id:string,origin:string,version:number,actor:string,created:string,action:string,reason:string,subject:string,
  changes:Record<string,true|[string|null,string]>}
type Comparison={name?:string,keep:unknown,retire:unknown}
type Plan={reviewContracts?:string[],keep:Card,retire:Card,restricted:boolean,automatic:Record<string,string>,
  conflicts:Record<string,Comparison>,move:Record<string,string[]>,overlap:Record<string,Comparison>}
type Merged={source:string,target:string,created:string,reason:string,actor:string,snapshot:Plan & {choices:Record<string,string>}}
export type Workspace=Card & Options & {responsibilityGroups:Catalog} & Record<Group,Child[]> & {version:number,notes:string,legal_name:string,
  hours:string,appointments:string,preferences:string,website:string,source:string,acquisition:string,referredBy?:CustomerOption,tags:string,activity:Event[],merges:Merged[],created:string}
type Deal=Pick<Child,'name'|'id'|'value'|'next_step'|'follow_up'> & {customer:string,client:string,number:string,stage:string,status:string}
type Directory=Options & {sourceCounts:Record<string,number>,industries:{label:string,count:number}[],industryTotal:number,unclassified:number,relationships:Record<string,number>,phases:Record<string,number>,items:Card[],count:number,page:number,pipeline?:Deal[]}
type Editor={group:'profile'|Group,row?:Child,archive?:boolean}
type Issue={detail:string,id?:string,duplicate?:string}
const DNE='Do Not Engage'
const labels={profile:'customer',contacts:'contact',locations:'location',opportunities:'opportunity'}
const tabs:Tab[]=['summary','contacts','locations','opportunities','projects','service','equipment','websites','files','agreements','correspondence','commitments','financial','activity']
const titles={financial:'Financials',commitments:'Commitments',agreements:'Agreements',correspondence:'Correspondence',projects:'Projects',service:'Service',websites:'Websites',summary:'Overview',contacts:'Contacts',locations:'Locations',opportunities:'Opportunities',files:'Files',equipment:'Equipment',activity:'Activity'}
const groups:Group[]=['contacts','locations','opportunities']

function describe(data:unknown):string {
  if (Array.isArray(data)) return data.map(describe).join(' ')
  if (data && typeof data==='object') return Object.entries(data).map(([k,v])=>k.replaceAll('_',' ')+' — '+describe(v)).join(' ')
  return String(data || 'Unable to complete that request.')
}

async function api<T>(url:string, options:RequestInit={}):Promise<T>{
  const result=await fetch('/api/'+url,{...options,cache:'no-store',signal:AbortSignal.timeout(15000)})
  const json=await result.json().catch(()=>null)
  if(result.status===403 && !json?.detail?.startsWith('This customer is restricted')) throw {detail:'Access denied or session expired. Reload and sign in again.'}
  if(!result.ok || !json) throw json?.detail ? json : {detail:describe(json)}
  return json
}
function message(error:unknown){
  return (error as Issue)?.detail || 'Connection interrupted. Check the workspace before retrying.'
}
function Failure({error}:{error:unknown}){
  return <div role="alert">{message(error)} <Button onClick={()=>location.reload()}>Reload</Button></div>
}
function Badge({status}:{status:string}){
  return <span className="badge" data-state={status}>{status}</span>
}
function Avatar({card}:{card:Card}){
  return <span className="avatar">{card.photo?<img alt="" src={card.photo}/>:<b aria-hidden>{card.name.trim().split(/\s+/).slice(0,2).map(s=>Array.from(s)[0]).join('').toUpperCase()}</b>}</span>
}
const businessLocale='en-US'
const currency=new Intl.NumberFormat(businessLocale,{style:'currency',currency:'USD'})
const calendar=new Intl.DateTimeFormat(businessLocale,{timeZone:'UTC'})
const dateOnly=(iso:string)=>calendar.format(new Date(iso+'T00:00:00Z'))

function dialTarget(phone:string){
  const value=phone.trim()
  if(!/^\+?[0-9().\s-]+$/.test(value))return ''
  const digits=value.replace(/[^0-9]/g,'')
  return digits.length>=3&&digits.length<=15?(value.startsWith('+')?'+':'')+digits:''
}
function CopyContact({label,value}:{label:string,value:string}){
  const [state,set]=useState('Copy')
  useEffect(()=>{if(state==='Copied'){
    const timer=setTimeout(()=>set('Copy'),2200)
    return ()=>clearTimeout(timer)
  }},[state])
  return <span className="contactCopy">
    <Button type="button" pending={state==='Copying'} aria-label={'Copy '+label}
      onClick={async()=>{
        set('Copying')
        try{await navigator.clipboard.writeText(value);set('Copied')}
        catch{set('Failed')}
      }}>
      {state==='Copied'?<ContactCheckIcon aria-hidden/>:<ContactCopyIcon aria-hidden/>}{state==='Copied'?'Copied':'Copy'}
    </Button>
    <span aria-live="polite" className={state==='Failed'?'':'sr-only'}>
      {state==='Failed'?'Select the text and copy manually.':state==='Copied'?'Copied':''}
    </span>
  </span>
}

function Reach({item}:{item:{email?:string,phone?:string}}){
  const dial=dialTarget(item.phone||'')
  return <div className="reach">
    {item.email && <a href={'mailto:'+item.email}><Mail/>{item.email}</a>}
    {item.email&&<CopyContact key={item.email} value={item.email} label="email"/>}
    {dial?<a href={'tel:'+dial}><Phone/>{item.phone}</a>:item.phone&&<p>{item.phone}</p>}
    {item.phone&&<CopyContact key={item.phone} value={item.phone} label="phone"/>}
  </div>
}
function Choices({values}:{values:string[]}){
  return <>{values.map(v=><option key={v}>{v}</option>)}</>
}

export function Customers({csrf}:{csrf:string}){
  const {id}=useParams()
  return <div className="crm">
    {id?<RecordView key={id} id={id} csrf={csrf}/>:<DirectoryView csrf={csrf}/>}
  </div>
}
function SourcePicker({options,value,change}:{options:string[],value:string,change:(s:string)=>void}){
 return <label>Acquisition source<select value={value} onChange={e=>change(e.target.value)}><Choices values={options}/></select></label>
}
function IndustryFilter({data,value,choose}:{data:Directory,value:string,choose:(v:string)=>void}){
 const [term,set]=useState('')
 const menu=useRef<HTMLDetailsElement>(null)
 useEffect(()=>{
  function outside(e:PointerEvent){if(menu.current&&!menu.current.contains(e.target as Node))menu.current.open=false}
  document.addEventListener('pointerdown',outside)
  return ()=>document.removeEventListener('pointerdown',outside)
 },[])
 const list=[{label:'All industries',count:data.industryTotal,key:''},{label:'Unrecorded',count:data.unclassified,key:'?'},...data.industries.map(i=>({...i,key:'='+i.label}))]
 const current=list.find(i=>i.key===value)
 function close(){if(menu.current){menu.current.open=false;menu.current.querySelector('summary')?.focus()}set('')}
 const matches=list.filter(i=>i.label.toLowerCase().includes(term.trim().toLowerCase()))
 return <details className="industryMenu" ref={menu} onKeyDown={e=>{if(e.key==='Escape')close()}} onBlur={e=>{if(e.relatedTarget&&!e.currentTarget.contains(e.relatedTarget))e.currentTarget.open=false}}>
 <summary aria-label="Industry filter">{current?.label||value.slice(1)} ({current?.count??0})</summary>
 <div><input type="search" aria-label="Search industries" placeholder="Find industry" value={term} onChange={e=>set(e.target.value)} onKeyDown={e=>{if(e.key==='ArrowDown')menu.current?.querySelector('button')?.focus()}}/>
 {matches.map(i=><button type="button" key={i.key} aria-pressed={i.key===value} onClick={()=>{choose(i.key);close()}}>{i.label} ({i.count})</button>)}
 {!matches.length&&<p>No matching industries</p>}</div></details>
}
function NewDeal({csrf,cancel}:{csrf:string,cancel:()=>void}){
 const search=useMemo(()=>customerSearch(csrf),[csrf])
 const [owner,select]=useState<CustomerOption|null>(null)
 const nav=useNavigate()
 const blocked=owner&&[DNE,'Archived'].includes(owner.status)
 return <section className="panel dealPicker assignment"><h2>New opportunity</h2>
 <RelationshipPicker label="Find customer" hint="Search by name or contact" selected={owner} onSelect={select} render={customerLabel} search={search}/>
 {blocked&&<p role="alert">{owner.status} · Choose an eligible customer.</p>}
 <div className="shortcuts"><Button onClick={cancel}>Cancel</Button><Button variant="primary" disabled={!owner||!!blocked} onClick={()=>owner&&nav('/customers/'+owner.id+'?tab=opportunities&create=1')}>Continue</Button></div></section>
}
function CountOptions({values,counts,title}:{values:string[],counts:Record<string,number>,title:string}){
 return <>{['',...values].map(v=><option value={v} key={v}>{v||title} ({counts[v]??0})</option>)}</>
}
function DirectoryView({csrf}:{csrf:string}){
  const navigate=useNavigate()
  const [paramsFromHistory,setFilters]=useSearchParams()
  const location=useLocation()
  const [privateFilters,remember]=useRemembered<{query:string,facets:Record<string,string>}>('directory',{query:'',facets:{}})
  // Keep keystrokes and rapid filter changes synchronous while navigation commits.
  const [{filters,query},setView]=useState(()=>({
    filters:new URLSearchParams([...(location.pathname==="/opportunities"&&!paramsFromHistory.has("view")?new URLSearchParams("view=pipeline"):new URLSearchParams()),...paramsFromHistory,...Object.entries(location.state?.directory?privateFilters.facets:{})]),query:location.state?.directory?privateFilters.query:''
  }))
  const [switching, setSwitching] = useState(false)
  function replaceView(next:URLSearchParams,search:string){
    const address=new URLSearchParams(next),facets:Record<string,string>={}
    for(const k of ['industry','tag'])if(address.has(k)){facets[k]=address.get(k)!;address.delete(k)}
    const path=address.get('view')==='pipeline'?'/opportunities':'/customers'
    remember({query:search,facets})
    const options={replace:true,state:{directory:true}}
    if(path!==location.pathname&&next.get('view')!==filters.get('view')){
      setSwitching(true)
      navigate(path+'?'+address,options)
    }
    else {
      // The other route mounts its own directory. Don't expose a search box that is about to unmount.
      setView({filters:next,query:search})
      setFilters(address,options)
    }
  }
  useEffect(()=>{if(!location.search&&!location.state&&location.pathname==='/opportunities')setView({filters:new URLSearchParams('view=pipeline'),query:''})},[location.key])
  const [deal,start]=useState(false)
  useEffect(()=>{if(paramsFromHistory.has('deal')){start(true);replaceView(new URLSearchParams('view=pipeline'),'')}},[location.key])
  const [adding,add]=useState(false)
  useEffect(()=>{if(paramsFromHistory.has('new')){add(true);replaceView(new URLSearchParams(),'')}},[location.key])
  const pipeline=filters.get("view")==="pipeline"
  const params=new URLSearchParams(filters)
  const facets={industry:params.get('industry')||'',tag:params.get('tag')||''}
  params.delete('industry');params.delete('tag')
  const listing=useQuery({queryKey:['directory',params.toString(),query,facets],queryFn:()=>query||facets.industry||facets.tag?
    api<Directory>('customers/search?'+params,{method:'POST',headers:{'Content-Type':'application/json','X-CSRFToken':csrf},
      body:JSON.stringify({q:query,...facets})}):api<Directory>('customers?'+params),
    placeholderData:last=>last, retry:false})
  function filter(key:string,value:string,search=query){
    const next=new URLSearchParams(filters)
    if(key!=='page') next.delete('page')
    if(key==='industry'){
      next.delete('unclassified')
      if(value==='?')next.set('unclassified','1')
      value=value.slice(1)
    }
    if(value) next.set(key,value);else next.delete(key)
    replaceView(next,search)
  }
  const filtered=!!query||[...filters.keys()].some(k=>k!=="view"&&k!=="page")
  const data=listing.data
  if(listing.isError)return <Failure error={listing.error}/>
  if(switching||!data)return <p role="status">Loading directory…</p>
  return <>
    <p className="eyebrow">Relationships</p>
    <div className="heading"><h1 className="moduleHead"><Tile of={pipeline?'/opportunities':'/customers'} size={43}/>{pipeline?'Sales pipeline':'Customers'}</h1>
      <div className="shortcuts">{pipeline&&<Button variant="primary" onClick={()=>start(true)}><Plus/>New opportunity</Button>}<Button variant={pipeline?undefined:'primary'} onClick={()=>add(true)}><Plus/>New customer</Button></div></div>
    {deal&&<NewDeal csrf={csrf} cancel={()=>start(false)}/>}
    <div className="tabs">
      <Button aria-pressed={!pipeline} onClick={()=>filter('view','')}><Users/>Directory</Button>
      <Button aria-pressed={pipeline} onClick={()=>filter('view','pipeline')}><Target/>Pipeline</Button>
    </div>
    <div className="filters">
      <label className="search"><Search/><input aria-label={pipeline?'Search customers and opportunities':'Search customers'} type="search" value={query} maxLength={180}
        onChange={e=>{filter('page','',e.target.value)}} placeholder={pipeline?'Customer or opportunity':'Name, contact or ID'}/></label>
      <select aria-label="Relationship filter" value={filters.get('status')||''} onChange={e=>filter('status',e.target.value)}>
        <CountOptions title="All relationships" values={data.statuses} counts={data.relationships}/></select>
      <select aria-label="Opportunity filter" value={filters.get('stage')||''} onChange={e=>filter('stage',e.target.value)}>
        <CountOptions title="All opportunity stages" values={data.stages} counts={data.phases}/></select>
      <select aria-label="Acquisition filter" value={filters.get('acquisition')||''} onChange={e=>filter('acquisition',e.target.value)}>
        <CountOptions title="All sources" values={data.acquisitions} counts={data.sourceCounts}/></select>
      <IndustryFilter data={data} value={filters.has('unclassified')?'?':facets.industry?'='+facets.industry:''} choose={v=>filter('industry',v)}/>
      <Suggest label="Tag filter" maxLength={250} placeholder="Tag" csrf={csrf} field="tags" initial={filters.get('tag')||''} update={v=>filter('tag',v)} all/>
      {['status','stage','acquisition','industry','tag','unclassified'].some(k=>filters.has(k))&&<Button onClick={()=>replaceView(new URLSearchParams(pipeline?'view=pipeline':''),'')}>Reset filters</Button>}
    </div>
    <p className="count" aria-live="polite">{listing.isPlaceholderData?'Searching…':data.count+(pipeline?(data.count===1?' opportunity':' opportunities'):(data.count===1?' customer':' customers'))} · Development data only</p>
    {listing.isPlaceholderData?null:data.count===0?<div className="panel blank"><Users/>
      <h2>{pipeline?(filtered?'No matching opportunities':'No opportunities yet'):filtered?'No matching customers':'Add your first customer'}</h2>
      <p>{pipeline?(filtered?'Adjust your search or clear filters.':'Track potential work and follow-ups for a customer.'):filtered?'Try another name or clear your filters.':'Use fictional records here. Each customer gets a permanent number and a workspace.'}</p>
      {filtered?<Button onClick={()=>replaceView(new URLSearchParams(pipeline?'view=pipeline':''),'')}>Clear filters</Button>:
      pipeline?<Button onClick={()=>start(true)}>Create your first opportunity</Button>:
      <Button onClick={()=>add(true)}><Plus/>Create customer</Button>}
    </div>:data.pipeline?<><div className="dealRail" aria-label="Filter by stage">
      {['',...data.stages].map(stage=><button key={stage} data-result={stage} aria-pressed={(filters.get('stage')||'')===stage}
        ref={node=>{if(node&&stage===filters.get('stage'))node.parentElement!.scrollLeft=node.offsetLeft-16}}
        onClick={()=>filter('stage',stage)}>{stage||'All stages'}</button>)}
    </div><div className="gridCards">{data.pipeline.map(d=>
      <Link className="panel customerCard" key={d.id} to={'/customers/'+d.customer+'?tab=opportunities#'+d.id}>
        <header><Badge status={d.stage}/><Target/></header><h2>{d.name}</h2>
        <p>{d.client}</p><div><Badge status={d.status}/></div>
        {d.value&&<p>Estimate · {currency.format(Number(d.value))}</p>}
        {d.next_step&&<p>{d.next_step}</p>}
        <footer><span>{d.follow_up?'Follow up · '+dateOnly(d.follow_up):'No follow-up date'}</span><ChevronRight/></footer>
      </Link>)}</div></>:<div className="gridCards">{data.items.map(c=><Link className="panel customerCard" key={c.id} to={'/customers/'+c.id}>
      <header><Avatar card={c}/><Badge status={c.status}/></header>
      <h2>{c.name}</h2><p>{c.industry||c.kind}</p>
      <footer><span>{c.number}</span><ChevronRight/></footer>
    </Link>)}</div>}
    {(data.count>24||data.page>1)&&<div className="pager">
      <Button disabled={data.page<=1} onClick={()=>filter('page',String(data.page-1))}>Previous</Button>
      Page {data.page}<Button disabled={data.page*24>=data.count} onClick={()=>filter('page',String(data.page+1))}>Next</Button></div>}
    {adding&&<EditDialog options={data} csrf={csrf} editor={{group:'profile'}} close={()=>add(false)}/>}
  </>
}

function RecordView({id,csrf}:{id:string,csrf:string}){
  const [params,setParams]=useSearchParams()
  const admin=useAdministrator()
  const tab=params.get('tab')==='projects'&&params.has('websites')?'websites':tabs.find(t=>t===params.get('tab'))||'summary'
  const [editor,edit]=useState<Editor>()
  const [merging,setMerging]=useState(false)
  const nav=useNavigate()
  const record=useQuery({queryKey:['customer',id],queryFn:()=>api<Workspace>('customers/'+id),retry:false,
    refetchOnWindowFocus:!editor&&!merging})
  const c=record.data
  useEffect(()=>{
    if(c&&c.id===id&&params.has('create')){
      if(![DNE,'Archived'].includes(c.status))edit({group:'opportunities'})
      setParams({tab:'opportunities'},{replace:true})
    }
    if(c&&c.id!==id)nav('/customers/'+c.id+location.search+location.hash,{replace:true})
  },[c,id,nav,params])
  const changeTab=(key:Tab)=>setParams({tab:key},{replace:key===tab})
  if(record.isError)return <><Link to="/customers">Back to customers</Link><Failure error={record.error}/></>
  if(!c)return <p role="status">Loading customer…</p>
  const next=c.opportunities.filter(o=>!o.archived&&o.follow_up&&!['Lost','Converted'].includes(o.stage||'')).sort((a,b)=>a.follow_up!.localeCompare(b.follow_up!))
  return <>
    <Link className="back" to="/customers"><ArrowLeft/>Customers</Link>
    <RecordHeader style="profile ciIdentity" art={<Avatar card={c}/>} reference={c.number+' · '+c.kind} title={c.name} actions={<>
        <Button onClick={()=>edit({group:'profile'})}><Pencil/>{c.status==='Archived'?'Restore or edit':'Edit customer'}</Button>
        <details className="customerManagement"><summary>Manage customer</summary>
          <Button onClick={()=>setMerging(true)}>Merge duplicate</Button>
        </details>
      </>}><Badge status={c.status}/><IdentityFacts c={c} dial={dialTarget(c.phone||'')}/></RecordHeader>
    {c.status===DNE&&<div className="notice restricted" role="alert"><strong>Do Not Engage</strong>
      No automated outreach, new opportunities or new work authorization. Existing commitments and history remain available.</div>}
    {c.status==='Archived'&&<div className="notice">Relationship marked Archived. Choose Restore or edit and select a new relationship to restore.</div>}
    {c.merges.length>0&&<MergeHistory records={c.merges}/>}
    {merging&&<MergeDialog customer={c} csrf={csrf} close={()=>setMerging(false)}/>}
     {tab==='summary'&&<Glance c={c}/>}
    <RecordTabs items={tabs.filter(t=>t!=='financial'||admin)} primary={['summary','contacts','opportunities']} current={tab} choose={changeTab} titles={titles}/>
    {tab==='summary'?<>
      <div className="summaryGrid ciOverview"><div className="sideStack"><WorkSummary c={c}/>
        <section className="panel"><h2>Recent activity</h2><Timeline c={c} limit={3}/>
          <Button onClick={()=>changeTab('activity')}>All activity <ArrowRight/></Button></section>
      </div><div className="sideStack"><People c={c}/><section className="panel"><h2>Customer details</h2><Button asChild><Link to={'/service?customer='+c.id}>Service records</Link></Button><Reach item={c}/>
        <dl>{Object.entries({'Legal name':c.legal_name,Industry:c.industry,Website:c.website,
          Source:c.acquisition,'Source details':c.source,'Referred by':c.referredBy?.name,Preferences:c.preferences,'Business hours':c.hours,Appointments:c.appointments,Tags:c.tags,'Internal notes':c.notes,
          Created:new Date(c.created).toLocaleDateString(businessLocale)}).filter(([,v])=>v).map(([k,v])=>
          <div key={k}><dt>{k}</dt><dd>{k==='Website'?<a href={v} target="_blank" rel="noreferrer">{v}</a>:v}</dd></div>)}</dl>
      </section>
        <section className="panel"><h2>Follow-ups</h2>
          {next.length?next.slice(0,3).map(item=><button key={item.id} className="follow" onClick={()=>edit({group:'opportunities',row:item})}>
            <CalendarDays/><span>{item.name}<small><time>{dateOnly(item.follow_up!)}</time> · {item.next_step||item.stage}</small></span></button>):<p>No follow-ups scheduled.</p>}{next.length>3&&<Link to="?tab=commitments">All commitments</Link>}
        </section>
        {c.status!==DNE && c.status!=='Archived' && <CustomerSync key={c.id} id={c.id} csrf={csrf} version={c.version} status={c.status}/>}
      </div></div>
      <RecordExtras scope="customer" id={c.id} version={c.version} csrf={csrf} disabled={c.status===DNE||c.status==='Archived'} onSaved={()=>{void record.refetch()}}/>
      </>:tab==='commitments'?<Commitments c={c}/>:tab==='financial'?<Financials c={c}/>:tab==='agreements'?<Agreements key={c.id} customer={c.id}/>:tab==='correspondence'?<Inbox csrf={csrf} customer={c.id}/>:tab==='service'?<CustomerOrders key={c.id} customer={c.id}/>:tab==='projects'?<ProjectList csrf={csrf} customer={c.id}/>:tab==='websites'?<SiteGallery key={c.id} csrf={csrf} customer={c.id}/>:tab==='equipment'?<Equipment key={c.id} csrf={csrf} customer={c}/>:tab==='files'?<Files key={c.id} csrf={csrf} customer={c}/>:tab==='activity'&&params.get('view')==='work'?<WorkHistory c={c}/>:tab==='activity'?<section className="panel"><h2>Activity timeline</h2><Timeline c={c}/></section>:
      <Related catalog={c.responsibilityGroups} places={c.locations} contacts={c.contacts} csrf={csrf} version={c.version} customer={c.id} restricted={c.status===DNE||c.status==='Archived'} key={tab} group={tab} rows={c[tab]} edit={edit} reload={()=>{void record.refetch()}}/>}
    {editor&&<EditDialog options={c} csrf={csrf} customer={c} editor={editor} close={()=>edit(undefined)}/>}
  </>
}

function Related({catalog,places,contacts,csrf,version,customer,group,rows,edit,restricted,reload}:{catalog:Catalog,places:Place[],contacts:Child[],csrf:string,version:number,customer:string,restricted:boolean,group:Group,rows:Child[],edit:(e:Editor)=>void,reload:()=>void}){
  const {hash}=useLocation()
  const [params,setParams]=useSearchParams()
  const archived=hash?!!rows.find(r=>'#'+r.id===hash)?.archived:params.has('archived')
  function show(value:boolean){
    const next=new URLSearchParams(params)
    if(value)next.set('archived','1')
    else next.delete('archived')
    setParams(next)
  }
  useEffect(()=>{document.getElementById(location.hash.slice(1))?.scrollIntoView({block:'nearest'})},[hash,archived])
  const titlesByKey=dutyLabels(catalog||{})
  const filters=['duty','affiliation','location','person']
  function select(key:string,value:string){
    const next=new URLSearchParams(params)
    if(value)next.set(key,value);else next.delete(key)
    setParams(next,{replace:true})
  }
  const active=rows.filter(r=>r.archived===archived&&(group!=='contacts'||(
    (!params.get('duty')||r.responsibilities?.includes(params.get('duty')!))&&
    (!params.get('affiliation')||r.affiliation===params.get('affiliation'))&&
    (!params.get('location')||r.locations?.includes(params.get('location')!))&&
    [r.person?.name,r.provider,r.other,r.role,...(r.responsibilities||[]).map(k=>titlesByKey[k])].join(' ').toLowerCase().includes((params.get('person')||'').toLowerCase())
  )))
  const Icon={contacts:Users,locations:MapPin,opportunities:Target}[group]
  return <>
    <header className="relatedHead"><h2>{titles[group]} · {active.length}</h2>
      <Button aria-pressed={archived} onClick={()=>show(!archived)}>{archived?'Show current':'Show archived'}</Button>
      <Button disabled={restricted&&group==='opportunities'} variant="primary" onClick={()=>edit({group})}><Plus/>Add {labels[group]}</Button>
    </header>
    {group==='contacts'&&<div className="ciFilters">
      <input type="search" placeholder="Name or responsibility" aria-label="Find contact" value={params.get('person')||''} onChange={e=>select('person',e.target.value)}/>
      {[titlesByKey,{internal:'Internal',external:'External provider',unspecified:'Unspecified'},Object.fromEntries(places.map(l=>[l.id,l.name+(l.archived?' · Archived':'')]))].map((options,i)=>
        <select key={i} aria-label={['Filter responsibility','Filter affiliation','Filter location'][i]} value={params.get(filters[i])||''} onChange={e=>select(filters[i],e.target.value)}>
        <option value="">{['All responsibilities','All affiliations','All locations'][i]}</option>
        {Object.entries(options).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select>)}
    </div>}
    {!active.length&&<div className="panel blank"><Icon/><p>No {archived?'archived ':''}{group}.</p></div>}
    <div className="gridCards">{active.map(row=><section className={'panel subcard'+(group==='opportunities'&&!restricted&&!archived&&(active.length===1||hash==='#'+row.id)?' selectedOpportunity':'')} id={row.id} key={row.id}>
      <header><span className="symbol"><Icon/></span>
        {row.stage&&<Badge status={row.stage}/>}{!row.person&&row.billing&&<Badge status="Billing"/>}{row.shared&&<Badge status="Shared"/>}</header>
      <h2>{row.person?.name||row.name}</h2>
      {group==='opportunities'&&!restricted&&!archived&&(active.length===1||hash==='#'+row.id
        ?<Readiness key={row.id} id={row.id}/>
        :<Button asChild><Link to={'?tab=opportunities#'+row.id}>View project readiness</Link></Button>)}
      {row.person&&<><div className="ciChips">{row.responsibilities?.map(k=><Button key={k} onClick={()=>select('duty',k)}>{k==='other'?row.other:titlesByKey[k]}</Button>)}</div>
        {row.role&&<small>Previous role · {row.role}</small>}
        <p>{row.affiliation==='external'?row.provider||'External provider':row.affiliation==='internal'?'Internal':''}</p>
        {places.filter(l=>row.locations?.includes(l.id)).map(l=><Link key={l.id} to={'?tab=locations#'+l.id}>{l.name}{l.archived?' · Archived':''}</Link>)}<Reach item={row.person}/></>}
      {row.address&&<><div className="ciChips">
        {!restricted&&!archived&&<Link to={'?tab=files&upload=1&location='+row.id}>Upload here</Link>}
        <Link to={'?tab=activity&view=work&place='+row.id}>Equipment and service history</Link>
        <Button asChild><Link to={'?tab=files&location='+row.id}>Files · {row.fileCount||0}</Link></Button>
        <Button asChild><a rel="noreferrer" target="_blank" href={'https://maps.apple.com/?q='+encodeURIComponent([row.address,row.city,row.region,row.postal,row.country].filter(Boolean).join(', '))}>Directions</a></Button>
        {contacts.filter(r=>!r.archived&&r.locations?.includes(row.id)).map(r=><Link key={r.id} to={'?tab=contacts#'+r.id}>{r.person?.name}</Link>)}</div></>}
      {row.address&&<dl>{Object.entries({Use:[row.billing&&'Billing',row.service_site&&'Service'].filter(Boolean).join(' · '),
        Hours:row.hours,Arrival:row.arrival,Parking:row.parking,Access:row.access}).filter(([,v])=>v).map(([k,v])=>
        <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>}
      {row.address&&<p>{[row.address,row.city,row.region,row.postal,row.country].filter(Boolean).join(', ')}</p>}
      {group==='opportunities'&&!restricted&&!archived&&['Accepted','Converted'].includes(row.stage||'')&&<Button asChild><Link to={'/projects?new=1&customer='+customer+'&origin='+row.id}>Create project</Link></Button>}
      {row.value&&<p>Estimate · {currency.format(Number(row.value))}</p>}
      {row.next_step&&<p>{row.next_step}</p>}{row.follow_up&&<small><CalendarDays/><time>{dateOnly(row.follow_up)}</time></small>}
      {row.notes&&<p>{row.notes}</p>}
      {group==='opportunities'&&!archived&&<RecordExtras scope="opportunity" id={row.id} version={version} csrf={csrf} disabled={restricted} onSaved={reload}/>}
      {group==='opportunities'&&<ProviderLinks subject="opportunity" csrf={csrf} id={row.id} version={version} restricted={restricted||archived}/>}
      <footer>{!archived&&<Button onClick={()=>edit({group,row})}><Pencil/>Edit</Button>}
        <Button onClick={()=>edit({group,row,archive:true})}>{archived?<RotateCcw/>:<Archive/>}{archived?'Restore':'Archive'}</Button></footer>
    </section>)}</div>
  </>
}

function Timeline({c,limit}:{c:Workspace,limit?:number}){
  return <ol className="timeline">{c.activity.slice(0,limit).map(event=>{
    const subject=groups.flatMap(g=>c[g]).find(r=>r.id===event.subject)
    return <li key={event.id}><Tile of={event.correspondence?'/notifications':subject?.stage?'/opportunities':'/customers'} size={28}/><div><strong>{event.action}</strong>
      {event.correspondence&&<p><Link className="mailActivity" to={'/service?inbox=linked&message='+event.subject}>View correspondence</Link></p>}
      {subject&&<p>{subject.person?.name||subject.name}</p>}
      {Object.entries(event.changes).map(([k,v])=>Array.isArray(v)&&v[0]!==null&&k!=='archived'?
        <p key={k}>{k==='status'?'Relationship':k==='stage'?'Stage':k==='kind'?'Type':'Billing'} · {String(v[0])} → {String(v[1])}</p>:null)}
      {!limit&&<p>{Object.keys(event.changes).filter(k=>event.changes[k]===true) .map(k=>k.replaceAll('_',' ')).join(', ')}</p>}
      {event.reason&&<p>{event.reason}</p>}
      <small>{new Date(event.created).toLocaleString(businessLocale)} · {event.actor} · {event.origin}{!event.correspondence&&' #'+event.version}</small></div></li>
  })}</ol>
}

type Field=[string,string,string?,number?]
const common:Field[]=[['email','Email','email',254],['phone','Phone','tel',40]]
const fields:Record<Editor['group'],Field[]>={
  profile:[['name','Display name','required',180],['kind','Customer type','kinds'],['status','Relationship','statuses'],
    ['legal_name','Legal name','text',200],...common,['website','Website','website',200],['industry','Industry','text',120],
    ['source','Source details','text',120],['tags','Tags','text',250],['preferences','Contact preferences','area',500],['hours','Business hours','text',200],['appointments','Appointment preferences','text',300]],
  contacts:[['name','Full name','required',160],...common],
  locations:[['name','Location name','required',160],['address','Street address','required',240],['city','City','text',120],
    ['region','State or region','text',100],['postal','Postal code','text',24],['country','Country','text',100],['billing','Billing address','check'],
    ['service_site','Service location','check'],['hours','Location hours','text',200],['arrival','Arrival instructions','area',500],
    ['parking','Parking','text',200],['access','Access procedure · keep codes in Vault','area',300]],
  opportunities:[['name','Opportunity name','required',180],['stage','Stage','stages'],['value','Estimated value (USD)','number'],
    ['next_step','Next step','text',300],['follow_up','Follow-up date','date']]
}

function EditDialog({options,csrf,customer,editor,close}:{options:Options,csrf:string,customer?:Workspace,editor:Editor,close:()=>void}){
  const dialog=useRef<HTMLDialogElement>(null)
  const nav=useNavigate()
  const cache=useQueryClient()
  const [issue,setIssue]=useState<Issue>()
  const [busy,setBusy]=useState(false)
  const [linking,setLinking]=useState(false)
  const [term,setTerm]=useState('')
  const [link,setLink]=useState<Person>()
  const [version]=useState(customer?.version)
  const [relationship,setRelationship]=useState(customer?.status||'')
  const restrictedChange=editor.group==='profile' && relationship!==customer?.status &&
    (relationship===DNE||customer?.status===DNE)
  const people=useQuery({queryKey:['people',term],queryFn:()=>api<Person[]>('people?q='+encodeURIComponent(term)),
    enabled:linking&&!!term.trim(),retry:false})
  const {row,group,archive}=editor
  const [duties,assign]=useState<Duties>(()=>({
    responsibilities:row?.responsibilities||[],affiliation:row?.affiliation||'unspecified',
    provider:row?.provider||'',locations:row?.locations||[],role:row?.role,other:row?.other||undefined
  }))
  const [acquisition,setSource]=useState(customer?.acquisition||'Unrecorded')
  const [referrer,refer]=useState<CustomerOption|null>(customer?.referredBy||null)
  const referralSearch=useMemo(()=>customerSearch(csrf),[csrf])
  const previous:Record<string,unknown>=row?{...row,...row.person}:group==='profile'?{...customer}:{}
  const [errors,setErrors]=useState<Record<string,string>>({})
  const [feedback,setFeedback]=useState<{name?:string}>({})
  const notice=useRef<HTMLDivElement>(null)
  useLayoutEffect(()=>{
    const field=feedback.name ? dialog.current?.querySelector<HTMLElement>('[name="'+feedback.name+'"]') : null
    const target=field||notice.current
    if(!target)return
    target.focus({preventScroll:true})
    const box=field?.closest('label')||target
    box.scrollIntoView({block:'center',behavior:'instant'})
  },[feedback])
  function reject(problem:Issue){
    setIssue(problem)
    setFeedback({})
  }
  function copyDetails(){
    const form=dialog.current!.querySelector('form')!
    for(const name of ['email','phone'] as const){
      const input=form.elements.namedItem(name) as HTMLInputElement
      if(!input.value.trim()) input.value=customer?.[name]||''
    }
    setErrors({})
  }
  function validate(form:HTMLFormElement){
    const problems:Record<string,string>={}
    for(const input of form.querySelectorAll<HTMLInputElement|HTMLSelectElement|HTMLTextAreaElement>('input, select, textarea')){
      const value=input.value.trim()
      if(input.required&&!value)problems[input.name]='This field is required.'
      else if(input.name==='phone' && value && !dialTarget(value))
        problems.phone='Enter a phone number with 3 to 15 digits. Use + for international numbers.'
      else if(input.name==='website' && value){
        const normalized=normalizeWebsite(value)
        if(!normalized) problems.website='Enter a valid website, such as example.com or https://example.com.'
        else input.value=normalized
      }
      else if(!input.validity.valid)problems[input.name]=input.validationMessage
    }
    setErrors(problems)
    const first=Object.keys(problems)[0]
    if(first) setFeedback({name:first})
    return !first
  }
  const title=archive?(row?.archived?'Restore':'Archive'):row||(customer&&group==='profile')?'Edit':customer?'Add':'New'
  useEffect(()=>{
    const el=dialog.current!
    el.showModal()
    return ()=>el.close()
  },[])
  async function save(e:FormEvent<HTMLFormElement>){
    e.preventDefault()
    if(busy||!validate(e.currentTarget))return
    const form=new FormData(e.currentTarget)
    const data:Record<string,unknown>={}
    const reason=String(form.get('reason')||'').trim()
    if(archive)data.archived=!row?.archived
    else{
      for(const [name,,type] of fields[group]){
        const val=form.get(name)
        if(type==='check')data[name]=form.has(name)
        else if(val!==null)data[name]=(type==='number'||type==='date')&&!val?null:val
      }
      if(group==='profile'){
        data.acquisition=acquisition
        data.referrer=acquisition.endsWith('referral')?referrer?.id||null:null
      }
      data.notes=form.get('notes')
      if(group==='contacts'){
        const {role,...fields}=duties
        Object.assign(data,fields)
        if(linking){
          if(!link){reject({detail:'Select an existing contact first.'});return}
          data.link=link.id
        }else{
          data.person={name:data.name,email:data.email,phone:data.phone}
          delete data.name;delete data.email;delete data.phone
        }
      }
    }
    const path='customers'+(customer?'/'+customer.id:'')+(group==='profile'?'':'/'+group)+(row?'/'+row.id:'')
    setBusy(true)
    try{
      const result=await api<Workspace>(path,{method:row||(customer&&group==='profile')?'PATCH':'POST',
        headers:{'Content-Type':'application/json','X-CSRFToken':csrf},
        body:JSON.stringify({version,data,reason,confirm_duplicate:!!issue?.duplicate,confirm_shared:form.has('shared')})})
      if(customer) cache.setQueryData(['customer',customer.id],result)
      void cache.invalidateQueries({queryKey:['directory']})
      void cache.invalidateQueries({queryKey:['people']})
      close()
      if(!customer)nav('/customers/'+result.id)
    }catch(error){
      reject({...(error as Issue),detail:message(error)})
      setBusy(false)

    }
  }
  return <dialog ref={dialog} aria-labelledby="editor-title" onCancel={e=>{e.preventDefault();if(!busy)close()}}>
    <form noValidate onSubmit={save} onInput={e=>{
      const key=(e.target as HTMLInputElement).name
      if(errors[key])setErrors(current=>{const next={...current};delete next[key];return next})
    }}>
      <header><h2 id="editor-title">{title} {labels[group]}</h2>
        <Button type="button" disabled={busy} aria-label="Close" onClick={close}><X/></Button></header>
      <div className="editorBody">
      {issue&&<div className="feedback" role="alert" tabIndex={-1} ref={notice}>
        {issue.detail}
        {issue.id&&<Link to={'/customers/'+issue.id} onClick={close}>Open {issue.duplicate}</Link>}
      </div>}
      {(issue?.duplicate||restrictedChange)&&<label key={issue?.duplicate||"restriction"}>{issue?.duplicate?'Reason for separate records':'Reason for Do Not Engage change'}<AuditReason maxLength={500}
        aria-invalid={!!errors.reason} aria-describedby={errors.reason?'error-reason':undefined}/>
        {errors.reason&&<span className="fieldError" id="error-reason">{errors.reason}</span>}</label>}
      {archive?<p>{title} {row?.person?.name||row?.name}? Its activity history will remain available.</p>:<>
        <p>Development only. Use fictional details and keep credentials out of notes.</p>
        {customer&&group!=='profile'&&<p className="parentRef">{customer.number} · {customer.name}</p>}
        {group==='contacts'&&!row&&!linking&&(customer?.email||customer?.phone)&&
          <Button type="button" onClick={copyDetails}>Copy customer email and phone</Button>}
        {group==='contacts'&&!row&&<Button type="button" onClick={()=>{setLinking(!linking);setIssue(undefined);setErrors({})}}>{linking?'Enter a new contact':'Link an existing contact'}</Button>}
        {linking&&<div className="lookup">
          <label>Find contact<input type="search" maxLength={160} value={term} onChange={e=>{setTerm(e.target.value);setLink(undefined)}}/></label>
          {people.isFetching&&<p>Searching…</p>}{people.isError&&<p role="alert">{message(people.error)}</p>}
          {term&&people.data?.length===0&&<p>No contacts found.</p>}
          {people.data?.map(p=><Button type="button" key={p.id} aria-pressed={link?.id===p.id} onClick={()=>setLink(p)}>
            {p.name} · {p.email||p.phone||p.id.slice(0,8)}</Button>)}
        </div>}
        <div className="editGrid">{fields[group].map(([key,label,type,max])=>{
          if(linking&&['name','email','phone'].includes(key))return null
          const value=String(previous[key]??'')
          if(key==='industry'||key==='tags')return <Suggest csrf={csrf} key={key} name={key} field={key} label={label} initial={value} maxLength={max} multi={key==='tags'}/>
          if(key==='source')return <div className="origin" key={key}>
           <SourcePicker options={options.acquisitions} value={acquisition} change={setSource}/>
           <label>Source details<input name="source" maxLength={120} defaultValue={value} placeholder="Referral, campaign or channel"/></label>
           {acquisition.endsWith('referral')&&<RelationshipPicker label="Referring customer (optional)" hint="Search by name" search={referralSearch} selected={referrer} onSelect={refer} render={customerLabel}/>}
          </div>
          if(type==='check')return <label className="check" key={key}><input name={key} type="checkbox" defaultChecked={!!previous[key]}/>{label}</label>
          const list=type==='kinds'||type==='statuses'||type==='stages'?options[type]:null
          const accessibility={'aria-invalid':!!errors[key],'aria-describedby':errors[key]?'error-'+key:undefined}
          return <label key={key}>{label}{list||type==='required'?' *':''}
            {list?<select {...accessibility} name={key} required defaultValue={value}
              onChange={key==='status'?e=>setRelationship(e.target.value):undefined}><option value="">Select…</option><Choices values={list}/></select>:
            type==='area'?<textarea {...accessibility} name={key} maxLength={max} defaultValue={value}/>:
            <input {...accessibility} name={key} required={type==='required'} type={type==='required'||type==='website'?'text':type}
              inputMode={type==='website'?'url':undefined}
              defaultValue={value} maxLength={max} min={type==='number'?0:undefined} step={type==='number'?'.01':undefined}/>}
            {errors[key]&&<span className="fieldError" id={'error-'+key}>{errors[key]}</span>}
          </label>
        })}</div>
        {group==='contacts'&&customer&&<Responsibilities groups={customer.responsibilityGroups} places={customer.locations} value={duties} change={assign} error={errors.other}/>}
        <label>Internal notes<textarea name="notes" maxLength={group==='profile'?4000:2000} defaultValue={String(previous.notes||'')}/></label>
        {row?.shared&&<label className="check"><input type="checkbox" name="shared"/>Apply name, email or phone changes to all linked customers</label>}
      </>}
      </div>
      <footer><Button type="button" disabled={busy} onClick={close}>Cancel</Button>
        <Button variant="primary" disabled={busy}>{busy?'Saving…':archive?title:'Save '+labels[group]}</Button></footer>
    </form>
  </dialog>
}

function fieldTitle(key:string){
  if(key==='locationNames')return 'Locations'
  return fields.profile.find(([name])=>name===key)?.[1]||key
}

function describeValue(value:unknown):string{
  if(value&&typeof value==='object')return Object.entries(value).filter(([k])=>k!=='locations')
    .map(([k,v])=>fieldTitle(k)+' · '+(v===''?'None':String(v))).join(' / ')
  return String(value??'')
}

function MergeHistory({records}:{records:Merged[]}){
  return <details className="panel mergeHistory"><summary><History/>Merged identifiers · {records.map(r=>r.source).join(', ')}</summary>
    {records.map(r=><details key={r.source}>
      <summary>{r.source} → {r.target} · {new Date(r.created).toLocaleString(businessLocale)}</summary>
      <p>{r.actor} · {r.reason}</p>
      <h3>Profiles before merge</h3>
      <div className="mergeGrid">{[r.snapshot.keep,r.snapshot.retire].map(profile=>
        <div key={profile.id}><strong>{profile.number}</strong>
          {Object.entries(profile).filter(([key,value])=>value&&fields.profile.some(([name])=>name===key)||key==='notes'&&value)
            .map(([key,value])=><p key={key}>{fieldTitle(key)} · {String(value)}</p>)}
        </div>)}</div>
      {Object.entries(r.snapshot.conflicts).map(([key,conflict])=>
        <p key={key}>{conflict.name||fieldTitle(key)} · Chose {r.snapshot.choices[key]==='keep'?r.target:r.source}</p>)}
      {Object.entries(r.snapshot.overlap).map(([key,link])=><div key={key}>
        <strong>{link.name}</strong><p>{r.target} · {describeValue(link.keep)}</p>
        <p>{r.source} · {describeValue(link.retire)}</p></div>)}
    </details>)}
  </details>
}

function MergeDialog({customer,csrf,close}:{customer:Workspace,csrf:string,close:()=>void}){
  const el=useRef<HTMLDialogElement>(null)
  const [choice,selectDuplicate]=useState<CustomerOption|null>(null)
  const search=useMemo(()=>customerSearch(csrf),[csrf])
  const [preview,setPreview]=useState<Plan & {token:string}>()
  const [busy,setBusy]=useState(false)
  const [failure,setFailure]=useState('')
  const cache=useQueryClient()
  useEffect(()=>{
    const dialog=el.current!
    dialog.showModal()
    return ()=>dialog.close()
  },[])
  async function submit(event:FormEvent<HTMLFormElement>){
    event.preventDefault()
    if(busy)return
    const form=new FormData(event.currentTarget)
    const action=preview?'confirm':'preview'
    const body:Record<string,unknown>={action,source:preview?.retire.number||choice?.number,version:customer.version}
    if(preview)Object.assign(body,{token:preview.token,reason:form.get('reason'),
      confirmed:form.has('confirmed'),choices:Object.fromEntries(Object.keys(preview.conflicts).map(k=>[k,form.get(k)]))})
    setBusy(true)
    setFailure('')
    try{
      const result=await api<Workspace & Plan & {token:string}>('customers/'+customer.id+'/merge',{
        method:'POST',body:JSON.stringify(body),headers:{'X-CSRFToken':csrf,'Content-Type':'application/json'}})
      if(!preview){
        setPreview(result)
        requestAnimationFrame(()=>el.current?.querySelector<HTMLElement>('.mergeReview')?.focus())
      }else{
        cache.removeQueries({queryKey:['customer',preview.retire.id]})
        cache.setQueryData(['customer',customer.id],result)
        void cache.invalidateQueries({queryKey:['directory']})
        close()
      }
    }catch(error){
      setFailure(message(error))
      requestAnimationFrame(()=>el.current?.querySelector<HTMLElement>('[role=alert]')?.focus())
    }finally{setBusy(false)}
  }
  return <dialog ref={el} className="mergeDialog" aria-labelledby="mergeTitle" onCancel={e=>{e.preventDefault();if(!busy)close()}}>
    <form onSubmit={submit}>
      <header><h2 id="mergeTitle">{preview?'Review merge':'Merge duplicate'}</h2>
        <Button type="button" disabled={busy} aria-label="Close" onClick={close}><X/></Button></header>
      <div className="editorBody">
        {failure&&<div role="alert" tabIndex={-1} className="feedback">{failure}</div>}
        <h3>Keep {customer.number} · {customer.name}</h3>
        {!preview?<><p>Choose the other customer by name. Previewing saves no changes.</p>
          <RelationshipPicker label="Find duplicate" hint="Search by customer or contact" search={search} selected={choice} onSelect={selectDuplicate} render={customerLabel}/></>:<>
          <h3 className="mergeReview" tabIndex={-1}>Retire {preview.retire.number} · {preview.retire.name}</h3>
          <p>The retired number and old links will open {customer.number}. Both profiles and histories will be preserved.</p>
          {preview.restricted&&<div className="notice restricted">Do Not Engage will remain in force.</div>}
          <p>Move {preview.move.contacts.length} contact links, {preview.move.locations.length} locations and {preview.move.opportunities.length} opportunities, including archived records. Transfer {preview.move.correspondence?.length||0} correspondence links, {preview.move.service?.length||0} service records, {preview.move.projects?.length||0} projects, {preview.move.equipment.length} equipment records, {preview.move.labels.length} customer QR labels and {preview.move.files.length} file links and keep the destination photo if both have one. Shared contacts combined · {Object.keys(preview.overlap).length}.</p>
          {!!preview.reviewContracts?.length&&<p role="alert">Review maintenance after merge. Recorded terms remain with the previous customer. These websites will show unverified coverage · {preview.reviewContracts.join(', ')}</p>}
          {Object.entries(preview.automatic).map(([key,value])=><p key={key}>{fieldTitle(key)} · {value}</p>)}
          {Object.entries(preview.conflicts).map(([key,conflict])=><fieldset key={key}>
            <legend>{conflict.name?'Contact link · '+conflict.name:fieldTitle(key)}</legend>
            <div className="mergeGrid">{(['keep','retire'] as const).map(side=>
              <label className="check" key={side}>
                <input type="radio" name={key} value={side} required/>
                <span><small>{preview[side].number}</small>{describeValue(conflict[side])}</span>
              </label>)}</div></fieldset>)}
          <label>Merge reason<AuditReason multiline    maxLength={500}/></label>
          {preview.restricted&&<div className="mergeRestriction"><Badge status={DNE}/> Restriction preserved after merge</div>}
          <label className="check"><input type="checkbox" name="confirmed" required
            onChange={event=>event.currentTarget.closest('label')?.scrollIntoView({block:'nearest',behavior:'instant'})}/>
            I confirm permanent retirement of {preview.retire.number}. No automatic undo.</label>
        </>}
      </div>
      <footer><Button type="button" disabled={busy} onClick={close}>Cancel</Button>
        <Button variant="primary" disabled={busy||(!preview&&!choice)}>{busy?'Working…':preview?'Confirm merge':'Preview merge'}</Button></footer>
    </form>
  </dialog>
}
