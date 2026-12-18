import { useState } from 'react'
import { Plus, Trash2 } from 'lucide-react'
import { Suggest } from './Suggest'
import { Button } from './Button'
export const types = ['General equipment', 'Desktop computer', 'Laptop computer', 'Server']
const groups: Record<string, string[]> = {
  Processor: ['manufacturer', 'model', 'quantity'],
  Memory: ['capacityGB', 'type', 'speedMT', 'modules'],
  Storage: ['type', 'manufacturer', 'model', 'capacityGB'],
  Graphics: ['manufacturer', 'model', 'memoryGB'],
  Motherboard: ['manufacturer', 'model'],
  'Operating system': ['name', 'edition', 'version'],
}
const limits: Record<string, number> = {
  quantity: 4096,
  modules: 4096,
  capacityGB: 100000000,
  speedMT: 1000000,
  memoryGB: 100000,
}
const captions: Record<string, string> = {
  quantity: 'Quantity',
  modules: 'Module count',
  capacityGB: 'Capacity (GB)',
  speedMT: 'Speed (MT/s)',
  memoryGB: 'Dedicated memory (GB)',
}
function caption(k: string) {
  return captions[k] || k[0].toUpperCase() + k.slice(1)
}
export type Part = { kind: string } & Record<string, string | number>
export function Parts({ parts }: { parts: Part[] }) {
  return (
    <div className="parts">
      {parts.map((part, i) => (
        <article key={i}>
          <b>{part.kind}</b>
          {groups[part.kind]
            ?.filter((k) => part[k])
            .map((k) => (
              <div key={k}>
                {caption(k)} · {part[k]}
              </div>
            ))}
        </article>
      ))}
    </div>
  )
}
export function Inventory({ csrf, initial, computer }: { csrf: string; initial: Part[]; computer: boolean }) {
  const [rows, set] = useState(() => initial.map((p) => ({ key: crypto.randomUUID(), p })))
  function change(key: string, field: string, value: string) {
    set((old) =>
      old.map((r) => {
        if (r.key !== key) return r
        const p = { ...r.p }
        if (!value.trim()) delete p[field]
        else p[field] = limits[field] ? Number(value) : value
        return { ...r, p }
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
      <div className="componentTools">
        {Object.keys(groups).map((kind) => (
          <Button
            type="button"
            key={kind}
            disabled={rows.length >= 128}
            onClick={() => set([...rows, { key: crypto.randomUUID(), p: { kind } }])}
          >
            <Plus />
            {kind}
          </Button>
        ))}
      </div>
      <div className="parts">
        {rows.map(({ key, p }) => (
          <fieldset key={key}>
            <legend>{p.kind}</legend>
            <div className="partFields">
              {groups[p.kind].map((k) =>
                limits[k] ? (
                  <label key={k}>
                    {caption(k)}
                    <input
                      type="number"
                      min={1}
                      step={1}
                      max={limits[k]}
                      defaultValue={p[k]}
                      onChange={(e) => change(key, k, e.target.value)}
                    />
                  </label>
                ) : (
                  <Suggest
                    key={k}
                    csrf={csrf}
                    field={k}
                    component={p.kind}
                    label={caption(k)}
                    initial={String(p[k] ?? '')}
                    maxLength={120}
                    maker={k === 'model' ? String(p.manufacturer || '') : ''}
                    update={(v) => change(key, k, v)}
                  />
                ),
              )}
            </div>
            <Button type="button" onClick={() => set(rows.filter((x) => x.key !== key))}>
              <Trash2 />
              Remove {p.kind}
            </Button>
          </fieldset>
        ))}
      </div>
    </section>
  )
}
