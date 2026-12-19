import { useState, useRef, useEffect, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, Mail, FileSignature, Receipt, LockKeyhole } from 'lucide-react'
import { Button } from './Button'
import './accounts.css'

const providers = {
  gmail: {
    title: 'Gmail',
    icon: Mail,
    purpose: 'Website inquiries and mailbox history',
    method: 'OAuth 2.0 · Web application',
    help: 'Use a dedicated test mailbox and web client. An API key cannot grant mailbox access. Read-only consent and the initial history window are separate steps.',
    secret: 'OAuth client secret',
  },
  inkvoice: {
    title: 'Inkvoice',
    icon: Receipt,
    purpose: 'Quotes, invoices and payment status',
    method: 'Scoped API token',
    help: 'Use the HTTPS site origin. Plan for read access to quotes, invoices and customers only. Updates to older records cannot make them eligible.',
    secret: 'Inkvoice API token',
  },
  docuseal: {
    title: 'DocuSeal',
    icon: FileSignature,
    purpose: 'Agreement execution and signature status',
    method: 'API key',
    help: 'Use the HTTPS origin for the intended test instance. The instance API, webhook authentication and agreement mapping still need verification.',
    secret: 'DocuSeal API key',
  },
}
type Profile = {
  provider: keyof typeof providers
  version: number
  saved: boolean
  readable: boolean
  updated: string | null
}
type Edit = { row: Profile; clear: boolean }
const endpoint = '/api/admin/integrations'

