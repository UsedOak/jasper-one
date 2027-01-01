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
    correspondence: boolean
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
type Proof={id:string;seconds:number;devices:{label:string;state:string;pending:boolean;attempts:number;next:string|null;reason:string;active:boolean}[]}
type SubPayload = {
  test?:Proof
  ordinary?:string
  worker?:{last:string|null;placeholder:boolean;status:string;delayed:boolean;oldest:string|null}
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
  match?:string
  replace?:boolean
  checked?:string
  kind: 'checking' | 'insecure' | 'unsupported' | 'denied' | 'needs-sw' | 'default' | 'granted' | 'subscribed'
  message: string
}

const categoryFields: [keyof Preferences['categories'], string, string][] = [
  ['task_ready', 'Task ready', 'The first notice when an action becomes ready for an operator.'],
  ['reminders', 'Reminders', 'Scheduled reminders before a deadline, by account offsets.'],
  ['overdue', 'Overdue', 'One overdue notice for each missed deadline.'],
  ['escalations', 'Work escalations', 'Push for an escalated task when escalation notices are enabled.'],
  ['correspondence', 'Correspondence', 'New customer mail and messages awaiting your review.'],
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

function deliveryIssue(p:Preferences){
  if(!p.push_enabled)return 'Account push is disabled'
  if(!Object.values(p.priorities).some(Boolean))return 'Choose at least one priority'
  if(!categoryFields.some(([key])=>p.categories[key]&&(key!=='escalations'||p.escalations)))return 'No effective categories selected'
  return ''
}

async function browserRead<T>(read:Promise<T>){
  let timer=0
  try{
    return await Promise.race([read,new Promise<never>((_,reject)=>{
      timer=window.setTimeout(()=>reject(Error('Browser did not respond. Reload and check site permission.')),5000)
    })])
  }finally{window.clearTimeout(timer)}
}

function keyMatches(sub:PushSubscription, key:string){
  const current=sub.options?.applicationServerKey
  if(!current||!key)return false
  const bytes=new Uint8Array(current)
  const expected=urlBase64ToUint8Array(key)
  return expected.length===bytes.length && bytes.every((b,i)=>b===expected[i])
}

function TestStatus({csrf,initial}:{csrf:string;initial:Proof}){
  const [proof,setProof]=useState(initial)
  const [error,setError]=useState('')
  const [refresh,recheck]=useState(0)
  const [seen,confirm]=useState('')
  useEffect(()=>{
    let stopped=false, timer=0, remaining=15
    async function check(){
      if(stopped||document.hidden||remaining--<=0)return
      try{
        const result=await requestSubscriptions(csrf,{action:'result',id:initial.id})
        if(stopped||!result.test)return
        setProof(result.test)
        setError('')
        if(result.test.devices.some(d=>d.pending))timer=window.setTimeout(check,10000)
      }catch{if(!stopped)setError('Result unavailable. Check your connection and refresh.')}
    }
    function resume(){
      window.clearTimeout(timer)
      if(!document.hidden){remaining=15;void check()}
    }
    document.addEventListener('visibilitychange',resume)
    if(refresh)void check()
    else if(initial.devices.some(d=>d.pending))timer=window.setTimeout(check,4000)
    return ()=>{stopped=true;window.clearTimeout(timer);document.removeEventListener('visibilitychange',resume)}
  },[csrf,initial,refresh])
  return <div className="pushProof">
    <strong>Test {proof.id.slice(0,8)} · {proof.seconds}s elapsed at last check</strong>
    <div aria-live="polite">{proof.devices.map((d,i)=><p key={i} className="deviceDispatch">
      {d.pending&&<progress aria-label="Awaiting delivery update"/>}
      {d.label} · {d.state} · {d.attempts} attempts
      {!d.active&&' · Inactive'}{d.next&&d.pending&&' · Scheduled '+formatTime(d.next)}
      {d.state.includes('delayed')&&' · Ask the Administrator to check the workflow timer.'}
      {d.state.includes('signing')&&' · Check server clock, signing identity and contact.'}
      {d.state==='Expired'&&' · Check enrollment before retrying.'}
      {d.reason==='network'&&' · Check network access to the push service.'}
      {d.state==='Cancelled'&&' · Check sign-out, device removal and whether the notice was already read.'}
      {d.state==='Failed'&&' · Review device guidance and server health.'}
    </p>)}</div>
    {error&&<p role="alert">{error}</p>}
    <Button type="button" onClick={()=>recheck(v=>v+1)}>Refresh test</Button>
    {proof.devices.some(d=>d.state==='Provider accepted')&&<>
      <p>Acceptance does not prove a banner appeared. Your observation stays on this screen.</p>
      <Button type="button" onClick={()=>confirm('Banner observed')}>I saw it</Button>
      <Button type="button" onClick={()=>confirm('Check browser and system permissions, Focus, delivery settings and any paired watch.')}>No banner appeared</Button>
      <p>{seen}</p>
    </>}
  </div>
}

async function inspectBrowserPush(csrf:string, key?:string): Promise<BrowserState> {
  if (typeof window === 'undefined' || !window.isSecureContext) {
    return {
      kind: 'insecure',
      message: 'Push needs a trusted HTTPS connection. Open Jasper One over trusted HTTPS to register this browser.',
    }
  }
  const mobileApple=/iPhone|iPad|iPod/.test(navigator.userAgent)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1)
  if(mobileApple&&!matchMedia('(display-mode: standalone)').matches&&!(navigator as Navigator&{standalone?:boolean}).standalone)
    return {kind:'unsupported',message:'In Safari choose Share → Add to Home Screen, enable Open as Web App and launch from that icon.'}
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
    registration = await browserRead(navigator.serviceWorker.getRegistration('/'))
  } catch {
    registration = undefined
  }
  const manager = (registration as (ServiceWorkerRegistration & {pushManager?: PushManager}) | undefined)?.pushManager
  if (!registration?.active || registration.scope!==location.origin+'/' || registration.waiting || !manager) {
    return {
      kind: 'needs-sw',
      message: 'Push setup needs the app service worker. Reload this page or check that the app shell is up to date. No permission prompt was shown.',
    }
  }
  let existing: PushSubscription | null = null
  try {
    existing = await browserRead(manager.getSubscription())
  } catch {
    return {kind:'needs-sw',message:'Cannot read this browser subscription. Reload and check site permissions.'}
  }
  if (existing && Notification.permission==='granted' && key) {
    if(!keyMatches(existing,key))return {kind:'subscribed',replace:true,message:'Signing identity changed or unavailable. Confirm replacement on this browser to repair.'}
    try{
      const {endpoint,keys}=existing.toJSON()
      const result=await requestSubscriptions(csrf,{action:'match',endpoint,keys})
      if(result.subscriptionId)return {kind:'subscribed',match:result.subscriptionId,checked:new Date().toISOString(),message:'Permission granted and registration verified.'}
    }catch{return {kind:'needs-sw',message:'Unable to verify the saved registration. Check your session and refresh.'}}
    return {
      kind: 'subscribed',
      message: 'Browser permission granted. No matching account registration. Register here on your usual HTTPS address.',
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
        <span>Last provider acceptance {formatTime(device.lastSuccess)}</span>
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
  const [proof,setProof]=useState<Proof>()
  const [all,setAll]=useState(false)
  const [testIntent,newIntent]=useState('')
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
    void inspectBrowserPush(csrf,subData?.publicKey).then((state) => {
      if (active){
        setBrowser(state)
        if(state.match)try{localStorage.setItem(PUSH_ID_KEY,state.match)}catch{/* optional cache */}
      }
    })
    return () => {
      active = false
    }
  }, [csrf,subData])

  useEffect(()=>{
    function refresh(){if(!document.hidden){setConfirmTest(false);setSubLoadKey(v=>v+1)}}
    document.addEventListener('visibilitychange',refresh)
    window.addEventListener('online',refresh)
    return ()=>{document.removeEventListener('visibilitychange',refresh);window.removeEventListener('online',refresh)}
  },[])
  useEffect(()=>{setConfirmTest(false);newIntent('')},[browser.match,all])

  useEffect(() => {
    if (typeof navigator.serviceWorker?.addEventListener !== 'function') return
    const changed = (event: MessageEvent) => {
      if (event.data?.type !== 'PUSH_SUBSCRIPTION_CHANGED') return
      setDeviceError('')
      setDeviceNotice('This browser push subscription changed. Register this browser again to restore delivery.')
      setSubLoadKey(v=>v+1)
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
    setSubLoadKey(v=>v+1)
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
      const registration = (await browserRead(navigator.serviceWorker.getRegistration('/'))) as ServiceWorkerRegistration & {pushManager?: PushManager}
      if (!registration?.active || registration.waiting || registration.scope!==location.origin+'/' || !registration.pushManager) throw Error('Push setup needs the app service worker. Try again after the app shell update.')
      let subscription = await browserRead(registration.pushManager.getSubscription())
      if(subscription&&!keyMatches(subscription,subData.publicKey)){
        if(!window.confirm('Replace the local subscription on this browser? Other devices will keep their registrations.'))return
        if(!await subscription.unsubscribe())throw Error('Replacement failed. Check this browser’s site permission.')
        subscription=null
      }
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
      if(!keyMatches(subscription,subData.publicKey))throw Error('Cannot verify this browser’s signing identity. Check for a browser update.')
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
      setDeviceNotice('')
    } catch (err) {
      setDeviceError(err instanceof DOMException?'Registration failed. Check site permissions and tap Register this browser again.':err instanceof Error ? err.message : 'This browser could not be registered.')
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
      if (browser.match === id) {
        try{localStorage.removeItem(PUSH_ID_KEY)}catch{/* storage unavailable */}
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
    if(deviceBusy)return
    if(!all){
      setDeviceBusy('verify')
      const checked=await inspectBrowserPush(csrf,subData?.publicKey)
      setDeviceBusy('')
      if(!checked.match || checked.match!==browser.match){
        setBrowser(checked)
        setConfirmTest(false)
        setDeviceError('Registration changed. Recheck setup before testing.')
        return
      }
    }
    setProof(undefined)
    const intent=testIntent||crypto.randomUUID()
    newIntent(intent)
    const result = await postDevice(
      {action: 'test', confirm: true, intent, target:all?'all':browser.match},
      'Test notification queued for your devices. It will appear in your notification center.',
    )
    if (result) {
      setProof(result.test)
      newIntent('')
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
  const matched=activeDevices.find(d=>d.id===browser.match)
  const savedIssue=data?deliveryIssue(data.preferences):'Checking account settings'
  const canRegister = browser.kind === 'default' || browser.kind === 'granted' || browser.kind === 'subscribed'

  return (
    <section className="notificationsPage noticeSettings">
      <div className="noticeHead">
        <div>
          <p className="eyebrow">Workspace</p>
          <h1>Notification settings</h1>
          <p className="noticeIntro">
            Register each browser separately. Alert choices apply to all your devices.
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
          Stay signed in for delivery. Signing out revokes this device and cancels pending alerts across your account.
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
              {!matched&&<p className="noticeNote" aria-live="polite">{browser.message}</p>}
              {matched&&<><strong>This device · {matched.label} · Checked {formatTime(browser.checked||null)}</strong>
                <p>Device registered · regular alerts {savedIssue?'off':'enabled for selected events'}</p></>}
              {savedIssue&&<p>{savedIssue} · See Choose alerts below.</p>}
              <p>Last ordinary alert · {subData.ordinary||'Unknown'}</p>
              <Button type="button" onClick={()=>setSubLoadKey(v=>v+1)}>Recheck setup</Button>
              {subData.worker&&<details><summary>Worker health · {subData.worker.delayed?'Check workflow timer':subData.worker.status}</summary>
                <p>Last successful pass {formatTime(subData.worker.last)} · Earliest queued attempt {formatTime(subData.worker.oldest)}</p>
                {subData.worker.placeholder&&<p>The signing contact is a reserved placeholder. Configure a reachable VAPID contact on the server.</p>}</details>}
              {!matched && canRegister && subData.available && (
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
                          : browser.replace?'Replace subscription':'Register this browser'}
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
                Tests bypass category, priority and quiet-hour filters. Limit three per ten minutes.
              </p>
              {matched&&<label className="noticeCheck"><input type="radio" disabled={!!deviceBusy} checked={!all} onChange={()=>setAll(false)}/>Test this device · {matched.label}</label>}
              <label className="noticeCheck"><input type="radio" disabled={!!deviceBusy} checked={all} onChange={()=>setAll(true)}/>All my active devices ({activeDevices.length})</label>
              {proof&&<TestStatus key={proof.id} csrf={csrf} initial={proof}/>}
              <label className="noticeCheck">
                <input
                  type="checkbox"
                  disabled={!!deviceBusy||(!all&&!matched)}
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
                  disabled={deviceBusy !== '' || !confirmTest || (!all&&!matched) || activeDevices.length === 0 || !subData.available}
                  pending={deviceBusy==='test'} onClick={() => void sendTest()}
                >
                  Send test notification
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
          <h2>Choose alerts · all my devices</h2>
          <p>Select regular alerts to enable push for all categories and priorities, including escalation notices. Save to apply to future events. Quiet hours stay unchanged. Website renewals use Reminders and Overdue on the business calendar.</p>
          <Button type="button" onClick={()=>update(p=>({...p,push_enabled:true,escalations:true,
            categories:{task_ready:true,reminders:true,overdue:true,escalations:true,service_followups:true,correspondence:true},
            priorities:Object.fromEntries(priorityFields.map(([name])=>[name,true]))}))}>Select regular alerts</Button>
          {JSON.stringify(prefs)!==JSON.stringify(data.preferences)&&<strong>Unsaved changes · Save notification settings to apply on all devices.</strong>}
          {deliveryIssue(prefs)&&<p>{deliveryIssue(prefs)}</p>}
          {prefs.categories.escalations&&!prefs.escalations&&<p>Turn on Receive escalation notifications to include Work escalations.</p>}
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
