import {Maintenance,useCoverageRefresh,Shield,type Contract} from './Maintenance'
import {Gallery} from './Gallery'
import {useBusinessDate} from './business'
import {Tile,Cover} from './Identity'
import {Checklist,Status} from './Experience'
import {Finance} from './Finance'
import {useWebsiteDraft} from './useWebsiteDraft'
import {WebsiteServices} from './WebsiteServices'
import {AuditReason} from './AuditReason'
import {ProviderLinks} from './ProviderLinks'
import {WorkPanel,useProjectBoard} from './Workflows'
import {requirementStatus} from './Readiness'
import { useEffect, useRef, useMemo, useState, type FormEvent, type ReactNode } from 'react'
import { Link, Navigate, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { RefreshCw, Globe, Network, Plus, ArrowLeft, FileText, ArrowUpRight } from 'lucide-react'
import { Suggest } from './Suggest'
import { Button } from './Button'
import { RelationshipPicker, customerLabel, customerSearch, Select, type CustomerOption } from './Selection'
import { RecordHeader, RecordTabs } from './Overview'
import { ShareButton } from './Share'
import { RecordExtras } from './RecordExtras'
import { RepeatRows } from './RepeatRows'
import { Files } from './files/Files'
import { Editor } from './Equipment'
import { Vault } from './Vault'
import { post, blocked, useTask, when, type Asset, type Doc, type Options } from './equipmentApi'
import './projects.css'

type Props = { csrf: string }
type Site = {
  preview?: Preview
  maintenance:Contract
  days: number|null
  obligation: string
  renewer: string
  draft: boolean
  lifecycle: string
  review: boolean
  id: string
  domain: string
  platformType: string
  platform: string
  siteName: string
  wordpress: boolean
  version: number
  metadata: Record<string, string>
  result: { tested?: string; error?: string; status?: number; ms?: number; tls?: string; expires?: string }
}
type Choice = { id: string; name: string; address: string; stage: string }
type Choices = { sites: Site[]; locations: Choice[]; opportunities: Choice[] }
type Line = { id?: string; name?: string; done?: boolean; actual?: string; expected?: string } & Record<
  string,
  string | boolean | undefined
>
type Summary = {
  id: string
  kind: string
  customer: CustomerOption
  code: string
  name: string
  archived: boolean
  version: number
  place: string
  location: string
  domain: string
  photo?: string
  status: string
  site: string
  origin: string
  opportunity: string
}
type Detail = Summary & {
  website?: Site
  details: {
    execution?: object
    scope: string
    notes: string
    description: string
    technical: string
    discipline: string
    network: Line[]
    installation: string
    commissioning: string
    subdomain: string
    checklist: Line[]
    workflow: Record<string, string>
  }
  wires: Line[]
  milestones: Line[]
  files: (Doc & { key: string; role: string; original: string })[]
  assets: { id: string; name: string; code: string; current: boolean; placement: string; location: string }[]
  events: { action: string; created: string; actor__username: string; reason: string; version: number }[]
  preview: { request?: string; desired?: string; state?: string }
}
const states = ['Planning', 'In progress', 'In review', 'On hold', 'Completed', 'Cancelled']
const siteFields = {
  hosting: 'Hosting provider',
  hostOwner: 'Hosting account owner',
  registrar: 'Domain registrar',
  dns: 'DNS provider',
  maintenance: 'Maintenance summary',
  agreement: 'Agreement reference',
  siteNotes: 'Operational notes',
  domainOwner: 'Domain owner',
  renewal: 'Renewal details',
  repository: 'Source repository URL',
  registered: 'Registration date',
  domainRenewal: 'Original domain renewal',
  hostingRenewal: 'Original hosting renewal',
  launch: 'Launch date',
}
const workflow = {
  development: 'Development',
  review: 'Internal review',
  customerReview: 'Customer review',
  revisions: 'Revisions',
  approval: 'Final approval',
  paymentVerified: 'Payment verified in Inkvoice',
  handoff: 'Hosting handoff',
  retained: 'Deliverables retained',
}
const network = {
  vlan: 'VLAN ID',
  description: 'Network name',
  subnet: 'Subnet / prefix',
  port: 'Port assignment',
  connection: 'Connected to',
  placement: 'Equipment location',
}
const stages = () => states.map((v) => <option key={v}>{v}</option>)
export async function request<T>(csrf: string, data: object, signal?:AbortSignal): Promise<T> {
  const response = await fetch('/api/projects', {signal,
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
    body: JSON.stringify(data),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => null)
    throw Error(err?.detail || err?.[0] || 'Request failed. Reload and check access.')
  }
  return response.headers.has('content-disposition') ? (response.blob() as Promise<T>) : response.json()
}
function Art({ p }: { p: Summary }) {
  const Icon = p.kind === 'Website' ? Globe : Network
  return <div className="projectArt">{p.photo ? <img src={p.photo} alt="" /> : <Cover seed={p.id}/>}</div>
}
function DirectoryEmpty({name,exists,clear,customer}:{name:string,exists:boolean,clear:()=>void,customer?:string}){
 return <div className="panel projectCard directoryEmpty"><Cover scene={name==='websites'?'sea':'ridge'}/><h3>{exists?'No matching '+name:'No '+name+' yet'}</h3>
 {exists?<Button onClick={clear}>Clear filters</Button>:name==='websites'?
   <p>Register an existing website to track its domains, hosting and renewals.</p>:
   <><p>Manage website development, infrastructure deployments, milestones and project deliverables in one place.</p>
   <Link to={'/projects?new=1'+(customer?'&customer='+customer:'')}>Create your first project</Link></>}</div>
}
// Limit foreground checks so the rest of the workspace stays responsive.
const lanes: Promise<unknown>[] = [Promise.resolve(),Promise.resolve()]
let nextLane = 0
type Reading={category:string;status:number|null;checkedAt:string|null;retryAt:string;cached:boolean}
const checkLabels:Record<string,string>={
  responding:'Responding · HTTPS', redirect:'Redirect ·', restricted:'Access restricted ·',
  missing:'Page missing ·', unsupported:'Check unsupported ·', limited:'Rate limited ·',
  server:'Server error ·', response:'HTTP response ·', certificate:'Certificate check failed',
  tls:'TLS check failed', timeout:'Timed out', unavailable:'Check unavailable',
  skipped:'Not checked', busy:'Already checking',
}
type Preview = {
  photo:string; captured:string|null; failed:boolean; pending:boolean
  retryAt:string|null; manual:boolean; supplied:boolean; eligible:boolean
}

function PreviewArt({site}:{site:Site}) {
  const photo=site.preview?.photo
  const [broken,fail]=useState('')
  return <div className="projectArt siteWindow">{photo&&photo!==broken
    ? <img src={photo} alt="" loading="lazy" onError={()=>fail(photo)}/>
    : <Cover scene="sea" seed={site.id}/>}</div>
}

function PreviewControls({site,csrf,detail=false}:Props & {site:Site & {customer:CustomerOption};detail?:boolean}) {
  const cache=useQueryClient()
  const task=useTask()
  const p=site.preview
  const local=useBusinessDate()
  const [now,tick]=useState(Date.now)
  const retry=p?.retryAt ? Date.parse(p.retryAt) : 0
  useEffect(()=>{
    if(retry<=now)return
    const timer=setTimeout(()=>tick(Date.now()),Math.max(0,retry-Date.now())+50)
    return ()=>clearTimeout(timer)
  },[retry,now])
  if(!p)return null
  const photo=p.photo.replace('/thumb?', '/preview?')
  const manual=p.photo.startsWith('/api/files/')
  const change=(preference=false)=>task.run(async()=>{
    await request(csrf,{id:site.id,siteVersion:site.version,...(preference
      ? {action:'previewPreference',intent:crypto.randomUUID(),manual:!p.manual}
      : {action:'refreshPreview'})})
    await Promise.all(['managedSite','projects','project','customerIntel'].map(key=>cache.invalidateQueries({queryKey:[key]})))
  })
  return <div className="previewControls">
    <div>
      {manual&&<small>Manual screenshot</small>}
      {p.captured&&<small>Captured {local(p.captured)}</small>}
      {p.pending?<small role="status">{p.captured?'Refreshing preview…':'Preview queued'}</small>:
        p.failed&&<small>Capture unavailable{p.eligible?' · Retrying automatically':''}</small>}
      {p.eligible&&!p.pending&&retry>now&&<small>Refresh after {local(p.retryAt!)}</small>}
      {task.error&&<small role="alert">{task.error}</small>}
    </div>
    {photo&&<Gallery photo={photo} photos={[{photo,name:site.domain+' preview'}]}/>}
    {p.eligible&&<Button type="button" disabled={task.busy||p.pending||retry>now} onClick={()=>change()}>
      <RefreshCw size={16}/> Refresh preview</Button>}
    {detail&&!blocked(site.customer)&&(p.supplied||p.manual)&&
      <label><input type="checkbox" checked={p.manual} disabled={task.busy} onChange={()=>change(true)}/>
        Prefer manually supplied screenshot</label>}
  </div>
}

function Reachability({site,csrf,detail=false,saved=false}:Props & {site: Site & {customer:CustomerOption};detail?:boolean;saved?:boolean}) {
  const node=useRef<HTMLSpanElement>(null)
  const [visible,show]=useState(false)
  const [now,tick]=useState(Date.now)
  const manual=useRef(false)
  const eligible=site.lifecycle==='Live' && !site.review && !blocked(site.customer) &&
    !/(^|\.)(example\.(com|org|net)|test)$/i.test(site.domain)
  useEffect(()=>{
    const observer=new IntersectionObserver(([entry])=>show(entry.isIntersecting && !document.hidden))
    if(node.current)observer.observe(node.current)
    const hide=()=>{if(document.hidden)show(false);tick(Date.now())}
    document.addEventListener('visibilitychange',hide)
    return ()=>{observer.disconnect();document.removeEventListener('visibilitychange',hide)}
  },[])
  const check = useQuery({
    queryKey:['reachability',site.id,site.domain,site.version,site.lifecycle,eligible],
    enabled:visible && eligible && !saved, staleTime:60000, retry:false, refetchOnWindowFocus:false, refetchOnReconnect:false,
    queryFn:({signal})=>{
      const lane = nextLane++ % lanes.length
      const refresh=manual.current
      manual.current=false
      const probe = lanes[lane].then(()=>{
        signal.throwIfAborted()
        const box=node.current?.getBoundingClientRect()
        if(document.hidden || !box || box.bottom<=0 || box.top>=innerHeight)return {category:'skipped',status:null,checkedAt:null,cached:false,retryAt:''}
        return request<Reading>(csrf,{action:'reachability',id:site.id,domain:site.domain,version:site.version,refresh},signal)
      })
      lanes[lane] = probe.catch(()=>undefined)
      return probe
    },
  })
  const reading=check.data
  const retry=Date.parse(reading?.retryAt||'')
  const checked=Date.parse(reading?.checkedAt||'')
  const stale=Math.max(Date.now(),now)>=checked+60000
  useEffect(()=>{
    const due=[retry,checked+60000].filter(t=>t>now)
    if(!due.length)return
    const handle=setTimeout(()=>tick(Date.now()),Math.max(0,Math.min(...due)-Date.now()+10))
    return ()=>clearTimeout(handle)
  },[retry,checked,now])
  const label=!eligible?'Not checked':check.isFetching?'Checking HTTPS…':check.isError?'Check unavailable':
    !reading?'Not checked':stale?'Previous check expired':(checkLabels[reading.category]||'Check unavailable')+(reading.status?' '+reading.status:'')
  return <div><span ref={node} className="siteReach" data-ok={eligible&&!check.isFetching&&!check.isError&&!stale&&reading?.category==='responding'}>{label}</span>
    {detail&&eligible&&<div className="projectLine">
      <small>{reading?.cached?'Cached result · ':''}{checked?new Date(checked).toLocaleString()+' · ':''}
        {reading?.category==='redirect'?'Destination not followed.':'HTTPS HEAD only. Page content unverified.'}
        {retry>now?' Retry after '+new Date(retry).toLocaleTimeString():''}</small>
      <Button aria-busy={check.isFetching} disabled={check.isFetching||retry>now} onClick={()=>{manual.current=true;void check.refetch()}}>Check again</Button>
    </div>}
  </div>
}

export function SiteGallery({ csrf, customer }: { customer?: string } & Props) {
  useCoverageRefresh()
  const route = useLocation()
  const cache = useQueryClient()
  const key = ['siteGalleryState',route.key,customer]
  type Gallery = {q:string;page:number;all:boolean;lifecycle:string;attention:string;responsibility:string;focus:string;scroll:number}
  const restored = useRef(cache.getQueryData<Gallery>(key))
  const [q,find] = useState(restored.current?.q||'')
  const [page,turn] = useState(restored.current?.page||1)
  const [all,include] = useState(restored.current?.all||false)
  const [lifecycle,filter] = useState(restored.current?.lifecycle||'')
  const [attention,setAttention] = useState(restored.current?.attention||'')
  const [responsibility,setResponsibility] = useState(restored.current?.responsibility||'')
  function remember(focus:string) {
    cache.setQueryData<Gallery>(key,{q,page,all,lifecycle,attention,responsibility,focus,scroll:window.scrollY})
  }
  const args = { action: 'websites', q, customer, page, all, lifecycle, attention, responsibility }
  const list = useQuery({
    queryKey: ['projects', args],
    refetchInterval:q=>q.state.data?.items.some(s=>s.preview?.pending)?30000:false,
    queryFn: () =>
      request<{ exists:boolean; count: number; items: (Site & { customer: CustomerOption; photo: string })[] }>(csrf, args),
  })
  useEffect(()=>{
    if(!list.data||!restored.current)return
    const saved = restored.current
    restored.current = undefined
    document.getElementById('site-'+saved.focus)?.focus({preventScroll:true})
    window.scrollTo(0,saved.scroll)
  },[list.data])
  return (
    <div className="projectArea">
      <div className="projectLine">
        {customer ? <h2>Websites</h2> : <h1 className="moduleHead"><Tile of="/websites" size={43}/>Websites</h1>}
        <Button asChild variant="primary">
          <Link to={'/websites/new'+(customer?'?customer='+customer:'')} state={{gallery:true}}>
            <Plus/> Register website
          </Link>
        </Button>
      </div>
      <div className="projectFields">
        <Select aria-label="Operational status" value={lifecycle} onChange={e=>{filter(e.target.value);turn(1)}}>
          <option value="">All statuses</option>{lifecycles.map(x=><option key={x}>{x}</option>)}
        </Select>
        <Select aria-label="Renewal timing" value={attention} onChange={e=>{setAttention(e.target.value);turn(1)}}>
          <option value="">All dates</option><option value="soon">Due within 90 days</option>
          <option value="overdue">Overdue</option><option value="missing">Missing setup</option>
        </Select>
        <Select aria-label="Renewal responsibility" value={responsibility} onChange={e=>{setResponsibility(e.target.value);turn(1)}}>
          <option value="">All responsibilities</option>
          {['Unknown','Jasper','Customer','Other','Not applicable'].map(x=><option key={x}>{x}</option>)}
        </Select>
        <input
          aria-label="Search websites"
          type="search"
          placeholder="Website, domain or customer"
          value={q}
          onChange={(e) => {
            turn(1)
            find(e.target.value)
          }}
        />
        <label className="toggle">
          <input
            type="checkbox"
            checked={all}
            onChange={() => {
              turn(1)
              include(!all)
            }}
          />
          Include retired sites and archived customers
        </label>
      </div>
      {list.isError ? (
        <p role="alert">Website list unavailable.</p>
      ) : !list.data ? (
        <p>Loading websites…</p>
      ) : (
        <>
          {!list.data.count && (
            <DirectoryEmpty name="websites" customer={customer} exists={list.data.exists} clear={()=>{find("");filter("");setAttention("");setResponsibility("");turn(1);include(true)}}/>
          )}
          <div className="projectGrid">
            {list.data.items.map((s) => (
              <article className="panel projectCard websiteCard" key={s.id}>
              <Link id={'site-'+s.id}
                state={{gallery:true}} onClick={()=>remember(s.id)} to={'/websites/' + s.id}>
                <PreviewArt site={s}/>
                <h2>{s.siteName}</h2>
                <b>{s.domain}</b>
                <small>
                  {!customer&&s.customer.name+' · '}{s.platform}
                </small>
                <Shield fact={s.maintenance}/>
                <Reachability site={s} csrf={csrf}/>
                {s.days!==null?<strong className="termRail" data-due={s.days<=0}>{s.obligation} · {s.renewer} · {s.days<0?Math.abs(s.days)+' days overdue':s.days===0?'Due today':s.days+' days left'}</strong>:<small>No deadline recorded</small>}
                {s.draft&&<strong>Review existing coverage</strong>}
                <span className="projectState">{s.review?'Review domain':s.lifecycle||'Status unknown'}</span>
              </Link>
              <PreviewControls site={s} csrf={csrf}/>
              </article>
            ))}
          </div>
          {(page > 1 || list.data.count > 24) && (
            <div className="projectLine">
              <Button disabled={page === 1} onClick={() => turn(page - 1)}>
                Previous
              </Button>
              {page}
              <Button disabled={page * 24 >= list.data.count} onClick={() => turn(page + 1)}>
                Next
              </Button>
            </div>
          )}
        </>
      )}
    </div>
  )
}
export function ProjectList({
  csrf,
  customer,
  asset,
  site,
}: { customer?: string; asset?: string; site?: string } & Props) {
  const [q, find] = useState(''),
    [status, filter] = useState(''),
    [kind, choose] = useState(''),
    [all, include] = useState(!!site || !!asset),
    [page, turn] = useState(1)
  const args = { action: 'list', q, customer, kind, status, all, page, site, deployment__asset: asset }
  const list = useQuery({
    queryKey: ['projects', args],
    queryFn: () => request<{ exists:boolean; items: Summary[]; count: number }>(csrf, args),
    retry: false,
  })
  return (
    <div className="projectArea">
      <div className="projectLine">
        {asset || customer ? <h2>Projects</h2> : <h1 className="moduleHead"><Tile of="/projects" size={43}/>{site ? 'Website projects' : 'Projects'}</h1>}
        {site && <Link to="/projects">All projects</Link>}
        {!asset && (
          <Button variant="primary" asChild>
            <Link to={'/projects?new=1' + (customer ? '&customer=' + customer : '')}>
              <Plus />
              New project
            </Link>
          </Button>
        )}
      </div>
      {!asset && (
        <div className="projectFields">
          <input
            type="search"
            aria-label="Search projects"
            placeholder="Project, customer or site"
            value={q}
            onChange={(e) => {
              turn(1)
              find(e.target.value)
            }}
          />
          <Select
            aria-label="Project category"
            value={kind}
            onChange={(e) => {
              turn(1)
              choose(e.target.value)
            }}
          >
            <option value="">All categories</option>
            <option>Website</option>
            <option>Infrastructure</option>
          </Select>
          <Select
            aria-label="Project status filter"
            value={status}
            onChange={(e) => {
              turn(1)
              filter(e.target.value)
            }}
          >
            <option value="">All statuses</option>
            {stages()}
          </Select>
          <label className="toggle">
            <input
              type="checkbox"
              checked={all}
              onChange={() => {
                turn(1)
                include(!all)
              }}
            />
            Include archived
          </label>
        </div>
      )}
      {list.isError ? (
        <p role="alert">
          Projects unavailable. <Button onClick={() => list.refetch()}>Retry</Button>
        </p>
      ) : !list.data ? (
        <p>Loading projects…</p>
      ) : (
        <>
          {!list.data.items.length && <DirectoryEmpty name="projects" customer={customer} exists={list.data.exists} clear={()=>{find("");choose("");filter("");turn(1);include(true)}}/>}
          <div className="projectGrid">
            {list.data.items.map((p) => (
              <Link key={p.id} className="panel projectCard" to={'/projects/' + p.id}>
                {!asset && <Art p={p} />}
                <p className="eyebrow">
                  {p.code} · {p.kind}
                </p>
                <h2>{p.name}</h2>
                <p>{p.customer.name}</p>
                <small>{[p.domain, p.place].filter(Boolean).join(' · ')}</small>
                <span className="projectState">{p.archived ? 'Archived' : p.status}</span>
                {blocked(p.customer) && <strong className="dangerText">{p.customer.status}</strong>}
              </Link>
            ))}
          </div>
          {(page > 1 || list.data.count > 24) && (
            <div className="projectLine">
              <Button disabled={page === 1} onClick={() => turn(page - 1)}>
                Previous
              </Button>
              {page}
              <Button disabled={page * 24 >= list.data.count} onClick={() => turn(page + 1)}>
                Next
              </Button>
            </div>
          )}
        </>
      )}
    </div>
  )
}

function Field({
  title,
  k,
  v,
  type = 'text',
  required = false,
}: {
  title: string
  k: string
  v?: string
  type?: string
  required?: boolean
}) {
  return (
    <label>
      {title}
      {type === 'area' ? (
        <textarea name={k} maxLength={5000} defaultValue={v || ''} />
      ) : (
        <input
          type={type}
          name={k}
          maxLength={k === 'repository' ? 400 : k === 'domain' ? 253 : 160}
          defaultValue={v || ''}
          required={required}
        />
      )}
    </label>
  )
}
function SiteFields({ site, csrf,onPlatform }: { site?: Site;onPlatform?:(v:string)=>void } & Props) {
  const [platform,set]=useState(site?.platformType||'Static')
  return (
    <>
      <h3>Website identity</h3>
      <div className="projectFields">
        <Field k="siteName" title="Website name" v={site?.siteName} required />
        <Field k="domain" title="Domain" v={site?.domain} required />
        <label>Website platform<Select name="platformType" value={platform} onChange={e=>{set(e.target.value);onPlatform?.(e.target.value)}}>
         <option value="Static">Static / Custom website</option><option>WordPress</option><option value="Other">Other platform</option>
        </Select></label>
        {platform==='Other'&&<Field k="platform" title="Platform name" v={site?.platform} required/>}
      </div>
      <h3>Ownership & renewal</h3>
      <div className="projectFields">
        {Object.entries(siteFields).map(([k, title]) =>
          ['domainRenewal','hostingRenewal'].includes(k) ? null : ['hosting', 'registrar'].includes(k) ? (
            <Suggest
              key={k}
              csrf={csrf}
              component="Website"
              field={k}
              name={k}
              label={title}
              initial={site?.metadata[k]}
              maxLength={180}
            />
          ) : (
            <Field
              key={k}
              title={title}
              k={k}
              type={['registered', 'domainRenewal', 'hostingRenewal', 'launch'].includes(k) ? 'date' : 'text'}
              v={site?.metadata[k]}
            />
          ),
        )}
      </div>
    </>
  )
}
function formData(e: FormEvent<HTMLFormElement>) {
  e.preventDefault()
  const values = Object.fromEntries(new FormData(e.currentTarget))
  return { ...values, metadata: Object.fromEntries(Object.keys(siteFields).filter(k=>k in values).map((k) => [k, values[k] || ''])) }
}
function useLines(initial: Line[] = []) {
  const [rows, set] = useState(() => initial.map((r) => ({ ...r, key: crypto.randomUUID() })))
  function render(title: string, noun: string, fields: Record<string, string>) {
    return (
      <RepeatRows
        title={title}
        noun={noun}
        rows={rows}
        disabled={rows.length >= 128}
        add={() => set([...rows, { key: crypto.randomUUID() }])}
        remove={(key) => set(rows.filter((r) => r.key !== key))}
        render={(r) =>
          Object.entries(fields).map(([k, label]) => (
            <label key={k} className={k === 'done' ? 'toggle' : ''}>
              {label}
              <input
                type={k === 'done' ? 'checkbox' : ['expected', 'actual'].includes(k) ? 'date' : 'text'}
                required={k === 'name'}
                maxLength={160}
                defaultChecked={k === 'done' ? !!r.done : undefined}
                defaultValue={k === 'done' ? undefined : String((r as Line)[k] || '')}
                onChange={(e) => {
                  const val = k === 'done' ? e.target.checked : e.target.value
                  set((old) => old.map((x) => (x.key === r.key ? { ...x, [k]: val } : x)))
                }}
              />
            </label>
          ))
        }
      />
    )
  }
  return { rows, render }
}
function ProjectForm({
  csrf,
  p,
  initial,
  initialSite,
  origin = '',
  cancel,
  saved,
}: {
  p?: Detail
  initial?: CustomerOption
  initialSite?:string
  origin?: string
  cancel: () => void
  saved: (d: Detail) => void
} & Props) {
  const [dirty,markDirty]=useState(false)
  useWebsiteDraft(dirty,true)
  const [owner, set] = useState<CustomerOption | null>(p?.customer || initial || null),
    [kind, choose] = useState(p?.kind || 'Website'),
    [source, select] = useState(origin),
    [site, associate] = useState(p?.site || initialSite || ''),
    [platform,setPlatform] = useState('Static')
  const search = useMemo(() => customerSearch(csrf), [csrf])
  const options = useQuery({
    queryKey: ['projectOptions', owner?.id],
    enabled: !!owner,
    queryFn: () => request<Choices>(csrf, { action: 'options', customer: owner?.id }),
  })
  const d = p?.details,
    dates = useLines(p?.milestones),
    checks = useLines(d?.checklist),
    net = useLines(d?.network)
  const [wires,setWires]=useState<(Line&{key:string})[]>(()=> (p?.wires||[]).map(w=>({...w,key:crypto.randomUUID()})))
  const searchAssets=useMemo(()=> (q:string,page:number,signal:AbortSignal)=>post<{count:number;items:Asset[]}>(csrf,{action:'list',customer:owner?.id,q,page},signal),[csrf,owner?.id])
  const task = useTask(),
    website = kind === 'Website',
    word = site ? (p?.website || options.data?.sites.find((s) => s.id === site))?.platformType : platform
  return (
    <form
      className="projectForm panel assignment" onChange={()=>markDirty(true)}
      onSubmit={(e) => {
        if(!p&&website&&site&&!options.data?.sites.some(s=>s.id===site)){e.preventDefault();return}
        const data = formData(e),
          confirmed = new FormData(e.currentTarget).has('confirmed')
        task.run(async () =>
          saved(
            await request<Detail>(csrf, {
              ...data,
              id: p?.id,
              version: p?.version,
              siteVersion: p?.website?.version,
              action: p ? 'edit' : 'create',
              customer: owner?.id,
              kind,
              site: website ? site : '',
              wires: website?[]:wires,
              origin: source,
              confirmed,
              milestones: dates.rows,
              network: net.rows,
              checklist: checks.rows,
            }),
          ),
        )
      }}
    >
      <h1>{p ? 'Edit project' : 'New project'}</h1>
      <p>
        Internal planning only. Creating a project does not authorize work or change the sales pipeline. Keep
        credentials out of project records.
      </p>
      <h3>Customer & scope</h3>
      {p ? (
        <strong>
          {p.customer.name} · {kind}
        </strong>
      ) : (
        <RelationshipPicker
          compact
          search={search}
          label="Find customer"
          hint="Search by name"
          selected={owner}
          onSelect={(c) => {
            set(c)
            select('')
            associate('')
          }}
          render={customerLabel}
        />
      )}
      {owner && blocked(owner) && <p role="alert">{owner.status} · New work restricted</p>}
      {options.isError && <p role="alert">Unable to load customer options.</p>}
      <div className="projectFields">
        {!p && (
          <label>
            Project type
            <Select value={kind} onChange={(e) => choose(e.target.value)}>
              <option>Website</option>
              <option>Infrastructure</option>
            </Select>
          </label>
        )}
        <Field title="Project name" k="name" v={p?.name} required />
        <label>
          Status
          <Select name="status" defaultValue={p?.status}>
            {p?.details.execution ? <option>{p.status}</option> : stages()}
          </Select>
          {p?.details.execution && <small>Managed by project execution</small>}
        </label>
        <label>
          Service location
          <Select key={owner?.id} name="location" defaultValue={p?.location || ''}>
            <option value="">No location</option>
            {p?.location && !options.data?.locations.some((l) => l.id === p.location) && (
              <option value={p.location}>{p.place}</option>
            )}
            {options.data?.locations.map((l) => (
              <option key={l.id} value={l.id}>
                {l.name} · {l.address}
              </option>
            ))}
          </Select>
        </label>
        {!p && (
          <label>
            Originating opportunity
            <Select value={source} onChange={(e) => select(e.target.value)}>
              {source && !options.data?.opportunities.some((o) => o.id === source) && (
                <option disabled value={source}>
                  Unavailable
                </option>
              )}
              <option value="">No opportunity</option>
              {options.data?.opportunities.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.name} · {o.stage}
                </option>
              ))}
            </Select>
          </label>
        )}
      </div>
      {source && options.data && !options.data.opportunities.some((o) => o.id === source) && (
        <p role="alert">This opportunity is no longer eligible. Select another or clear the origin.</p>
      )}
      {source && (
        <label className="toggle">
          <input name="confirmed" type="checkbox" required />
          Confirm creation from this opportunity without changing its stage
        </label>
      )}
      <div className="projectFields">
        <Field k="description" title="Description" type="area" v={d?.description} />
        <Field k="scope" title="Scope & objectives" type="area" v={d?.scope} />
      </div>
      {website ? (
        <>
          <h3>Website workflow</h3>
          {!p && (
            <label>
              Website
              <Select value={site} onChange={(e) => associate(e.target.value)}>
                <option value="">Register website</option>
                {site&&!options.data?.sites.some(s=>s.id===site)&&<option value={site} disabled>{options.isLoading?'Checking website…':'Website unavailable · select another'}</option>}
                {options.data?.sites.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.siteName} · {s.domain}
                  </option>
                ))}
              </Select>
            </label>
          )}
          {!site && <SiteFields csrf={csrf} onPlatform={setPlatform}/>}
          {word==='WordPress' ? (
            <p>
              Develop and review in the intended hosting account. Retain documentation and backups. Transfer
              ownership after approval and verified payment.
            </p>
          ) : word==='Static'? (
            <Field
              k="subdomain"
              title="Desired preview subdomain · label before .jasperitfl.com"
              v={d?.subdomain}
            />
          ):<p>Use a manual review and handoff workflow for this platform.</p>}
          {p&&<details><summary>Historical progress &amp; handoff dates</summary>
          <p>Record actual dates only. Payment is verified separately in Inkvoice.</p>
          <div className="projectFields">
            {Object.entries(workflow).map(([k, title]) => (
              <Field key={k} title={title} k={k} type="date" v={d?.workflow?.[k]} />
            ))}
          </div></details>}
        </>
      ) : (
        <>
          <h3>Infrastructure</h3>
          <div className="projectFields">
            <label>
              Deployment type
              <Select name="discipline" defaultValue={d?.discipline}>
                <option value="">Unrecorded</option>
                {['Networking', 'Surveillance', 'Servers', 'Workstations', 'Structured cabling', 'Mixed'].map(
                  (x) => (
                    <option key={x}>{x}</option>
                  ),
                )}
              </Select>
            </label>
            <Field title="Installation date" k="installation" type="date" v={d?.installation} />
            <Field title="Commissioning date" k="commissioning" type="date" v={d?.commissioning} />
          </div>
          {net.render('Logical networks','network',{vlan:network.vlan,description:network.description,subnet:network.subnet})}
          <RepeatRows title="Physical connections" noun="connection" rows={wires} disabled={!owner||wires.length>=128}
           add={()=>setWires([...wires,{key:crypto.randomUUID()}])} remove={k=>setWires(wires.filter(w=>w.key!==k))}
           render={r=>['source','destination'].map(k=>{
            const label=k==='source'?'Source':'Destination'
            const patch=(v:Line)=>setWires(old=>old.map(w=>w.key===r.key?{...w,...v}:w))
            return <div key={k} className="wireEnd">
            {r[k]?<Button type="button" onClick={()=>patch({[k]:'',[k+'Label']:''})}>{label} · {r[k+'Label']} · Change</Button>:<>
            <RelationshipPicker<Asset> selected={null} label={label+' equipment'} compact hint="Name or model" search={searchAssets}
             onSelect={a=>{if(a)patch({[k]:a.id,[k+'Label']:a.name})}} render={a=><span>{a.name} · {a.code}</span>}/>
            <label>{label} description if unregistered<input required value={String(r[k+'Label']||'')} onChange={e=>patch({[k+'Label']:e.target.value})}/></label></>}
            <label>{label} port<input required maxLength={100} value={String(r[k+'Port']||'')} onChange={e=>patch({[k+'Port']:e.target.value})}/></label></div>
           })}/>
          <Field k="technical" title="Technical details" type="area" v={d?.technical} />
        </>
      )}
      <h3>Optional milestones &amp; checklist</h3>
      {p&&<small>Draft · Save project to apply checklist changes.</small>}
      {dates.render('Milestones', 'milestone', {
        name: 'Milestone name',
        expected: 'Expected date',
        actual: 'Actual date',
      })}
      {checks.render('Internal checklist', 'checklist item', { name: 'Checklist item', done: 'Complete' })}
      <Field k="notes" title="Internal notes" type="area" v={d?.notes} />
      {task.error && <p role="alert" tabIndex={-1} ref={node=>{node?.focus()}}>{task.error}
        {p&&<a href={'/projects/'+p.id} target="_blank" rel="noopener"> Review saved project in a new tab</a>}</p>}
      <div className="projectLine">
        <Button type="button" disabled={task.busy} onClick={cancel}>
          Cancel
        </Button>
        <Button
          variant="primary"
          pending={task.busy}
          disabled={
            task.busy ||
            !owner ||
            blocked(owner) ||
            !options.data ||
            (!!source && !options.data.opportunities.some((o) => o.id === source))
          }
        >
          {p ? 'Save project' : 'Create project'}
        </Button>
      </div>
    </form>
  )
}
type Action = (action: string, extra?: object) => void
function Materials({
  csrf,
  p,
  write,
  busy,
  change,
}: { p: Detail; write: boolean; busy: boolean; change: Action } & Props) {
  const [upload, open] = useState(false),
    [chosen, choose] = useState<string[]>([]),
    [filter, search] = useState('')
  const docs = useQuery({
    queryKey: ['projectFiles', p.customer.id],
    enabled: write && !upload,
    queryFn: () => post<Options>(csrf, { action: 'options', customer: p.customer.id }),
  })
  if (upload)
    return (
      <>
        <Button
          onClick={() => {
            open(false)
            void docs.refetch()
          }}
        >
          <ArrowLeft />
          Choose uploaded files
        </Button>
        <Files customer={p.customer} csrf={csrf} />
      </>
    )
  return (
    <>
      {write && (
        <form
          className="panel projectForm"
          onSubmit={(e) => {
            e.preventDefault()
            const data = new FormData(e.currentTarget),
              r = docs.data?.files.find((f) => f.id === data.get('node'))
            if (r) change('material', { node: r.id, number: r.number, role: data.get('role') })
          }}
        >
          <div className="projectLine">
            <h2>Link a file revision</h2>
            <Button type="button" onClick={() => open(true)}>
              Upload or manage customer files
            </Button>
          </div>
          <p>
            Choose a saved revision. New uploads stay in customer files until linked here. Only explicitly
            selected deliverables enter the handover.
          </p>
          {docs.isError && <p role="alert">Files unavailable.</p>}
          <div className="projectFields">
            <label>
              Find file
              <input type="search" value={filter} onChange={(e) => search(e.target.value)} />
            </label>
            <label>
              Customer file
              <Select name="node" required>
                <option value="">Choose a file</option>
                {docs.data?.files
                  .filter((f) => f.name.toLowerCase().includes(filter.toLowerCase()))
                  .map((f) => (
                    <option key={f.id} value={f.id}>
                      {f.name} · v{f.number}
                    </option>
                  ))}
              </Select>
            </label>
            <label>
              Use as
              <Select name="role">
                {[
                  'Document',
                  'Photo',
                  'Media',
                  ...(p.site ? ['Screenshot', 'Branding', 'Deliverable'] : []),
                ].map((r) => (
                  <option key={r}>{r}</option>
                ))}
              </Select>
            </label>
          </div>
          <Button variant="primary" disabled={busy || !docs.data}>
            Link revision
          </Button>
        </form>
      )}
      {!p.files.length && <p className="projectEmpty">No project files linked yet.</p>}
      <div className="projectGrid">
        {p.files.map((f) => (
          <article key={f.key} className="panel projectCard">
            {f.photo ? <Gallery photo={f.photo} photos={p.files.flatMap(x=>x.photo?[{name:x.name,photo:x.photo}]:[])}><img className="projectArt" src={f.photo} alt={f.name} /></Gallery> : <FileText />}
            <b>
              {f.name} · v{f.number}
            </b>
            <small>
              {f.role} · {f.original}
            </small>
            <a className="opRow" href={f.download}>
              Download <ArrowUpRight />
            </a>
            {write && f.role === 'Deliverable' && (
              <label className="toggle">
                <input
                  type="checkbox"
                  checked={chosen.includes(f.key)}
                  onChange={(e) =>
                    choose(e.target.checked ? [...chosen, f.key] : chosen.filter((k) => k !== f.key))
                  }
                />
                Include in handover
              </label>
            )}
          </article>
        ))}
      </div>
      {p.site && write && (
        <Button
          variant="primary"
          disabled={!chosen.length || busy}
          onClick={() => change('export', { selected: chosen })}
        >
          Download handover ({chosen.length})
        </Button>
      )}
    </>
  )
}
function Assets({
  csrf,
  p,
  write,
  busy,
  change,
}: { p: Detail; write: boolean; busy: boolean; change: Action } & Props) {
  const [a, select] = useState<Asset | null>(null),
    [adding, create] = useState(false),
    [vault, unlock] = useState<Asset>()
  const task = useTask()
  const search = useMemo(
    () => (q: string, page: number, signal: AbortSignal) =>
      post<{ count: number; items: Asset[] }>(
        csrf,
        { action: 'list', customer: p.customer.id, q, page },
        signal,
      ),
    [csrf, p.customer.id],
  )
  if (vault)
    return (
      <div className="eq">
        <Vault
          csrf={csrf}
          a={vault}
          project={write ? { id: p.id, version: p.version } : undefined}
          close={() => {
            unlock(undefined)
            change('detail')
          }}
        />
      </div>
    )
  if (adding)
    return (
      <div className="eq">
        <Editor
          csrf={csrf}
          customer={p.customer}
          fixedOwner
          mode="create"
          cancel={() => create(false)}
          done={(id) => {
            create(false)
            change('asset', { asset: id })
          }}
        />
      </div>
    )
  return (
    <>
      {write && (
        <div className="panel projectForm assignment">
          <div className="projectLine">
            <h2>Use registered equipment</h2>
            <Button onClick={() => create(true)}>Register new equipment</Button>
          </div>
          <p>
            Search before registering a device. Existing assets keep their warranty, configuration and service
            history.
          </p>
          <RelationshipPicker
            selected={a}
            onSelect={select}
            label="Find equipment"
            hint="Name, model or serial"
            compact
            search={search}
            render={(x) => (
              <span>
                {x.name} · {x.code} · {x.site} {x.placement}
              </span>
            )}
          />
          <Button
            disabled={busy || !a}
            onClick={() => {
              change('asset', { asset: a?.id })
              select(null)
            }}
          >
            Link equipment
          </Button>
        </div>
      )}
      {task.error && <p role="alert">{task.error}</p>}
      {!p.assets.length && <p>No equipment associated.</p>}
      <div className="projectGrid">
        {p.assets.map((x) => (
          <article className="panel projectCard" key={x.id}>
            <b>
              {x.name} · {x.code}
            </b>
            <small>
              At assignment ·{' '}
              {[x.location, x.placement].filter(Boolean).join(' · ') || 'No placement recorded'}
            </small>
            {x.current && (
              <Link className="opRow" to={'/equipment/' + x.id}>
                Equipment record <ArrowUpRight />
              </Link>
            )}
            {x.current && write && !p.site && (
              <Button
                disabled={task.busy}
                onClick={() =>
                  task.run(async () => unlock(await post<Asset>(csrf, { action: 'detail', id: x.id })))
                }
              >
                Configuration vault
              </Button>
            )}
          </article>
        ))}
      </div>
    </>
  )
}
function WebsiteView({
  p,
  change,
  write,
  busy,
  csrf,
}: {
  csrf: string
  p: Detail
  change: Action
  write: boolean
  busy: boolean
}) {
  useCoverageRefresh()
  const s = p.website!,
    r = s.result
  const [edit, set] = useState(false),
    [allow, authorize] = useState(false)
  if (edit)
    return (
      <form className="panel projectForm" onSubmit={(e) => change('website', formData(e))}>
        <p>Changes apply to this website across all its projects.</p>
        <SiteFields csrf={csrf} site={s} />
        <div className="projectLine">
          <Button type="button" onClick={() => set(false)}>
            Cancel
          </Button>
          <Button variant="primary" disabled={busy}>
            Save website
          </Button>
        </div>
      </form>
    )
  return (
    <div className="projectGrid rich">
      <section className="panel projectCard">
        <h2>{s.siteName}</h2>
        <Link to={'/websites/'+s.id}><Shield fact={s.maintenance}/></Link>
        <b>
          {s.domain} · {s.platform}
        </b>
        <p>
          {s.wordpress
            ? 'WordPress · Develop and review on the intended host. Transfer ownership only after payment verification.'
            : s.platformType==='Other'?'Manual workflow': 'Independent hosting · Review through an isolated preview when provisioned.'}
        </p>
        {Object.entries(siteFields).map(
          ([k, v]) =>
            s.metadata[k] && (
              <p key={k}>
                {v} · {s.metadata[k]}
              </p>
            ),
        )}
        {write && <Button onClick={() => set(true)}>Edit website</Button>}
        <Link className="opRow" to={'/websites/' + s.id}>
          Manage website <ArrowUpRight />
        </Link>
      </section>
      <section className="panel projectCard">
        <h2>Progress & handoff</h2>
        {Object.entries(workflow).map(([k, v]) => (
          <div className="opRow" key={k}>
            {v}
            <strong>{p.details.workflow[k] || 'Unrecorded'}</strong>
          </div>
        ))}
      </section>
      {s.platformType==='Static' && (
        <section className="panel projectCard">
          <h2>Temporary preview</h2>
          <b>
            {p.details.subdomain
              ? p.details.subdomain + '.jasperitfl.com'
              : 'Set a desired label in Edit project'}
          </b>
          <p>
            Provisioning disconnected. These actions record requests only. No website will be published or
            removed.
          </p>
          {write && (
            <div className="projectLine">
              {['publish', 'remove'].map((k) => (
                <Button key={k} disabled={busy || !p.details.subdomain} onClick={() => change(k)}>
                  {k === 'publish' ? 'Publish' : <span className="dangerText">Remove Preview</span>}
                </Button>
              ))}
            </div>
          )}
          {p.preview.request && (
            <p role="status">
              Last request · {p.preview.request} {p.preview.desired} · {p.preview.state}
            </p>
          )}
        </section>
      )}
      <section className="panel projectCard">
        <h2>Public HTTPS</h2>
        {r.tested ? (
          <>
            <p>
              {when(r.tested)} · {r.ms} ms
            </p>
            <b>{r.error || 'HTTP ' + r.status}</b>
            {r.tls && (
              <small>
                {r.tls} · Certificate expires {r.expires}
              </small>
            )}
          </>
        ) : (
          <p>No check recorded.</p>
        )}
        {write && (
          <>
            <label className="toggle">
              <input type="checkbox" checked={allow} onChange={(e) => authorize(e.target.checked)} />I am
              authorized to test https://{s.domain}/ once
            </label>
            <Button
              disabled={!allow || busy}
              onClick={() => {
                authorize(false)
                change('test', { authorized: true, domain: s.domain })
              }}
            >
              Test
            </Button>
          </>
        )}
      </section>
    </div>
  )
}
type CloseoutItem = {
  id: string
  purpose?: string | null
  group?: string
  enabled?: boolean
  checked?: string | null
  stale?: boolean
  busy?: boolean
  problem?: boolean | string
  state?: string | null
  detail?: string
  valid?: boolean
  total?: number | null
  credited?: number | null
  remaining?: number | null
}
function ProjectCloseout({ csrf, p, restricted, test }: { csrf: string; p: Detail; restricted: boolean; test: boolean }) {
  const result = useQuery<{ items: CloseoutItem[] }>({
    queryKey: ['provider-links', 'project', p.id],
    queryFn: async ({ signal }) => {
      const response = await fetch('/api/provider-links/project/' + p.id, { signal, cache: 'no-store' })
      if (!response.ok) throw new Error('Could not load closeout records.')
      return response.json()
    },
    refetchInterval: 30000,
    retry: false,
  })
  const items = (result.data?.items || []).filter((item) => item.valid !== false)
  const balance = items.filter((item) => item.purpose === 'balance')
  const acceptance = items.filter((item) => item.purpose === 'agreement' && item.group === 'Project acceptance')
  const scopeSignatures = items.filter((item) => item.purpose === 'agreement' && item.group !== 'Project acceptance')
  function statusText(list: CloseoutItem[]) {
    if (!list.length) return 'Not linked'
    if (list.length > 1) return `${list.length} records · Review required`
    return requirementStatus(list[0])
  }
  function row(title: string, list: CloseoutItem[]) {
    const text = statusText(list)
    const warn = list.length > 0 && (list.length > 1 || /review required|overdue|paused|unavailable|waiting/i.test(text))
    const detail = list.length === 1 && list[0].detail && !text.includes(list[0].detail) ? list[0].detail : ''
    return <div className="closeoutRow">
      <div><strong>{title}</strong>{detail && <small>{detail}</small>}</div>
      <span className={`closeoutStatus ${warn ? 'review' : text === 'Not linked' ? 'pending' : ''}`}>{text}</span>
    </div>
  }
  return <section className="panel projectCard closeout" aria-label="Project closeout">
    <div className="flowHead"><h2>Billing &amp; closeout</h2>{test && <span className="testTag">Test only · Synthetic</span>}</div>
    <p>Final payment and signed project acceptance are separate closeout requirements. A scope signature does not count as final acceptance.</p>
    {result.isError ? <p role="alert">Closeout evidence unavailable. <Button onClick={() => result.refetch()}>Retry</Button></p>
      : !result.data ? <p role="status">Loading closeout requirements…</p>
      : <div className="closeoutList">{row('Final payment', balance)}{row('Signed project acceptance', acceptance)}</div>}
    {!!scopeSignatures.length && !acceptance.length && <p className="wfMeta">A scope agreement is linked separately. It does not satisfy signed project acceptance.</p>}
    <ProviderLinks subject="project" csrf={csrf} id={p.id} version={p.version} restricted={restricted} />
  </section>
}
function Workspace({ csrf, p, save, reload }: { p: Detail; save: (p: Detail) => void; reload: () => void } & Props) {
  const tabs = {
    summary: 'Overview',
    website: 'Website',
    equipment: 'Equipment',
    files: 'Files & gallery',
    history: 'Activity',
  }
  type Tab = keyof typeof tabs
  const [tab, choose] = useState<Tab>('summary'),
    [edit, set] = useState(false)
  const [receipt,confirmSave]=useState<{item:Detail,previous:number,finish:boolean}>()
  const [draft,revise]=useState<{version:number,done:boolean[]}>()
  const nav=useNavigate(),location=useLocation()
  const cache=useQueryClient()
  const active=useRef(false)
  useEffect(()=>{
    active.current=true
    const ctrl=new AbortController()
    void fetch('/api/search/library',{method:'POST',signal:ctrl.signal,cache:'no-store',
      headers:{'Content-Type':'application/json','X-CSRFToken':csrf},
      body:JSON.stringify({action:'recent',category:'Projects',id:p.id})})
      .then(()=>cache.invalidateQueries({queryKey:['resume']})).catch(()=>{})
    return ()=>{active.current=false;ctrl.abort()}
  },[p.id,csrf,cache])
  const [expanded,expand]=useState(false)
  useWebsiteDraft(!!draft,true)
  function accept(item:Detail){
    if(!active.current||item.id!==p.id)return
    const old=p.details.checklist, now=item.details.checklist
    const previous=old.filter(x=>x.done).length
    const finish=new Set(old.map(x=>x.name)).size===old.length&&old.length===now.length&&previous<old.length&&now.every((x,i)=>x.done&&x.name===old[i].name)
    confirmSave({item,previous,finish})
    revise(undefined)
    save(item)
    set(false)
  }
  const upcoming=p.milestones.filter(m=>!m.actual&&m.expected).sort((a,b)=>a.expected!.localeCompare(b.expected!))[0]
  const confirmed=receipt?.item===p&&!edit&&!draft
  useEffect(()=>{
    if(receipt&&p!==receipt.item)confirmSave(undefined)
  },[receipt,p])
  const result=useRef<HTMLDivElement>(null)
  useEffect(()=>{
    if(confirmed){
      result.current?.focus({preventScroll:true})
      result.current?.scrollIntoView({block:'center'})
    }
  },[receipt])
  const task = useTask(),
    write = !p.archived && !blocked(p.customer),
    d = p.details
  const board = useProjectBoard(csrf, p.id)
  const execution = board.data?.execution
  const test = !!board.data?.test || !!execution
  const firstOpen=d.checklist.findIndex(x=>!x.done)
  const checkStart=Math.max(0,Math.min(firstOpen<0?d.checklist.length:firstOpen,d.checklist.length-4))
  const openTasks = (board.data?.tasks || []).filter((item) => !['Completed', 'Skipped', 'Cancelled'].includes(item.state))
  const overdueCount = openTasks.filter((item) => item.timing === 'Overdue').length
  const failedCount = board.data?.failures.length || 0
  const health = p.archived
    ? 'Archived'
    : blocked(p.customer)
      ? 'Restricted'
      : execution?.held
        ? 'Evidence hold'
        : execution?.paused || p.status === 'On hold'
          ? 'On hold'
          : overdueCount || failedCount
            ? 'Needs attention'
            : p.status === 'Completed'
              ? 'Complete'
              : execution?.enabled
                ? 'On track'
                : board.data
                  ? 'No urgent work'
                  : 'Checking…'
  let primary: ReactNode = null
  if (!p.archived && !blocked(p.customer)) {
    if (execution?.held || execution?.paused || p.status === 'On hold') primary = <Button variant="primary" onClick={() => document.getElementById('project-work')?.scrollIntoView({ block: 'start' })}>Review holds</Button>
    else if (p.status === 'Completed') primary = <Button variant="primary" onClick={() => choose('history')}>View activity</Button>
    else if (write && !(p.details.execution && ['Completed', 'On hold'].includes(p.status))) primary = <Button variant="primary" disabled={!!draft} onClick={() => {confirmSave(undefined);set(true)}}>Edit project</Button>
  }
  function change(action: string, extra: object = {}) {
    task.run(async () => {
      const args = { action, id: p.id, version: p.version, siteVersion: p.website?.version, ...extra }
      if (action === 'export') {
        const blob = await request<Blob>(csrf, args),
          a = document.createElement('a')
        a.href = URL.createObjectURL(blob)
        a.download = p.code + '-handover.zip'
        a.click()
        setTimeout(() => URL.revokeObjectURL(a.href), 1000)
      } else save(await request<Detail>(csrf, args))
    })
  }
  if (edit)
    return (
      <ProjectForm
        csrf={csrf}
        p={p}
        saved={accept}
        cancel={() => {confirmSave(undefined);set(false)}}
      />
    )
  return (
    <>
      <div className="projectLine">
        {location.state?.fromWork&&<Button onClick={()=>nav(-1)}>‹ Work</Button>}
        <Link to="/projects">Projects</Link>
        <Link to={'/service?project='+p.id}>Service history</Link>
        {p.origin && (
          <Link to={'/customers/' + p.customer.id + '?tab=opportunities#' + p.origin}>{p.opportunity}</Link>
        )}
        <ShareButton path={'/projects/' + p.id} reference={p.code}/>
      </div>
      <div className={location.state?.fromWork?"projectCover resumed":"projectCover"}>
      <Cover seed={p.id} travel={!!location.state?.fromWork}/>
      <RecordHeader
        style="projectHero"
        title={p.name}
        reference={p.code + ' · ' + p.kind}
        art={
          <Art p={{ ...p, photo: p.website ? p.website.preview?.photo : p.files.find((f) => ['Screenshot', 'Photo'].includes(f.role))?.photo }} />
        }
        actions={primary}
      >
        <p className="projectIdentity">
          <Link to={'/customers/' + p.customer.id + '?tab=projects'}>{p.customer.name}</Link>
          <span className="projectState">{p.archived ? 'Archived' : p.status}</span>
          <span className="projectHealth">Health · {health}</span>
          {test && <span className="testTag">Test project · Synthetic only</span>}
        </p>
        <p className="projectMetaLine">
          {[p.place, p.domain, 'Customer · '+p.customer.status].filter(Boolean).join(' · ')}
        </p>
        <div ref={result} tabIndex={-1} className="projectReceipt">
          {confirmed&&<div role="status"><Status tone="success">Project saved</Status></div>}
          <Checklist key={p.version} items={d.checklist} finish={confirmed&&receipt?.finish} previous={confirmed?receipt?.previous:undefined}/>
          {upcoming&&<small className="milestone">Next milestone · {upcoming.name} · {upcoming.expected}</small>}
        </div>
      </RecordHeader>
      </div>
      {write&&!execution?.held&&!execution?.paused&&!(d.execution&&['Completed','On hold'].includes(p.status))&&d.checklist.length>0&&
        <section className="quickChecks">
          <div><h2>Internal checklist</h2>
            {draft?<strong>{task.busy?'Saving…':'Unsaved changes'}</strong>:confirmed?<strong>Saved</strong>:null}
            {d.checklist.length>4&&<Button aria-expanded={expanded} onClick={()=>expand(!expanded)}>{expanded?'Show less':'Show all '+d.checklist.length}</Button>}
          </div>
          {d.checklist.map((line,i)=>{
            if(!expanded&&(i<checkStart||i>=checkStart+4))return null
            return <label key={i}><input type="checkbox" checked={draft?.done[i]??!!line.done} disabled={task.busy}
              onChange={e=>{
                confirmSave(undefined)
                const done=d.checklist.map((x,j)=>i===j?e.target.checked:draft?.done[j]??!!x.done)
                revise(done.some((v,k)=>v!==!!d.checklist[k].done)?{done,version:draft?.version??p.version}:undefined)
              }}/>{line.name}</label>
          })}
          {draft&&<div><Button disabled={task.busy} onClick={()=>{task.fail('');revise(undefined)}}>Cancel</Button>
            <Button variant="primary" pending={task.busy} onClick={()=>task.run(async()=>{
              accept(await request<Detail>(csrf,{action:'checklist',id:p.id,...draft}))
            })}>Save changes</Button></div>}
        </section>}
      <RecordTabs
        items={(Object.keys(tabs) as Tab[]).filter((k) => k !== 'website' || p.website)}
        titles={tabs}
        current={tab}
        choose={(v) => {
          task.fail('')
          choose(v)
        }}
      />
      {task.error && <p role="alert">{task.error}</p>}
      {task.busy && <p role="status">Working…</p>}
      {tab==='summary'&&<><Finance csrf={csrf} project={{id:p.id,name:p.name+" · "+p.customer.name,customer:p.customer.id}}/><WorkPanel website={p.website?.id} key={p.id} version={p.version} project={p.id} csrf={csrf}/><RecordExtras scope="project" id={p.id} version={p.version} csrf={csrf} disabled={!write} onSaved={reload}/></>}
      {tab === 'summary' && (
        <div className="projectGrid rich">
          <ProjectCloseout csrf={csrf} p={p} restricted={!write} test={test}/>
          <article className="panel projectCard">
            <h2>Scope & objectives</h2>
            <p>{d.description}</p>
            <p>{d.scope || 'No scope recorded.'}</p>
            {d.notes && (
              <>
                <h3>Internal notes</h3>
                <p>{d.notes}</p>
              </>
            )}
          </article>
          <article className="panel projectCard projectPlan">
            <details>
              <summary>Milestones &amp; checklist · {p.milestones.length} milestone{p.milestones.length === 1 ? '' : 's'} · {d.checklist.filter((item) => !item.done).length} checklist open</summary>
              <h3>Milestones</h3>
              {!p.milestones.length && <p>No milestones recorded.</p>}
              {p.milestones.map((m) => (
                <div className="opRow" key={m.id}>
                  <b>{m.name}</b>
                  <span>
                    Expected · {m.expected || '—'}
                    <small>Actual · {m.actual || '—'}</small>
                  </span>
                </div>
              ))}
              <h3>Checklist</h3>
              {!d.checklist.length && <p>No items recorded.</p>}
              {d.checklist.map((r, i) => (
                <p key={i}>
                  {r.done ? '✓ Complete' : 'Open'} · {r.name}
                </p>
              ))}
            </details>
          </article>
          {!p.site && (
            <article className="panel projectCard">
              <h2>{d.discipline || 'Infrastructure'}</h2>
              <p>
                Installed · {d.installation || '—'}
                <br />
                Commissioned · {d.commissioning || '—'}
              </p>
              <p>{d.technical}</p>
              {p.wires.map((r,i)=><p key={i}>{r.sourceLabel} {r.sourcePort} → {r.destinationLabel} {r.destinationPort}</p>)}
              {d.network.map((row, i) => (
                <div className="projectNetwork" key={i}>
                  {Object.entries(network).map(
                    ([k, title]) =>
                      row[k] && (
                        <p key={k}>
                          {title} · {row[k]}
                        </p>
                      ),
                  )}
                </div>
              ))}
            </article>
          )}
        </div>
      )}
      {tab === 'website' && (
        <WebsiteView
          csrf={csrf}
          key={p.website?.version}
          p={p}
          write={write}
          change={change}
          busy={task.busy}
        />
      )}
      {tab === 'equipment' && <Assets csrf={csrf} p={p} change={change} write={write} busy={task.busy} />}
      {tab === 'files' && <Materials csrf={csrf} p={p} change={change} write={write} busy={task.busy} />}
      {tab === 'history' && (
        <section className="panel projectCard">
          <h2>Project history</h2>
          {p.events.map((e, i) => (
            <p key={i}>
              {when(e.created)} · {e.actor__username} · {e.action.replaceAll('_', ' ')} · v{e.version}{' '}
              {e.reason}
            </p>
          ))}
        </section>
      )}
      {!blocked(p.customer) && tab === 'summary' && (
        <form
          className="projectLine"
          onSubmit={(e) => {
            e.preventDefault()
            change(p.archived ? 'restore' : 'archive', {
              reason: new FormData(e.currentTarget).get('reason'),
            })
            e.currentTarget.reset()
          }}
        >
          <AuditReason aria-label="Archive or restore reason"

            placeholder="Reason for archive or restore"
            maxLength={500}
          />
          <Button disabled={task.busy}>{p.archived ? 'Restore project' : 'Archive project'}</Button>
        </form>
      )}
    </>
  )
}
function useInitialCustomer(customer:string|null) {
  return useQuery({
    queryKey: ['customer', customer],
    enabled: !!customer,
    queryFn: async () => {
      const r = await fetch('/api/customers/' + encodeURIComponent(customer!))
      if (!r.ok) throw Error()
      return r.json() as Promise<CustomerOption>
    },
  })
}

