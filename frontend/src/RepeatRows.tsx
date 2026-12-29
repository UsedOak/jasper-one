import type { ReactNode } from 'react'
import { Plus, Trash2 } from 'lucide-react'
import { Button } from './Button'

export function RepeatRows<T extends { key: string }>({
  title,
  noun, addLabel,
  rows,
  render,
  remove,
  add,
  disabled,
  total,
}: {
  title: string
  noun: string
  addLabel?:string
  rows: T[]
  render: (row: T) => ReactNode
  remove: (key: string) => void
  add: () => void
  disabled: boolean
  total?: ReactNode
}) {
  return (
    <div className="repeatGroup">
      <h4>{title}</h4>
      {rows.map((r, i) => (
        <fieldset key={r.key} className="repeatLine">
          <legend className="sr-only">
            {title} {i + 1}
          </legend>
          <div className="repeatFields">{render(r)}</div>
          <Button type="button" aria-label={'Remove ' + noun + ' ' + (i + 1)} onClick={() => remove(r.key)}>
            <Trash2 />
          </Button>
        </fieldset>
      ))}
      <div aria-live="polite">{total}</div>
      <Button type="button" disabled={disabled} onClick={add}>
        <Plus />
        {addLabel||'Add '+noun}
      </Button>
    </div>
  )
}
