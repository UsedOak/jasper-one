import {useBusinessDate} from './business'
import { useState, type FormEvent } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Button } from './Button'
import './customer-sync.css'

type Recipient = { id: string; name: string; email: string }
type Info = {
  enabled: boolean
  version: number
  roles: string[]
  recipients: Recipient[]
  job: null | {
    id: string
    revision: number
    checked: string | null
    problem: string
    queued: boolean
  }
}

export function CustomerSync({
  id,
  csrf,
  version,
  status,
}: {
  id: string
  csrf: string
  version: number
  status: string
}) {
  const businessTime = useBusinessDate()
  const url = '/api/customer-sync/' + id
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [preview, show] = useState<{ name: string; email: string; role: string; version: number }>()
  const query = useQuery<Info>({
    queryKey: ['customer-sync', id, version],
    retry: false,
    refetchInterval: 30000,
    queryFn: async ({ signal }) => {
      const r = await fetch(url, { signal, cache: 'no-store' })
      if (!r.ok) throw new Error()
      return r.json()
    },
  })
  const data = query.data
  if (query.isError)
    return (
      <section className="panel" role="alert">
        Customer sync unavailable. <Button onClick={() => query.refetch()}>Retry</Button>
      </section>
    )
  if (!data) return <p role="status">Checking customer sync…</p>
  if (!data.enabled && !data.roles.length) return null
  const { job, roles, recipients } = data
  async function post(fields: Record<string, unknown>) {
    if (!data || busy) return
    setBusy(true)
    setError('')
    show(undefined)
    try {
      const r = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
        body: JSON.stringify({ ...fields, version: data.version }),
      })
      if (!r.ok) throw new Error()
      if (fields.contact) show({ ...(await r.json()), version: data.version })
      else await query.refetch()
    } catch {
      setError('Could not complete the request. Check access and refresh this customer.')
      void query.refetch()
    } finally {
      setBusy(false)
    }
  }
  function prepare(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    void post(Object.fromEntries(new FormData(e.currentTarget)))
  }
  return (
    <section className="panel customerSync">
      <h2>Customer sync</h2>
      <strong>Inkvoice</strong>
      <span role="status">
        {!data.enabled
          ? 'Customer sync off'
          : !job
            ? ['Client', 'Onboarding'].includes(status)
              ? 'Outside the automatic enrollment window.'
              : 'Sync starts at onboarding.'
            : job.queued
              ? 'Check queued'
              : job.problem
                ? 'Review required'
                : job.checked
                  ? 'Synced ' + businessTime(job.checked)
                  : 'Waiting for sync'}
      </span>
      {job?.problem && (
        <>
          <span>{job.problem}</span>
          {!job.queued && ['Client', 'Onboarding'].includes(status) && (
            <Button disabled={busy} onClick={() => post({ retry: job.id, revision: job.revision })}>
              Recheck Inkvoice
            </Button>
          )}
        </>
      )}
      {roles.length > 0 && (
        <details>
          <summary>Prepare DocuSeal recipient</summary>
          {recipients.length ? (
            <form key={data.version} onSubmit={prepare} onChange={() => show(undefined)}>
              <label>
                Recipient
                <select
                  required
                  name="contact"
                  disabled={busy}
                  defaultValue={recipients.length === 1 ? recipients[0].id : ''}
                >
                  <option value="">Choose a contact</option>
                  {recipients.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} · {p.email}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Template role
                <select required disabled={busy} name="role" defaultValue="">
                  <option value="">Choose the customer role</option>
                  {roles.map((r) => (
                    <option key={r}>{r}</option>
                  ))}
                </select>
              </label>
              <Button type="submit" disabled={busy}>
                Preview recipient
              </Button>
              {preview?.version === data.version && (
                <output>
                  {preview.role} · {preview.name} · {preview.email}
                </output>
              )}
              <small>Local preview only. No submission, email or text is sent.</small>
            </form>
          ) : (
            <p>Add a contact with an email address to prepare a recipient.</p>
          )}
        </details>
      )}
      {error && <span role="alert">{error}</span>}
    </section>
  )
}
