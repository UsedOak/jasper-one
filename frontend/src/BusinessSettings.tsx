import {Tile} from './Identity'
import {useEffect, useState, type ChangeEvent} from 'react'
import {Button} from './Button'
import {useBusiness, type CalendarInfo} from './business'
import './settings.css'

type Accent = {key:string, label:string, light:string, dark:string}
type Choice = {key:string, label:string}
type Catalog = {
  accents:Accent[], weekdays:Choice[], scopes:Choice[],
  numberingTypes:{key:string,label:string,prefix:string}[],
  fieldTypes:Choice[], priorities:string[], maxImportBytes:number,
  exportFormat:string, previewMinutes:number
}
type RevisionMeta = {
  id:string, version:number, source:string, created:string, actor:string,
  reason:string, digest:string, restored_from:string|null
}
type State = {calendar:CalendarInfo, version:number, document:BusinessDocument, revision:RevisionMeta, catalog:Catalog}
type HistoryEntry = RevisionMeta & {changed:string[], keys:string[]}
type Definition = {key:string, scope:string, label:string, archived:boolean}
type Constraints = {max_length?:number, min?:number, max?:number, choices?:string[]}
type FieldDefinition = Definition & {type:string, required:boolean, constraints:Constraints}
type NumberingSetting = {prefix:string, min_width:number}
type Interval = {start:string, end:string}
type BusinessDocument = {
  schema:number,
  business:{display_name:string, legal_name:string, email:string, phone:string, website:string, address_lines:string[]},
  branding:{accent:string},
  locale:{timezone:string, currency:string, locale:string},
  hours:{week:Record<string, Interval[]>, holidays:{date:string,label:string}[]},
  defaults:{
    service:{priority:string|null, category:string|null, follow_up_days:number|null},
    pricing:{labor_rate_cents:number|null, after_hours_rate_cents:number|null, service_call_fee_cents:number|null},
    deposit_percent:number|null, quote_validity_days:number|null, terms:string
  },
  numbering:Record<string, NumberingSetting>,
  categories:Definition[], tags:Definition[], fields:FieldDefinition[],
  preview_policy:{base_domain:string, target_pattern:string}
}
type Change = {section:string, path:string, before:unknown, after:unknown}
type Preview = {
  operation:'edit'|'restore'|'import', base_version:number, token:string,
  changed:string[], changed_keys:string[], changes:Change[], warnings:string[],
  archived:string[], numbering_examples:Record<string,string>,
  restore?:{id:string, version:number}
}
type Review = {preview:Preview, importData?:unknown}
type BrandInfo = {display_name:string, accent:string, accent_colors:{light:string,dark:string}, logo:string|null}
type SectionKey = 'business'|'branding'|'hours'|'defaults'|'numbering'|'categories'|'typed'|'portable'|'history'

const SECTIONS:{key:SectionKey, label:string}[] = [
  {key:'business', label:'Business'},
  {key:'branding', label:'Branding'},
  {key:'hours', label:'Hours & calendar'},
  {key:'defaults', label:'Service & pricing defaults'},
  {key:'numbering', label:'Numbering'},
  {key:'categories', label:'Categories & tags'},
  {key:'typed', label:'Typed fields'},
  {key:'portable', label:'Portable configuration'},
  {key:'history', label:'History'},
]
const SECTION_NAMES:Record<string,string> = {
  business:'Business', branding:'Branding', locale:'Locale', hours:'Hours & calendar',
  defaults:'Service & pricing defaults', numbering:'Numbering', categories:'Categories',
  tags:'Tags', fields:'Typed fields', preview_policy:'Preview policy', schema:'Schema',
}
const SOURCE_NAMES:Record<string,string> = {
  seed:'Initial seed', edit:'Saved edit', restore:'Restored revision', import:'Portable import',
}
const TIMEZONES = [
  'America/New_York', 'America/Chicago', 'America/Denver', 'America/Los_Angeles',
  'UTC', 'Europe/London', 'Europe/Berlin', 'Asia/Tokyo', 'Australia/Sydney',
]

const time = (value:string) => new Date(value).toLocaleString(undefined, {dateStyle:'medium', timeStyle:'short'})
const clone = <T,>(value:T):T => JSON.parse(JSON.stringify(value)) as T
const optionalNumber = (value:string) => {
  if(value.trim()==='') return null
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : null
}
const optionalInt = (value:string) => {
  const parsed = optionalNumber(value)
  return parsed === null ? null : Math.trunc(parsed)
}

function displayValue(value:unknown):string {
  if(value === null || value === undefined) return 'Not set'
  if(typeof value === 'string') {
    if(value === '') return '(empty)'
    return value.length > 180 ? value.slice(0, 177) + '…' : value
  }
  if(typeof value === 'boolean') return value ? 'Yes' : 'No'
  if(Array.isArray(value)) return value.length === 0 ? '(none)' : value.map(displayValue).join(', ')
  if(typeof value === 'object') {
    const text = JSON.stringify(value)
    return text.length > 220 ? text.slice(0, 217) + '…' : text
  }
  return String(value)
}

async function send<T>(path:string, csrf:string, body:unknown, method='POST'):Promise<T> {
  const response = await fetch('/api/business/settings'+path, {
    method,
    body: method === 'GET' ? undefined : JSON.stringify(body),
    headers: method === 'GET' ? {} : {'Content-Type':'application/json', 'X-CSRFToken':csrf},
    cache:'no-store',
    signal:AbortSignal.timeout(15000),
  })
  const result = await response.json().catch(()=>null)
  if(!response.ok) throw Error(result?.detail || 'Settings request failed. Refresh and try again.')
  return result as T
}

