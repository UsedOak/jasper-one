import { useEffect, useState, type FormEvent } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Button } from './Button'
import { statusName } from './Readiness'
import './provider-links.css'

const purposes = {
  quote: 'Quote',
  deposit: 'Deposit invoice',
  balance: 'Balance invoice',
  invoice: 'Invoice',
  agreement: 'Agreement',
  coverage: 'Service coverage',
}
type Purpose = keyof typeof purposes
const sources = { inkvoice: 'Inkvoice', docuseal: 'DocuSeal' }
type Source = keyof typeof sources
const types = {
  auto: 'Automatic',
  scope: 'Scope of work',
  acceptance: 'Project acceptance',
  master: 'Master service agreement',
  other: 'Other agreement',
}
type Item = {
  category?: string
  group?: string
  documents?: string[]
  created?: string
  provider: Source
  payments: string[] | null
  id: string
  version: number
  purpose: Purpose | null
  title?: string
  checked: string | null
  enabled: boolean
  stale: boolean
  problem: string
  state: string | null
  detail: string
  due: string | null
  valid: boolean
  history: { at: string; action: string; state: string | null; detail: string | null }[]
  nameWarning?: boolean
  busy: boolean
}
type Candidate = {
  documentTitle?: string
  documents?: string[]
  provider: Source
  purposes: Purpose[]
  why?: string
  id: string
  title: string
  kind: 'submission' | 'quote' | 'invoice'
}
type Data = { templates?: {id:string; name:string; version:number; category:string; platform:string; percent:number}[] | null; customerVersion?: number | null; activation?: string | null; syntheticProject?: string | null; trial?: string | null; workflow?: string | null; candidates: Candidate[]; discovery: string[]; items: Item[]; providers: string[] }
type Props = { csrf: string; subject: string; id: string; version: number; restricted: boolean }
export function ProviderLinks(props: Props) {
  const [open, setOpen] = useState(false)
  return (
    <details className="providerLinks" onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>{props.subject==='opportunity'?'Manage links · Billing & agreements':'Billing & agreements'}</summary>
      {open && <Panel key={props.id} {...props} />}
    </details>
  )
}
function Progress({ data }: { data: Data }) {
  const checks = [
    ['quote', 'Quote'],
    ['agreement', 'Agreement'],
    ['deposit', 'Deposit'],
    ['balance', 'Final balance'],
    ['acceptance', 'Project acceptance'],
  ] as const
  return (
    <section aria-label="Opportunity progress" className="providerProgress">
      <strong>{data.workflow || 'Tracking only'}</strong>
      {data.trial && (
        <div role="status">
          <strong>Synthetic verification</strong>
          <p>{data.trial}</p>
          <small>Operator acceptance simulates customer approval. No work is authorized.</small>
        </div>
      )}
      <dl>
        {checks.map(([purpose, label]) => {
          const rows = data.items.filter(item =>
            (item.purpose === 'agreement' && item.group === 'Project acceptance' ? 'acceptance' : item.purpose) === purpose)
          if (!rows.length && (purpose === 'acceptance' || purpose === 'balance')) return null
          const status = rows.map((item) =>
            !item.valid || item.problem ? 'Review required'
              : !item.enabled ? 'Paused'
              : !item.checked ? 'Awaiting check'
              : item.stale ? 'Check overdue'
              : statusName(item.purpose,item.state,item.group),
          )
          return (
            <div key={purpose}>
              <dt>{label}</dt>
              <dd>{status.length ? status.join(' · ') : 'Not linked'}</dd>
            </div>
          )
        })}
      </dl>
      <small>Only a designated deposit counts toward kickoff. Provider status alone cannot authorize work.</small>
    </section>
  )
}

