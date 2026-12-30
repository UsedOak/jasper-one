import {Gallery} from '../Gallery'
import {useEffect, useRef, useState, type FormEvent, type ReactNode} from 'react'
import {Button} from '../Button'
import {Plus, X} from 'lucide-react'
import {
  ALLOWED_PHOTO_TYPES,
  MAX_NOTE,
  MAX_PHOTO_BYTES,
  MAX_PHOTOS,
  createDraft,
  discardDraft,
  listDrafts,
  removeDraft,
  storageMessage,
  subscribeFieldChanges,
  type DraftState,
  type FieldDraft,
} from './db'
import {
  addDraftToLatest,
  fetchRecordDetail,
  searchRecords,
  setDraftRecord,
  syncAccountDrafts,
  syncDraft,
  type ServiceChoice,
  type ServiceDetail,
} from './sync'

export type QuickRecord = {
  id: string
  code: string
  title: string
  version: number
  customerId: string | null
}

type PickedPhoto = {key: string; file: File; url: string}

function Modal({open, onClose, children, className = ''}: {
  open: boolean
  onClose: () => void
  children: ReactNode
  className?: string
}) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const dialog = ref.current
    if (!dialog) return
    if (open && !dialog.open) dialog.showModal()
    if (!open && dialog.open) dialog.close()
  }, [open])
  return <dialog ref={ref} className={className} onClose={onClose} onCancel={event => {
    event.preventDefault()
    onClose()
  }}>
    {open ? children : null}
  </dialog>
}

function useDrafts(accountId: string) {
  const [drafts, setDrafts] = useState<FieldDraft[]>([])
  const [loaded, setLoaded] = useState(false)
  useEffect(() => {
    let active = true
    const load = () => {
      if (!accountId) {
        setDrafts([])
        setLoaded(true)
        return
      }
      void listDrafts(accountId).then(rows => {
        if (!active) return
        setDrafts(rows)
        setLoaded(true)
      }).catch(() => {
        if (active) setLoaded(true)
      })
    }
    load()
    const off = subscribeFieldChanges(load)
    return () => {
      active = false
      off()
    }
  }, [accountId])
  return {drafts, loaded}
}

const STATE_LABELS: Record<DraftState, string> = {
  draft: 'Draft on this device',
  pending: 'Pending sync · Saved on this device',
  syncing: 'Syncing…',
  synced: 'Synced · Saved on the server',
  failed: 'Needs retry',
  needs_review: 'Needs review · Conflict review',
  discarded: 'Discarded',
}

