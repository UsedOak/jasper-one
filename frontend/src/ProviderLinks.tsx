import { useState, type FormEvent } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Button } from './Button'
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
type Item = {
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
  busy: boolean
}
type Candidate = {
  provider: Source
  purposes: Purpose[]
  why?: string
  id: string
  title: string
  kind: 'submission' | 'quote' | 'invoice'
}
type Data = { candidates: Candidate[]; discovery: string[]; items: Item[]; providers: string[] }
type Props = { csrf: string; subject: string; id: string; version: number; restricted: boolean }
export function ProviderLinks(props: Props) {
  const [open, setOpen] = useState(false)
  return (
    <details className="providerLinks" onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>Billing &amp; agreements</summary>
      {open && <Panel key={props.id} {...props} />}
    </details>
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
    action: 'review' | 'refresh' | 'unlink'
    item?: Item
    source: Source
  }>()
  const [selected, choose] = useState('')
  const [busy, wait] = useState(false)
  const [error, fail] = useState('')
  const [notice, say] = useState('')
  const data = result.data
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
        body: JSON.stringify({ ...fields, version, action, id: item?.id, revision: item?.version }),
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
      set(undefined)
      say(
        action === 'unlink'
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
      <p>Read-only development tracking. These records cannot authorize work or send documents.</p>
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
                {item.title && <span>{item.title}</span>}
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
                  {item.state ? ' · ' + item.state.replaceAll('_', ' ') : ''}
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
                        {event.state?.replaceAll('_', ' ') ||
                          (event.action === 'refresh' ? 'Refresh requested' : 'Review required')}
                        {event.detail ? ' · ' + event.detail : ''}
                      </p>
                    ))}
                  </details>
                )}
                {!edit && (
                  <div className="providerButtons">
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
            {edit?.source === source && (
              <form onSubmit={submit} autoComplete="off">
                {edit.action === 'review' ? (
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
