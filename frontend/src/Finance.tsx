import {useWebsiteDraft} from './useWebsiteDraft'
import { useEffect, useRef, useMemo, useState, type FormEvent } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router-dom'
import { Button } from './Button'
import { RepeatRows } from './RepeatRows'
import { RelationshipPicker, Select } from './Selection'
import { useTask } from './equipmentApi'
import { useAdministrator, useBusinessDate } from './business'
import './finance.css'

type Option = { id: string; name: string; version?: number; customer?: string }
type Split = { kind: string; name: string; id: string; cents: number }
type Entry = {
  renewal?:string
  id: string
  version: number
  reference: string
  vendor: string
  category: string
  paid: string
  cents: number
  description: string
  transaction: string
  status: string
  credit: string | null
  limits:Split[]
  customerId: string; siteId: string; serviceId: string; share:number
  customer: string
  site: string
  service: string
  receipts: { id: string; name: string; number: number }[]
  splits: Split[]
}
type Claim = {id:string; reference:string; status:string}
type Period = {
  expense?:Claim
  id: string
  version: number
  vendor: string
  category: string
  cents: number
  anchor: string
  nominal: string
  next: string
  interval: number
  paused: boolean
  splits: Split[]
}
type Job = {
  id: string
  version: number
  project: string
  name: string
  actor: string
  category: string
  day: string
  start: string
  end: string
  seconds: number
  periodSeconds: number
  long: boolean
  notes: string
  own: boolean
}
type Application = {
  cents: number
  checked: string
  identity: string
  project: string | null
  snapshot: string
  version: number
  shares: Split[]
  stale: boolean
  remainder: number
}
type Summary = {
  administrator: boolean
  first: string
  asOf: string
  zone: string
  project: string
  categories: string[]
  preview: string
  costs: number
  contribution: number | null
  hourly: number | null
  margin: string | null
  overhead: number
  unallocated: number
  breakdown: Record<string, number>
  sites: Record<string, {name:string;cents:number}>
  sourceCount:number
  sourceMore:boolean
  source:[string,number,number,string,string,string,string,number,boolean][]
  comparisons: { id: string; name: string; costs: number; seconds: number }[]
  evidence: {
    more: boolean
    count:number
    collections: number | null
    undated: number | null
    oldest: string | null
    reasons: string[]
    excluded: number
    payments: Application[]
  }
  labor: {
    timer: Job | null
    work: Job[]
    moreTrips:boolean
    trips: { id: string; actor: string; purpose: string; hundredths: number; day: string }[]
    abandoned: Job[]
    running: boolean
    seconds: number
    miles: number
    more: boolean
  }
}
type Renewal = {
  expense?: Claim
  shared?:boolean; cycle?:number
  id: string
  provider: string
  category: string
  expected_cents: number | null
}
type Draft = {
  action: string
  payment?: Application
  entry?: Entry
  job?: Job
  period?: Period
  renewal?: Renewal
  site?: string
  domain?:string
}
type Props = { csrf: string; project?: Option }
const categories = [
  'Domains',
  'Hosting',
  'Processing fees',
  'Software',
  'Licenses',
  'Equipment',
  'Subcontractors',
  'Travel',
  'Advertising',
  'Office expenses',
  'Other',
]
const labels: Record<string, string> = {
  paymentReview: 'Review payment allocation',
  expense: 'Add expense',
  post: 'Resume draft', discard:'Discard draft',
  correct: 'Correct expense',
  credit: 'Record credit',
  reverse: 'Reverse expense',
  allocate: 'Change allocation',
  time: 'Log time',
  adjust: 'Correct time',
  mileage: 'Record mileage',
  start: 'Start timer',
  switch: 'Stop and switch',
  schedule: 'Recurring expense',
  link: 'Link existing expense',
  skip: 'Skip occurrence',
}
const fixed = (n: number) =>
  (n < 0 ? '-' : '') + Math.trunc(Math.abs(n) / 100) + '.' + String(Math.abs(n) % 100).padStart(2, '0')
const usd = (n: number) => (n < 0 ? '−$' + fixed(-n) : '$' + fixed(n))
const duration = (n: number) =>
  [Math.floor(n / 3600), Math.floor((n % 3600) / 60), n % 60].map((x) => String(x).padStart(2, '0')).join(':')
async function call<T>(csrf: string, body: object, signal?: AbortSignal): Promise<T> {
  const upload = body instanceof FormData
  const r = await fetch(upload ? '/api/finance/receipt' : '/api/finance', {
    method: 'POST',
    cache: 'no-store',
    signal,
    headers: upload ? { 'X-CSRFToken': csrf } : { 'X-CSRFToken': csrf, 'Content-Type': 'application/json' },
    body: upload ? body : JSON.stringify(body),
  })
  if (!r.ok) {
    const data = await r.json().catch(() => null)
    throw Object.assign(Error(data?.detail || data?.[0] || 'Unable to save or load this record. Check access and retry.'),{conflict:data})
  }
  return r.headers.has('Content-Disposition') ? ((await r.blob()) as T) : r.json()
}
function Picker({
  csrf,
  kind,
  value,
  choose,
  site, customer, occurrence, renewal,
}: {
  csrf: string
  kind: string
  value: Option | null
  choose: (s: Option | null) => void
  site?: string; customer?:string; occurrence?:string; renewal?:string
}) {
  const search = useMemo(
    () => async (q: string, page: number, signal: AbortSignal) => {
      const result = await call<{ count: number; items: Option[] }>(
        csrf,
        { action: 'choices', q, page, kind, site, customer, occurrence, renewal },
        signal,
      )
      return result
    },
    [csrf, kind, site, customer, occurrence, renewal],
  )
  return (
    <RelationshipPicker
      compact
      label={'Find ' + (kind==='site'?'website':kind)}
      hint={kind==='site'?'Search by name or domain':'Search by name'}
      search={search}
      selected={value}
      render={(s) => s.name}
      onSelect={choose}
    />
  )
}