export function QuickNoteSheet({open, onClose, csrf, accountId, record, onSaved, onSynced}: {
  open: boolean
  onClose: () => void
  csrf: string
  accountId: string
  record: QuickRecord | null
  onSaved?: (draft: FieldDraft) => void
  onSynced?: () => void
}) {
  const [note, setNote] = useState('')
  const [photos, setPhotos] = useState<PickedPhoto[]>([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (open) {
      setNote('')
      setPhotos([])
      setError('')
      setBusy(false)
    }
  }, [open])
  const live=useRef<PickedPhoto[]>([])
  useEffect(()=>{
    live.current.filter(p=>!photos.includes(p)).forEach(p=>URL.revokeObjectURL(p.url))
    live.current=photos
  },[photos])
  useEffect(()=>()=>live.current.forEach(p=>URL.revokeObjectURL(p.url)),[])

  function addPhotos(selected: FileList | null) {
    if (!selected) return
    setError('')
    const next: PickedPhoto[] = []
    for (const file of Array.from(selected)) {
      if (photos.length + next.length >= MAX_PHOTOS) {
        setError(`Use up to ${MAX_PHOTOS} photos.`)
        break
      }
      if (!ALLOWED_PHOTO_TYPES.includes(file.type)) {
        setError('Use JPEG, PNG or WebP photos.')
        continue
      }
      if (!file.size || file.size > MAX_PHOTO_BYTES) {
        setError('Each photo must be 10 MiB or smaller.')
        continue
      }
      next.push({key: crypto.randomUUID(), file, url: URL.createObjectURL(file)})
    }
    if (next.length) setPhotos(current => [...current, ...next])
  }

  function removePhoto(key: string) {
    setPhotos(current => current.filter(photo => photo.key !== key))
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    if (!note.trim()) {
      setError('Enter a short note.')
      return
    }
    if (note.trim().length > MAX_NOTE) {
      setError(`Keep the note to ${MAX_NOTE} characters.`)
      return
    }
    setBusy(true)
    setError('')
    try {
      const draft = await createDraft(
        accountId,
        record ? {
          id: record.id,
          reference: record.code,
          title: record.title,
          version: record.version,
          customerId: record.customerId,
        } : null,
        note,
        photos.map(photo => ({name: photo.file.name, type: photo.file.type, blob: photo.file})),
      )
      onSaved?.(draft)
      onClose()
      if (record && navigator.onLine && csrf) {
        void syncDraft(draft.id, csrf).then(() => onSynced?.())
      }
    } catch (error) {
      setError(storageMessage(error))
    } finally {
      setBusy(false)
    }
  }

  return <Modal open={open} onClose={onClose} className="quickNoteDialog">
    <form className="quickNote" onSubmit={save}>
      <header className="quickHead">
        <div>
          <p className="eyebrow">Field work</p>
          <h2>Quick note</h2>
        </div>
        <Button type="button" aria-label="Close quick note" onClick={onClose}><X/></Button>
      </header>
      <p className="quickRecord">
        {record
          ? <><b>{record.code}</b> · {record.title}</>
          : 'No Service record selected. Choose one before this draft can sync.'}
      </p>
      <p className="quickHint">Saved on this device first. Retries keep the same request key, so a saved note is not added twice.</p>
      <label htmlFor="field-note">Field note</label>
      <textarea
        id="field-note"
        className="quickText"
        value={note}
        maxLength={MAX_NOTE}
        onChange={event => setNote(event.target.value)}
        placeholder="Short note from the site or service visit"
        rows={5}
      />
      <small className="quickCount">{note.length} / {MAX_NOTE}</small>
      <div className="quickPhotoActions">
        <label className="fieldFileButton">
          Take photo
          <input
            className="fieldFileInput"
            type="file"
            accept="image/jpeg,image/png,image/webp"
            capture="environment"
            onChange={event => {
              addPhotos(event.target.files)
              event.target.value = ''
            }}
          />
        </label>
        <label className="fieldFileButton">
          Choose photos
          <input
            className="fieldFileInput"
            type="file"
            accept="image/jpeg,image/png,image/webp"
            multiple
            onChange={event => {
              addPhotos(event.target.files)
              event.target.value = ''
            }}
          />
        </label>
      </div>
      <p className="quickHint">Up to {MAX_PHOTOS} photos, 10 MiB each. Photos upload through Files and link to this Service record.</p>
      {photos.length > 0 && <ul className="quickPhotos" aria-label="Selected photos">
        {photos.map(photo => <li key={photo.key}>
          <Gallery photo={photo.url} photos={photos.map(p=>({name:p.file.name,photo:p.url}))}><img src={photo.url} alt=""/></Gallery>
          <span>{photo.file.name}</span>
          <small>{(photo.file.size / 1048576).toFixed(2)} MiB</small>
          <Button type="button" aria-label={`Remove ${photo.file.name}`} onClick={() => removePhoto(photo.key)}><X/></Button>
        </li>)}
      </ul>}
      {error && <p role="alert">{error}</p>}
      <div className="quickButtons">
        <Button type="button" onClick={onClose}>Cancel</Button>
        <Button variant="primary" disabled={busy}>{busy ? 'Saving…' : 'Save note'}</Button>
      </div>
    </form>
  </Modal>
}

