export const MAX_PHOTOS = 3
export const MAX_PHOTO_BYTES = 10 * 1024 * 1024
export const MAX_NOTE = 1000
export const MAX_DRAFTS = 20
export const ALLOWED_PHOTO_TYPES = ['image/jpeg', 'image/png', 'image/webp']

export type DraftState = 'draft' | 'pending' | 'syncing' | 'synced' | 'failed' | 'needs_review' | 'discarded'
export type PhotoState = 'pending' | 'syncing' | 'synced' | 'failed'

export type FieldPhoto = {
  id: string
  name: string
  type: string
  size: number
  bytes?: ArrayBuffer
  blob?: Blob
  nonce: string
  state: PhotoState
  error: string
  uploadId?: string
  uploadRevision?: string
  uploadGeneration?: number
  uploadNumber?: number
}

export type FieldRecord = {
  id: string
  reference: string
  title: string
  version: number
  customerId: string | null
}

export type FieldDraft = {
  id: string
  accountId: string
  deviceId: string
  recordId: string | null
  recordReference: string
  recordTitle: string
  customerId: string | null
  baseVersion: number | null
  note: string
  noteKey: string
  noteState: 'pending' | 'synced'
  noteConflict: boolean
  photos: FieldPhoto[]
  state: DraftState
  lastError: string
  blocked: boolean
  conflict: boolean
  created: string
  updated: string
  lastSync: string | null
}

export type NewPhoto = { name: string; type: string; blob: Blob }

const DB_NAME = 'jasper-field'
const STORE = 'drafts'
const ACTIVE_ACCOUNT = 'jasper.field.accountId'
const DEVICE_ID = 'jasper.field.deviceId'
const CHANGED = 'jasper-field-changed'
let memoryDevice = ''

function id() {
  return crypto.randomUUID()
}

export function storageMessage(error: unknown) {
  if (error instanceof DOMException && (error.name === 'QuotaExceededError' || error.name === 'NS_ERROR_DOM_QUOTA_REACHED')) {
    return 'Device storage is full. Clear old drafts or photos and try again.'
  }
  if (error instanceof Error && error.message) return error.message
  return 'Draft could not be saved on this device. Try again.'
}

function open(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    if (typeof indexedDB === 'undefined') {
      reject(Error('This browser cannot save offline drafts.'))
      return
    }
    const request = indexedDB.open(DB_NAME, 1)
    request.onupgradeneeded = () => {
      const db = request.result
      if (!db.objectStoreNames.contains(STORE)) {
        const store = db.createObjectStore(STORE, { keyPath: 'id' })
        store.createIndex('accountId', 'accountId', { unique: false })
      }
    }
    request.onsuccess = () => resolve(request.result)
    request.onerror = () => reject(Error('Offline draft storage is unavailable.'))
  })
}

function requestValue<T>(request: IDBRequest<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result)
    request.onerror = () => reject(request.error || Error('Draft storage failed.'))
  })
}

function complete(tx: IDBTransaction): Promise<void> {
  return new Promise((resolve, reject) => {
    tx.oncomplete = () => resolve()
    tx.onerror = () => reject(tx.error || Error('Draft storage failed.'))
    tx.onabort = () => reject(tx.error || Error('Draft storage failed.'))
  })
}

export function emitFieldChange() {
  if (typeof window !== 'undefined') window.dispatchEvent(new Event(CHANGED))
}

export function subscribeFieldChanges(listener: () => void) {
  window.addEventListener(CHANGED, listener)
  return () => window.removeEventListener(CHANGED, listener)
}

export function deviceId() {
  try {
    let value = localStorage.getItem(DEVICE_ID)
    if (!value) {
      value = id()
      localStorage.setItem(DEVICE_ID, value)
    }
    return value
  } catch {
    if (!memoryDevice) memoryDevice = id()
    return memoryDevice
  }
}

export function getActiveAccount() {
  try {
    return localStorage.getItem(ACTIVE_ACCOUNT) || ''
  } catch {
    return ''
  }
}

export function setActiveAccount(accountId: string) {
  try {
    if (accountId) localStorage.setItem(ACTIVE_ACCOUNT, accountId)
    else localStorage.removeItem(ACTIVE_ACCOUNT)
  } catch {}
}

export async function listDrafts(accountId: string): Promise<FieldDraft[]> {
  if (!accountId) return []
  const db = await open()
  try {
    const tx = db.transaction(STORE, 'readonly')
    const rows = await requestValue(tx.objectStore(STORE).index('accountId').getAll(accountId))
    return (rows as FieldDraft[]).sort((a, b) => b.created.localeCompare(a.created))
  } finally {
    db.close()
  }
}

