import { useEffect, useState, type FormEvent } from 'react'
import { Button } from './Button'

type Category = { key: string; label: string; archived: boolean; selected: boolean }
type Field = {
  key: string
  label: string
  type: string
  required: boolean
  constraints: { max_length?: number; min?: number; max?: number; choices?: string[] }
  archived: boolean
  value: unknown
  stored_label: string | null
  stored_version: number | null
}
type Data = {
  scope: string
  id: string
  version: number
  categories: Category[]
  tags: Category[]
  fields: Field[]
  values: { categories: string[]; tags: string[]; fields: Record<string, unknown> }
  missing_required: string[]
}

type Props = {
  scope: string
  id: string
  version: number
  csrf: string
  disabled?: boolean
  onSaved?: (version: number) => void
}

function problem(error: unknown) {
  const value = error as { detail?: string }
  return value?.detail || 'Request failed. Refresh and try again.'
}

function fieldInput(field: Field, value: unknown, change: (value: unknown) => void, id: string) {
  if (field.type === 'yes_no') {
    return (
      <select
        id={id}
        value={value === true ? 'yes' : value === false ? 'no' : ''}
        onChange={(event) => change(event.target.value === '' ? null : event.target.value === 'yes')}
      >
        <option value="">Not set</option>
        <option value="yes">Yes</option>
        <option value="no">No</option>
      </select>
    )
  }
  if (field.type === 'single_choice') {
    return (
      <select
        id={id}
        value={typeof value === 'string' ? value : ''}
        onChange={(event) => change(event.target.value || null)}
      >
        <option value="">Not set</option>
        {(field.constraints.choices || []).map((choice) => (
          <option key={choice} value={choice}>
            {choice}
          </option>
        ))}
      </select>
    )
  }
  if (field.type === 'long_text') {
    return (
      <textarea
        id={id}
        rows={3}
        maxLength={field.constraints.max_length}
        value={typeof value === 'string' ? value : ''}
        onChange={(event) => change(event.target.value)}
      />
    )
  }
  if (field.type === 'number') {
    return (
      <input
        id={id}
        type="number"
        min={field.constraints.min}
        max={field.constraints.max}
        step="any"
        value={typeof value === 'number' ? value : value === null || value === undefined ? '' : String(value)}
        onChange={(event) => change(event.target.value === '' ? null : Number(event.target.value))}
      />
    )
  }
  if (field.type === 'date') {
    return (
      <input
        id={id}
        type="date"
        value={typeof value === 'string' ? value : ''}
        onChange={(event) => change(event.target.value || null)}
      />
    )
  }
  return (
    <input
      id={id}
      type="text"
      maxLength={field.constraints.max_length}
      value={typeof value === 'string' ? value : ''}
      onChange={(event) => change(event.target.value)}
    />
  )
}