function RecordPicker({open, onClose, onPick}: {
  open: boolean
  onClose: () => void
  onPick: (record: ServiceChoice) => void
}) {
  const [query, setQuery] = useState('')
  const [rows, setRows] = useState<ServiceChoice[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [searched, setSearched] = useState(false)

  useEffect(() => {
    if (!open) return
    setQuery('')
    setRows([])
    setError('')
    setSearched(false)
    let active = true
    setBusy(true)
    void searchRecords('').then(result => {
      if (!active) return
      setRows(result)
      setSearched(true)
    }).catch(err => {
      if (active) setError(err instanceof Error ? err.message : 'Service records are unavailable.')
    }).finally(() => {
      if (active) setBusy(false)
    })
    return () => { active = false }
  }, [open])

  async function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      setRows(await searchRecords(query))
      setSearched(true)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Service records are unavailable.')
    } finally {
      setBusy(false)
    }
  }

  return <Modal open={open} onClose={onClose} className="fieldDialog">
    <div className="fieldDialogBody">
      <header className="quickHead">
        <div>
          <p className="eyebrow">Field draft</p>
          <h2>Choose a Service record</h2>
        </div>
        <Button type="button" aria-label="Close record picker" onClick={onClose}><X/></Button>
      </header>
      <p className="quickHint">Choose the open ticket or order before this draft can sync. Archived and restricted customers are not shown.</p>
      <form className="recordSearch" onSubmit={search}>
        <label htmlFor="field-record-search">Search Service records</label>
        <div className="recordSearchRow">
          <input
            id="field-record-search"
            value={query}
            onChange={event => setQuery(event.target.value)}
            placeholder="Reference, title or customer"
            maxLength={160}
          />
          <Button disabled={busy}>{busy ? 'Searching…' : 'Search'}</Button>
        </div>
      </form>
      {error && <p role="alert">{error}</p>}
      {!busy && searched && rows.length === 0 && <p>No open tickets or orders match.</p>}
      {rows.length > 0 && <ul className="recordResults">
        {rows.map(row => <li key={row.id}>
          <button type="button" onClick={() => onPick(row)}>
            <b>{row.code}</b> · {row.title}
            <small>{row.kind === 'ticket' ? 'Ticket' : 'Order'} · {row.status}</small>
          </button>
        </li>)}
      </ul>}
    </div>
  </Modal>
}

function ConflictReview({draft, csrf, onClose, onChanged}: {
  draft: FieldDraft | null
  csrf: string
  onClose: () => void
  onChanged?: () => void
}) {
  const [latest, setLatest] = useState<ServiceDetail | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!draft?.recordId) return
    let active = true
    setLatest(null)
    setError('')
    setBusy(true)
    void fetchRecordDetail(draft.recordId).then(detail => {
      if (active) setLatest(detail)
    }).catch(err => {
      if (active) setError(err instanceof Error ? err.message : 'Latest record state is unavailable.')
    }).finally(() => {
      if (active) setBusy(false)
    })
    return () => { active = false }
  }, [draft?.id, draft?.recordId])

  if (!draft) return null
  const forbidden = latest ? latest.archived || !!latest.restriction : false
  const latestUpdate = latest?.history?.[0]

  async function addToLatest() {
    if (!draft || !latest || forbidden || busy) return
    setBusy(true)
    setError('')
    try {
      await addDraftToLatest(draft.id, latest.version, csrf)
      onChanged?.()
      onClose()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Draft could not be added to the latest version.')
    } finally {
      setBusy(false)
    }
  }

  async function discard() {
    if (!draft || busy) return
    setBusy(true)
    await discardDraft(draft.id)
    onChanged?.()
    onClose()
  }

  return <Modal open={!!draft} onClose={onClose} className="fieldDialog">
    <div className="fieldDialogBody">
      <header className="quickHead">
        <div>
          <p className="eyebrow">Conflict review</p>
          <h2>Review before saving</h2>
        </div>
        <Button type="button" aria-label="Close conflict review" onClick={onClose}><X/></Button>
      </header>
      <p className="quickHint">This draft was not retried automatically because the Service record changed. Compare it with the latest server state, then choose.</p>
      <div className="conflictGrid">
        <section>
          <h3>Your draft</h3>
          <p><b>{draft.recordReference || 'Service record'}</b> · {draft.recordTitle}</p>
          {draft.note && <p className="conflictNote">{draft.note}</p>}
          {draft.photos.length > 0 && <p>{draft.photos.length} photo{draft.photos.length === 1 ? '' : 's'} kept on this device</p>}
          {draft.lastError && <p className="fieldError">{draft.lastError}</p>}
        </section>
        <section>
          <h3>Latest server state</h3>
          {busy && !latest && <p role="status">Loading latest server state…</p>}
          {latest && <>
            <p><b>{latest.code}</b> · {latest.title}</p>
            <p>{latest.kind === 'ticket' ? 'Ticket' : 'Order'} · {latest.status} · version {latest.version}</p>
            {latest.archived && <p className="fieldError">This record is archived. This draft cannot be added until the record is restored.</p>}
            {latest.restriction && <p className="fieldError">This customer is {latest.restriction}. This draft cannot be added until access is restored.</p>}
            {latestUpdate && <p className="conflictNote">
              Latest update by {latestUpdate.actor}: {latestUpdate.action}
              {latestUpdate.reason ? ` — ${latestUpdate.reason}` : ''}
            </p>}
          </>}
          {error && <p role="alert">{error}</p>}
        </section>
      </div>
      <div className="quickButtons conflictButtons">
        <Button type="button" onClick={() => void discard()} disabled={busy}>Discard draft</Button>
        <Button type="button" onClick={onClose} disabled={busy}>Keep draft</Button>
        <Button variant="primary" onClick={() => void addToLatest()} disabled={busy || !latest || forbidden}>
          {busy && latest ? 'Saving…' : 'Add to latest version'}
        </Button>
      </div>
    </div>
  </Modal>
}

