import {useWebsiteDraft} from './useWebsiteDraft'
import {Tile,Cover} from './Identity'
import {LayoutGroup,motion} from 'motion/react'
import {Indicator} from './Experience'
import { useId,useState, useEffect, useRef, type ReactNode } from 'react'
import { Link,useLocation } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { Search, X, Users, Server, CloudUpload, Files, ScanLine, Target, ArrowUpRight } from 'lucide-react'
import { Button } from './Button'
import { accountRequest, type Account, type Session } from './Accounts'
import {
  LayoutEditor,
  storedDashboard,
  defaultDashboard,
  type DashboardPreference,
  type WidgetKey,
} from './DashboardSettings'
import type { ActionCenter, AlertRow, CenterRow } from './Alerts'
import './overview.css'

type Follow = {
  id: string
  customer: string
  client: string
  name: string
  status: string
  stage: string
  date: string
  next: string
}
type Group = {
  category: string
  more: boolean
  items: { why: string; id: string; name: string; url: string; context: string; status: string }[]
}
type Due = {
  id: string
  name: string
  expected: string
  project_id: string
  project__name: string
  project__customer__status: string
}
import {WorkLinks,type Work} from './Workflows'
export type Data = {
  verification?:{id:string,customer:string,name:string,state:string}[]
  service:{id:string,code:string,title:string}[]
  alerts?: AlertRow[]
  alertCount?: number
  actionCenter?: ActionCenter
  actions:{urgent:Work[],ready:Work[],waiting:Work[]}
  projects: {
    count: number
    late: number
    attention: number
    due: Due[]
    next: Due[]
    active: { done:number|null; total:number|null; next?:string; restricted?:boolean; id: string; name: string; status: string; customer__name: string }[]
  }
  today: string
  sales: {
    count: number
    value: string | null
    estimated: number
    due: number
    stages: Record<string, number>
    actions: Follow[]
    upcoming: Follow[]
  }
  version: string
  build: string
  database: string
  mode: string
  events: number
  customers: Record<string, number>
  equipment: number
  fileCount: number
  bytes: number
  free: number | null
  dueCount: number
  due: {
    id: string
    name: string
    customer: string
    status: string
    kind: string
    days: number
    expires: string
  }[]
  recent: { id: string; action: string; at: string; customer: string; url: string }[]
}

