import {Tile} from './Identity'
import {Gallery} from './Gallery'
import {AuditReason} from './AuditReason'
import { RecordHeader, RecordTabs } from './Overview'
import { RecordExtras } from './RecordExtras'
import { useLocation } from 'react-router-dom'
import { useEffect, useState, useMemo, type FormEvent } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  Server,
  Plus,
  ScanLine,
  LayoutGrid,
  List,
  MapPin,
  ShieldCheck,
  LockKeyhole,
  ArrowLeft,
} from 'lucide-react'
import { Suggest } from './Suggest'
import { Inventory, Parts, types, type Part } from './Inventory'
import { Button } from './Button'
import { Select, RelationshipPicker, customerLabel, customerSearch, type CustomerOption } from './Selection'
import { post, blocked, useTask, when, type Asset, type Options, type History } from './equipmentApi'
import { Codes } from './Codes'
import { Vault } from './Vault'
import './equipment.css'

type Props = { csrf: string; customer?: CustomerOption }
const fields = {
  name: 'Equipment name',
  manufacturer: 'Manufacturer',
  model: 'Model',
  serial: 'Serial number',
  mac: 'MAC address',
  firmware: 'Firmware',
  purchased: 'Purchase date',
  installed: 'Installation date',
}
const kinds = ['Manufacturer', 'Workmanship']
function Coverage({ a }: { a: Asset }) {
  return (
    <div className="eqCoverage">
      {kinds.map((k) => {
        const w = a.coverage.find((x) => x.kind === k)
        return (
          <span key={k} data-state={w?.status}>
            <ShieldCheck />
            {k} · {w?.status || 'Unknown'}
            {w &&
              ['Active', 'Expiring'].includes(w.status) &&
              ' · ' + (w.days === 0 ? 'ends today' : w.days + 'd left')}
          </span>
        )
      })}
    </div>
  )
}
function Art({ a }: { a: Asset }) {
  return (
    <div className="eqArt">
      {a.photo ? <img src={a.photo} alt={a.name} /> : <Server />}
      <b>{a.retired ? 'Retired' : a.site ? 'Installed location recorded' : 'Assigned'}</b>
    </div>
  )
}
export function Timeline({ items }: { items: History[] }) {
  return (
    <ol className="eqTimeline">
      {items.map((e, i) => (
        <li key={i}>
          <small>
            {when(e.at)} · {e.actor}
          </small>
          <strong>{e.action}</strong>
          <p>{[e.customer, e.location, e.equipment].filter(Boolean).join(' · ')}</p>
          {typeof e.changes.previous === 'string' && <small>Previously · {String(e.changes.previous)}</small>}
          {Array.isArray(e.changes.placement) && (
            <p>
              Placement · {e.changes.placement[0] || 'Unrecorded'} → {e.changes.placement[1] || 'Unrecorded'}
            </p>
          )}
          {Array.isArray(e.changes.category) && (
            <small>Type · {e.changes.category.filter(Boolean).join(' → ')}</small>
          )}
          {Array.isArray(e.changes.inventory) && (
            <details>
              <summary>Hardware revision</summary>
              {e.changes.inventory.map((parts: Part[] | null, j: number) => (
                <div key={j}>
                  <b>{j ? 'After' : 'Before'}</b>
                  {parts?.length ? <Parts parts={parts} /> : <p>No inventory</p>}
                </div>
              ))}
            </details>
          )}
          {e.reason && <p>{e.reason}</p>}
          {Array.isArray(e.changes.fields) && <small>{e.changes.fields.join(', ')}</small>}
          {e.changes.revision != null && <small>Revision {String(e.changes.revision)}</small>}
        </li>
      ))}
    </ol>
  )
}
import { ProjectList } from './Projects'
export function Editor({
  fixedOwner,
  csrf,
  a,
  customer,
  mode,
  done,
  cancel,
}: Props & {
  fixedOwner?: boolean
  a?: Asset
  mode: string
  done: (id: string) => void
  cancel: () => void
}) {
  const [category, classify] = useState(a?.category || types[0])
  const [maker, brand] = useState(a?.manufacturer || '')
  const [owner, choose] = useState<CustomerOption | null>(a?.customer || customer || null)
  const search = useMemo(() => customerSearch(csrf), [csrf])
  const { data, isError } = useQuery({
    queryKey: ['eqOptions', owner?.id],
    enabled: !!owner && ['create', 'edit', 'attach'].includes(mode),
    queryFn: () => post<Options>(csrf, { action: 'options', customer: owner?.id }),
  })
  const [kind, pick] = useState(kinds[0])
  const w = a?.coverage.find((x) => x.kind === kind)
  const [file, select] = useState(''),
    [filter, narrow] = useState('')
  const { busy, error, run } = useTask()
  const editing = ['create', 'edit'].includes(mode)
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const values = Object.fromEntries(new FormData(e.currentTarget))
    run(async () => {
      const body: Record<string, unknown> = {
        ...values,
        ...(editing && category !== types[0] ? { inventory: JSON.parse(String(values.parts)) } : {}),
        id: a?.id,
        version: a?.version,
        action: mode,
        customer: owner?.id,
        kind,
        confirmed: values.transfer === 'on',
        file,
        revision: data?.files.find((x) => x.id === file)?.number,
      }
      delete body.parts
      for (const k of ['purchased', 'installed', 'start', 'expires', 'warning'])
        if (body[k] === '') body[k] = null
      const r = await post<{ id: string }>(csrf, body)
      done(r.id)
    })
  }
  return (
    <form className={editing ? 'panel eqForm assetEdit' : 'panel eqForm'} onSubmit={submit}>
      <h2>
        {
          {
            create: 'New equipment',
            edit: 'Edit or move equipment',
            warranty: 'Warranty details',
            attach: 'Link a customer file',
            retire: 'Retire equipment',
            note: 'Record service',
          }[mode]
        }
      </h2>
      {editing && (
        <>
          <div className="assetSections">
            <section className="assignment">
              <h3>Customer &amp; location</h3>
              <div className="editPair">
                <div>
                  {fixedOwner ? (
                    <strong>{owner?.name}</strong>
                  ) : (
                    <RelationshipPicker
                      compact
                      label="Find customer"
                      hint="Search by name or contact"
                      search={search}
                      selected={owner}
                      onSelect={choose}
                      render={customerLabel}
                    />
                  )}
                  {owner && blocked(owner) && (
                    <p role="alert">{owner.status} · Choose an eligible customer.</p>
                  )}
                </div>
                {owner && !data && <p>Loading service locations…</p>}
                {!owner && <p>Choose a customer to see service locations.</p>}
                {owner && data && (
                  <label>
                    Installed location
                    <Select
                      key={owner.id}
                      name="location"
                      defaultValue={a?.customer.id === owner.id ? a.location || '' : ''}
                    >
                      <option value="">No location recorded</option>
                      {a?.location &&
                        a.customer.id === owner.id &&
                        !data.locations.some((l) => l.id === a.location) && (
                          <option value={a.location}>{a.site} (archived)</option>
                        )}
                      {data.locations.map((l) => (
                        <option key={l.id} value={l.id}>
                          {l.name} · {l.address}
                        </option>
                      ))}
                    </Select>
                  </label>
                )}
              </div>
              <label>
                Equipment placement
                <input
                  name="placement"
                  maxLength={180}
                  defaultValue={a?.placement}
                  placeholder="Room 203, network cabinet"
                />
              </label>
            </section>
            <section>
              <h3>Equipment identification</h3>
              <div className="editPair">
                <label>
                  Equipment type
                  <Select name="category" value={category} onChange={(e) => classify(e.target.value)}>
                    {types.map((t) => (
                      <option key={t}>{t}</option>
                    ))}
                  </Select>
                </label>
                <Suggest
                  csrf={csrf}
                  field="name"
                  name="name"
                  label="Equipment name"
                  initial={a?.name}
                  maxLength={160}
                  required
                />
              </div>
              <div className="editPair">
                <Suggest
                  csrf={csrf}
                  field="manufacturer"
                  name="manufacturer"
                  label="Manufacturer"
                  initial={a?.manufacturer}
                  update={brand}
                  maxLength={100}
                />
                <Suggest
                  csrf={csrf}
                  field="model"
                  name="model"
                  label="Model"
                  initial={a?.model}
                  maker={maker}
                  maxLength={120}
                />
              </div>
              <div className="editPair">
                <label>
                  Serial number
                  <input name="serial" defaultValue={a?.serial} maxLength={160} autoComplete="off" />
                </label>
                <label>
                  MAC address
                  <input name="mac" defaultValue={a?.mac} maxLength={17} autoComplete="off" />
                </label>
              </div>
              <div className="editTriple">
                <Suggest
                  csrf={csrf}
                  field="firmware"
                  name="firmware"
                  label="Firmware"
                  initial={a?.firmware}
                  maxLength={160}
                />
                <label>
                  Purchase date
                  <input type="date" name="purchased" defaultValue={a?.purchased || ''} />
                </label>
                <label>
                  Installation date
                  <input type="date" name="installed" defaultValue={a?.installed || ''} />
                </label>
              </div>
            </section>
            <Inventory csrf={csrf} initial={a?.inventory || []} computer={category !== types[0]} />
            <section>
              <h3>Additional notes</h3>
              <label>
                Notes
                <textarea
                  name="notes"
                  defaultValue={a?.notes}
                  maxLength={3000}
                  placeholder="General equipment notes. Keep secrets out."
                />
              </label>
              {a?.specifications && (
                <details>
                  <summary>Original hardware specifications</summary>
                  <p>{a.specifications}</p>
                </details>
              )}
            </section>
          </div>
        </>
      )}
      {mode === 'warranty' && (
        <>
          <label>
            Coverage
            <Select value={kind} onChange={(e) => pick(e.target.value)}>
              {kinds.map((k) => (
                <option key={k}>{k}</option>
              ))}
            </Select>
          </label>
          <div className="eqFields" key={kind}>
            <label>
              Provider or source
              <input name="source" defaultValue={w?.source} />
            </label>
            <label>
              Warning window in days
              <input
                name="warning"
                min="0"
                max="32767"
                type="number"
                placeholder="Optional"
                defaultValue={w?.warning ?? 30}
              />
            </label>
            <label>
              Starts
              <input type="date" name="start" defaultValue={w?.start || ''} />
            </label>
            <label>
              Expires
              <input type="date" name="expires" defaultValue={w?.expires || ''} />
            </label>
            <label>
              Terms
              <textarea name="terms" defaultValue={w?.terms} />
            </label>
            <label>
              Linked document
              <Select name="document" defaultValue={w?.document || ''}>
                <option value="">None</option>
                {a?.documents.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.name} · v{f.number}
                  </option>
                ))}
              </Select>
            </label>
          </div>
        </>
      )}
      {mode === 'attach' && (
        <>
          <p>
            Upload photographs and documents in{' '}
            <Link to={'/customers/' + owner?.id + '?tab=files'}>Customer Files</Link> first. Images appear in
            the gallery. Never use Files for configuration backups.
          </p>
          <label>
            Find file
            <input
              type="search"
              placeholder="Filter by filename"
              value={filter}
              onChange={(e) => {
                narrow(e.target.value)
                select('')
              }}
            />
          </label>
          <label>
            Customer document
            <Select required value={file} onChange={(e) => select(e.target.value)}>
              <option value="">Choose by name</option>
              {data?.files
                .filter((f) => f.name.toLowerCase().includes(filter.toLowerCase()))
                .map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.name} · v{f.number}
                  </option>
                ))}
            </Select>
          </label>
        </>
      )}
      {mode === 'retire' && (
        <p>Retirement makes this record read-only. All history and attachments remain available.</p>
      )}
      {['retire', 'note', 'edit'].includes(mode) && (
        <label>
          {mode === 'note'
            ? 'Service, parts, diagnostics or upgrades'
            : mode === 'retire'
              ? 'Retirement reason'
              : 'Reason (required for reassignment, relocation or placement changes)'}
          <AuditReason multiline optional={mode === 'edit'} substantive={mode === 'note'}  maxLength={500} />
        </label>
      )}
      {isError && <p role="alert">Could not load customer details. Reopen to retry.</p>}
      {error && <p role="alert">{error}</p>}
      {editing && a && owner && a.customer.id !== owner.id && (
        <label>
          <input type="checkbox" name="transfer" required /> Transfer equipment with its entire file, QR and
          configuration history to {owner.name}
        </label>
      )}
      <div className="eqRow">
        <Button
          variant="primary"
          disabled={busy || !owner || blocked(owner) || ((editing || mode === 'attach') && !data)}
        >
          {mode === 'retire' ? 'Confirm retirement' : editing ? 'Save equipment' : 'Save'}
        </Button>
        <Button type="button" onClick={cancel}>
          Cancel
        </Button>
      </div>
    </form>
  )
}
export function Equipment({ csrf, customer }: Props) {
  const params = useParams(),
    id = customer ? undefined : params.id
  return (
    <section className="eq" key={id || customer?.id || 'registry'}>
      <Registry csrf={csrf} customer={customer} id={id} />
    </section>
  )
}
function Registry({ csrf, customer, id }: Props & { id?: string }) {
  const [mode, open] = useState(''),
    [q, set] = useState(''),
    [all, include] = useState(false),
    [page, turn] = useState(1),
    [compact, toggle] = useState(false)
  const nav = useNavigate(),
    cache = useQueryClient()
  const [coverage, filterCoverage] = useState('')
  const route = useLocation()
  const [section, chooseSection] = useState<'all' | 'details' | 'warranty' | 'history'>('all')
  useEffect(() => {
    chooseSection('all')
    if (id) open('')
    if (!id && !customer) {
      const p = new URLSearchParams(route.search)
      if (p.has('new') || p.has('scan')) {
        open(p.has('new') ? 'create' : 'qr')
        nav('/equipment', { replace: true })
      }
    }
  }, [route.key])
  const list = useQuery({
    queryKey: ['equipment', customer?.id, q, all, page, coverage],
    enabled: !id,
    queryFn: ({ signal }) =>
      post<{ items: Asset[]; count: number; exists: boolean; coverageCounts: Record<string, number> }>(
        csrf,
        { action: 'list', customer: customer?.id, q, all, page, coverage },
        signal,
      ),
  })
  const detail = useQuery({
    queryKey: ['asset', id],
    enabled: !!id,
    refetchOnWindowFocus: !mode,
    refetchOnReconnect: !mode,
    queryFn: () => post<Asset>(csrf, { action: 'detail', id }),
  })
  function refresh() {
    for (const key of ['asset', 'equipment', 'customer', 'eqOptions'])
      cache.invalidateQueries({ queryKey: [key] })
  }
  function done(key: string) {
    refresh()
    open('')
    if (!id) nav('/equipment/' + key)
  }
  const a = detail.data
  if ((id ? detail : list).isError)
    return (
      <p role="alert">
        Equipment unavailable. <Button onClick={() => location.reload()}>Reload</Button>
      </p>
    )
  if (id && !a) return <p role="status">Loading equipment…</p>
  if (mode === 'qr')
    return (
      <Codes
        csrf={csrf}
        a={a}
        customer={customer}
        close={() => {
          refresh()
          open('')
        }}
      />
    )
  if (mode === 'vault' && a)
    return (
      <Vault
        a={a}
        csrf={csrf}
        close={() => {
          refresh()
          open('')
        }}
      />
    )
  if (mode)
    return <Editor csrf={csrf} mode={mode} customer={customer} a={a} done={done} cancel={() => open('')} />
  if (a) {
    const active = !a.retired && !blocked(a.customer)
    return (
      <>
        <div className="eqRow">
          <Link to="/equipment">
            <ArrowLeft />
            Registry
          </Link>
          <Link to={'/service?asset='+a.id}>Service history</Link>
          <Link to={'/customers/' + a.customer.id + '?tab=equipment'}>{a.customer.name}</Link>
        </div>
        <RecordHeader
          style="eqHero"
          art={<Art a={a} />}
          reference={a.code + ' · ' + a.customer.status}
          title={a.name}
        >
          <p>
            {a.manufacturer} {a.model} · {a.site || 'Location unspecified'}
          </p>
          <Coverage a={a} />
        </RecordHeader>
        {!active && (
          <p role="alert">
            {a.retired ? 'Retired · ' : ''}
            {a.customer.status} · Read-only
          </p>
        )}
        <div className="eqRow panel">
          {active && (
            <>
              <Button onClick={() => open('edit')}>Edit or move</Button>
              <Button onClick={() => open('note')}>Add service note</Button>
            </>
          )}
          <Button onClick={() => open('qr')}>
            <ScanLine />
            QR labels
          </Button>
          <Button onClick={() => open('vault')}>
            <LockKeyhole />
            Configuration vault ({a.revisions})
          </Button>
        </div>
        <RecordTabs
          items={['all', 'details', 'warranty', 'history'] as const}
          current={section}
          choose={chooseSection}
          titles={{ all: 'Overview', details: 'Details & files', warranty: 'Coverage', history: 'Activity' }}
        />
        <div className="eqColumns" data-section={section}>
          <div>
            <section className="panel">
              <h2>Equipment details</h2>
              <ProjectList csrf={csrf} asset={a.id} />
              <dl>
                {Object.entries({
                  ...fields,
                  category: 'Equipment type',
                  placement: 'Equipment placement',
                  notes: 'Notes',
                  ...(a.specifications ? { specifications: 'Original specifications' } : {}),
                })
                  .slice(1)
                  .map(([k, v]) => (
                    <div key={k}>
                      <dt>{v}</dt>
                      <dd>{a[k as keyof typeof fields] || '—'}</dd>
                    </div>
                  ))}
              </dl>
              <RecordExtras scope="equipment" id={a.id} version={a.version} csrf={csrf} disabled={!active} onSaved={refresh} />
              {!!a.inventory.length && a.category !== types[0] && (
                <>
                  <h3>Hardware inventory</h3>
                  <Parts parts={a.inventory} />
                </>
              )}
              {a.labels.map((l) => (
                <p key={l.id}>
                  QR · {l.purpose} {l.retired ? '(retired)' : ''}
                </p>
              ))}
              {active && <Button onClick={() => open('retire')}>Retire equipment</Button>}
            </section>
            <section className="panel">
              <h2>Photos & documents</h2>
              <div className="eqGallery">
                {a.documents.map((f) => (
                  <div key={f.id}>
                    {f.photo && <Gallery photo={f.photo} photos={a.documents.flatMap(x=>x.photo?[{photo:x.photo,name:x.name}]:[])}><img src={f.photo} alt="" /></Gallery>}
                    <a href={f.download}>{f.name} · v{f.number}</a>
                  </div>
                ))}
              </div>
              {!a.documents.length && <p>No linked files.</p>}
              {active && <Button onClick={() => open('attach')}>Link file</Button>}
            </section>
          </div>
          <div>
            <section className="panel">
              <h2>Warranty coverage</h2>
              <Coverage a={a} />
              {a.coverage.map((w) => (
                <div key={w.kind}>
                  <strong>
                    {w.kind}
                    {w.source && ' · ' + w.source}
                  </strong>
                  <p>
                    {w.start ? 'From ' + w.start : 'Start unknown'} ·{' '}
                    {w.expires ? 'Through ' + w.expires : 'End unknown'}
                  </p>
                  <p>{w.terms}</p>
                  {a.documents
                    .filter((f) => f.id === w.document)
                    .map((f) => (
                      <a href={f.download} key={f.id}>
                        {f.name}
                      </a>
                    ))}
                </div>
              ))}
              {active && <Button onClick={() => open('warranty')}>Manage warranties</Button>}
            </section>
            <section className="panel">
              <h2>Equipment history</h2>
              <Timeline items={a.events} />
            </section>
          </div>
        </div>
      </>
    )
  }
  return (
    <>
      <div className="eqRow">
        <div className="eqTitle">
          <p className="eyebrow">{customer?.name || 'Asset registry'}</p>
          <h1 className="moduleHead"><Tile of="/equipment" size={43}/><span>Equipment</span></h1>
        </div>
        <Button onClick={() => open('qr')}>
          <ScanLine />
          Scan or assign QR
        </Button>
        {(!customer || !blocked(customer)) && (
          <Button variant="primary" onClick={() => open('create')}>
            <Plus />
            New equipment
          </Button>
        )}
      </div>
      <div className="eqRow coverageBar" role="group" aria-label="Warranty coverage">
        {['', 'Expiring', 'Expired'].map((k) => (
          <Button
            key={k}
            aria-pressed={coverage === k}
            onClick={() => {
              filterCoverage(k)
              turn(1)
            }}
          >
            {k || 'All equipment'} ({list.data?.coverageCounts[k] ?? '…'})
          </Button>
        ))}
      </div>
      <div className="eqRow">
        <input
          type="search"
          aria-label="Search equipment"
          placeholder="Name, model, serial or MAC"
          value={q}
          onChange={(e) => {
            set(e.target.value)
            turn(1)
          }}
        />
        <label>
          <input
            type="checkbox"
            checked={all}
            onChange={() => {
              include(!all)
              turn(1)
            }}
          />{' '}
          Include retired & archived
        </label>
        <Button aria-pressed={compact} onClick={() => toggle(!compact)}>
          {compact ? (
            <>
              <LayoutGrid />
              Cards
            </>
          ) : (
            <>
              <List />
              Compact
            </>
          )}
        </Button>
      </div>
      {!list.data ? (
        <p role="status">Finding equipment…</p>
      ) : (
        <>
          <p className="eqCount">
            {list.data.count} equipment record{list.data.count === 1 ? '' : 's'}
          </p>
          <div className={compact ? 'eqList' : 'eqGrid'}>
            {list.data.items.map((x) => (
              <Link className="eqCard panel" key={x.id} to={'/equipment/' + x.id}>
                <Art a={x} />
                <div>
                  <small>{x.code}</small>
                  <h2>{x.name}</h2>
                  <p>
                    {x.manufacturer} {x.model}
                  </p>
                  <p className="eqOwner">{x.customer.name}</p>
                  {blocked(x.customer) && <b role="alert">{x.customer.status}</b>}
                  <small>
                    <MapPin />
                    {[x.site, x.placement].filter(Boolean).join(' · ') || 'No location'}
                  </small>
                </div>
                <Coverage a={x} />
              </Link>
            ))}
          </div>
          {!list.data.count && (
            <div className="panel">
              <Server />
              {list.data.exists ? <>
                <h2>No matching equipment</h2>
                <Button onClick={() => { set(''); filterCoverage(''); include(true); turn(1) }}>Clear filters</Button>
              </> : <>
                <h2>No equipment here yet</h2>
                <p>Track devices, service history and warranty coverage.</p>
                {(!customer || !blocked(customer)) && <Button onClick={() => open('create')}>Add your first device</Button>}
              </>}
            </div>
          )}
          {(page > 1 || list.data.count > 24) && (
            <div className="eqRow">
              <Button disabled={page === 1} onClick={() => turn(page - 1)}>
                Previous
              </Button>
              Page {page}
              <Button disabled={page * 24 >= list.data.count} onClick={() => turn(page + 1)}>
                Next
              </Button>
            </div>
          )}
        </>
      )}
    </>
  )
}
