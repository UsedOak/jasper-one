import {useEffect, useState, type FormEvent} from 'react'
import {Link} from 'react-router-dom'
import {useQueryClient} from '@tanstack/react-query'
import {Button} from './Button'
import type {Session} from './Accounts'
import './notifications.css'

type Preferences = {
  push_enabled: boolean
  categories: {
    task_ready: boolean
    reminders: boolean
    overdue: boolean
    escalations: boolean
    service_followups: boolean
  }
  priorities: Record<string, boolean>
  reminders: number[]
  quiet_hours: {enabled: boolean; start: string; end: string}
  escalations: boolean
}
type PrefPayload = {
  version: number
  preferences: Preferences
  timezone: string
  timezoneLabel: string
}

const categoryFields: [keyof Preferences['categories'], string, string][] = [
  ['task_ready', 'Task ready', 'The first notice when an action becomes ready for an operator.'],
  ['reminders', 'Reminders', 'Scheduled reminders before a deadline, by account offsets.'],
  ['overdue', 'Overdue', 'One overdue notice for each missed deadline.'],
  ['escalations', 'Work escalations', 'Push for an escalated task when escalation notices are enabled.'],
  ['service_followups', 'Service follow-ups', 'Manual Service follow-ups also create in-app ready, reminder and overdue notices.'],
]
const priorityFields: [string, string][] = [
  ['Critical', 'Critical priority'],
  ['High', 'High priority'],
  ['Standard', 'Standard priority'],
  ['Informational', 'Informational priority'],
]
const reminderCandidates = ['15', '30', '120', '1440', '60']

function messageFrom(result: unknown, fallback: string) {
  if (result && typeof result === 'object' && 'detail' in result) {
    const detail = (result as {detail?: unknown}).detail
    if (typeof detail === 'string' && detail) return detail
  }
  return fallback
}

async function requestPreferences(csrf: string, body?: object): Promise<PrefPayload> {
  const response = await fetch('/api/notifications/preferences', {
    method: body ? 'POST' : 'GET',
    headers: body
      ? {'Content-Type': 'application/json', 'X-CSRFToken': csrf}
      : {},
    body: body ? JSON.stringify(body) : undefined,
    cache: 'no-store',
    signal: AbortSignal.timeout(12000),
  })
  const result = await response.json().catch(() => null)
  if (!response.ok) {
    throw Error(
      messageFrom(result, response.status === 409
        ? 'Your account changed. Reload notification settings.'
        : 'Notification settings unavailable. Refresh and try again.'),
    )
  }
  return result as PrefPayload
}

