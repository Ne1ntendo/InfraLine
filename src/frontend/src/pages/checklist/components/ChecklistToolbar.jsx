import { getTechnicians } from '../../../api/users'
import { PRIORITIES } from '../../../constants/domain'
import { useAsyncData } from '../../../hooks/useAsyncData'
import styles from './ChecklistToolbar.module.css'

const SORTS = [
  { value: 'priority', label: 'Priority (highest first)' },
  { value: 'newest', label: 'Newest' },
  { value: 'oldest', label: 'Oldest' },
]

function TechnicianFilter({ value, onChange }) {
  const { data: technicians } = useAsyncData(getTechnicians)
  return (
    <select
      className={styles.select}
      aria-label="Technician"
      value={value}
      onChange={(event) => onChange('technician', event.target.value)}
    >
      <option value="">Technician: Anyone</option>
      {technicians?.map((technician) => (
        <option key={technician.id} value={technician.id}>
          Technician: {technician.fullName}
        </option>
      ))}
    </select>
  )
}

/**
 * Search, filters and sort (S08 wireframes). Technicians only get search and sort.
 * `onChange(name, value)` sets one of `values`.
 */
export function ChecklistToolbar({ isAdmin, values, onChange, searchInput, onSearchInput }) {
  return (
    <div className={styles.toolbar} data-admin={isAdmin || undefined}>
      <input
        type="search"
        className={styles.search}
        aria-label={isAdmin ? 'Search by ID, title or room' : 'Search by title or room'}
        placeholder={isAdmin ? 'Search ID, title or room' : 'Search title or room'}
        value={searchInput}
        onChange={(event) => onSearchInput(event.target.value)}
      />

      {isAdmin && <TechnicianFilter value={values.technician} onChange={onChange} />}

      {isAdmin && (
        <select
          className={styles.select}
          aria-label="Priority"
          value={values.priority}
          onChange={(event) => onChange('priority', event.target.value)}
        >
          <option value="">Priority: All</option>
          {[...PRIORITIES].reverse().map((priority) => (
            <option key={priority} value={priority}>
              Priority: {priority}
            </option>
          ))}
        </select>
      )}

      <select
        className={`${styles.select} ${styles.sort}`}
        aria-label="Sort"
        value={values.sort}
        onChange={(event) => onChange('sort', event.target.value)}
      >
        {SORTS.map((sort) => (
          <option key={sort.value} value={sort.value}>
            Sort: {sort.label}
          </option>
        ))}
      </select>
    </div>
  )
}