export function Projects({ csrf }: Props) {
  const location=useLocation()
  const { id } = useParams(),
    [query] = useSearchParams(),
    nav = useNavigate(),
    cache = useQueryClient()
  const customer = query.get('customer'),
    site = query.get('site'),
    adding = query.has('new')
  const record = useQuery({
    queryKey: ['project', id],
    structuralSharing:false,gcTime:0,
    enabled: !!id,
    queryFn: () => request<Detail>(csrf, { action: 'detail', id }),
    retry: false,
    refetchOnWindowFocus: false,
  })
  const owner = useInitialCustomer(adding ? customer : null)
  if(!id && !site && !adding && query.has('websites')) return <Navigate replace to="/websites"/>
  function save(p: Detail) {
    // A detail read begun before this save cannot replace its newer version.
    void cache.cancelQueries({ queryKey: ['project', p.id], exact: true })
    cache.setQueryData(['project', p.id], p)
    for (const key of ['resume','projects', 'overview', 'projectOptions', 'equipment', 'asset'])
      void cache.invalidateQueries({ queryKey: [key] })
    if(p.details.execution) void cache.invalidateQueries({queryKey:['work',p.id]})
    if (!id) nav('/projects/' + p.id, { replace: true })
  }
  return (
    <section className="projectArea" key={id || query.toString()}>
      {record.isError || owner.isError ? (
        <p role="alert">Project unavailable. Check access and reload.</p>
      ) : id ? (
        record.data ? (
          <Workspace csrf={csrf} p={record.data} save={save} reload={()=>{void record.refetch()}} />
        ) : (
          <>
            {location.state?.fromWork&&<div className="projectLine">
              <Button onClick={()=>nav(-1)}>‹ Work</Button>
              <Link to="/projects">Projects</Link>
              <Link to={'/service?project='+id}>Service history</Link>
              <span className="loadingShare" aria-hidden/>
            </div>}
            <div className="projectCover" role="status">
              <Cover seed={id} travel={!!location.state?.fromWork} pending/>
              <p className="returnTitle">Loading project…</p>
            </div>
          </>
        )
      ) : adding ? (
        customer && !owner.data ? (
          <p>Loading customer…</p>
        ) : (
          <ProjectForm
            csrf={csrf}
            initial={owner.data} initialSite={customer&&site?site:undefined}
            origin={query.get('origin') || ''}
            cancel={() => nav('/projects')}
            saved={save}
          />
        )
      ) : (
        <ProjectList csrf={csrf} site={site || undefined} />
      )}
    </section>
  )
}

