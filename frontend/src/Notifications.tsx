import {motion} from 'motion/react'
import {Tile,Cover} from './Identity'
import {useRemembered} from './Navigation'
import {useEffect, useRef, useState} from 'react'
import {Link, useSearchParams} from 'react-router-dom'
import {X} from 'lucide-react'
import {Button} from './Button'
import './notifications.css'

type NoticeNext = {label: string; url: string; blocked: boolean; reason: string}
type NoticeDevice = {
  label: string
  status: string
  statusLabel: string
  failure: string
  failureLabel: string
  guidance: string
}
type NoticeDelivery = {summary: string; devices: NoticeDevice[]}
type Notice = {
  id: string
  kind: string
  kindLabel: string
  priority: string
  subject: string
  reference: string
  sourceType: string
  sourceId: string
  created: string
  read: boolean
  readAt: string | null
  dismissed: boolean
  dismissedAt: string | null
  resolved: boolean
  resolvedAt: string | null
  resolution: string
  resolutionLabel: string
  state: string
  timing: string
  urgency: string
  reason: string
  nextAction: NoticeNext | null
  version: number
  delivery: NoticeDelivery
}
type NoticeCounts = {
  open: number
  unread: number
  all: number
  resolved: number
  dismissed: number
}
type NoticeList = {
  items: Notice[]
  page: number
  pages: number
  total: number
  more: boolean
  counts: NoticeCounts
  view: string
}

const views = [
  ['open', 'Open'],
  ['unread', 'Unread'],
  ['all', 'All'],
  ['resolved', 'Resolved'],
  ['dismissed', 'Dismissed'],
]
const priorities = ['Critical', 'High', 'Standard', 'Informational']
const kinds = [
  ['task_ready', 'Task ready'],
  ['reminder', 'Reminder'],
  ['overdue', 'Overdue'],
  ['work_escalated', 'Work escalated'],
  ['correspondence', 'New correspondence'],
  ['service_followup', 'Service follow-up'],
  ['vault_expiry', 'Credential expiry'],
]

function stateText(notice: Notice) {
  return [
    notice.read ? 'Read' : 'Unread',
    notice.dismissed ? 'Dismissed' : '',
    notice.resolved ? 'Resolved' : '',
  ]
    .filter(Boolean)
    .join(' · ')
}

function noticeFacts(notice: Notice) {
  const parts = [
    ...notice.urgency.split(' · '),
    notice.timing || notice.state,
  ]
    .map((part) => part.trim())
    .filter(Boolean)
  return [...new Set(parts)].join(' · ')
}

function emptyText(view: string, filtered: boolean) {
  if (filtered) return 'No notifications match these filters.'
  if (view === 'unread') return 'No unread notifications.'
  if (view === 'resolved') return 'No resolved notifications.'
  if (view === 'dismissed') return 'No dismissed notifications.'
  if (view === 'all') return 'No notifications yet.'
  return 'No open notifications. New work alerts and reminders appear here.'
}

