import {
  getDraft,
  listDrafts,
  updateDraft,
  emitFieldChange,
  type FieldDraft,
  type FieldPhoto,
} from './db'

export type ServiceHistory = {
  actor: string
  action: string
  status: string
  at: string
  reason: string
  version: number
}

export type ServiceDetail = {
  id: string
  kind: string
  code: string
  title: string
  status: string
  version: number
  customerId: string | null
  archived: boolean
  restriction: string
  history: ServiceHistory[]
  references?: { kind: string; id: string; name: string; version: number }[]
}

export type ServiceChoice = {
  id: string
  kind: string
  code: string
  title: string
  status: string
  version: number
  customerId: string | null
  archived: boolean
  restriction: string
}

type UploadResult = {
  id: string
  number: number
  revision: string
  generation: number
}

const draftLocks = new Map<string, Promise<void>>()
const accountLocks = new Map<string, Promise<void>>()

function detailMessage(detail: unknown) {
  if (typeof detail === 'string') return detail
  if (detail && typeof detail === 'object') {
    const record = detail as { detail?: unknown }
    if (typeof record.detail === 'string') return record.detail
  }
  return ''
}

async function errorText(response: Response, fallback = 'Request failed. Try again.') {
  const body = await response.json().catch(() => null)
  return detailMessage(body && typeof body === 'object' ? (body as { detail?: unknown }).detail : body) || fallback
}

function networkText(error: unknown) {
  if (error instanceof DOMException && error.name === 'AbortError') {
    return 'The connection timed out. Saved on this device; retry when online.'
  }
  return navigator.onLine
    ? 'Connection interrupted. Saved on this device; retry when online.'
    : 'Offline. Saved on this device; it will sync when online.'
}

function blockedStatus(status: number, message: string) {
  if (status === 403 || status === 404) return true
  return /restore this record first|restricted|restore this customer first|do not engage|archived|permission|access denied|no longer available/i.test(message)
}

export async function fetchRecordDetail(recordId: string): Promise<ServiceDetail> {
  const response = await fetch('/api/service?id=' + encodeURIComponent(recordId), {
    headers: { Accept: 'application/json' },
    credentials: 'same-origin',
    cache: 'no-store',
    signal: AbortSignal.timeout(12000),
  })
  if (!response.ok) throw Error(await errorText(response, 'Service record is unavailable.'))
  return response.json() as Promise<ServiceDetail>
}

export async function searchRecords(query: string): Promise<ServiceChoice[]> {
  const response = await fetch('/api/service?q=' + encodeURIComponent(query.slice(0, 160)), {
    headers: { Accept: 'application/json' },
    credentials: 'same-origin',
    cache: 'no-store',
    signal: AbortSignal.timeout(12000),
  })
  if (!response.ok) throw Error(await errorText(response, 'Service records are unavailable.'))
  const body = await response.json() as { rows?: ServiceChoice[] }
  return (body.rows || []).filter(row =>
    (row.kind === 'ticket' || row.kind === 'order')
    && !row.archived && !row.restriction,
  )
}

function servicePost(body: Record<string, unknown>, csrf: string) {
  return fetch('/api/service', {
    method: 'POST',
    credentials: 'same-origin',
    cache: 'no-store',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': csrf,
      Accept: 'application/json',
    },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(15000),
  })
}

function photoBlob(photo: FieldPhoto): Blob {
  if (photo.bytes) return new Blob([photo.bytes], {type: photo.type})
  if (photo.blob instanceof Blob) return photo.blob
  throw Error('The saved photo is missing its data.')
}

async function digest(blob: Blob) {
  const data = await blob.arrayBuffer()
  const hash = await crypto.subtle.digest('SHA-256', data)
  return Array.from(new Uint8Array(hash)).map(byte => byte.toString(16).padStart(2, '0')).join('')
}

function photoExtension(type: string) {
  if (type === 'image/png') return 'png'
  if (type === 'image/webp') return 'webp'
  return 'jpg'
}

async function uploadPhoto(draft: FieldDraft, photo: FieldPhoto, csrf: string) {
  const safeReference = (draft.recordReference || 'service').toLowerCase().replace(/[^a-z0-9-]/g, '-')
  const name = `field-${safeReference}-${photo.nonce.slice(0, 8)}.${photoExtension(photo.type)}`
  const form = new FormData()
  form.set('nonce', photo.nonce)
  form.set('original', photo.name)
  form.set('name', name)
  form.set('path', `Service/${draft.recordReference || 'Field notes'}`)
  const file = photoBlob(photo)
  form.set('digest', await digest(file))
  form.set('file', file, photo.name)
  return fetch('/api/files/upload?customer=' + encodeURIComponent(draft.customerId || ''), {
    method: 'POST',
    credentials: 'same-origin',
    cache: 'no-store',
    headers: { 'X-CSRFToken': csrf, Accept: 'application/json' },
    body: form,
    signal: AbortSignal.timeout(45000),
  })
}

