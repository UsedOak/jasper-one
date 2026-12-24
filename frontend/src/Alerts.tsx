import {useEffect, useRef, useState, type FormEvent} from 'react'
import {Link} from 'react-router-dom'
import {X} from 'lucide-react'
import {Button} from './Button'

export type AlertNext = {label: string; url: string; blocked: boolean; reason: string}
export type AlertRow = {
  key: string
  sourceType: string
  sourceId: string
  condition?: string
  summary: string
  reference: string
  priority: string
  urgency: string
  timing: string
  deadline: string | null
  state: string
  lane: 'actionable' | 'waiting' | 'blocked'
  reason: string
  nextAction: AlertNext | null
  fingerprint: string
  overridden?: boolean
}
export type AlertSummary = {alerts: AlertRow[]; count: number}
export type CenterRow = Omit<AlertRow, 'fingerprint'> & {fingerprint?: string}
export type ActionCenter = {actionable: CenterRow[]; waiting: CenterRow[]; blocked: CenterRow[]}

function alertFacts(alert: AlertRow | CenterRow) {
  const extra = alert.urgency
    .replace(`${alert.priority} priority`, '')
    .replace(/^ · | · $/g, '')
    .replace(/ ·  · /g, ' · ')
  return [alert.reference, `${alert.priority} priority`, extra, alert.reason]
    .filter(Boolean)
    .join(' · ')
}

export function AlertBanner({
  alerts,
  csrf,
  onChanged,
}: {
  alerts: AlertRow[]
  csrf: string
  onChanged: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const textarea = useRef<HTMLTextAreaElement>(null)
  const opener = useRef<HTMLElement | null>(null)
  const saved = useRef(false)
  const [chosen, setChosen] = useState<AlertRow | null>(null)
  const [reason, setReason] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!chosen) return
    const timer = setTimeout(() => textarea.current?.focus(), 0)
    return () => clearTimeout(timer)
  }, [chosen])

  function open(alert: AlertRow, trigger: HTMLElement) {
    opener.current = trigger
    saved.current = false
    setChosen(alert)
    setReason('')
    setError('')
    dialog.current?.showModal()
  }

  function closed() {
    const trigger = opener.current
    const wasSaved = saved.current
    setChosen(null)
    setReason('')
    setError('')
    setBusy(false)
    if (wasSaved || !trigger?.isConnected) {
      requestAnimationFrame(() => document.getElementById('main-content')?.focus())
    } else {
      trigger.focus()
    }
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!chosen) return
    const value = reason.trim()
    if (!value) {
      setError('Enter a reason to override this alert.')
      textarea.current?.focus()
      return
    }
    setBusy(true)
    setError('')
    try {
      const res = await fetch('/api/alerts', {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrf},
        body: JSON.stringify({
          action: 'override',
          key: chosen.key,
          fingerprint: chosen.fingerprint,
          reason: value,
        }),
        cache: 'no-store',
        signal: AbortSignal.timeout(12000),
      })
      if (!res.ok) {
        const body = await res.json().catch(() => null)
        if (res.status === 409) onChanged()
        throw Error(
          typeof body?.detail === 'string'
            ? body.detail
            : 'Alert could not be overridden. Reload and try again.',
        )
      }
      saved.current = true
      onChanged()
      dialog.current?.close()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Alert could not be overridden.')
    } finally {
      setBusy(false)
    }
  }

  if (!alerts.length) return null
  return (
    <section className="alertBanner" role="region" aria-label="Required alerts">
      <div className="alertBannerHead">
        <strong>{alerts.length === 1 ? '1 required alert' : `${alerts.length} required alerts`}</strong>
        <span>Stays until the source is resolved or an operator records a reason to override it.</span>
      </div>
      <ul className="alertBannerList">
        {alerts.slice(0, 3).map((alert) => (
          <li key={alert.key} className={'alertBannerRow ' + alert.lane}>
            <div className="alertBannerText">
              <b>{alert.summary}</b>
              <small>{alertFacts(alert)}</small>
            </div>
            {alert.nextAction?.url ? (
              <Link className="alertAction" to={alert.nextAction.url}>
                {alert.nextAction.label || 'Open next action'}
              </Link>
            ) : (
              <span className="alertBlocked">
                {alert.nextAction?.reason || alert.reason || 'No permitted action is available.'}
              </span>
            )}
            <Button
              type="button"
              onClick={(event) => open(alert, event.currentTarget)}
              aria-label={`Override alert: ${alert.summary}`}
            >
              Override alert
            </Button>
          </li>
        ))}
      </ul>
      {alerts.length > 3 && (
        <Link className="alertMore" to="/">
          View all {alerts.length} alerts on Overview
        </Link>
      )}
      <dialog
        ref={dialog}
        className="alertDialog"
        aria-label="Override alert"
        onClose={closed}
      >
        <form onSubmit={save}>
          <header>
            <h2>Override alert</h2>
            <Button
              type="button"
              aria-label="Close override dialog"
              onClick={() => dialog.current?.close()}
            >
              <X />
            </Button>
          </header>
          {chosen && (
            <p>
              <b>{chosen.summary}</b>
              <small>
                {chosen.reference} · {chosen.priority} priority
              </small>
            </p>
          )}
          <p>
            This hides the banner for this condition only. The work stays open and remains in your
            work lists. It does not complete or change the source record.
          </p>
          <label htmlFor="alert-reason">Reason</label>
          <textarea
            id="alert-reason"
            ref={textarea}
            name="reason"
            maxLength={500}
            value={reason}
            onChange={(event) => {
              setReason(event.target.value)
              if (error) setError('')
            }}
            aria-invalid={error ? true : undefined}
            aria-describedby={error ? 'alert-reason-error' : undefined}
          />
          <small className="alertCount">{reason.length} / 500</small>
          {error && (
            <p role="alert" id="alert-reason-error">
              {error}
            </p>
          )}
          <footer>
            <Button type="button" onClick={() => dialog.current?.close()}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" disabled={busy}>
              {busy ? 'Saving…' : 'Save override'}
            </Button>
          </footer>
        </form>
      </dialog>
    </section>
  )
}