function DefinitionSection({title, lead, kind, items, catalog, onChange}:{
  title:string, lead:string, kind:'categories'|'tags',
  items:Definition[], catalog:Catalog, onChange:(items:Definition[])=>void
}) {
  const [scope, setScope] = useState(catalog.scopes[0]?.key ?? 'customer')
  const [key, setKey] = useState('')
  const [label, setLabel] = useState('')
  const scopeLabel = (value:string) => catalog.scopes.find(s=>s.key===value)?.label ?? value
  function add() {
    if(!key.trim() || !label.trim()) return
    onChange([...items, {key:key.trim(), scope, label:label.trim(), archived:false}])
    setKey('')
    setLabel('')
  }
  function patch(index:number, change:Partial<Definition>) {
    onChange(items.map((item, i)=>i===index ? {...item, ...change} : item))
  }
  return <section className="panel settingsPanel" aria-labelledby={'settings-'+kind}>
    <div>
      <h2 id={'settings-'+kind}>{title}</h2>
      <p className="settingsLead">{lead}</p>
    </div>
    <div className="settingsAddRow">
      <label className="settingsField">Scope
        <select value={scope} onChange={e=>setScope(e.target.value)}>
          {catalog.scopes.map(item=><option key={item.key} value={item.key}>{item.label}</option>)}
        </select>
      </label>
      <label className="settingsField">Key
        <input value={key} maxLength={48} placeholder="priority_service" onChange={e=>setKey(e.target.value)}/>
        <small>Lowercase letters, digits, underscores or hyphens. The key cannot change later.</small>
      </label>
      <label className="settingsField">Label
        <input value={label} maxLength={80} placeholder="Priority service" onChange={e=>setLabel(e.target.value)}/>
      </label>
      <Button type="button" disabled={!key.trim() || !label.trim()} onClick={add}>Add {kind==='categories'?'category':'tag'}</Button>
    </div>
    {items.length === 0 ?
      <p className="settingsEmpty">No {kind} yet. Add one above when the business needs it.</p> :
      <div className="settingsRows">
        {items.map((item, index)=>
          <div className="settingsRow" key={item.scope+'/'+item.key}>
            <div className="settingsRowInfo">
              <div className="settingsInline">
                <label className="settingsField settingsRowLabel">Label
                  <input value={item.label} maxLength={80} onChange={e=>patch(index,{label:e.target.value})}/>
                </label>
                {item.archived && <span className="settingsBadge archived">Archived</span>}
              </div>
              <small>{scopeLabel(item.scope)} · key {item.key}</small>
            </div>
            <div className="settingsRowActions">
              <Button type="button" onClick={()=>patch(index,{archived:!item.archived})}>
                {item.archived ? 'Restore' : 'Archive'}
              </Button>
            </div>
          </div>
        )}
      </div>
    }
  </section>
}

function ConstraintsEditor({field, onChange}:{field:FieldDefinition, onChange:(next:FieldDefinition)=>void}) {
  const constraints = field.constraints ?? {}
  function patch(change:Constraints) {
    onChange({...field, constraints:{...constraints, ...change}})
  }
  if(field.type === 'short_text' || field.type === 'long_text') {
    return <div className="settingsInline">
      <label className="settingsField settingsSmallField">Maximum length
        <input type="number" min={1} max={2000} value={constraints.max_length ?? ''}
          onChange={e=>{
            const value = optionalInt(e.target.value)
            const next = {...constraints}
            if(value === null) delete next.max_length
            else next.max_length = value
            onChange({...field, constraints:next})
          }}/>
      </label>
    </div>
  }
  if(field.type === 'number') {
    return <div className="settingsInline">
      <label className="settingsField settingsSmallField">Minimum
        <input type="number" value={constraints.min ?? ''}
          onChange={e=>{
            const next = {...constraints}
            const value = optionalNumber(e.target.value)
            if(value === null) delete next.min
            else next.min = value
            onChange({...field, constraints:next})
          }}/>
      </label>
      <label className="settingsField settingsSmallField">Maximum
        <input type="number" value={constraints.max ?? ''}
          onChange={e=>{
            const next = {...constraints}
            const value = optionalNumber(e.target.value)
            if(value === null) delete next.max
            else next.max = value
            onChange({...field, constraints:next})
          }}/>
      </label>
    </div>
  }
  if(field.type === 'single_choice') {
    const choices = constraints.choices ?? []
    return <div className="settingsStack">
      {choices.map((choice, index)=>
        <div className="settingsInline" key={index}>
          <input aria-label={`${field.label} choice ${index+1}`} value={choice} maxLength={80}
            onChange={e=>{
              const next = choices.map((value, i)=>i===index ? e.target.value : value)
              patch({choices:next})
            }}/>
          <Button type="button" onClick={()=>patch({choices:choices.filter((_, i)=>i!==index)})}>Remove</Button>
        </div>
      )}
      <div><Button type="button" onClick={()=>patch({choices:[...choices, '']})}>Add choice</Button></div>
    </div>
  }
  return <small>No extra limits for this type.</small>
}

function FieldRow({field, catalog, onChange}:{
  field:FieldDefinition, catalog:Catalog, onChange:(next:FieldDefinition)=>void
}) {
  const scopeLabel = (value:string) => catalog.scopes.find(s=>s.key===value)?.label ?? value
  const typeLabel = (value:string) => catalog.fieldTypes.find(t=>t.key===value)?.label ?? value
  return <div className="settingsRow settingsFieldRow">
    <div className="settingsRowInfo">
      <div className="settingsInline">
        <label className="settingsField settingsRowLabel">Label
          <input value={field.label} maxLength={80} onChange={e=>onChange({...field, label:e.target.value})}/>
        </label>
        <label className="settingsCheck">
          <input type="checkbox" checked={field.required}
            onChange={e=>onChange({...field, required:e.target.checked})}/>
          Required
        </label>
        {field.archived && <span className="settingsBadge archived">Archived</span>}
      </div>
      <small>{scopeLabel(field.scope)} · key {field.key} · {typeLabel(field.type)} · type cannot change after saved values exist.</small>
      <ConstraintsEditor field={field} onChange={onChange}/>
    </div>
    <div className="settingsRowActions">
      <Button type="button" onClick={()=>onChange({...field, archived:!field.archived})}>
        {field.archived ? 'Restore' : 'Archive'}
      </Button>
    </div>
  </div>
}