const lifecycles = ['Planned', 'Live', 'Suspended', 'Handed over', 'Retired']
type ManagedSite = Site & {
  materials: (Doc & {role:string})[]
  customer: CustomerOption
  aliases: string[]
  deployments:{project:string;name:string;asset:string;created:string}[]
  history: {maintenance?:Contract;created:string; domain:string; aliases:string[]; lifecycle:string; action:string}[]
}

export function WebsiteWorkspace({csrf,vault}: Props & {vault?:boolean}) {
  useCoverageRefresh()
  const {id} = useParams()
  const nav = useNavigate()
  const cache = useQueryClient()
  const task = useTask()
  const [intent, renewIntent] = useState(()=>crypto.randomUUID())
  const [draft, edit] = useState<ManagedSite>()
  const discard=useWebsiteDraft(!id||!!draft)
  const [params] = useSearchParams()
  const initial = useInitialCustomer(id ? null : params.get('customer'))
  const [selection, choose] = useState<CustomerOption|null>()
  const owner = selection === undefined ? initial.data ?? null : selection
  const search = useMemo(()=>customerSearch(csrf),[csrf])
  const record = useQuery({
    queryKey:['managedSite',id], enabled:!!id, retry:false,
    refetchInterval:q=>q.state.data?.preview?.pending?30000:false,
    queryFn:()=>request<ManagedSite>(csrf,{action:'siteDetail',id}),
  })
  const s = record.data
  const route = useLocation()
  const back = <Link to="/websites" onClick={e=>{
    if(route.state?.gallery && !e.metaKey && !e.ctrlKey){e.preventDefault();nav(-1)}
  }}>Websites</Link>
  if (initial.isLoading) return <p role="status">Loading customer…</p>
  if (initial.isError) return <div>{back}<p role="alert">Customer unavailable.</p>
    <Button onClick={()=>initial.refetch()}>Retry</Button></div>
  if (!id || draft) return <div className="projectArea">
    <h1>{draft ? 'Edit website' : 'Register website'}</h1>
    <form data-website-draft className="panel projectForm" onSubmit={e=>{
      const data = formData(e)
      const aliases = String(new FormData(e.currentTarget).get('aliases')||'').split(/[,\n]/).map(x=>x.trim()).filter(Boolean)
      task.run(async()=>{
        const result = await request<ManagedSite>(csrf,{...data,aliases,id,intent,siteVersion:draft?.version,
          customer:owner?.id,action:draft?'updateSite':'registerSite'})
        cache.setQueryData(['managedSite',result.id],result)
        for(const key of ['projects','project','projectOptions']) cache.invalidateQueries({queryKey:[key]})
        edit(undefined)
        nav('/websites/'+result.id,{replace:true,state:{...route.state,justSaved:true}})
      })
    }}>
      {draft ? <strong>{draft.customer.name}</strong> :
        <RelationshipPicker compact search={search} label="Find customer" hint="Search by name"
          selected={owner} onSelect={choose} render={customerLabel}/>}
      <SiteFields csrf={csrf} site={draft}/>
      <label>Operational status<Select name="lifecycle" defaultValue={draft?.lifecycle||''}>
        <option value="">Unknown</option>{lifecycles.map(x=><option key={x}>{x}</option>)}
      </Select></label>
      <label>Additional domains, one per line<textarea name="aliases" defaultValue={draft?.aliases.join('\n')}/></label>
      {task.error && <p role="alert">{task.error}</p>}
      <div className="projectLine">
        <Button type="button" disabled={task.busy} onClick={()=>{
          if(window.confirm('Discard website changes?')) {discard(); draft ? edit(undefined) : route.state?.gallery ? nav(-1) : nav('/websites')}
        }}>Cancel</Button>
        <Button variant="primary" disabled={task.busy||(!draft&&(!owner||blocked(owner)))}>
          {task.busy?'Saving…':draft?'Save website':'Register website'}
        </Button>
      </div>
    </form>
  </div>
  if(record.isError&&!s) return <div>{back}<p role="alert">Website unavailable. Check access or try again.</p>
    <Button onClick={()=>record.refetch()}>Retry</Button></div>
  if(!s) return <p role="status">Loading website…</p>
  return <div className="projectArea managedSite">
    {back}
    <div className="projectLine"><h1><Link to={'/customers/'+s.customer.id+'?tab=websites'}>{s.customer.name}</Link></h1>
      {!blocked(s.customer)&&<Button data-exit-website-form variant="primary" onClick={()=>{renewIntent(crypto.randomUUID());edit(s)}}>Edit website</Button>}
    </div>
    <section className="panel projectCard siteIdentity">
      <div><small>Website</small><h2>{s.domain}</h2></div>
      {s.siteName!==s.customer.name&&s.siteName!==s.domain&&<h2>{s.siteName}</h2>}
      <div className="projectLine"><span>{s.platform} · {s.lifecycle||'Status unknown'}</span>
        <Reachability key={s.id+s.version} detail saved={route.state?.justSaved} site={s} csrf={csrf}/></div>
      {s.preview?.photo&&<PreviewArt site={s}/>}
      <PreviewControls site={s} csrf={csrf} detail/>
      {s.aliases.length>0&&<p>Additional domains · {s.aliases.join(', ')}</p>}
    </section>
    <Maintenance key={s.id+s.version} fact={s.maintenance} disabled={blocked(s.customer)||['Retired','Handed over'].includes(s.lifecycle)}
      save={async fields=>{
        const result=await request<ManagedSite>(csrf,{...fields,action:'maintenance',id:s.id,siteVersion:s.version})
        cache.setQueryData(['managedSite',s.id],result)
        for(const key of ['project','projects','customerIntel','projectOptions'])void cache.invalidateQueries({queryKey:[key]})
      }}/>
    <WebsiteServices key={s.id} csrf={csrf} site={s} disabled={blocked(s.customer)}/>
    {s.review&&<p role="alert">Review the primary domain. Multiple records use this address.</p>}
    <section className="panel projectCard">
      <h2>Related records</h2>
      <Link to={'/projects?site='+s.id}>Associated projects</Link>
      {vault&&<Link to={'/vault?website='+s.id}>Website credentials</Link>}
      <SiteDocuments key={s.id} site={s} csrf={csrf}/>
    <details><summary>Ownership and renewal</summary>
      {Object.entries(siteFields).map(([k,label])=>s.metadata[k]&&<p key={k}>{label} · {s.metadata[k]}</p>)}
      {!Object.values(s.metadata).some(Boolean)&&<p>No service details recorded.</p>}
    </details>
    {!!s.deployments.length&&<details><summary>Equipment deployments on associated projects</summary>
      {s.deployments.map((d,i)=><p key={i}>{when(d.created)} · <Link to={'/projects/'+d.project}>{d.name}</Link> · {d.asset}</p>)}
    </details>}
    <details><summary>Recent website changes</summary>
      {s.history.map(h=><p key={h.created}>{when(h.created)} · {h.action} {h.maintenance&&<Shield fact={h.maintenance}/>} · {[h.domain,...h.aliases].join(', ')} · {h.lifecycle||'Status unknown'}</p>)}
      {!s.history.length&&<p>No registry changes recorded.</p>}
    </details>
    </section>
  </div>
}

