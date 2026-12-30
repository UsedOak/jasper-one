import {Tile} from './Identity'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Button } from './Button'
import {
  RelationshipPicker,
  Select,
  customerLabel,
  customerSearch,
  type CustomerOption,
} from './Selection'
import './credentials.css'

type Customer = {
  id: string
  name: string
  number: string
  status: string
  kind: string
  legal_name: string
  email: string
  phone: string
}

type EntryRef = { id: string; name: string; code?: string; status?: string }

type FieldView = {
  index: number
  label: string
  kind: string
  kindLabel: string
  masked: string
  revealable: boolean
}

type Entry = {
  id: string
  version: number
  archived: boolean
  created: string
  updated: string
  customer: Customer
  location: EntryRef | null
  website: EntryRef | null
  project: EntryRef | null
  asset: EntryRef | null
  title: string
  category: string
  expiry: string | null
  expiryStatus: string
  daysRemaining: number | null
  expiryLabel: string
  fieldCount: number
  fields: FieldView[]
}

type ListData = {
  items: Entry[]
  seconds: number
  limit: number
  next: string | null
  today: string
  categories: string[]
  kinds: { key: string; label: string }[]
}

type Options = {
  customer: { id: string; name: string; number: string; status: string }
  locations: EntryRef[]
  websites: EntryRef[]
  projects: EntryRef[]
  assets: EntryRef[]
}

type DraftField = { label: string; kind: string; value: string }

type Editing = {
  id: string | null
  version: number
  customer: CustomerOption | null
  location: string
  website: string
  project: string
  asset: string
  title: string
  category: string
  expiry: string
  fields: DraftField[]
  options: Options | null
}

type Revealed = { entry: string; index: number; label: string; value: string }

type DraftEntry = Omit<Entry, 'fields'> & {
  fields: { index: number; label: string; kind: string; value: string }[]
}

const FALLBACK_CATEGORIES = ['Account', 'Network', 'Service', 'Billing', 'Other']
const FALLBACK_KINDS = [
  { key: 'username', label: 'Username' },
  { key: 'password', label: 'Password' },
  { key: 'secret', label: 'Secret' },
  { key: 'url', label: 'Link' },
  { key: 'note', label: 'Note' },
  { key: 'billing', label: 'Masked billing reference' },
]