export function RecordExtras({ scope, id, version, csrf, disabled, onSaved }: Props) {
  const [data, setData] = useState<Data | null>(null)
  const [categories, setCategories] = useState<string[]>([])
  const [tags, setTags] = useState<string[]>([])
  const [values, setValues] = useState<Record<string, unknown>>({})
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  async function load(signal?: AbortSignal) {
    setError('')
    const response = await fetch(`/api/business/records/${scope}/${id}`, {
      cache: 'no-store',
      signal: signal || AbortSignal.timeout(15000),
    })
    const body = await response.json().catch(() => null)
    if (!response.ok) throw new Error(body?.detail || 'Managed fields are unavailable.')
    const next = body as Data
    setData(next)
    setCategories(next.values.categories)
    setTags(next.values.tags)
    setValues({ ...next.values.fields })
  }

  useEffect(() => {
    const control = new AbortController()
    load(control.signal).catch((problemValue: unknown) => {
      if (!control.signal.aborted) setError(problem(problemValue))
    })
    return () => control.abort()
  }, [scope, id, version])

  function toggle(list: string[], key: string, add: boolean) {
    return add ? [...list, key] : list.filter((item) => item !== key)
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!data || busy || disabled) return
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const payload: Record<string, unknown> = {
        version: data.version,
        categories,
        tags,
        fields: {},
      }
      const fields: Record<string, unknown> = {}
      for (const field of data.fields) {
        if (field.archived) continue
        const value = values[field.key]
        if (value === undefined || value === null || value === '') continue
        fields[field.key] = value
      }
      payload.fields = fields
      if (reason.trim()) payload.reason = reason.trim()
      const response = await fetch(`/api/business/records/${scope}/${id}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
        body: JSON.stringify(payload),
        cache: 'no-store',
      })
      const body = await response.json().catch(() => null)
      if (!response.ok) throw new Error(body?.detail || 'Managed fields could not be saved.')
      const next = body as Data
      setData(next)
      setCategories(next.values.categories)
      setTags(next.values.tags)
      setValues({ ...next.values.fields })
      setReason('')
      setNotice('Classifications and fields saved.')
      onSaved?.(next.version)
    } catch (problemValue) {
      setError(problem(problemValue))
    } finally {
      setBusy(false)
    }
  }

  if (error && !data)
    return (
      <section className="panel" aria-label="Classifications and fields">
        <h2>Classifications &amp; fields</h2>
        <p role="alert">{error}</p>
        <Button type="button" onClick={() => load().catch((e) => setError(problem(e)))}>
          Retry
        </Button>
      </section>
    )
  if (!data)
    return (
      <section className="panel" aria-label="Classifications and fields">
        <h2>Classifications &amp; fields</h2>
        <p role="status">Loading classifications and fields…</p>
      </section>
    )

  const activeCategories = data.categories.filter((item) => !item.archived)
  const activeTags = data.tags.filter((item) => !item.archived)
  const archivedCategories = data.categories.filter((item) => item.archived && item.selected)
  const archivedTags = data.tags.filter((item) => item.archived && item.selected)
  const activeFields = data.fields.filter((item) => !item.archived)
  const archivedFields = data.fields.filter((item) => item.archived)
  if (!data.categories.length && !data.tags.length && !data.fields.length) return null

  return (
    <section className="panel" aria-label="Classifications and fields">
      <h2>Classifications &amp; fields</h2>
      {disabled && <p>Read-only for this record. Managed values stay available for review.</p>}
      <form onSubmit={save} noValidate>
        {!!data.missing_required.length && (
          <p role="note">Required: {data.missing_required.join(', ')}</p>
        )}
        {!!activeCategories.length && (
          <fieldset>
            <legend>Categories</legend>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem 1rem' }}>
              {activeCategories.map((item) => (
                <label key={item.key}>
                  <input
                    type="checkbox"
                    checked={categories.includes(item.key)}
                    disabled={disabled || busy}
                    onChange={(event) =>
                      setCategories((list) => toggle(list, item.key, event.target.checked))
                    }
                  />
                  {item.label}
                </label>
              ))}
            </div>
          </fieldset>
        )}
        {!!activeTags.length && (
          <fieldset>
            <legend>Tags</legend>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem 1rem' }}>
              {activeTags.map((item) => (
                <label key={item.key}>
                  <input
                    type="checkbox"
                    checked={tags.includes(item.key)}
                    disabled={disabled || busy}
                    onChange={(event) =>
                      setTags((list) => toggle(list, item.key, event.target.checked))
                    }
                  />
                  {item.label}
                </label>
              ))}
            </div>
          </fieldset>
        )}
        {!!(archivedCategories.length || archivedTags.length) && (
          <p>
            Archived selections kept: {[...archivedCategories, ...archivedTags].map((item) => item.label).join(', ')}
          </p>
        )}
        {activeFields.map((field) => (
          <div key={field.key}>
            <label htmlFor={`managed-${scope}-${field.key}`}>
              {field.label}
              {field.required ? ' · Required' : ' · Optional'}
            </label>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              {fieldInput(
                field,
                values[field.key],
                (value) => setValues((current) => ({ ...current, [field.key]: value })),
                `managed-${scope}-${field.key}`,
              )}
              {!disabled && values[field.key] !== undefined && values[field.key] !== null && values[field.key] !== '' && (
                <Button
                  type="button"
                  onClick={() => setValues((current) => ({ ...current, [field.key]: null }))}
                >
                  Clear
                </Button>
              )}
            </div>
            <small>
              {field.required
                ? 'Required when a new record is created.'
                : 'Optional. Saved values stay readable if the field is archived.'}
            </small>
          </div>
        ))}
        {!!archivedFields.length && (
          <div>
            <h3>Archived field values</h3>
            {archivedFields.map((field) => (
              <p key={field.key}>
                <strong>{field.label}</strong> ·{' '}
                {field.value === null || field.value === undefined || field.value === ''
                  ? 'No value'
                  : typeof field.value === 'boolean'
                    ? field.value
                      ? 'Yes'
                      : 'No'
                    : String(field.value)}
              </p>
            ))}
          </div>
        )}
        {!disabled && (
          <>
            <label htmlFor={`managed-reason-${scope}-${id}`}>Reason · Optional</label>
            <input
              id={`managed-reason-${scope}-${id}`}
              type="text"
              maxLength={500}
              value={reason}
              onChange={(event) => setReason(event.target.value)}
              placeholder="Why these values changed"
            />
          </>
        )}
        {notice && <p role="status">{notice}</p>}
        {error && <p role="alert">{error}</p>}
        {!disabled && (
          <div className="shortcuts">
            <Button type="submit" variant="primary" disabled={busy}>
              {busy ? 'Saving…' : 'Save classifications & fields'}
            </Button>
          </div>
        )}
      </form>
    </section>
  )
}
