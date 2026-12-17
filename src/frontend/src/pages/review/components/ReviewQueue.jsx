import { Link } from 'react-router-dom'
import { Thumbnail } from '../../../components/common/Thumbnail'
import { EditTag } from '../../../components/report/EditTag'
import { formatDateTime, formatShortLocation, timeAgo } from '../../../utils/format'
import styles from './ReviewQueue.module.css'

// Left column: the reports waiting for approval.
export function ReviewQueue({ reports, loading, selectedId, sort, onSortChange }) {
  return (
    <section className={styles.queue} aria-label="Reports awaiting approval">
      <header className={styles.header}>
        <h2>Awaiting approval · {reports.length}</h2>
        <select
          className={styles.sort}
          aria-label="Sort by"
          value={sort}
          onChange={(e) => onSortChange(e.target.value)}
        >
          <option value="oldest">Oldest first</option>
          <option value="newest">Newest first</option>
        </select>
      </header>

      <ul className={styles.list} aria-busy={loading}>
        {reports.map((report) => (
          <li key={report.id}>
            <Link
              to={`?report=${report.id}`}
              replace
              className={styles.item}
              aria-current={report.id === selectedId ? 'true' : undefined}
            >
              <Thumbnail url={report.thumbnailUrl} width={52} height={52} />
              <span className={styles.text}>
                <span className={styles.title}>
                  {report.isUpdated && '[Updated] '}
                  {report.pendingTitle ?? report.title}{' '}
                  {report.isEdited && <EditTag>Edited</EditTag>}
                </span>
                <span className={styles.meta}>{formatShortLocation(report.location)}</span>
                <span className={styles.meta}>
                  {report.requester.fullName} ·{' '}
                  <time dateTime={report.createdAt} title={formatDateTime(report.createdAt)}>
                    {timeAgo(report.createdAt)}
                  </time>
                </span>
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}
