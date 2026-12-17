import { WORK_ORDER_STATUS_LABELS } from '../../constants/domain'
import { formatDateTime } from '../../utils/format'
import styles from './ActivityTimeline.module.css'

const LABELS = {
  submitted: 'Submitted',
  approved: 'Approved',
  rejected: 'Rejected',
  edited: 'Edit submitted',
  edit_approved: 'Edit approved',
  edit_rejected: 'Edit rejected',
}

function getLabel({ type, toStatus, fromPriority, toPriority }) {
  if (type === 'status') return `Status → ${WORK_ORDER_STATUS_LABELS[toStatus] ?? toStatus}`
  if (type === 'priority') return ['Priority', fromPriority, '→', toPriority].filter(Boolean).join(' ')
  return LABELS[type] ?? type
}

/** Status and priority changes, reviews and submissions, newest first (the API's order). */
export function ActivityTimeline({ activity }) {
  return (
    <ol className={styles.list}>
      {activity.map((entry) => (
        <li key={`${entry.at}-${entry.type}-${entry.toStatus}`} className={styles.entry}>
          <p>
            <strong>{getLabel(entry)}</strong> by {entry.by.fullName}
          </p>
          <time dateTime={entry.at}>{formatDateTime(entry.at)}</time>
        </li>
      ))}
    </ol>
  )
}
