import { PRIORITIES } from '../../../constants/domain'
import styles from './ChecklistToolbar.module.css'

const SORTS = ['Priority (highest first)', 'Newest', 'Oldest']

/**
 * Search and filters (S08 wireframes). Static: the fields can be used, but
 * nothing is filtered yet. Technicians only get search and sort.
 */
export function ChecklistToolbar({ isAdmin }) {
  return (
    <div className={styles.toolbar} data-admin={isAdmin || undefined}>
      <input
        type="search"
        className={styles.search}
        aria-label={isAdmin ? 'Search by ID, title or room' : 'Search by title or room'}
        placeholder={isAdmin ? 'Search ID, title or room' : 'Search title or room'}
      />

      {isAdmin && (
        <select className={styles.select} aria-label="Technician">
          <option>Technician: Anyone</option>
        </select>
      )}

      {isAdmin && (
        <select className={styles.select} aria-label="Priority">
          <option>Priority: All</option>
          {[...PRIORITIES].reverse().map((priority) => (
            <option key={priority}>Priority: {priority}</option>
          ))}
        </select>
      )}

      <select className={styles.select} aria-label="Sort">
        {SORTS.map((sort) => (
          <option key={sort}>Sort: {sort}</option>
        ))}
      </select>
    </div>
  )
}
