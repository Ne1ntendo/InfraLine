import { Link, useLocation } from 'react-router-dom'
import { Avatar } from '../../../components/common/Avatar'
import buttons from '../../../components/common/buttons.module.css'
import { ActivityTimeline } from '../../../components/report/ActivityTimeline'
import { SectionTitle } from '../../../components/report/SectionTitle'
import { StatusBadge } from '../../../components/report/StatusBadge'
import {
  REPORT_STATUS,
  ROLES,
  WORK_ORDER_STATUS,
  WORK_ORDER_STATUS_LABELS,
} from '../../../constants/domain'
import styles from '../ReportDetailPage.module.css'
import { PriorityControl } from './PriorityControl'
import { ReassignControl } from './ReassignControl'

const STEPS = [WORK_ORDER_STATUS.ASSIGNED, WORK_ORDER_STATUS.IN_PROGRESS, WORK_ORDER_STATUS.CLOSED]

function StatusHelp({ report }) {
  if (report.status === REPORT_STATUS.REJECTED) return null
  if (report.status === REPORT_STATUS.PENDING) {
    return (
      <p className={styles.small}>
        {report.isEdited
          ? 'The work order is paused until an administrator reviews the edit.'
          : 'An administrator has to approve this report first.'}
      </p>
    )
  }
  return (
    <>
      <p className={styles.small}>
        {STEPS.map((step, index) => (
          <span key={step}>
            {index > 0 && ' → '}
            {step === report.workOrderStatus ? (
              <strong>{WORK_ORDER_STATUS_LABELS[step]}</strong>
            ) : (
              WORK_ORDER_STATUS_LABELS[step]
            )}
          </span>
        ))}
      </p>
      {report.status !== REPORT_STATUS.CLOSED && (
        <p className={styles.small}>Closed reports move to History.</p>
      )}
    </>
  )
}

// Right column. Which controls show: src/BACKEND_NOTE.md §3.
export function ReportSidebar({ report, user, onUpdated, onFailed }) {
  const { state } = useLocation()
  const isAdmin = user.role === ROLES.ADMINISTRATOR
  const isAuthor = report.requesterId === user.id
  const isOpen = [WORK_ORDER_STATUS.ASSIGNED, WORK_ORDER_STATUS.IN_PROGRESS].includes(
    report.workOrderStatus,
  )
  const canSetPriority =
    isAdmin && [REPORT_STATUS.PENDING, REPORT_STATUS.APPROVED].includes(report.status)

  return (
    <aside className={styles.sidebar} aria-label="Report status">
      <section>
        <SectionTitle>Status</SectionTitle>
        <StatusBadge report={report} />
        <StatusHelp report={report} />
      </section>

      <section>
        {canSetPriority ? (
          <PriorityControl report={report} onUpdated={onUpdated} onFailed={onFailed} />
        ) : (
          <>
            <SectionTitle>Priority</SectionTitle>
            <strong>{report.priority ?? 'Not set'}</strong>
          </>
        )}
      </section>

      <section>
        <SectionTitle>Assigned technician(s)</SectionTitle>
        {report.technicians.length === 0 ? (
          <p>Nobody yet</p>
        ) : (
          <ul className={styles.people}>
            {report.technicians.map((technician) => (
              <li key={technician.id}>
                <Avatar user={technician} size={28} />
                <span>
                  {technician.fullName}
                  {technician.id === user.id && ' (you)'}
                </span>
              </li>
            ))}
          </ul>
        )}
        {isAdmin && isOpen && (
          <ReassignControl report={report} onUpdated={onUpdated} onFailed={onFailed} />
        )}
        {/* For a closed report the chat opens read-only (PA3 §6.2.2). */}
        {isAuthor && report.workOrder && (
          <Link
            to={`/messages?report=${report.id}`}
            state={{ from: { to: `/reports/${report.id}`, state } }}
            className={`${buttons.secondary} ${styles.wideButton}`}
          >
            Chat with technician
          </Link>
        )}
      </section>

      <section>
        <SectionTitle>Activity</SectionTitle>
        <ActivityTimeline activity={report.activity} />
      </section>
    </aside>
  )
}