function Panel({ id, csrf, subject, version, restricted }: Props) {
  const url = '/api/provider-links/' + subject + '/' + id
  const cache = useQueryClient()
  const queryKey = ['provider-links', subject, id]
  const result = useQuery<Data>({
    queryKey,
    refetchInterval: 30000,
    retry: false,
    queryFn: async ({ signal }) => {
      const r = await fetch(url, { signal, cache: 'no-store' })
      if (!r.ok) throw new Error('Could not load linked records.')
      return r.json()
    },
  })
  const [edit, set] = useState<{
    action: 'review' | 'refresh' | 'unlink' | 'classify' | 'synthetic'
    activation?: string
    item?: Item
    source: Source
  }>()
  const [selected, choose] = useState('')
  const [busy, wait] = useState(false)
  const [error, fail] = useState('')
  const [notice, say] = useState('')
  const data = result.data
  useEffect(() => {
    if (data?.customerVersion && data.customerVersion > version) {
      void cache.invalidateQueries({ queryKey: ['customer'] })
      void cache.invalidateQueries({ queryKey: ['projects'] })
    }
  }, [cache, data?.customerVersion, version])
  if (result.isError)
    return (
      <p role="alert">
        Linked records unavailable. <Button onClick={() => result.refetch()}>Retry</Button>
      </p>
    )
  if (!data) return <p role="status">Loading linked records…</p>
  const candidates = data.candidates.filter((c) => c.provider === edit?.source)
  const candidate = candidates.find((c) => c.id === selected)
  const options = candidate?.purposes ?? []
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (!edit || busy) return
    const fields = Object.fromEntries(new FormData(e.currentTarget))
    const { action, item } = edit
    wait(true)
    fail('')
    try {
      const r = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
        body: JSON.stringify({
          ...fields,
          version,
          action,
          id: item?.id,
          revision: edit.activation ?? item?.version,
        }),
      })
      if (!r.ok) {
        const body = await r.json()
        fail(
          r.status === 403
            ? 'Access restricted.'
            : body.detail || 'Check your entry and reload this record.',
        )
        if (r.status === 409) void result.refetch()
        return
      }
      await cache.cancelQueries({ queryKey })
      cache.setQueryData(queryKey, await r.json())
      if (subject === 'opportunity') void cache.invalidateQueries({ queryKey: ['readiness', id] })
      void cache.invalidateQueries({ queryKey: ['agreements'] })
      set(undefined)
      say(
        action === 'synthetic'
          ? 'Synthetic kickoff enabled. The scheduler will check the evidence.'
          : action === 'classify'
          ? 'Document type saved.'
          : action === 'unlink'
            ? 'Link removed. History retained.'
            : action === 'refresh'
              ? 'Check queued for the next available sync.'
              : 'Link saved. Check the first sync result.',
      )
    } catch {
      fail('Unable to confirm the change. Reload before retrying.')
    } finally {
      wait(false)
    }
  }

  return (
    <div className="providerBody">
      {subject === 'opportunity' && !restricted && data.items.length > 0 ? (
        <Progress data={data} />
      ) : (
        <p>Read-only development tracking. These records cannot authorize work or send documents.</p>
      )}
      {!restricted && data.syntheticProject && (
        <Link to={'/projects/' + data.syntheticProject}>Open synthetic project</Link>
      )}
      {!restricted && data.templates?.length === 0 && <p>Enable a kickoff template in Workflows with a deposit percentage matching this invoice.</p>}
      {!restricted && data.activation && !edit && (
        <Button onClick={() => {
          say('')
          fail('')
          set({ action: 'synthetic', source: 'inkvoice', activation: data.activation! })
        }}>Enable synthetic kickoff</Button>
      )}
      {edit?.action === 'synthetic' && (
        <form onSubmit={submit}>
          {edit.activation !== data.activation ? <p role="alert">The evidence changed. Cancel and review the current records.</p> : data.templates ? <>
            <strong>Enable automatic test project creation?</strong>
            <p>Jasper One will create one project after quote acceptance, full deposit and signed scope verification. This revision stays attached to the opportunity.</p>
            <label>Kickoff template<select name="template" required defaultValue="">
              <option value="" disabled>Choose a matching template</option>
              {data.templates.map(t=><option key={t.id} value={t.id}>{t.name} · v{t.version} · {t.platform} · {t.percent}% deposit</option>)}
            </select></label>
          </> : <><strong>Enable automatic kickoff for JO7-02?</strong>
          <p>Use the $200 invoice as the test deposit. Once the $400 quote is accepted, the deposit is paid and both signed evidence files are archived, Jasper One will advance the opportunity and create one test project.</p>
          <p>Domain and hosting tasks start immediately. The first preview is due 72 hours after the last qualifying event. No purchases or messages will be sent.</p></>}
          <label>Reason for this change<input required maxLength={240} name="reason" /></label>
          {error && <p role="alert">{error}</p>}
          <div className="providerButtons">
            <Button type="button" disabled={busy} onClick={() => {set(undefined); fail('')}}>Cancel</Button>
            <Button variant="primary" disabled={busy || edit.activation !== data.activation}>{busy ? 'Saving…' : 'Confirm synthetic kickoff'}</Button>
          </div>
        </form>
      )}
      {!data.providers.length && (
        <p>Automatic checks are off. An Administrator can enable them in Integrations.</p>
      )}
      {!data.items.length && <small>No linked records yet.</small>}
      {(['inkvoice', 'docuseal'] as const).map((source) => {
        const items = data.items.filter((item) => item.provider === source)
        const unmatched = data.candidates.filter((c) => c.provider === source)
        const title = sources[source]
        return (
          <section key={source} aria-label={title} className="providerGroup">
            <h3>
              {title} ·{' '}
              {source === 'inkvoice'
                ? 'Quotes, invoices & payments'
                : 'Agreements & service coverage'}
            </h3>
            <small>
              {data.discovery.includes(source)
                ? 'Automatic discovery on'
                : data.providers.includes(source)
                  ? 'Discovery off'
                  : 'Sync paused'}
            </small>
            {items.map((item) => (
              <div className="providerItem" key={item.id}>
                <strong>{item.purpose ? purposes[item.purpose] : 'Check document source'}</strong>
                {item.group && <strong>{item.group}</strong>}
                {item.title && <span>{item.title}</span>}
                {item.nameWarning && (
                  <small>
                    Verified Inkvoice customer ID. The billing name differs from Jasper One.
                  </small>
                )}
                {item.created && <small>Created {new Date(item.created).toLocaleString()}</small>}
                {item.documents
                  ?.filter((name) => name !== item.title)
                  .map((name) => (
                    <small key={name}>{name}</small>
                  ))}
                <b>
                  {!item.enabled
                    ? 'Paused'
                    : item.problem
                      ? 'Review required'
                      : item.busy
                        ? 'Checking'
                        : !item.checked
                          ? 'Queued'
                          : item.stale
                            ? 'Stale'
                            : 'Checked'}
                  {item.state ? ' · ' + statusName(item.purpose,item.state,item.group) : ''}
                </b>
                {item.detail && <span>{item.detail}</span>}
                {source === 'inkvoice' &&
                  item.payments &&
                  (item.payments.length ? (
                    <details>
                      <summary>Payments ({item.payments.length})</summary>
                      <ul>
                        {item.payments.map((amount, index) => (
                          <li key={index}>{amount}</li>
                        ))}
                      </ul>
                    </details>
                  ) : (
                    <small>No payments recorded at last check.</small>
                  ))}
                {item.checked && (
                  <small>Last success {new Date(item.checked).toLocaleString()}</small>
                )}
                {item.problem && <p role="alert">{item.problem}</p>}
                {item.due && !item.busy && (
                  <small>Next check due {new Date(item.due).toLocaleString()}</small>
                )}
                {item.history?.length > 0 && (
                  <details>
                    <summary>Recent checks and changes</summary>
                    {item.history.map((event) => (
                      <p key={event.at}>
                        <small>{new Date(event.at).toLocaleString()}</small>
                        <br />
                        {(event.state && statusName(item.purpose,event.state,item.group)) ||
                          (event.action === 'classify'
                            ? 'Document type changed'
                            : event.action === 'refresh'
                              ? 'Refresh requested'
                              : 'Review required')}
                        {event.detail ? ' · ' + event.detail : ''}
                      </p>
                    ))}
                  </details>
                )}
                {!edit && (
                  <div className="providerButtons">
                    {source === 'docuseal' && item.valid && !restricted && (
                      <Button
                        disabled={item.busy}
                        onClick={() => {
                          say('')
                          set({ action: 'classify', item, source })
                        }}
                      >
                        Set document type
                      </Button>
                    )}
                    {item.enabled && item.valid && !restricted && (
                      <Button
                        disabled={item.busy}
                        onClick={() => {
                          say('')
                          set({ action: 'refresh', item, source })
                        }}
                      >
                        Refresh
                      </Button>
                    )}
                    <Button
                      onClick={() => {
                        say('')
                        set({ action: 'unlink', item, source })
                      }}
                    >
                      Unlink
                    </Button>
                  </div>
                )}
              </div>
            ))}
            {!restricted && !edit && unmatched.length > 0 && (
              <Button
                onClick={() => {
                  choose('')
                  say('')
                  set({ action: 'review', source })
                }}
              >
                Review unmatched {title} {source === 'inkvoice' ? 'billing records' : 'agreements'}{' '}
                ({unmatched.length})
              </Button>
            )}
            {edit?.source === source && edit.action !== 'synthetic' && (
              <form onSubmit={submit} autoComplete="off">
                {edit.action === 'classify' ? (
                  <>
                    <strong>{edit.item?.title || 'DocuSeal submission'}</strong>
                    <label>
                      Document type
                      <select required name="category" defaultValue={edit.item?.category ?? 'auto'}>
                        {Object.entries(types).map(([value, label]) => (
                          <option key={value} value={value}>
                            {label}
                          </option>
                        ))}
                      </select>
                    </label>
                    <small>
                      Automatic uses the synced titles. A selected type stays in Jasper One when a
                      title changes.
                    </small>
                  </>
                ) : edit.action === 'review' ? (
                  <>
                    <small>Confirm only documents that belong to this customer and job.</small>
                    <label>
                      Unmatched {title} document
                      <select
                        name="candidate"
                        required
                        value={candidate?.id || ''}
                        onChange={(e) => choose(e.target.value)}
                      >
                        <option value="">Select a document</option>
                        {candidates.map((c) => (
                          <option key={c.id} value={c.id}>
                            {c.title}
                          </option>
                        ))}
                      </select>
                    </label>
                    {candidate && (
                      <div role="status">
                        <strong>{candidate.title}</strong>
                        {candidate.documents
                          ?.filter((name) => name !== candidate.documentTitle)
                          .map((name) => (
                            <small key={name}>{name}</small>
                          ))}
                        {candidate.why && <p>{candidate.why}</p>}
                      </div>
                    )}
                    {candidate && (
                      <label>
                        {title} purpose
                        <select key={candidate.id} name="purpose" required>
                          {options.map((k) => (
                            <option key={k} value={k}>
                              {purposes[k]}
                            </option>
                          ))}
                        </select>
                      </label>
                    )}
                    {candidate?.kind === 'submission' && (
                      <label>
                        Document type
                        <select key={candidate.id} name="category" defaultValue="auto">
                          <option value="auto">Automatic from title</option>
                          {Object.entries(types).map(([value, label]) => (
                            <option key={value} value={value}>
                              {label}
                            </option>
                          ))}
                        </select>
                      </label>
                    )}
                  </>
                ) : (
                  <strong>
                    {edit.action === 'refresh' ? 'Queue a check for' : 'Stop monitoring'}{' '}
                    {edit.item?.purpose ? purposes[edit.item.purpose] : title}
                  </strong>
                )}
                <label>
                  Reason for this change
                  <input name="reason" required maxLength={240} />
                </label>
                {error && <p role="alert">{error}</p>}
                <div className="providerButtons">
                  <Button
                    type="button"
                    disabled={busy}
                    onClick={() => {
                      set(undefined)
                      fail('')
                    }}
                  >
                    Cancel
                  </Button>
                  <Button variant="primary" disabled={busy}>
                    {busy
                      ? 'Saving…'
                      : edit.action === 'classify'
                        ? 'Save type'
                        : edit.action === 'review'
                          ? 'Confirm match'
                          : edit.action === 'refresh'
                            ? 'Queue check'
                            : 'Confirm unlink'}
                  </Button>
                </div>
              </form>
            )}
          </section>
        )
      })}
      {notice && <p role="status">{notice}</p>}
    </div>
  )
}

