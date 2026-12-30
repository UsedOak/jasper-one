import {Tile} from './Identity'
import {useBusinessDate} from './business'
import {AuditReason} from './AuditReason'
import { useMemo, useState, type FormEvent } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import { RelationshipPicker, customerLabel, customerSearch, type CustomerOption } from './Selection'
import { Button } from './Button'
import './accounts.css'
import './integrations.css'

type Item = {
  id: string
  version: number
  status: string
  title: string
  direction: string
  customerId: string | null
  kind: string
  created: string
  editable: boolean
  record: string | null
  customer: string | null
  history: { when: string; action: string; reason: string }[]
}
const groups = { open: 'Needs review', linked: 'Linked', dismissed: 'Dismissed' }

function Review({ item, csrf, reload }: { item: Item; csrf: string; reload: () => void }) {
  const businessTime = useBusinessDate()
  const [action, set] = useState('')
  const [customer, choose] = useState<CustomerOption | null>(null)
  const [error, fail] = useState('')
  const [busy, wait] = useState(false)
  const lookup = useMemo(() => customerSearch(csrf), [csrf])
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    const reason = new FormData(event.currentTarget).get('reason')
    wait(true)
    fail('')
    try {
      const r = await fetch('/api/inbox', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
        body: JSON.stringify({
          action,
          reason,
          customer: customer?.id || null,
          id: item.id,
          version: item.version,
        }),
      })
      if (!r.ok) {
        fail((await r.json()).detail || 'Check your selection or reload the queue.')
        return
      }
      set('')
      reload()
    } catch {
      fail('Unable to confirm the update. Reload before trying again.')
    } finally {
      wait(false)
    }
  }
  return (
    <article className="panel">
      <div className="idLine">
        <strong className="idStatus">
          {item.kind} · {item.status}
        </strong>
        <small>{businessTime(item.created)}</small>
      </div>
      <h2>{item.title}</h2>
      {item.kind === 'Mail' && item.status !== 'Dismissed' && (
        <div className="idLine">
          <span>{item.direction}</span>
          <Link to={'/service?inbox=' + (item.customerId ? 'linked' : 'open') + '&thread=' + item.id}>
            View conversation
          </Link>
          {item.customerId && (
            <Link to={'/customers/' + item.customerId + '?tab=correspondence'}>
              Customer correspondence
            </Link>
          )}
        </div>
      )}
      {item.customer && <p>Linked to {item.customer}</p>}
      {item.record && <Link to={'/service/' + item.record}>Open service record</Link>}
      {!item.editable && item.status === 'Review' && (
        <p>Held for verification. This item cannot authorize work or change billing.</p>
      )}
      <details>
        <summary>Recent history</summary>
        {item.history.map((e, i) => (
          <p key={i}>
            {businessTime(e.when)} · {e.action} · {e.reason}
          </p>
        ))}
      </details>
      {item.editable &&
        (!action ? (
          <div className="idLine">
            {item.status === 'Dismissed' ? (
              <Button onClick={() => set('reopen')}>Reopen</Button>
            ) : (
              <>
                <Button variant="primary" onClick={() => set('link')}>
                  {item.customer ? 'Correct match' : 'Link customer'}
                </Button>
                <Button onClick={() => set(item.customer ? 'unlink' : 'dismiss')}>
                  {item.customer ? 'Remove link' : 'Dismiss'}
                </Button>
              </>
            )}
          </div>
        ) : (
          <form onSubmit={submit}>
            {action === 'link' && (
              <RelationshipPicker
                compact
                label="Customer"
                hint="Find a customer by name"
                search={lookup}
                selected={customer}
                onSelect={choose}
                render={customerLabel}
              />
            )}
            <label>
              Reason to {action} this message
              <AuditReason maxLength={300}
                placeholder="Do not include message content"
              />
            </label>
            {error && <p role="alert">{error}</p>}
            <div className="idLine">
              <Button
                type="button"
                disabled={busy}
                onClick={() => {
                  set('')
                  choose(null)
                  fail('')
                }}
              >
                Cancel
              </Button>
              <Button variant="primary" disabled={busy || (action === 'link' && !customer)}>
                {busy ? 'Saving…' : 'Save review'}
              </Button>
            </div>
          </form>
        ))}
    </article>
  )
}

export function Inbox({ csrf, customer = '' }: { csrf: string; customer?: string }) {
  const [params, update] = useSearchParams()
  const cache = useQueryClient()
  const message = customer ? '' : params.get('message') || ''
  const thread = customer ? '' : params.get('thread') || ''
  const group = customer ? 'linked' : params.get('inbox') || 'open',
    page = Number(params.get('page') || 0)
  const [notice, say] = useState('')
  const result = useQuery<{ items: Item[]; more: boolean }>({
    queryKey: ['inbox', group, page, message, customer, thread],
    retry: false,
    gcTime: 0,
    refetchInterval: 60000,
    queryFn: async ({ signal }) => {
      const r = await fetch(
        '/api/inbox?' + new URLSearchParams({ group, message, customer, thread, page: String(page) }),
        {
          signal,
          cache: 'no-store',
        },
      )
      if (!r.ok) throw Error('Could not load protected correspondence.')
      return r.json()
    },
  })
  return (
    <section className="identities reviewList">
      {!customer && (
        <Link to="/service">
          <ArrowLeft size={16} />
          Service queues
        </Link>
      )}
      {customer ? (
        <h2>Customer correspondence</h2>
      ) : (
        <h1 className="moduleHead"><Tile of="/notifications" size={43}/><span>{thread ? 'Conversation' : 'Correspondence'}</span></h1>
      )}
      <p>
        Review the sender and subject before linking. Matching replies may follow the link. No reply is
        sent.
      </p>
      <div className="idLine">
        {!customer &&
          Object.entries(groups).map(([key, title]) => (
            <Button
              key={key}
              aria-pressed={group === key}
              variant={group === key ? 'primary' : 'ghost'}
              onClick={() => {
                say('')
                update({ inbox: key })
              }}
            >
              {title}
            </Button>
          ))}
        <Button
          onClick={() => {
            say('')
            void result.refetch()
          }}
        >
          Reload
        </Button>
      </div>
      {(message || thread) && <Button onClick={() => update({ inbox: group })}>Show full queue</Button>}
      {notice && <p role="status">{notice}</p>}
      {result.isError ? (
        <p role="alert">{result.error.message}</p>
      ) : !result.data ? (
        <p role="status">Loading correspondence…</p>
      ) : !result.data.items.length ? (
        <p className="panel">No correspondence in this queue.</p>
      ) : (
        result.data.items.map((item) => (
          <Review
            key={item.id + ':' + item.version}
            item={item}
            csrf={csrf}
            reload={() => {
              void cache.invalidateQueries({ queryKey: ['customer'] })
              void cache.invalidateQueries({ queryKey: ['inbox'] })
              say('Review saved.')
              void result.refetch()
            }}
          />
        ))
      )}
      <div className="idLine">
        {page > 0 && (
          <Button
            onClick={() =>
              update({
                ...(customer ? { tab: 'correspondence' } : { inbox: group, thread }),
                page: String(page - 1),
              })
            }
          >
            Previous
          </Button>
        )}
        {result.data?.more && (
          <Button
            onClick={() =>
              update({
                ...(customer ? { tab: 'correspondence' } : { inbox: group, thread }),
                page: String(page + 1),
              })
            }
          >
            Next
          </Button>
        )}
      </div>
    </section>
  )
}
