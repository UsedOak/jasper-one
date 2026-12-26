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
type Device = {
  id: string
  label: string
  created: string
  lastSeen: string | null
  lastSuccess: string | null
  lastAttempt: string | null
  failures: number
  active: boolean
  disabledAt: string | null
  failure: string
  failureLabel: string
  guidance: string
  version: number
}
type SubPayload = {
  available: boolean
  reason: string
  publicKey: string
  maxDevices: number
  devices: Device[]
  rateLimits: {testPerTenMinutes: number}
  requirements: {
    secureContext: boolean
    userGesture: boolean
    serviceWorker: boolean
    note: string
  }
  subscriptionId?: string
  queued?: number
}
type BrowserState = {
  kind: 'checking' | 'insecure' | 'unsupported' | 'denied' | 'needs-sw' | 'default' | 'granted' | 'subscribed'
  message: string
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
const PUSH_ID_KEY = 'jasper.pushSubscriptionId'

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

async function requestSubscriptions(csrf: string, body?: object): Promise<SubPayload> {
  const response = await fetch('/api/notifications/subscriptions', {
    method: body ? 'POST' : 'GET',
    headers: body
      ? {'Content-Type': 'application/json', 'X-CSRFToken': csrf}
      : {},
    body: body ? JSON.stringify(body) : undefined,
    cache: 'no-store',
    signal: AbortSignal.timeout(15000),
  })
  const result = await response.json().catch(() => null)
  if (!response.ok) {
    throw Error(
      messageFrom(result, response.status === 429
        ? 'Try again later.'
        : response.status === 503
          ? 'Push is unavailable. Ask the owner to restore the push key.'
          : 'Push devices unavailable. Refresh and try again.'),
    )
  }
  return result as SubPayload
}

function formatTime(value: string | null) {
  return value ? new Date(value).toLocaleString(undefined, {dateStyle: 'medium', timeStyle: 'short'}) : 'Never'
}

function urlBase64ToUint8Array(base64String: string) {
  const padding = '='.repeat((4 - (base64String.length % 4)) % 4)
  const base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/')
  const raw = atob(base64)
  const output = new Uint8Array(raw.length)
  for (let index = 0; index < raw.length; index += 1) output[index] = raw.charCodeAt(index)
  return output
}

async function inspectBrowserPush(): Promise<BrowserState> {
  if (typeof window === 'undefined' || !window.isSecureContext) {
    return {
      kind: 'insecure',
      message: 'Push needs a trusted HTTPS connection. Open Jasper One over trusted HTTPS to register this browser.',
    }
  }
  if (!('Notification' in window) || !('PushManager' in window) || !('serviceWorker' in navigator)) {
    return {
      kind: 'unsupported',
      message: 'This browser does not support Web Push. The notification center still works in any browser.',
    }
  }
  if (Notification.permission === 'denied') {
    return {
      kind: 'denied',
      message: 'Notifications are blocked for this site. Allow notifications in your browser site settings, then reload this page. Jasper One will not ask again automatically.',
    }
  }
  let registration: ServiceWorkerRegistration | undefined
  try {
    registration = await navigator.serviceWorker.getRegistration('/')
  } catch {
    registration = undefined
  }
  const manager = (registration as (ServiceWorkerRegistration & {pushManager?: PushManager}) | undefined)?.pushManager
  if (!registration || !manager) {
    return {
      kind: 'needs-sw',
      message: 'Push setup needs the app service worker. Reload this page or check that the app shell is up to date. No permission prompt was shown.',
    }
  }
  let existing: PushSubscription | null = null
  try {
    existing = await manager.getSubscription()
  } catch {
    existing = null
  }
  if (existing) {
    return {
      kind: 'subscribed',
      message: 'This browser already has a push subscription. Registering it again reconciles this device.',
    }
  }
  if (Notification.permission === 'default') {
    return {
      kind: 'default',
      message: 'Enable push notifications to ask this browser for permission. Nothing is requested until you choose the button.',
    }
  }
  return {
    kind: 'granted',
    message: 'This browser allows push notifications. Register this browser to link it to your account.',
  }
}

function DeviceRow({
  device,
  busy,
  onRename,
  onRemove,
}: {
  device: Device
  busy: boolean
  onRename: (id: string, label: string) => Promise<void>
  onRemove: (id: string) => Promise<void>
}) {
  const [label, setLabel] = useState(device.label)
  useEffect(() => {
    setLabel(device.label)
  }, [device.label])
  const status = device.active ? 'Active' : device.failure === '' ? 'Removed' : 'Needs setup'
  return (
    <li className="pushDevice">
      <div className="pushDeviceHead">
        <b>{device.label}</b>
        <span className={`pushState ${device.active ? 'isActive' : 'isInactive'}`}>{status}</span>
      </div>
      <p className="pushFacts">
        <span>Created {formatTime(device.created)}</span>
        <span>Last success {formatTime(device.lastSuccess)}</span>
        <span>Last attempt {formatTime(device.lastAttempt)}</span>
        <span>Failures {device.failures}</span>
      </p>
      {device.failureLabel && (
        <p className="noticeNote">
          {device.failureLabel}{device.guidance ? `: ${device.guidance}` : ''}
        </p>
      )}
      {!device.active && !device.failureLabel && device.guidance && (
        <p className="noticeNote">{device.guidance}</p>
      )}
      <form
        className="pushDeviceForm"
        onSubmit={(event) => {
          event.preventDefault()
          void onRename(device.id, label)
        }}
      >
        <label>
          Label for {device.label}
          <input
            type="text"
            maxLength={80}
            value={label}
            onChange={(event) => setLabel(event.target.value)}
            aria-label={`Device label for ${device.label}`}
          />
        </label>
        <Button type="submit" disabled={busy || label.trim() === device.label} aria-label={`Save label for ${device.label}`}>
          Save label
        </Button>
        {device.active && (
          <Button type="button" disabled={busy} onClick={() => void onRemove(device.id)} aria-label={`Remove ${device.label}`}>
            Remove
          </Button>
        )}
      </form>
    </li>
  )
}

export function NotificationSettings({csrf}: {csrf: string}) {
  const cache = useQueryClient()
  const [loadKey, setLoadKey] = useState(0)
  const [data, setData] = useState<PrefPayload | null>(null)
  const [prefs, setPrefs] = useState<Preferences | null>(null)
  const [offsets, setOffsets] = useState<Offset[]>([])
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [subData, setSubData] = useState<SubPayload | null>(null)
  const [subLoadKey, setSubLoadKey] = useState(0)
  const [subLoading, setSubLoading] = useState(true)
  const [subError, setSubError] = useState('')
  const [deviceBusy, setDeviceBusy] = useState('')
  const [deviceError, setDeviceError] = useState('')
  const [deviceNotice, setDeviceNotice] = useState('')
  const [browser, setBrowser] = useState<BrowserState>({kind: 'checking', message: 'Checking browser push support…'})
  const [registerLabel, setRegisterLabel] = useState('This browser')
  const [confirmTest, setConfirmTest] = useState(false)

  useEffect(() => {
    let active = true
    setLoading(true)
    setError('')
    requestPreferences(csrf)
      .then((result) => {
        if (!active) return
        setData(result)
        setPrefs(result.preferences)
        setOffsets(result.preferences.reminders.map(offset))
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

  useEffect(() => {
    let active = true
    setSubLoading(true)
    setSubError('')
    requestSubscriptions(csrf)
      .then((result) => {
        if (active) setSubData(result)
      })
      .catch((err) => {
        if (active) setSubError(err instanceof Error ? err.message : 'Push devices unavailable.')
      })
      .finally(() => {
        if (active) setSubLoading(false)
      })
    return () => {
      active = false
    }
  }, [csrf, subLoadKey])

  useEffect(() => {
    let active = true
    void inspectBrowserPush().then((state) => {
      if (active) setBrowser(state)
    })
    return () => {
      active = false
    }
  }, [subData?.available])

  useEffect(() => {
    if (typeof navigator.serviceWorker?.addEventListener !== 'function') return
    const changed = (event: MessageEvent) => {
      if (event.data?.type !== 'PUSH_SUBSCRIPTION_CHANGED') return
      setDeviceError('')
      setDeviceNotice('This browser push subscription changed. Register this browser again to restore delivery.')
      void inspectBrowserPush().then(setBrowser)
    }
    navigator.serviceWorker.addEventListener('message', changed)
    return () => navigator.serviceWorker?.removeEventListener?.('message', changed)
  }, [])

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
    const next = reminderCandidates.find((value) => !offsets.some(o=>Number(o.amount)*minutes[o.unit]===Number(value))) ?? ''
    setOffsets([...offsets, offset(Number(next))])
    setNotice('')
  }

  function removeOffset(index: number) {
    setOffsets(offsets.filter((_, position) => position !== index))
    setNotice('')
  }

  async function refreshBrowserState() {
    setBrowser(await inspectBrowserPush())
  }

  async function postDevice(body: {action: string; [key: string]: unknown}, success: string) {
    if (deviceBusy) return null
    setDeviceBusy(String(body.action))
    setDeviceError('')
    setDeviceNotice('')
    try {
      const result = await requestSubscriptions(csrf, body)
      setSubData(result)
      setDeviceNotice(success)
      return result
    } catch (err) {
      setDeviceError(err instanceof Error ? err.message : 'Device changes were not saved.')
      return null
    } finally {
      setDeviceBusy('')
      await refreshBrowserState()
    }
  }

  async function registerBrowser() {
    if (!subData || !subData.available || !subData.publicKey) {
      setDeviceError(subData?.reason || 'Push registration is unavailable. Ask the owner to restore the push key.')
      return
    }
    if (deviceBusy) return
    if (typeof window === 'undefined' || !window.isSecureContext || !('Notification' in window) || !('PushManager' in window) || !('serviceWorker' in navigator)) {
      await refreshBrowserState()
      return
    }
    if (Notification.permission === 'denied') {
      await refreshBrowserState()
      return
    }
    setDeviceBusy('register')
    setDeviceError('')
    setDeviceNotice('')
    try {
      if (Notification.permission === 'default') {
        const permission = await Notification.requestPermission()
        if (permission !== 'granted') {
          setDeviceError(
            permission === 'denied'
              ? 'Notifications are blocked for this site. Allow notifications in browser site settings, then return here.'
              : 'Browser permission was not granted. No device was registered.',
          )
          return
        }
      }
      const registration = (await navigator.serviceWorker.ready) as ServiceWorkerRegistration & {pushManager?: PushManager}
      if (!registration?.pushManager) throw Error('Push setup needs the app service worker. Try again after the app shell update.')
      let subscription = await registration.pushManager.getSubscription()
      if (!subscription) {
        subscription = await registration.pushManager.subscribe({
          userVisibleOnly: true,
          applicationServerKey: urlBase64ToUint8Array(subData.publicKey) as BufferSource,
        })
      }
      const json = subscription.toJSON()
      const endpoint = json.endpoint
      const keys = json.keys
      if (!endpoint || !keys?.p256dh || !keys?.auth) {
        throw Error('The browser did not return a complete push subscription.')
      }
      const saved = await requestSubscriptions(csrf, {
        action: 'subscribe',
        endpoint,
        keys: {p256dh: keys.p256dh, auth: keys.auth},
        label: registerLabel.trim() || 'This browser',
      })
      setSubData(saved)
      if (saved.subscriptionId) {
        try {
          localStorage.setItem(PUSH_ID_KEY, saved.subscriptionId)
        } catch {
          // Local storage can be unavailable in private browsing.
        }
      }
      setDeviceNotice('This browser is registered for push notifications.')
    } catch (err) {
      setDeviceError(err instanceof Error ? err.message : 'This browser could not be registered.')
    } finally {
      setDeviceBusy('')
      await refreshBrowserState()
    }
  }

  async function renameDevice(id: string, label: string) {
    await postDevice({action: 'rename', id, label}, 'Device label saved.')
  }

  async function removeDevice(id: string) {
    const result = await postDevice({action: 'remove', id}, 'Device removed. Server delivery is disabled for it.')
    if (!result) return
    try {
      if (localStorage.getItem(PUSH_ID_KEY) === id) {
        localStorage.removeItem(PUSH_ID_KEY)
        const registration = await navigator.serviceWorker?.getRegistration?.('/')
        const manager = (registration as (ServiceWorkerRegistration & {pushManager?: PushManager}) | undefined)?.pushManager
        const existing = manager ? await manager.getSubscription() : null
        if (existing) await existing.unsubscribe()
      }
    } catch {
      // The server already disabled delivery for the device.
    }
  }

  async function sendTest() {
    if (!confirmTest) {
      setDeviceError('Confirm the test notification first.')
      return
    }
    const result = await postDevice(
      {action: 'test', confirm: true},
      'Test notification queued for your devices. It will appear in your notification center.',
    )
    if (result) {
      setConfirmTest(false)
      if (result.queued !== undefined) {
        setDeviceNotice(`Test notification queued for ${result.queued} device${result.queued === 1 ? '' : 's'}. It will appear in your notification center.`)
      }
    }
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!data || !prefs || busy) return
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const reminders = offsets.map(({amount:text,unit}) => {
        const clean = text.trim()
        if (!/^\d+$/.test(clean)) throw Error('Reminder offsets must be whole minutes from 0 to 43,200.')
        const value = Number(clean)*minutes[unit]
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
      setOffsets(saved.preferences.reminders.map(offset))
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

  const activeDevices = (subData?.devices || []).filter((device) => device.active)
  const canRegister = browser.kind === 'default' || browser.kind === 'granted' || browser.kind === 'subscribed'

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

      <section className="panel pushPanel" aria-labelledby="push-devices-title">
        <h2 id="push-devices-title">Push devices</h2>
        <p className="noticeNote">
          Register a browser to receive push for your notifications. Endpoints and browser keys are
          encrypted at rest and never shown here. Sent means the push service accepted the message;
          it does not prove the device displayed it.
        </p>
        {subError && (
          <p role="alert" className="noticeError">
            {subError}{' '}
            <Button type="button" onClick={() => setSubLoadKey((value) => value + 1)}>
              Reload devices
            </Button>
          </p>
        )}
        {subLoading && !subData && !subError ? (
          <p aria-live="polite">Loading push devices…</p>
        ) : subData ? (
          <>
            {!subData.available && (
              <p className="noticeNote">
                {subData.reason || 'Push signing key is unavailable. Ask the owner to restore the push key.'}
                {' '}Existing subscriptions stay listed; delivery is paused until the key is restored.
              </p>
            )}
            <div className="pushRegister">
              <p className="noticeNote" aria-live="polite">{browser.message}</p>
              {canRegister && subData.available && (
                <>
                  <label>
                    Device label
                    <input
                      type="text"
                      maxLength={80}
                      value={registerLabel}
                      onChange={(event) => setRegisterLabel(event.target.value)}
                    />
                  </label>
                  <div className="pushDeviceActions">
                    <Button
                      type="button"
                      variant="primary"
                      disabled={deviceBusy !== ''}
                      onClick={() => void registerBrowser()}
                    >
                      {deviceBusy === 'register'
                        ? 'Registering…'
                        : browser.kind === 'default'
                          ? 'Enable push notifications'
                          : 'Register this browser'}
                    </Button>
                  </div>
                </>
              )}
            </div>
            {subData.devices.length === 0 ? (
              <p className="noticeNote">No devices are registered for this account.</p>
            ) : (
              <ul className="pushDeviceList">
                {subData.devices.map((device) => (
                  <DeviceRow
                    key={device.id}
                    device={device}
                    busy={deviceBusy !== ''}
                    onRename={renameDevice}
                    onRemove={removeDevice}
                  />
                ))}
              </ul>
            )}
            {deviceError && <p role="alert" className="noticeError">{deviceError}</p>}
            {deviceNotice && <p role="status" className="noticeSaved">{deviceNotice}</p>}
            <fieldset className="noticePrefsGroup">
              <legend>Test notification</legend>
              <p className="noticeNote">
                A test is labelled Test notification and goes only to your own active devices. It
                does not create business work or change any source record. Limit three per ten
                minutes.
              </p>
              <label className="noticeCheck">
                <input
                  type="checkbox"
                  checked={confirmTest}
                  onChange={(event) => setConfirmTest(event.target.checked)}
                />
                <span>
                  <strong>Confirm sending a test notification now</strong>
                  <small>It sends now even during quiet hours. No prompt is sent automatically.</small>
                </span>
              </label>
              <div className="pushDeviceActions">
                <Button
                  type="button"
                  disabled={deviceBusy !== '' || !confirmTest || activeDevices.length === 0 || !subData.available}
                  onClick={() => void sendTest()}
                >
                  {deviceBusy === 'test' ? 'Queueing…' : 'Send test notification'}
                </Button>
              </div>
              {activeDevices.length === 0 && (
                <p className="noticeNote">Register or restore an active device before sending a test notification.</p>
              )}
            </fieldset>
            <p className="noticeNote">{subData.requirements.note}</p>
          </>
        ) : null}
      </section>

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
              Push delivery uses registered devices when push is enabled and the selected category
              and priority are on. In-app task history still records notices unless dismissed.
              Service follow-ups create in-app notices only when Service follow-ups is enabled below.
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
              No push is sent until a browser device is registered for this account. The worker
              checks the account, device and source again before each send.
            </p>
          </fieldset>

          <fieldset className="noticePrefsGroup">
            <legend>Reminder offsets</legend>
            <p className="noticeNote">
              Up to three reminders, each at most 30 days before the deadline.
            </p>
            <div className="noticeOffsets">
              {offsets.map((value, index) => (
                <div className="noticeOffset" key={index}>
                  <Duration index={index} value={value} change={next=>{
                    setOffsets(offsets.map((v,i)=>i===index?next:v))
                    setNotice('')
                  }}/>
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

const units = ['At deadline','Minutes','Hours','Days','Weeks']
const minutes = [0,1,60,1440,10080]
type Offset = {amount:string; unit:number}
function offset(value:number):Offset {
  const unit = value===0 ? 0 : [4,3,2,1].find(i=>value%minutes[i]===0) || 1
  return {unit, amount:String(unit ? value/minutes[unit] : 0)}
}
function Duration({index,value,change}:{index:number;value:Offset;change:(next:Offset)=>void}) {
  const label='Reminder '+(index+1)
  return <>
    {value.unit!==0 && <label>{label} amount<input type="number" min={0}
      max={Math.floor(43200/minutes[value.unit])} value={value.amount}
      onChange={e=>change({...value,amount:e.target.value})}/></label>}
    <label>{label} timing<select value={value.unit} onChange={e=>{
      const unit=Number(e.target.value)
      change({unit,amount:unit===0?'0':value.unit===0?'1':value.amount})
    }}>{units.map((name,i)=><option key={name} value={i}>{name}</option>)}</select></label>
  </>
}
