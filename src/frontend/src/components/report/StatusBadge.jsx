import { getStatusLabel, getStatusTone } from '../../constants/domain'
import styles from './StatusBadge.module.css'

// Solid status label used on the report screens.
export function StatusBadge({ report }) {
  return (
    <span className={styles.badge} data-tone={getStatusTone(report)}>
      {getStatusLabel(report)}
    </span>
  )
}
