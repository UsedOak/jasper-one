import {useState} from 'react'
import {Button} from './Button'
import {Share2} from 'lucide-react'

export function ShareButton({path, reference}: {path: string; reference: string}) {
  const [status, setStatus] = useState('')
  const [busy,setBusy]=useState(false)
  async function share() {
    setStatus('')
    if (!path.startsWith('/') || path.startsWith('//')) return
    const url = new URL(path, location.origin).href
    setBusy(true)
    try {
      if (navigator.share) {
        await navigator.share({title: `Jasper One · ${reference}`, url})
        return
      }
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(url)
        setStatus('Internal link copied.')
        return
      }
      setStatus('Share unavailable. Copy the address from your browser.')
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') return
      setStatus('Share unavailable. Copy the address from your browser.')
    }finally{setBusy(false)}
  }
  return <span className="shareControl">
    <Button pending={busy} type="button" onClick={() => void share()} aria-label="Share internal link"><Share2/> Share</Button>
    {status && <small role="status">{status}</small>}
  </span>
}
