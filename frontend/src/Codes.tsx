import {useAdministrator} from './business'
import { useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import type qr from 'jsqr'
import { Button } from './Button'
import { customerLabel, customerSearch, RelationshipPicker, Select, type CustomerOption } from './Selection'
import { post, useTask, type Asset, type History } from './equipmentApi'
import { Timeline } from './Equipment'

type Match = {
  label?: string
  version: number
  purpose: string
  retired: boolean
  target: string
  url: string
  status: string
  history: History[]
}
function decode(jsQR: typeof qr, src: CanvasImageSource, width: number, height: number) {
  const canvas = document.createElement('canvas')
  const scale = Math.min(1, 1200 / Math.max(width, height))
  canvas.width = width * scale
  canvas.height = height * scale
  const ctx = canvas.getContext('2d')!
  ctx.drawImage(src, 0, 0, canvas.width, canvas.height)
  const image = ctx.getImageData(0, 0, canvas.width, canvas.height)
  return jsQR(image.data, image.width, image.height)?.data
}
export function Codes({
  csrf,
  a,
  customer,
  close,
}: {
  csrf: string
  a?: Asset
  customer?: CustomerOption
  close: () => void
}) {
  const [payload, set] = useState(''),
    [match, show] = useState<Match>(),
    [camera, start] = useState(false)
  const [target, switchTo] = useState(customer ? 'Customer' : 'Equipment')
  const [asset, pick] = useState<Asset | null>(a || null),
    [owner, choose] = useState<CustomerOption | null>(customer || null)
  const admin=useAdministrator()
  const [purpose, describe] = useState(''),
    [reason, explain] = useState(''),
    [confirmed, confirm] = useState(false)
  const [saved, notice] = useState('')
  const video = useRef<HTMLVideoElement>(null)
  const { error, fail, busy, run } = useTask()
  const customers = useMemo(() => customerSearch(csrf), [csrf])
  const equipment = useMemo(
    () => (q: string, page: number, signal: AbortSignal) =>
      post<{ items: Asset[]; count: number }>(csrf, { action: 'list', q, page }, signal),
    [csrf],
  )
  function change(value: string) {
    set(value)
    show(undefined)
    confirm(false)
    notice('')
    fail('')
    explain('')
  }
  useEffect(() => {
    if (!camera) return
    let stopped = false,
      stream: MediaStream | undefined,
      timer: number
    async function scan() {
      try {
        if (!navigator.mediaDevices?.getUserMedia) {
          fail('Camera is not available in this browser. Choose an image or enter the QR value.')
          start(false)
          return
        }
        const { default: jsQR } = await import('jsqr')
        if (stopped) return
        const media = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: { ideal: 'environment' } },
          audio: false,
        })
        if (stopped) {
          media.getTracks().forEach((t) => t.stop())
          return
        }
        stream = media
        const v = video.current!
        v.srcObject = media
        await v.play()
        if (stopped) return
        timer = window.setInterval(() => {
          if (v.readyState < 2) return
          const value = decode(jsQR, v, v.videoWidth, v.videoHeight)
          if (value) {
            change(value)
            start(false)
          }
        }, 350)
      } catch (error) {
        if (!stopped) {
          const name = error instanceof DOMException ? error.name : ''
          fail(
            name === 'NotAllowedError' || name === 'SecurityError'
              ? 'Camera permission was denied. Allow camera access in your browser, or choose an image or enter the QR value.'
              : name === 'NotFoundError' || name === 'OverconstrainedError'
                ? 'No camera was found. Choose an image or enter the QR value.'
                : 'Camera unavailable. Choose an image or enter the QR value.',
          )
          start(false)
        }
      }
    }
    scan()
    return () => {
      stopped = true
      clearInterval(timer)
      stream?.getTracks().forEach((t) => t.stop())
    }
  }, [camera])
  function save(action: string) {
    run(async () => {
      await post(csrf, {
        action,
        payload,
        purpose,
        reason,
        confirmed,
        version: match?.version,
        label: match?.label,
        customer: target === 'Customer' ? owner?.id : null,
        asset: target === 'Equipment' ? asset?.id : null,
      })
      change('')
      describe('')
      notice('QR history saved.')
    })
  }
  return (
    <div className="panel eqForm qrField" data-found={!!match?.version}>
      <div className="eqRow">
        <h2>QR identification</h2>
        <Button onClick={close}>Done</Button>
      </div>
      <p>External labels only. Scanned text stays here. Links never open automatically.</p>
      <p>Lookup needs a connection. This screen does not save offline field drafts.</p>
      {camera && <div className="readerFrame"><video ref={video} muted playsInline /></div>}
      <div className="eqRow">
        <Button onClick={() => start(!camera)}>{camera ? 'Stop camera' : 'Use camera'}</Button>
        <label>
          Import QR image
          <input
            disabled={busy || camera}
            type="file"
            accept="image/png,image/jpeg,image/webp"
            onChange={(e) => {
              const f = e.target.files?.[0]
              e.target.value = ''
              if (f)
                run(async () => {
                  change('')
                  if (f.size > 12000000 || !['image/png', 'image/webp', 'image/jpeg'].includes(f.type))
                    throw Error('Use a PNG, JPEG or WebP up to 12 MB.')
                  const img = await createImageBitmap(f)
                  try {
                    const value = decode((await import('jsqr')).default, img, img.width, img.height)
                    if (!value) throw Error('No readable QR code.')
                    change(value)
                  } finally {
                    img.close()
                  }
                })
            }}
          />
        </label>
      </div>
      <label>
        QR value
        <textarea aria-label="QR value"
          disabled={busy || camera}
          autoComplete="off"
          spellCheck={false}
          maxLength={512}
          value={payload}
          onChange={(e) => change(e.target.value)}
        />
      </label>
      <Button
        pending={busy} disabled={camera || !payload}
        onClick={() =>
          run(async () => {
            confirm(false)
            show(await post<Match>(csrf, { action: 'lookup', payload }))
          })
        }
      >
        Check code
      </Button>
      {saved && <p role="status">{saved}</p>}
      {match && (
        <>
          {match.version ? (
            <>
              <h3>
                {match.retired ? 'Retired' : 'Already assigned'} · {match.purpose}
              </h3>
              <Link to={match.url}>{match.target}</Link>
              <strong className="joStatus" data-status={match.status}>
                {match.status}
              </strong>
              <Timeline items={match.history} />
              <label>
                Reason for change
                <input
                  value={reason}
                  onChange={(e) => {
                    explain(e.target.value)
                    confirm(false)
                  }}
                />
              </label>
            </>
          ) : (
            <p>Available for assignment</p>
          )}
          <label>
            Assign to
            <Select
              value={target}
              onChange={(e) => {
                switchTo(e.target.value)
                confirm(false)
              }}
            >
              <option>Equipment</option>
              <option>Customer</option>
            </Select>
          </label>
          {target === 'Customer' ? (
            <RelationshipPicker
              search={customers}
              selected={owner}
              onSelect={(x) => {
                choose(x)
                confirm(false)
              }}
              label="Find customer"
              hint="Customer name"
              render={customerLabel}
            />
          ) : (
            <RelationshipPicker
              search={equipment}
              selected={asset}
              onSelect={(x) => {
                pick(x)
                confirm(false)
              }}
              label="Find equipment"
              hint="Equipment name"
              render={(x) => (
                <>
                  <span>
                    {x.name}
                    <small>
                      {x.customer.name} · {x.code} · {x.site}
                    </small>
                  </span>
                  <b className="joStatus" data-status={x.customer.status}>
                    {x.customer.status}
                  </b>
                </>
              )}
            />
          )}
          <label>
            Label purpose
            <input
              value={purpose}
              onChange={(e) => {
                describe(e.target.value)
                confirm(false)
              }}
            />
          </label>
          <label>
            <input type="checkbox" checked={confirmed} onChange={() => confirm(!confirmed)} /> I reviewed this code
            and its assignment
          </label>
          <div className="eqRow">
            <Button
              variant="primary"
              disabled={
                !confirmed ||
                busy ||
                !purpose ||
                !(target === 'Customer' ? owner : asset) ||
                (!!match.version && !admin && !reason.trim())
              }
              onClick={() => save('assign')}
            >
              {match.version ? 'Reassign code' : 'Assign code'}
            </Button>
            {!!match.version && !match.retired && (
              <Button disabled={!confirmed || busy || (!admin && !reason.trim())} onClick={() => save('retireCode')}>
                Retire code
              </Button>
            )}
          </div>
        </>
      )}
      {error && <p role="alert">{error}</p>}
    </div>
  )
}
