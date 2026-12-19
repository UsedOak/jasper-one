import { useEffect, useMemo, useState, useRef, type FormEvent, type RefObject } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { ArrowLeft, ChevronRight, Plus, Clock3, ShieldCheck } from 'lucide-react'
import {
  RelationshipPicker,
  customerSearch,
  customerLabel,
  type CustomerOption,
  Select,
} from './Selection'
import { Button } from './Button'
import './service.css'

type Row = {
  id: string
  kind: string
  code: string
  title: string
  customer: string | null
  customerId: string | null
  version: number
  priority: string
  status: string
  archived: boolean
  restriction: string
  owner: string
  source: string
  due?: string
  waiting?: string
}
type Entry = {
  actor: string
  action: string
  status: string
  at: string
  reason: string
  version: number
  scope: string
}
type Detail = Row & {
  requester: string
  description: string
  deadline: string
  timing: string
  revision: number
  choices: string[]
  parent?: Row
  linked: Row[]
  history: Entry[]
  details: { category?: string; impact?: string; email?: string; lastReason?: string }
  matches?: { id: string; name: string; status: string }[]
}
type Listing = { counts: Record<string, number>; rows: Row[] }
const date = (s: string) =>
  new Date(s).toLocaleString('en-US', {
    timeZone: 'America/New_York',
    dateStyle: 'medium',
    timeStyle: 'short',
  }) + ' ET'
