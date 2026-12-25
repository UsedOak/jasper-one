import { useQuery } from '@tanstack/react-query'
import { Printer, RefreshCw } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { Button } from './Button'
import './reports.css'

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

const units: Record<string, string> = {
  count: 'Count',
  USD: 'USD',
  status: 'Status',
}

function clock(value: string | null, zone: string) {
  if (!value) return 'Not checked yet'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return 'Unavailable'
  try {
    return new Intl.DateTimeFormat('en-US', {
      timeZone: zone,
      dateStyle: 'medium',
      timeStyle: 'short',
      timeZoneName: 'short',
    }).format(date)
  } catch {
    return date.toISOString()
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

export function Reports() {
  const [fromInput, setFromInput] = useState('')
  const [toInput, setToInput] = useState('')
  const [range, setRange] = useState<{ from: string; to: string } | null>(null)
  const [rangeError, setRangeError] = useState('')
  const query = useQuery<Report>({
    queryKey: ['reports'],
    queryFn: async ({ signal }) => {
      const response = await fetch('/api/reports', {
        cache: 'no-store',
        signal: AbortSignal.any([signal, AbortSignal.timeout(12000)]),
      })
      if (!response.ok) {
        const body = await response.json().catch(() => null)
        throw Error(body?.detail || 'Reports unavailable. Try again.')
      }
      return response.json()
    },
    retry: false,
  })
  const history = useQuery<History>({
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
            <h1>Reports</h1>
          </div>
        </header>
        <p role="alert">
          Reports unavailable. Check your connection and try again.{' '}
          <Button onClick={() => query.refetch()}>Retry</Button>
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
  const groups = data.groups.filter((group) => group.metrics.length)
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
            Business date {data.businessDate} · {data.timezoneLabel} ({data.timezone}) ·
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
      {!groups.length ? (
        <p>No metrics are available.</p>
      ) : (
        groups.map((group) => (
          <section key={group.key} className="reportGroup" aria-label={group.label}>
            <h2>{group.label}</h2>
            <div className="reportGrid">
              {group.metrics.map((metric) => (
                <MetricCard key={metric.key} metric={metric} zone={data.timezone} />
              ))}
            </div>
          </section>
        ))
      )}
      <section className="historyView" aria-labelledby="history-title">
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
              Showing {history.data.from} through {history.data.to} ({history.data.days}{' '}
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
      </section>
    </div>
  )
}
