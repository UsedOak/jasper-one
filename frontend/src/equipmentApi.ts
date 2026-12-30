import { useRef,useState } from 'react'
import type { CustomerOption } from './Selection'

export type Doc = { id: string; name: string; number: number; kind: string; photo: string; download: string }
export type Options = { locations: { id: string; name: string; address: string }[]; files: Doc[] }
export type History = {
  at: string
  actor: string
  action: string
  reason: string
  customer: string
  location: string
  equipment: string
  changes: Record<string, unknown>
}
export type Warranty = {
  kind: string
  status: string
  days: number | null
  expires: string
  start: string
  warning: number | null
  terms: string
  source: string
  document: string
}
export type Asset = {
  id: string
  code: string
  name: string
  manufacturer: string
  model: string
  serial: string
  mac: string
  firmware: string
  specifications: string
  category:string
  notes:string
  placement:string
  inventory:import('./Inventory').Part[]
  purchased: string
  installed: string
  customer: CustomerOption
  site: string
  location: string
  version: number
  photo: string
  retired: string
  coverage: Warranty[]
  documents: Doc[]
  events: History[]
  revisions: number
  labels: { id: string; purpose: string; retired: boolean }[]
}

export async function post<T>(csrf: string, body: object, signal?: AbortSignal, vault = false): Promise<T> {
  const r = await fetch('/api/equipment' + (vault ? '/vault' : ''), {
    method: 'POST',
    signal,
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
    body: JSON.stringify(body),
  })
  if (!r.ok) {
    const e = await r.json().catch(() => null)
    throw Error(
      e?.detail ||
        Object.entries(e || {})
          .map(([k, v]) => k + ' ' + v)
          .join(' ') ||
        'Request failed. Refresh and try again.',
    )
  }
  return r.headers.get('content-disposition') ? ((await r.blob()) as T) : r.json()
}
export function useTask() {
  const [error, fail] = useState(''),
    [busy, set] = useState(false)
  const inFlight=useRef(false)
  async function run(fn: () => Promise<void>) {
    if (inFlight.current) return
    inFlight.current=true
    set(true)
    fail('')
    try {
      await fn()
    } catch (e) {
      fail(e instanceof Error ? e.message : 'Check your connection.')
    } finally {
      inFlight.current=false
      set(false)
    }
  }
  return { error, busy, run, fail }
}
export function blocked(c: CustomerOption) {
  return ['Archived', 'Do Not Engage'].includes(c.status)
}
export const when = (date: string) => new Date(date).toLocaleString()
