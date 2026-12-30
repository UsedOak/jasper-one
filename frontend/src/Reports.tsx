import {Tile} from './Identity'
import {Finance} from './Finance'
import { useQuery } from '@tanstack/react-query'
import { Download, Printer, RefreshCw } from 'lucide-react'
import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { Button } from './Button'
import {
  RelationshipPicker,
  customerLabel,
  customerSearch,
  type CustomerOption,
} from './Selection'
import './reports.css'

export function PipelinePlot({metrics}:{metrics:Metric[]}){
  const [index,inspect]=useState(0)
  const rows=['open','accepted','converted'].map(key=>metrics.find(m=>m.key===key+'_opportunities'))
  const counts=rows.map(m=>m?.unit==='count'&&m.status==='available'&&typeof m.value==='number'&&Number.isSafeInteger(m.value)&&m.value>=0?m.value:null)
  const max=Math.max(...counts.map(n=>n??0))
  const selected=rows[index]
  return <figure className="pipelinePlot">
    <figcaption className="moduleHead"><Tile of="/reports"/>Pipeline snapshot</figcaption>
    <p>Opportunity counts · Open includes accepted work. Compare rows separately.</p>
    {counts.includes(null)?<p>Incomplete comparison · Missing counts are unavailable.</p>:max===0&&<p>No opportunities in these stages.</p>}
    <div className="plotAxis"><span>0</span>{max>0&&<span>{max.toLocaleString('en-US')}</span>}</div>
    {['Open','Accepted','Converted'].map((label,i)=><button type="button" aria-pressed={index===i}
      key={label} onClick={()=>inspect(i)} onFocus={()=>inspect(i)} onPointerEnter={e=>{if(e.pointerType==='mouse')inspect(i)}}
      onKeyDown={e=>{
        if(!['ArrowUp','ArrowDown','ArrowLeft','ArrowRight'].includes(e.key))return
        e.preventDefault()
        e.currentTarget.parentElement!.querySelectorAll('button')[(i+(['ArrowUp','ArrowLeft'].includes(e.key)?2:1))%3].focus()
      }}>
      <span>{label}</span><span className="barTrack"><i style={{width:(counts[i]||0)/Math.max(max,1)*100+'%'}}/></span>
      <b>{counts[i]?.toLocaleString('en-US')??'N/A'}</b>
    </button>)}
    <p className="inspection">{selected?.label} · {counts[index]===null?'Unavailable':selected?.display} · {selected?.exclusions}</p>
    <details><summary>Comparison table and basis</summary>
      <table><thead><tr><th>Stage</th><th>Count</th></tr></thead><tbody>
        {counts.map((n,i)=><tr key={i}><th scope="row">{rows[i]?.label||'Unavailable'}</th><td>{n??'Unavailable'}</td></tr>)}
      </tbody></table>
      <p>{selected?.source} · {selected?.dateBasis} · {selected?.timezone}</p>
    </details>
  </figure>
}

type Metric = {
  key: string
  label: string
  source: string
  unit: string
  dateBasis: string
  timezone: string
  exclusions: string
  freshness: string | null
  status: 'available' | 'unavailable' | 'ok' | 'attention'
  value: number | string | null
  display: string
  detail: string
  unavailableReason: string
  providers?: {
    name: string
    configured: boolean
    status: string
    lastSuccessfulSync: string | null
    openExceptions: number | null
    reason: string
  }[]
}

type Group = { key: string; label: string; metrics: Metric[] }

type Report = {
  generatedAt: string
  businessDate: string
  timezone: string
  timezoneLabel: string
  groups: Group[]
}

type HistoryEvent = {
  id: string
  at: string
  action: string
  label: string
  entity: string
  customer: string
  url: string
  detail?: string
}

type HistoryProvider = {
  name: string
  configured: boolean
  currentStatus: string
  lastSuccessfulSync: string | null
  openExceptions: number | null
  reason: string
  observationsInRange: number | null
  observationLabel: string
  lastObservationAt: string | null
}

type HistorySection = {
  key: string
  label: string
  source: string
  dateBasis: string
  exclusions: string
  note: string
  status: string
  unavailableReason: string
  metrics: Metric[]
  events: HistoryEvent[]
  totalEvents: number
  truncated: boolean
  providers?: HistoryProvider[]
}

type History = {
  generatedAt: string
  businessDate: string
  from: string
  to: string
  days: number
  maxDays: number
  timezone: string
  timezoneLabel: string
  sections: HistorySection[]
}

