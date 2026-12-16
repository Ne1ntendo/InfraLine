import { useState } from 'react'
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { ROLES, WORK_ORDER_STATUS } from '../../constants/domain'
import { useCurrentUser } from '../../hooks/useCurrentUser'
import { useFlash } from '../../hooks/useFlash'
import { CloseOrderDialog } from './components/CloseOrderDialog'
import { WorkOrderHeader } from './components/WorkOrderHeader'
import { WorkOrderMain } from './components/WorkOrderMain'
import { WorkOrderSidebar } from './components/WorkOrderSidebar'
import styles from './WorkOrderDetailPage.module.css'

// Text of the wireframe. When the page is connected, replace it with the work
// order from GET /work-orders/{id}.
const SAMPLE = {
  id: '[WO-ID]',
  title: '[Report title]',
  location: '[Campus › Block › Floor › Room]',
  priority: 'High',
  tags: ['[Tag]', '[Tag]'],
}

// Static only: ?state=assigned | in_progress | closed picks which version of the
// screen is shown. The wireframe draws in_progress, which is the default.
const STATES = [
  WORK_ORDER_STATUS.ASSIGNED,
  WORK_ORDER_STATUS.IN_PROGRESS,
  WORK_ORDER_STATUS.CLOSED,
]

function WorkOrderView({ initialStatus }) {
  const { user } = useCurrentUser()
  const { state } = useLocation()
  const navigate = useNavigate()
  const showFlash = useFlash()
  const isAdmin = user.role === ROLES.ADMINISTRATOR
  // The status that was last saved. Only held in this page, nothing is stored.
  const [status, setStatus] = useState(initialStatus)
  const [closing, setClosing] = useState(false) // S10 is open
  const isClosed = status === WORK_ORDER_STATUS.CLOSED

  // Lists can pass where "Back" goes, e.g. History (PA3 §6.2.5, row 1).
  const fromHistory = state?.backTo?.startsWith('/history')
  const back = fromHistory
    ? { to: state.backTo, label: 'Back to history' }
    : { to: '/checklist', label: isAdmin ? 'Back to maintenance checklist' : 'Back to checklist' }

  const handleSaveStatus = (nextStatus) => {
    setStatus(nextStatus)
    showFlash('Status updated.')
  }

  // Static: a valid S10 form shows the message and goes to the checklist, as PA3
  // §6.2.6 says. Nothing is closed.
  const handleClosed = () => {
    showFlash('Work order closed.', { afterNavigation: true })
    navigate('/checklist')
  }

  return (
    <article>
      <WorkOrderHeader
        order={SAMPLE}
        status={status}
        back={back}
        onCloseOrder={isClosed ? undefined : () => setClosing(true)}
      />
      <div className={styles.layout}>
        <WorkOrderMain order={SAMPLE} isAdmin={isAdmin} isClosed={isClosed} />
        <WorkOrderSidebar
          order={SAMPLE}
          isAdmin={isAdmin}
          status={status}
          onSaveStatus={handleSaveStatus}
        />
      </div>
      {closing && (
        <CloseOrderDialog
          order={SAMPLE}
          onClose={() => setClosing(false)}
          onClosed={handleClosed}
        />
      )}
    </article>
  )
}

// S09 – Work order detail (Wireframes-updated.pdf p.10 technician, p.11 admin; PA3 §6.2.5).
// STATIC: it shows the wireframe with placeholder text and makes no API calls.
export function WorkOrderDetailPage() {
  const [params] = useSearchParams()
  const requested = params.get('state')
  const initialStatus = STATES.includes(requested) ? requested : WORK_ORDER_STATUS.IN_PROGRESS
  // key: opening another ?state= starts the page again from that state.
  return <WorkOrderView key={initialStatus} initialStatus={initialStatus} />
}
