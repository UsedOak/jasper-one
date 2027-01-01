import {Tile} from './Identity'
import {useBusinessDate} from './business'
import { useState, useRef, useEffect, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, Mail, FileSignature, Receipt, LockKeyhole } from 'lucide-react'
import { Button } from './Button'
import './accounts.css'
import './integrations.css'

const providers = {
  gmail: {
    title: 'Gmail',
    icon: Mail,
    purpose: 'Website inquiries and mailbox history',
    method: 'OAuth 2.0 · Web application',
    help: 'Enable Gmail API for a web OAuth client. Add your test mailbox as a test user and register the exact redirect below. Connect in this browser using the public Jasper One hostname.',
    secret: 'OAuth client secret',
  },
  inkvoice: {
    title: 'Inkvoice',
    icon: Receipt,
    purpose: 'Quotes, invoices and payment status',
    method: 'Scoped API token',
    help: 'Generate a scoped token in Settings → API and webhooks. Use read access for quotes, invoices and customers. The connection check requests your account profile only.',
    secret: 'Inkvoice API token',
  },
  docuseal: {
    title: 'DocuSeal',
    icon: FileSignature,
    purpose: 'Agreement execution and signature status',
    method: 'API key',
    help: 'Use a test API key from Settings → API. The connection check reads your account profile. It never requests signatures or lists submissions.',
    secret: 'DocuSeal API key',
  },
}
type Profile = {
  provider: keyof typeof providers
  version: number
  saved: boolean
  readable: boolean
  updated: string | null
  health?: { tone: "healthy" | "warning" | "offline" | "neutral"; label: string }
  verified: string | null
  pending: boolean
  authorized: boolean
  publishing?: boolean
  roles?: string[]
  monitor?: {
    utc?: boolean
    discovery?: {
      reviews: number
      scans: { failures: number; kind: string; checked: string | null; problem: string; due: string | null }[]
    } | null
    since: string
    count: number
    issues: number
    billingIssues?: number
    checked: string | null
  } | null
  schedule?: {
    enabled: boolean
    busy: boolean
    checked: string | null
    due: string | null
    problem: string
    imported: number
  } | null
  origin: string
  synced: string | null
  failure: string
}
const actions = {
  save: 'Save locally',
  clear: 'Clear local settings',
  connect: 'Connect',
  switch: 'Switch Google client',
  check: 'Check access',
  disconnect: 'Disconnect',
  sync: 'Import new test mail',
  publishCustomers: 'Enable customer sync',
  stopPublishing: 'Pause customer sync',
  roles: 'Signer roles',
  confirmUTC: 'Confirm UTC',
  discover: 'Start discovery',
  enable: 'Enable automatic sync',
  pause: 'Pause automatic sync',
}
type Action = keyof typeof actions
type Edit = { row: Profile; action: Action }
const endpoint = '/api/admin/integrations'