function SiteDocuments({site,csrf}:Props&{site:ManagedSite}) {
  const [open,setOpen] = useState(false)
  const [manage,setManage] = useState(false)
  const [filter,search] = useState('')
  const [intent,renew] = useState(()=>crypto.randomUUID())
  const task = useTask()
  const cache = useQueryClient()
  const docs = useQuery({queryKey:['projectFiles',site.customer.id],
    enabled:open&&!manage&&!blocked(site.customer),
    queryFn:()=>post<Options>(csrf,{action:'options',customer:site.customer.id})})
  return <details onToggle={e=>setOpen(e.currentTarget.open)}>
    <summary>Documents and screenshots</summary>
    {site.materials.length===0&&<p>No linked documents or screenshots.</p>}
    {site.materials.map(m=><a className="opRow" key={m.id+m.number+m.role}
      href={m.download+'?customer='+site.customer.id}>
      {m.photo&&<img width="74" src={m.photo+'?customer='+site.customer.id} alt=""/>}
      {m.name} · {m.role} · v{m.number}</a>)}
    <Button onClick={()=>setManage(!manage)}>{manage?'Back to website files':'Manage customer files'}</Button>
    {manage&&open?<Files customer={site.customer} csrf={csrf}/>:!blocked(site.customer)&&open&&
      <form className="projectForm" onSubmit={e=>{
        e.preventDefault()
        const data = new FormData(e.currentTarget)
        const doc = docs.data?.files.find(f=>f.id===data.get('node'))
        if(!doc)return
        task.run(async()=>{
          const result = await request<ManagedSite>(csrf,{action:'siteMaterial',id:site.id,siteVersion:site.version,
            intent,node:doc.id,number:doc.number,role:data.get('role')})
          cache.setQueryData(['managedSite',site.id],result)
          for(const key of ['projects','project'])cache.invalidateQueries({queryKey:[key]})
          renew(crypto.randomUUID())
        })
      }}>
        <p>Use customer files for ordinary documentation only. Keep pricing and credentials private.</p>
        <label>Find customer file<input type="search" value={filter} onChange={e=>search(e.target.value)}/></label>
        {docs.isError?<Button type="button" onClick={()=>docs.refetch()}>Retry loading files</Button>:
          !docs.data?<p>Loading files…</p>:<label>File revision<Select name="node" required>
            <option value="">Choose a file</option>
            {docs.data.files.filter(f=>f.name.toLowerCase().includes(filter.toLowerCase())).map(f=>
              <option value={f.id} key={f.id}>{f.name} · v{f.number}</option>)}
          </Select></label>}
        <label>Use as<Select name="role"><option>Document</option><option>Screenshot</option></Select></label>
        {task.error&&<p role="alert">{task.error}</p>}
        <Button disabled={!docs.data||task.busy}>Link revision</Button>
      </form>}
  </details>
}
