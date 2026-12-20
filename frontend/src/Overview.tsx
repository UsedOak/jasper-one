import { useState, useEffect, useRef, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Search, X, Users, Server, CloudUpload, Files, ScanLine, Target, ArrowUpRight } from 'lucide-react'
import { Button } from './Button'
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
  actions:{urgent:Work[],ready:Work[],waiting:Work[]}
  projects: {
    count: number
    late: number
    attention: number
    due: Due[]
    next: Due[]
    active: { id: string; name: string; status: string; customer__name: string }[]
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

import { FolderKanban } from 'lucide-react'
const actions = [
  ['New Project', '/projects?new=1', FolderKanban],
  ['New Customer', '/customers?new=1', Users],
  ['New Opportunity', '/opportunities?deal=1', Target],
  ['Add Equipment', '/equipment?new=1', Server],
  ['Upload File', '/files?upload=1', CloudUpload],
  ['Open Forms', '/forms', Files],
  ['Scan QR Code', '/equipment?scan=1', ScanLine],
] as const
function Actions() {
  return (
    <div className="shortcuts">
      {actions.map(([name, url, Icon]) => (
        <Button key={url} asChild>
          <Link to={url}>
            <Icon />
            {name}
          </Link>
        </Button>
      ))}
    </div>
  )
}
export function Command({ csrf }: { csrf: string }) {
  const dialog = useRef<HTMLDialogElement>(null),
    input = useRef<HTMLInputElement>(null)
  const [q, set] = useState(''),
    [groups, result] = useState<Group[]>(),
    [error, fail] = useState('')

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
    if (!q.trim()) return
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
  }, [q, csrf])
  function change(value: string) {
    paging.current?.abort()
    load('')
    set(value)
    result(undefined)
    fail('')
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
        onClose={() => change('')}
        onClick={(e) => {
          if ((e.target as HTMLElement).closest('a')) dialog.current?.close()
        }}
        onKeyDown={(e) => {
          const links = Array.from(e.currentTarget.querySelectorAll('a'))
          if (!links.length) return
          if (e.key === 'Enter' && e.target === input.current && q.trim()) {
            e.preventDefault()
            links[0].click()
          }
          if (['ArrowDown', 'ArrowUp'].includes(e.key)) {
            e.preventDefault()
            const i =
              links.indexOf(document.activeElement as HTMLAnchorElement) + (e.key === 'ArrowDown' ? 1 : -1)
            if (i < 0 || i >= links.length) input.current?.focus()
            else links[i].focus()
          }
        }}
      >
        <header>
          <Search />
          <input
            ref={input}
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
        {!q.trim() ? (
          <>
            <h2>Quick actions</h2>
            <Actions />
          </>
        ) : error ? (
          <p role="alert">{error}</p>
        ) : !groups ? (
          <p role="status">Searching…</p>
        ) : !groups.length ? (
          <p role="status">No matches. Try another name or identifier.</p>
        ) : (
          groups.map((g) => (
            <section key={g.category}>
              <h2>{g.category}</h2>
              {g.items.map((r) => (
                <Link className="opRow" key={r.id} to={r.url}>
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
export function Dashboard({ data: d, activity=true }: { data: Data, activity?:boolean }) {
  const s = d.sales
  return (
    <div className="overview">
      <p className="eyebrow">Workspace</p>
      <h1>Overview</h1>
      <Actions />
      <div className="salesBoard">
        <section className="panel attention">
          <h2>Action required</h2><WorkLinks items={d.actions?.urgent} label="Priority work"/>
          {d.verification?.map(g=><Link key={g.id} className="opRow" to={"/customers/"+g.customer+"?tab=opportunities#"+g.id}><span><b>{g.state}</b><small>{g.name} · Website</small></span><ArrowUpRight/></Link>)}
          {d.service?.map(t=><Link key={t.id} className="opRow" to={"/service/"+t.id}><span><b>{t.title}</b><small>{t.code} · Service attention</small></span><ArrowUpRight/></Link>)}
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
          <p>{s.due} follow-ups due through today</p>
          <FollowRows rows={s.actions} today={d.today} />
          {!s.due && <small>No overdue or current follow-ups.</small>}
          {s.due > 6 && (
            <Link className="opRow" to="/opportunities">
              View pipeline by follow-up date <ArrowUpRight />
            </Link>
          )}
        </section>
        <section className="panel sales">
          <h2>Active sales pipeline</h2>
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
              {stage}
              <b>{n}</b>
            </Link>
          ))}
          <Button asChild>
            <Link to="/opportunities">
              Full pipeline <ArrowUpRight />
            </Link>
          </Button>
        </section>
        <section className="panel">
          <WorkLinks items={d.actions?.ready} label="Next project actions"/><WorkLinks items={d.actions?.waiting} label="Waiting or blocked"/><h2>Active projects · {d.projects.count}</h2>
          {d.projects.active.map((p) => (
            <Link className="opRow" key={p.id} to={'/projects/' + p.id}>
              <span>
                {p.name}
                <small>{p.customer__name}</small>
              </span>
              <strong>{p.status}</strong>
            </Link>
          ))}
          <Link className="opRow" to="/projects">
            All projects <ArrowUpRight />
          </Link>
          <h2>Upcoming milestones</h2>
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
          <h2 className="mt-5">Upcoming follow-ups</h2>
          <FollowRows rows={s.upcoming} today={d.today} />
          {!s.upcoming.length && <small>No future follow-ups scheduled.</small>}
          <Link className="opRow" to="/opportunities">
            All opportunities <ArrowUpRight />
          </Link>
        </section>
        <section className="panel">
          <h2>Relationships</h2>
          {Object.entries(d.customers).map(([key, n]) => (
            <Link key={key} className="opRow" to={'/customers?status=' + encodeURIComponent(key)}>
              <span className={key === 'Do Not Engage' ? 'dangerText' : ''}>{key}</span>
              <b>{n}</b>
            </Link>
          ))}
          {!Object.keys(d.customers).length && <p>No customers yet.</p>}
        </section>
        {activity&&<section className="panel">
          <h2>Recent activity</h2>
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
        </section>}
      </div>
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
}: {
  items: readonly T[]
  current: T
  choose: (v: T) => void
  titles: Record<T, string>
}) {
  return (
    <div className="tabs" role="group" aria-label="Record sections">
      {items.map((k) => (
        <Button key={k} aria-pressed={current === k} onClick={() => choose(k)}>
          {titles[k]}
        </Button>
      ))}
    </div>
  )
}