type ExportFormat = {
  key: string
  label: string
  extension: string
  description: string
}

type ExportScope = {
  key: string
  label: string
  audience: string
  description: string
  available: boolean
  unavailableReason: string
  requiresCustomer: boolean
  formats: ExportFormat[]
  includes: string[]
  excludes: string[]
}

type ExportFile = {
  name: string
  revision: number
  size: number
  sha256: string
  status: string
}

type ExportPreview = {
  manifestRevision?: string
  scope: string
  format: string | null
  label: string
  audience: string
  available: boolean
  canDownload: boolean
  unavailableReason: string
  filename: string
  generatedAt: string
  businessDate: string
  timezone: string
  timezoneLabel: string
  dateRange: { from: string; to: string; days: number } | null
  customer?: { id: string; name: string; number: string }
  counts: Record<string, number>
  includes: string[]
  excludes: string[]
  warnings: string[]
  files: ExportFile[]
}

type ExportResponse = {
  generatedAt: string
  businessDate: string
  timezone: string
  timezoneLabel: string
  scopes: ExportScope[]
  preview: ExportPreview | null
}

function sizeLabel(bytes: number) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

const units: Record<string, string> = {
  count: 'Count',
  USD: 'USD',
  status: 'Status',
}

function calendarDay(value:string) {
  return new Date(value+'T00:00:00Z').toLocaleDateString('en-US',{timeZone:'UTC',dateStyle:'medium'})
}

function clock(value: string | null, zone: string) {
  if (!value) return 'Not checked yet'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return 'Unavailable'
  try {
    return new Intl.DateTimeFormat('en-US', {
      timeZone: zone,
      month:'short', day:'numeric', year:'numeric', hour:'numeric', minute:'2-digit',
      timeZoneName: 'short',
    }).format(date)
  } catch {
    return 'Time unavailable'
  }
}

function freshnessLabel(metric: Metric, zone: string) {
  if (!metric.freshness) return 'No saved observation'
  return clock(metric.freshness, zone)
}

function statusLabel(status: string) {
  if (status === 'ok') return 'Healthy'
  if (status === 'attention') return 'Needs attention'
  return 'Unavailable'
}

function MetricCard({ metric, zone }: { metric: Metric; zone: string }) {
  const unavailable = metric.status === 'unavailable'
  return (
    <article className={`reportCard${unavailable ? ' isUnavailable' : ''}`}>
      <header>
        <h3>{metric.label}</h3>
        {unavailable && <span className="reportTag">Unavailable</span>}
      </header>
      <p className="reportValue">{unavailable ? 'Unavailable' : metric.display}</p>
      {unavailable && metric.unavailableReason && (
        <p className="reportReason" role="note">
          {metric.unavailableReason}
        </p>
      )}
      {metric.detail && <p className="reportDetail">{metric.detail}</p>}
      {metric.providers && (
        <ul className="reportProviders">
          {metric.providers.map((provider) => (
            <li key={provider.name}>
              <strong>{provider.name}</strong>
              <span>{statusLabel(provider.status)}</span>
              <small>
                Last successful sync: {clock(provider.lastSuccessfulSync, zone)}
              </small>
              {provider.openExceptions != null && (
                <small>Open exceptions: {provider.openExceptions}</small>
              )}
              {provider.reason && <small>{provider.reason}</small>}
            </li>
          ))}
        </ul>
      )}
      <details>
        <summary>How this metric is measured</summary>
        <dl>
          <div>
            <dt>Source</dt>
            <dd>{metric.source}</dd>
          </div>
          <div>
            <dt>Unit</dt>
            <dd>{units[metric.unit] || metric.unit}</dd>
          </div>
          <div>
            <dt>Date basis</dt>
            <dd>{metric.dateBasis}</dd>
          </div>
          <div>
            <dt>Business timezone</dt>
            <dd>{metric.timezone}</dd>
          </div>
          <div>
            <dt>Exclusions</dt>
            <dd>{metric.exclusions}</dd>
          </div>
          <div>
            <dt>
              {metric.unit === 'status' || metric.unit === 'USD'
                ? 'Last sync'
                : 'Freshness'}
            </dt>
            <dd>{freshnessLabel(metric, zone)}</dd>
          </div>
        </dl>
      </details>
      <dl className="reportPrintMeta">
        <div>
          <dt>Source</dt>
          <dd>{metric.source}</dd>
        </div>
        <div>
          <dt>Unit</dt>
          <dd>{units[metric.unit] || metric.unit}</dd>
        </div>
        <div>
          <dt>Date basis</dt>
          <dd>{metric.dateBasis}</dd>
        </div>
        <div>
          <dt>Timezone</dt>
          <dd>{metric.timezone}</dd>
        </div>
        <div>
          <dt>Exclusions</dt>
          <dd>{metric.exclusions}</dd>
        </div>
        <div>
          <dt>
            {metric.unit === 'status' || metric.unit === 'USD'
              ? 'Last sync'
              : 'Freshness'}
          </dt>
          <dd>{freshnessLabel(metric, zone)}</dd>
        </div>
      </dl>
    </article>
  )
}

