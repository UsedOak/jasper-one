import {useEffect, useRef, useState} from 'react'
import {Button} from './Button'
import {Download, RefreshCw} from 'lucide-react'

type InstallPrompt = Event & {
  prompt: () => Promise<void>
  userChoice: Promise<{outcome: 'accepted' | 'dismissed'}>
}

let deferredInstall: InstallPrompt | null = null
const INSTALL_EVENT = 'jasper-install-change'

if (typeof window !== 'undefined') {
  window.addEventListener('beforeinstallprompt', event => {
    event.preventDefault()
    deferredInstall = event as InstallPrompt
    window.dispatchEvent(new Event(INSTALL_EVENT))
  })
  window.addEventListener('appinstalled', () => {
    deferredInstall = null
    window.dispatchEvent(new Event(INSTALL_EVENT))
  })
}

export function useInstallPrompt() {
  const [available, setAvailable] = useState(!!deferredInstall)
  useEffect(() => {
    const sync = () => setAvailable(!!deferredInstall)
    window.addEventListener(INSTALL_EVENT, sync)
    return () => window.removeEventListener(INSTALL_EVENT, sync)
  }, [])
  async function install() {
    if (!deferredInstall) return
    const prompt = deferredInstall
    deferredInstall = null
    setAvailable(false)
    window.dispatchEvent(new Event(INSTALL_EVENT))
    try {
      await prompt.prompt()
      await prompt.userChoice
    } catch {}
  }
  return {available, install}
}

export function installAdvice() {
  const ua = navigator.userAgent
  const ios = /iPad|iPhone|iPod/.test(ua)
    || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)
  return ios
    ? 'On iPhone or iPad, open the Share menu and choose Add to Home Screen.'
    : 'Open your browser menu and choose Install app or Add to Home Screen.'
}

export function InstallPanel() {
  const {available, install} = useInstallPrompt()
  return <section className="panel installPanel" aria-labelledby="install-title">
    <h2 id="install-title">Install Jasper One</h2>
    {available
      ? <Button onClick={() => void install()}><Download/> Install app</Button>
      : <p>{installAdvice()}</p>}
    <p>Installation needs a trusted HTTPS connection. Offline field drafts stay on this device until synced or signed out.</p>
  </section>
}

export function usePwaUpdate() {
  const [waiting, setWaiting] = useState<ServiceWorkerRegistration | null>(null)
  const [reloading, setReloading] = useState(false)
  const reloadingRef = useRef(false)
  useEffect(() => {
    if (typeof navigator === 'undefined' || !navigator.serviceWorker?.register
      || typeof navigator.serviceWorker.addEventListener !== 'function'
      || !window.isSecureContext) return
    let registration: ServiceWorkerRegistration | undefined
    let active = true
    const check = () => {
      if (!active || !registration) return
      if (registration.waiting && navigator.serviceWorker.controller) setWaiting(registration)
    }
    let controlled = !!navigator.serviceWorker.controller
    const onController = () => {
      // A sibling tab can activate the worker. Keep this tab's draft until explicit reload.
      if (controlled && registration) setWaiting(registration)
      controlled = true
      if (reloadingRef.current) {
        reloadingRef.current = false
        setReloading(false)
        window.location.reload()
      }
    }
    navigator.serviceWorker.addEventListener('controllerchange', onController)
    navigator.serviceWorker.register('/sw.js', {scope: '/'}).then(result => {
      if (!active) return
      registration = result
      check()
      result.addEventListener('updatefound', () => {
        const worker = result.installing
        if (!worker) return
        worker.addEventListener('statechange', () => {
          if (worker.state === 'installed') check()
        })
      })
    }).catch(() => {})
    const onVisible = () => {
      if (document.visibilityState === 'visible') void registration?.update().catch(() => {})
    }
    document.addEventListener('visibilitychange', onVisible)
    return () => {
      active = false
      navigator.serviceWorker.removeEventListener('controllerchange', onController)
      document.removeEventListener('visibilitychange', onVisible)
    }
  }, [])
  function apply() {
    if (!waiting || reloadingRef.current) return
    if (!waiting.waiting) {
      window.location.reload()
      return
    }
    reloadingRef.current = true
    setReloading(true)
    waiting.waiting.postMessage({type: 'SKIP_WAITING'})
  }
  return {waiting: !!waiting, apply, reloading}
}

export function PwaUpdateNotice({waiting, apply, reloading}: {
  waiting: boolean
  apply: () => void
  reloading: boolean
}) {
  if (!waiting) return null
  return <div className="pwaNotice" role="status">
    <span>Update ready. Save your work before reloading.</span>
    <Button onClick={apply} disabled={reloading}><RefreshCw/> {reloading ? 'Reloading…' : 'Reload to update'}</Button>
  </div>
}

type BadgeNavigator = Navigator & {
  setAppBadge?: (count?: number) => Promise<void>
  clearAppBadge?: () => Promise<void>
}

export function setAppBadge(count: number) {
  const nav = navigator as BadgeNavigator
  try {
    if (count > 0) void nav.setAppBadge?.(count).catch(() => {})
    else void nav.clearAppBadge?.().catch(() => {})
  } catch {}
}

export function clearAppBadge() {
  setAppBadge(0)
}