export function FieldDraftsPanel({csrf, accountId, recordId, allowNew, onChanged}: {
  csrf: string
  accountId: string
  recordId?: string
  allowNew?: boolean
  onChanged?: () => void
}) {
  const {drafts, loaded} = useDrafts(accountId)
  const [quickOpen, setQuickOpen] = useState(false)
  const [pickerDraft, setPickerDraft] = useState<FieldDraft | null>(null)
  const [conflictDraft, setConflictDraft] = useState<FieldDraft | null>(null)
  const [busy, setBusy] = useState(false)
  const shown = drafts.filter(draft => recordId ? draft.recordId === recordId || draft.recordId === null : true)
  const hasSyncable = shown.some(draft =>
    draft.recordId && !draft.blocked && !draft.conflict
    && ['draft', 'pending', 'failed', 'syncing'].includes(draft.state),
  )
  const hasClearable = shown.some(draft => draft.state === 'synced' || draft.state === 'discarded')

  async function selectRecord(record: ServiceChoice) {
    if (!pickerDraft) return
    const draftId = pickerDraft.id
    setPickerDraft(null)
    await setDraftRecord(draftId, record)
    if (navigator.onLine) {
      await syncDraft(draftId, csrf)
      onChanged?.()
    }
  }

  async function syncNow() {
    if (busy) return
    setBusy(true)
    try {
      await syncAccountDrafts(accountId, csrf)
      onChanged?.()
    } finally {
      setBusy(false)
    }
  }

  async function clearAll() {
    if (busy) return
    setBusy(true)
    try {
      for (const draft of shown) {
        if (draft.state === 'synced' || draft.state === 'discarded') await removeDraft(draft.id)
      }
      onChanged?.()
    } finally {
      setBusy(false)
    }
  }

  if (!allowNew && (!loaded || shown.length === 0)) return null

  return <section className="panel fieldDrafts" aria-labelledby={recordId ? 'field-drafts-title-' + recordId : 'field-drafts-title'}>
    <div className="fieldDraftHead">
      <div>
        <p className="eyebrow">Field work</p>
        <h2 id={recordId ? 'field-drafts-title-' + recordId : 'field-drafts-title'}>Field drafts</h2>
        <p>Local notes and photos stay on this device until saved. Expired or restricted records fail closed without retrying.</p>
      </div>
      <div className="fieldDraftHeadActions">
        {allowNew && <Button type="button" onClick={() => setQuickOpen(true)}><Plus/> New field draft</Button>}
        {hasSyncable && <Button type="button" onClick={() => void syncNow()} disabled={busy}>{busy ? 'Syncing…' : 'Sync now'}</Button>}
        {hasClearable && <Button type="button" onClick={() => void clearAll()} disabled={busy}>Clear saved and discarded</Button>}
      </div>
    </div>
    {!loaded && <p role="status">Loading local drafts…</p>}
    {loaded && shown.length === 0 && <p className="fieldEmpty">No local drafts yet.</p>}
    {shown.length > 0 && <ul className="fieldDraftList">
      {shown.map(draft => <li key={draft.id} className={`fieldDraft is-${draft.state}`}>
        <div className="fieldDraftTop">
          <div>
            <b>{draft.recordReference || 'No Service record selected'}</b>
            {draft.recordTitle && <small> · {draft.recordTitle}</small>}
          </div>
          <span className={`fieldState is-${draft.state}`}>{STATE_LABELS[draft.state]}</span>
        </div>
        {draft.state !== 'synced' && draft.state !== 'discarded' && <>
          <p className="fieldDraftNote">{draft.note}</p>
          <p className="fieldItemState">
            Note: {draft.noteState === 'synced' ? 'Saved' : draft.noteConflict ? 'Conflict review' : 'Pending'}
          </p>
          {draft.photos.length > 0 && <ul className="fieldPhotoStates">
            {draft.photos.map(photo => <li key={photo.id}>
              <span>{photo.name}</span>
              <small>{photo.state === 'synced' ? 'Uploaded and linked' : photo.state === 'failed' ? 'Not saved' : 'Pending'}</small>
              {photo.error && <small className="fieldError">{photo.error}</small>}
            </li>)}
          </ul>}
          {draft.lastError && <p className="fieldError" role="alert">{draft.lastError}</p>}
        </>}
        {draft.state === 'synced' && <p className="fieldDraftNote">Saved on the server. Local note and photo copies are cleared.</p>}
        {draft.state === 'discarded' && <p className="fieldDraftNote">Discarded. Local note and photo copies are cleared.</p>}
        <div className="fieldDraftActions">
          {!draft.recordId && draft.state !== 'discarded' && draft.state !== 'synced'
            && <Button type="button" onClick={() => setPickerDraft(draft)}>Choose record</Button>}
          {(draft.conflict || draft.state === 'needs_review')
            && <Button type="button" onClick={() => setConflictDraft(draft)}>Review conflict</Button>}
          {draft.state === 'failed' && !draft.conflict && !draft.blocked
            && <Button type="button" onClick={() => {
              void syncDraft(draft.id, csrf).then(() => onChanged?.())
            }}>Retry</Button>}
          {['draft', 'pending', 'failed', 'needs_review', 'syncing'].includes(draft.state)
            && <Button type="button" onClick={() => void discardDraft(draft.id)} disabled={draft.state === 'syncing'}>Discard</Button>}
          {(draft.state === 'discarded' || draft.state === 'synced')
            && <Button type="button" onClick={() => void removeDraft(draft.id)}>Clear</Button>}
        </div>
      </li>)}
    </ul>}
    <QuickNoteSheet
      open={quickOpen}
      onClose={() => setQuickOpen(false)}
      csrf={csrf}
      accountId={accountId}
      record={null}
      onSaved={() => onChanged?.()}
    />
    <RecordPicker open={!!pickerDraft} onClose={() => setPickerDraft(null)} onPick={choice => void selectRecord(choice)}/>
    <ConflictReview
      draft={conflictDraft}
      csrf={csrf}
      onClose={() => setConflictDraft(null)}
      onChanged={onChanged}
    />
  </section>
}