function HistorySectionCard({
  section,
  zone,
}: {
  section: HistorySection
  zone: string
}) {
  const unavailable = section.status === 'unavailable'
  return (
    <article
      className={`historySection${unavailable ? ' isUnavailable' : ''}`}
      aria-label={section.label}
    >
      <header className="historySectionHead">
        <div>
          <h3>{section.label}</h3>
          <p className="reportMeta">
            Source: {section.source} · Date basis: {section.dateBasis}
          </p>
        </div>
        {unavailable && <span className="reportTag">Unavailable</span>}
      </header>
      {unavailable && section.unavailableReason && (
        <p className="reportReason" role="note">
          {section.unavailableReason}
        </p>
      )}
      <p className="reportDetail">{section.note}</p>
      {!!section.metrics.length && (
        <div className="reportGrid">
          {section.metrics.map((metric) => (
            <MetricCard key={metric.key} metric={metric} zone={zone} />
          ))}
        </div>
      )}
      {section.providers && (
        <ul className="reportProviders historyProviders">
          {section.providers.map((provider) => (
            <li key={provider.name}>
              <strong>{provider.name}</strong>
              <span>{statusLabel(provider.currentStatus)}</span>
              <small>
                Current status when this view loaded · Last successful sync:{' '}
                {clock(provider.lastSuccessfulSync, zone)}
              </small>
              {provider.openExceptions != null && (
                <small>Current open exceptions: {provider.openExceptions}</small>
              )}
              <small>
                {provider.observationLabel}:{' '}
                {provider.observationsInRange == null
                  ? 'Unavailable'
                  : provider.observationsInRange}
                {provider.lastObservationAt
                  ? ` · Last observation on or before range end: ${clock(
                      provider.lastObservationAt,
                      zone,
                    )}`
                  : ''}
              </small>
              {provider.reason && <small>{provider.reason}</small>}
            </li>
          ))}
        </ul>
      )}
      <p className="historyExclusions">
        <strong>Exclusions:</strong> {section.exclusions}
      </p>
      {!!section.events.length ? (
        <div className="historyEventsBlock">
          <h4>Recorded events</h4>
          <p className="reportMeta">
            {section.totalEvents} recorded event
            {section.totalEvents === 1 ? '' : 's'} · showing latest{' '}
            {section.events.length}
            {section.truncated ? ' of the recorded events' : ''}.
          </p>
          <ol className="historyEvents">
            {section.events.map((event) => (
              <li key={event.id}>
                <div>
                  <strong>{event.label}</strong>
                  {event.customer && <span> · {event.customer}</span>}
                  {event.detail && (
                    <p className="reportDetail">{event.detail}</p>
                  )}
                  <small>{clock(event.at, zone)}</small>
                </div>
                <Link to={event.url} aria-label={`Open ${event.label}`}>
                  Open
                </Link>
              </li>
            ))}
          </ol>
        </div>
      ) : (
        <p className="reportMeta">No recorded events in this range.</p>
      )}
    </article>
  )
}