const catalog={
  customer:['New Customer','/customers?new=1'],
  opportunity:['New Opportunity','/opportunities?deal=1'],
  project:['New Project','/projects?new=1'],
  service:['New Service Request','/service/new'],
  upload:['Upload File','/files?upload=1'],
  scan:['Scan QR Code','/equipment?scan=1'],
  note:['Quick Note','/service?quick=1'],
  equipment:['Add Equipment','/equipment?new=1'],
  forms:['Open Forms','/forms'],
} as const
type Shortcut=keyof typeof catalog
const dashboard:Shortcut[]=['project','customer','opportunity','equipment','upload','forms','scan']
const commands:Shortcut[]=['customer','opportunity','project','service','upload','scan','note']
const searchable:Shortcut[]=['forms','equipment']
function Actions({command=false,query=''}:{command?:boolean,query?:string}){
  const cache=useQueryClient()
  const route=useLocation()
  const [,area,id]=route.pathname.split('/')
  const params=new URLSearchParams(route.search)
  function read<T extends {id:string}>(key:string){
    const state=cache.getQueryState<T>([key,id])
    return state?.status==='success'&&!state.isInvalidated&&state.data?.id===id?state.data:undefined
  }
  type Customer={id:string,name:string,status:string,locations?:{id:string,name:string,archived:boolean}[]}
  const site=command&&area==='websites'&&id?read<{id:string,customer:Customer,domain:string}>('managedSite'):undefined
  const customer=command&&area==='customers'&&id?read<Customer>('customer'):site?.customer
  const place=params.get('tab')==='locations'?route.hash.slice(1):params.get('tab')==='files'?params.get('location'):null
  const location=customer?.locations?.find(x=>!x.archived&&x.id===place)
  const service=command&&area==='service'&&id?read<{id:string,kind:string,restriction:string,archived:boolean,title:string}>('service'):undefined
  const blocked=customer&&['Archived','Do Not Engage'].includes(customer.status)
  const urls:Partial<Record<Shortcut,string>>={}
  if(customer&&!blocked){
    const target='customer='+customer.id
    urls.project='/projects?new=1&'+target+(site?'&site='+site.id:'')
    urls.opportunity='/customers/'+customer.id+'?create=1'
    urls.service='/service/new?'+target
    urls.upload='/customers/'+customer.id+'?tab=files&upload=1'+(location?'&location='+location.id:'')
    urls.note='/service?quick=1&'+target
  }
  if(service&&!service.restriction&&!service.archived&&['ticket','order'].includes(service.kind))urls.note='/service/'+id+'?note=1'
  const items=query?searchable.filter(k=>catalog[k][0].toLowerCase().includes(query.toLowerCase())):command?commands:dashboard
  if(!items.length)return null
  return <>
    {!query&&service&&urls.note&&<p>Quick note · {service.title}</p>}
    {!query&&customer&&<p>{customer.name}{site&&' · '+site.domain}{location&&' · '+location.name}{blocked&&' · '+customer.status}</p>}
    <div className="shortcuts">{items.map(key=>{
      if(blocked&&['project','opportunity','service','upload','note'].includes(key))return null
      const [name,base]=catalog[key]
      return <Button key={key} asChild><Link to={urls[key]||base}><Tile of={base} size={30}/>{name}</Link></Button>
    })}</div>
  </>
}
export function Command({ csrf }: { csrf: string }) {
  const [opened,show]=useState(false)
  const dialog = useRef<HTMLDialogElement>(null),
    input = useRef<HTMLInputElement>(null)
  const [q, set] = useState(''),
    [groups, result] = useState<Group[]>(),
    [error, fail] = useState('')

  const [composing,compose]=useState(false)
  const [highlight,mark]=useState(-1)
  const paging = useRef<AbortController | null>(null)
  const [loading, load] = useState('')
  async function more(group: Group) {
    const ctrl = new AbortController()
    paging.current = ctrl
    load(group.category)
    try {
      const res = await fetch('/api/search', {
        method: 'POST',
        headers: { 'X-CSRFToken': csrf, 'Content-Type': 'application/json' },
        body: JSON.stringify({ q, category: group.category, offset: group.items.length }),
        signal: AbortSignal.any([ctrl.signal, AbortSignal.timeout(12000)]),
      })
      if (!res.ok) throw Error()
      const [next]: Group[] = await res.json()
      if (!ctrl.signal.aborted)
        result((old) =>
          old?.map((g) =>
            g !== group ? g : { ...g, more: !!next?.more, items: [...g.items, ...(next?.items || [])] },
          ),
        )
    } catch {
      if (!ctrl.signal.aborted) fail('Could not load more results. Search again.')
    } finally {
      if (!ctrl.signal.aborted) load('')
    }
  }
  function launch() {
    if (document.querySelector('dialog[open]')) return
    const bounds=dialog.current?.previousElementSibling?.getBoundingClientRect()
    if(bounds&&dialog.current)dialog.current.style.setProperty('--trigger',bounds.x+bounds.width/2+'px')
    show(true)
    dialog.current?.showModal()
    input.current?.focus()
  }
  useEffect(() => {
    function hotkey(e: KeyboardEvent) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        launch()
      }
    }
    window.addEventListener('keydown', hotkey)
    return () => window.removeEventListener('keydown', hotkey)
  }, [])
  useEffect(() => {
    if (composing||!q.trim()) return
    const controller = new AbortController()
    const timer = setTimeout(async () => {
      try {
        const res = await fetch('/api/search', {
          method: 'POST',
          cache: 'no-store',
          headers: { 'X-CSRFToken': csrf, 'Content-Type': 'application/json' },
          body: JSON.stringify({ q }),
          signal: AbortSignal.any([controller.signal, AbortSignal.timeout(12000)]),
        })
        if (res.status === 403) {
          if (!controller.signal.aborted) fail('Access denied. Sign in again.')
          return
        }
        if (!res.ok) throw Error()
        const data = await res.json()
        if (!controller.signal.aborted) result(data)
      } catch {
        if (!controller.signal.aborted) fail('Search unavailable. Check your connection and try again.')
      }
    }, 180)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [q, csrf, composing])
  function change(value: string) {
    mark(-1)
    paging.current?.abort()
    load('')
    set(value)
    result(undefined)
    fail('')
  }
  function rememberRecent(category: string, id: string) {
    void fetch('/api/search/library', {
      method: 'POST',
      keepalive: true,
      headers: { 'X-CSRFToken': csrf, 'Content-Type': 'application/json' },
      body: JSON.stringify({ action: 'recent', category, id }),
    }).catch(() => {})
  }
  return (
    <>
      <Button className="launch" aria-label="Search Jasper One" onClick={launch}>
        <Search />
        Search <kbd>⌘ / Ctrl K</kbd>
      </Button>
      <dialog
        ref={dialog}
        className="command"
        aria-label="Command center"
        onClose={() => {show(false);compose(false);change('')}}
        onClick={(e) => {
          if ((e.target as HTMLElement).closest('a')) dialog.current?.close()
        }}
        onKeyDown={(e) => {
          if(e.nativeEvent.isComposing||composing)return
          if(e.key==='Escape'){e.preventDefault();e.currentTarget.close();return}
          const links = Array.from(e.currentTarget.querySelectorAll('a'))
          if (!links.length) return
          if (e.key === 'Enter' && e.target === input.current && q.trim()) {
            e.preventDefault()
            const link=links[highlight]||links[0]
            if(e.metaKey||e.ctrlKey)window.open(link.href,'_blank','noopener')
            else link.click()
          }
          if (['ArrowDown', 'ArrowUp'].includes(e.key)) {
            e.preventDefault()
            if(q.trim()&&e.target===input.current){
              const i=e.key==='ArrowDown'?Math.min(links.length-1,highlight+1):Math.max(-1,highlight-1)
              mark(i)
              links[i]?.scrollIntoView({block:'nearest'})
              return
            }
            const i =
              links.indexOf(document.activeElement as HTMLAnchorElement) + (e.key === 'ArrowDown' ? 1 : -1)
            if (i < 0 || i >= links.length) input.current?.focus()
            else links[i].focus()
          }
        }}
      >
        <h2>Search</h2>
        <span className="sr-only" role="status">{dialog.current?.querySelectorAll('a')[highlight]?.textContent}</span>
        <header>
          <Search />
          <input
            ref={input}
            onCompositionStart={()=>compose(true)} onCompositionEnd={()=>compose(false)}
            aria-label="Search records"
            type="search"
            maxLength={512}
            autoComplete="off"
            value={q}
            placeholder="Name, serial, QR or reference"
            onChange={(e) => change(e.target.value)}
          />
          <Button aria-label="Close search" onClick={() => dialog.current?.close()}>
            <X />
          </Button>
        </header>
        {q.trim()&&!composing&&<Actions command query={q.trim()}/>}
        {!q.trim() ? (
          <>
            <h2>Quick actions</h2>
            {opened&&<Actions command />}
            <Link className="commandAll" to="/search">
              Open full search with filters, saved searches and bookmarks
            </Link>
          </>
        ) : error ? (
          <p className="moduleHead" role="alert"><X aria-hidden/>{error}</p>
        ) : !groups ? (
          <p className="moduleHead" role="status"><Tile of="/search" size={30}/>Searching…</p>
        ) : !groups.length ? (
          <p role="status" className="moduleHead"><Tile of="/search"/>No matches. Try another name or identifier.</p>
        ) : (
          groups.map((g,gi) => (
            <section key={g.category}>
              <h2>{g.category}</h2>
              {g.items.map((r,ri) => (
                <Link
                  className="opRow commandResult"
                  key={r.id}
                  to={r.url}
                  onClick={() => rememberRecent(g.category, r.id)}
                >
                  {highlight===groups.slice(0,gi).reduce((n,x)=>n+x.items.length,0)+ri&&<motion.span aria-hidden className="track" layoutId="commandSelection"/>}
                  <Tile of={r.url}/>
                  <span>
                    <b>{r.name}</b>
                    <small>{r.context}</small>
                    {r.why && !r.why.endsWith(': ' + r.name) && <small className="why">{r.why}</small>}
                  </span>
                  <strong className={r.status.includes('Do Not Engage') ? 'dangerText' : ''}>
                    {r.status}
                  </strong>
                </Link>
              ))}
              {g.more && (
                <Button disabled={!!loading} onClick={() => more(g)}>
                  {loading === g.category ? 'Loading…' : 'More ' + g.category}
                </Button>
              )}
            </section>
          ))
        )}
      </dialog>
    </>
  )
}
function FollowRows({ rows, today }: { rows: Follow[]; today: string }) {
  return (
    <>
      {rows.map((r) => (
        <Link
          key={r.id}
          className="opRow followRow"
          to={'/customers/' + r.customer + '?tab=opportunities#' + r.id}
        >
          <span>
            <b>{r.name}</b>
            <small>
              {r.client} · {r.stage}
            </small>
            {r.status === 'Do Not Engage' && (
              <strong className="dangerText">Do Not Engage · Review only</strong>
            )}
            <span>{r.next || 'No next step recorded'}</span>
          </span>
          <strong className={r.date < today ? 'dangerText' : ''}>
            {r.date < today ? 'Overdue' : r.date === today ? 'Due today' : 'Upcoming'}
            <small>{r.date}</small>
          </strong>
        </Link>
      ))}
    </>
  )
}
function actionFacts(row: CenterRow) {
  const extra = row.urgency
    .replace(`${row.priority} priority`, '')
    .replace(/^ · | · $/g, '')
    .replace(/ ·  · /g, ' · ')
  return [row.reference, `${row.priority} priority`, extra, row.reason].filter(Boolean).join(' · ')
}