export function NotificationSettings({csrf}: {csrf: string}) {
  const cache = useQueryClient()
  const [loadKey, setLoadKey] = useState(0)
  const [data, setData] = useState<PrefPayload | null>(null)
  const [prefs, setPrefs] = useState<Preferences | null>(null)
  const [offsets, setOffsets] = useState<string[]>([])
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  useEffect(() => {
    let active = true
    setLoading(true)
    setError('')
    requestPreferences(csrf)
      .then((result) => {
        if (!active) return
        setData(result)
        setPrefs(result.preferences)
        setOffsets(result.preferences.reminders.map(String))
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Notification settings unavailable.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [csrf, loadKey])

  function update(mutator: (value: Preferences) => Preferences) {
    setPrefs((current) => (current ? mutator(current) : current))
    setNotice('')
  }

  function category(key: keyof Preferences['categories'], value: boolean) {
    update((current) => ({
      ...current,
      categories: {...current.categories, [key]: value},
    }))
  }

  function priority(key: string, value: boolean) {
    update((current) => ({
      ...current,
      priorities: {...current.priorities, [key]: value},
    }))
  }

  function addOffset() {
    if (offsets.length >= 3) return
    const next = reminderCandidates.find((value) => !offsets.includes(value)) ?? ''
    setOffsets([...offsets, next])
    setNotice('')
  }

  function removeOffset(index: number) {
    setOffsets(offsets.filter((_, position) => position !== index))
    setNotice('')
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!data || !prefs || busy) return
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const reminders = offsets.map((text) => {
        const clean = text.trim()
        if (!/^\d+$/.test(clean)) throw Error('Reminder offsets must be whole minutes from 0 to 43,200.')
        const value = Number(clean)
        if (!Number.isInteger(value) || value < 0 || value > 43200) {
          throw Error('Reminder offsets must be whole minutes from 0 to 43,200.')
        }
        return value
      })
      if (new Set(reminders).size !== reminders.length) {
        throw Error('Choose each reminder offset once.')
      }
      if (prefs.quiet_hours.start === prefs.quiet_hours.end) {
        throw Error('Quiet hours start and end must differ.')
      }
      const saved = await requestPreferences(csrf, {
        version: data.version,
        preferences: {...prefs, reminders},
      })
      setData(saved)
      setPrefs(saved.preferences)
      setOffsets(saved.preferences.reminders.map(String))
      cache.setQueryData<Session>(['session'], (old) =>
        old ? {...old, account: {...old.account, version: saved.version}} : old,
      )
      setNotice('Notification settings saved.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Notification settings were not saved.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="notificationsPage noticeSettings">
      <div className="noticeHead">
        <div>
          <p className="eyebrow">Workspace</p>
          <h1>Notification settings</h1>
          <p className="noticeIntro">
            Personal choices for reminders, push categories and quiet hours. Your account version
            changes when these settings are saved.
          </p>
        </div>
        <Link className="noticeBack" to="/notifications">Back to notifications</Link>
      </div>

      {error && (
        <p role="alert" className="noticeError">
          {error}{' '}
          <Button type="button" onClick={() => setLoadKey((value) => value + 1)}>
            Reload settings
          </Button>
        </p>
      )}
      {notice && <p role="status" className="noticeSaved">{notice}</p>}
      {loading && !data && !error ? (
        <p role="status">Loading notification settings…</p>
      ) : data && prefs ? (
        <form className="panel noticePrefsForm" onSubmit={save}>
          <fieldset className="noticePrefsGroup">
            <legend>Escalations</legend>
            <label className="noticeCheck">
              <input
                type="checkbox"
                checked={prefs.escalations}
                onChange={(event) => update((current) => ({...current, escalations: event.target.checked}))}
              />
              Receive escalation notifications
            </label>
            <p className="noticeNote">
              Escalation notices do not depend on the workflow notify option. They are created once
              when the scheduler marks a task escalated, including Critical and overdue work outside
              quiet hours.
            </p>
          </fieldset>

          <fieldset className="noticePrefsGroup">
            <legend>Push categories</legend>
            <p className="noticeNote">
              Push delivery to devices is not available in this release yet. In-app task history
              still records notices unless dismissed. Service follow-ups create in-app notices only
              when Service follow-ups is enabled below.
            </p>
            {categoryFields.map(([key, label, hint]) => (
              <label className="noticeCheck" key={key}>
                <input
                  type="checkbox"
                  checked={prefs.categories[key]}
                  onChange={(event) => category(key, event.target.checked)}
                />
                <span><strong>{label}</strong><small>{hint}</small></span>
              </label>
            ))}
          </fieldset>

          <fieldset className="noticePrefsGroup">
            <legend>Push priorities</legend>
            <p className="noticeNote">
              Turn off a priority to skip push for notices at that priority. In-app history still
              records the notice. Critical notices always bypass quiet hours.
            </p>
            <div className="noticeChoiceGrid">
              {priorityFields.map(([key, label]) => (
                <label className="noticeCheck" key={key}>
                  <input
                    type="checkbox"
                    checked={Boolean(prefs.priorities[key])}
                    onChange={(event) => priority(key, event.target.checked)}
                  />
                  {label}
                </label>
              ))}
            </div>
          </fieldset>

          <fieldset className="noticePrefsGroup">
            <legend>Push delivery</legend>
            <label className="noticeCheck">
              <input
                type="checkbox"
                checked={prefs.push_enabled}
                onChange={(event) => update((current) => ({...current, push_enabled: event.target.checked}))}
              />
              Enable push delivery
            </label>
            <p className="noticeNote">
              No push is sent until a browser device is registered for this account.
            </p>
          </fieldset>

          <fieldset className="noticePrefsGroup">
            <legend>Reminder offsets</legend>
            <p className="noticeNote">
              Each offset is whole minutes before the deadline. Use 0 for the deadline and up to
              43,200 minutes (30 days). Add up to three offsets. Missed or already-past offsets do
              not send a backlog.
            </p>
            <div className="noticeOffsets">
              {offsets.map((value, index) => (
                <div className="noticeOffset" key={index}>
                  <label>
                    Reminder offset {index + 1} (minutes before deadline)
                    <input
                      type="number"
                      inputMode="numeric"
                      min="0"
                      max="43200"
                      step="1"
                      value={value}
                      onChange={(event) => {
                        const next = [...offsets]
                        next[index] = event.target.value
                        setOffsets(next)
                        setNotice('')
                      }}
                    />
                  </label>
                  <Button
                    type="button"
                    aria-label={`Remove reminder offset ${index + 1}`}
                    onClick={() => removeOffset(index)}
                  >
                    Remove
                  </Button>
                </div>
              ))}
            </div>
            <div className="noticePrefsActions">
              <Button type="button" onClick={addOffset} disabled={offsets.length >= 3}>
                Add reminder offset
              </Button>
            </div>
          </fieldset>

          <fieldset className="noticePrefsGroup">
            <legend>Quiet hours</legend>
            <label className="noticeCheck">
              <input
                type="checkbox"
                checked={prefs.quiet_hours.enabled}
                onChange={(event) => update((current) => ({
                  ...current,
                  quiet_hours: {...current.quiet_hours, enabled: event.target.checked},
                }))}
              />
              Enable quiet hours
            </label>
            <div className="quietTimes">
              <label>
                Quiet start
                <input
                  type="time"
                  value={prefs.quiet_hours.start}
                  onChange={(event) => update((current) => ({
                    ...current,
                    quiet_hours: {...current.quiet_hours, start: event.target.value},
                  }))}
                />
              </label>
              <label>
                Quiet end
                <input
                  type="time"
                  value={prefs.quiet_hours.end}
                  onChange={(event) => update((current) => ({
                    ...current,
                    quiet_hours: {...current.quiet_hours, end: event.target.value},
                  }))}
                />
              </label>
            </div>
            <p className="noticeNote">
              Quiet hours use {data.timezoneLabel} ({data.timezone}) and support overnight windows
              such as 22:00 to 07:00. They delay push only for non-Critical notices that are not
              overdue or escalations. The banner and notification center never hide work.
            </p>
          </fieldset>

          <div className="noticePrefsActions">
            <Button type="submit" variant="primary" disabled={busy}>
              {busy ? 'Saving…' : 'Save notification settings'}
            </Button>
          </div>
        </form>
      ) : null}
    </section>
  )
}
