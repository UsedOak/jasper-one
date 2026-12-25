import { useQuery } from '@tanstack/react-query'
import { RefreshCw } from 'lucide-react'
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
              <span>
                {provider.status === 'ok'
                  ? 'Healthy'
                  : provider.status === 'attention'
                    ? 'Needs attention'
                    : 'Unavailable'}
              </span>
              <small>
                Last successful sync: {clock(provider.lastSuccessfulSync, zone)}
              </small>
              {provider.openExceptions != null && (
                <small>
                  Open exceptions: {provider.openExceptions}
                </small>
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
            <dd>{clock(metric.freshness, zone)}</dd>
          </div>
        </dl>
      </details>
    </article>
  )
}

export function Reports() {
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
        <Button onClick={() => query.refetch()} disabled={query.isFetching}>
          <RefreshCw />
          {query.isFetching ? 'Refreshing…' : 'Refresh'}
        </Button>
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
    </div>
  )
}