export function OfflineShell({accountId}: {accountId: string}) {
  const {drafts, loaded} = useDrafts(accountId)
  const [quickOpen, setQuickOpen] = useState(false)
  const localDrafts = drafts.filter(draft => draft.state !== 'discarded')
  return <div className="offlineShell">
    <section className="panel offlinePanel" role="status" aria-live="polite">
      <p className="eyebrow">Offline</p>
      <h1>Jasper One is offline</h1>
      <p>The app shell is ready. Only local field drafts are available until the connection returns.</p>
      <Button onClick={() => location.reload()}>Try again</Button>
    </section>
    <section className="panel offlineDrafts" aria-labelledby="offline-drafts-title">
      <div className="fieldDraftHead">
        <div>
          <h2 id="offline-drafts-title">Local field drafts</h2>
          <p>Saved on this device only. Sign in again when online to choose a record and sync.</p>
        </div>
        {accountId && <Button onClick={() => setQuickOpen(true)}><Plus/> New local draft</Button>}
      </div>
      {!loaded && <p role="status">Loading local drafts…</p>}
      {loaded && localDrafts.length === 0 && <p className="fieldEmpty">No local drafts. Write a note now and choose its Service record when online.</p>}
      {localDrafts.length > 0 && <ul className="fieldDraftList">
        {localDrafts.map(draft => <li key={draft.id} className={`fieldDraft is-${draft.state}`}>
          <div className="fieldDraftTop">
            <b>{draft.recordReference || 'No Service record selected'}</b>
            <span className={`fieldState is-${draft.state}`}>{STATE_LABELS[draft.state]}</span>
          </div>
          <p className="fieldDraftNote">{draft.note}</p>
          {draft.photos.length > 0 && <p className="fieldItemState">{draft.photos.length} photo{draft.photos.length === 1 ? '' : 's'} saved on this device</p>}
          {draft.lastError && <p className="fieldError">{draft.lastError}</p>}
          {draft.state !== 'syncing' && <div className="fieldDraftActions">
            <Button onClick={() => void discardDraft(draft.id)}>Discard</Button>
          </div>}
        </li>)}
      </ul>}
    </section>
    <QuickNoteSheet
      open={quickOpen}
      onClose={() => setQuickOpen(false)}
      csrf=""
      accountId={accountId}
      record={null}
      onSaved={() => {}}
    />
  </div>
}