function ExportPanel({
  csrf,
  range,
}: {
  csrf: string
  range: { from: string; to: string } | null
}) {
  const [scope, setScope] = useState('internal')
  const [fileFormat, setFileFormat] = useState('pdf')
  const [includeHistory, setIncludeHistory] = useState(true)
  const [customer, setCustomer] = useState<CustomerOption | null>(null)
  const [data, setData] = useState<ExportResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [downloading, setDownloading] = useState(false)
  const [downloadError, setDownloadError] = useState('')
  const [notice, setNotice] = useState('')
  const sequence = useRef(0)
  const searchCustomers = useMemo(() => customerSearch(csrf), [csrf])

  function clearPreview() {
    sequence.current += 1
    setLoading(false)
    setData(null)
    setError('')
    setDownloadError('')
    setNotice('')
  }

  function changeScope(value: string) {
    setScope(value)
    setFileFormat(value === 'internal' ? 'pdf' : 'zip')
    clearPreview()
  }

  async function loadPreview(event?: FormEvent<HTMLFormElement>) {
    event?.preventDefault()
    setError('')
    setDownloadError('')
    setNotice('')
    if (scope === 'handover' && !customer) {
      setData(null)
      setError('Choose a customer for the handover archive.')
      return
    }
    const params = new URLSearchParams()
    params.set('scope', scope)
    if (scope === 'internal') {
      params.set('fileFormat', fileFormat)
      params.set('includeHistory', includeHistory ? '1' : '0')
      if (includeHistory && range) {
        params.set('from', range.from)
        params.set('to', range.to)
      }
    } else if (scope === 'handover') {
      params.set('fileFormat', 'zip')
      params.set('customer', customer!.id)
    }
    const current = ++sequence.current
    setLoading(true)
    setData(null)
    try {
      const response = await fetch(`/api/exports/preview?${params.toString()}`, {
        cache: 'no-store',
        signal: AbortSignal.timeout(15000),
      })
      const body = await response.json().catch(() => null)
      if (!response.ok) {
        throw Error(body?.detail || 'Export preview unavailable. Try again.')
      }
      if (current !== sequence.current) return
      setData(body as ExportResponse)
    } catch (caught) {
      if (current !== sequence.current) return
      setError(
        caught instanceof Error
          ? caught.message
          : 'Export preview unavailable. Try again.',
      )
    } finally {
      if (current === sequence.current) setLoading(false)
    }
  }

  async function downloadExport() {
    const preview = data?.preview
    if (!preview?.canDownload) return
    setDownloading(true)
    setDownloadError('')
    setNotice('')
    const body: Record<string, unknown> = { scope }
    if (scope === 'internal') {
      body.format = fileFormat
      body.includeHistory = includeHistory
      if (includeHistory && range) {
        body.from = range.from
        body.to = range.to
      }
    } else if (scope === 'handover') {
      body.format = 'zip'
      body.customer = customer?.id
      body.manifestRevision = preview.manifestRevision
    }
    try {
      const response = await fetch('/api/exports/download', {
        method: 'POST',
        headers: { 'X-CSRFToken': csrf, 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
        cache: 'no-store',
        signal: AbortSignal.timeout(60000),
      })
      if (!response.ok) {
        const payload = await response.json().catch(() => null)
        throw Error(payload?.detail || 'Export unavailable. Try again.')
      }
      const blob = await response.blob()
      const filename = preview.filename || 'jasper-one-export'
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = filename
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      setTimeout(() => URL.revokeObjectURL(url), 60000)
      setNotice(`Download started: ${filename}`)
    } catch (caught) {
      setDownloadError(
        caught instanceof Error ? caught.message : 'Export unavailable. Try again.',
      )
    } finally {
      setDownloading(false)
    }
  }

  const preview = data?.preview || null
  const countLabels: Record<string, string> = {
    groups: 'Groups',
    metrics: 'Metrics',
    historySections: 'History sections',
    historyEvents: 'History events',
    files: 'Files',
    missingFiles: 'Missing files',
    totalBytes: 'Total size',
  }
  return (
    <section className="exportsSection" aria-labelledby="exports-title">
      <header className="historyHead">
        <p className="eyebrow">Exports</p>
        <h2 id="exports-title">Reporting exports</h2>
        <p className="reportIntro">
          Preview the scope and download internal reporting files or a customer handover
          archive. Recovery backups stay in the separate backup and recovery process.
          Internal files are not customer-facing service or installation reports.
        </p>
      </header>
      <form className="exportForm" onSubmit={loadPreview} noValidate>
        <fieldset className="exportScopes"><legend>Export scope</legend>
          {Object.entries({internal:'Internal reporting export',handover:'Customer handover archive',recovery:'Recovery backup (separate process)'}).map(([key,label])=>
            <label key={key}><input type="radio" name="export-scope" value={key} checked={scope===key} onChange={()=>changeScope(key)}/>{label}</label>)}
        </fieldset>
        {scope === 'internal' && (
          <>
            <fieldset className="exportScopes" id="export-format">
              <legend>Format</legend>
              {Object.entries({pdf:'PDF report', csv:'Spreadsheet ZIP (CSV)', json:'Machine-readable JSON', zip:'Full ZIP package'}).map(([key,label])=>
                <label key={key}>
                  <input type="radio" name="export-format" value={key} checked={fileFormat===key}
                    onChange={()=>{setFileFormat(key); clearPreview()}}/>
                  {label}
                </label>)}
            </fieldset>
            <label className="exportCheck">
              <input
                type="checkbox"
                checked={includeHistory}
                onChange={(event) => {
                  setIncludeHistory(event.target.checked)
                  clearPreview()
                }}
              />
              Include history range
            </label>
            <p className="reportMeta exportHint">
              {includeHistory
                ? range
                  ? `Uses ${calendarDay(range.from)} through ${calendarDay(range.to)}.`
                  : 'Uses the default 30 days ending on the current business date.'
                : 'Current metrics only.'}
            </p>
          </>
        )}
        {scope === 'handover' && (
          <div className="exportCustomer">
            <RelationshipPicker
              label="Customer"
              hint="Search by name or reference"
              render={customerLabel}
              search={searchCustomers}
              selected={customer}
              onSelect={(item) => {
                setCustomer(item)
                clearPreview()
              }}
            />
          </div>
        )}
        {scope === 'recovery' && (
          <p className="exportScopeNote" role="note">
            Recovery backups are full encrypted backups created and restored by the
            separate backup and recovery process. They are not created or downloaded
            through reporting exports.
          </p>
        )}
        <div className="exportActions">
          <Button type="submit" disabled={loading}>
            {loading ? 'Previewing…' : 'Preview export'}
          </Button>
        </div>
      </form>
      {error && (
        <p role="alert">
          {error}{' '}
          <Button type="button" onClick={() => loadPreview()}>
            Retry preview
          </Button>
        </p>
      )}
      {loading && <p role="status">Loading export scope…</p>}
      {!loading && preview && (
        <div className="exportPreview" aria-label="Export preview">
          <header>
            <h3>{preview.label}</h3>
          {scope === 'handover' && <p>Changes to these files require a new preview. Review the archive before sharing.</p>}
            <span className="reportTag">{preview.audience}</span>
          </header>
          {preview.canDownload ? (
            <p className="reportMeta">
              Ready: {preview.filename} · Generated {preview.businessDate} (
              {preview.timezoneLabel})
            </p>
          ) : (
            <p className="exportScopeNote" role="note">
              {preview.unavailableReason}
            </p>
          )}
          {preview.dateRange && (
            <p className="reportMeta">
              History range: {calendarDay(preview.dateRange.from)} through {calendarDay(preview.dateRange.to)}{' '}
              ({preview.dateRange.days} day{preview.dateRange.days === 1 ? '' : 's'}).
            </p>
          )}
          {preview.customer && (
            <p className="reportMeta">
              Customer: {preview.customer.name} ({preview.customer.number}).
            </p>
          )}
          {Object.keys(preview.counts).length > 0 && (
            <dl className="exportCounts">
              {Object.entries(preview.counts).map(([key, value]) => (
                <div key={key}>
                  <dt>{countLabels[key] || key}</dt>
                  <dd>{key === 'totalBytes' ? sizeLabel(value) : value}</dd>
                </div>
              ))}
            </dl>
          )}
          {(preview.includes.length > 0 || preview.excludes.length > 0) && (
            <div className="exportLists">
              {preview.includes.length > 0 && (
                <div>
                  <h4>Includes</h4>
                  <ul>
                    {preview.includes.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                </div>
              )}
              {preview.excludes.length > 0 && (
                <div>
                  <h4>Excludes</h4>
                  <ul>
                    {preview.excludes.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
          {preview.files.length > 0 && (
            <div className="exportFiles">
              <h4>Files in this archive ({preview.files.length})</h4>
              <ul>
                {preview.files.slice(0, 20).map((file) => (
                  <li key={`${file.name}-${file.revision}`}>
                    <span>{file.name}</span>
                    <span>
                      v{file.revision} · {sizeLabel(file.size)} · {file.status}
                    </span>
                  </li>
                ))}
              </ul>
              {preview.files.length > 20 && (
                <p className="reportMeta">
                  Showing first 20 of {preview.files.length} files. The manifest lists
                  all files.
                </p>
              )}
            </div>
          )}
          {preview.warnings.length > 0 && (
            <ul className="exportWarnings" aria-label="Export warnings">
              {preview.warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          )}
          {downloadError && (
            <p role="alert">
              {downloadError}{' '}
              <Button type="button" onClick={downloadExport}>
                Try download again
              </Button>
            </p>
          )}
          <div className="exportDownload">
            <Button
              type="button"
              onClick={downloadExport}
              disabled={!preview.canDownload || downloading}
            >
              <Download />
              {downloading ? 'Preparing export…' : 'Download export'}
            </Button>
            {notice && <p role="status">{notice}</p>}
          </div>
        </div>
      )}
    </section>
  )
}

export function Reports({ csrf }: { csrf: string }) {
  const [section, choose] = useState((new URLSearchParams(location.search).has("expense")||new URLSearchParams(location.search).has("finance")||new URLSearchParams(location.search).has("month"))?"profitability":"")
  const [fromInput, setFromInput] = useState('')
  const [toInput, setToInput] = useState('')
  const [range, setRange] = useState<{ from: string; to: string } | null>(null)
  const [rangeError, setRangeError] = useState('')
  const [metric, setMetric] = useState('pipeline')
  const query = useQuery<Report>({
    placeholderData: previous => previous,
    queryKey: ['reports', metric],
    queryFn: async ({ signal }) => {
      const response = await fetch('/api/reports?scope='+encodeURIComponent(metric), {
        cache: 'no-store',
        signal: AbortSignal.any([signal, AbortSignal.timeout(12000)]),
      })
      if (!response.ok) {
        if (response.status === 403) throw Error('restricted')
        throw Error('Reports unavailable. Try again.')
      }
      return response.json()
    },
    retry: false,
  })
  const history = useQuery<History>({
    enabled: section === "history",
    queryKey: ['reports-history', range?.from ?? '', range?.to ?? ''],
    queryFn: async ({ signal }) => {
      const params = new URLSearchParams()
      if (range) {
        params.set('from', range.from)
        params.set('to', range.to)
      }
      const search = params.toString()
      const response = await fetch(
        `/api/reports/history${search ? `?${search}` : ''}`,
        {
          cache: 'no-store',
          signal: AbortSignal.any([signal, AbortSignal.timeout(12000)]),
        },
      )
      if (!response.ok) {
        const body = await response.json().catch(() => null)
        throw Error(body?.detail || 'History unavailable. Try again.')
      }
      return response.json()
    },
    retry: false,
  })
  useEffect(() => {
    if (history.data && !range && !fromInput && !toInput) {
      setFromInput(history.data.from)
      setToInput(history.data.to)
    }
  }, [history.data, range, fromInput, toInput])
  if (query.isError) {
    return (
      <div className="reportsPage">
        <header className="reportHead">
          <div>
            <p className="eyebrow">Reporting center</p>
            <h1 className="moduleHead"><Tile of="/reports" size={43}/>Reports</h1>
          </div>
        </header>
        <p role="alert">
          {query.error.message === 'restricted'
            ? 'Your account does not have access to reports.'
            : <>Reports unavailable. Check your connection and try again.{' '}
                <Button onClick={() => query.refetch()}>Retry</Button></>}
        </p>
      </div>
    )
  }
  if (query.isPending || !query.data) {
    return (
      <div className="reportsPage">
        <header className="reportHead">
          <div>
            <p className="eyebrow">Reporting center</p>
            <h1>Reports</h1>
          </div>
        </header>
        <p role="status">Loading reports…</p>
      </div>
    )
  }
  const data = query.data
  const groups = data.groups
  const tabs = [...groups, {key:'history',label:'History'}, {key:'profitability',label:'Profitability'}, {key:'exports',label:'Exports'}]
  const current = tabs.some(t=>t.key===section) ? section : tabs[0].key
  function applyRange(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!fromInput || !toInput) {
      setRangeError('Choose both a start date and an end date.')
      return
    }
    if (fromInput > toInput) {
      setRangeError('The start date must not be after the end date.')
      return
    }
    setRangeError('')
    setRange({ from: fromInput, to: toInput })
  }
  return (
    <div className="reportsPage">
      <header className="reportHead">
        <div>
          <p className="eyebrow">Reporting center</p>
          <h1>Reports</h1>
          <p className="reportIntro">
            Current business measures with their source, date basis, exclusions and
            freshness. Missing provider data shows as unavailable, not zero.
          </p>
          <p className="reportMeta">
            Business date {calendarDay(data.businessDate)} · {data.timezoneLabel} ({data.timezone}) ·
            Generated {clock(data.generatedAt, data.timezone)}
          </p>
        </div>
        <div className="reportControls">
          <Button onClick={() => query.refetch()} disabled={query.isFetching}>
            <RefreshCw />
            {query.isFetching ? 'Refreshing…' : 'Refresh'}
          </Button>
          <Button onClick={() => window.print()}>
            <Printer />
            Print
          </Button>
        </div>
      </header>
      <div role="tablist" className="reportJump" aria-label="Report sections"
        onKeyDown={event=>{
          const tabs=Array.from(event.currentTarget.querySelectorAll<HTMLButtonElement>('[role=tab]'))
          const i=tabs.indexOf(event.target as HTMLButtonElement)
          const next=({ArrowLeft:i-1,ArrowRight:i+1,Home:0,End:tabs.length-1} as Record<string,number>)[event.key]
          if(next===undefined)return
          event.preventDefault()
          const tab=tabs[(next+tabs.length)%tabs.length]
          tab.focus()
          // Enter or Space activates the focused report without fetching on every arrow.
        }}>
        {tabs.map(({key,label})=><button key={key} id={'tab-'+key} role="tab"
          aria-controls="report-panel" aria-selected={current===key} tabIndex={current===key?0:-1}
          onClick={()=>{choose(key); if(groups.some(group=>group.key===key))setMetric(key)}}>{label}</button>)}
      </div>
      <div role="tabpanel" tabIndex={0} id="report-panel" aria-labelledby={'tab-'+current}>
      {query.isPlaceholderData && current===metric ? <p role="status">Loading report…</p> : groups.filter(group=>group.key===current).map((group) => (
          <section key={group.key} id={'report-'+group.key} className="reportGroup" aria-label={group.label}>
            <h2>{group.label}</h2>
            {group.metrics.some(m=>m.key==='open_opportunities')&&<PipelinePlot metrics={group.metrics}/>}
            <div className="reportGrid">
              {group.metrics.map((metric) => (
                <MetricCard key={metric.key} metric={metric} zone={data.timezone} />
              ))}
            </div>
          </section>
        ))
      }
      {section === "history" && <section className="historyView" aria-labelledby="history-title">
        <header className="historyHead">
          <p className="eyebrow">Historical view</p>
          <h2 id="history-title">Reporting history</h2>
          <p className="reportIntro">
            Choose business dates to review recorded activity, new records and saved
            provider observations. Historical views do not reconstruct a point-in-time
            snapshot where the source has no saved history.
          </p>
        </header>
        <form
          className="reportRange"
          aria-label="Reporting date range"
          onSubmit={applyRange}
          noValidate
        >
          <label htmlFor="reports-from">
            From
            <input
              id="reports-from"
              type="date"
              value={fromInput}
              onChange={(event) => setFromInput(event.target.value)}
            />
          </label>
          <label htmlFor="reports-to">
            To
            <input
              id="reports-to"
              type="date"
              value={toInput}
              onChange={(event) => setToInput(event.target.value)}
            />
          </label>
          <Button type="submit">Apply range</Button>
          {history.data && (
            <p className="reportMeta reportRangeMeta">
              Showing {calendarDay(history.data.from)} through {calendarDay(history.data.to)} ({history.data.days}{' '}
              day{history.data.days === 1 ? '' : 's'}) · {history.data.timezoneLabel} (
              {history.data.timezone}) · up to {history.data.maxDays} days.
            </p>
          )}
        </form>
        {rangeError && <p role="alert">{rangeError}</p>}
        {history.isPending ? (
          <p role="status">Loading history…</p>
        ) : history.isError ? (
          <p role="alert">
            {history.error instanceof Error
              ? history.error.message
              : 'History unavailable. Check your connection and try again.'}{' '}
            <Button onClick={() => history.refetch()}>Retry history</Button>
          </p>
        ) : history.data ? (
          <div className="historySections">
            {history.data.sections.map((section) => (
              <HistorySectionCard
                key={section.key}
                section={section}
                zone={history.data.timezone}
              />
            ))}
          </div>
        ) : null}
      </section>}
      {section === "profitability" && <Finance csrf={csrf}/>}
      {section === "exports" && <ExportPanel csrf={csrf} range={range} />}
      </div>
    </div>
  )
}