type Agreement = {
  id: string
  title: string
  documents: string[]
  group: string
  subject: string
  target: string
  context: string
  created: string | null
  checked: string | null
  state: string | null
  problem: boolean
}
export function Agreements({ customer }: { customer: string }) {
  const [page, move] = useState(0)
  const result = useQuery<{ items: Agreement[]; more: boolean }>({
    queryKey: ['agreements', customer, page],
    retry: false,
    refetchInterval: 60000,
    queryFn: async ({ signal }) => {
      const r = await fetch('/api/customer-agreements/' + customer + '?page=' + page, {
        signal,
        cache: 'no-store',
      })
      if (!r.ok)
        throw new Error(
          r.status === 403 ? 'This customer is restricted.' : 'Agreements unavailable.',
        )
      return r.json()
    },
  })
  if (result.isError)
    return (
      <p role="alert">
        {result.error.message} <Button onClick={() => result.refetch()}>Retry</Button>
      </p>
    )
  if (!result.data) return <p role="status">Loading agreements…</p>
  const { items, more } = result.data
  const groups = Array.from(new Set(items.map((i) => i.group))).sort()
  return (
    <div className="agreementGroups">
      <h2>DocuSeal agreements</h2>
      {!items.length ? (
        <p>No linked agreements on this page.</p>
      ) : (
        <p>Open the related record to change the document type in Billing &amp; agreements.</p>
      )}
      {groups.map((group) => (
        <section key={group}>
          <h3>{group}</h3>
          <div className="gridCards">
            {items
              .filter((i) => i.group === group)
              .map((item) => {
                const target =
                  item.subject === 'opportunity'
                    ? '/customers/' + customer + '?tab=opportunities#' + item.target
                    : (item.subject === 'project' ? '/projects/' : '/service/') + item.target
                return (
                  <article key={item.id} className="panel subcard">
                    <strong>{item.title}</strong>
                    {item.documents
                      .filter((n) => n !== item.title)
                      .map((n) => (
                        <small key={n}>{n}</small>
                      ))}
                    <Link to={target}>
                      {item.subject === 'order' ? 'Work order' : item.subject} · {item.context}
                    </Link>
                    {item.created && (
                      <small>Created {new Date(item.created).toLocaleString()}</small>
                    )}
                    <span>
                      {item.problem
                        ? 'Review required'
                        : item.state?.replaceAll('_', ' ') || 'Awaiting sync'}
                    </span>
                    {item.checked && (
                      <small>Last checked {new Date(item.checked).toLocaleString()}</small>
                    )}
                  </article>
                )
              })}
          </div>
        </section>
      ))}
      {(page > 0 || more) && (
        <div className="providerButtons">
          <Button disabled={!page} onClick={() => move(page - 1)}>
            Previous
          </Button>
          Page {page + 1}
          <Button disabled={!more} onClick={() => move(page + 1)}>
            Next
          </Button>
        </div>
      )}
    </div>
  )
}
