import { REPORT_STATUS } from '../../../constants/domain'
import { formatDateTime } from '../../../utils/format'
import styles from '../ReportDetailPage.module.css'

// Boxes for states the wireframe does not draw: rejected and edited reports.
export function ReportNotice({ report, isAuthor }) {
  if (report.status === REPORT_STATUS.REJECTED) {
    return (
      <div className={styles.notice}>
        <strong>This report was rejected.</strong>
        {report.rejectionReason && (
          <p className={styles.userText}>Reason: {report.rejectionReason}</p>
        )}
      </div>
    )
  }
  if (report.pendingRevision) {
    const { changedFields, submittedAt } = report.pendingRevision
    return (
      <div className={styles.notice}>
        <strong>
          {isAuthor ? 'Your edit is waiting for review.' : 'An edit is waiting for review.'}
        </strong>
        <p>
          This page shows the version before the edit. Changed on {formatDateTime(submittedAt)}:{' '}
          {changedFields.join(', ')}.
        </p>
      </div>
    )
  }
  return null
}
