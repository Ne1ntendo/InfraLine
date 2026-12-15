import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { getHistory, getHistoryCounts } from '../../api/workOrders'
import buttons from '../../components/common/buttons.module.css'
import { Pagination } from '../../components/common/Pagination'
import { useAsyncData } from '../../hooks/useAsyncData'
import { HistoryRow } from './components/HistoryRow'
import { HistoryToolbar } from './components/HistoryToolbar'
import styles from './HistoryPage.module.css'

const SEARCH_DEBOUNCE_MS = 300
const DEFAULTS = {
  search: '',
  resolved: '', // '' = all, 'true', 'false'
  campus: '',
  category: '',
  days: '30', // or 'any'
  sort: 'newest',
  page: '1',
}

// S05 – Work order history (Wireframe.pdf p.5, 9, 16). Same for every role.
// The filters live in the address (/history?resolved=true&page=2), so they
// survive a refresh and coming back from a report.
export function HistoryPage() {
  const [params, setParams] = useSearchParams()
  const values = Object.fromEntries(
    Object.entries(DEFAULTS).map(([name, value]) => [name, params.get(name) ?? value]),
  )
  const { search, resolved, campus, category, days, sort, page } = values

  const setValue = useCallback(
    (name, value) => {
      setParams(
        (current) => {
          const next = new URLSearchParams(current)
          if (value === DEFAULTS[name]) next.delete(name)
          else next.set(name, value)
          if (name !== 'page') next.delete('page') // new filters start at page 1
          return next
        },
        { replace: true },
      )
    },
    [setParams],
  )

  // Wait until the user stops typing before searching.
  const [searchInput, setSearchInput] = useState(search)
  useEffect(() => {
    const text = searchInput.trim()
    if (text === search) return undefined
    const timer = setTimeout(() => setValue('search', text), SEARCH_DEBOUNCE_MS)
    return () => clearTimeout(timer)
  }, [searchInput, search, setValue])

  // The address changed some other way, e.g. "History" in the menu was clicked.
  const [lastSearch, setLastSearch] = useState(search)
  if (search !== lastSearch) {
    setLastSearch(search)
    if (searchInput.trim() !== search) setSearchInput(search)
  }

  const fetchHistory = useCallback(
    () =>
      getHistory(
        { search, campus, category, days: days === 'any' ? '' : days },
        { resolved, sort, page },
      ),
    [search, campus, category, days, resolved, sort, page],
  )
  const fetchCounts = useCallback(
    () => getHistoryCounts({ search, campus, category, days: days === 'any' ? '' : days }),
    [search, campus, category, days],
  )
  const { data: result, error, loading, reload } = useAsyncData(fetchHistory)
  const { data: counts } = useAsyncData(fetchCounts)

  const handlePageChange = (nextPage) => {
    setValue('page', String(nextPage))
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  let list
  if (error) {
    list = (
      <div className={styles.message} role="alert">
        <p>The history could not be loaded. Please try again.</p>
        <button type="button" className={buttons.secondary} onClick={reload}>
          Try again
        </button>
      </div>
    )
  } else if (!result) {
    list = <p className={styles.message}>Loading history…</p>
  } else if (result.items.length === 0) {
    list = <p className={styles.message}>No closed work orders match your filters.</p>
  } else {
    list = (
      <ul className={styles.list} aria-busy={loading} data-loading={loading || undefined}>
        {result.items.map((workOrder) => (
          <li key={workOrder.id}>
            <HistoryRow workOrder={workOrder} />
          </li>
        ))}
      </ul>
    )
  }

  return (
    <section aria-labelledby="history-title">
      <header className={styles.heading}>
        <h1 id="history-title">Work order history</h1>
        <p>
          Closed work orders: what was fixed, who fixed it and when. Closed reports appear only
          here, not on the forum.
        </p>
      </header>

      <input
        type="search"
        className={styles.search}
        aria-label="Search by title or work order ID"
        placeholder="Search by title or work order ID"
        value={searchInput}
        onChange={(e) => setSearchInput(e.target.value)}
      />

      <p className="visually-hidden" role="status">
        {!loading && result && `${result.total} closed work order${result.total === 1 ? '' : 's'}`}
      </p>

      <div className={styles.box}>
        <HistoryToolbar values={values} counts={counts} onChange={setValue} />
        {list}
      </div>

      {!error && result && (
        <Pagination
          label="History pages"
          page={result.page}
          pageCount={result.pageCount}
          onPageChange={handlePageChange}
        />
      )}
    </section>
  )
}
