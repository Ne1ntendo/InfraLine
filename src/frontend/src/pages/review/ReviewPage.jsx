import { useCallback, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { getPendingReports } from '../../api/moderation'
import { getReport } from '../../api/reports'
import { getWorkOrder } from '../../api/workOrders'
import buttons from '../../components/common/buttons.module.css'
import { REPORT_STATUS } from '../../constants/domain'
import { useAsyncData } from '../../hooks/useAsyncData'
import { useFlash } from '../../hooks/useFlash'
import { useFreshPhotoLinks } from '../../hooks/useFreshPhotoLinks'
import { refreshHeaderCounts } from '../../hooks/useHeaderCounts'
import { ReportVersions } from './components/ReportVersions'
import { ReviewPanel } from './components/ReviewPanel'
import { ReviewQueue } from './components/ReviewQueue'
import styles from './ReviewPage.module.css'

// An edited report already has a work order, whose notes S07 has to show.
async function loadReview(id) {
  const report = await getReport(id)
  const workOrder = report.workOrder && (await getWorkOrder(report.workOrder.id))
  return { report, notes: workOrder?.notes }
}

function LoadError({ text, onRetry }) {
  return (
    <div className={styles.message} role="alert">
      <p>{text}</p>
      <button type="button" className={buttons.secondary} onClick={onRetry}>
        Try again
      </button>
    </div>
  )
}

// Middle and right column for the selected report.
function SelectedReport({ id, onApproved, onDone }) {
  const fetchReview = useCallback(() => loadReview(id), [id])
  const { data, error, reload } = useAsyncData(fetchReview)
  const handleLinkExpired = useFreshPhotoLinks(reload)

  if (!data) {
    if (error) {
      const text =
        error.status === 404 ? 'This report does not exist.' : 'The report could not be loaded.'
      return <LoadError text={text} onRetry={reload} />
    }
    return (
      <p className={styles.message} role="status">
        Loading report…
      </p>
    )
  }
  if (data.report.status !== REPORT_STATUS.PENDING) {
    return (
      <div className={styles.message}>
        <p>Report #{id} is not waiting for approval. It may already have been reviewed.</p>
        <Link to={`/reports/${id}`}>Open the report</Link>
      </div>
    )
  }
  return (
    <>
      <ReportVersions report={data.report} onLinkExpired={handleLinkExpired} />
      <ReviewPanel
        report={data.report}
        currentNotes={data.notes}
        onApproved={onApproved}
        onDone={onDone}
      />
    </>
  )
}

// S06 – Report moderation (Wireframes-updated.pdf p.9, PA3 §6.2.3).
// The selected report is in the address: /review?report=12.
export function ReviewPage() {
  const showFlash = useFlash()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const [sort, setSort] = useState('oldest')
  const fetchQueue = useCallback(() => getPendingReports(sort), [sort])
  const { data: queue, error, loading, reload, setData: setQueue } = useAsyncData(fetchQueue)

  const requestedId = Number(params.get('report')) || null
  const selectedId = requestedId ?? queue?.[0]?.id

  const select = (id) => setParams(id ? { report: id } : {}, { replace: true })

  const handleSortChange = (value) => {
    if (selectedId) select(selectedId) // keep the open report when the order changes
    setSort(value)
  }

  // Its work order is now on the checklist, so go there (PA3 §6.2.3, row 9).
  const handleApproved = (message) => {
    showFlash(message, { afterNavigation: true })
    refreshHeaderCounts()
    navigate('/checklist')
  }

  // Rejected, or reviewed by another administrator: go on with the next report.
  const handleDone = (message) => {
    const index = queue.findIndex((report) => report.id === selectedId)
    const rest = queue.filter((report) => report.id !== selectedId)
    showFlash(message, { afterNavigation: true })
    setQueue(rest)
    select((rest[index] ?? rest.at(-1))?.id)
    reload()
    refreshHeaderCounts()
    window.scrollTo({ top: 0 })
  }

  let content
  if (!queue) {
    content = error ? (
      <LoadError text="The reports could not be loaded." onRetry={reload} />
    ) : (
      <p className={styles.message} role="status">
        Loading reports…
      </p>
    )
  } else if (queue.length === 0 && !requestedId) {
    content = <p className={styles.message}>There are no pending reports at this time.</p>
  } else {
    content = (
      <div className={styles.columns}>
        <ReviewQueue
          reports={queue}
          loading={loading}
          selectedId={selectedId}
          sort={sort}
          onSortChange={handleSortChange}
        />
        <SelectedReport
          key={selectedId}
          id={selectedId}
          onApproved={handleApproved}
          onDone={handleDone}
        />
      </div>
    )
  }

  return (
    // data-wide-page: three columns need more room than the other pages (App.css).
    <div data-wide-page>
      <header className={styles.heading}>
        <h1>Review reports</h1>
        <p>
          Pick a report, set its priority and technician(s), then approve it to put it on the forum,
          or reject it with a reason.
        </p>
      </header>
      {content}
    </div>
  )
}