function logPhotoError(draft: FieldDraft, photoId: string, message: string): FieldDraft {
  return {
    ...draft,
    photos: draft.photos.map(photo =>
      photo.id === photoId ? { ...photo, state: 'failed', error: message } : photo,
    ),
  }
}

async function runDraft(id: string, csrf: string): Promise<void> {
  let draft = await getDraft(id)
  if (!draft) return
  if (!draft.recordId) {
    await updateDraft(id, row => ({
      ...row,
      state: 'draft',
      lastError: 'Choose a Service record before syncing.',
    }))
    return
  }
  if (draft.blocked || draft.conflict || draft.state === 'needs_review'
    || draft.state === 'synced' || draft.state === 'discarded') return
  if (!navigator.onLine) {
    await updateDraft(id, row => ({
      ...row,
      state: 'pending',
      lastError: 'Offline. Saved on this device; it will sync when online.',
    }))
    return
  }
  draft = await updateDraft(id, row => ({
    ...row,
    state: 'syncing',
    lastError: '',
  })) || draft
  const recordId = draft.recordId
  if (!recordId) return

  try {
    if (draft.noteState !== 'synced') {
      const response = await servicePost({
        action: 'note',
        id: recordId,
        version: draft.baseVersion,
        reason: draft.note,
        key: draft.noteKey,
      }, csrf)
      if (response.status === 409) {
        const message = await errorText(response, 'Record changed. Reload and review it.')
        await updateDraft(id, row => ({
          ...row,
          state: 'needs_review',
          conflict: true,
          noteConflict: true,
          lastError: message,
        }))
        return
      }
      if (!response.ok) {
        const message = await errorText(response, 'The note could not be saved.')
        await updateDraft(id, row => ({
          ...row,
          state: 'failed',
          blocked: blockedStatus(response.status, message),
          lastError: message,
        }))
        return
      }
      const saved = await response.json() as ServiceDetail
      draft = await updateDraft(id, row => ({
        ...row,
        baseVersion: saved.version,
        recordReference: saved.code || row.recordReference,
        recordTitle: saved.title || row.recordTitle,
        noteState: 'synced',
        noteConflict: false,
      })) || draft
    }

    for (const original of draft.photos) {
      if (original.state === 'synced') continue
      let latest = await getDraft(id)
      if (!latest) return
      if (latest.blocked || latest.conflict || ['needs_review', 'discarded', 'synced'].includes(latest.state)) break
      let photo = latest.photos.find(item => item.id === original.id)
      if (!photo || photo.state === 'synced') continue
      const photoId = photo.id

      if (!photo.uploadId) {
        if (!latest.customerId) {
          const message = 'Link a customer before uploading field photos.'
          await updateDraft(id, row => ({
            ...logPhotoError(row, photoId, message),
            state: 'failed',
            lastError: message,
          }))
          continue
        }
        try {
          const response = await uploadPhoto(latest, photo, csrf)
          if (response.status === 409) {
            const message = await errorText(response, 'This photo conflicts with an earlier upload.')
            await updateDraft(id, row => ({
              ...logPhotoError(row, photoId, message),
              state: 'needs_review',
              conflict: true,
              lastError: message,
            }))
            return
          }
          if (!response.ok) {
            const message = await errorText(response, 'The photo could not be uploaded.')
            const blocked = blockedStatus(response.status, message)
            await updateDraft(id, row => ({
              ...logPhotoError(row, photoId, message),
              state: 'failed',
              blocked,
              lastError: message,
            }))
            if (blocked) return
            continue
          }
          const uploaded = await response.json() as Partial<UploadResult>
          if (!uploaded.revision || typeof uploaded.generation !== 'number' || !uploaded.id) {
            const message = 'Upload response was incomplete. Retry this photo.'
            await updateDraft(id, row => ({
              ...logPhotoError(row, photoId, message),
              state: 'failed',
              lastError: message,
            }))
            continue
          }
          draft = await updateDraft(id, row => ({
            ...row,
            photos: row.photos.map(item => item.id === photoId ? {
              ...item,
              state: 'pending',
              error: '',
              uploadId: uploaded.id,
              uploadRevision: uploaded.revision,
              uploadGeneration: uploaded.generation,
              uploadNumber: uploaded.number,
            } : item),
          })) || latest
          photo = draft.photos.find(item => item.id === photoId)
          if (!photo) continue
        } catch (error) {
          const message = networkText(error)
          await updateDraft(id, row => ({
            ...logPhotoError(row, photoId, message),
            state: navigator.onLine ? 'failed' : 'pending',
            lastError: message,
          }))
          if (!navigator.onLine) return
          continue
        }
      }

      latest = await getDraft(id)
      if (!latest) return
      photo = latest.photos.find(item => item.id === photoId)
      if (!photo || !photo.uploadRevision || photo.uploadGeneration === undefined) continue
      try {
        const response = await servicePost({
          action: 'attach',
          id: recordId,
          version: latest.baseVersion,
          relation: 'revision',
          target: photo.uploadRevision,
          targetVersion: photo.uploadGeneration,
          reason: 'Field photo from quick note.',
        }, csrf)
        if (response.status === 409) {
          const message = await errorText(response, 'Record changed. Reload and review it.')
          let detail: ServiceDetail | null = null
          try { detail = await fetchRecordDetail(recordId) } catch {}
          const alreadyLinked = detail?.references?.some(ref =>
            ref.kind === 'revision' && ref.id === photo?.uploadRevision,
          )
          if (alreadyLinked && detail && !detail.archived && !detail.restriction) {
            draft = await updateDraft(id, row => ({
              ...row,
              baseVersion: detail!.version,
              photos: row.photos.map(item => item.id === photoId ? { ...item, state: 'synced', error: '' } : item),
            })) || latest
            continue
          }
          await updateDraft(id, row => ({
            ...logPhotoError(row, photoId, message),
            state: 'needs_review',
            conflict: true,
            lastError: message,
          }))
          return
        }
        if (!response.ok) {
          const message = await errorText(response, 'The photo could not be linked to the record.')
          if (response.status === 400 && /Already linked/i.test(message)) {
            let detail: ServiceDetail | null = null
            try { detail = await fetchRecordDetail(recordId) } catch {}
            draft = await updateDraft(id, row => ({
              ...row,
              baseVersion: detail ? detail.version : row.baseVersion,
              photos: row.photos.map(item => item.id === photoId ? { ...item, state: 'synced', error: '' } : item),
            })) || latest
            continue
          }
          const blocked = blockedStatus(response.status, message)
          await updateDraft(id, row => ({
            ...logPhotoError(row, photoId, message),
            state: 'failed',
            blocked,
            lastError: message,
          }))
          if (blocked) return
          continue
        }
        const saved = await response.json() as ServiceDetail
        draft = await updateDraft(id, row => ({
          ...row,
          baseVersion: saved.version,
          photos: row.photos.map(item => item.id === photoId ? { ...item, state: 'synced', error: '' } : item),
        })) || latest
      } catch (error) {
        const message = networkText(error)
        await updateDraft(id, row => ({
          ...logPhotoError(row, photoId, message),
          state: navigator.onLine ? 'failed' : 'pending',
          lastError: message,
        }))
        if (!navigator.onLine) return
        continue
      }
    }

    draft = await getDraft(id)
    if (!draft) return
    if (draft.blocked || draft.conflict || draft.state === 'needs_review' || draft.state === 'discarded') return
    const allSaved = draft.noteState === 'synced' && draft.photos.every(photo => photo.state === 'synced')
    if (allSaved) {
      await updateDraft(id, row => ({
        ...row,
        state: 'synced',
        note: '',
        photos: [],
        noteConflict: false,
        conflict: false,
        lastError: '',
        lastSync: new Date().toISOString(),
      }))
    } else {
      const failedPhoto = draft.photos.find(photo => photo.state !== 'synced')
      const message = failedPhoto?.error || draft.lastError || 'Some items did not save. Retry when online.'
      await updateDraft(id, row => ({
        ...row,
        state: 'failed',
        lastError: message,
      }))
    }
  } catch (error) {
    const message = networkText(error)
    await updateDraft(id, row => ({
      ...row,
      state: navigator.onLine ? 'failed' : 'pending',
      lastError: message,
    }))
  }
}

