import { useCallback } from 'react'
import { Link } from 'react-router-dom'
import { getReport } from '../../../api/reports'
import { Thumbnail } from '../../../components/common/Thumbnail'
import { StatusBadge } from '../../../components/report/StatusBadge'
import { REPORT_STATUS } from '../../../constants/domain'
import { useAsyncData } from '../../../hooks/useAsyncData'
import { useCurrentUser } from '../../../hooks/useCurrentUser'
import styles from './ChatReportCard.module.css'

function getLink(report, user) {
  // A technician who was taken off an open work order can no longer read it.
  const canReadWorkOrder =
    report.technicianIds.includes(user.id) ||
    (report.requesterId !== user.id && report.status === REPORT_STATUS.CLOSED)
  return canReadWorkOrder
    ? { to: `/work-orders/${report.workOrder.id}`, label: 'View work order →' }
    : { to: `/reports/${report.id}`, label: 'View report →' }
}

/**
 * What the chat is about. Only the title shows when the report cannot be loaded: it
 * is hidden from technicians while an edit is reviewed.
 */
export function ChatReportCard({ report: { id, title } }) {
  const { user } = useCurrentUser()
  const fetchReport = useCallback(() => getReport(id), [id])
  const { data: report } = useAsyncData(fetchReport)
  const link = report && getLink(report, user)
  const photo = report?.attachments.find(({ type }) => type === 'image')

  return (
    <div className={styles.card}>
      <Thumbnail url={photo?.url} width={72} height={50} />
      <div className={styles.text}>
        <strong>{title}</strong>
        {report && <p>{report.location.path}</p>}
      </div>
      {report && <StatusBadge report={report} />}
      {link && (
        <Link to={link.to} className={styles.link}>
          {link.label}
        </Link>
      )}
    </div>
  )
}