function cents(value:string) {
  if(!/^\d{1,10}(?:\.\d{1,2})?$/.test(value)) return null
  const [whole, fraction=''] = value.split('.')
  return Number(whole)*100 + Number(fraction.padEnd(2,'0'))
}

function Editor({ csrf, project, draft, close }: Props & { draft: Draft; close: (saved?:Claim) => void }) {
  useWebsiteDraft(true,true)
  const { action, entry, period, renewal, job, payment } = draft
  const cost = ['expense', 'post', 'credit', 'correct', 'allocate', 'schedule'].includes(action)
  const labor = ['start', 'switch', 'time', 'adjust'].includes(action)
  const manual = ['time', 'adjust'].includes(action)
  const category =
    entry?.category ||
    period?.category ||
    (renewal?.category === 'Domain' ? 'Domains' : renewal?.category) ||
    'Other'
  const initial = action === 'credit' ? undefined : (entry?.cents ?? period?.cents ?? renewal?.expected_cents)
  const [total, setTotal] = useState(initial != null ? fixed(initial) : '')
  const [customer, setCustomer] = useState<Option | null>(entry?.customerId ? {id:entry.customerId,name:entry.customer} : null)
  const [site, setSite] = useState<Option | null>(entry?.siteId ? {id:entry.siteId,name:entry.site,customer:entry.customerId} : null)
  const [service, setService] = useState<Option | null>(entry?.serviceId ? {id:entry.serviceId,name:entry.service} : null)
  const [linked, setLinked] = useState<Option | null>(null)
  const [timed, setTimed] = useState(!!job?.start && manual)
  const [isDraft, setDraft] = useState(false)
  const [shared,setShared] = useState(!!renewal?.shared)
  const [automatic,suggest] = useState(action==='expense' && !period && !renewal?.shared)
  const previous=useRef<Record<string,unknown> & {intent:string} | null>(null)
  const [recovered,recover]=useState<Claim>()
  const [warning,warn]=useState<{code:string;candidates:Claim[]}>()
  const source=renewal?.id || (action!=='credit'?entry?.renewal:undefined)
  const task = useTask()
  const cache = useQueryClient()
  type Allocation = { key: string; kind: string; record: Option | null; amount: string }
  const split = (kind: string, record: Option | null, amount = ''): Allocation => ({
    key: crypto.randomUUID(),
    kind,
    record,
    amount,
  })
  const [rows, setRows] = useState<Allocation[]>(() => {
    if (payment)
      return payment.shares.map((s) => split('project', { id: s.id, name: s.name }, fixed(s.cents)))
    if (entry || period)
      return (entry?.splits || period?.splits || []).map((s) =>
        split(s.kind, { id: s.id, name: s.name }, action === 'credit' ? '' : fixed(s.cents)),
      )
    if (draft.site && !renewal?.shared) return [split('site', { id: draft.site, name: draft.domain||'Website operations' }, total)]
    return project ? [split('project', project,total)] : []
  })
  const actual = cents(total)
  const assigned = rows.reduce((n,r)=>n+(cents(r.amount)??0),0)
  const remaining = (actual??0)-assigned
  function selectSite(next: Option|null){
    if(service && site?.id!==next?.id && !confirm('Remove the related service '+service.name+'?')) return
    setSite(next)
    setService(null)
    if(automatic && !project) {
      setRows(next?[split('site', next, total)]:[])
      if(!next) suggest(false)
    }
  }
  function changeCustomer(next: Option|null){
    if(next && !shared && next.id!==customer?.id && (site || rows.length)){
      const incompatible=rows.filter(r=>r.kind!=='overhead' && r.record?.customer!==next.id)
      const removeSite=site && site.customer!==next.id
      const names=[...(removeSite?[site.name,service?.name]:[]),...incompatible.map(r=>r.record?.name||r.kind)].filter(Boolean)
      if(names.length && !confirm('Remove these links and shares? '+names.join(', '))) return
      if(removeSite){setSite(null);setService(null)}
      setRows(rows.filter(r=>!incompatible.includes(r)))
    }
    setCustomer(next)
  }
  function update(r: Allocation, changes: Partial<Allocation>) {
    suggest(false)
    setRows(rows.map((x) => (x === r ? { ...x, ...changes } : x)))
  }
  const identity = entry || job || linked || (action !== 'expense' ? period : undefined)
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const values = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>
    await task.run(async () => {
      const body = {
        ...values,
        action,
        intent: previous.current?.intent ?? crypto.randomUUID(),
        id: identity?.id,
        version: payment?.version ?? identity?.version,
        snapshot: payment?.snapshot,
        identity: payment?.identity,
        shared, allowRemainder:values.allowRemainder==='on',
        confirmed: values.confirmed === 'on',
        draft: isDraft,
        project: project?.id || job?.project,
        customer: customer?.id ?? (entry?.customerId?null:undefined),
        site: site?.id || draft.site || (entry?.siteId?null:undefined),
        service: service?.id===entry?.serviceId ? undefined : service?.id ?? null,
        renewal: renewal?.id,
        occurrence: ['expense','link'].includes(action) ? period?.id : undefined, occurrenceVersion:period?.version,
        interval: values.interval ? Number(values.interval) : undefined,
        startFold: values.startFold ? Number(values.startFold) : undefined,
        endFold: values.endFold ? Number(values.endFold) : undefined,
        seconds:
          manual && !timed
            ? Number(values.hours || 0) * 3600 +
              Number(values.minutes || 0) * 60 +
              Number(values.seconds || 0)
            : undefined,
        splits: rows.map((r) => ({ kind: r.kind, id: r.record?.id, amount: r.amount })),
      }
      const last=previous.current
      const prior=last && await call<{committed:boolean;result?:Claim}>(csrf,{action:'intentStatus',request:last})
      if(last && JSON.stringify(last)!==JSON.stringify(body)){
        if(prior?.committed&&prior.result){
          recover(prior.result)
          return
        }
        body.intent=crypto.randomUUID()
      }
      let saved=prior?.result
      if(!prior?.committed){
        previous.current=body
        try { saved=await call<Claim>(csrf, body) }
        catch(error){
          const conflict=(error as {conflict?:typeof warning}).conflict
          if(conflict?.candidates)warn(conflict)
          throw error
        }
      }
      await cache.invalidateQueries({ queryKey: ['websiteTerms'] })
      await cache.invalidateQueries({ queryKey: ['finance'] })
      close(saved?.reference?saved:undefined)
    })
  }
  return (
    <form className="panel financeEditor projectForm" onSubmit={submit}>
      <h3>{labels[action]}</h3>
      {renewal && (
        <p>
          {renewal.provider} · {renewal.category} · Cycle {renewal.cycle} · Renewal saved independently
        </p>
      )}
      {entry && (
        <p>
          {entry.reference} · {entry.vendor} · {usd(entry.cents)}
        </p>
      )}
      {action === 'link' && <p>Choose the posted payment for this bill. Linking keeps its existing amount and shares.</p>}
      {action === 'link' && <Picker csrf={csrf} kind="expense" renewal={source} site={draft.site} occurrence={period?.id} value={linked} choose={setLinked} />}
      {payment && (
        <>
          <p>
            Verified application · {usd(payment.cents)}. Any remainder stays unallocated. This does not
            establish a cash date.
          </p>
          <RepeatRows
            title="Project shares"
            noun="project"
            rows={rows}
            disabled={rows.length >= 100}
            add={() => {suggest(false);setRows([...rows, split('project', null,remaining>0?fixed(remaining):'')])}}
            remove={(key) => setRows(rows.filter((x) => x.key !== key))}
            render={(r) => (
              <>
                <Picker
                  csrf={csrf}
                  kind="project"
                  value={r.record}
                  choose={(record) => update(r, { record })}
                />
                <label>
                  Share in USD
                  <input
                    required
                    inputMode="decimal"
                    value={r.amount}
                    onChange={(e) => update(r, { amount: e.target.value })}
                  />
                </label>
              </>
            )}
          />
          <label>
            Assignment evidence
            <textarea required name="reason" />
          </label>
        </>
      )}
      {cost && (
        <>
          {action === 'expense' && (
            <label className="toggle">
              <input type="checkbox" checked={isDraft} onChange={(e) => setDraft(e.target.checked)} />
              Save as draft
            </label>
          )}
          <div className="financeGrid">
            {!['credit', 'allocate'].includes(action) && !(action === 'schedule' && period) && (
              <>
                <label>
                  Vendor
                  <input
                    name="vendor"
                    required
                    defaultValue={entry?.vendor || period?.vendor || renewal?.provider}
                  />
                </label>
                <label>
                  Category
                  <Select name="category" defaultValue={categories.includes(category) ? category : 'Other'}>
                    {categories.map((c) => (
                      <option key={c}>{c}</option>
                    ))}
                  </Select>
                </label>
              </>
            )}
            {action !== 'allocate' && (
              <label>
                {action === 'schedule' ? 'Expected amount' : 'Actual amount'} in USD
                <input
                  required
                  inputMode="decimal"
                  name="amount"
                  value={total}
                  onChange={(e) => {
                    const value=e.target.value
                    setTotal(value)
                    if(automatic && rows.length===1 && cents(value)!=null) setRows([{...rows[0],amount:value}])
                  }}
                />
              </label>
            )}
            {action === 'schedule'
              ? !period && (
                  <>
                    <label>
                      First expected date
                      <input required type="date" name="anchor" />
                    </label>
                    <label>
                      End date
                      <input type="date" name="until" />
                    </label>
                    <label>
                      Repeat
                      <Select name="interval">
                        {[1, 3, 6, 12].map((n) => (
                          <option key={n} value={n}>
                            Every {n} month{n === 1 ? '' : 's'}
                          </option>
                        ))}
                      </Select>
                    </label>
                  </>
                )
              : action !== 'allocate' && (
                  <>
                    <label>
                      {action === 'credit' ? 'Credit' : 'Payment'} date
                      <input
                        type="date"
                        required={!isDraft}
                        name="paid"
                        defaultValue={action === 'credit' ? '' : entry?.paid || ''}
                      />
                    </label>
                    <label>
                      Transaction reference
                      <input
                        name="transaction"
                        defaultValue={action === 'credit' ? '' : entry?.transaction}
                      />
                    </label>
                    <label>
                      Description
                      <textarea name="description" defaultValue={entry?.description} />
                    </label>
                  </>
                )}
          </div>
          {['expense','post','correct'].includes(action) && !renewal && (
            <section>
              <h4>Related records · optional</h4>
              <div className="financeGrid">
              <Picker csrf={csrf} kind="customer" value={customer} choose={changeCustomer} />
              <Picker
                csrf={csrf}
                kind="site" renewal={source}
                value={site}
                customer={customer?.id} choose={selectSite}
              />
              {site && (
                <Picker csrf={csrf} kind="service" site={site.id} value={service} choose={setService} />
              )}
              </div>
              <p>Related records help you find the expense. Shares decide where the cost counts.</p>
            </section>
          )}
          <label className="toggle"><input type="checkbox" checked={shared} onChange={e=>setShared(e.target.checked)}/>Shared across customers</label>
          {action==='credit' && entry && <div>Credit available
            {entry.limits.map(part=><p key={part.kind+part.id}>{part.name} · {usd(part.cents)}</p>)}
          </div>}
          <RepeatRows
            addLabel={rows.length?'Split cost':'Add share'}
            title="Charged to"
            noun="share"
            rows={rows}
            disabled={rows.length >= 100}
            add={() => setRows([...rows, split('project', null)])}
            remove={(key) => {suggest(false);setRows(rows.filter((x) => x.key !== key))}}
            render={(r) => (
              <>
                <label>
                  Assign to
                  <Select value={r.kind} onChange={(e) => update(r, { kind: e.target.value, record: null })}>
                    <option value="project">Project</option>
                    <option value="site">Website operations</option>
                    <option value="overhead">Business overhead</option>
                  </Select>
                </label>
                {r.kind !== 'overhead' && (
                  <Picker
                    csrf={csrf}
                    kind={r.kind} renewal={source} customer={shared?undefined:customer?.id}
                    value={r.record}
                    choose={(record) => update(r, { record })}
                  />
                )}
                <label>
                  Share in USD
                  <input
                    required
                    inputMode="decimal"
                    value={r.amount}
                    onChange={(e) => update(r, { amount: e.target.value })}
                  />
                </label>
                <Button type="button" onClick={() => update(r, { amount: total })}>
                  Full amount
                </Button>
                {remaining>0 && rows.length>1 && <Button type="button" onClick={()=>update(r,{amount:fixed(remaining+(cents(r.amount)??0))})}>Use remaining</Button>}
              </>
            )}
          />
          {actual!=null && <p className="costBalance" data-over={remaining<0} aria-live="polite">{actual>0&&<meter aria-label="Amount allocated" min={0} max={actual} value={assigned}/>}Assigned {usd(assigned)} · {remaining<0?'Over by '+usd(-remaining):'Remaining '+usd(remaining)}</p>}
          {remaining>0 && !isDraft && action!=='schedule' && <label className="toggle" key={remaining}><input type="checkbox" name="allowRemainder" required/>Leave {usd(remaining)} unallocated · business costs only</label>}
          {!isDraft && !['schedule', 'allocate'].includes(action) && (
            <>
              <label className="toggle">
                <input required type="checkbox" name="confirmed" />
                {action === 'credit'
                  ? 'Jasper received this credit'
                  : 'Jasper paid this amount on the selected date'}
              </label>
            </>
          )}
        </>
      )}
      {recovered&&<p role="alert">The earlier submission was saved. Later edits are still shown here and have not been applied.
        {recovered.reference&&<a target="_blank" rel="noopener" href={'/reports?expense='+recovered.id}> Open saved expense · {recovered.reference} ↗</a>}
      </p>}
      {warning && <section aria-label="Matching expenses">
        {warning.candidates.map(c=><p key={c.id}><a target="_blank" rel="noopener" href={'/reports?expense='+c.id}>
          {c.status==='Draft'?'Open existing draft':'Open existing expense'} · {c.reference} ↗</a></p>)}
        {warning.code==='possible_duplicate'&&<label>Separate charge · explain the difference
          <input required pattern=".*\S.*" maxLength={500} name="duplicateReason"/>
        </label>}
      </section>}
      {labor && (
        <label>
          Work category
          <input
            name="category"
            required
            defaultValue={action === 'adjust' ? job?.category : 'Development'}
          />
        </label>
      )}
      {manual && (
        <>
          <label className="toggle">
            <input type="checkbox" checked={timed} onChange={(e) => setTimed(e.target.checked)} />
            Use start and end times
          </label>
          {timed ? (
            <div className="financeGrid">
              {['start', 'end'].map((k) => (
                <div key={k}>
                  <label>
                    {k === 'start' ? 'Start' : 'End'} in business time
                    <input type="datetime-local" step="1" name={k} required />
                  </label>
                  <label>
                    Repeated hour
                    <Select name={k + 'Fold'}>
                      <option value="">Ask if ambiguous</option>
                      <option value="0">First occurrence</option>
                      <option value="1">Second occurrence</option>
                    </Select>
                  </label>
                </div>
              ))}
            </div>
          ) : (
            <div className="financeGrid">
              <label>
                Work date
                <input type="date" name="day" required defaultValue={job?.day} />
              </label>
              {['hours', 'minutes', 'seconds'].map((k, i) => (
                <label key={k}>
                  {k}
                  <input
                    type="number"
                    min="0"
                    max={i === 0 ? 24 : 59}
                    name={k}
                    defaultValue={job ? Number(duration(job.seconds).split(':')[i]) : 0}
                  />
                </label>
              ))}
            </div>
          )}
          <label className="toggle">
            <input name="confirmed" type="checkbox" />
            Confirm similar manual entry if present
          </label>
        </>
      )}
      {action === 'switch' && (
        <label className="toggle">
          <input type="checkbox" name="confirmed" required />
          Stop timing {job?.name} and start {project?.name}
        </label>
      )}
      {action === 'mileage' && (
        <>
          <label>
            Travel date
            <input name="day" required type="date" />
          </label>
          <label>
            Miles
            <input inputMode="decimal" name="miles" required />
          </label>
          <label>
            Purpose
            <input name="purpose" required />
          </label>
          {!project && <Picker csrf={csrf} kind="customer" value={customer} choose={setCustomer} />}
        </>
      )}
      {(labor || action === 'mileage') && (
        <label>
          Notes
          <textarea name="notes" defaultValue={action === 'adjust' ? job?.notes : ''} />
        </label>
      )}
      {['correct', 'reverse', 'adjust', 'credit', 'allocate', 'skip', 'discard'].includes(action) && (
        <label>
          Reason
          <textarea required name="reason" />
        </label>
      )}
      {task.error && <p role="alert">{task.error}</p>}
      <div className="financeActions">
        <Button
          disabled={task.busy}
          type="button"
          onClick={() => {
            if (confirm('Discard changes?')) close()
          }}
        >
          Cancel
        </Button>
        <Button
          variant="primary"
          disabled={
            task.busy || !!recovered || (cost && (!actual || remaining<0 || rows.some(r=>!cents(r.amount)))) ||
            rows.some((s) => s.kind !== 'overhead' && !s.record) ||
            (action === 'link' && !linked)
          }
        >
          {task.busy ? 'Saving…' : isDraft ? 'Save draft' : 'Confirm and save'}
        </Button>
      </div>
    </form>
  )
}

