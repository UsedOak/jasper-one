import {Tile} from './Identity'
import {useRemembered} from './Navigation'
import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Bookmark,
  BookmarkCheck,
  Clock,
  RotateCcw,
  Save,
  Search as SearchIcon,
  Trash2,
  X,
} from 'lucide-react'
import { Button } from './Button'
import {
  RelationshipPicker,
  customerLabel,
  customerSearch,
  type CustomerOption,
} from './Selection'
import './search.css'

type Hit = {
  why: string
  id: string
  name: string
  url: string
  context: string
  status: string
}
type Group = { category: string; more: boolean; items: Hit[] }
type SavedSearch = {
  id: string
  name: string
  q: string
  category: string
  state: string
  customer: CustomerOption | null
  created: string
}
type LibraryItem = {
  category: string
  id: string
  name: string
  context: string
  status: string
  url: string
  available?: boolean
  reason?: string
  viewedAt?: string
  bookmarkedAt?: string
}
type Library = {
  saved: SavedSearch[]
  recent: LibraryItem[]
  bookmarks: LibraryItem[]
  categories: string[]
  limits: { saved: number; recent: number; bookmarks: number }
}

const FALLBACK_CATEGORIES = [
  'Customers',
  'Contacts',
  'Equipment',
  'Documents',
  'Forms',
  'QR',
  'Locations',
  'Opportunities',
  'Projects',
  'Websites',
  'Tickets',
  'Work orders',
]
const STATE_OPTIONS = [
  ['', 'All records'],
  ['active', 'Active only'],
  ['archived', 'Archived only'],
  ['restricted', 'Restricted only (Do Not Engage)'],
]
const stateLabel = (value: string) =>
  STATE_OPTIONS.find(([key]) => key === value)?.[1] || 'All records'

function filterSummary(q: string, category: string, state: string, customer: CustomerOption | null) {
  const parts = [
    q.trim() ? `“${q.trim()}”` : '',
    category,
    state ? stateLabel(state) : '',
    customer ? `Customer: ${customer.name}` : '',
  ].filter(Boolean)
  return parts.length ? parts.join(' · ') : 'No search text or filters'
}

async function postJson<T>(path: string, csrf: string, body: unknown, signal?: AbortSignal): Promise<T> {
  const timeout = AbortSignal.timeout(12000)
  const response = await fetch(path, {
    method: 'POST',
    cache: 'no-store',
    headers: { 'X-CSRFToken': csrf, 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
  })
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    if (response.status === 403) throw Error('Access denied. Sign in again.')
    throw Error(data?.detail || 'Search unavailable. Check your connection and try again.')
  }
  return data as T
}

