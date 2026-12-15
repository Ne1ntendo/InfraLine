import { Link, useNavigate } from 'react-router-dom'
import { createReport } from '../../api/reports'
import { useFlash } from '../../hooks/useFlash'
import { ReportForm } from './ReportForm'
import styles from './ReportFormPage.module.css'

const NEXT_STEPS = [
  'An administrator reviews your report.',
  'They set a priority and assign technician(s).',
  'Your report appears on the forum and you get a notification.',
]

// S02 – Create report (Wireframes-updated.pdf p.4, PA3 §6.2.1).
export function CreateReportPage() {
  const navigate = useNavigate()
  const showFlash = useFlash()

  const handleSubmit = async (values) => {
    await createReport(values)
    showFlash('Your report was sent for review.', { afterNavigation: true })
    navigate('/forum')
  }

  return (
    <>
      <Link to="/forum">← Back to forum</Link>
      <header className={styles.heading}>
        <h1>Create report</h1>
        <p>Tell us what is broken and where. Fields marked * are required.</p>
      </header>
      <ReportForm
        onSubmit={handleSubmit}
        submitLabel="Submit report"
        failureText="Your report could not be sent. Please try again."
        cancelTo="/forum"
        nextSteps={NEXT_STEPS}
      />
    </>
  )
}