function ExpenseLink({claim}:{claim?:Claim}){
  if(!claim)return null
  return <Link to={'/reports?expense='+claim.id}>Expense · {claim.reference} · {claim.status} · Open expense{claim.status==='Draft'?' · Resume draft':claim.status==='Reversed'?' · review required':''}</Link>
}

export function RenewalExpense({ csrf, site, domain, renewal }: { csrf: string; site: string; domain:string; renewal: Renewal }) {
  const [action, choose] = useState('')
  if (!useAdministrator()) return null
  if (renewal.expense && ['Posted','Draft'].includes(renewal.expense.status)) return <ExpenseLink claim={renewal.expense}/>
  return (
    <div className="finance">
      <ExpenseLink claim={renewal.expense}/>
      {action ? (
        <Editor csrf={csrf} draft={{ action, renewal, site, domain }} close={() => choose('')} />
      ) : (
        <div className="financeActions">
          <Button onClick={() => choose('expense')}>Record Expense</Button>
          Already recorded? <Button onClick={() => choose('link')}>Link existing expense</Button>
        </div>
      )}
    </div>
  )
}

function Receipts({ csrf, entry }: { csrf: string; entry: Entry }) {
  const cache = useQueryClient()
  const task = useTask()
  const [file, select] = useState<File>()
  const [intent, renew] = useState(() => crypto.randomUUID())
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (!file) return
    const form = e.currentTarget
    task.run(async () => {
      const body = new FormData()
      const digest = await crypto.subtle.digest('SHA-256', await file.arrayBuffer())
      body.set('file', file)
      body.set('expense', entry.id)
      body.set('intent', intent)
      body.set('digest', Array.from(new Uint8Array(digest), (x) => x.toString(16).padStart(2, '0')).join(''))
      await call(csrf, body)
      form.reset()
      select(undefined)
      renew(crypto.randomUUID())
      await cache.invalidateQueries({ queryKey: ['finance'] })
    })
  }
  return (
    <details>
      <summary>Private receipts ({entry.receipts.length})</summary>
      {entry.receipts.map((r) => (
        <p key={r.id}>
          <a href={'/api/finance/receipt/' + r.id} download>
            Revision {r.number} · {r.name}
          </a>
        </p>
      ))}
      <form onSubmit={submit}>
        <label>
          Upload private receipt
          <input
            type="file"
            accept="image/png,image/jpeg,image/webp,application/pdf,text/plain,text/csv"
            disabled={task.busy}
            onChange={(e) => {
              renew(crypto.randomUUID())
              select(e.target.files?.[0])
            }}
          />
        </label>
        {task.error && <p role="alert">{task.error}</p>}
        <Button disabled={!file || task.busy}>{task.busy ? 'Uploading…' : 'Save receipt'}</Button>
      </form>
    </details>
  )
}

