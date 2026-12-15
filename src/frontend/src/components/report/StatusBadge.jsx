import { getStatusLabel } from '../../constants/domain'
import styles from './StatusBadge.module.css'

// Dark status label used on the report screens.
export function StatusBadge({ report }) {
  return <span className={styles.badge}>{getStatusLabel(report)}</span>
}