export function Integrations({ csrf }: { csrf: string }) {
  const query = useQuery<Profile[]>({
    queryKey: ['integration-setup'],
    retry: false,
    queryFn: async ({ signal }) => {
      const r = await fetch(endpoint, { signal, cache: 'no-store' })
      if (!r.ok)
        throw new Error(r.status === 403 ? 'Administrator access required.' : 'Setup unavailable.')
      return r.json()
    },
  })
  const cache = useQueryClient()
  const [edit, setEdit] = useState<Edit>()
  const [busy, setBusy] = useState(false)
  const [error, fail] = useState('')
  const [notice, say] = useState('')
  const [stale, conflict] = useState(false)
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    if (edit) dialog.current?.showModal()
    else dialog.current?.close()
  }, [edit])
  function open(row: Profile, clear = false) {
    fail('')
    say('')
    conflict(false)
    setEdit({ row, clear })
  }
  function close() {
    if (!busy) {
      setEdit(undefined)
      if (stale) void query.refetch()
    }
  }
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!edit || busy || stale) return
    const form = event.currentTarget
    const { current, reason, ...settings } = Object.fromEntries(new FormData(form))
    const { row, clear } = edit
    setBusy(true)
    fail('')
    try {
      const response = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
        body: JSON.stringify({
          action: clear ? 'clear' : 'save',
          provider: row.provider,
          version: row.version,
          current,
          reason,
          settings,
        }),
        signal: AbortSignal.timeout(15000),
      })
      const result = await response.json()
      if (!response.ok) {
        if (response.status === 409) conflict(true)
        fail(result.detail || 'Unable to save. Check the fields and try again.')
        return
      }
      cache.setQueryData<Profile[]>(['integration-setup'], (previous) =>
        previous?.map((x) => (x.provider === row.provider ? result : x)),
      )
      say(
        providers[row.provider].title +
          (clear ? ' settings cleared.' : ' settings saved locally.') +
          ' Connection remains off.',
      )
      setEdit(undefined)
    } catch {
      conflict(true)
      fail('Could not confirm the change. Close and reload setup before retrying.')
    } finally {
      form.reset()
      setBusy(false)
    }
  }
  const selected = edit && providers[edit.row.provider]
  return (
    <section className="identities">
      <Link to="/admin">
        <ArrowLeft size={17} />
        Admin
      </Link>
      <h1>Integrations</h1>
      <p className="eyebrow">Development · Connections off</p>
      <p>
        Use synthetic values only. Saving encrypts setup on this VM. No provider is contacted, no mail is
        imported and no business action is authorized.
      </p>
      {notice && <p role="status">{notice}</p>}
      {query.isError ? (
        <p role="alert">
          {query.error.message} <Button onClick={() => query.refetch()}>Retry</Button>
        </p>
      ) : !query.data ? (
        <p role="status">Loading setup…</p>
      ) : (
        query.data.map((row) => {
          const p = providers[row.provider]
          return (
            <article className="panel" key={row.provider}>
              <div className="idLine">
                <p className="eyebrow">
                  <p.icon size={20} aria-hidden /> {p.method}
                </p>
                <strong className="idStatus">
                  {!row.readable
                    ? 'Storage unavailable'
                    : row.saved
                      ? 'Saved · Unverified'
                      : 'Not configured'}
                </strong>
              </div>
              <div>
                <h2>{p.title}</h2>
                <p>{p.purpose}</p>
              </div>
              <p>{p.help}</p>
              {row.updated && (
                <small>
                  Revision {row.version} · {new Date(row.updated).toLocaleString()}
                </small>
              )}
              {!row.readable ? (
                <p role="alert">
                  Saved settings could not be verified. Check protected storage before making changes.
                </p>
              ) : (
                <div className="idLine">
                  <Button onClick={() => open(row)}>
                    <LockKeyhole size={16} />
                    {row.saved ? 'Replace' : 'Set up'} {p.title}
                  </Button>
                  {row.saved && <Button onClick={() => open(row, true)}>Clear {p.title}</Button>}
                </div>
              )}
            </article>
          )
        })
      )}
      <dialog
        aria-labelledby="setupTitle"
        ref={dialog}
        onCancel={(e) => {
          e.preventDefault()
          close()
        }}
      >
        {edit && selected && (
          <form autoComplete="off" onSubmit={save}>
            <h2 id="setupTitle">
              {edit.clear ? 'Clear' : edit.row.saved ? 'Replace' : 'Set up'} {selected.title}
            </h2>
            {edit.clear ? (
              <p>
                Remove the saved local settings. This does not revoke access at the provider. Audit
                history is retained.
              </p>
            ) : (
              <>
                <p>
                  Synthetic values only. All fields are write-only.{' '}
                  {edit.row.saved && 'Saving replaces the entire local profile.'}
                </p>
                {edit.row.provider === 'gmail' ? (
                  <>
                    <label>
                      Test mailbox
                      <input
                        type="email"
                        required
                        name="mailbox"
                        maxLength={254}
                        autoCapitalize="none"
                      />
                    </label>
                    <label>
                      OAuth client ID
                      <input
                        name="client"
                        required
                        maxLength={256}
                        spellCheck={false}
                        autoCapitalize="none"
                      />
                    </label>
                  </>
                ) : (
                  <label>
                    HTTPS site origin
                    <input
                      type="url"
                      name="base"
                      required
                      maxLength={512}
                      placeholder="https://example.test"
                      autoCapitalize="none"
                    />
                  </label>
                )}
                <label>
                  {selected.secret}
                  <input
                    type="password"
                    name="secret"
                    autoComplete="new-password"
                    required
                    maxLength={4096}
                  />
                </label>
              </>
            )}
            <label>
              Reason for change
              <input
                name="reason"
                required
                maxLength={300}
                placeholder="Keep credentials out of the reason"
              />
            </label>
            <label>
              Current Administrator password
              <input
                name="current"
                type="password"
                autoComplete="current-password"
                required
                maxLength={1024}
              />
            </label>
            {error && <p role="alert">{error}</p>}
            <div className="idLine">
              <Button type="button" disabled={busy} onClick={close}>
                {stale ? 'Close and reload' : 'Cancel'}
              </Button>
              <Button variant="primary" type="submit" disabled={busy || stale}>
                {busy ? 'Saving…' : edit.clear ? 'Clear local settings' : 'Save locally'}
              </Button>
            </div>
          </form>
        )}
      </dialog>
    </section>
  )
}
