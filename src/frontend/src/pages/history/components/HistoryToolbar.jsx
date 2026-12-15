import { getLocations, getTags } from '../../../api/catalog'
import { ResolvedIcon } from '../../../components/common/ResolvedIcon'
import { useAsyncData } from '../../../hooks/useAsyncData'
import styles from './HistoryToolbar.module.css'

const getCampuses = () => getLocations()

const TABS = [
  { value: '', label: 'All', countKey: 'all' },
  { value: 'true', label: 'Resolved', countKey: 'resolved' },
  { value: 'false', label: 'Not resolved', countKey: 'notResolved' },
]

const PERIODS = [
  { value: '7', label: 'Closed: last 7 days' },
  { value: '30', label: 'Closed: last 30 days' },
  { value: '90', label: 'Closed: last 90 days' },
  { value: '365', label: 'Closed: last year' },
  { value: 'any', label: 'Closed: any time' },
]

function FilterSelect({ label, value, onChange, children }) {
  return (
    <select
      className={styles.select}
      aria-label={label}
      value={value}
      onChange={(e) => onChange(e.target.value)}
    >
      {children}
    </select>
  )
}

/** Tabs and filters above the list. `onChange(name, value)` sets one of `values`. */
export function HistoryToolbar({ values, counts, onChange }) {
  const { data: campuses } = useAsyncData(getCampuses)
  const { data: tags } = useAsyncData(getTags)

  return (
    <div className={styles.toolbar}>
      <div className={styles.tabs} role="group" aria-label="Result">
        {TABS.map((tab) => (
          <button
            key={tab.value}
            type="button"
            className={styles.tab}
            aria-pressed={values.resolved === tab.value}
            onClick={() => onChange('resolved', tab.value)}
          >
            {tab.value && <ResolvedIcon resolved={tab.value === 'true'} />}
            {tab.label} {counts?.[tab.countKey]}
          </button>
        ))}
      </div>

      <div className={styles.filters}>
        <FilterSelect
          label="Location"
          value={values.campus}
          onChange={(value) => onChange('campus', value)}
        >
          <option value="">All locations</option>
          {campuses?.map((campus) => (
            <option key={campus.id} value={campus.id}>
              {campus.name}
            </option>
          ))}
        </FilterSelect>
        <FilterSelect
          label="Category"
          value={values.category}
          onChange={(value) => onChange('category', value)}
        >
          <option value="">All categories</option>
          {tags?.map((tag) => (
            <option key={tag.id} value={tag.name}>
              {tag.name}
            </option>
          ))}
        </FilterSelect>
        <FilterSelect
          label="Closed"
          value={values.days}
          onChange={(value) => onChange('days', value)}
        >
          {PERIODS.map((period) => (
            <option key={period.value} value={period.value}>
              {period.label}
            </option>
          ))}
        </FilterSelect>
        <FilterSelect
          label="Sort by"
          value={values.sort}
          onChange={(value) => onChange('sort', value)}
        >
          <option value="newest">Newest</option>
          <option value="oldest">Oldest</option>
        </FilterSelect>
      </div>
    </div>
  )
}
