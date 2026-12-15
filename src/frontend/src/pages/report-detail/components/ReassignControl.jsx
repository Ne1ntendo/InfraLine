import { useState } from 'react'
import { getWorkOrder, setAssignments } from '../../../api/workOrders'
import { AssignDialog } from '../../../components/assign/AssignDialog'
import buttons from '../../../components/common/buttons.module.css'
import { FieldError } from '../../../components/common/FieldError'
import { useFlash } from '../../../hooks/useFlash'
import styles from '../ReportDetailPage.module.css'

// Administrator: opens S07 with the current technicians and notes.
export function ReassignControl({ report, onUpdated, onFailed }) {
  const showFlash = useFlash()
  const [workOrder, setWorkOrder] = useState(null) // set while the pop-up is open
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const open = async () => {
    if (loading) return
    setLoading(true)
    setError(null)
    try {
      // The report detail has no notes, so they come from the work order.
      setWorkOrder(await getWorkOrder(report.workOrder.id))
    } catch (failure) {
      setError(failure.message)
    } finally {
      setLoading(false)
    }
  }

  const assign = async ({ technicians, notes }) => {
    try {
      const technicianIds = technicians.map((technician) => technician.id)
      onUpdated(await setAssignments(workOrder.id, { technicianIds, notes }))
    } catch (failure) {
      if (failure.status !== 409) throw failure
      // No longer possible, e.g. the work order was just closed. The message goes
      // to the top of the page, because this control may disappear after reloading.
      setWorkOrder(null)
      showFlash(failure.message)
      onFailed()
      return
    }
    setWorkOrder(null)
    showFlash('Technician(s) updated.')
  }

  return (
    <>
      <button
        type="button"
        className={`${buttons.secondary} ${styles.wideButton}`}
        onClick={open}
        // Not `disabled`: that would drop the focus, which has to return here later.
        aria-disabled={loading || undefined}
      >
        {loading ? 'Loading…' : 'Reassign technician(s)'}
      </button>
      <div role="alert">
        <FieldError messages={error && [error]} />
      </div>
      {workOrder && (
        <AssignDialog
          report={report}
          technicians={workOrder.technicians}
          notes={workOrder.notes}
          onAssign={assign}
          onClose={() => setWorkOrder(null)}
        />
      )}
    </>
  )
}
