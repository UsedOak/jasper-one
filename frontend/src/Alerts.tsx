import {useAdministrator} from './business'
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
  return [alert.reference, `${alert.priority} priority`, extra]
    .filter(Boolean)
    .join(' · ')
}

export function AlertBanner({
  alerts, page, turn, total,
  csrf,
  onChanged,
}: {
  alerts: AlertRow[]
  page:number; turn:(page:number)=>void; total:number
  csrf: string
  onChanged: () => void
}) {
  const admin=useAdministrator()
  const [bulkReason,setBulkReason]=useState('')
  const [selected,select]=useState<string[]>([])
  const [result,report]=useState('')
  const identity=(row:AlertRow)=>row.key+row.fingerprint
  const picked=alerts.filter(row=>selected.includes(identity(row)))
  const critical=alerts.filter(row=>row.priority==='Critical')
  const lead=critical[0]||alerts[0]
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
    if (!admin && !value) {
      setError('Enter a reason to override this alert.')
      textarea.current?.focus()
      return
    }
    await dismiss([chosen],value)
  }

  async function dismiss(rows:AlertRow[], value=''){
    if(busy)return
    setBusy(true)
    setError('')
    report('')
    let success=0
    let failure=''
    for(const chosen of rows){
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
      success++
      } catch(err) {
        failure=err instanceof Error ? err.message : 'Check the current alert list.'
      }
    }
    setBusy(false)
    select([])
    onChanged()
    if(dialog.current?.open) {
      if(failure) setError(failure)
      else { saved.current=true; dialog.current.close() }
    } else {
      if(!failure)setBulkReason('')
      report(`${success} of ${rows.length} overrides confirmed.${failure?' Review remaining alerts. '+failure:''}`)
    }
  }

  if (!alerts.length) return page>1?<Button onClick={()=>turn(1)}>First alert page</Button>:result?<p role="status">{result}</p>:null
  return (
    <section className="alertBanner" role="region" aria-label="Required alerts">
      {result && <p role="status">{result}</p>}
      <details>
        <summary>{total} required alert{total===1?'':'s'}{critical.length ? ` · ${critical.length} critical` : ''} · {lead.summary}</summary>
        {total>100&&<div className="shortcuts">
          <Button disabled={page===1} onClick={()=>turn(page-1)}>Previous alerts</Button>
          Page {page} of {Math.ceil(total/100)}
          <Button disabled={page*100>=total} onClick={()=>turn(page+1)}>Next alerts</Button>
        </div>}
        <p>Overrides hide this condition for everyone. Work stays open. Personal dismissals are in Notifications.</p>
        <div className="alertBannerHead">
          <label>Bulk reason{admin?" (optional)":""}<input maxLength={500} value={bulkReason} disabled={busy}
            onChange={e=>setBulkReason(e.target.value)}/></label>
          <Button disabled={busy||!picked.length||(!admin&&!bulkReason.trim())} onClick={()=>{if(confirm(`Override ${picked.length} selected alerts for everyone?`))void dismiss(picked,bulkReason.trim())}}>Override selected ({picked.length})</Button>
          <Button disabled={busy||(!admin&&!bulkReason.trim())} onClick={()=>{if(confirm(`Override all ${alerts.length} current alerts for everyone?`))void dismiss(alerts,bulkReason.trim())}}>{total>100?'Override page':'Override all'} ({alerts.length})</Button>
        </div>
      <ul className="alertBannerList">
        {alerts.map((alert) => (
          <li key={alert.key} className={'alertBannerRow ' + alert.lane}>
            <div className="alertBannerText">
              <input type="checkbox" aria-label={'Select '+alert.summary} checked={selected.includes(identity(alert))}
                onChange={e=>select(e.target.checked?[...selected,identity(alert)]:selected.filter(x=>x!==identity(alert)))}/>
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
              disabled={busy} onClick={(event) => open(alert, event.currentTarget)}
              aria-label={`Override alert: ${alert.summary}`}
            >
              Override alert
            </Button>
          </li>
        ))}
      </ul>
      </details>
      <Link className="alertMore" to="/">View all on Overview</Link>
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
            This hides the alert for everyone for this condition only. The work stays open and remains in your
            work lists. It does not complete or change the source record.
          </p>
          <label htmlFor="alert-reason">Reason{admin?" (optional)":""}</label>
          <textarea
            id="alert-reason"
            ref={textarea}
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
            <Button type="submit" variant="primary" pending={busy}>
              Save override
            </Button>
          </footer>
        </form>
      </dialog>
    </section>
  )
}