export function Notifications({
  csrf,
  onChanged,
}: {
  csrf: string
  onChanged?: () => void
}) {
  const [searchParams, setSearchParams] = useSearchParams()
  const focusParam = searchParams.get('focus') || ''
  const focusId = /^[0-9a-f-]{36}$/i.test(focusParam) ? focusParam : ''
  const [term, setTerm] = useRemembered('inbox.term','')
  const [q, setQ] = useState(term.trim())
  const [focusFilter,highlight]=useState('')
  const [view, setView] = useRemembered('inbox.view','open')
  const [priority, setPriority] = useRemembered('inbox.priority','')
  const [kind, setKind] = useRemembered('inbox.kind','')
  const [page, setPage] = useRemembered('inbox.page',1)
  const [data, setData] = useState<NoticeList | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [busy, setBusy] = useState(false)
  const [refresh, setRefresh] = useState(0)
  const [selected, setSelected] = useState<Notice | null>(null)
  const dialog = useRef<HTMLDialogElement>(null)
  const opener = useRef<HTMLElement | null>(null)
  const reading = useRef<string | null>(null)
  const openedFocus = useRef<string | null>(null)

  useEffect(() => {
    const timer = setTimeout(() => setQ(term.trim()), 180)
    return () => clearTimeout(timer)
  }, [term])



  useEffect(() => {
    const controller = new AbortController()
    const params = new URLSearchParams()
    if (q) params.set('q', q)
    params.set('view', view)
    if (priority) params.set('priority', priority)
    if (kind) params.set('kind', kind)
    params.set('page', String(page))
    if (focusId) params.set('focus', focusId)
    setLoading(true)
    setError('')
    fetch('/api/notifications?' + params.toString(), {
      cache: 'no-store',
      signal: controller.signal,
    })
      .then(async (res) => {
        if (!res.ok) {
          const body = await res.json().catch(() => null)
          throw Error(
            typeof body?.detail === 'string'
              ? body.detail
              : 'Notifications unavailable. Check your connection and try again.',
          )
        }
        return res.json() as Promise<NoticeList>
      })
      .then((result) => {
        if (!controller.signal.aborted) setData(result)
      })
      .catch((err) => {
        if (controller.signal.aborted) return
        setError(err instanceof Error ? err.message : 'Notifications unavailable.')
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false)
      })
    return () => controller.abort()
  }, [q, view, priority, kind, page, refresh, focusId])

  useEffect(() => {
    if (!focusId) {
      openedFocus.current = null
      return
    }
    if (!data) return
    const focused = data.items.find(item => item.id === focusId)
    if (focused && openedFocus.current !== focusId) {
      openedFocus.current = focusId
      opener.current = null
      setActionError('')
      setSelected(focused)
      if (!dialog.current?.open) dialog.current?.showModal()
    }
  }, [focusId, data])

  async function act(body: object): Promise<Notice> {
    const res = await fetch('/api/notifications', {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrf},
      body: JSON.stringify(body),
      cache: 'no-store',
      signal: AbortSignal.timeout(12000),
    })
    const payload = await res.json().catch(() => null)
    if (!res.ok) {
      if (res.status === 409) setRefresh((value) => value + 1)
      throw Error(
        typeof payload?.detail === 'string'
          ? payload.detail
          : 'Notification could not be updated. Reload and try again.',
      )
    }
    return payload as Notice
  }

  function changed() {
    setRefresh((value) => value + 1)
    onChanged?.()
  }

  async function markRead(notice: Notice) {
    if (notice.read || busy || reading.current === notice.id) return
    reading.current = notice.id
    setBusy(true)
    setActionError('')
    try {
      const updated = await act({
        action: 'read',
        id: notice.id,
        version: notice.version,
      })
      setSelected((current) => (current?.id === updated.id ? updated : current))
      changed()
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : 'Notification could not be marked read.',
      )
    } finally {
      reading.current = null
      setBusy(false)
    }
  }

  async function rowAction(notice: Notice, action: 'dismiss' | 'restore') {
    if (busy) return
    setBusy(true)
    setActionError('')
    try {
      const updated = await act({
        action,
        id: notice.id,
        version: notice.version,
      })
      setSelected((current) => (current?.id === updated.id ? updated : current))
      changed()
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : 'Notification could not be updated.',
      )
    } finally {
      setBusy(false)
    }
  }

  async function readAll() {
    if (busy) return
    setBusy(true)
    setActionError('')
    try {
      await act({action: 'read_all'})
      changed()
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Read all failed.')
    } finally {
      setBusy(false)
    }
  }

  function openDetail(notice: Notice, trigger: HTMLElement | null) {
    opener.current = trigger
    setActionError('')
    setSelected(notice)
    dialog.current?.showModal()
  }

  function closed() {
    const trigger = opener.current
    setSelected(null)
    setActionError('')
    setBusy(false)
    if (focusId) {
      setSearchParams((current) => {
        const next = new URLSearchParams(current)
        next.delete('focus')
        return next
      }, {replace: true})
    }
    if (trigger?.isConnected) {
      trigger.focus()
    } else {
      requestAnimationFrame(() => document.getElementById('main-content')?.focus())
    }
  }

  useEffect(() => {
    if (selected && !selected.read) void markRead(selected)
    // Opening a detail marks read only after the authenticated request succeeds.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selected?.id])

  const filtered = Boolean(q || priority || kind)

  return (
    <section className="notificationsPage">
      <div className="noticeHead">
        <div>
          <p className="eyebrow">Workspace</p>
          <h1 className="moduleHead"><Tile of="/notifications" size={43}/><span>Notifications</span></h1>
          <p className="noticeIntro">
            Reading or dismissing a notification does not close work.
          </p>
        </div>
        <div className="noticeHeadActions">
          <Link className="noticeSettingsLink" to="/notifications/settings">
            Notification settings
          </Link>
          <Button
            type="button"
            onClick={() => void readAll()}
            disabled={busy || !data || data.counts.unread === 0}
          >
            Read all
          </Button>
        </div>
      </div>

      <div className="noticeFilters">
        <label onFocus={()=>highlight('Search notifications')}>
          {focusFilter==='Search notifications'&&<motion.span aria-hidden className="track" layoutId="noticeFilter"/>}
          Search notifications
          <input
            type="search"
            value={term}
            maxLength={160}
            placeholder="Subject, reference, kind"
            onChange={event=>{setPage(1);setTerm(event.target.value)}}
          />
        </label>
        <label onFocus={()=>highlight('View')}>
          {focusFilter==='View'&&<motion.span aria-hidden className="track" layoutId="noticeFilter"/>}
          View
          <select value={view} onChange={event=>{setPage(1);setView(event.target.value)}}>
            {views.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label onFocus={()=>highlight('Priority')}>
          {focusFilter==='Priority'&&<motion.span aria-hidden className="track" layoutId="noticeFilter"/>}
          Priority
          <select value={priority} onChange={event=>{setPage(1);setPriority(event.target.value)}}>
            <option value="">All priorities</option>
            {priorities.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
        </label>
        <label onFocus={()=>highlight('Kind')}>
          {focusFilter==='Kind'&&<motion.span aria-hidden className="track" layoutId="noticeFilter"/>}
          Kind
          <select value={kind} onChange={event=>{setPage(1);setKind(event.target.value)}}>
            <option value="">All kinds</option>
            {kinds.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
      </div>

      {actionError && (
        <p role="alert" className="noticeActionError">
          {actionError}
        </p>
      )}

      {error ? (
        <p role="alert" className="noticeError">
          {error}{' '}
          <Button type="button" onClick={() => setRefresh((value) => value + 1)}>
            Retry
          </Button>
        </p>
      ) : loading && !data ? (
        <p role="status">Loading notifications…</p>
      ) : data ? (
        <>
          <p role="status" className="noticeCounts">
            {data.total} notification{data.total === 1 ? '' : 's'} · {data.counts.unread} unread ·{' '}
            {data.counts.open} open · {data.counts.resolved} resolved · {data.counts.dismissed}{' '}
            dismissed
          </p>
          {data.items.length === 0 ? (
            <div className="noticeSky">{!focusId&&<Cover scene="sea"/>}<p className="noticeEmpty">{focusId ? 'Notification unavailable for this account.' : emptyText(view, filtered)}</p></div>
          ) : (
            <div className="noticeList">
              {data.items.map((notice) => (
                <article
                  key={notice.id}
                  className={'noticeRow' + (notice.read ? ' isRead' : '')}
                >
                  <button
                    type="button"
                    className="noticeOpen"
                    onClick={(event) => openDetail(notice, event.currentTarget)}
                    aria-label={'Open notification: ' + notice.subject}
                  >
                    <strong className="moduleHead"><Tile of={notice.nextAction?.url||'/notifications'} size={30}/>{notice.subject}</strong>
                    <small>
                      {notice.reference || 'No reference'} · {notice.kindLabel} · {notice.priority}{' '}
                      priority
                    </small>
                    <span className="noticeMeta">
                      <span className="noticeTag">{notice.read ? 'Read' : 'Unread'}</span>
                      {notice.dismissed && <span className="noticeTag">Dismissed</span>}
                      {notice.resolved && <span className="noticeTag">Resolved</span>}
                      <span>{noticeFacts(notice)}</span>
                    </span>
                    {notice.resolutionLabel && (
                      <small>Resolution: {notice.resolutionLabel}</small>
                    )}
                    {(!notice.read || notice.delivery.devices.some(device => device.failure)) &&
                      <small>Delivery: {notice.delivery.summary}</small>}
                    {notice.nextAction?.blocked && (
                      <small className="noticeBlocked">
                        {notice.nextAction.reason || notice.reason || 'No permitted action.'}
                      </small>
                    )}
                  </button>
                  <div className="noticeActions">
                    {!notice.read && (
                      <Button
                        type="button"
                        disabled={busy}
                        onClick={() => void markRead(notice)}
                      >
                        Mark read
                      </Button>
                    )}
                    {notice.dismissed ? (
                      <Button
                        type="button"
                        disabled={busy}
                        onClick={() => void rowAction(notice, 'restore')}
                      >
                        Restore
                      </Button>
                    ) : (
                      !notice.resolved && (
                        <Button
                          type="button"
                          disabled={busy}
                          onClick={() => void rowAction(notice, 'dismiss')}
                        >
                          Dismiss
                        </Button>
                      )
                    )}
                    {!notice.resolved && notice.nextAction?.url && (
                      <Link
                        to={notice.nextAction.url}
                        onClick={() => {
                          if (!notice.read) void markRead(notice)
                        }}
                      >
                        {notice.nextAction.label}
                      </Link>
                    )}
                  </div>
                </article>
              ))}
            </div>
          )}
          {data.pages > 1 && (
            <div className="noticePager">
              <Button
                type="button"
                disabled={page <= 1 || loading}
                onClick={() => setPage((value) => Math.max(1, value - 1))}
              >
                Previous page
              </Button>
              <span>
                Page {data.page} of {data.pages}
              </span>
              <Button
                type="button"
                disabled={!data.more || loading}
                onClick={() => setPage((value) => value + 1)}
              >
                Next page
              </Button>
            </div>
          )}
        </>
      ) : null}

      <dialog
        ref={dialog}
        className="noticeDialog"
        aria-label="Notification detail"
        onClose={closed}
      >
        {selected && (
          <div className="noticeDetail">
            <header>
              <div>
                <p className="eyebrow">Notification detail</p>
                <h2>{selected.subject}</h2>
              </div>
              <Button
                type="button"
                aria-label="Close notification detail"
                onClick={() => dialog.current?.close()}
              >
                <X />
              </Button>
            </header>
            <p className="noticeDetailMeta">
              {selected.reference || 'No reference'} · {selected.kindLabel} · {selected.priority}{' '}
              priority
            </p>
            <dl>
              <div>
                <dt>Personal state</dt>
                <dd>{stateText(selected)}</dd>
              </div>
              <div>
                <dt>Source</dt>
                <dd>{noticeFacts(selected) || 'Unavailable'}</dd>
              </div>
              {selected.resolved && (
                <div>
                  <dt>Resolution</dt>
                  <dd>{selected.resolutionLabel || 'Resolved'}</dd>
                </div>
              )}
              <div>
                <dt>Delivery</dt>
                <dd>{selected.delivery.summary}</dd>
              </div>
            </dl>
            <div className="noticeDetailActions">
              {!selected.read && (
                <Button
                  type="button"
                  disabled={busy}
                  onClick={() => void markRead(selected)}
                >
                  Mark read
                </Button>
              )}
              {selected.dismissed ? (
                <Button
                  type="button"
                  disabled={busy}
                  onClick={() => void rowAction(selected, 'restore')}
                >
                  Restore
                </Button>
              ) : (
                !selected.resolved && (
                  <Button
                    type="button"
                    disabled={busy}
                    onClick={() => void rowAction(selected, 'dismiss')}
                  >
                    Dismiss
                  </Button>
                )
              )}
            </div>
            {actionError && <p role="alert">{actionError}</p>}
            {!selected.resolved && selected.nextAction?.url ? (
              <Link
                className="noticeSource"
                to={selected.nextAction.url}
                onClick={() => {
                  if (!selected.read) void markRead(selected)
                }}
              >
                {selected.nextAction.label}
              </Link>
            ) : (
              <p className="noticeBlocked">
                {selected.nextAction?.reason ||
                  selected.reason ||
                  'No permitted action is available.'}
              </p>
            )}
            <section className="noticeDelivery">
              <h3>Device delivery</h3>
              <p>
                {selected.delivery.summary}. Sent means the push service accepted the message. It
                does not prove the device showed it.
              </p>
              {selected.delivery.devices.length === 0 ? (
                <p>No push devices are registered for this account. The in-app center keeps this notice.</p>
              ) : (
                <ul className="noticeDevices">
                  {selected.delivery.devices.map((device) => (
                    <li key={device.label + device.status}>
                      <b>{device.label}</b>
                      <span>
                        {device.statusLabel}
                        {device.failureLabel ? ' · ' + device.failureLabel : ''}
                      </span>
                      <small>{device.guidance}</small>
                    </li>
                  ))}
                </ul>
              )}
            </section>
            <p className="noticeNote">
              Read and Dismissed do not close work. Resolved comes from the source record closing or
              the condition ending.
            </p>
          </div>
        )}
      </dialog>
    </section>
  )
}

