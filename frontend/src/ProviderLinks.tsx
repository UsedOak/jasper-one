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
type Item = {
  id: string
  version: number
  purpose: Purpose
  key: string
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
type Data = { items: Item[]; providers: string[] }
type Props = { csrf: string; subject: string; id: string; version: number; restricted: boolean }
const provider = (purpose: Purpose) =>
  ['agreement', 'coverage'].includes(purpose) ? 'docuseal' : 'inkvoice'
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
  const [edit, set] = useState<{ action: 'link' | 'refresh' | 'unlink'; item?: Item }>()
  const [purpose, choose] = useState<Purpose>('quote')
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
  const options = (Object.keys(purposes) as Purpose[]).filter((k) =>
    data.providers.includes(provider(k)),
  )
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
  const signing = provider(purpose) === 'docuseal'
  return (
    <div className="providerBody">
      <p>Read-only development tracking. These records cannot authorize work or send documents.</p>
      {!options.length && (
        <p>Automatic checks are off. An Administrator can enable them in Integrations.</p>
      )}
      {!data.items.length && <small>No linked records yet.</small>}
      {data.items.map((item) => (
        <div className="providerItem" key={item.id}>
          <strong>
            {purposes[item.purpose]} · {provider(item.purpose) === 'inkvoice' ? 'Inkvoice' : 'DocuSeal'}
          </strong>
          <code>{item.key}</code>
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
          {item.checked && <small>Last success {new Date(item.checked).toLocaleString()}</small>}
          {item.problem && <p role="alert">{item.problem}</p>}
          {item.due && !item.busy && <small>Next check due {new Date(item.due).toLocaleString()}</small>}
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
                    set({ action: 'refresh', item })
                  }}
                >
                  Refresh
                </Button>
              )}
              <Button
                onClick={() => {
                  say('')
                  set({ action: 'unlink', item })
                }}
              >
                Unlink
              </Button>
            </div>
          )}
        </div>
      ))}
      {notice && <p role="status">{notice}</p>}
      {!restricted && !edit && options.length > 0 && (
        <Button
          onClick={() => {
            choose(options[0])
            say('')
            set({ action: 'link' })
          }}
        >
          Link provider record
        </Button>
      )}
      {edit && (
        <form onSubmit={submit} autoComplete="off">
          {edit.action === 'link' ? (
            <>
              <label>
                Record purpose
                <select
                  name="purpose"
                  value={purpose}
                  onChange={(e) => choose(e.target.value as Purpose)}
                >
                  {options.map((k) => (
                    <option key={k} value={k}>
                      {purposes[k]}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                {signing ? 'DocuSeal submission ID' : 'Inkvoice record ID'}
                <input
                  key={purpose}
                  name="key"
                  spellCheck={false}
                  required
                  maxLength={signing ? 19 : 36}
                  inputMode={signing ? 'numeric' : 'text'}
                  autoCapitalize="none"
                />
              </label>
              <small>
                {signing
                  ? 'Use the numeric submission ID.'
                  : 'Use the 32-character hexadecimal ID or UUID.'}{' '}
                Only link fictional records created after sync was enabled. Check the customer and scope
                first. Never enter a URL or access token.
              </small>
            </>
          ) : (
            <strong>
              {edit.action === 'refresh' ? 'Queue a check for' : 'Stop monitoring'} {edit.item?.key}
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
                : edit.action === 'link'
                  ? 'Save link'
                  : edit.action === 'refresh'
                    ? 'Queue check'
                    : 'Confirm unlink'}
            </Button>
          </div>
        </form>
      )}
    </div>
  )
}