function ActionRow({ row }: { row: CenterRow }) {
  const next = row.nextAction
  const facts = actionFacts(row)
  const body = (
    <>
      <span>
        <b>{row.summary}</b>
        <small>{facts}</small>
        {next?.url ? (
          <small className="nextStep">Next: {next.label || 'Open next action'}</small>
        ) : (
          <small className="whyBlocked">
            {next?.reason || row.reason || 'No permitted action is available.'}
          </small>
        )}
      </span>
      {row.deadline && (
        <strong className={row.urgency.includes('Overdue') ? 'dangerText' : ''}>
          {row.timing}
          <small>{row.deadline.slice(0, 10)}</small>
        </strong>
      )}
    </>
  )
  return next?.url ? (
    <Link data-lane={row.lane} data-urgent={row.urgency.includes("Overdue")} className="opRow actionRow" to={next.url}>
      {body}
    </Link>
  ) : (
    <div data-lane={row.lane} data-urgent={row.urgency.includes("Overdue")} className="opRow actionRow">{body}</div>
  )
}

export function Dashboard({ data: d, session }: { data: Data; session: Session }) {
  const s = d.sales
  const center = d.actionCenter
  // The overview also includes a preview of the same alerts grouped below.
  const grouped = new Set(center
    ? [...center.actionable, ...center.waiting, ...center.blocked].map(row => row.key)
    : [])
  const alerts = (d.alerts || []).filter(row => !grouped.has(row.key))
  const account = session.account
  const view = account.dashboard
  const cache = useQueryClient()
  const [editing, setEditing] = useState(false)
  const [layout, setLayout] = useState<DashboardPreference>(account.dashboard)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [base,setBase]=useState(account)
  const [revision,resetEditor]=useState(0)
  const changed=JSON.stringify(storedDashboard(layout))!==JSON.stringify(storedDashboard(base.dashboard))
  useWebsiteDraft(editing&&changed,true)
  useEffect(() => {
    if(!editing||!changed){
      setLayout(account.dashboard)
      setBase(account)
    }
  }, [account,editing,changed])

  function toggleEditor() {
    if (editing) setLayout(account.dashboard)
    setError('')
    setNotice('')
    setEditing(!editing)
  }

  async function saveLayout() {
    if(busy)return
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const body = new FormData()
      body.set('version', String(base.version))
      body.set('display', account.display)
      body.set('email', account.email)
      body.set('theme', account.theme)
      body.set('landing', account.landing)
      body.set('dashboard', JSON.stringify(storedDashboard(layout)))
      const updated = await accountRequest<Account>('profile', session.csrf, body)
      cache.setQueryData(['session'], {...session, account: updated})
      setBase(updated)
      resetEditor(i=>i+1)
      setNotice('Layout saved.')
    } catch (ex) {
      setError('Layout unsaved. '+(ex as Error).message)
      void cache.invalidateQueries({queryKey:['session']})
    } finally {
      setBusy(false)
    }
  }

  const lanes=center?[center.actionable,center.waiting,center.blocked]:[]
  const actionPanel = (
    <section key="actions" className="panel actionPrimary">
      <h2 className="moduleHead"><Tile of="/overview"/>Action required
        {lanes.some(items=>items.length>0)&&<span aria-hidden className="laneBars">
          {lanes.map((items,i)=><i key={i} style={{width:100*items.length/Math.max(1,...lanes.map(l=>l.length))+'%'}}/>)}
        </span>}
      </h2>
      {alerts.length > 0 && <h3>Required alerts</h3>}
      {alerts.map((alert) => <ActionRow key={alert.key} row={alert} />)}
      {center ? (
        <>
          {!alerts.length && !center.actionable.length && !center.waiting.length && !center.blocked.length &&
            <Link className="openSky" to="/work"><Cover scene="sea"/><span>No urgent or overdue work.<strong>Open Work →</strong></span></Link>}
          {center.actionable.length > 0 && <>
            <h3>Actionable now · {center.actionable.length}</h3>
            {center.actionable.map((row) => <ActionRow key={row.key} row={row} />)}
          </>}
          {center.waiting.length > 0 && <>
            <h3>Waiting · {center.waiting.length}</h3>
            {center.waiting.map((row) => <ActionRow key={row.key} row={row} />)}
          </>}
          {center.blocked.length > 0 && <>
            <h3>Blocked or held · {center.blocked.length}</h3>
            {center.blocked.map((row) => <ActionRow key={row.key} row={row} />)}
          </>}
        </>
      ) : (
        <WorkLinks items={d.actions?.urgent} label="Priority work" />
      )}
    </section>
  )
  const salesPanel = (
    <section key="opportunities" className="panel sales">
      <h2 className="moduleHead"><Tile of="/opportunities"/>Active sales pipeline</h2>
      <h3>Follow-ups due through today</h3>
      <FollowRows rows={s.actions} today={d.today} />
      {!s.due && <small>No overdue or current follow-ups.</small>}
      {s.due > 6 && (
        <Link className="opRow" to="/opportunities">
          View pipeline by follow-up date <ArrowUpRight />
        </Link>
      )}
      <div className="figures">
        <div>
          Open opportunities<b>{s.count}</b>
        </div>
        <div>
          Estimated value · USD
          <b>
            {s.value === null
              ? 'No estimates'
              : new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(
                  Number(s.value),
                )}
          </b>
        </div>
      </div>
      <small>
        Potential business based on {s.estimated} estimates. Excludes converted, lost and deferred
        opportunities.
      </small>
      {Object.entries(s.stages).map(([stage, n]) => (
        <Link className="opRow" key={stage} to={'/opportunities?stage=' + encodeURIComponent(stage)}>
          <span className="stageBar"><span style={{width:100*n/Math.max(1,...Object.values(s.stages))+'%'}}/>{stage}</span>
          <b>{n}</b>
        </Link>
      ))}
      <Button asChild>
        <Link to="/opportunities">
          Full pipeline <ArrowUpRight />
        </Link>
      </Button>
    </section>
  )
  const projectPanel = (
    <section key="projects" className="panel">
      <h2 className="moduleHead"><Tile of="/projects"/>Active project work</h2>
      <p>
        {d.projects.late} overdue milestones · {d.projects.attention} projects due for review
      </p>
      {d.projects.due.map((m) => (
        <Link className="opRow" key={m.id} to={'/projects/' + m.project_id}>
          <span>
            <b>{m.name}</b>
            <small>
              {m.project__name} · {m.project__customer__status}
            </small>
          </span>
          <strong className="dangerText">
            {m.expected < d.today ? 'Overdue' : 'Today'}
            <small>{m.expected}</small>
          </strong>
        </Link>
      ))}
      <WorkLinks items={d.actions?.ready} label="Next project actions" />
      <h3>Active projects · {d.projects.count}</h3>
      {d.projects.active.map((p) => (
        <Link className="opRow" key={p.id} to={'/projects/' + p.id}>
          <div className="workView"><Cover seed={p.id}/></div>
          <span style={{flex:1}}>
            {p.name}
            <small>{p.customer__name}</small>
            {p.restricted&&<small className="dangerText">Do Not Engage · Review only</small>}
            {p.total!==null&&p.total>0&&<small>{p.done} of {p.total} complete {p.next&&'· Next · '+p.next}</small>}
          </span>
          <strong>{p.status}</strong>
        </Link>
      ))}
      <Link className="opRow" to="/projects">
        All projects <ArrowUpRight />
      </Link>
    </section>
  )
  const upcomingPanel = (
    <section key="upcoming" className="panel commitmentRail">
      <h2 className="moduleHead"><Tile of="/workflows"/>Upcoming commitments</h2>
      <h3>Upcoming milestones</h3>
      {d.projects.next.map((m) => (
        <Link className="opRow" key={m.id} to={'/projects/' + m.project_id}>
          <span>
            {m.name}
            <small>{m.project__name}</small>
          </span>
          <strong>{m.expected}</strong>
        </Link>
      ))}
      {!d.projects.next.length && <small>No scheduled milestones.</small>}
      <h3>Upcoming follow-ups</h3>
      <FollowRows rows={s.upcoming} today={d.today} />
      {!s.upcoming.length && <small>No future follow-ups scheduled.</small>}
      <Link className="opRow" to="/opportunities">
        All opportunities <ArrowUpRight />
      </Link>
    </section>
  )
  const relationshipsPanel = (
    <section key="relationships" className="panel">
      <h2 className="moduleHead"><Tile of="/customers"/>Relationships</h2>
      {Object.entries(d.customers).map(([key, n]) => (
        <Link key={key} className="opRow" to={'/customers?status=' + encodeURIComponent(key)}>
          <span className={key === 'Do Not Engage' ? 'dangerText' : ''}>{key}</span>
          <b>{n}</b>
        </Link>
      ))}
      {!Object.keys(d.customers).length && <p>No customers yet.</p>}
    </section>
  )
  const equipmentPanel = (
    <section key="equipment" className="panel">
      <h2 className="moduleHead"><Tile of="/equipment"/>Equipment and warranty</h2>
      <p>
        {d.equipment} active equipment · {d.dueCount} warranties due
      </p>
      {d.due.slice(0, 5).map((w) => (
        <Link className="opRow" key={w.id} to={'/equipment/' + w.id}>
          <span>
            <b>{w.name}</b>
            <small>
              {w.customer} · {w.kind} warranty
            </small>
          </span>
          <strong className={w.days <= 7 ? 'dangerText' : ''}>
            {w.days} days
            <small>{w.expires}</small>
          </strong>
        </Link>
      ))}
      {!d.dueCount && <small>No warranties due soon.</small>}
      <Link className="opRow" to="/equipment">
        All equipment <ArrowUpRight />
      </Link>
    </section>
  )
  const activityPanel = (
    <section key="activity" className="panel">
      <h2 className="moduleHead"><Tile of="/notifications"/>Recent activity</h2>
      {d.recent.map((r) => (
        <Link key={r.id} className="opRow" to={r.url}>
          <span>
            <b>{r.action[0].toUpperCase() + r.action.slice(1).replace(/[._]/g, ' ')}</b>
            <small>{r.customer}</small>
          </span>
          <small>
            {new Date(r.at).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })}
          </small>
        </Link>
      ))}
      {!d.recent.length && <p>No business events recorded yet.</p>}
    </section>
  )

  const shortcuts = (
    <div key="shortcuts" className="overviewTools">
      <Actions />
      {view.favorites.length > 0 && (
        <nav className="favorites" onPointerMove={e=>{
          if(e.pointerType!=='mouse')return
          for(const a of e.currentTarget.querySelectorAll('a')){
            const rect=a.getBoundingClientRect()
            a.style.setProperty('--grow',String(1+.18*Math.max(0,1-Math.abs(e.clientX-rect.left-rect.width/2)/235)))
          }
        }} onPointerLeave={e=>e.currentTarget.querySelectorAll('a').forEach(a=>a.style.removeProperty('--grow'))} aria-label="Favorite destinations">
          {view.favorites.map((favorite) => (
            <Button key={favorite.key} asChild>
              <Link to={favorite.url}><Tile of={favorite.url}/>{favorite.label}</Link>
            </Button>
          ))}
        </nav>
      )}
      <div className="layoutBar">
        <Button type="button" disabled={busy} aria-expanded={editing} aria-controls="layout-panel" onClick={toggleEditor}>
          {editing ? 'Close layout editor' : 'Customize layout'}
        </Button>
      </div>
      {editing && (
        <section id="layout-panel" className="panel layoutPanel" aria-label="Customize layout">
          <h2>Customize layout</h2>
          <p>Changes apply to your account only. Required alerts stay outside this layout.</p>
          {changed&&<strong>Unsaved changes</strong>}
          <fieldset disabled={busy}>
            <LayoutEditor key={revision} value={layout} destinations={account.destinations || []}
              onChange={value=>{setLayout(value);setNotice('')}} />
          </fieldset>
          {base.version!==account.version&&changed&&<p role="alert">Profile changed. Review current preferences before saving.
            <Button onClick={()=>setBase(account)}>Keep draft with updated profile</Button>
          </p>}
          {error && <p role="alert">{error}</p>}
          {notice && <p role="status">{notice}</p>}
          <div className="layoutActions">
            <Button
              type="button"
              disabled={busy}
              onClick={() => {
                resetEditor(i=>i+1)
                setLayout(defaultDashboard(account.dashboard))
                setNotice('')
              }}
            >
              Reset to defaults
            </Button>
            <Button type="button" disabled={busy} onClick={toggleEditor}>Cancel</Button>
            <Button type="button" variant="primary" pending={busy} disabled={base.version!==account.version} onClick={saveLayout}>
              Save layout
            </Button>
          </div>
        </section>
      )}
    </div>
  )
  const visibleWidgets = view.widgets.filter((w) => w.visible || w.key === 'actions')
  const showActivity = visibleWidgets.some((w) => w.key === 'activity')
  const panels: ReactNode[] = []
  const panelFor: Record<WidgetKey, ReactNode> = {
    actions: actionPanel,
    opportunities: salesPanel,
    projects: projectPanel,
    upcoming: upcomingPanel,
    relationships: relationshipsPanel,
    activity: activityPanel,
  }
  for (const widget of visibleWidgets) {
    if (widget.key === 'activity' && showActivity) panels.push(equipmentPanel)
    panels.push(panelFor[widget.key])
    if (widget.key === 'actions') panels.push(shortcuts)
  }
  if (!showActivity) panels.push(equipmentPanel)

  return (
    <div className={'overview density-' + view.density}>
      <p className="eyebrow">Workspace</p>
      <h1>Overview</h1>
      <div className="actionBoard">{panels}</div>
    </div>
  )
}