function FieldsSection({items, catalog, onChange}:{
  items:FieldDefinition[], catalog:Catalog, onChange:(items:FieldDefinition[])=>void
}) {
  const [scope, setScope] = useState(catalog.scopes[0]?.key ?? 'customer')
  const [key, setKey] = useState('')
  const [label, setLabel] = useState('')
  const [type, setType] = useState(catalog.fieldTypes[0]?.key ?? 'short_text')
  const [required, setRequired] = useState(false)
  const [maxLength, setMaxLength] = useState('')
  const [minValue, setMinValue] = useState('')
  const [maxValue, setMaxValue] = useState('')
  const [choices, setChoices] = useState<string[]>([])
  function add() {
    if(!key.trim() || !label.trim()) return
    const constraints:Constraints = {}
    if(type === 'short_text' || type === 'long_text') {
      const value = optionalInt(maxLength)
      if(value !== null) constraints.max_length = value
    }
    if(type === 'number') {
      const minimum = optionalNumber(minValue)
      const maximum = optionalNumber(maxValue)
      if(minimum !== null) constraints.min = minimum
      if(maximum !== null) constraints.max = maximum
    }
    if(type === 'single_choice') constraints.choices = choices.map(c=>c.trim())
    onChange([...items, {
      key:key.trim(), scope, label:label.trim(), type, required, archived:false, constraints,
    }])
    setKey(''); setLabel(''); setRequired(false); setMaxLength(''); setMinValue(''); setMaxValue(''); setChoices([])
  }
  return <section className="panel settingsPanel" aria-labelledby="settings-fields">
    <div>
      <h2 id="settings-fields">Typed fields</h2>
      <p className="settingsLead">Add optional business fields for one record type. Existing saved values keep their label and definition version. A field key and type cannot change once values are stored.</p>
    </div>
    <div className="settingsAddRow settingsFieldAdd">
      <label className="settingsField">Scope
        <select value={scope} onChange={e=>setScope(e.target.value)}>
          {catalog.scopes.map(item=><option key={item.key} value={item.key}>{item.label}</option>)}
        </select>
      </label>
      <label className="settingsField">Key
        <input value={key} maxLength={48} placeholder="site_notes" onChange={e=>setKey(e.target.value)}/>
        <small>Lowercase letters, digits, underscores or hyphens.</small>
      </label>
      <label className="settingsField">Label
        <input value={label} maxLength={80} placeholder="Site notes" onChange={e=>setLabel(e.target.value)}/>
      </label>
      <label className="settingsField">Type
        <select value={type} onChange={e=>setType(e.target.value)}>
          {catalog.fieldTypes.map(item=><option key={item.key} value={item.key}>{item.label}</option>)}
        </select>
      </label>
      <label className="settingsCheck">
        <input type="checkbox" checked={required} onChange={e=>setRequired(e.target.checked)}/>
        Required for new records
      </label>
      {(type === 'short_text' || type === 'long_text') && <label className="settingsField">Maximum length (optional)
        <input type="number" min={1} max={2000} value={maxLength} onChange={e=>setMaxLength(e.target.value)}/>
      </label>}
      {type === 'number' && <>
        <label className="settingsField">Minimum (optional)
          <input type="number" value={minValue} onChange={e=>setMinValue(e.target.value)}/>
        </label>
        <label className="settingsField">Maximum (optional)
          <input type="number" value={maxValue} onChange={e=>setMaxValue(e.target.value)}/>
        </label>
      </>}
      {type === 'single_choice' && <div className="settingsStack settingsWide">
        <span className="settingsSubLabel">Choices (1–50, unique)</span>
        {choices.map((choice, index)=>
          <div className="settingsInline" key={index}>
            <input aria-label={`New choice ${index+1}`} value={choice} maxLength={80} placeholder="Choice label"
              onChange={e=>setChoices(choices.map((value, i)=>i===index ? e.target.value : value))}/>
            <Button type="button" onClick={()=>setChoices(choices.filter((_, i)=>i!==index))}>Remove</Button>
          </div>
        )}
        <div><Button type="button" onClick={()=>setChoices([...choices, ''])}>Add choice</Button></div>
      </div>}
      <div className="settingsWide"><Button type="button" disabled={!key.trim() || !label.trim()} onClick={add}>Add field</Button></div>
    </div>
    {items.length === 0 ?
      <p className="settingsEmpty">No typed fields yet.</p> :
      <div className="settingsRows">
        {items.map((field, index)=>
          <FieldRow key={field.scope+'/'+field.key} field={field} catalog={catalog}
            onChange={next=>onChange(items.map((item, i)=>i===index ? next : item))}/>
        )}
      </div>
    }
  </section>
}

function HistorySection({history, error, busy, headVersion, onRestore}:{
  history:HistoryEntry[], error:string, busy:boolean, headVersion:number,
  onRestore:(entry:HistoryEntry)=>void
}) {
  return <section className="panel settingsPanel" aria-labelledby="settings-history">
    <div>
      <h2 id="settings-history">Settings history</h2>
      <p className="settingsLead">Every save, restore and import adds a new immutable revision. Restoring copies an earlier revision into a new revision. Past rows are never edited or removed.</p>
    </div>
    {error && <p role="alert">{error}</p>}
    {history.length === 0 ? <p className="settingsEmpty">Loading history…</p> :
      <div className="settingsRows">
        {history.map(entry=>
          <div className="settingsRow" key={entry.id}>
            <div className="settingsRowInfo">
              <div className="settingsInline">
                <strong>Version {entry.version}</strong>
                <span className="settingsBadge">{SOURCE_NAMES[entry.source] ?? entry.source}</span>
                {entry.version === headVersion && <span className="settingsBadge current">Current</span>}
              </div>
              <small>{time(entry.created)} · {entry.actor} · {entry.reason}</small>
              {entry.changed.length > 0 && <small>Changed: {entry.changed.map(section=>SECTION_NAMES[section] ?? section).join(', ')}</small>}
              {entry.restored_from && <small>Restored from revision {entry.restored_from.slice(0,8)}</small>}
              <small className="settingsDigest">Digest {entry.digest.slice(0,16)}…</small>
            </div>
            <div className="settingsRowActions">
              {entry.version !== headVersion && <Button type="button" disabled={busy} onClick={()=>onRestore(entry)}>Preview restore</Button>}
            </div>
          </div>
        )}
      </div>
    }
  </section>
}

