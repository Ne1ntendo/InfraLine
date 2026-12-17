import { Link, useLocation } from 'react-router-dom'
import buttons from '../../../components/common/buttons.module.css'
import { AttachmentList } from '../../../components/report/AttachmentList'
import { ClosureDetails } from '../../../components/report/ClosureDetails'
import { ReportFacts } from '../../../components/report/ReportFacts'
import { ROLES, WORK_ORDER_STATUS } from '../../../constants/domain'
import { formatDate, formatDateTime } from '../../../utils/format'
import styles from '../WorkOrderDetailPage.module.css'

// The requester edited the report; the wireframe does not draw this state.
function OnHoldNotice({ reportId, isAdmin }) {
  return (
    <div className={styles.notice}>
      <strong>This work order is on hold.</strong>
      <p>
        The requester edited the report. Work can go on after an administrator reviews the edit.
      </p>
      {isAdmin && <Link to={`/review?report=${reportId}`}>Review the edit →</Link>}
    </div>
  )
}

// Left panel of S09: the report, the administrator's notes and, once the work
// order is closed, how it ended.
export function WorkOrderMain({ workOrder, user, onLinkExpired }) {
  const { reportId, status, requester, technicianIds, assignedBy, createdAt, closure } = workOrder
  const { state } = useLocation()
  // The work order is created when the report is approved.
  const submittedAt = workOrder.activity.find((item) => item.type === 'submitted')?.at

  return (
    <div className={styles.main}>
      {status === WORK_ORDER_STATUS.HALTED && (
        <OnHoldNotice reportId={reportId} isAdmin={user.role === ROLES.ADMINISTRATOR} />
      )}

      <div className={styles.mainHeader}>
        <h2>Report</h2>
        <p className={styles.byline}>
          <span>
            by {requester.fullName}
            {submittedAt && ` · ${formatDate(submittedAt)}`}
          </span>
          {/* Only for the technicians of this work order; administrators cannot chat. */}
          {technicianIds.includes(user.id) && (
            <Link
              to={`/messages?report=${reportId}`}
              state={{ from: { to: `/work-orders/${workOrder.id}`, state } }}
              className={buttons.secondary}
            >
              Chat with requester{status === WORK_ORDER_STATUS.CLOSED && ' (read-only)'}
            </Link>
          )}
        </p>
      </div>

      <ReportFacts
        location={workOrder.location}
        tags={workOrder.tags}
        dateLabel="Approved"
        date={createdAt}
      />

      <p className={styles.userText}>{workOrder.description}</p>

      {workOrder.attachments.length > 0 && (
        <AttachmentList attachments={workOrder.attachments} onLinkExpired={onLinkExpired} />
      )}

      <section className={styles.section}>
        <h2>Notes from administrator</h2>
        <p className={styles.userText}>{workOrder.notes || 'No notes.'}</p>
        <p className={styles.small}>
          Assigned by {assignedBy.fullName} · {formatDateTime(createdAt)}
        </p>
      </section>

      {closure && <ClosureDetails closure={closure} onLinkExpired={onLinkExpired} />}
    </div>
  )
}
