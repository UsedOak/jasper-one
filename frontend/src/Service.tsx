import {Tile} from './Identity'
import {AuditReason} from './AuditReason'
import {ProviderLinks} from './ProviderLinks'
import { Inbox } from './Inbox'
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
import { RepeatRows } from './RepeatRows'
import { useBusiness } from './business'
import { RecordExtras } from './RecordExtras'
import { ShareButton } from './Share'
import { FieldDraftsPanel, QuickNoteSheet, type QuickRecord } from './field/FieldWork'
import './service.css'
let zone = 'America/New_York'
let shortLabel = 'Eastern'
function setZone(timezone?: string, label?: string) {
  if (timezone) zone = timezone
  shortLabel = (label || 'Eastern time').replace(/\s*time$/i, '') || 'Eastern'
}
type ServiceDefaults = {
  service: { priority: string | null; category: string | null; follow_up_days: number | null }
  pricing: { labor_rate_cents: number | null; after_hours_rate_cents: number | null; service_call_fee_cents: number | null }
  deposit_percent: number | null
  quote_validity_days: number | null
  terms: string
}
type SettingsDocument = {
  defaults: ServiceDefaults
  categories: { key: string; scope: string; label: string; archived: boolean }[]
}
function useServiceSettings() {
  return useQuery({
    queryKey: ['service-defaults'],
    queryFn: async () => {
      const response = await fetch('/api/business/service-defaults', { cache: 'no-store' })
      if (!response.ok) throw Error('Settings unavailable')
      return response.json() as Promise<{ document: SettingsDocument }>
    },
    retry: false,
    staleTime: 30000,
  })
}
function localDateTimeAfterDays(days: number) {
  const date = new Date(Date.now() + days * 86400000)
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: zone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  }).formatToParts(date)
  const part = (kind: string) => parts.find((item) => item.type === kind)?.value || '00'
  return `${part('year')}-${part('month')}-${part('day')}T${part('hour')}:${part('minute')}`
}
type Reference = {
  id: string
  name: string
  version: number
  link: string
  url?: string
  kind: string
  expires?: string
  warranties?: { kind: string; start: string; expires: string }[]
}
type Item = { item: string; billing: string; basis: string; evidence: string }
const emptyLine = () => ({
  item: '',
  billing: 'Unresolved',
  basis: '',
  evidence: '',
  key: crypto.randomUUID(),
})
const relations = {
  asset: 'Equipment',
  project: 'Project',
  location: 'Location',
  revision: 'File revision',
}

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
  previousItems?: Item[]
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
  commitments: {
    id: string
    version: number
    title: string
    revision: number | null
    priority: string
    state: string
    deadline: string | null
    original?: string | null
    mode?: string
    manual?: boolean
    source?: { origin: string; actor?: string | null; workflow?: string }
    nextAction?: { label: string; url: string; blocked: boolean; reason: string }
    waitingFor?: string[]
    dependents?: string[]
    hold?: { kind: string; reason: string } | null
    escalation?: {
      unit: string
      amount: number
      anchor: string
      fired: boolean
      active?: boolean
      due?: string | null
    } | null
  }[]
  filesHeld: boolean
  references: Reference[]
  opportunity?: string
  verified: boolean
  details: {
    attachments?: string[]
    channel?: string
    review?: string
    received?: string
    business?: string
    phone?: string
    onset?: string
    method?: string
    location?: string
    availability?: string
    existing?: string
    lines?: Item[]
    billing?: string
    scheduled?: string
    performed?: string
    parts?: string
    outcome?: string
    category?: string
    impact?: string
    email?: string
    lastReason?: string
  }
  matches?: { id: string; name: string; status: string }[]
}
type Listing = { counts: Record<string, number>; rows: Row[] }
const date = (s: string) =>
  new Date(s).toLocaleString('en-US', {
    timeZone: zone,
    dateStyle: 'medium',
    timeStyle: 'short',
  }) +
  ' ' +
  shortLabel