export function syncDraft(id: string, csrf: string): Promise<void> {
  const running = draftLocks.get(id)
  if (running) return running
  const task = runDraft(id, csrf).finally(() => draftLocks.delete(id))
  draftLocks.set(id, task)
  return task
}

export function syncAccountDrafts(accountId: string, csrf: string): Promise<void> {
  const running = accountLocks.get(accountId)
  if (running) return running
  const task = (async () => {
    if (!navigator.onLine) return
    const rows = await listDrafts(accountId)
    for (const draft of rows) {
      if (draft.state === 'synced' || draft.state === 'discarded' || draft.conflict || draft.blocked) continue
      if (draft.state === 'needs_review') continue
      if (!draft.recordId) continue
      await syncDraft(draft.id, csrf)
    }
  })().finally(() => accountLocks.delete(accountId))
  accountLocks.set(accountId, task)
  return task
}

export async function setDraftRecord(id: string, record: ServiceChoice) {
  const updated = await updateDraft(id, draft => ({
    ...draft,
    recordId: record.id,
    recordReference: record.code,
    recordTitle: record.title,
    customerId: record.customerId,
    baseVersion: record.version,
    state: draft.conflict ? 'needs_review' : 'pending',
    lastError: '',
    blocked: false,
  }))
  emitFieldChange()
  return updated
}

export async function addDraftToLatest(id: string, version: number, csrf: string) {
  const updated = await updateDraft(id, draft => ({
    ...draft,
    baseVersion: version,
    conflict: false,
    state: 'pending',
    noteConflict: false,
    lastError: '',
    blocked: false,
    photos: draft.photos.map(photo => ({
      ...photo,
      state: photo.state === 'synced' ? 'synced' : 'pending',
      error: '',
    })),
  }))
  emitFieldChange()
  if (updated) await syncDraft(id, csrf)
}