async function load<T>(query: string, signal: AbortSignal): Promise<T> {
  const response = await fetch('/api/service?' + query, { signal, cache: 'no-store' })
  if (!response.ok)
    throw Error(
      response.status === 403 ? 'Access denied. Check your session.' : 'Could not load service records.',
    )
  return response.json()
}
function Cards({ rows, query }: { rows: Row[]; query: string }) {
  return (
    <div className="svcCards">
      {rows.map((r) => (
        <Link key={r.id} className="panel svcCard" to={'/service/' + r.id + query}>
          <div className="svcLine">
            <strong>{r.code}</strong>
            <span data-priority={r.priority}>{r.priority}</span>
          </div>
          <h2>{r.title}</h2>
          <p>
            {r.customer || 'Customer unmatched'} · {r.owner || 'Unassigned'}
          </p>
          {r.restriction && <b>{r.restriction}</b>}
          {r.waiting && <p>{r.waiting}</p>}
          {r.due && (
            <small>
              <Clock3 />
              {Date.parse(r.due) < Date.now() ? 'Overdue · ' : 'Follow-up · '}
              {date(r.due)}
            </small>
          )}
          <div className="svcLine">
            <b>
              {r.archived ? 'Archived · ' : ''}
              {r.status}
            </b>
            <ChevronRight />
          </div>
        </Link>
      ))}
    </div>
  )
}
type Position = { query: string; y: number }
function Directory({ query, position }: { query: string; position: RefObject<Position | null> }) {
  const [params, setParams] = useSearchParams()
  const queue = params.get('queue') || 'All',
    page = Number(params.get('page') || 1)
  const result = useQuery({
    queryKey: ['service', query],
    queryFn: ({ signal }) => load<Listing>(query.slice(1), signal),
  })
  function filter(key: string, value: string) {
    const next = new URLSearchParams(params)
    next.delete('page')
    if (value) next.set(key, value)
    else next.delete(key)
    setParams(next)
  }
  useEffect(() => {
    if (result.data) {
      if (position.current?.query === query) window.scrollTo(0, position.current.y)
      position.current = null
    }
  }, [query, result.data, position])
  return (
    <>
      <div className="svcLine">
        <h1>Service</h1>
        <Button variant="primary" asChild>
          <Link to={'/service/new' + query}>
            <Plus />
            New ticket
          </Link>
        </Button>
      </div>
      <form
        className="svcSearch"
        onSubmit={(e) => {
          e.preventDefault()
          filter('q', String(new FormData(e.currentTarget).get('q') || ''))
        }}
      >
        <input
          aria-label="Find service records"
          type="search"
          key={params.get('q')}
          defaultValue={params.get('q') || ''}
          name="q"
          placeholder="Issue, customer or reference"
          maxLength={160}
        />
        <Button>Find</Button>
        {query && (
          <Button asChild>
            <Link to="/service">Clear filters</Link>
          </Button>
        )}
      </form>
      {params.has('customer') && <p>Showing records for one customer</p>}
      {result.isError ? (
        <p role="alert">
          {result.error.message} <Button onClick={() => result.refetch()}>Retry</Button>
        </p>
      ) : !result.data ? (
        <p role="status">Loading queues…</p>
      ) : (
        <>
          <div className="svcQueues">
            {Object.entries(result.data.counts).map(([name, count]) => (
              <button key={name} aria-pressed={name === queue} onClick={() => filter('queue', name)}>
                <span>{name}</span>
                <b>{count}</b>
              </button>
            ))}
          </div>
          <div
            onClick={() => {
              position.current = { query, y: window.scrollY }
            }}
          >
            <Cards rows={result.data.rows} query={query} />
          </div>
          {!result.data.rows.length && <p className="panel">No records in this view.</p>}
          {page > 1 && <Button onClick={() => filter('page', String(page - 1))}>Previous</Button>}
          {page * 24 < result.data.counts[queue] && (
            <Button onClick={() => filter('page', String(page + 1))}>Next</Button>
          )}
        </>
      )}
    </>
  )
}
const labels: Record<string, string> = {
  claim: 'Assign to me',
  new: 'Create ticket',
  match: 'Link customer',
  order: 'Create draft order',
  status: 'Change status',
  note: 'Add note',
  revise: 'Revise scope',
  follow: 'Schedule follow-up',
  done: 'Complete follow-up',
  archive: 'Archive',
  restore: 'Restore',
  dismiss: 'Dismiss request',
  convert: 'Create ticket',
  link: 'Link existing ticket',
}
function Editor({
  action,
  row,
  csrf,
  query,
  close,
}: {
  action: string
  row?: Detail
  csrf: string
  query: string
  close: () => void
}) {
  const [key] = useState(() => crypto.randomUUID())
  const [customer, select] = useState<CustomerOption | null>(null)
  const [ticket, pick] = useState<Row | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, fail] = useState('')
  const [conflict, stale] = useState(false)
  const [version] = useState(row?.version)
  const lookup = useMemo(() => customerSearch(csrf), [csrf])
  const tickets = useMemo(
    () => async (q: string, page: number, signal: AbortSignal) => {
      const found = await load<Listing>(
        new URLSearchParams({ q, page: String(page), tickets: '1' }).toString(),
        signal,
      )
      return { items: found.rows, count: found.counts.All }
    },
    [],
  )
  const cache = useQueryClient(),
    navigate = useNavigate()
  async function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (busy || conflict) return
    const fields = Object.fromEntries(new FormData(e.currentTarget))
    setBusy(true)
    fail('')
    try {
      const response = await fetch('/api/service', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
        body: JSON.stringify({
          ...fields,
          action,
          key,
          id: row?.id,
          version,
          customer: customer?.id,
          ticket: ticket?.id,
          ticketVersion: ticket?.version,
        }),
        signal: AbortSignal.timeout(15000),
      })
      const data = await response.json()
      if (!response.ok) {
        stale(response.status === 409)
        throw Error(data.detail || Object.values(data).flat().join(' ') || 'Could not save.')
      }
      cache.setQueryData(['service', data.id], data)
      void cache.invalidateQueries({ queryKey: ['service'] })
      void cache.invalidateQueries({ queryKey: ['overview'] })
      close()
      navigate('/service/' + data.id + query, { replace: !row || row.id === data.id })
    } catch (exc) {
      fail(exc instanceof Error ? exc.message : 'Could not save. Retry.')
    } finally {
      setBusy(false)
    }
  }
  return (
    <form onSubmit={save} className="svcEditor panel">
      <h2>{labels[action]}</h2>
      {action === 'new' && (
        <>
          <label>
            Issue summary
            <input name="title" required maxLength={160} />
          </label>
          <div className="svcPair">
            <label>
              Category (optional)
              <input name="category" maxLength={100} />
            </label>
            <label>
              Impact (optional)
              <input name="impact" maxLength={500} />
            </label>
          </div>
          <div className="svcPair">
            <label>
              Requester (optional)
              <input name="requester" maxLength={150} />
            </label>
            <label>
              Priority
              <Select name="priority" defaultValue="Standard">
                {['Critical', 'High', 'Standard', 'Informational'].map((v) => (
                  <option key={v}>{v}</option>
                ))}
              </Select>
            </label>
          </div>
        </>
      )}
      {['new', 'order', 'revise'].includes(action) && (
        <label>
          {action === 'new' ? 'Issue description' : 'Proposed scope'}
          <textarea
            name="description"
            maxLength={4000}
            required
            defaultValue={action === 'revise' ? row?.description : ''}
          />
        </label>
      )}
      {['new', 'match', 'convert'].includes(action) && (
        <RelationshipPicker
          label={action === 'match' ? 'Customer' : 'Customer (optional)'}
          hint="Find a customer by name"
          compact
          search={lookup}
          selected={customer}
          onSelect={select}
          render={customerLabel}
        />
      )}
      {action === 'link' && (
        <RelationshipPicker
          label="Open ticket"
          hint="Find by issue or reference"
          compact
          selected={ticket}
          search={tickets}
          onSelect={pick}
          render={(r) => (
            <span>
              {r.code} · {r.title} · {r.customer || 'Unmatched'}
            </span>
          )}
        />
      )}
      {action === 'status' && (
        <label>
          New status
          <Select name="status" required defaultValue="">
            <option value="" disabled>
              Choose a status
            </option>
            {row?.choices.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </Select>
        </label>
      )}
      {action === 'follow' && (
        <label>
          Follow-up time (Eastern)
          <input name="deadline" type="datetime-local" required />
        </label>
      )}
      {!['new', 'order', 'convert', 'follow'].includes(action) && (
        <label>
          {action === 'note' ? 'Internal note' : action === 'done' ? 'Outcome' : 'Reason or resolution'}
          <textarea name="reason" required maxLength={1000} />
        </label>
      )}
      {action === 'order' && (
        <p>Creates a draft only. External approval is required before scheduling or work.</p>
      )}
      {error && <p role="alert">{error}</p>}
      <div className="svcButtons">
        <Button
          disabled={
            busy || conflict || (action === 'link' && !ticket) || (action === 'match' && !customer)
          }
          variant="primary"
        >
          {busy ? 'Saving…' : labels[action]}
        </Button>
        <Button
          type="button"
          disabled={busy}
          onClick={() => {
            if (conflict) void cache.invalidateQueries({ queryKey: ['service'] })
            close()
          }}
        >
          {conflict ? 'Reload record' : 'Cancel'}
        </Button>
      </div>
    </form>
  )
}
function Workspace({
  id,
  query,
  csrf,
  user,
}: {
  id: string
  query: string
  csrf: string
  user: string
}) {
  const [action, set] = useState('')
  const result = useQuery({
    queryKey: ['service', id],
    queryFn: ({ signal }) => load<Detail>('id=' + encodeURIComponent(id), signal),
  })
  const r = result.data
  if (result.isError)
    return (
      <p role="alert">
        {result.error.message} <Button onClick={() => result.refetch()}>Retry</Button>
      </p>
    )
  if (!r) return <p role="status">Loading record…</p>
  const ticket = r.kind === 'ticket',
    order = r.kind === 'order'
  const active = !['Cancelled', 'Closed', 'Resolved'].includes(r.status)
  const actions = r.archived
    ? ['restore']
    : r.kind === 'intake'
      ? r.status === 'Needs review'
        ? ['convert', 'link', 'dismiss']
        : r.status === 'Dismissed'
          ? ['archive']
          : []
      : [
          'status',
          'note',
          ...(active && r.owner !== user ? ['claim'] : []),
          ...(active && ticket ? [r.customer ? 'order' : 'match', r.deadline ? 'done' : 'follow'] : []),
          ...(active && order ? ['revise'] : []),
          ...(['Cancelled', 'Closed'].includes(r.status) ? ['archive'] : []),
        ]
  return (
    <>
      <p className="eyebrow">
        {r.code} · {r.archived ? 'Archived' : r.status}
      </p>
      <h1>{r.title}</h1>
      <div className="svcGrid">
        <div className="svcStack">
          <section className="panel svcStack">
            <div className="svcLine">
              <b>
                {r.customerId ? (
                  <Link to={'/customers/' + r.customerId}>{r.customer}</Link>
                ) : (
                  'Customer unmatched'
                )}
              </b>
              <strong>{r.priority}</strong>
            </div>
            <p>
              {r.source} · {r.owner || 'Unassigned'}
              {r.requester && ' · ' + r.requester}
            </p>
            <h2>{order ? 'Proposed scope · revision ' + r.revision : 'Issue description'}</h2>
            <p>{r.description}</p>
            {order && (
              <p className="svcNotice">
                <ShieldCheck />
                External approval unavailable. Scheduling and work are blocked.
              </p>
            )}
            {r.details.category && <p>Category · {r.details.category}</p>}
            {r.details.impact && <p>Impact · {r.details.impact}</p>}
            {r.details.email && <p>Synthetic intake · Provisional format · {r.details.email}</p>}
            {r.matches?.map((m) => (
              <p key={m.id}>
                Email match · {m.name} · {m.status}
              </p>
            ))}
            {r.details.lastReason && <p>Last transition · {r.details.lastReason}</p>}
            {r.deadline && (
              <p>
                Follow-up · {date(r.deadline)} · {r.timing}
              </p>
            )}
            {r.restriction ? (
              <p role="alert">{r.restriction} · Changes are blocked.</p>
            ) : (
              !action && (
                <div className="svcButtons">
                  {actions.map((a) => (
                    <Button key={a} onClick={() => set(a)}>
                      {labels[a]}
                    </Button>
                  ))}
                </div>
              )
            )}
          </section>
          {action && (
            <Editor
              key={action}
              action={action}
              row={r}
              query={query}
              csrf={csrf}
              close={() => set('')}
            />
          )}
          {r.parent && (
            <>
              <h2>Originating ticket</h2>
              <Cards rows={[r.parent]} query={query} />
            </>
          )}
          {!!r.linked.length && (
            <>
              <h2>Linked records</h2>
              <Cards rows={r.linked} query={query} />
            </>
          )}
        </div>
        <section className="panel">
          <h2>Record history</h2>
          {r.history.map((h) => (
            <div key={h.version} className="svcEvent">
              <b>
                {h.action.replaceAll('_', ' ')} · {h.status}
              </b>
              <small>
                {date(h.at)} · {h.actor}
              </small>
              {h.reason && <p>{h.reason}</p>}
              {h.scope && ['order_created', 'scope_revised'].includes(h.action) && <p>{h.scope}</p>}
            </div>
          ))}
        </section>
      </div>
    </>
  )
}
export function Service({ csrf, user }: { csrf: string; user: string }) {
  const position = useRef<Position | null>(null)
  const { id } = useParams(),
    [params] = useSearchParams(),
    navigate = useNavigate()
  const query = params.size ? '?' + params.toString() : ''
  useEffect(() => {
    if (id) window.scrollTo(0, 0)
  }, [id])
  return (
    <div className="svc">
      {id ? (
        <>
          <Link className="svcBack" to={'/service' + query}>
            <ArrowLeft />
            Service queues
          </Link>
          {id === 'new' ? (
            <Editor action="new" csrf={csrf} query={query} close={() => navigate('/service' + query)} />
          ) : (
            <Workspace user={user} key={id} id={id} query={query} csrf={csrf} />
          )}
        </>
      ) : (
        <Directory query={query} position={position} />
      )}
    </div>
  )
}
