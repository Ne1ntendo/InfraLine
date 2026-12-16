import { Link, useLocation } from 'react-router-dom'
import { Avatar } from '../../../components/common/Avatar'
import { ResolvedIcon } from '../../../components/common/ResolvedIcon'
import { ROLES } from '../../../constants/domain'
import { useCurrentUser } from '../../../hooks/useCurrentUser'
import { formatDate, formatDateTime, formatShortLocation, timeAgo } from '../../../utils/format'
import styles from './HistoryRow.module.css'

// One closed work order. Technicians and administrators open S09. The API does not let
// requesters read work orders, so they open the report, which also shows how it was closed.
export function HistoryRow({ workOrder }) {
  const { search } = useLocation()
  const { user } = useCurrentUser()
  const { id, reportId, title, tags, resolved, closedAt, closedBy, location } = workOrder
  const detail = user.role === ROLES.REQUESTER ? `/reports/${reportId}` : `/work-orders/${id}`

  return (
    <article className={styles.row}>
      <ResolvedIcon resolved={resolved} />
      <div className={styles.text}>
        <div className={styles.titleRow}>
          <h2 className={styles.title}>
            {/* backTo: "Back to history" returns to the same filters and page. */}
            <Link to={detail} state={{ backTo: `/history${search}` }}>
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
