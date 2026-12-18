import { useState } from 'react'
import { RepeatRows } from './RepeatRows'
import { Suggest } from './Suggest'
export const types = ['General equipment', 'Desktop computer', 'Laptop computer', 'Server']
const groups: Record<string, string[]> = {
  Processor: ['manufacturer', 'model', 'quantity'],
  Memory: ['moduleGB', 'type', 'speedMT', 'modules'],
  Storage: ['type', 'manufacturer', 'model', 'capacityGB'],
  Graphics: ['manufacturer', 'model', 'memoryGB'],
  Motherboard: ['manufacturer', 'model'],
  'Operating system': ['name', 'edition', 'version'],
}
const limits: Record<string, number> = {
  moduleGB: 100000000,
  moduleTB: 100000,
  capacityTB: 100000,
  quantity: 4096,
  modules: 4096,
  capacityGB: 100000000,
  speedMT: 1000000,
  memoryGB: 100000,
}
const captions: Record<string, string> = {
  quantity: 'Quantity',
  modules: 'Quantity',
  moduleGB: 'Capacity per module (GB)',
  moduleTB: 'Capacity per module (TB)',
  capacityTB: 'Capacity (TB)',
  capacityGB: 'Capacity (GB)',
  speedMT: 'Speed (MT/s)',
  memoryGB: 'Dedicated memory (GB)',
}
function caption(k: string) {
  return captions[k] || k[0].toUpperCase() + k.slice(1)
}
export type Part = { kind: string } & Record<string, string | number>
const nouns: Record<string, string> = { Storage: 'drive', Graphics: 'graphics adapter' }
function memory(parts: Part[]) {
  const rows = parts.filter((p) => p.kind === 'Memory')
  if (!rows.length) return null
  if (rows.some((p) => !p.modules || (!p.moduleGB && !p.moduleTB)))
    return <p>Total installed memory unknown · Enter quantity and capacity per module for each row.</p>
  const total = rows.reduce(
    (n, p) => n + Number(p.modules) * (Number(p.moduleGB) || Number(p.moduleTB) * 1024),
    0,
  )
  return (
    <p>
      <b>Total installed memory: {total} GB</b>
      {rows.some((p) => p.moduleTB) && ' · 1 TB = 1,024 GB for memory'}
    </p>
  )
}
function fields(p: Part) {
  return groups[p.kind].map((k) =>
    k === 'moduleGB'
      ? p.capacityGB
        ? 'capacityGB'
        : p.moduleTB
          ? 'moduleTB'
          : k
      : k === 'capacityGB' && p.capacityTB
        ? 'capacityTB'
        : k,
  )
}
// Decimal micro-GB. Round only the final displayed hundredths.
export function storageTotal(parts: Part[]) {
  const drives = parts.filter((p) => p.kind === 'Storage')
  if (!drives.length) return null
  let sum = 0n,
    known = 0
  for (const drive of drives) {
    const amount = String(drive.capacityTB ?? drive.capacityGB ?? '')
    if (!/^[0-9]{1,9}(?:[.][0-9]{1,6})?$/.test(amount)) continue
    const [whole, fraction = ''] = amount.split('.')
    const units = BigInt(whole + fraction.padEnd(6, '0'))
    if (units === 0n) continue
    sum += units * (drive.capacityTB != null ? 1000n : 1n)
    known++
  }
  const tb = sum >= 1000000000n
  const divisor = tb ? 10000000n : 10000n
  const value = (sum + divisor / 2n) / divisor
  const digits = String(value % 100n)
    .padStart(2, '0')
    .replace(/0+$/, '')
  const label = !known
    ? 'Unknown'
    : value === 0n
      ? '<0.01 GB'
      : String(value / 100n) + (digits ? '.' + digits : '') + (tb ? ' TB' : ' GB')
  return (
    <p className="rawTotal" aria-live="polite">
      <b>Raw installed storage: {label}</b>
      {known !== drives.length && ' · Incomplete inventory (' + known + ' of ' + drives.length + ' drives)'}
      <small>Decimal units · Before RAID or formatting</small>
    </p>
  )
}
export function Parts({ parts }: { parts: Part[] }) {
  return (
    <div className="parts">
      {memory(parts)}
      {storageTotal(parts)}
      {Object.keys(groups)
        .flatMap((kind) => parts.filter((p) => p.kind === kind))
        .map((part, i) => (
          <article key={i}>
            <b>{part.kind}</b>
            {fields(part)
              ?.filter((k) => part[k])
              .map((k) => (
                <div key={k}>
                  {part.kind === 'Memory' && k === 'capacityGB'
                    ? 'Legacy capacity (GB, basis unknown)'
                    : caption(k)}{' '}
                  · {part[k]}
                </div>
              ))}
          </article>
        ))}
    </div>
  )
}
export function Inventory({ csrf, initial, computer }: { csrf: string; initial: Part[]; computer: boolean }) {
  const [rows, set] = useState(() =>
    initial.map((p) => ({ key: crypto.randomUUID(), p, unit: p.moduleTB || p.capacityTB ? 'TB' : 'GB' })),
  )
  function change(key: string, field: string, value: string) {
    set((old) =>
      old.map((r) => {
        if (r.key !== key) return r
        const p = { ...r.p }
        if (!value.trim()) delete p[field]
        else
          p[field] =
            limits[field] &&
            !(p.kind === 'Storage' && field.startsWith('capacity') && !/^[0-9]+$/.test(value))
              ? Number(value)
              : value
        return { ...r, p }
      }),
    )
  }
  function unit(key: string, old: string, next: string) {
    set(
      rows.map((r) => {
        if (key !== r.key) return r
        const p = { ...r.p }
        if (p[old]) {
          p[old.slice(0, -2) + next] = p[old]
          delete p[old]
        }
        return { ...r, p, unit: next }
      }),
    )
  }
  if (!computer && JSON.stringify(rows.map((r) => r.p)) !== JSON.stringify(initial))
    return (
      <p role="alert">
        Unsaved component edits are held while you switch types. Choose a computer type to save those edits.
        Saving as general equipment keeps the previously saved inventory.
      </p>
    )
  if (!computer)
    return initial.length ? (
      <p>Saved hardware stays on this record. Choose a computer type to view or edit it.</p>
    ) : null
  return (
    <section className="inventory wide">
      <h3>Hardware inventory</h3>
      <p>Add known components. Leave unknown details blank.</p>
      <input type="hidden" name="parts" value={JSON.stringify(rows.map((r) => r.p))} />
      {Object.keys(groups).map((kind) => (
        <RepeatRows
          key={kind}
          title={kind}
          noun={nouns[kind] || kind.toLowerCase()}
          rows={rows.filter((r) => r.p.kind === kind)}
          disabled={rows.length >= 128}
          add={() => set([...rows, { key: crypto.randomUUID(), p: { kind }, unit: 'GB' }])}
          remove={(key) => set(rows.filter((r) => r.key !== key))}
          total={
            kind === 'Memory'
              ? memory(rows.map((r) => r.p))
              : kind === 'Storage'
                ? storageTotal(rows.map((r) => r.p))
                : null
          }
          render={({ key, p, unit: u }) =>
            fields(p).map((field) => {
              const legacy = kind === 'Memory' && field === 'capacityGB'
              const capacity = !legacy && /^(module|capacity)(GB|TB)$/.test(field)
              const k = capacity ? field.slice(0, -2) + u : field
              if (!limits[k])
                return (
                  <Suggest
                    key={k}
                    csrf={csrf}
                    field={k}
                    component={kind}
                    label={caption(k)}
                    initial={String(p[k] ?? '')}
                    maxLength={120}
                    maker={k === 'model' ? String(p.manufacturer || '') : ''}
                    update={(v) => change(key, k, v)}
                  />
                )
              return (
                <div className="quantity" key={k}>
                  <label>
                    {legacy ? 'Legacy capacity (GB, basis unknown)' : caption(k)}
                    <input
                      type="number"
                      min={kind === 'Storage' ? 0.000001 : 1}
                      step={kind === 'Storage' ? 0.000001 : 1}
                      max={limits[k]}
                      defaultValue={p[k]}
                      onChange={(e) => change(key, k, e.target.value)}
                    />
                  </label>
                  {capacity && (
                    <select
                      aria-label={kind + ' capacity unit'}
                      value={u}
                      onChange={(e) => unit(key, k, e.target.value)}
                    >
                      <option>GB</option>
                      <option>TB</option>
                    </select>
                  )}
                </div>
              )
            })
          }
        />
      ))}
    </section>
  )
}