async function call<T>(csrf: string, body: object): Promise<T> {
  const response = await fetch('/api/credentials', {
    method: 'POST',
    headers: { 'X-CSRFToken': csrf, 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    cache: 'no-store',
    signal: AbortSignal.timeout(15000),
  })
  const payload = await response.json().catch(() => null)
  if (!response.ok) {
    throw Error(payload?.detail || 'Credential vault request failed.')
  }
  return payload as T
}

function isLockedMessage(message: string) {
  return message.includes('Verify your password')
}

export function Credentials({ csrf }: { csrf: string }) {
  const [params] = useSearchParams()
  const website = params.get('website') || undefined
  const [left, setLeft] = useState(0)
  const [cursor, setCursor] = useState<string | null>(null)
  const loadId = useRef(0)
  const [items, setItems] = useState<Entry[] | null>(null)
  const [categories, setCategories] = useState<string[]>([])
  const [kinds, setKinds] = useState<{ key: string; label: string }[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [revealed, setRevealed] = useState<Revealed | null>(null)
  const [editing, setEditing] = useState<Editing | null>(null)
  const [showArchived, setShowArchived] = useState(false)
  const [optionsError, setOptionsError] = useState('')
  const [optionsLoading, setOptionsLoading] = useState(false)
  const [optionsAttempt, setOptionsAttempt] = useState(0)
  const deadline = useRef(0)
  const revealTimer = useRef<number | null>(null)
  const unlocked = left > 0

  function clearRevealTimer() {
    if (revealTimer.current !== null) {
      window.clearTimeout(revealTimer.current)
      revealTimer.current = null
    }
  }

  function lockLocally(message = '') {
    deadline.current = 0
    clearRevealTimer()
    setLeft(0)
    loadId.current++
    setCursor(null)
    setItems(null)
    setEditing(null)
    setRevealed(null)
    setShowArchived(false)
    setOptionsError('')
    setOptionsLoading(false)
    setNotice('')
    setError(message)
  }

  function applySeconds(seconds: number) {
    const value = Math.max(0, Math.floor(seconds))
    deadline.current = Date.now() + value * 1000
    setLeft(value)
    if (value <= 0) lockLocally('Vault locked. Verify your password again.')
  }

  useEffect(() => {
    if (!unlocked) return
    const timer = window.setInterval(() => {
      const remaining = Math.max(0, Math.ceil((deadline.current - Date.now()) / 1000))
      setLeft(remaining)
      if (remaining <= 0) lockLocally('Vault locked. Verify your password again.')
    }, 500)
    return () => window.clearInterval(timer)
  }, [unlocked])

  useEffect(
    () => () => {
      deadline.current=0
      clearRevealTimer()
    },
    [],
  )

  useEffect(() => {
    if (!editing?.customer?.id) return
    const controller = new AbortController()
    setOptionsLoading(true)
    setOptionsError('')
    fetch(`/api/credentials/options?customer=${editing.customer.id}`, {
      cache: 'no-store',
      signal: controller.signal,
      headers: { Accept: 'application/json' },
    })
      .then(async (response) => {
        const body = await response.json().catch(() => null)
        if (!response.ok) throw Error(body?.detail || 'Customer options unavailable.')
        if (controller.signal.aborted) return
        const options = body as Options
        setEditing((current) =>
          current
            ? {
                ...current,
                options,
                location: options.locations.some((x) => x.id === current.location)
                  ? current.location
                  : '',
                project: options.projects.some((x) => x.id === current.project)
                  ? current.project
                  : '',
                asset: options.assets.some((x) => x.id === current.asset)
                  ? current.asset
                  : '',
              }
            : current,
        )
      })
      .catch((caught) => {
        if (controller.signal.aborted) return
        setOptionsError(
          caught instanceof Error ? caught.message : 'Customer options unavailable.',
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) setOptionsLoading(false)
      })
    return () => controller.abort()
  }, [editing?.customer?.id, optionsAttempt])

  async function load(after?: string) {
    const request = ++loadId.current
    setBusy(true)
    setError('')
    try {
      const data = await call<ListData>(csrf, { action: 'list', after, website })
      if (request !== loadId.current) return
      if (deadline.current <= Date.now() || data.seconds <= 0) return lockLocally()
      deadline.current = Math.min(deadline.current, Date.now() + data.seconds * 1000)
      setCursor(data.next)
      setItems(previous => after ? [...(previous || []), ...data.items] : data.items)
      setCategories(data.categories)
      setKinds(data.kinds)
    } catch (caught) {
      const message =
        caught instanceof Error ? caught.message : 'Credential vault unavailable.'
      if (isLockedMessage(message)) lockLocally(message)
      else setError(message)
    } finally {
      setBusy(false)
    }
  }

  async function unlock(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const password = String(new FormData(form).get('password') || '')
    form.reset()
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const result = await call<{ seconds: number }>(csrf, {
        action: 'unlock',
        password,
      })
      applySeconds(result.seconds)
      await load()
    } catch (caught) {
      setError(
        caught instanceof Error ? caught.message : 'Vault unlock failed. Try again.',
      )
    } finally {
      setBusy(false)
    }
  }

  async function lock() {
    setBusy(true)
    try {
      await call(csrf, { action: 'lock' })
    } catch {
      // Locking locally still removes every value from this page.
    } finally {
      setBusy(false)
      lockLocally()
      setNotice('Vault locked.')
    }
  }

  async function reveal(entry: Entry, field: FieldView, mode: 'view' | 'copy') {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const result = await call<{ value: string; label: string }>(csrf, {
        action: 'reveal',
        id: entry.id,
        index: field.index,
        mode,
      })
      if(Date.now()>=deadline.current)return
      if (mode === 'copy') {
        try {
          if (!navigator.clipboard?.writeText) throw Error('Clipboard unavailable')
          await navigator.clipboard.writeText(result.value)
        } catch {
          if(Date.now()>=deadline.current)return
          const area = document.createElement('textarea')
          area.value = result.value
          area.setAttribute('readonly', '')
          area.style.position = 'fixed'
          area.style.opacity = '0'
          document.body.appendChild(area)
          area.select()
          try {
            if(!document.execCommand('copy'))throw Error('Clipboard unavailable. Check browser permissions.')
          } finally {
            area.remove()
          }
        }
        if(Date.now()>=deadline.current)return
        setNotice(`Copied ${result.label} to the clipboard.`)
      } else {
        setRevealed({
          entry: entry.id,
          index: field.index,
          label: result.label,
          value: result.value,
        })
        clearRevealTimer()
        revealTimer.current = window.setTimeout(() => {
          setRevealed(null)
          revealTimer.current = null
        }, 30000)
        setNotice(`Revealed ${result.label}. It hides again in 30 seconds.`)
      }
    } catch (caught) {
      const message = caught instanceof Error ? caught.message : 'Reveal failed.'
      if (isLockedMessage(message)) lockLocally(message)
      else setError(message)
    } finally {
      setBusy(false)
    }
  }

  function startNew() {
    clearRevealTimer()
    setRevealed(null)
    setError('')
    setNotice('')
    setEditing({
      id: null,
      version: 1,
      customer: null,
      location: '',
      website: '', project: '',
      asset: '',
      title: '',
      category: 'Account',
      expiry: '',
      fields: [
        { label: 'Username', kind: 'username', value: '' },
        { label: 'Password', kind: 'password', value: '' },
      ],
      options: null,
    })
  }

  function cancelEdit() {
    setEditing(null)
    setError('')
    setOptionsError('')
  }

  async function startEdit(entry: Entry) {
    setBusy(true)
    setError('')
    setNotice('')
    clearRevealTimer()
    setRevealed(null)
    try {
      const data = await call<DraftEntry>(csrf, { action: 'draft', id: entry.id })
      setEditing({
        id: entry.id,
        version: data.version,
        customer: data.customer,
        location: data.location?.id || '',
        website: data.website?.id || '',
        project: data.project?.id || '',
        asset: data.asset?.id || '',
        title: data.title,
        category: data.category,
        expiry: data.expiry || '',
        fields: data.fields.map((field) => ({
          label: field.label,
          kind: field.kind,
          value: field.value,
        })),
        options: null,
      })
    } catch (caught) {
      const message = caught instanceof Error ? caught.message : 'Could not open the credential.'
      if (isLockedMessage(message)) lockLocally(message)
      else setError(message)
    } finally {
      setBusy(false)
    }
  }

  function updateField(index: number, change: Partial<DraftField>) {
    setEditing((current) =>
      current
        ? {
            ...current,
            fields: current.fields.map((field, position) =>
              position === index ? { ...field, ...change } : field,
            ),
          }
        : current,
    )
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!editing) return
    if (!editing.customer) {
      setError('Choose a customer.')
      return
    }
    if (!editing.title.trim()) {
      setError('Enter a title.')
      return
    }
    if (!editing.fields.length) {
      setError('Add at least one field.')
      return
    }
    if (editing.fields.some((field) => !field.label.trim() || !field.value.trim())) {
      setError('Each field needs a label and a value.')
      return
    }
    const badBilling = editing.fields.some((field) => {
      if (field.kind !== 'billing') return false
      const digits = field.value.match(/[0-9]/g) || []
      const masked =
        [...'•*#'].some((mark) => field.value.includes(mark)) ||
        field.value.toLowerCase().includes('ending')
      return digits.length > 4 || !masked
    })
    if (badBilling) {
      setError(
        'Billing references must be masked. Keep only the last up to four digits with a mask or the word ending.',
      )
      return
    }
    setBusy(true)
    setError('')
    setNotice('')
    const wasEditing = Boolean(editing.id)
    const body = {
      ...(editing.id
        ? { action: 'edit', id: editing.id, version: editing.version }
        : { action: 'create' }),
      customer: editing.customer.id,
      location: editing.location || null,
      website: editing.website || null,
      project: editing.project || null,
      asset: editing.asset || null,
      title: editing.title.trim(),
      category: editing.category,
      expiry: editing.expiry || null,
      fields: editing.fields.map((field) => ({
        label: field.label.trim(),
        kind: field.kind,
        value: field.value,
      })),
    }
    try {
      await call(csrf, body)
      setEditing(null)
      setOptionsError('')
      setNotice(wasEditing ? 'Credential updated.' : 'Credential saved.')
      await load()
    } catch (caught) {
      const message = caught instanceof Error ? caught.message : 'Save failed.'
      if (isLockedMessage(message)) lockLocally(message)
      else setError(message)
    } finally {
      setBusy(false)
    }
  }

  async function changeArchive(entry: Entry, archived: boolean) {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await call(csrf, {
        action: archived ? 'archive' : 'restore',
        id: entry.id,
        version: entry.version,
      })
      if (revealed?.entry === entry.id) setRevealed(null)
      await load()
      setNotice(archived ? 'Credential archived.' : 'Credential restored.')
    } catch (caught) {
      const message = caught instanceof Error ? caught.message : 'Update failed.'
      if (isLockedMessage(message)) lockLocally(message)
      else setError(message)
    } finally {
      setBusy(false)
    }
  }

  function card(entry: Entry) {
    return (
      <article className="credCard panel" key={entry.id} data-entry={entry.id}>
        <header className="credCardHead">
          <div>
            <h2>{entry.title}</h2>
            <p className="credMeta">
              <span className="credChip">{entry.category}</span>
              <span className={`credExpiry expiry-${entry.expiryStatus}`}>
                {entry.expiryLabel}
                {entry.expiry ? ` · ${entry.expiry}` : ''}
              </span>
              {entry.archived && <span className="credChip">Archived</span>}
            </p>
          </div>
          <div className="credActions">
            {!entry.archived && (
              <Button
                type="button"
                disabled={busy}
                aria-label={`Edit ${entry.title}`}
                onClick={() => void startEdit(entry)}
              >
                Edit
              </Button>
            )}
            {entry.archived ? (
              <Button
                type="button"
                disabled={busy}
                aria-label={`Restore ${entry.title}`}
                onClick={() => void changeArchive(entry, false)}
              >
                Restore
              </Button>
            ) : (
              <Button
                type="button"
                disabled={busy}
                aria-label={`Archive ${entry.title}`}
                onClick={() => void changeArchive(entry, true)}
              >
                Archive
              </Button>
            )}
          </div>
        </header>
        <dl className="credLinksList">
          <div>
            <dt>Customer</dt>
            <dd>
              <Link to={`/customers/${entry.customer.id}`}>{entry.customer.name}</Link>{' '}
              <small>{entry.customer.number}</small>
            </dd>
          </div>
          {entry.location && (
            <div>
              <dt>Site</dt>
              <dd>{entry.location.name}</dd>
            </div>
          )}
          {entry.website && <div><dt>Website</dt><dd>
            <Link to={'/websites/'+entry.website.id}>{entry.website.name}</Link>
          </dd></div>}
          {entry.project && (
            <div>
              <dt>Project</dt>
              <dd>
                <Link to={`/projects/${entry.project.id}`}>
                  {entry.project.code} · {entry.project.name}
                </Link>
              </dd>
            </div>
          )}
          {entry.asset && (
            <div>
              <dt>Equipment</dt>
              <dd>
                <Link to={`/equipment/${entry.asset.id}`}>
                  {entry.asset.code} · {entry.asset.name}
                </Link>
              </dd>
            </div>
          )}
        </dl>
        <ul className="credFieldList">
          {entry.fields.map((field) => {
            const open =
              revealed?.entry === entry.id && revealed.index === field.index
            return (
              <li className="credField" key={field.index}>
                <div className="credFieldInfo">
                  <span className="credFieldLabel">{field.label}</span>
                  <small>{field.kindLabel}</small>
                </div>
                <code className="credValue">
                  {open ? revealed?.value : field.masked}
                </code>
                <div className="credFieldActions">
                  {field.revealable &&
                    (open ? (
                      <Button
                        type="button"
                        disabled={busy}
                        aria-label={`Hide ${field.label} for ${entry.title}`}
                        onClick={() => setRevealed(null)}
                      >
                        Hide
                      </Button>
                    ) : (
                      <Button
                        type="button"
                        disabled={busy}
                        aria-label={`Reveal ${field.label} for ${entry.title}`}
                        onClick={() => void reveal(entry, field, 'view')}
                      >
                        Reveal
                      </Button>
                    ))}
                  <Button
                    type="button"
                    disabled={busy}
                    aria-label={`Copy ${field.label} for ${entry.title}`}
                    onClick={() => void reveal(entry, field, 'copy')}
                  >
                    Copy
                  </Button>
                </div>
              </li>
            )
          })}
        </ul>
      </article>
    )
  }

  const active = (items || []).filter((entry) => !entry.archived)
  const archived = (items || []).filter((entry) => entry.archived)
  const categoryOptions = categories.length ? categories : FALLBACK_CATEGORIES
  const kindOptions = kinds.length ? kinds : FALLBACK_KINDS

  return (
    <div className="credentialsPage">
      <header className="credHead">
        <div>
          <p className="eyebrow">Secure vault</p>
          <h1 className="moduleHead lockPlate" data-open={unlocked}><Tile of="/vault" size={48}/>Credential vault</h1>
          {website&&<p>Filtered to this website · <Link to="/vault">All credentials</Link></p>}
          <p className="credIntro">
            Secrets stay masked until you reveal or copy a field. Use test credentials only.
          </p>
        </div>
        {unlocked && (
          <Button type="button" onClick={() => void lock()} disabled={busy}>
            Lock vault
          </Button>
        )}
      </header>

      {!unlocked ? (
        <section className="credPanel panel" aria-labelledby="vault-unlock-title">
          <h2 id="vault-unlock-title">Unlock the vault</h2>
          <p>
            Confirm your current password. Access lasts 30 minutes for this session
            only, then locks automatically.
          </p>
          <form className="credUnlock" onSubmit={unlock}>
            <label htmlFor="vault-password">Confirm password</label>
            <input
              id="vault-password"
              name="password"
              type="password"
              autoComplete="current-password"
              required
              maxLength={1024}
            />
            <Button variant="primary" disabled={busy}>
              {busy ? 'Verifying…' : 'Unlock for 30 minutes'}
            </Button>
          </form>
          {error && <p role="alert">{error}</p>}
          {notice && <p role="status">{notice}</p>}
        </section>
      ) : (
        <>
          <section className="credPanel panel credStatus" aria-label="Vault status">
            <p role="status">
              Vault unlocked · locks in {Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")}
              {left <= 60 && <strong role="alert"> Vault locks in less than a minute. Save any changes now.</strong>}
            </p>
            <div className="credActions">
              {!editing && (
                <Button type="button" variant="primary" disabled={busy} onClick={startNew}>
                  New credential
                </Button>
              )}
              <label className="credToggle" htmlFor="vault-show-archived">
                <input
                  id="vault-show-archived"
                  type="checkbox"
                  checked={showArchived}
                  onChange={(event) => setShowArchived(event.target.checked)}
                />
                Show archived
              </label>
            </div>
            {error && <p role="alert">{error}</p>}
            {notice && <p role="status">{notice}</p>}
          </section>

          {editing && (
            <section className="credPanel panel" aria-labelledby="credential-form-title">
              <div className="credFormHead">
                <h2 id="credential-form-title">
                  {editing.id ? 'Edit credential' : 'New credential'}
                </h2>
                <Button type="button" onClick={cancelEdit} disabled={busy}>
                  Cancel
                </Button>
              </div>
              {editing.id && (
                <p className="credHint">
                  Editing loads the current values into this form. They stay in memory
                  and clear when you save, cancel or lock.
                </p>
              )}
              <form className="credForm" onSubmit={save}>
                <label htmlFor="cred-title">Title</label>
                <input
                  id="cred-title"
                  value={editing.title}
                  maxLength={120}
                  required
                  onChange={(event) =>
                    setEditing({ ...editing, title: event.target.value })
                  }
                />
                <label htmlFor="cred-category">Category</label>
                <Select
                  id="cred-category"
                  value={editing.category}
                  onChange={(event) =>
                    setEditing({ ...editing, category: event.target.value })
                  }
                >
                  {categoryOptions.map((category) => (
                    <option key={category} value={category}>
                      {category}
                    </option>
                  ))}
                </Select>
                <div className="credCustomer">
                  <RelationshipPicker<CustomerOption>
                    label="Customer"
                    hint="Search customers by name or number"
                    render={customerLabel}
                    search={customerSearch(csrf)}
                    selected={editing.customer}
                    onSelect={(customer) => {
                      setOptionsError('')
                      setEditing((current) =>
                        current
                          ? {
                              ...current,
                              customer,
                              location: '',
                              website: '', project: '',
                              asset: '',
                              options: null,
                            }
                          : current,
                      )
                    }}
                  />
                </div>
                {editing.customer && (
                  <div className="credLinks">
                    {optionsLoading && <p role="status">Loading customer options…</p>}
                    {optionsError && (
                      <p role="alert">
                        {optionsError}{' '}
                        <Button
                          type="button"
                          onClick={() => setOptionsAttempt((attempt) => attempt + 1)}
                        >
                          Retry
                        </Button>
                      </p>
                    )}
                    <div className="credLinkField">
                      <label htmlFor="cred-site">Site</label>
                      <Select
                        id="cred-site"
                        value={editing.location}
                        onChange={(event) =>
                          setEditing({ ...editing, location: event.target.value })
                        }
                      >
                        <option value="">No site</option>
                        {(editing.options?.locations || []).map((option) => (
                          <option key={option.id} value={option.id}>
                            {option.name}
                          </option>
                        ))}
                      </Select>
                    </div>
                    <div className="credLinkField">
                      <label htmlFor="cred-website">Website</label>
                      <Select id="cred-website" value={editing.website}
                        onChange={event=>setEditing({...editing,website:event.target.value})}>
                        <option value="">No website</option>
                        {(editing.options?.websites||[]).map(x=><option key={x.id} value={x.id}>{x.name} · {x.code}</option>)}
                      </Select>
                    </div>
                    <div className="credLinkField">
                      <label htmlFor="cred-project">Project</label>
                      <Select
                        id="cred-project"
                        value={editing.project}
                        onChange={(event) =>
                          setEditing({ ...editing, project: event.target.value })
                        }
                      >
                        <option value="">No project</option>
                        {(editing.options?.projects || []).map((option) => (
                          <option key={option.id} value={option.id}>
                            {option.code} · {option.name}
                          </option>
                        ))}
                      </Select>
                    </div>
                    <div className="credLinkField">
                      <label htmlFor="cred-asset">Equipment</label>
                      <Select
                        id="cred-asset"
                        value={editing.asset}
                        onChange={(event) =>
                          setEditing({ ...editing, asset: event.target.value })
                        }
                      >
                        <option value="">No equipment</option>
                        {(editing.options?.assets || []).map((option) => (
                          <option key={option.id} value={option.id}>
                            {option.code} · {option.name}
                          </option>
                        ))}
                      </Select>
                    </div>
                  </div>
                )}
                <label htmlFor="cred-expiry">Expiry date</label>
                <input
                  id="cred-expiry"
                  type="date"
                  value={editing.expiry}
                  onChange={(event) =>
                    setEditing({ ...editing, expiry: event.target.value })
                  }
                />
                <fieldset className="credFields">
                  <legend>Fields</legend>
                  {editing.fields.map((field, index) => (
                    <div className="credFieldRow" key={index}>
                      <div className="credLinkField">
                        <label htmlFor={`cred-field-label-${index}`}>Field label</label>
                        <input
                          id={`cred-field-label-${index}`}
                          value={field.label}
                          maxLength={60}
                          onChange={(event) =>
                            updateField(index, { label: event.target.value })
                          }
                        />
                      </div>
                      <div className="credLinkField">
                        <label htmlFor={`cred-field-kind-${index}`}>Field type</label>
                        <Select
                          id={`cred-field-kind-${index}`}
                          value={field.kind}
                          onChange={(event) =>
                            updateField(index, { kind: event.target.value })
                          }
                        >
                          {kindOptions.map((kind) => (
                            <option key={kind.key} value={kind.key}>
                              {kind.label}
                            </option>
                          ))}
                        </Select>
                      </div>
                      <div className="credLinkField credValueField">
                        <label htmlFor={`cred-field-value-${index}`}>Value</label>
                        {field.kind === 'note' ? (
                          <textarea
                            id={`cred-field-value-${index}`}
                            rows={2}
                            maxLength={2000}
                            value={field.value}
                            onChange={(event) =>
                              updateField(index, { value: event.target.value })
                            }
                          />
                        ) : (
                          <input
                            id={`cred-field-value-${index}`}
                            type={
                              field.kind === 'password' || field.kind === 'secret'
                                ? 'password'
                                : 'text'
                            }
                            autoComplete="off"
                            maxLength={2000}
                            value={field.value}
                            onChange={(event) =>
                              updateField(index, { value: event.target.value })
                            }
                          />
                        )}
                      </div>
                      <Button
                        type="button"
                        disabled={busy || editing.fields.length <= 1}
                        aria-label={`Remove field ${index + 1}`}
                        onClick={() =>
                          setEditing({
                            ...editing,
                            fields: editing.fields.filter(
                              (_, position) => position !== index,
                            ),
                          })
                        }
                      >
                        Remove field
                      </Button>
                    </div>
                  ))}
                  <div>
                    <Button
                      type="button"
                      disabled={busy || editing.fields.length >= 20}
                      onClick={() =>
                        setEditing({
                          ...editing,
                          fields: [
                            ...editing.fields,
                            { label: '', kind: 'note', value: '' },
                          ],
                        })
                      }
                    >
                      Add field
                    </Button>
                  </div>
                </fieldset>
                {editing.fields.some((field) => field.kind === 'billing') && (
                  <p className="credHint">
                    Billing references stay masked. Use only the last up to four digits
                    with a mask or the word “ending”.
                  </p>
                )}
                <div className="credActions">
                  <Button variant="primary" disabled={busy}>
                    {busy ? 'Saving…' : 'Save credential'}
                  </Button>
                </div>
              </form>
            </section>
          )}

          {!editing && items === null && (
            <section className="credPanel panel">
              <p role="status">Loading credentials…</p>
              <Button type="button" disabled={busy} onClick={() => void load()}>
                Retry
              </Button>
            </section>
          )}

          {!editing && items !== null && (
            <>
              <section className="credList" aria-label="Stored credentials">
                {!cursor && active.length === 0 && (
                  <p className="credEmpty">No active credentials stored yet.</p>
                )}
                {active.map(card)}
              </section>
              {cursor && <Button type="button" disabled={busy} onClick={() => void load(cursor)}>
                Load older credentials
              </Button>}
              {showArchived && (
                <section className="credList" aria-label="Archived credentials">
                  <h2 className="credSectionTitle">Archived credentials</h2>
                  {!cursor && archived.length === 0 ? (
                    <p className="credEmpty">No archived credentials.</p>
                  ) : (
                    archived.map(card)
                  )}
                </section>
              )}
            </>
          )}
        </>
      )}
    </div>
  )
}