export function Integrations({ csrf }: { csrf: string }) {
  const businessTime = useBusinessDate()
  const query = useQuery<Profile[]>({
    queryKey: ['integration-setup'],
    retry: false,
    refetchInterval: 60000,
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
  function open(row: Profile, action: Action = 'save') {
    fail('')
    say('')
    conflict(false)
    setEdit({ row, action })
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
    const { row, action } = edit
    setBusy(true)
    fail('')
    try {
      const response = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
        body: JSON.stringify({
          action,
          provider: row.provider,
          version: row.version,
          current,
          reason,
          settings,
        }),
        signal: AbortSignal.timeout(100000),
      })
      const result = await response.json()
      if (!response.ok) {
        if (response.status === 409) conflict(true)
        fail(result.detail || 'Unable to save. Check the fields and try again.')
        return
      }
      if (result.redirect) {
        window.location.assign(result.redirect)
        return
      }
      await cache.cancelQueries({ queryKey: ['integration-setup'] })
      cache.setQueryData<Profile[]>(['integration-setup'], (previous) =>
        previous?.map((x) => (x.provider === row.provider ? result : x)),
      )
      say(
        result.failure
          ? ''
          : providers[row.provider].title +
              {
                save: ' settings saved locally. Connect when ready.',
                clear: ' settings cleared.',
                connect: ' account verified.',
                switch: ' consent requested.',
                check: ' access verified.',
                disconnect: ' disconnected locally.',
                publishCustomers: ' customer sync enabled for new onboarding.',
                stopPublishing: ' customer sync paused.',
                roles: ' customer signer roles saved.',
                confirmUTC: ' UTC confirmed. Blocked timestamp checks queued.',
                discover: ' discovery scheduled.',
                enable: ' automatic sync enabled.',
                pause: ' automatic sync paused.',
                sync: ' mailbox checked. Review new messages in Service.',
              }[action],
      )
      setEdit(undefined)
    } catch {
      conflict(true)
      fail('Could not confirm the change. Close and reload setup before retrying.')
    } finally {
      const password = form.elements.namedItem('current')
      if (password instanceof HTMLInputElement) password.value = ''
      setBusy(false)
    }
  }
  const consent = new URLSearchParams(window.location.search).get('consent')
  const selected = edit && providers[edit.row.provider]
  return (
    <section className="identities">
      <Link to="/admin">
        <ArrowLeft size={17} />
        Admin
      </Link>
      <h1 className="moduleHead"><Tile of="/workflows" size={43}/><span>Integrations</span></h1>
      <div className="setupIntro">
        <p className="eyebrow">Manual connections</p>
        <p>
          Test accounts and fictional records only. Gmail checks require opt-in. Sending, financial transactions and work authorization stay off.
        </p>
        <Link to="/correspondence?inbox=open">
          Review correspondence <ArrowLeft size={16} style={{ transform: 'rotate(180deg)' }} />
        </Link>
      </div>
      {consent && consent !== 'complete' && (
        <p role="alert">
          Google consent was cancelled or could not be confirmed. Check your session and start
          again.
        </p>
      )}
      {notice && <p role="status">{notice}</p>}
      {query.isError ? (
        <p role="alert">
          {query.error.message} <Button onClick={() => query.refetch()}>Retry</Button>
        </p>
      ) : !query.data ? (
        <p role="status">Loading setup…</p>
      ) : (
        <div className="setupCards">
          {query.data.map((row) => {
            const p = providers[row.provider]
            if(row.provider!=='gmail' && !row.origin){
              return <article className="panel" key={row.provider}>
                <div className="idLine">
                  <p className="eyebrow"><p.icon size={20} aria-hidden /> {p.method}</p>
                  <strong className="connectionHealth" data-health="neutral">Address required</strong>
                </div>
                <div><h2>{p.title}</h2><p>{p.purpose}</p></div>
                <p>{row.saved?'Saved credentials are paused. Approve their matching hostname or clear this profile before switching servers.':'Configure the HTTPS hostname in Network access to unlock setup.'}</p>
                <Link className="backLink" to="/admin/network">Configure {p.title} address</Link>
                {row.saved && row.readable && <Button onClick={()=>open(row,'clear')}>Clear {p.title}</Button>}
              </article>
            }
            return (
              <article className="panel" key={row.provider}>
                <div className="idLine">
                  <p className="eyebrow">
                    <p.icon size={20} aria-hidden /> {p.method}
                  </p>
                  <strong className="connectionHealth" data-health={row.health?.tone ?? "neutral"}>
                    {row.health?.label ?? "Health unknown"}
                  </strong>
                </div>
                <div>
                  <h2>{p.title}</h2>
                  <p>{p.purpose}</p>
                </div>
                <div className="setupGuide">
                  <p>{p.help}</p>
                  <small>
                    {row.provider === 'gmail' ? 'Google redirect URI' : 'Approved site'}
                  </small>
                  <code>{row.origin}</code>
                  {row.provider === 'gmail' && row.authorized && (
                    <details>
                      <summary>Keep Gmail connected</summary>
                      <p>
                        External testing grants expire after seven days. After changing your Google
                        project to In production, renew consent here. For a new client on the same
                        mailbox, use Switch Google client. Both preserve your import position.
                      </p>
                      <p>
                        Use the public Jasper One address. Google may require verification for a
                        business app.
                      </p>
                      {window.location.origin === new URL(row.origin).origin ? (
                        <div className="idLine">
                          <Button onClick={() => open(row, 'connect')}>Renew Gmail consent</Button>
                          <Button onClick={() => open(row, 'switch')}>Switch Google client</Button>
                        </div>
                      ) : (
                        <a href={new URL("/admin/integrations", row.origin).href}>
                          Open Jasper One to renew consent
                        </a>
                      )}
                    </details>
                  )}
                  {row.verified && <p>Access checked {businessTime(row.verified)}</p>}
                  {row.synced && <p>Manual check {businessTime(row.synced)}</p>}
                  {row.provider === 'gmail' && row.authorized && (
                    <section className="syncState">
                      <strong>
                        Automatic sync ·{' '}
                        {row.schedule?.enabled ? (row.schedule.busy ? 'Checking' : 'On') : 'Off'}
                      </strong>
                      {row.schedule?.checked && (
                        <p>
                          Last success {businessTime(row.schedule.checked)} ·{' '}
                          {row.schedule.imported} new
                        </p>
                      )}
                      {row.schedule?.problem && (
                        <p role="alert">
                          {row.schedule.problem}{' '}
                          {row.schedule.enabled
                            ? 'A retry is scheduled.'
                            : 'Paused. Check access before enabling again.'}
                        </p>
                      )}
                      {row.schedule?.due && !row.schedule.busy && (
                        <small>Next check due {businessTime(row.schedule.due)}</small>
                      )}
                    </section>
                  )}
                  {row.provider !== 'gmail' && row.verified && (
                    <section className="syncState">
                      <strong>Linked record sync · {row.monitor ? 'On' : 'Off'}</strong>
                      {row.monitor && (
                        <>
                          <small>
                            Eligible from {businessTime(row.monitor.since)}
                          </small>
                          <span>
                            {row.monitor.count} linked · {row.monitor.issues} need review
                            {!!row.monitor.billingIssues && ` · ${row.monitor.billingIssues} customer sync issues`}
                          </span>
                          {row.provider === 'inkvoice' && (
                            <small>
                              {row.monitor.utc
                                ? 'SQLite timestamps confirmed as UTC'
                                : 'Automatic UTC verification for Inkvoice 0.7.1 · API level 1'}
                            </small>
                          )}
                          {row.monitor.discovery ? (
                            <>
                              <strong>
                                Discovery · {row.monitor.discovery.reviews} awaiting review
                              </strong>
                              {row.monitor.discovery.scans.map((scan) => (
                                <small key={scan.kind}>
                                  {scan.kind} ·{' '}
                                  {scan.problem ||
                                    (scan.checked
                                      ? businessTime(scan.checked)
                                      : 'Scheduled')}
                                  {scan.due && scan.failures > 0 && (
                                    <> · Automatic retry {businessTime(scan.due)}</>
                                  )}
                                  {!scan.due && ' · Stopped'}
                                </small>
                              ))}
                            </>
                          ) : (
                            <small>Discovery off · Existing links only</small>
                          )}
                          {row.monitor.checked && (
                            <small>
                              Last success {businessTime(row.monitor.checked)}
                            </small>
                          )}
                        </>
                      )}
                    </section>
                  )}
                  {row.failure && <p role="alert">{row.failure}</p>}
                </div>
                {row.updated && (
                  <small>
                    Revision {row.version} · {businessTime(row.updated)}
                  </small>
                )}
                {!row.readable ? (
                  <p role="alert">
                    Saved settings could not be verified. Check protected storage before making
                    changes.
                  </p>
                ) : (
                  <div className="idLine">
                    {row.saved &&
                    row.provider === 'gmail' &&
                    !row.verified &&
                    window.location.origin !== new URL(row.origin).origin ? (
                      <a href={new URL("/admin/integrations", row.origin).href}>
                        Open Jasper One to connect Gmail
                      </a>
                    ) : (
                      row.saved && (
                        <Button
                          variant="primary"
                          onClick={() => open(row, row.verified ? 'check' : 'connect')}
                        >
                          {row.verified ? 'Check access' : 'Connect ' + p.title}
                        </Button>
                      )
                    )}
                    {row.provider === 'gmail' && row.authorized && (
                      <>
                        {(row.schedule?.enabled || row.verified) && (
                          <Button
                            onClick={() => open(row, row.schedule?.enabled ? 'pause' : 'enable')}
                          >
                            {row.schedule?.enabled
                              ? 'Pause automatic sync'
                              : 'Enable automatic sync'}
                          </Button>
                        )}
                      </>
                    )}
                    {row.provider !== 'gmail' && row.verified && (
                      <Button onClick={() => open(row, row.monitor ? 'pause' : 'enable')}>
                        {row.monitor ? 'Pause automatic sync' : 'Enable automatic sync'}
                      </Button>
                    )}
                    {row.provider === 'inkvoice' && row.monitor && row.verified && (
                      <Button
                        onClick={() =>
                          open(row, row.publishing ? 'stopPublishing' : 'publishCustomers')
                        }
                      >
                        {row.publishing ? actions.stopPublishing : actions.publishCustomers}
                      </Button>
                    )}
                    {row.provider === 'docuseal' && row.monitor && row.verified && (
                      <Button onClick={() => open(row, 'roles')}>Signer roles</Button>
                    )}
                    {row.provider === 'inkvoice' && row.monitor && !row.monitor.utc && (
                      <Button onClick={() => open(row, 'confirmUTC')}>Confirm UTC</Button>
                    )}
                    {row.monitor &&
                      (!row.monitor.discovery ||
                        row.monitor.discovery.scans.some((s) => !s.due)) && (
                        <Button onClick={() => open(row, 'discover')}>
                          {row.monitor.discovery ? 'Retry discovery' : 'Start discovery'}
                        </Button>
                      )}
                    {row.verified && row.provider === 'gmail' && (
                      <Button onClick={() => open(row, 'sync')}>Import new test mail</Button>
                    )}
                    {(row.verified || row.pending || row.failure || row.authorized) && (
                      <Button onClick={() => open(row, 'disconnect')}>Disconnect</Button>
                    )}
                    <Button variant={row.saved ? undefined : 'primary'} onClick={() => open(row)}>
                      <LockKeyhole size={16} />
                      {row.saved ? 'Replace' : 'Set up'} {p.title}
                    </Button>
                    {row.saved && (
                      <Button onClick={() => open(row, 'clear')}>Clear {p.title}</Button>
                    )}
                  </div>
                )}
              </article>
            )
          })}
        </div>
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
              {edit.action === 'save'
                ? edit.row.saved
                  ? 'Replace'
                  : 'Set up'
                : actions[edit.action]}{' '}
              {selected.title}
            </h2>
            {edit.action === 'publishCustomers' ? (
              <p>
                Allow customer writes to the test Inkvoice account. Grant customer read, create
                and update access first. New entries into Onboarding or Client will sync their
                billing name, contact, phone, email and billing address. Existing customers are
                skipped. Previously queued work resumes. No invoices or emails will be sent.
              </p>
            ) : edit.action === 'stopPublishing' ? (
              <p>
                Pause customer writes. Document monitoring continues. Previously queued work is
                retained.
              </p>
            ) : edit.action === 'roles' ? (
              <>
                <label>
                  Customer signer roles
                  <input required name="roles" defaultValue={edit.row.roles?.join(', ')} />
                </label>
                <p>
                  Separate customer roles with commas. Exclude staff and supplier roles. Automatic
                  matching requires one eligible signer, a verified contact and an exact job title.
                  Changes apply on subsequent checks and cannot authorize work.
                </p>
              </>
            ) : edit.action === 'confirmUTC' ? (
              <>
                <p>
                  Confirm only if this Inkvoice installation stores timezone-free SQLite timestamps
                  in UTC. This preserves the original eligibility date and retries blocked timestamp
                  checks. Your browser timezone does not determine the server setting.
                </p>
                <label>
                  <input type="checkbox" required name="utc" />
                  <span>I verified UTC storage on this Inkvoice installation.</span>
                </label>
              </>
            ) : edit.action === 'discover' ? (
              <p>
                Use a test account only. Jasper One will read document lists,
                ignore older records and match eligible records by exact job and party details.
                Operators can review uncertain matches in Billing &amp; agreements.
                {edit.row.provider === 'inkvoice' &&
                  ' Inkvoice may expire overdue drafts and sent quotes when listing them.'}{' '}
                Pause automatic sync to stop discovery and monitoring.
              </p>
            ) : edit.row.provider !== 'gmail' && edit.action === 'enable' ? (
              <>
                <p>
                  Check explicitly linked fictional records on this test account. First
                  enablement starts a permanent creation window for this account. No historical
                  scans, sends or approvals.
                </p>
                {edit.row.provider === 'inkvoice' && (
                  <label>
                    <input type="checkbox" name="utc" />{' '}
                    <span>
                      I verified that this installation stores timezone-free SQLite timestamps in
                      UTC. Leave unchecked if uncertain.
                    </span>
                  </label>
                )}
              </>
            ) : edit.row.provider !== 'gmail' && edit.action === 'pause' ? (
              <p>
                Stop checks for this provider. Existing links, the eligibility window and prior
                results are retained.
              </p>
            ) : edit.action === 'enable' ? (
              <p>
                Check this test mailbox about once a minute from the saved checkpoint. Only
                use a mailbox containing fictional data. Incoming and sent messages can appear in
                correspondence. Matching replies can follow existing links. No mail is sent.
              </p>
            ) : edit.action === 'pause' ? (
              <p>
                Stop scheduled imports and keep the checkpoint and existing history. Manual checks
                remain available.
              </p>
            ) : edit.action === 'disconnect' ? (
              <p>
                Remove the local connection and keep encrypted credentials. Gmail reconnects from a
                new checkpoint. Revoke the grant at the provider separately. Existing review history
                stays intact.
              </p>
            ) : edit.action === 'switch' ? (
              <>
                <p>
                  Use a web client registered with {edit.row.origin}. Select your existing mailbox
                  in Google. Your current credentials stay active until Google verifies the
                  replacement.
                </p>
                <label>
                  New OAuth client ID
                  <input
                    name="client"
                    required
                    maxLength={256}
                    spellCheck={false}
                    autoCapitalize="none"
                  />
                </label>
                <label>
                  New OAuth client secret
                  <input
                    type="password"
                    name="secret"
                    required
                    maxLength={4096}
                    autoComplete="new-password"
                  />
                </label>
              </>
            ) : edit.action === 'sync' ? (
              <p>
                Import up to ten new messages (1 MiB each, larger mail goes to review) from your
                dedicated test mailbox since the last checkpoint. Both roles can read and review imported messages.
                This import does not create tickets or opportunities.
              </p>
            ) : edit.action === 'connect' || edit.action === 'check' ? (
              <p>
                {edit.row.provider === 'gmail'
                  ? edit.action === 'connect'
                    ? 'Continue to Google to grant read-only access. Use the same registered Jasper One address throughout. The first connection sets a checkpoint without reading earlier messages.'
                    : 'Refresh access and confirm the configured Google mailbox.'
                  : 'Verify your account at ' +
                    edit.row.origin +
                    '. No business records will be retrieved.'}
              </p>
            ) : edit.action === 'clear' ? (
              <p>
                Remove the saved local settings. This does not revoke access at the provider. Audit
                history is retained.
              </p>
            ) : (
              <>
                <p>
                  Test credentials only. Saved values cannot be displayed.{' '}
                  {edit.row.saved &&
                    (edit.row.provider === 'gmail'
                      ? 'Replacing resets the import position on connection. To keep the same mailbox, use Keep Gmail connected instead.'
                      : 'Saving replaces the entire local profile.')}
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
                      defaultValue={edit.row.origin}
                      readOnly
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
              Reason for change (optional)
              <input
                name="reason"
                defaultValue=""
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
                {busy ? 'Saving…' : actions[edit.action]}
              </Button>
            </div>
          </form>
        )}
      </dialog>
    </section>
  )
}