function History({ csrf, id }: { csrf: string; id: string }) {
  const [page, go] = useState(1)
  const [open, setOpen] = useState(false)
  const when = useBusinessDate()
  const history = useQuery({
    queryKey: ['finance', 'history', id, page],
    enabled: open,
    queryFn: () =>
      call<{
        items: {
          actor: string
          created: string
          action: string
          reason: string
          snapshot: { values: Partial<Entry> }
        }[]
        more: boolean
      }>(csrf, { action: 'history', id, page }),
  })
  return (
    <details onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>Change history</summary>
      {history.isError ? (
        <Button onClick={() => history.refetch()}>Retry history</Button>
      ) : !history.data ? (
        <p>Loading…</p>
      ) : (
        <>
          {history.data.items.map((h) => (
            <p key={h.created}>
              {when(h.created)} · {h.actor} · {labels[h.action] || h.action}
              {h.snapshot.values.cents != null && ' · ' + usd(h.snapshot.values.cents)} · {h.reason}
            </p>
          ))}
          <Pages page={page} go={go} more={history.data.more} />
        </>
      )}
    </details>
  )
}

function pageNumber(params:URLSearchParams,key:string){
  return Math.min(100000,Math.max(1,parseInt(params.get(key)||'1',10)||1))
}

function Pages({ page, go, more }: { page: number; go: (n: number) => void; more: boolean }) {
  return (
    <div className="financeActions">
      {page > 1 && <Button onClick={() => go(page - 1)}>Previous</Button>}
      {more && <Button onClick={() => go(page + 1)}>Next</Button>}
    </div>
  )
}

