import { useCallback } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { getReport } from '../../api/reports'
import { Avatar } from '../../components/common/Avatar'
import buttons from '../../components/common/buttons.module.css'
import { AttachmentList } from '../../components/report/AttachmentList'
import { ClosureDetails } from '../../components/report/ClosureDetails'
import { ReportFacts } from '../../components/report/ReportFacts'
import { SectionTitle } from '../../components/report/SectionTitle'
import { StatusBadge } from '../../components/report/StatusBadge'
import { canEditReport, REPORT_STATUS, ROLES } from '../../constants/domain'
import { useAsyncData } from '../../hooks/useAsyncData'
import { useCurrentUser } from '../../hooks/useCurrentUser'
import { useFreshPhotoLinks } from '../../hooks/useFreshPhotoLinks'
import { formatDateTime, timeAgo } from '../../utils/format'
import { EditTagsControl } from './components/EditTagsControl'
import { ReportNotice } from './components/ReportNotices'
import { ReportSidebar } from './components/ReportSidebar'
import styles from './ReportDetailPage.module.css'

function HeaderAction({ report, user }) {
  if (canEditReport(report, user)) {
    return (
      <Link to={`/reports/${report.id}/edit`} className={buttons.secondary}>
        Edit Report
      </Link>
    )
  }
  if (report.workOrder && report.technicianIds.includes(user.id)) {
    return (
      <Link to={`/work-orders/${report.workOrder.id}`} className={buttons.primary}>
        Open work order →
      </Link>
    )
  }
  if (user.role === ROLES.ADMINISTRATOR && report.status === REPORT_STATUS.PENDING) {
    return (
      <Link to={`/review?report=${report.id}`} className={buttons.primary}>
        Review this report →
      </Link>
    )
  }
  return null
}

function ReportDetail({ id }) {
  const { state } = useLocation()
  const { user } = useCurrentUser()
  const fetchReport = useCallback(() => getReport(id), [id])
  const { data: report, error, reload, setData } = useAsyncData(fetchReport)
  const handleLinkExpired = useFreshPhotoLinks(reload)

  if (error?.status === 404) {
    return (
      <div className={styles.message}>
        <h1>Report not found</h1>
        <p>
          It does not exist, or you cannot see it right now. Reports are hidden while an
          administrator reviews them.
        </p>
        <Link to="/forum">← Back to forum</Link>
      </div>
    )
  }
  if (!report) {
    return error ? (
      <div className={styles.message} role="alert">
        <p>The report could not be loaded. Please try again.</p>
        <button type="button" className={buttons.secondary} onClick={reload}>
          Try again
        </button>
      </div>
    ) : (
      <p className={styles.message} role="status">
        Loading report…
      </p>
    )
  }

  // Lists can pass where "Back" goes, e.g. History with its filters.
  const backTo = state?.backTo ?? (report.status === REPORT_STATUS.CLOSED ? '/history' : '/forum')

  // An edit that waits for review carries its own tags, so they are decided there.
  const canEditTags =
    user.role === ROLES.ADMINISTRATOR &&
    [REPORT_STATUS.PENDING, REPORT_STATUS.APPROVED].includes(report.status) &&
    !report.pendingRevision

  return (
    <article>
      <Link to={backTo}>← Back to {backTo.startsWith('/history') ? 'history' : 'forum'}</Link>

      <header className={styles.header}>
        <div className={styles.heading}>
          <p className={styles.small}>Report #{report.id}</p>
          <div className={styles.titleRow}>
            <h1>
              {report.isUpdated && '[Updated] '}
              {report.title}
            </h1>
            <StatusBadge report={report} />
          </div>
          <p className={styles.author}>
            <Avatar user={report.requester} size={26} />
            <span>
              Posted by <strong>{report.requester.fullName}</strong> ·{' '}
              <time dateTime={report.createdAt} title={formatDateTime(report.createdAt)}>
                {timeAgo(report.createdAt)}
              </time>
            </span>
          </p>
        </div>
        <div className={styles.action}>
          <HeaderAction report={report} user={user} />
        </div>
      </header>

      <div className={styles.layout}>
        <div className={styles.main}>
          <ReportNotice report={report} isAuthor={report.requesterId === user.id} />
          <ReportFacts
            location={report.location}
            tags={report.tags}
            tagsAction={
              canEditTags && (
                <EditTagsControl report={report} onUpdated={setData} onFailed={reload} />
              )
            }
            dateLabel="Posted on"
            date={report.createdAt}
          />
          <section>
            <SectionTitle>Description</SectionTitle>
            <p className={styles.userText}>{report.description}</p>
          </section>
          {report.attachments.length > 0 && (
            <section>
              <SectionTitle>Photos and files</SectionTitle>
              <AttachmentList
                attachments={report.attachments}
                onLinkExpired={handleLinkExpired}
              />
            </section>
          )}
          {report.closure && (
            <ClosureDetails closure={report.closure} onLinkExpired={handleLinkExpired} />
          )}
        </div>

        <ReportSidebar report={report} user={user} onUpdated={setData} onFailed={reload} />
      </div>
    </article>
  )
}

// S03 – Report detail (Wireframes-updated.pdf p.5–7, PA3 §6.2.2).
export function ReportDetailPage() {
  const { id } = useParams()
  const { key } = useLocation() // a notification about the page you are on loads it again
  return <ReportDetail key={key} id={id} />
}