async function load<T>(query: string, signal: AbortSignal): Promise<T> {
  const response = await fetch('/api/service?' + query, { signal, cache: 'no-store' })
  if (!response.ok)
    throw Error(
      response.status === 403 ? 'Access denied. Check your session.' : 'Could not load service records.',
    )
  return response.json()
}
function Cards({ rows, query, remember }: { rows: Row[]; query: string; remember?: (id:string)=>void }) {
  return (
    <div className="svcCards">
      {rows.map((r) => (
        <Link key={r.id} className="panel svcCard" id={remember?'order-'+r.id:undefined}
          onClick={()=>remember?.(r.id)} to={'/service/' + r.id + query}>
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
export function CustomerOrders({customer}: {customer:string}) {
  const business = useBusiness()
  setZone(business.calendar?.timezone, business.calendar?.label)
  const [params,setParams] = useSearchParams()
  const page = Math.max(1,Math.min(999999,Number.parseInt(params.get('ordersPage')||'1',10)||1))
  const query = new URLSearchParams({customer,orders:'1',page:String(page)}).toString()
  const list = useQuery({
    queryKey:['service',query],
    queryFn:({signal})=>load<Listing>(query,signal),
  })
  const turn = (n:number)=>setParams({tab:'service',ordersPage:String(n)})
  const cache = useQueryClient()
  const position = ['customerOrderPosition',customer,page]
  useEffect(()=>{
    if(!list.data)return
    const saved = cache.getQueryData<{id:string;y:number}>(position)
    if(saved){
      cache.removeQueries({queryKey:position,exact:true})
      document.getElementById('order-'+saved.id)?.focus({preventScroll:true})
      window.scrollTo(0,saved.y)
    }
  },[customer,page,list.data,cache])
  return <section className="svc">
    <div className="svcLine"><h2>Service orders</h2>
      {list.data&&<span>{list.data.counts.All} total</span>}</div>
    {list.isError?<p role="alert">{list.error.message} <Button onClick={()=>list.refetch()}>Retry</Button></p>:
      !list.data?<p role="status">Loading orders…</p>:<>
        {list.data.rows.length?<Cards rows={list.data.rows}
          remember={id=>cache.setQueryData(position,{id,y:window.scrollY})} query={'?fromCustomer='+customer+'&ordersPage='+page}/>:
          <p>{page===1?'No service orders for this customer.':'No orders on this page.'}</p>}
        {(page>1||list.data.counts.All>24)&&<div className="svcLine">
          <Button disabled={page===1} onClick={()=>turn(page-1)}>Previous</Button>
          Page {page}
          <Button disabled={page*24>=list.data.counts.All} onClick={()=>turn(page+1)}>Next</Button>
        </div>}
      </>}
  </section>
}
type Position = { query: string; y: number }
function Directory({ query, position, csrf, accountId }: { query: string; position: RefObject<Position | null>; csrf: string; accountId: string }) {
  const business = useBusiness()
  setZone(business.calendar?.timezone, business.calendar?.label)
  const cache = useQueryClient()
  const [params, setParams] = useSearchParams()
  const [allQueues, setAllQueues] = useState(false)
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
      <div className="svcLine svcHeading">
        <h1 className="moduleHead"><Tile of="/service" size={43}/><span>Service</span></h1>
        <Button asChild><Link to="/service?inbox=open">Correspondence</Link></Button>
        <Button asChild><Link to="/equipment?scan=1">Scan equipment QR</Link></Button>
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
      {(params.has('asset') || params.has('project')) && (
        <p>
          Service history for this {params.has('asset') ? 'equipment record' : 'project'}, including
          previous links
        </p>
      )}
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
            {Object.entries(result.data.counts)
              .filter(([name,count]) => allQueues || count > 0 || name === queue || name === 'All' || name === 'Needs action')
              .map(([name, count]) => (
              <button key={name} aria-pressed={name === queue} onClick={() => filter('queue', name)}>
                <span>{name}</span>
                <b>{count}</b>
              </button>
            ))}
            {Object.entries(result.data.counts).some(([key,count]) =>
              !count && key !== queue && key !== 'All' && key !== 'Needs action') &&
              <button type="button" aria-expanded={allQueues} onClick={() => setAllQueues(!allQueues)}>
                {allQueues ? 'Hide empty queues' : 'Show all queues'}
              </button>}
          </div>
          <div
            onClick={() => {
              position.current = { query, y: window.scrollY }
            }}
          >
            <Cards rows={result.data.rows} query={query} />
          </div>
          {!result.data.rows.length && <p className="panel svcEmpty">No records in this view.</p>}
          {page > 1 && <Button onClick={() => filter('page', String(page - 1))}>Previous</Button>}
          {page * 24 < result.data.counts[queue] && (
            <Button onClick={() => filter('page', String(page + 1))}>Next</Button>
          )}
        </>
      )}
      <FieldDraftsPanel
        csrf={csrf}
        accountId={accountId}
        allowNew
        onChanged={() => { void cache.invalidateQueries({ queryKey: ['service'] }) }}
      />
    </>
  )
}
const labels: Record<string, string> = {
  approve: 'Accept verified evidence',
  schedule: 'Schedule order',
  start: 'Start work',
  pause: 'Pause work',
  resume: 'Resume work',
  complete: 'Complete work',
  close: 'Close order',
  finish: 'Complete action',
  attach: 'Link record',
  detach: 'Remove link',
  coverage: 'Review coverage',
  route: 'Create opportunity',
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
  initial,
  action,
  row,
  csrf,
  query,
  close,
}: {
  initial?:CustomerOption
  action: string
  row?: Detail
  csrf: string
  query: string
  close: () => void
}) {
  const business = useBusiness()
  setZone(business.calendar?.timezone, business.calendar?.label)
  const settings = useServiceSettings()
  const document = settings.data?.document
  const defaults = document?.defaults
  const categories = document?.categories || []
  const priorityDefault = defaults?.service.priority || 'Standard'
  const categoryKey = defaults?.service.category
  const categoryDefault =
    categories.find((item) => item.scope === 'service_ticket' && item.key === categoryKey && !item.archived)?.label || ''
  const followDays = defaults?.service.follow_up_days
  const followDefault = !row?.deadline && followDays != null ? localDateTimeAfterDays(followDays) : ''
  const pricing = defaults?.pricing
  const pricingSuggestions = [
    pricing?.labor_rate_cents != null ? `Labor ${(pricing.labor_rate_cents / 100).toLocaleString('en-US', { style: 'currency', currency: 'USD' })}/hr` : '',
    pricing?.after_hours_rate_cents != null ? `After-hours ${(pricing.after_hours_rate_cents / 100).toLocaleString('en-US', { style: 'currency', currency: 'USD' })}/hr` : '',
    pricing?.service_call_fee_cents != null ? `Service call ${(pricing.service_call_fee_cents / 100).toLocaleString('en-US', { style: 'currency', currency: 'USD' })}` : '',
  ].filter(Boolean)
  const draftHint = [
    pricingSuggestions.length ? `Draft pricing suggestions only: ${pricingSuggestions.join(' · ')}. No totals or provider amounts change.` : '',
    defaults?.quote_validity_days != null ? `Suggested quote validity: ${defaults.quote_validity_days} days. The provider owns a quote's expiry.` : '',
  ].filter(Boolean).join(' ')
  const [key] = useState(() => crypto.randomUUID())
  const [customer, select] = useState<CustomerOption | null>(initial||null)
  const [relation, choose] = useState('asset')
  const [target, selectTarget] = useState<Reference | null>(null)
  const [lines, edit] = useState(
    () => row?.details.lines?.map((x) => ({ ...emptyLine(), ...x })) || [emptyLine()],
  )
  function update(key: string, values: Partial<Item>) {
    edit(lines.map((x) => (x.key === key ? { ...x, ...values } : x)))
  }
  const related = useMemo(
    () => async (q: string, page: number, signal: AbortSignal) =>
      load<{ count: number; items: Reference[] }>(
        new URLSearchParams({ q, id: row?.id || '', relation, page: String(page) }).toString(),
        signal,
      ),
    [relation, row?.id],
  )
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
          ...(action === 'finish'
            ? { targetVersion: row?.commitments.find((x) => x.id === fields.target)?.version }
            : {}),
          ...(action === 'attach'
            ? { relation, target: target?.id, targetVersion: target?.version }
            : {}),
          ...(action === 'coverage'
            ? {
                lines: lines.map(({ item, billing, basis, evidence }) => ({
                  item,
                  billing,
                  basis,
                  evidence: evidence || undefined,
                })),
              }
            : {}),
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
              <input key={'category-' + categoryDefault} name="category" maxLength={100} defaultValue={categoryDefault} />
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
              <Select key={'priority-' + priorityDefault} name="priority" defaultValue={priorityDefault}>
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
      {action === 'finish' && (
        <label>
          Workflow action
          <Select required name="target" defaultValue="">
            <option disabled value="">
              Choose action
            </option>
            {row?.commitments
              .filter((x) => x.state === 'Ready')
              .map((x) => (
                <option key={x.id} value={x.id}>
                  {x.title} · revision {x.revision}
                </option>
              ))}
          </Select>
        </label>
      )}
      {action === 'attach' && (
        <>
          <label>
            Link type
            <Select
              value={relation}
              onChange={(e) => {
                choose(e.target.value)
                selectTarget(null)
              }}
            >
              {Object.entries(relations).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </Select>
          </label>
          <RelationshipPicker
            key={relation}
            label="Customer records"
            hint="Find by name"
            selected={target}
            search={related}
            onSelect={selectTarget}
            render={(x) => <span>{x.name}</span>}
          />
        </>
      )}
      {action === 'detach' && (
        <label>
          Linked record
          <Select required name="target" defaultValue="">
            <option value="" disabled>
              Choose a link
            </option>
            {row?.references.map((x) => (
              <option key={x.link} value={x.link}>
                {x.name}
              </option>
            ))}
          </Select>
        </label>
      )}
      {action === 'coverage' && (
        <RepeatRows
          title="Scope items"
          noun="item"
          rows={lines}
          disabled={lines.length >= 32}
          add={() => edit([...lines, emptyLine()])}
          remove={(key) => edit(lines.filter((x) => x.key !== key))}
          render={(x) => (
            <div className="svcStack">
              <label>
                Work item
                <input
                  required
                  maxLength={200}
                  value={x.item}
                  onChange={(e) => update(x.key, { item: e.target.value })}
                />
              </label>
              <label>
                Proposed billing
                <Select value={x.billing} onChange={(e) => update(x.key, { billing: e.target.value })}>
                  {['Unresolved', 'Billable', 'Covered', 'Non-billable'].map((v) => (
                    <option key={v}>{v}</option>
                  ))}
                </Select>
              </label>
              <label>
                Basis
                <input
                  required={x.billing !== 'Unresolved'}
                  maxLength={500}
                  value={x.basis}
                  onChange={(e) => update(x.key, { basis: e.target.value })}
                />
              </label>
              <label>
                Evidence
                <Select
                  required={x.billing === 'Covered'}
                  value={x.evidence}
                  onChange={(e) => update(x.key, { evidence: e.target.value })}
                >
                  <option value="">Choose linked equipment or file</option>
                  {row?.references
                    .filter((y) => y.url && ['asset', 'revision'].includes(y.kind))
                    .map((y) => (
                      <option key={y.link} value={y.link}>
                        {y.name}
                      </option>
                    ))}
                </Select>
              </label>
            </div>
          )}
        />
      )}
      {row?.kind === 'order' && ['attach', 'detach', 'coverage', 'revise'].includes(action) && (
        <p>
          Saving starts a new draft revision. Changing links or scope clears the current coverage
          proposals. Previous decisions remain in history.
        </p>
      )}
      {['new', 'match', 'convert', 'route'].includes(action) && (
        <RelationshipPicker
          label={['match', 'route'].includes(action) ? 'Customer' : 'Customer (optional)'}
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
      {action === 'schedule' && (
        <label>
          Schedule ({shortLabel})
          <input name="deadline" type="datetime-local" required />
        </label>
      )}
      {action === 'complete' && (
        <>
          <label>
            Work performed
            <textarea required name="performed" maxLength={2000} />
          </label>
          <label>
            Parts used
            <input name="parts" maxLength={1000} />
          </label>
          <label>
            Outcome
            <textarea required name="outcome" maxLength={2000} />
          </label>
        </>
      )}
      {action === 'follow' && (
        <label>
          Follow-up time ({shortLabel})
          <input key={'follow-' + followDefault} name="deadline" type="datetime-local" required defaultValue={followDefault} />
        </label>
      )}
      {draftHint && ['order', 'revise', 'coverage'].includes(action) && (
        <p className="svcNotice" role="note">{draftHint}</p>
      )}
      {!['new', 'order', 'convert', 'follow'].includes(action) && (
        <label>
          {action === 'note' ? 'Internal note' : action === 'done' ? 'Outcome' : 'Reason or resolution'}
          <AuditReason multiline  substantive={action === 'note' || action === 'done'}  maxLength={1000} />
        </label>
      )}
      {action === 'order' && (
        <p>Creates a draft only. External approval is required before scheduling or work.</p>
      )}
      {error && <p role="alert">{error}</p>}
      <div className="svcButtons">
        <Button
          disabled={
            busy ||
            conflict ||
            (action === 'link' && !ticket) ||
            (['match', 'route'].includes(action) && !customer) ||
            (action === 'attach' && !target) ||
            (action === 'coverage' && !lines.length)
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
  accountId,
}: {
  id: string
  query: string
  csrf: string
  user: string
  accountId: string
}) {
  const business = useBusiness()
  setZone(business.calendar?.timezone, business.calendar?.label)
  const cache = useQueryClient()
  const [action, set] = useState('')
  const [params,setParams]=useSearchParams()
  const [quickOpen, setQuickOpen] = useState(false)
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
  const quickRecord: QuickRecord = {
    id: r.id,
    code: r.code,
    title: r.title,
    version: r.version,
    customerId: r.customerId,
  }
  const active = !['Cancelled', 'Closed', 'Resolved'].includes(r.status)
  const actions = r.archived
    ? ['restore']
    : r.kind === 'intake'
      ? r.status === 'Needs review'
        ? r.details.channel && r.details.channel !== 'Service'
          ? ['route', 'dismiss']
          : ['convert', 'link', 'dismiss']
        : r.status === 'Dismissed'
          ? ['archive']
          : []
      : [
          ...(order && r.verified
            ? (
                {
                  'Awaiting Authorization': ['approve'],
                  Approved: ['schedule'],
                  Scheduled: ['start'],
                  'In Progress': ['complete'],
                  'On Hold': ['resume'],
                } as Record<string, string[]>
              )[r.status] || []
            : []),
          ...(order && r.status === 'In Progress' ? ['pause'] : []),
          ...(order && r.status === 'Work Completed' ? ['close'] : []),
          ...(order && r.details.billing === 'Follow-up' ? ['done'] : []),
          ...(order && ['Scheduled', 'Approved', 'In Progress', 'On Hold'].includes(r.status)
            ? ['revise']
            : []),
          ...(r.choices.length ? ['status'] : []),
          'note',
          ...(active && r.owner !== user ? ['claim'] : []),
          ...(active && ticket ? [r.customer ? 'order' : 'match', r.deadline ? 'done' : 'follow'] : []),
          ...(active && r.customer && (ticket || ['Draft', 'Awaiting Authorization'].includes(r.status))
            ? ['attach', ...(r.references.length ? ['detach'] : [])]
            : []),
          ...(order && ['Draft', 'Awaiting Authorization'].includes(r.status)
            ? ['revise', 'coverage']
            : []),
          ...(['Cancelled', 'Closed'].includes(r.status) ? ['archive'] : []),
        ]
  return (
    <>
      <p className="eyebrow">
        {r.code} · {r.archived ? 'Archived' : r.status}
      </p>
      <div className="svcLine svcTitleLine">
        <h1 className="moduleHead"><Tile of="/service" size={43}/><span>{r.title}</span></h1>
        <ShareButton path={'/service/' + r.id} reference={r.code}/>
      </div>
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
            {order && !r.verified && !['Work Completed', 'Closed', 'Cancelled'].includes(r.status) && (
              <p className="svcNotice">
                <ShieldCheck />
                External approval unavailable. Scheduling and work are blocked.
              </p>
            )}
            {r.details.attachments?.length ? (
              <p>
                Submitted files · {r.details.attachments.join(', ')}
                {r.filesHeld && ' · Held outside Files pending customer association and review.'}
              </p>
            ) : null}
            {r.details.channel && (
              <p>
                {r.details.channel} inquiry · {r.details.received && date(r.details.received)}
              </p>
            )}
            {r.status === 'Needs review' && r.details.review && (
              <p className="svcNotice">{r.details.review}</p>
            )}
            {r.opportunity && (
              <Link to={'/customers/' + r.customerId + '?tab=opportunities#' + r.opportunity}>
                Open opportunity
              </Link>
            )}
            {(
              [
                'business',
                'phone',
                'existing',
                'method',
                'location',
                'onset',
                'availability',
                'scheduled',
                'performed',
                'parts',
                'outcome',
                'billing',
              ] as const
            ).map(
              (k) =>
                r.details[k] && (
                  <p key={k}>
                    <b>{k[0].toUpperCase() + k.slice(1)}</b> ·{' '}
                    {k === 'scheduled' ? date(r.details[k]!) : r.details[k]}
                  </p>
                ),
            )}
            {order && (
              <>
                <h3>Coverage proposals</h3>
                {!r.details.lines?.length && (
                  <p>Unresolved · Review scope items before authorization.</p>
                )}
                {r.details.lines?.map((x, i) => (
                  <div key={i}>
                    <strong>
                      {x.item} · {x.billing}
                    </strong>
                    <p>
                      {x.basis}{' '}
                      {x.evidence &&
                        ' · ' +
                          (r.references.find((y) => y.link === x.evidence)?.name || 'Review evidence')}
                    </p>
                  </div>
                ))}
              </>
            )}
            {r.commitments.map((x) => (
              <div key={x.id}>
                <strong>
                  {x.title} · {x.priority}
                </strong>
                <p>
                  {x.state}
                  {x.mode ? ` · ${x.mode}` : ''}
                  {x.source?.origin ? ` · ${x.source.origin}` : ''}
                  {x.revision ? ` · Workflow revision ${x.revision}` : ''}
                  {x.deadline && ' · ' + date(x.deadline)}
                  {x.original && x.original !== x.deadline && ' · originally ' + date(x.original)}
                </p>
                {x.nextAction?.label && (
                  <p>
                    Next · {x.nextAction.label}
                    {x.nextAction.blocked && x.nextAction.reason ? ` · ${x.nextAction.reason}` : ''}
                  </p>
                )}
                {x.hold?.reason && <p>On hold · {x.hold.reason}</p>}
                {!!x.waitingFor?.length && <p>Waiting for {x.waitingFor.join(', ')}</p>}
                {!!x.dependents?.length && <p>Supports {x.dependents.join(', ')}</p>}
                {x.escalation && (
                  <p>
                    Escalation ·{' '}
                    {x.escalation.fired
                      ? 'Fired'
                      : `${x.escalation.unit} ${x.escalation.amount} after ${x.escalation.anchor.toLowerCase()}`}
                  </p>
                )}
              </div>
            ))}
            {r.references.map((x) => (
              <div key={x.link}>
                {x.url ? (
                  x.kind === 'revision' ? (
                    <a href={x.url}>Download {x.name}</a>
                  ) : (
                    <Link to={x.url}>{x.name}</Link>
                  )
                ) : (
                  x.name
                )}
                {x.expires && <p>File expiry · {x.expires}</p>}
                {x.warranties?.map((w) => (
                  <p key={w.kind}>
                    {w.kind} · {w.start || 'Unknown start'} – {w.expires || 'Unknown expiry'} · Verify
                    terms
                  </p>
                ))}
              </div>
            ))}
            {r.details.category && <p>Category · {r.details.category}</p>}
            {r.details.impact && <p>Impact · {r.details.impact}</p>}
            {r.details.email && <p>Test intake · {r.details.email}</p>}
            {r.matches?.map((m) => (
              <p key={m.id}>
                Email match · {m.name} · {m.status}
              </p>
            ))}
            {r.details.lastReason && <p>Last transition · {r.details.lastReason}</p>}
            {r.deadline && (
              <p>
                {r.details.billing === 'Pending invoice' ? 'Billing review' : 'Follow-up'} ·{' '}
                {date(r.deadline)} · {r.timing}
              </p>
            )}
            {r.restriction ? (
              <p role="alert">{r.restriction} · Changes are blocked.</p>
            ) : (
              !action && (
                <div className="svcButtons">
                  {!r.archived && (ticket || order) && (
                    <Button onClick={() => setQuickOpen(true)}>Quick note</Button>
                  )}
                  {r.commitments.some((x) => x.state === 'Ready') && !r.archived && (
                    <Button onClick={() => set('finish')}>Complete action</Button>
                  )}
                  {actions.map((a) => (
                    <Button key={a} onClick={() => set(a)}>
                      {labels[a]}
                    </Button>
                  ))}
                </div>
              )
            )}
          </section>
          {(ticket || order) && (
            <FieldDraftsPanel
              csrf={csrf}
              accountId={accountId}
              recordId={r.id}
              onChanged={() => { void cache.invalidateQueries({ queryKey: ['service', id] }) }}
            />
          )}
          {(ticket || order) && (
            <RecordExtras
              scope={order ? 'service_order' : 'service_ticket'}
              id={r.id}
              version={r.version}
              csrf={csrf}
              disabled={r.archived || !!r.restriction}
              onSaved={() => void result.refetch()}
            />
          )}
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
          {(ticket||order)&&r.customerId&&<ProviderLinks subject={r.kind} csrf={csrf} id={r.id} version={r.version} restricted={r.archived||!!r.restriction}/>}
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
              {h.previousItems?.map((x, i) => (
                <p key={i}>
                  {x.item} · {x.billing} · {x.basis}
                </p>
              ))}
              {h.scope && ['order_created', 'scope_revised'].includes(h.action) && <p>{h.scope}</p>}
            </div>
          ))}
        </section>
      </div>
      {(ticket || order) && (
        <QuickNoteSheet
          open={(quickOpen||params.has('note'))&&!r.archived&&!r.restriction}
          onClose={() => {
            setQuickOpen(false)
            if(params.has('note')){const next=new URLSearchParams(params);next.delete('note');setParams(next,{replace:true})}
          }}
          csrf={csrf}
          accountId={accountId}
          record={quickRecord}
          onSaved={() => { void cache.invalidateQueries({ queryKey: ['service', id] }) }}
          onSynced={() => { void cache.invalidateQueries({ queryKey: ['service', id] }) }}
        />
      )}
    </>
  )
}
function ServiceStart({csrf,customer,quick}:{csrf:string,customer:string|null,quick:boolean}){
  const navigate=useNavigate()
  const initial=useQuery({queryKey:['serviceCustomer',customer],enabled:!!customer,gcTime:0,retry:false,
    queryFn:async({signal})=>{
      const r=await fetch('/api/customers/'+encodeURIComponent(customer!)+'?compact=1',{signal,cache:'no-store'})
      if(!r.ok)throw Error()
      const c:CustomerOption=await r.json()
      if(c.id!==customer||['Archived','Do Not Engage'].includes(c.status))throw Error()
      return c
    }})
  const search=useMemo(()=>async(q:string,page:number,signal:AbortSignal)=>{
    const values=await load<Listing>(new URLSearchParams({q,page:String(page),notes:'1',...(customer?{customer}:{})}).toString(),signal)
    return {items:values.rows,count:values.counts.All}
  },[customer])
  if(initial.isError)return <p role="alert">Customer unavailable or restricted. <Button onClick={()=>initial.refetch()}>Retry</Button></p>
  if(customer&&!initial.data)return <p role="status">Checking customer…</p>
  const back=customer?'/customers/'+customer+'?tab=service':'/service'
  if(!quick)return <Editor action="new" csrf={csrf} initial={initial.data} query="" close={()=>navigate(back)}/>
  return <section className="panel"><h1>Quick note</h1>
    {initial.data&&<p>{initial.data.name} · <Link to="/service?quick=1">Choose from all customers</Link></p>}
    <RelationshipPicker<Row> label="Ticket or work order" hint="Search service records" search={search} selected={null}
      render={r=><span>{r.code} · {r.title} · {r.customer||'Unmatched'}</span>}
      onSelect={r=>{if(r)navigate('/service/'+r.id+'?note=1'+(customer?'&fromCustomer='+customer:''))}}/>
    <Button asChild><Link to={back}>Cancel</Link></Button></section>
}

export function Service({ csrf, user, accountId }: { csrf: string; user: string; accountId: string }) {
  const business = useBusiness()
  setZone(business.calendar?.timezone, business.calendar?.label)
  const position = useRef<Position | null>(null)
  const { id } = useParams(),
    [params] = useSearchParams(),
    navigate = useNavigate()
  const origin = params.get('fromCustomer')
  const customerPath = origin && /^[0-9a-f-]{36}$/.test(origin)
    ? '/customers/'+origin+'?tab=service&ordersPage='+encodeURIComponent(params.get('ordersPage')||'1') : ''
  const query = params.size ? '?' + params.toString() : ''
  useEffect(() => {
    if (id) window.scrollTo(0, 0)
  }, [id])
  return (
    <div className="svc">
      {id ? (
        <>
          <div className="svcBackRow">
            <Link className="svcBack" to={customerPath || '/service' + query}>
              <ArrowLeft />
              {customerPath?'Customer service orders':'Service queues'}
            </Link>
            <Link className="svcBack" to="/equipment?scan=1">Scan equipment QR</Link>
          </div>
          {id === 'new' ? (
            params.has('customer')?<ServiceStart key={query} csrf={csrf} customer={params.get('customer')} quick={false}/>:
            <Editor action="new" csrf={csrf} query={query} close={() => navigate('/service' + query)} />
          ) : (
            <Workspace user={user} key={id} id={id} query={query} csrf={csrf} accountId={accountId}/>
          )}
        </>
      ) : (
        params.has('quick')?<ServiceStart key={query} csrf={csrf} customer={params.get('customer')} quick/>:
        params.has("inbox") ? <Inbox csrf={csrf} /> : <Directory query={query} position={position} csrf={csrf} accountId={accountId}/>
      )}
    </div>
  )
}
