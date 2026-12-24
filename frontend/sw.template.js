/* Jasper One static shell service worker. Generated at build time. */
const VERSION = '__VERSION__'
const SHELL = 'jasper-shell-' + VERSION
const PRECACHE = __PRECACHE__
const STATIC_PREFIXES = ['/assets/', '/icons/']

self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(SHELL)
      .then(cache => cache.addAll(PRECACHE.map(url => new Request(url, {cache: 'reload'}))))
  )
})

self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys()
      .then(keys => Promise.all(
        keys.filter(key => key.startsWith('jasper-shell-') && key !== SHELL)
          .map(key => caches.delete(key))
      ))
      .then(() => self.clients.claim())
  )
})

function allowedStatic(path) {
  if (path === '/index.html' || path === '/manifest.webmanifest') return true
  return STATIC_PREFIXES.some(prefix => path.startsWith(prefix))
}

self.addEventListener('fetch', event => {
  const request = event.request
  if (request.method !== 'GET') return
  let url
  try { url = new URL(request.url) } catch { return }
  if (url.origin !== self.location.origin) return
  if (url.pathname === '/sw.js') return
  if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/oauth/')) return
  if (url.pathname.startsWith('/admin') || url.pathname.startsWith('/system')) return
  if (/\/(download|thumb|preview)(\/|$)/.test(url.pathname)) return
  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request).catch(() => caches.match('/index.html'))
    )
    return
  }
  if (url.search || !allowedStatic(url.pathname)) return
  if (request.destination === 'document') return
  event.respondWith(
    caches.match(request).then(cached => {
      if (cached) return cached
      return fetch(request).then(response => {
        if (response.ok && (PRECACHE.includes(url.pathname) || allowedStatic(url.pathname))) {
          const copy = response.clone()
          caches.open(SHELL).then(cache => cache.put(url.pathname, copy)).catch(() => {})
        }
        return response
      })
    })
  )
})

self.addEventListener('message', event => {
  if (event.data && event.data.type === 'SKIP_WAITING') {
    self.skipWaiting()
  }
})

self.addEventListener('push', event => {
  let payload = {}
  try { payload = event.data ? event.data.json() : {} } catch { payload = {} }
  const kinds = {
    task_ready: 'Task ready',
    reminder: 'Reminder',
    overdue: 'Overdue',
    work_escalated: 'Work escalated',
    service_followup: 'Service follow-up',
    test: 'Test notification',
  }
  const title = kinds[payload.kind] || 'Jasper One'
  const id = typeof payload.id === 'string' && /^[0-9a-f-]{36}$/i.test(payload.id) ? payload.id : ''
  event.waitUntil(
    self.registration.showNotification(title, {
      body: id ? 'Open Jasper One to review this notification.' : 'Open Jasper One to review your notifications.',
      tag: id ? 'jasper-notice-' + id : 'jasper-notice',
      renotify: false,
      icon: '/icons/icon-192.png',
      badge: '/icons/icon-192.png',
      data: {id},
    })
  )
})

self.addEventListener('notificationclick', event => {
  event.notification.close()
  const id = event.notification.data && event.notification.data.id
  const target = id ? '/notifications?focus=' + encodeURIComponent(id) : '/notifications'
  const url = new URL(target, self.location.origin).href
  event.waitUntil((async () => {
    const windows = await self.clients.matchAll({type: 'window', includeUncontrolled: true})
    for (const client of windows) {
      try {
        if (new URL(client.url).origin !== self.location.origin) continue
        await client.focus()
        if ('navigate' in client) await client.navigate(url)
        else client.postMessage({type: 'FOCUS_NOTIFICATION', id})
        return
      } catch {}
    }
    await self.clients.openWindow(url)
  })())
})

self.addEventListener('pushsubscriptionchange', event => {
  event.waitUntil((async () => {
    const windows = await self.clients.matchAll({type: 'window', includeUncontrolled: true})
    for (const client of windows) {
      client.postMessage({type: 'PUSH_SUBSCRIPTION_CHANGED'})
    }
  })())
})