export function BusinessSettings({csrf}:{csrf:string}) {
  const {refreshBusiness} = useBusiness()
  const [state, setState] = useState<State|null>(null)
  const [doc, setDoc] = useState<BusinessDocument|null>(null)
  const [history, setHistory] = useState<HistoryEntry[]>([])
  const [historyError, setHistoryError] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [section, setSection] = useState<SectionKey>('business')
  const [review, setReview] = useState<Review|null>(null)
  const [reason, setReason] = useState('')
  const [confirm, setConfirm] = useState(false)
  const [busy, setBusy] = useState(false)
  const [importData, setImportData] = useState<unknown>(null)
  const [importName, setImportName] = useState('')
  const [brand, setBrand] = useState<BrandInfo|null>(null)
  const [logoFile, setLogoFile] = useState<File|null>(null)
  const [logoReason, setLogoReason] = useState('')
  const [logoError, setLogoError] = useState('')
  const [logoNotice, setLogoNotice] = useState('')
  const [logoBusy, setLogoBusy] = useState(false)
  const [logoKey, setLogoKey] = useState(0)

  async function loadHistory() {
    setHistoryError('')
    try {
      const rows = await send<HistoryEntry[]>('/history', csrf, null, 'GET')
      setHistory(rows)
    } catch(ex) {
      setHistoryError((ex as Error).message)
    }
  }

  async function load() {
    setLoading(true); setError(''); setNotice(''); setReview(null); setConfirm(false); setReason('')
    try {
      const data = await send<State>('', csrf, null, 'GET')
      setState(data)
      setDoc(clone(data.document))
      void loadHistory()
      try {
        const response = await fetch('/api/brand', {cache:'no-store', signal:AbortSignal.timeout(12000)})
        if(response.ok) setBrand(await response.json() as BrandInfo)
      } catch { setBrand(null) }
    } catch(ex) {
      setError((ex as Error).message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { void load() }, []) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if(review) document.getElementById('settings-review')?.scrollIntoView({block:'nearest'})
  }, [review])

  function update(mutator:(draft:BusinessDocument)=>void) {
    setDoc(previous => {
      if(!previous) return previous
      const next = clone(previous)
      mutator(next)
      return next
    })
    setReview(null); setConfirm(false); setReason(''); setNotice(''); setError('')
  }

  async function previewEdit() {
    if(!state || !doc) return
    setBusy(true); setError(''); setNotice('')
    try {
      const preview = await send<Preview>('', csrf, {
        action:'preview', document:doc, base_version:state.version,
      })
      setReview({preview}); setReason(''); setConfirm(false)
    } catch(ex) {
      setError((ex as Error).message)
    } finally { setBusy(false) }
  }

  async function previewRestore(entry:HistoryEntry) {
    if(!state) return
    setBusy(true); setError(''); setNotice('')
    try {
      const preview = await send<Preview>('', csrf, {
        action:'restore_preview', restore:entry.id, base_version:state.version,
      })
      setReview({preview}); setReason(''); setConfirm(false)
    } catch(ex) {
      setError((ex as Error).message)
    } finally { setBusy(false) }
  }

  async function chooseImport(event:ChangeEvent<HTMLInputElement>) {
    const input = event.currentTarget
    const file = input.files?.[0]
    input.value = ''
    if(!file) return
    setError(''); setNotice(''); setReview(null); setImportData(null); setImportName('')
    const limit = state?.catalog.maxImportBytes ?? 256*1024
    if(file.size > limit) {
      setError(`Choose a settings file up to ${Math.floor(limit/1024)} KiB.`)
      return
    }
    try {
      const parsed = JSON.parse(await file.text()) as unknown
      setImportData(parsed)
      setImportName(file.name)
    } catch {
      setError('Choose a valid JSON settings file.')
    }
  }

  async function previewImport() {
    if(!state || importData === null) {
      setError('Choose a settings file first.')
      return
    }
    setBusy(true); setError(''); setNotice('')
    try {
      const preview = await send<Preview>('', csrf, {
        action:'import_preview', data:importData, base_version:state.version,
      })
      setReview({preview, importData}); setReason(''); setConfirm(false)
    } catch(ex) {
      setError((ex as Error).message)
    } finally { setBusy(false) }
  }

  async function uploadLogo(remove=false) {
    if(remove && (!brand?.logo || !window.confirm("Remove the active business logo? Previous versions will be retained."))) return
    if(!remove && !logoFile) { setLogoError('Choose a logo image.'); return }

    setLogoBusy(true); setLogoError(''); setLogoNotice('')
    const body = new FormData()
    if(remove){
      body.set('action','remove')
      body.set('confirmed','true')
      body.set('expected',brand!.logo!)
    } else body.set('logo',logoFile!)
    body.set('reason', logoReason.trim())
    try {
      const response = await fetch('/api/business/settings/logo', {
        method:'POST', body, headers:{'X-CSRFToken':csrf}, cache:'no-store',
        signal:AbortSignal.timeout(20000),
      })
      const result = await response.json().catch(()=>null)
      if(!response.ok) throw Error(result?.detail || 'Logo upload failed. Try again.')
      if(result?.brand) setBrand(result.brand as BrandInfo)
      await refreshBusiness()
      setLogoFile(null)
      setLogoReason('')
      setLogoKey(key=>key+1)
      setLogoNotice(remove ? 'Logo removed. Previous versions retained.' : 'Logo updated.')
    } catch(ex) {
      setLogoError((ex as Error).message)
    } finally { setLogoBusy(false) }
  }

  async function applyReview() {
    if(!state || !review || !doc) return

    if(!confirm) {
      setError('Confirm the preview before saving.')
      return
    }
    setBusy(true); setError(''); setNotice('')
    const preview = review.preview
    const common = {
      base_version:preview.base_version, token:preview.token,
      confirmed:confirm, reason:reason.trim(),
    }
    try {
      let body:Record<string,unknown>
      if(preview.operation === 'edit') body = {action:'save', document:doc, ...common}
      else if(preview.operation === 'restore') body = {action:'restore', restore:preview.restore?.id, ...common}
      else body = {action:'import_apply', data:review.importData, ...common}
      const updated = await send<State>('', csrf, body)
      void refreshBusiness(updated.calendar)
      setState(updated)
      setDoc(clone(updated.document))
      setReview(null); setConfirm(false); setReason('')
      setImportData(null); setImportName('')
      setNotice(
        preview.operation === 'edit' ? `Settings saved as version ${updated.version}.` :
        preview.operation === 'restore' ? `Revision restored as version ${updated.version}.` :
        `Settings imported as version ${updated.version}.`
      )
      void loadHistory()
    } catch(ex) {
      setError((ex as Error).message)
    } finally { setBusy(false) }
  }

  if(loading && !state) return <section className="settingsPage" aria-busy="true">
    <p className="eyebrow">Business settings</p><h1>Business settings</h1>
    <p role="status">Loading business settings…</p>
  </section>
  if(!state || !doc) return <section className="settingsPage">
    <p className="eyebrow">Business settings</p><h1>Business settings</h1>
    <p role="alert">{error || 'Business settings unavailable.'}</p>
    <div><Button type="button" onClick={()=>void load()}>Retry</Button></div>
  </section>

  const catalog = state.catalog
  const headVersion = state.version
  const scopeLabel = (value:string) => catalog.scopes.find(s=>s.key===value)?.label ?? value
  const serviceCategories = doc.categories.filter(c=>c.scope==='service_ticket' && !c.archived)
  const sectionTitle = review ?
    review.preview.operation === 'edit' ? 'Review settings changes' :
    review.preview.operation === 'restore' ? `Review restore of version ${review.preview.restore?.version}` :
    'Review portable import' : ''

  return <section className="settingsPage">
    <div className="settingsHead">
      <div>
        <p className="eyebrow">Business</p>
        <h1>Business settings</h1>
        <p>These settings apply to the whole business for both roles. Personal preferences stay under Your profile. The platform name Jasper One does not change here.</p>
      </div>
      <div className="settingsVersion">
        <span><strong>Version {state.revision.version}</strong></span>
        <span>{time(state.revision.created)} · {state.revision.actor}</span>
        <span>{SOURCE_NAMES[state.revision.source] ?? state.revision.source}</span>
      </div>
    </div>

    <nav className="settingsTabs" aria-label="Settings sections">
      {SECTIONS.map((item,i)=>
        <button key={item.key} type="button" aria-current={section===item.key ? 'page' : undefined}
          onClick={()=>setSection(item.key)}><Tile size={27} of={'/'+['admin','projects','opportunities','workflows','files','service','equipment','customers','notifications','websites'][i%10]}/>{item.label}</button>
      )}
    </nav>

    {error && <p role="alert">{error} <Button type="button" onClick={()=>void load()}>Reload settings</Button></p>}
    {notice && <p className="settingsNotice" role="status">{notice}</p>}

    {review && <section className="panel settingsReview" id="settings-review" aria-labelledby="settings-review-title">
      <h2 id="settings-review-title">{sectionTitle}</h2>
      <p className="settingsLead">
        The preview expires in {catalog.previewMinutes} minutes. Applying it creates a new revision. Existing records, references, accepted terms and workflows do not change.
      </p>
      <div>
        <h3 className="settingsSubLabel">Changed sections</h3>
        <p>{review.preview.changed.length === 0 ? 'No visible value changes.' : review.preview.changed.map(name=>SECTION_NAMES[name] ?? name).join(', ')}</p>
      </div>
      {review.preview.changes.length > 0 && <div>
        <h3 className="settingsSubLabel">Changes</h3>
        <ul className="settingsDiffList">
          {review.preview.changes.map((change, index)=>
            <li key={change.section+change.path+index}>
              <span className="settingsDiffPath">{SECTION_NAMES[change.section] ?? change.section} · {change.path.replaceAll('_',' ')}</span>
              <span><span className="settingsBefore">{displayValue(change.before)}</span> <span aria-hidden="true">→</span> <span className="settingsAfter">{displayValue(change.after)}</span></span>
            </li>
          )}
        </ul>
      </div>}
      {Object.keys(review.preview.numbering_examples).length > 0 && <div>
        <h3 className="settingsSubLabel">Numbering examples (not reservations)</h3>
        <div className="settingsChips">
          {catalog.numberingTypes.map(kind=>
            <span className="settingsChip" key={kind.key}>{kind.label}: <strong>{review.preview.numbering_examples[kind.key]}</strong></span>
          )}
        </div>
      </div>}
      {review.preview.warnings.length > 0 && <div>
        <h3 className="settingsSubLabel">Review notes</h3>
        <ul className="settingsNotes">
          {review.preview.warnings.map(note=><li key={note}>{note}</li>)}
        </ul>
      </div>}
      {review.preview.archived.length > 0 && <div>
        <h3 className="settingsSubLabel">Archive impact</h3>
        <ul className="settingsNotes">
          {review.preview.archived.map(note=><li key={note}>{note}</li>)}
        </ul>
      </div>}
      <label className="settingsField">Reason for this change
        <input value={reason} maxLength={500} placeholder="Explain what changes and why"
          onChange={e=>setReason(e.target.value)}/>
        <small>Optional, up to 500 characters. The reason is recorded with the revision and does not change permissions or provider evidence.</small>
      </label>
      <label className="settingsCheck">
        <input type="checkbox" checked={confirm} onChange={e=>setConfirm(e.target.checked)}/>
        I reviewed these changes and confirm this revision
      </label>
      <div className="settingsActions">
        <Button type="button" variant="primary" disabled={busy || !confirm} onClick={()=>void applyReview()}>
          {busy ? 'Saving…' : review.preview.operation === 'edit' ? 'Save settings' :
            review.preview.operation === 'restore' ? 'Restore revision' : 'Apply import'}
        </Button>
        <Button type="button" disabled={busy} onClick={()=>{setReview(null);setConfirm(false);setReason('')}}>Cancel</Button>
      </div>
    </section>}

    {section === 'business' && <section className="panel settingsPanel" aria-labelledby="settings-business">
      <div>
        <h2 id="settings-business">Business details</h2>
        <p className="settingsLead">Plain text only. Leave optional details empty until the owner supplies real values. Never enter passwords, provider keys or customer records here.</p>
      </div>
      <div className="settingsGrid">
        <label className="settingsField">Display name
          <input value={doc.business.display_name} maxLength={120} required
            onChange={e=>update(d=>{d.business.display_name=e.target.value})}/>
          <small>Used for business-facing labels. Jasper One stays the platform name.</small>
        </label>
        <label className="settingsField">Legal name (optional)
          <input value={doc.business.legal_name} maxLength={160}
            onChange={e=>update(d=>{d.business.legal_name=e.target.value})}/>
        </label>
        <label className="settingsField">Business email (optional)
          <input type="email" value={doc.business.email} maxLength={254}
            onChange={e=>update(d=>{d.business.email=e.target.value})}/>
        </label>
        <label className="settingsField">Business phone (optional)
          <input value={doc.business.phone} maxLength={40}
            onChange={e=>update(d=>{d.business.phone=e.target.value})}/>
        </label>
        <label className="settingsField">Website (optional)
          <input value={doc.business.website} maxLength={253} placeholder="https://example.test"
            onChange={e=>update(d=>{d.business.website=e.target.value})}/>
          <small>HTTP or HTTPS only. Adding or changing this value never contacts the site.</small>
        </label>
        <label className="settingsField settingsWide">Address lines (optional)
          <textarea rows={3} maxLength={480} value={doc.business.address_lines.join('\n')}
            placeholder={'1 Example Way\nSuite 2'}
            onChange={e=>update(d=>{d.business.address_lines=e.target.value.split('\n').slice(0,4)})}/>
          <small>One line per row, up to four lines. Leave no blank lines.</small>
        </label>
      </div>
    </section>}

    {section === 'branding' && <section className="panel settingsPanel" aria-labelledby="settings-branding">
      <div>
        <h2 id="settings-branding">Branding</h2>
        <p className="settingsLead">Choose one accent preset. Each preset has checked contrast on light and dark surfaces. No custom CSS, HTML or SVG is accepted.</p>
      </div>
      <div className="settingsAccentChoices" role="radiogroup" aria-label="Accent color">
        {catalog.accents.map(accent=>
          <label key={accent.key} className={'settingsAccentChoice'+(doc.branding.accent===accent.key ? ' selected' : '')}>
            <input type="radio" name="accent" checked={doc.branding.accent===accent.key}
              onChange={()=>update(d=>{d.branding.accent=accent.key})}/>
            <span className="settingsSwatch" style={{background:`linear-gradient(135deg, ${accent.light} 50%, ${accent.dark} 50%)`}} aria-hidden="true"/>
            <span><strong>{accent.label}</strong><small>Light and dark preset</small></span>
          </label>
        )}
      </div>
      <div className="settingsStack">
        <h3 className="settingsSubLabel">Business logo</h3>
        <p className="settingsEmpty">Used on sign-in and navigation. Previous versions are retained.</p>
        <div className="settingsBrandPreview">
          {brand?.logo ? <img className="settingsBrandLogo" src={brand.logo} alt="Current business logo"/> :
            <span className="settingsBrandFallback">No logo uploaded yet.</span>}
        </div>
        <div className="settingsBrandPreview">
          <img width={64} height={64} alt="Home Screen icon preview" src={'/brand/icon/180.png?v='+(brand?.logo?.split('?v=')[1]||'default')}/>
          <span>Home Screen preview · Wide logos may be hard to read at this size.</span>
        </div>
        <details><summary>Refresh an iPhone icon</summary>
          <p>Reopen Jasper One first. If the old icon stays, save your work and verify sign-in. In Safari open the same trusted HTTPS address and check Share → Add to Home Screen. Confirm the new preview before removing the old app. Removal can clear local data, login and notification permission.</p>
          <p>Enable Open as Web App, tap Add and launch from the icon. Sign in and check Notification settings on this device.</p>
        </details>
        <label className="settingsField">Logo image (PNG, JPEG or WebP, up to 2 MiB)
          <input key={logoKey} type="file" accept="image/png,image/jpeg,image/webp"
            onChange={event=>setLogoFile(event.target.files?.[0] ?? null)}/>
          <small>Metadata is removed and the image is re-encoded. SVG, animated images and malformed files are rejected. The previous logo stays until a new one saves.</small>
        </label>
        <label className="settingsField">Reason for logo change
          <input value={logoReason} maxLength={500} placeholder="Explain why the logo changes"
            onChange={event=>setLogoReason(event.target.value)}/>
          <small>Optional, up to 500 characters. Kept with the logo version, not in the settings document.</small>
        </label>
        {logoError && <p role="alert">{logoError}</p>}
        {logoNotice && <p className="settingsNotice" role="status">{logoNotice}</p>}
        <div className="settingsActions">
          <Button type="button" variant="primary" disabled={logoBusy || !logoFile} onClick={()=>void uploadLogo()}>
            {logoBusy ? 'Saving…' : 'Upload logo'}
          </Button>
          {brand?.logo && <Button type="button" disabled={logoBusy} onClick={()=>void uploadLogo(true)}>Remove logo</Button>}
        </div>
      </div>
    </section>}

    {section === 'hours' && <section className="panel settingsPanel" aria-labelledby="settings-hours">
      <div>
        <h2 id="settings-hours">Hours &amp; calendar</h2>
        <p className="settingsLead">Business hours and holidays apply to new workflow revisions that pin this calendar. Legacy workflow revisions keep their current behavior. Use HH:MM. 24:00 is allowed only as an end time. Overnight hours are not supported.</p>
      </div>
      <div className="settingsGrid">
        <label className="settingsField">Timezone (IANA name)
          <input list="settings-timezones" value={doc.locale.timezone} maxLength={64}
            onChange={e=>update(d=>{d.locale.timezone=e.target.value})}/>
          <datalist id="settings-timezones">
            {TIMEZONES.map(zone=><option key={zone} value={zone}/>)}
          </datalist>
          <small>Examples: America/New_York, Europe/Berlin, UTC. Currency USD and locale en-US are fixed.</small>
        </label>
      </div>
      <div>
        <h3 className="settingsSubLabel">Weekly hours</h3>
        <div className="settingsRows">
          {catalog.weekdays.map(day=>{
            const intervals = doc.hours.week[day.key] ?? []
            return <div className="settingsHoursDay" key={day.key}>
              <strong>{day.label}</strong>
              <div className="settingsStack">
                {intervals.length === 0 && <span className="settingsMuted">Closed</span>}
                {intervals.map((interval, index)=>
                  <div className="settingsInline" key={index}>
                    <input aria-label={`${day.label} start ${index+1}`} value={interval.start} maxLength={5}
                      placeholder="09:00"
                      onChange={e=>update(d=>{d.hours.week[day.key][index].start=e.target.value})}/>
                    <span>to</span>
                    <input aria-label={`${day.label} end ${index+1}`} value={interval.end} maxLength={5}
                      placeholder="17:00"
                      onChange={e=>update(d=>{d.hours.week[day.key][index].end=e.target.value})}/>
                    <Button type="button" onClick={()=>update(d=>{d.hours.week[day.key].splice(index,1)})}>Remove</Button>
                  </div>
                )}
                {intervals.length < 2 && <div>
                  <Button type="button" onClick={()=>update(d=>{
                    const next = d.hours.week[day.key] ?? []
                    next.push(intervals.length === 0 ? {start:'09:00',end:'17:00'} : {start:'18:00',end:'20:00'})
                    d.hours.week[day.key] = next
                  })}>{intervals.length === 0 ? 'Add hours' : 'Add second interval'}</Button>
                </div>}
              </div>
            </div>
          })}
        </div>
      </div>
      <div>
        <h3 className="settingsSubLabel">Holidays ({doc.hours.holidays.length} of 120)</h3>
        {doc.hours.holidays.length === 0 && <p className="settingsEmpty">No holidays yet. Add a date when the business closes.</p>}
        <div className="settingsStack">
          {doc.hours.holidays.map((holiday, index)=>
            <div className="settingsInline" key={index}>
              <input type="date" aria-label={`Holiday date ${index+1}`} value={holiday.date}
                onChange={e=>update(d=>{d.hours.holidays[index].date=e.target.value})}/>
              <input aria-label={`Holiday label ${index+1}`} value={holiday.label} maxLength={80}
                placeholder="Optional label"
                onChange={e=>update(d=>{d.hours.holidays[index].label=e.target.value})}/>
              <Button type="button" onClick={()=>update(d=>{d.hours.holidays.splice(index,1)})}>Remove</Button>
            </div>
          )}
        </div>
        {doc.hours.holidays.length < 120 && <div>
          <Button type="button" onClick={()=>update(d=>{d.hours.holidays.push({date:'',label:''})})}>Add holiday</Button>
        </div>}
      </div>
    </section>}

    {section === 'defaults' && <section className="panel settingsPanel" aria-labelledby="settings-defaults">
      <div>
        <h2 id="settings-defaults">Service &amp; pricing defaults</h2>
        <p className="settingsLead">These values are optional suggestions for new drafts only. They never set status, billing disposition, approvals or provider proof. Never invent legal terms or rates.</p>
      </div>
      <div className="settingsGrid">
        <label className="settingsField">Default service priority (optional)
          <select value={doc.defaults.service.priority ?? ''}
            onChange={e=>update(d=>{d.defaults.service.priority=e.target.value || null})}>
            <option value="">Not set</option>
            {catalog.priorities.map(value=><option key={value} value={value}>{value}</option>)}
          </select>
        </label>
        <label className="settingsField">Default service category (optional)
          <select value={doc.defaults.service.category ?? ''}
            onChange={e=>update(d=>{d.defaults.service.category=e.target.value || null})}>
            <option value="">Not set</option>
            {serviceCategories.map(item=><option key={item.key} value={item.key}>{item.label}</option>)}
          </select>
          <small>Only active categories with scope Service tickets appear here. Define categories under Categories &amp; tags.</small>
        </label>
        <label className="settingsField">Follow-up days (optional)
          <input type="number" min={0} max={365} value={doc.defaults.service.follow_up_days ?? ''}
            onChange={e=>update(d=>{d.defaults.service.follow_up_days=optionalInt(e.target.value)})}/>
          <small>0–365 days for new draft follow-up suggestions.</small>
        </label>
        <label className="settingsField">Labor rate in USD (optional)
          <input type="number" min={0} step={0.01} value={doc.defaults.pricing.labor_rate_cents === null ? '' : doc.defaults.pricing.labor_rate_cents / 100}
            onChange={e=>update(d=>{
              const value = optionalNumber(e.target.value)
              d.defaults.pricing.labor_rate_cents = value === null ? null : Math.round(value*100)
            })}/>
          <small>Whole cents are stored. Provider documents remain financial authority.</small>
        </label>
        <label className="settingsField">After-hours rate in USD (optional)
          <input type="number" min={0} step={0.01} value={doc.defaults.pricing.after_hours_rate_cents === null ? '' : doc.defaults.pricing.after_hours_rate_cents / 100}
            onChange={e=>update(d=>{
              const value = optionalNumber(e.target.value)
              d.defaults.pricing.after_hours_rate_cents = value === null ? null : Math.round(value*100)
            })}/>
        </label>
        <label className="settingsField">Service call fee in USD (optional)
          <input type="number" min={0} step={0.01} value={doc.defaults.pricing.service_call_fee_cents === null ? '' : doc.defaults.pricing.service_call_fee_cents / 100}
            onChange={e=>update(d=>{
              const value = optionalNumber(e.target.value)
              d.defaults.pricing.service_call_fee_cents = value === null ? null : Math.round(value*100)
            })}/>
        </label>
        <label className="settingsField">Default deposit percentage (optional)
          <input type="number" min={1} max={100} value={doc.defaults.deposit_percent ?? ''}
            onChange={e=>update(d=>{d.defaults.deposit_percent=optionalInt(e.target.value)})}/>
          <small>Whole numbers 1–100. Prefills only new kickoff templates; saved templates keep their own percentage.</small>
        </label>
        <label className="settingsField">Default quote validity days (optional)
          <input type="number" min={1} max={365} value={doc.defaults.quote_validity_days ?? ''}
            onChange={e=>update(d=>{d.defaults.quote_validity_days=optionalInt(e.target.value)})}/>
          <small>Local draft suggestion only. The provider owns a quote&apos;s actual expiry.</small>
        </label>
        <label className="settingsField settingsWide">Business terms (optional)
          <textarea rows={6} maxLength={10000} value={doc.defaults.terms}
            placeholder="Leave empty until the owner provides plain terms text."
            onChange={e=>update(d=>{d.defaults.terms=e.target.value})}/>
          <small>Plain text entered by the owner, up to 10,000 characters. Accepted terms and signed provider documents are never edited.</small>
        </label>
      </div>
    </section>}

    {section === 'numbering' && <section className="panel settingsPanel" aria-labelledby="settings-numbering">
      <div>
        <h2 id="settings-numbering">Numbering</h2>
        <p className="settingsLead">Prefixes and widths change display references for future records only. Existing references and database serials never change, and preview examples never reserve a number.</p>
      </div>
      <div className="settingsRows">
        {catalog.numberingTypes.map(kind=>{
          const setting = doc.numbering[kind.key] ?? {prefix:kind.prefix, min_width:6}
          const example = setting.prefix + '-' + '1'.padStart(Math.max(1, setting.min_width || 1), '0')
          return <div className="settingsRow" key={kind.key}>
            <div className="settingsRowInfo">
              <strong>{kind.label}</strong>
              <div className="settingsGrid">
                <label className="settingsField">Prefix
                  <input value={setting.prefix} maxLength={8}
                    onChange={e=>update(d=>{d.numbering[kind.key].prefix=e.target.value.toUpperCase()})}/>
                  <small>2–8 uppercase letters or digits, including at least one letter. JO7 and SYS are reserved.</small>
                </label>
                <label className="settingsField">Minimum width
                  <input type="number" min={6} max={18} value={setting.min_width}
                    onChange={e=>update(d=>{d.numbering[kind.key].min_width=optionalInt(e.target.value) ?? 6})}/>
                  <small>Width 6–18.</small>
                </label>
              </div>
              <small>Example only: <strong>{example}</strong></small>
            </div>
          </div>
        })}
      </div>
    </section>}

    {section === 'categories' && <>
      <DefinitionSection title="Categories" kind="categories" items={doc.categories} catalog={catalog}
        lead="Managed categories are additive and belong to one record type. They do not replace fixed statuses or existing free-text tags. Archive a category to remove it from new pickers; stored record values stay readable."
        onChange={items=>update(d=>{d.categories=items})}/>
      <DefinitionSection title="Tags" kind="tags" items={doc.tags} catalog={catalog}
        lead="Managed tags are additive and belong to one record type. Existing free-text customer tags stay unchanged. Archive a tag to remove it from new pickers; stored assignments stay readable."
        onChange={items=>update(d=>{d.tags=items})}/>
    </>}

    {section === 'typed' && <FieldsSection items={doc.fields} catalog={catalog}
      onChange={items=>update(d=>{d.fields=items})}/>}

    {section === 'portable' && <section className="panel settingsPanel" aria-labelledby="settings-portable">
      <div>
        <h2 id="settings-portable">Portable configuration</h2>
        <p className="settingsLead">Export or import one allowlisted JSON file with identity text, accent, locale, hours, defaults, numbering and definitions. Records, users, credentials, provider connections, logo bytes, workflow recipes and local preview policy are excluded.</p>
      </div>
      <div className="settingsStack">
        <h3 className="settingsSubLabel">Export</h3>
        <p>The export downloads the current portable sections. It contains no records, identifiers, secrets or revision history.</p>
        <div><a className="settingsExport" href="/api/business/settings/export" download="jasper-one-business-settings.json">Download settings file</a></div>
      </div>
      <hr className="settingsDivider"/>
      <div className="settingsStack">
        <h3 className="settingsSubLabel">Import</h3>
        <p>Choose a JSON settings file up to {Math.floor(catalog.maxImportBytes/1024)} KiB. Preview always runs first. Imports replace portable sections only; definitions missing from the file are archived, not deleted. Local preview policy stays unchanged.</p>
        <label className="settingsField">Settings file
          <input type="file" accept="application/json,.json" onChange={e=>void chooseImport(e)}/>
        </label>
        {importName && <p className="settingsEmpty">Selected file: <strong>{importName}</strong></p>}
        <div className="settingsActions">
          <Button type="button" disabled={busy || importData === null || !importName} onClick={()=>void previewImport()}>
            Review import
          </Button>
        </div>
      </div>
    </section>}

    {section === 'history' && <HistorySection history={history} error={historyError} busy={busy}
      headVersion={headVersion} onRestore={entry=>void previewRestore(entry)}/>}

    {section !== 'history' && <div className="settingsActions settingsFooter">
      <Button type="button" variant="primary" disabled={busy} onClick={()=>void previewEdit()}>
        {busy ? 'Checking…' : 'Review changes'}
      </Button>
      <Button type="button" disabled={busy} onClick={()=>void load()}>Discard edits</Button>
    </div>}
  </section>
}
