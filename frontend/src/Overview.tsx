import { useState, useEffect, useRef, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Search, X, Users, Server, CloudUpload, Files, ScanLine, ArrowUpRight } from 'lucide-react'
import { Button } from './Button'
import './overview.css'

type Group = {
  category: string
  more: boolean
  items: { why: string; id: string; name: string; url: string; context: string; status: string }[]
}
export type Data = {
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

const actions = [
  ['New Customer', '/customers?new=1', Users],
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
                  <strong className={r.status.includes('Do Not Engage') ? 'dangerText' : ''}>{r.status}</strong>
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
function size(n: number) {
  const i = Math.min(4, Math.floor(Math.log(Math.max(n, 1)) / Math.log(1024)))
  return +(n / 1024 ** i).toFixed(1) + ' ' + ['B', 'KB', 'MB', 'GB', 'TB'][i]
}
export function Dashboard({ data: d }: { data: Data }) {
  return (
    <div className="overview">
      <p className="eyebrow">Workspace</p>
      <h1>Overview</h1>
      <Actions />
      <div className="opGrid">
        {(
          [
            [
              'Current customers',
              Object.entries(d.customers).reduce((a, [k, b]) => a + (k === 'Archived' ? 0 : b), 0),
              '/customers',
            ],
            ['Active equipment', d.equipment, '/equipment'],
            ['Active files & forms', d.fileCount, '/files'],
          ] as const
        ).map(([name, n, url]) => (
          <Link className="panel tally" key={url} to={url}>
            <span>{name}</span>
            <ArrowUpRight />
            <b>{n}</b>
          </Link>
        ))}
      </div>
      <div className="opGrid pair">
        <section className="panel">
          <h2>Needs attention</h2>
          <p>Warranties within warning period · {d.dueCount}</p>
          {d.due.map((w, i) => (
            <Link className="opRow" key={i} to={'/equipment/' + w.id}>
              <span>
                <b>{w.name}</b>
                <small>
                  {w.customer} · {w.kind}
                  {w.status === 'Do Not Engage' && <strong className="dangerText"> · Do Not Engage</strong>}
                </small>
              </span>
              <strong>
                {w.days ? w.days + 'd' : 'Today'}
                <small>{w.expires}</small>
              </strong>
            </Link>
          ))}
          {!d.dueCount && <small>No upcoming expirations in the configured windows.</small>}
          {d.dueCount > 8 && <small>Showing the next eight expirations.</small>}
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
        <section className="panel">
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
        </section>
        <section className="panel">
          <h2>System</h2>
          <p>PostgreSQL {d.database} · Connected</p>
          <p>{size(d.bytes)} in unique file objects</p>
          <p>{d.free === null ? 'Free space unavailable' : size(d.free) + ' free on storage volume'}</p>
          <Button asChild>
            <Link to="/system">
              System details <ArrowUpRight />
            </Link>
          </Button>
        </section>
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