function Register({ csrf, project, month, edit }: Props & { month: string; edit: (d: Draft) => void }) {
  const [page, go] = useState(1)
  const [q, find] = useState('')
  const [params,navigate]=useSearchParams()
  const expense=project?null:params.get('expense')
  function unfocus(){
    if(!expense)return
    const next=new URLSearchParams(params)
    next.delete('expense')
    next.set('finance','Expenses')
    navigate(next,{replace:true})
  }
  const [all, show] = useState(false)
  const query = useQuery({
    queryKey: ['finance', 'register', project?.id, month, page, q, all, expense],
    queryFn: ({ signal }) =>
      call<{ items: Entry[]; more: boolean }>(
        csrf,
        { action: 'register', project: project?.id, month, page, q, all, expense },
        signal,
      ),
  })
  return (
    <div>
      {expense&&<Button onClick={unfocus}>All expenses</Button>}
      <label>
        Search expenses
        <input
          type="search"
          value={q}
          placeholder="Vendor or reference"
          onChange={(e) => {
            unfocus()
            find(e.target.value)
            go(1)
          }}
        />
      </label>
      {month && (
        <label className="toggle">
          <input
            type="checkbox"
            checked={all}
            onChange={(e) => {
              show(e.target.checked)
              go(1)
            }}
          />
          Include all dates
        </label>
      )}
      {query.isError ? (
        <Button onClick={() => query.refetch()}>Retry expenses</Button>
      ) : !query.data ? (
        <p>Loading expenses…</p>
      ) : (
        <>
          {!query.data.items.length && <p>No matching expenses.</p>}
          {query.data.items.map((e) => (
            <article key={e.id}>
              <h4>
                {e.vendor} · {usd(e.credit ? -e.cents : e.cents)}
              </h4>
              <p>
                {e.reference} · {e.paid || 'Undated'} · {e.category} · {e.status}
                {e.credit && ' · Credit for ' + e.credit}
              </p>
              <p>
                {e.customer&&<Link to={'/customers/'+e.customerId}>{e.customer} </Link>}
                {e.site&&<Link to={'/websites/'+e.siteId}>{e.site} </Link>}
                {[e.service, e.transaction, e.description].filter(Boolean).join(' · ')}
              </p>
              {project && <p>Your share {usd(e.share)} of {usd(e.cents)}</p>}
              {e.splits.map((s) => (
                <p key={s.kind + s.id}>
                  {s.id?<Link to={(s.kind==='site'?'/websites/':'/projects/')+s.id}>{s.name}</Link>:s.name} · {usd(s.cents)}
                </p>
              ))}
              <Receipts csrf={csrf} entry={e} />
              <History csrf={csrf} id={e.id} />
              <div className="financeActions">
                {(e.status === 'Draft'
                  ? ['post','discard']
                  : e.status === 'Posted'
                    ? e.credit
                      ? ['reverse']
                      : ['correct', 'credit', 'allocate', 'reverse']
                    : []
                ).map((action) => (
                  <Button key={action} onClick={() => edit({ entry: e, action })}>
                    {labels[action]}
                  </Button>
                ))}
              </div>
            </article>
          ))}
          <Pages page={page} go={go} more={query.data.more} />
        </>
      )}
    </div>
  )
}

