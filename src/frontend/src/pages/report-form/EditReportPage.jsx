import { useCallback } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { getLocationPath } from '../../api/catalog'
import { getReport, submitReportEdit } from '../../api/reports'
import buttons from '../../components/common/buttons.module.css'
import { canEditReport, getStatusLabel } from '../../constants/domain'
import { useAsyncData } from '../../hooks/useAsyncData'
import { useCurrentUser } from '../../hooks/useCurrentUser'
import { useFlash } from '../../hooks/useFlash'
import { ReportForm } from './ReportForm'
import styles from './ReportFormPage.module.css'

const NEXT_STEPS = [
  'Your report is hidden; work order paused.',
  'An administrator reviews your edit.',
  'Approved: back as “[Updated] …”, Assigned.',
  'Rejected: the original is restored.',
  'You are notified either way.',
]

async function loadForm(id) {
  const report = await getReport(id)
  return { report, locationPath: await getLocationPath(report.location) }
}

function EditReport({ id }) {
  const { user } = useCurrentUser()
  const navigate = useNavigate()
  const showFlash = useFlash()
  const fetchForm = useCallback(() => loadForm(id), [id])
  const { data, error, reload } = useAsyncData(fetchForm)
  const reportUrl = `/reports/${id}`

  if (!data) {
    if (!error) {
      return (
        <p className={styles.message} role="status">
          Loading report…
        </p>
      )
    }
    return (
      <div className={styles.message} role="alert">
        <p>
          {error.status === 404
            ? 'This report does not exist, or you cannot see it.'
            : 'The report could not be loaded. Please try again.'}
        </p>
        {error.status === 404 ? (
          <Link to="/forum">← Back to forum</Link>
        ) : (
          <button type="button" className={buttons.secondary} onClick={reload}>
            Try again
          </button>
        )}
      </div>
    )
  }

  const { report, locationPath } = data

  if (!canEditReport(report, user)) {
    return (
      <div className={styles.message}>
        <h1>This report cannot be edited</h1>
        <p>
          Only the author can edit a report, while it is on the forum and no other edit is waiting
          for review.
        </p>
        <Link to={reportUrl}>← Back to report</Link>
      </div>
    )
  }

  const handleSubmit = async (values) => {
    await submitReportEdit(report.id, values)
    showFlash('Your edit was sent for review.', { afterNavigation: true })
    navigate(reportUrl)
  }

  return (
    <>
      <Link to={reportUrl}>← Back to report</Link>
      <header className={styles.heading}>
        <h1>Edit report</h1>
        <p>
          Report #{report.id} · current status: {getStatusLabel(report)}
        </p>
      </header>
      <ReportForm
        initialValues={{
          title: report.title,
          description: report.description,
          locationPath,
          tagIds: report.tagIds,
          attachments: report.attachments,
        }}
        onSubmit={handleSubmit}
        submitLabel="Submit edit"
        failureText="Your edit could not be sent. Please try again."
        cancelTo={reportUrl}
        nextSteps={NEXT_STEPS}
      />
    </>
  )
}

// S04 – Edit report (Wireframes-updated.pdf p.8). Same form as S02.
export function EditReportPage() {
  const { id } = useParams()
  return <EditReport key={id} id={id} />
}