export async function getDraft(id: string): Promise<FieldDraft | undefined> {
  const db = await open()
  try {
    const tx = db.transaction(STORE, 'readonly')
    return (await requestValue(tx.objectStore(STORE).get(id))) as FieldDraft | undefined
  } finally {
    db.close()
  }
}

export async function createDraft(
  accountId: string,
  record: FieldRecord | null,
  noteText: string,
  photos: NewPhoto[],
): Promise<FieldDraft> {
  const note = noteText.trim()
  if (!note) throw Error('Enter a short note.')
  if (note.length > MAX_NOTE) throw Error(`Keep the note to ${MAX_NOTE} characters.`)
  if (photos.length > MAX_PHOTOS) throw Error(`Use up to ${MAX_PHOTOS} photos.`)
  for (const photo of photos) {
    if (!ALLOWED_PHOTO_TYPES.includes(photo.type)) {
      throw Error('Use JPEG, PNG or WebP photos.')
    }
    if (!photo.blob.size || photo.blob.size > MAX_PHOTO_BYTES) {
      throw Error('Each photo must be 10 MiB or smaller.')
    }
  }
  const existing = await listDrafts(accountId)
  if (existing.filter(d => d.state !== 'synced' && d.state !== 'discarded').length >= MAX_DRAFTS) {
    throw Error('Too many draft notes on this device. Clear an older draft and try again.')
  }
  const prepared = []
  for (const photo of photos) {
    prepared.push({name: photo.name || 'photo.jpg', type: photo.type, size: photo.blob.size, bytes: await photo.blob.arrayBuffer()})
  }
  const stamp = new Date().toISOString()
  const draft: FieldDraft = {
    id: id(),
    accountId,
    deviceId: deviceId(),
    recordId: record?.id || null,
    recordReference: record?.reference || '',
    recordTitle: record?.title || '',
    customerId: record?.customerId || null,
    baseVersion: record?.version || null,
    note,
    noteKey: id(),
    noteState: 'pending',
    noteConflict: false,
    photos: prepared.map(photo => ({
      id: id(),
      name: photo.name,
      type: photo.type,
      size: photo.size,
      bytes: photo.bytes,
      nonce: id(),
      state: 'pending',
      error: '',
    })),
    state: record ? 'pending' : 'draft',
    lastError: record ? '' : 'Choose a Service record before syncing.',
    blocked: false,
    conflict: false,
    created: stamp,
    updated: stamp,
    lastSync: null,
  }
  const db = await open()
  try {
    const tx = db.transaction(STORE, 'readwrite')
    tx.objectStore(STORE).put(draft)
    await complete(tx)
  } finally {
    db.close()
  }
  emitFieldChange()
  return draft
}

export async function updateDraft(
  id: string,
  change: (draft: FieldDraft) => FieldDraft,
): Promise<FieldDraft | undefined> {
  const db = await open()
  try {
    const tx = db.transaction(STORE, 'readwrite')
    const store = tx.objectStore(STORE)
    const current = (await requestValue(store.get(id))) as FieldDraft | undefined
    if (!current) {
      await complete(tx)
      return undefined
    }
    const copy: FieldDraft = {
      ...current,
      photos: current.photos.map(photo => ({ ...photo })),
    }
    const next = change(copy)
    next.updated = new Date().toISOString()
    store.put(next)
    await complete(tx)
    emitFieldChange()
    return next
  } finally {
    db.close()
  }
}

export async function discardDraft(id: string) {
  await updateDraft(id, draft => ({
    ...draft,
    note: '',
    photos: [],
    noteState: 'pending',
    noteConflict: false,
    state: 'discarded',
    lastError: '',
    blocked: false,
    conflict: false,
  }))
}

export async function removeDraft(id: string) {
  const db = await open()
  try {
    const tx = db.transaction(STORE, 'readwrite')
    tx.objectStore(STORE).delete(id)
    await complete(tx)
  } finally {
    db.close()
  }
  emitFieldChange()
}

export async function pendingDraftCount(accountId: string) {
  const rows = await listDrafts(accountId)
  return rows.filter(d => d.state !== 'synced' && d.state !== 'discarded').length
}

export async function clearAccountDrafts(accountId: string) {
  if (!accountId) return
  const db = await open()
  try {
    const tx = db.transaction(STORE, 'readwrite')
    const store = tx.objectStore(STORE)
    const keys = await requestValue(store.index('accountId').getAllKeys(accountId))
    for (const key of keys) store.delete(key)
    await complete(tx)
  } finally {
    db.close()
  }
  emitFieldChange()
}

export async function clearFieldCaches() {
  try {
    if (typeof caches === 'undefined') return
    const keys = await caches.keys()
    await Promise.all(keys.filter(key => key.startsWith('jasper-shell-')).map(key => caches.delete(key)))
  } catch {}
}
