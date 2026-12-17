import { useCallback, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { closeWorkOrder, getWorkOrder } from '../../api/workOrders'
import buttons from '../../components/common/buttons.module.css'
import { isOpenWorkOrder, ROLES, WORK_ORDER_STATUS } from '../../constants/domain'
import { useAsyncData } from '../../hooks/useAsyncData'
import { useCurrentUser } from '../../hooks/useCurrentUser'
import { useFlash } from '../../hooks/useFlash'
import { useFreshPhotoLinks } from '../../hooks/useFreshPhotoLinks'
import { CloseOrderDialog } from './components/CloseOrderDialog'
import { WorkOrderHeader } from './components/WorkOrderHeader'
import { WorkOrderMain } from './components/WorkOrderMain'
import { WorkOrderSidebar } from './components/WorkOrderSidebar'
import styles from './WorkOrderDetailPage.module.css'

function WorkOrderDetail({ id }) {
  const { user } = useCurrentUser()
  const { state } = useLocation()
  const navigate = useNavigate()
  const showFlash = useFlash()
  const [closing, setClosing] = useState(false) // S10 is open
  const fetchWorkOrder = useCallback(() => getWorkOrder(id), [id])
  const { data: workOrder, error, reload, setData } = useAsyncData(fetchWorkOrder)
  const handleLinkExpired = useFreshPhotoLinks(reload)
  const isAdmin = user.role === ROLES.ADMINISTRATOR

  if (error?.status === 404) {
    return (
      <div className={styles.message}>
        <h1>Work order not found</h1>
        <p>It does not exist, or it is not assigned to you.</p>
        <Link to="/checklist">← Back to checklist</Link>
      </div>
    )
  }
  if (!workOrder) {
    return error ? (
      <div className={styles.message} role="alert">
        <p>The work order could not be loaded. Please try again.</p>
        <button type="button" className={buttons.secondary} onClick={reload}>
          Try again
        </button>
      </div>
    ) : (
      <p className={styles.message} role="status">
        Loading work order…
      </p>
    )
  }

  // Lists pass where "Back" goes, with their filters (PA3 §6.2.5, row 1).
  const backTo =
    state?.backTo ?? (workOrder.status === WORK_ORDER_STATUS.CLOSED ? '/history' : '/checklist')
  let backLabel = isAdmin ? 'Back to maintenance checklist' : 'Back to checklist'
  if (backTo.startsWith('/history')) backLabel = 'Back to history'

  // From S10. Other errors are thrown, and the pop-up shows them.
  const handleCloseOrder = async (values) => {
    let result
    try {
      result = await closeWorkOrder(workOrder.id, values)
    } catch (failure) {
      if (failure.status !== 409 && failure.status !== 404) throw failure
      // It was closed, put on hold or given to someone else meanwhile.
      setClosing(false)
      showFlash(failure.message)
      reload()
      return
    }
    showFlash(
      result.emailStatus === 'failed'
        ? 'Work order closed. The email to the requester could not be sent.'
        : 'Work order closed.',
      { afterNavigation: true },
    )
    navigate(backTo.startsWith('/checklist') ? backTo : '/checklist')
  }

  return (
    <article>
      <WorkOrderHeader
        workOrder={workOrder}
        back={{ to: backTo, label: backLabel }}
        onCloseOrder={isOpenWorkOrder(workOrder) ? () => setClosing(true) : undefined}
      />
      <div className={styles.layout}>
        <WorkOrderMain workOrder={workOrder} user={user} onLinkExpired={handleLinkExpired} />
        <WorkOrderSidebar
          workOrder={workOrder}
          user={user}
          onUpdated={setData}
          onFailed={reload}
        />
      </div>
      {closing && (
        <CloseOrderDialog
          order={{ id: `WO-${workOrder.id}`, title: workOrder.title }}
          onSubmit={handleCloseOrder}
          onClose={() => setClosing(false)}
        />
      )}
    </article>
  )
}

// S09 – Work order detail (Wireframes-updated.pdf p.10 technician, p.11 admin; PA3 §6.2.5).
export function WorkOrderDetailPage() {
  const { id } = useParams()
  const { key } = useLocation() // a notification about the page you are on loads it again
  return <WorkOrderDetail key={key} id={id} />
}