export function RecordHeader({
  style,
  art,
  reference,
  title,
  children,
  actions,
}: {
  style: string
  art: ReactNode
  reference: string
  title: string
  children: ReactNode
  actions?: ReactNode
}) {
  return (
    <section className={'panel ' + style}>
      {art}
      <div>
        <p className="eyebrow">{reference}</p>
        <h1>{title}</h1>
        {children}
      </div>
      {actions && <div className="profileActions">{actions}</div>}
    </section>
  )
}
export function RecordTabs<T extends string>({
  items,
  current,
  choose,
  titles,
  primary,
}: {
  primary?: readonly T[]
  items: readonly T[]
  current: T
  choose: (v: T) => void
  titles: Record<T, string>
}) {
  const [expanded, setExpanded] = useState(false)
  return (
    <LayoutGroup id={useId()}>
    <div className="tabs" role="group" aria-label="Record sections"
      onKeyDown={event=>{
        const buttons=Array.from(event.currentTarget.querySelectorAll<HTMLButtonElement>('button[aria-pressed]')).filter(el=>el.offsetWidth)
        const i=buttons.indexOf(event.target as HTMLButtonElement)
        if(i<0)return
        const next=({ArrowRight:i+1,ArrowLeft:i-1,Home:0,End:buttons.length-1} as Record<string,number>)[event.key]
        if(next===undefined)return
        event.preventDefault()
        buttons[(next+buttons.length)%buttons.length].focus()
      }}>
      {items.map((k) => (
        <Button key={k} aria-pressed={current === k} tabIndex={current===k?0:-1}
          data-secondary={primary && !expanded && current !== k && !primary.includes(k) || undefined}
          onClick={() => {setExpanded(false); choose(k)}}>
          {titles[k]}{current===k&&<Indicator/>}
        </Button>
      ))}
      {primary && <Button data-more-sections aria-expanded={expanded} onClick={() => setExpanded(!expanded)}>
        {expanded ? 'Fewer sections' : 'More sections'}
      </Button>}
    </div></LayoutGroup>
  )
}
