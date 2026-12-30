import { useState, useEffect, useId, useRef, type InputHTMLAttributes } from 'react'

type Props = Omit<InputHTMLAttributes<HTMLInputElement>, 'onChange' | 'value' | 'defaultValue'> & {
  csrf: string
  field: string
  label: string
  initial?: string
  maker?: string
  component?: string
  update?: (value: string) => void
  multi?: boolean
  all?: boolean
}
export function Suggest({
  csrf,
  field,
  label,
  initial = '',
  maker = '',
  component = '',
  update,
  multi = false,
  all = false,
  ...props
}: Props) {
  const [composing,compose]=useState(false)
  const id = useId(),
    input = useRef<HTMLInputElement>(null)
  const [value, set] = useState(initial),
    [active, open] = useState(false),
    [list, show] = useState<string[]>([]),
    [index, select] = useState(-1)
  useEffect(() => {
    if (all) set(initial)
  }, [initial, all])
  const q = (multi ? value.split(',').at(-1)! : value).trim()
  useEffect(() => {
    show([])
    select(-1)
    if (composing||!active || (!all && !q)) return
    const ctrl = new AbortController()
    const timer = setTimeout(async () => {
      try {
        const res = await fetch('/api/suggest', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
          body: JSON.stringify({ field, q, component, maker }),
          signal: ctrl.signal,
        })
        if (res.ok) {
          const data: string[] = await res.json()
          if (!ctrl.signal.aborted) show(data.filter((x) => x.length <= (props.maxLength || 180)))
        }
      } catch {
        /* Optional suggestions must never block free typing. */
      }
    }, 150)
    return () => {
      clearTimeout(timer)
      ctrl.abort()
    }
  }, [active, q, csrf, maker, component, field, all,composing])
  function change(next: string) {
    set(next)
    update?.(next)
    select(-1)
    show([])
  }
  function choose(v: string) {
    const next = multi && value.includes(',') ? value.slice(0, value.lastIndexOf(',') + 1) + ' ' + v : v
    if (next.length <= (props.maxLength || 500)) change(next)
    input.current?.focus()
    open(false)
  }
  return (
    <div className="suggest">
      <label htmlFor={id}>{label}</label>
      <input
        {...props}
        id={id}
        ref={input}
        onCompositionStart={()=>compose(true)} onCompositionEnd={()=>compose(false)}
        role="combobox"
        aria-autocomplete="list"
        autoComplete="off"
        value={value}
        aria-expanded={active && !!list.length}
        aria-controls={id + '-options'}
        aria-activedescendant={index >= 0 ? id + '-' + index : undefined}
        onChange={(e) => {
          change(e.target.value)
          open(true)
        }}
        onFocus={() => open(true)}
        onBlur={() => open(false)}
        onKeyDown={(e) => {
          if (e.key === 'Escape' && active && list.length) {
            e.preventDefault()
            e.stopPropagation()
            open(false)
          }
          if (!active || !list.length) return
          if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
            e.preventDefault()
            const i = (index + (e.key === 'ArrowDown' ? 1 : index < 0 ? 0 : -1) + list.length) % list.length
            select(i)
            document.getElementById(id + '-' + i)?.scrollIntoView({ block: 'nearest' })
          }
          if (e.key === 'Enter' && index >= 0) {
            e.preventDefault()
            choose(list[index])
          }
        }}
      />
      {active && !!list.length && (
        <div className="suggestions" role="listbox" id={id + '-options'} aria-label={label + ' suggestions'}>
          {list.map((v, i) => (
            <button
              type="button"
              key={v}
              role="option"
              id={id + '-' + i}
              tabIndex={-1}
              aria-selected={index === i}
              onPointerDown={(e) => e.preventDefault()}
              onClick={() => choose(v)}
            >
              {v}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