function Recurring({
  csrf,
  edit,
  mutate,
}: {
  csrf: string
  edit: (d: Draft) => void
  mutate: (b: object) => void
}) {
  const [params,navigate]=useSearchParams()
  const pages:Record<string,number>={}
  for(const key of ['schedulePage','forecastPage','historyPage','reviewPage'])pages[key]=pageNumber(params,key)
  function turn(next:Record<string,number>){
    const url=new URLSearchParams(params)
    for(const [k,n] of Object.entries(next))url.set(k,String(n))
    navigate(url,{replace:true})
  }
  const q = useQuery({
    queryKey: ['finance', 'review', pages],
    queryFn: () =>
      call<{
        mismatchCount:number; mismatches:Claim[]
        forecasts: { id: string; site:string; category: string; vendor: string; cents: number | null; due: string }[]
        history: { id: string; vendor: string; nominal: string; state: string; expense?:Claim }[]
        occurrences: Period[]
        schedules: Period[]
        more: Record<string,boolean>
      }>(csrf, { action: 'review', ...pages }),
  })
  const controls=(key:string)=><Pages page={pages[key+'Page']||1} more={!!q.data?.more[key]}
    go={n=>turn({...pages,[key+'Page']:n})}/>
  if (q.isError) return <Button onClick={() => q.refetch()}>Retry upcoming expenses</Button>
  if (!q.data) return <p>Loading upcoming expenses…</p>
  return (
    <>
      <Button onClick={() => edit({ action: 'schedule' })}>Add recurring expense</Button>
      {!!q.data.mismatchCount&&<details><summary>Review renewal allocations · {q.data.mismatchCount}</summary>
        <p>Current website coverage differs from these allocations. Historical costs are unchanged.</p>
        {q.data.mismatches.map(c=><p key={c.id}><ExpenseLink claim={c}/></p>)}{controls('flags')}</details>}
      <h3>Review payments</h3>
      {!q.data.occurrences.length && <p>No recurring payments awaiting review.</p>}
      {q.data.occurrences.map((p) => (
        <article key={p.id}>
          <strong>
            {p.nominal} · {p.vendor} · Expected {usd(p.cents)}
          </strong>
          <ExpenseLink claim={p.expense}/>
          {p.expense?.status!=='Draft' && <div className="financeActions">
            <Button onClick={() => edit({ period: p, action: 'expense' })}>Record payment</Button>
            Already recorded? <Button onClick={()=>edit({period:p,action:'link'})}>Link existing expense</Button>
            <Button onClick={() => edit({ period: p, action: 'skip' })}>Skip occurrence</Button>
          </div>}
        </article>
      ))}
      {controls('review')}
      <details open={pages.forecastPage>1}>
        <summary>Website renewal decisions</summary>
        {!q.data.forecasts.length && <p>No upcoming Jasper-paid renewals.</p>}
        {q.data.forecasts.map((r) => (
          <p key={r.id}>
            {r.site&&<Link to={'/websites/'+r.site+'?decision='+r.id}>Review renewal</Link>} {r.due} · {r.category} · {r.vendor} ·{' '}
            {r.cents == null ? 'Cost unknown' : 'Projected ' + usd(r.cents)}
          </p>
        ))}
        {controls('forecast')}
      </details>
      <details open={pages.historyPage>1}>
        <summary>Occurrence history</summary>
        {q.data.history.map((r) => (
          <p key={r.id}>
            {r.nominal} · {r.vendor} · {r.state} <ExpenseLink claim={r.expense}/>
          </p>
        ))}
        {controls('history')}
      </details>
      <h3>Recurring expenses</h3>
      {q.data.schedules.map((p) => (
        <article key={p.id}>
          <strong>
            {p.vendor} · {usd(p.cents)} every {p.interval} month{p.interval === 1 ? '' : 's'}
          </strong>
          <p>{p.paused ? 'Paused' : p.next ? 'Next expected · ' + p.next : 'Ended'}</p>
          <div className="financeActions">
            <Button onClick={() => edit({ period: p, action: 'schedule' })}>Edit future expenses</Button>
            <Button
              onClick={() => mutate({ action: 'pause', id: p.id, version: p.version, paused: !p.paused })}
            >
              {p.paused ? 'Resume' : 'Pause'}
            </Button>
          </div>
        </article>
      ))}
      {controls('schedule')}
    </>
  )
}

function Timer({ timer, stop }: { timer: Job; stop: () => void }) {
  const [now, tick] = useState(Date.now())
  useEffect(() => {
    const t = setInterval(() => tick(Date.now()), 1000)
    return () => clearInterval(t)
  }, [])
  const seconds = Math.max(0, Math.floor((now - Date.parse(timer.start)) / 1000))
  return (
    <div className="financeActions">
      <strong>
        <Link to={'/projects/'+timer.project}>{timer.name}</Link> · {duration(seconds)}
      </strong>
      {seconds >= 43200 && <span role="alert">Check this long timer.</span>}
      <Button disabled={seconds===0} onClick={stop}>Stop timer</Button>
    </div>
  )
}

