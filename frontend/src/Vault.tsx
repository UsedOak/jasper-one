import { useEffect, useRef, useState } from 'react'
import { Button } from './Button'
import { post, useTask, blocked, when, type Asset } from './equipmentApi'

type Revision = {
  projects: string[]
  id: string
  revision: number
  at: string
  filename: string
  compatibility: string
  notes: string
  owner: string
  site: string
  sha256: string
  size: number
  actor: string
}
type Comparison = { identical: boolean; bytesChanged: number; removed?: number; added?: number }
export function Vault({
  csrf,
  a,
  close,
  project,
}: {
  project?: { id: string; version: number }
  csrf: string
  a: Asset
  close: () => void
}) {
  const [items, show] = useState<Revision[]>(),
    [diff, result] = useState<Comparison>(),
    [end, until] = useState(0)
  const [pv, bump] = useState(project?.version || 0)
  const [version, update] = useState(a.version)
  const { busy, error, run, fail } = useTask()
  const expires = useRef(0)
  function call<T>(action: string, extra: object = {}) {
    return post<T>(csrf, { action, id: a.id, ...extra }, undefined, true)
  }
  function reset() {
    expires.current = 0
    until(0)
    show(undefined)
    result(undefined)
  }
  useEffect(() => {
    if (!end) return
    const timer = setTimeout(
      () => {
        reset()
        fail('Vault locked. Verify your password again.')
      },
      Math.max(0, end - Date.now()),
    )
    return () => clearTimeout(timer)
  }, [end])
  async function history() {
    const r = await call<{ items: Revision[] }>('history')
    if (Date.now() < expires.current) show(r.items)
  }
  return (
    <div className="eqForm panel">
      <div className="eqRow">
        <h2>Configuration vault · {a.name}</h2>
        <Button
          disabled={busy}
          onClick={() =>
            run(async () => {
              if (end) await call('lock')
              reset()
              close()
            })
          }
        >
          Close vault
        </Button>
      </div>
      <p>
        Encrypted vendor files · Development samples only. Restore manually with vendor tools. Downloads are
        decrypted.
      </p>
      {!items ? (
        <form
          onSubmit={(e) => {
            e.preventDefault()
            const form = e.currentTarget
            run(async () => {
              const password = new FormData(form).get('password')
              form.reset()
              const { seconds } = await call<{ seconds: number }>('unlock', { password })
              expires.current = Date.now() + seconds * 1000
              until(expires.current)
              await history()
            })
          }}
        >
          <label>
            Confirm password
            <input required type="password" name="password" autoComplete="current-password" />
          </label>
          <Button disabled={busy} variant="primary">
            Unlock for 3 minutes
          </Button>
        </form>
      ) : (
        <>
          {!a.retired && !blocked(a.customer) && (
            <form
              onSubmit={(e) => {
                e.preventDefault()
                const form = e.currentTarget
                run(async () => {
                  const d = new FormData(form),
                    file = d.get('file') as File
                  if (!file.size || file.size > 8388608) throw Error('Choose a file up to 8 MiB.')
                  const bytes = new Uint8Array(await file.arrayBuffer())
                  let data = ''
                  for (let i = 0; i < bytes.length; i += 16384)
                    data += String.fromCharCode(...bytes.subarray(i, i + 16384))
                  const r = await call<{ version: number }>('upload', {
                    content: btoa(data),
                    filename: file.name,
                    notes: d.get('notes'),
                    compatibility: d.get('compatibility'),
                    version,
                  })
                  update(r.version)
                  form.reset()
                  result(undefined)
                  await history()
                })
              }}
            >
              <label>
                Vendor backup · 8 MiB maximum
                <input type="file" required name="file" />
              </label>
              <label>
                Compatibility
                <input name="compatibility" required placeholder="Model and firmware or app version" />
              </label>
              <label>
                Revision notes
                <textarea name="notes" required />
              </label>
              <Button disabled={busy} variant="primary">
                Encrypt & save revision
              </Button>
            </form>
          )}
          {diff && (
            <p role="status">
              {diff.identical ? 'Identical' : 'Different'} · Current minus selected · {diff.bytesChanged}{' '}
              bytes
              {diff.removed != null
                ? ' · ' + diff.added + ' lines added, ' + diff.removed + ' removed (order ignored)'
                : ' · Binary or large file'}
            </p>
          )}
          {!items.length && <p>No saved revisions.</p>}
          {items.map((b, i) => (
            <article key={b.id}>
              <h3>
                v{b.revision} {i === 0 ? '· Current' : ''} · {b.filename}
              </h3>
              <small>
                {when(b.at)} · {b.actor} · {b.owner} {b.site}
              </small>
              {b.projects.length > 0 && <p>Projects · {b.projects.join(', ')}</p>}
              {project && (
                <Button
                  disabled={busy}
                  onClick={() =>
                    run(async () => {
                      await call('project', { backup: b.id, project: project.id, version: pv })
                      bump(pv + 1)
                      await history()
                    })
                  }
                >
                  Link v{b.revision} to project
                </Button>
              )}
              <p>{b.compatibility}</p>
              <p>{b.notes}</p>
              <small>
                {b.size} bytes · SHA-256 {b.sha256}
              </small>
              <div className="eqRow">
                <Button
                  disabled={busy}
                  onClick={() =>
                    run(async () => {
                      const blob = await call<Blob>('download', { backup: b.id })
                      const link = document.createElement('a')
                      link.href = URL.createObjectURL(blob)
                      link.download = b.filename
                      link.click()
                      setTimeout(() => URL.revokeObjectURL(link.href), 30000)
                    })
                  }
                >
                  Download v{b.revision}
                </Button>
                {i > 0 && (
                  <Button
                    disabled={busy}
                    onClick={() =>
                      run(async () => {
                        const d = await call<Comparison>('compare', { backup: b.id, other: items[0].id })
                        if (Date.now() < expires.current) result(d)
                      })
                    }
                  >
                    Compare with current
                  </Button>
                )}
              </div>
            </article>
          ))}
        </>
      )}
      {error && <p role="alert">{error}</p>}
    </div>
  )
}
