import { Link, useLocation } from 'react-router-dom'
import { Avatar } from '../../../components/common/Avatar'
import { ResolvedIcon } from '../../../components/common/ResolvedIcon'
import { formatDate, formatDateTime, formatShortLocation, timeAgo } from '../../../utils/format'
import styles from './HistoryRow.module.css'

// One closed work order. Opens the report, which shows how it was closed.
export function HistoryRow({ workOrder }) {
  const { search } = useLocation()
  const { id, reportId, title, tags, resolved, closedAt, closedBy, location } = workOrder

  return (
    <article className={styles.row}>
      <ResolvedIcon resolved={resolved} />
      <div className={styles.text}>
        <div className={styles.titleRow}>
          <h2 className={styles.title}>
            {/* backTo: "Back to history" returns to the same filters and page. */}
            <Link to={`/reports/${reportId}`} state={{ backTo: `/history${search}` }}>
              {title}
            </Link>
          </h2>
          {tags.map((tag) => (
            <span key={tag} className={styles.tag}>
              {tag}
            </span>
          ))}
        </div>
        <p className={styles.meta}>
          WO-{id} · {resolved ? 'Resolved' : 'Not resolved'} · closed {formatDate(closedAt)} by{' '}
          {closedBy?.fullName ?? 'unknown'} · {formatShortLocation(location)}
        </p>
      </div>
      <span className={styles.when}>
        <Avatar user={closedBy} size={24} />
        <time dateTime={closedAt} title={formatDateTime(closedAt)}>
          {timeAgo(closedAt)}
        </time>
      </span>
    </article>
  )
}