export function Finance({ csrf, project }: Props) {
  const admin = useAdministrator()
  const cache = useQueryClient()
  const task = useTask()
  const when = useBusinessDate()
  const [params,navigate]=useSearchParams()
  const month=!project && /^\d{4}-(0[1-9]|1[012])$/.test(params.get('month')||'')?params.get('month')! : ''
  function view(key:string,value:string){
    const next=new URLSearchParams(params)
    if(!next.has('finance'))next.set('finance',tab)
    if(key==='month')next.delete('costPage')
    next.set(key,value)
    next.delete('expense')
    navigate(next,{replace:true})
  }
  const [draft, edit] = useState<Draft>()
  const [saved,setSaved]=useState<Claim>()
  const requested=params.get('finance')||'Summary'
  const tab=!project && admin && params.has('expense')?'Expenses':
    (['Summary','Labor and mileage',...(admin?['Expenses','Evidence',...(!project?['Upcoming']:[])]:[])].includes(requested)?requested:'Summary')
  const sourcePage=pageNumber(params,'costPage')
  const sourceGo=(n:number)=>view('costPage',String(n))
  const [workPage,workGo]=useState(1)
  const [tripPage,tripGo]=useState(1)
  const [page, go] = useState(1)
  const scope = { project: project?.id, month, page, sourcePage,workPage,tripPage }
  const q = useQuery({
    queryKey: ['finance', 'summary', admin, scope],
    queryFn: ({ signal }) => call<Summary>(csrf, { action: 'summary', ...scope }, signal),
    refetchInterval: 30000,
    retry: false,
  })
  function mutate(body: object) {
    task.run(async () => {
      await call(csrf, { ...body, intent: crypto.randomUUID() })
      await cache.invalidateQueries({ queryKey: ['finance'] })
    })
  }
  if (draft)
    return (
      <section className="finance projectArea">
        <Editor {...{ csrf, project, draft }} close={(result) => {setSaved(result);edit(undefined)}} />
      </section>
    )
  if (q.isError)
    return (
      <p role="alert">
        Activity unavailable. <Button onClick={() => q.refetch()}>Retry</Button>
      </p>
    )
  if (!q.data) return <p role="status">Loading activity…</p>
  const r = q.data
  const labor = r.labor
  const owner = admin && r.administrator
  const timer = labor.timer
  const tabs = [
    'Summary',
    ...(owner ? ['Expenses', ...(!project ? ['Upcoming'] : []), 'Evidence'] : []),
    'Labor and mileage',
  ]
  const select = (name: string) => {
    setSaved(undefined)
    view('finance',name)
    go(1)
  }
  function csv() {
    task.run(async () => {
      try {
        const file = await call<Blob>(csrf, { action: 'download', preview: r.preview, ...scope })
        const url = URL.createObjectURL(file)
        const a = document.createElement('a')
        a.href = url
        a.download = 'operating-report.csv'
        a.click()
        setTimeout(() => URL.revokeObjectURL(url), 10000)
      } catch (e) {
        await q.refetch()
        throw e
      }
    })
  }
  return (
    <section className="finance">
      {owner&&saved&&<p role="status" tabIndex={-1} ref={el=>{if(el&&document.activeElement===document.body)el.focus()}}>Saved {saved.reference} · <Link to={'/reports?expense='+saved.id}>Open expense</Link></p>}
      <h2>{project ? (owner ? 'Project contribution' : 'Time and mileage') : 'Profitability'}</h2>
      {!project && (
        <label>
          Business month
          <input
            type="month"
            value={month || r.first?.slice(0, 7) || ''}
            onChange={(e) => {
              view('month',e.target.value)
              workGo(1);tripGo(1)
              go(1)
            }}
          />
        </label>
      )}
      <div className="financeActions">
        {tabs.map((t) => (
          <Button key={t} aria-pressed={t === tab} onClick={() => select(t)}>
            {t}
          </Button>
        ))}
      </div>
      {task.error && <p role="alert">{task.error}</p>}
      {timer && (
        <Timer timer={timer} stop={() => mutate({ action: 'stop', id: timer.id, version: timer.version })} />
      )}
      {owner && tab === 'Summary' && (
        <>
          <dl className="financeGrid">
            {[
              ['Collected', r.evidence.collections == null ? 'Unavailable' : usd(r.evidence.collections)],
              ['Costs', usd(r.costs)],
              [
                project ? 'Contribution' : 'Operating result',
                r.contribution == null ? 'Unavailable' : usd(r.contribution),
              ],
              ...(project
                ? [
                    [
                      'Per hour',
                      !labor.seconds ? 'No hours logged' : r.hourly == null ? 'Unavailable' : usd(r.hourly),
                    ],
                  ]
                : []),
            ].map(([label, value]) => (
              <div key={label}>
                <dt>{label}</dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
          <p>
            {project
              ? 'Lifetime before overhead, owner labor and income taxes. '
              : 'Posted expenses include overhead and unallocated costs. '}
            {r.evidence.collections == null
              ? r.evidence.undated!=null?usd(r.evidence.undated)+' applied to invoices. Payment dates unavailable.':'Collection evidence incomplete.'
              : r.margin != null
                ? 'Margin · ' + r.margin + '%'
                : ''}
          </p>
          <div className="financeActions">
            <Button onClick={() => select('Evidence')}>Review missing evidence</Button>
            <Button onClick={csv} disabled={task.busy}>
              Download CSV
            </Button>
          </div>
          <details open={sourcePage>1}>
            <summary>Posted costs · {r.sourceCount} entries · {usd(r.costs)}</summary>
            {r.source.map(([ref,version,value,day,category,vendor,id,parent,credit])=>
              <p key={id}><Link to={'/reports?expense='+id}>{ref}</Link> · {day} · {vendor} · {category} · {credit?'Credit':'Posted'} · {usd(value)}{project?' of '+usd(parent):''} · Revision {version}</p>)}
            <Pages page={sourcePage} go={sourceGo} more={r.sourceMore}/>
          </details>
          {!project && (
            <>
              <details>
                <summary>Expense categories and overhead</summary>
                {Object.entries(r.breakdown).map(([k, n]) => (
                  <p key={k}>
                    {k} · {usd(n)}
                  </p>
                ))}
                <p>Business overhead · {usd(r.overhead)}</p>
                <p>Unallocated · {usd(r.unallocated)}</p>
                {Object.entries(r.sites).map(([k, n]) => (
                  <p key={k}>
                    Website operations · <Link to={'/websites/'+k}>{n.name}</Link> · {usd(n.cents)}
                  </p>
                ))}
              </details>
              <details>
                <summary>Project comparisons</summary>
                {!r.comparisons.length && <p>No allocations or time this month.</p>}
                {r.comparisons.map((p) => (
                  <p key={p.id}>
                    <Link to={'/projects/' + p.id}>{p.name}</Link> · {usd(p.costs)} · {duration(p.seconds)}
                  </p>
                ))}
              </details>
            </>
          )}
        </>
      )}
      {owner && tab === 'Evidence' && (
        <>
          <h3>Financial review</h3>
          <p>
            Verified undated applications ·{' '}
            {r.evidence.undated == null ? 'Unavailable' : usd(r.evidence.undated)}
          </p>
          <p>
            These invoice observations cannot establish dated collections. Review the payment date, gross
            amount, taxes, fees and refunds in Inkvoice.
          </p>
          {r.evidence.reasons.map((code) => (
            <p key={code}>{code.replaceAll('_', ' ')}</p>
          ))}
          {r.evidence.oldest && <p>Oldest verification · {when(r.evidence.oldest)}</p>}
          <p>Applications · {r.evidence.count} · Excluded · {r.evidence.excluded}</p>
          {r.evidence.payments.map((p) => (
            <article key={p.identity}>
              <p>
                {usd(p.cents)} · {when(p.checked)}{' '}
                {p.project && <Link to={'/projects/' + p.project}>Project</Link>}
              </p>
              {!project &&
                p.shares.map((s) => (
                  <p key={s.id}>
                    {s.name} · {usd(s.cents)}
                  </p>
                ))}
              {!project && p.remainder > 0 && <p>Unallocated · {usd(p.remainder)}</p>}
              {!project && !p.stale && p.cents > 0 && (
                <Button onClick={() => edit({ action: 'paymentReview', payment: p })}>
                  Review payment allocation
                </Button>
              )}
            </article>
          ))}
        </>
      )}
      {owner && tab === 'Evidence' && <Pages page={page} go={go} more={r.evidence.more} />}
      {owner && tab === 'Upcoming' && <Recurring csrf={csrf} edit={edit} mutate={mutate} />}
      {(tab === 'Summary' || tab === 'Labor and mileage') && (
        <p>
          {labor.seconds ? duration(labor.seconds) : 'No hours logged'} · {fixed(labor.miles)} miles
          {labor.running && <strong className="onClock"> · Timer running</strong>}
        </p>
      )}
      <div className="financeActions">
        {owner && ['Summary', 'Expenses'].includes(tab) && (
          <Button variant="primary" onClick={() => edit({ action: 'expense' })}>
            Add expense
          </Button>
        )}
        {['Summary', 'Labor and mileage'].includes(tab) && (
          <>
            {project && (
              <>
                <Button onClick={() => edit({ action: 'time' })}>Log time</Button>
                {timer?.project !== project.id && (
                  <Button
                    onClick={() => edit({ action: timer ? 'switch' : 'start', job: timer || undefined })}
                  >
                    {timer ? 'Stop and switch' : 'Start timer'}
                  </Button>
                )}
              </>
            )}
            <Button onClick={() => edit({ action: 'mileage' })}>Record mileage</Button>
          </>
        )}
      </div>
      {owner && tab === 'Expenses' && (
        <Register key={month} {...{ csrf, project, edit }} month={month || r.first?.slice(0, 7) || ''} />
      )}
      {tab === 'Labor and mileage' && (
        <>
          {labor.abandoned.map((t) => (
            <article key={t.id}>
              {t.actor} · {t.name} · Disabled account
              <details className="timerReview">
                <summary>Stop abandoned timer</summary>
                <form onSubmit={event=>{
                  event.preventDefault()
                  const reason=String(new FormData(event.currentTarget).get('reason')||'').trim()
                  if(reason)mutate({action:'stop',id:t.id,version:t.version,reason})
                }}>
                  <label>Reason for stopping this timer<input name="reason" required pattern=".*\S.*" maxLength={500}/></label>
                  <Button type="button" disabled={task.busy} onClick={e=>e.currentTarget.closest('details')?.removeAttribute('open')}>Cancel</Button>
                  <Button variant="primary" pending={task.busy}>Confirm stop</Button>
                </form>
              </details>
            </article>
          ))}
          {labor.work.map((w) => (
            <article key={w.id}>
              {w.day} · {w.name} · {w.actor} · {w.category} · {duration(w.periodSeconds)}
              {w.periodSeconds !== w.seconds && ' this month'}
              {w.long && <strong> Check long entry</strong>}
              <p>{w.notes}</p>
              {w.own && <Button onClick={() => edit({ action: 'adjust', job: w })}>Correct time</Button>}
              {owner && <History csrf={csrf} id={w.id} />}
            </article>
          ))}
          <Pages page={workPage} go={workGo} more={labor.more} />
          {labor.trips.map((t) => (
            <article key={t.id}>
              {t.day} · {t.purpose} · {t.actor} · {fixed(t.hundredths)} miles
            </article>
          ))}
          <Pages page={tripPage} go={tripGo} more={labor.moreTrips} />
        </>
      )}
      <small>
        {r.zone} · {when(r.asOf)}
      </small>
    </section>
  )
}