export function Search({ csrf }: { csrf: string }) {
  const cache = useQueryClient()
  const [resetKey, reset] = useState(0)
  const [term, setTerm] = useRemembered('search.term','')
  const [query, setQuery] = useRemembered('search.query','')
  const [category, setCategory] = useRemembered('search.category','')
  const [state, setState] = useRemembered('search.state','')
  const [customer, setCustomer] = useRemembered<CustomerOption | null>('search.customer',null)
  const [composing,compose]=useState(false)
  const [groups, setGroups] = useState<Group[] | undefined>()
  const [searching, setSearching] = useState(false)
  const [searchError, setSearchError] = useState('')
  const [paging, setPaging] = useState('')
  const [pageError, setPageError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [saveOpen, setSaveOpen] = useState(false)
  const [saveName, setSaveName] = useState('')
  const [saveBusy, setSaveBusy] = useState(false)
  const [saveError, setSaveError] = useState('')
  const [actionError, setActionError] = useState('')
  const [notice, setNotice] = useState('')
  const seq = useRef(0)

  const libraryQuery = useQuery<Library>({
    queryKey: ['searchLibrary'],
    queryFn: async ({ signal }) => {
      const response = await fetch('/api/search/library', {
        cache: 'no-store',
        signal: AbortSignal.any([signal, AbortSignal.timeout(12000)]),
      })
      const data = await response.json().catch(() => null)
      if (!response.ok) throw Error(data?.detail || 'Unable to load saved searches and bookmarks.')
      return data as Library
    },
    retry: false,
  })
  const library = libraryQuery.data
  const categories = library?.categories?.length ? library.categories : FALLBACK_CATEGORIES
  const searchCustomers = useMemo(() => customerSearch(csrf), [csrf])

  useEffect(() => {
    const active = query.trim() !== '' || category !== '' || state !== '' || customer !== null
    const current = ++seq.current
    setPageError('')
    if (!active) {
      setGroups(undefined)
      setSearching(false)
      setSearchError('')
      return
    }
    setGroups(undefined)
    setPaging('')
    setSearching(true)
    setSearchError('')
    const controller = new AbortController()
    const timer = setTimeout(async () => {
      try {
        const body: Record<string, unknown> = { q: query }
        if (category) body.category = category
        if (state) body.state = state
        if (customer) body.customer = customer.id
        const data = await postJson<Group[]>('/api/search', csrf, body, controller.signal)
        if (!controller.signal.aborted && current === seq.current) setGroups(data)
      } catch (error) {
        if (!controller.signal.aborted && current === seq.current) {
          setGroups(undefined)
          setSearchError((error as Error).message)
        }
      } finally {
        if (!controller.signal.aborted && current === seq.current) setSearching(false)
      }
    }, 150)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [query, category, state, customer, csrf, attempt])

  const hasSearch = query.trim() !== '' || category !== '' || state !== '' || customer !== null
  const canSave = term.trim() !== '' || category !== '' || state !== '' || customer !== null

  async function libraryAction(body: Record<string, unknown>): Promise<Library | null> {
    try {
      const data = await postJson<Library>('/api/search/library', csrf, body)
      cache.setQueryData(['searchLibrary'], data)
      return data
    } catch (error) {
      setActionError((error as Error).message)
      return null
    }
  }

  async function more(group: Group) {
    const current = seq.current
    const controller = new AbortController()
    setPaging(group.category)
    setPageError('')
    try {
      const body: Record<string, unknown> = {
        q: query,
        category: group.category,
        offset: group.items.length,
      }
      if (state) body.state = state
      if (customer) body.customer = customer.id
      const data = await postJson<Group[]>('/api/search', csrf, body, controller.signal)
      if (current !== seq.current) return
      const next = data.find((entry) => entry.category === group.category)
      setGroups((old) =>
        old?.map((entry) =>
          entry.category !== group.category
            ? entry
            : {
                ...entry,
                more: next?.more || false,
                items: [...entry.items, ...(next?.items || [])],
              },
        ),
      )
    } catch (error) {
      if (current === seq.current) setPageError((error as Error).message)
    } finally {
      if (current === seq.current) setPaging('')
    }
  }

  function recordRecent(category: string, id: string) {
    void postJson<Library>('/api/search/library', csrf, { action: 'recent', category, id })
      .then((data) => cache.setQueryData(['searchLibrary'], data))
      .catch(() => {
        // Opening a record does not depend on personal recent-item history.
      })
  }

  async function toggleBookmark(category: string, id: string, bookmarked: boolean) {
    setActionError('')
    setNotice('')
    const data = await libraryAction({
      action: bookmarked ? 'unbookmark' : 'bookmark',
      category,
      id,
    })
    if (data) setNotice(bookmarked ? 'Bookmark removed.' : 'Bookmark added.')
  }

  async function removeBookmark(entry: LibraryItem) {
    setActionError('')
    setNotice('')
    const data = await libraryAction({
      action: 'unbookmark',
      category: entry.category,
      id: entry.id,
    })
    if (data) setNotice('Bookmark removed.')
  }

  async function clearRecent() {
    setActionError('')
    setNotice('')
    const data = await libraryAction({ action: 'clear_recent' })
    if (data) setNotice('Recent items cleared.')
  }

  async function deleteSaved(entry: SavedSearch) {
    setActionError('')
    setNotice('')
    const data = await libraryAction({ action: 'delete', id: entry.id })
    if (data) setNotice('Saved search deleted.')
  }

  function applySaved(entry: SavedSearch) {
    setAttempt(value=>value+1)
    setTerm(entry.q)
    setQuery(entry.q)
    setCategory(entry.category)
    setState(entry.state)
    setCustomer(entry.customer)
    setGroups(undefined)
    setSearchError('')
    setPageError('')
    setActionError('')
    setNotice(`Applied saved search “${entry.name}”.`)
  }

  function clearAll() {
    seq.current++
    reset(n=>n+1)
    setTerm('')
    setQuery('')
    setCategory('')
    setState('')
    setCustomer(null)
    setGroups(undefined)
    setSearchError('')
    setPageError('')
    setActionError('')
    setNotice('')
  }

  async function saveSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaveBusy(true)
    setSaveError('')
    setActionError('')
    setNotice('')
    try {
      const body: Record<string, unknown> = { action: 'save', name: saveName, q: term }
      if (category) body.category = category
      if (state) body.state = state
      if (customer) body.customer = customer.id
      const response = await fetch('/api/search/library', {
        method: 'POST',
        cache: 'no-store',
        headers: { 'X-CSRFToken': csrf, 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
        signal: AbortSignal.timeout(12000),
      })
      const data = await response.json().catch(() => null)
      if (!response.ok) {
        throw Error(data?.detail || 'Could not save this search.')
      }
      cache.setQueryData(['searchLibrary'], data as Library)
      setSaveOpen(false)
      setSaveName('')
      setSaveError('')
      setNotice('Search saved.')
    } catch (error) {
      setSaveError((error as Error).message)
    } finally {
      setSaveBusy(false)
    }
  }

  function submitSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if(composing)return
    setQuery(term.trim())
    setAttempt((value) => value + 1)
  }

  const bookmarked = new Set(
    (library?.bookmarks || []).filter((entry) => entry.available !== false).map((entry) => `${entry.category}:${entry.id}`),
  )

  return (
    <div className="searchPage">
      <header className="searchHead">
        <div>
          <p className="eyebrow">Discovery</p>
          <h1 className="moduleHead"><Tile of="/search" size={43}/>Search</h1>
        </div>
      </header>

      <div className="searchPrimary">
        {actionError && <p role="alert">{actionError}</p>}
        {notice && <p role="status" className="searchNotice">{notice}</p>}

        <form className="searchForm panel" role="search" onSubmit={submitSearch}>
          <label htmlFor="search-page-q">Search records</label>
          <div className="searchInputWrap">
            <SearchIcon aria-hidden />
            <input
              id="search-page-q"
              onCompositionStart={()=>compose(true)} onCompositionEnd={()=>compose(false)}
              type="search"
              autoComplete="off"
              maxLength={512}
              value={term}
              placeholder="Name, serial, department, QR or reference"
              onChange={(event) => {
                setTerm(event.target.value)
                if(!event.target.value.trim()) setQuery('')
                setPageError('')
              }}
            />
            {term && (
              <Button
                type="button"
                aria-label="Clear search text"
                onClick={() => {
                  setTerm('')
                  setQuery('')
                }}
              >
                <X />
              </Button>
            )}
            <Button type="submit" variant="primary" className="searchSubmit">
              Search
            </Button>
          </div>
          <div className="searchFilterGrid">
            <label>
              Record type
              <select value={category} onChange={(event) => setCategory(event.target.value)}>
                <option value="">All record types</option>
                {categories.map((name) => (
                  <option key={name} value={name}>
                    {name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Record state
              <select value={state} onChange={(event) => setState(event.target.value)}>
                {STATE_OPTIONS.map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            <div className="searchCustomer">
              <RelationshipPicker
                key={customer?.id ?? "empty-customer"+resetKey}
                compact
                label="Linked customer"
                hint="Name or reference"
                render={customerLabel}
                search={searchCustomers}
                selected={customer}
                onSelect={(value) => {
                  setCustomer(value)
                }}
              />
            </div>
          </div>
          <div className="searchFilterFoot">
            <p>
              {filterSummary(query, category, state, customer)}
            </p>
            <div className="searchFilterButtons">
              <Button type="button" onClick={clearAll} disabled={!term && !category && !state && !customer}>
                <RotateCcw />
                Clear search and filters
              </Button>
              <Button
                type="button"
                onClick={() => {
                  setSaveOpen(true)
                  setSaveName('')
                  setSaveError('')
                }}
                disabled={!canSave}
              >
                <Save />
                Save search
              </Button>
            </div>
          </div>
        </form>

        {saveOpen && (
          <form className="searchSaveForm panel" onSubmit={saveSearch} aria-label="Save this search">
            <label>
              Saved search name
              <input
                type="text"
                autoFocus
                maxLength={80}
                value={saveName}
                placeholder="Example: Open Quartz projects"
                onChange={(event) => setSaveName(event.target.value)}
              />
            </label>
            <p>{filterSummary(term, category, state, customer)}</p>
            {saveError && <p role="alert">{saveError}</p>}
            <div className="searchSaveButtons">
              <Button variant="primary" disabled={saveBusy || !saveName.trim()}>
                {saveBusy ? 'Saving…' : 'Save search'}
              </Button>
              <Button
                type="button"
                onClick={() => {
                  setSaveOpen(false)
                  setSaveError('')
                }}
              >
                Cancel
              </Button>
            </div>
          </form>
        )}

        {hasSearch && (
          <section className="searchResultsArea" aria-label="Search results" aria-busy={searching}>
            <div className="searchResultsHead">
              <h2>Results</h2>
              <p role="status" className="searchStatus">
                {searching
                  ? 'Searching…'
                  : searchError
                    ? ''
                    : groups
                      ? `${groups.reduce((total, group) => total + group.items.length, 0)} shown across ${groups.length} record ${groups.length === 1 ? 'type' : 'types'}`
                      : ''}
              </p>
            </div>
            {searchError ? (
              <p role="alert">
                {searchError}{' '}
                <Button type="button" onClick={() => setAttempt((value) => value + 1)}>
                  Retry
                </Button>
              </p>
            ) : searching && !groups ? null : !groups ? null : groups.length === 0 ? (
              <p className="searchEmpty"><Tile of="/search" size={42}/>
                No matches. Try another name, reference or filter. <Button onClick={clearAll}>Clear filters</Button>
              </p>
            ) : (
              <>
                {pageError && <p role="alert">{pageError}</p>}
                {groups.map((group) => (
                  <section key={group.category} className="searchGroup" aria-label={group.category}>
                    <h2>{group.category}</h2>
                    <ul className="searchResultList">
                      {group.items.map((item) => {
                        const saved = bookmarked.has(`${group.category}:${item.id}`)
                        return (
                          <li key={item.id} className="searchResult">
                            <Link
                              className="searchOpen"
                              to={item.url}
                              onClick={() => recordRecent(group.category, item.id)}
                            >
                              <span className="searchMain"><Tile size={30} of={item.url||"/search"}/>
                                <b>{item.name}</b>
                                {item.context && <small>{item.context}</small>}
                                {item.why && !item.why.endsWith(': ' + item.name) && (
                                  <small className="searchWhy">{item.why}</small>
                                )}
                              </span>
                              <strong className={item.status.includes('Do Not Engage') ? 'dangerText' : 'searchStatusText'}>
                                {item.status}
                              </strong>
                            </Link>
                            <Button
                              type="button"
                              className="searchBookmarkButton"
                              aria-label={`${saved ? 'Remove bookmark' : 'Bookmark'} ${item.name}`}
                              aria-pressed={saved}
                              onClick={() => toggleBookmark(group.category, item.id, saved)}
                            >
                              {saved ? <BookmarkCheck /> : <Bookmark />}
                            </Button>
                          </li>
                        )
                      })}
                    </ul>
                    {group.more && (
                      <Button
                        type="button"
                        disabled={paging === group.category}
                        onClick={() => more(group)}
                      >
                        {paging === group.category ? 'Loading…' : `More ${group.category}`}
                      </Button>
                    )}
                  </section>
                ))}
              </>
            )}
          </section>
        )}
      </div>
      <div className="searchLibrary">
        {libraryQuery.isError ? (
          <section className="panel searchLibraryError" role="alert">
            <p>Saved searches, recent items and bookmarks are unavailable.</p>
            <Button type="button" onClick={() => libraryQuery.refetch()}>
              Retry
            </Button>
          </section>
        ) : !library ? (
          <p role="status">Loading saved searches and recent items…</p>
        ) : (
          <>
            <section className="panel searchLibrarySection" aria-label="Recent items">
              <header className="searchSectionHead">
                <h2>
                  <Clock aria-hidden /> Recent items
                </h2>
                {library.recent.length > 0 && (
                  <Button type="button" onClick={clearRecent}>
                    Clear recent
                  </Button>
                )}
              </header>
              {library.recent.length === 0 ? (
                <p>Records you open from search results appear here.</p>
              ) : (
                <ul className="searchLibraryList">
                  {library.recent.map((item) => (
                    <li key={`${item.category}-${item.id}`} className="searchLibraryRow">
                      <Link
                        className="searchOpen"
                        to={item.url}
                        onClick={() => recordRecent(item.category, item.id)}
                      >
                        <span className="searchMain"><Tile size={30} of={item.url||"/search"}/>
                          <b>{item.name}</b>
                          <small>
                            {item.category}
                            {item.context ? ` · ${item.context}` : ''}
                          </small>
                        </span>
                        <strong className={item.status.includes('Do Not Engage') ? 'dangerText' : 'searchStatusText'}>
                          {item.status}
                        </strong>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </section>
            <section className="panel searchLibrarySection" aria-label="Saved searches">
              <header className="searchSectionHead">
                <h2>
                  <Save aria-hidden /> Saved searches
                </h2>
                <small>
                  {library.saved.length} of {library.limits.saved}
                </small>
              </header>
              {library.saved.length === 0 ? (
                <p>Save a search or a set of filters to run it again with one step.</p>
              ) : (
                <ul className="searchLibraryList">
                  {library.saved.map((entry) => (
                    <li key={entry.id} className="searchLibraryRow searchSavedRow">
                      <Button
                        type="button"
                        className="searchApply"
                        aria-label={`Apply saved search ${entry.name}`}
                        onClick={() => applySaved(entry)}
                      >
                        <span className="searchMain">
                          <b>{entry.name}</b>
                          <small>{filterSummary(entry.q, entry.category, entry.state, entry.customer)}</small>
                        </span>
                      </Button>
                      <Button
                        type="button"
                        className="searchRowAction"
                        aria-label={`Delete saved search ${entry.name}`}
                        onClick={() => deleteSaved(entry)}
                      >
                        <Trash2 />
                      </Button>
                    </li>
                  ))}
                </ul>
              )}
            </section>
            <section className="panel searchLibrarySection" aria-label="Bookmarks">
              <header className="searchSectionHead">
                <h2>
                  <BookmarkCheck aria-hidden /> Bookmarks
                </h2>
                <small>
                  {library.bookmarks.length} of {library.limits.bookmarks}
                </small>
              </header>
              {library.bookmarks.length === 0 ? (
                <p>Use Bookmark on a search result to keep a record here.</p>
              ) : (
                <ul className="searchLibraryList">
                  {library.bookmarks.map((entry) => (
                    <li
                      key={`${entry.category}-${entry.id}`}
                      className={`searchLibraryRow${entry.available === false ? ' searchStale' : ''}`}
                    >
                      {entry.available === false ? (
                        <div className="searchStaleBody">
                          <span className="searchMain">
                            <b>{entry.name}</b>
                            <small>
                              {entry.category}
                              {entry.context ? ` · ${entry.context}` : ''}
                            </small>
                            <small>{entry.reason}</small>
                          </span>
                          <strong className="searchStatusText">Unavailable</strong>
                        </div>
                      ) : (
                        <Link
                          className="searchOpen"
                          to={entry.url}
                          onClick={() => recordRecent(entry.category, entry.id)}
                        >
                          <span className="searchMain"><Tile size={30} of={entry.url||"/search"}/>
                            <b>{entry.name}</b>
                            <small>
                              {entry.category}
                              {entry.context ? ` · ${entry.context}` : ''}
                            </small>
                          </span>
                          <strong className={entry.status.includes('Do Not Engage') ? 'dangerText' : 'searchStatusText'}>
                            {entry.status}
                          </strong>
                        </Link>
                      )}
                      <Button
                        type="button"
                        className="searchRowAction"
                        aria-label={`Remove bookmark ${entry.name}`}
                        onClick={() => removeBookmark(entry)}
                      >
                        <X />
                      </Button>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </>
        )}
      </div>
    </div>
  )
}
