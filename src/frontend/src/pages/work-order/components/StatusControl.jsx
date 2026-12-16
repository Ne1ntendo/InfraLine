import { useId, useRef, useState } from 'react'
import { updateWorkOrderStatus } from '../../../api/workOrders'
import buttons from '../../../components/common/buttons.module.css'
import { FieldError } from '../../../components/common/FieldError'
import fields from '../../../components/common/fields.module.css'
import { SectionTitle } from '../../../components/report/SectionTitle'
import { WORK_ORDER_STATUS, WORK_ORDER_STATUS_LABELS } from '../../../constants/domain'
import { useFlash } from '../../../hooks/useFlash'
import styles from '../WorkOrderDetailPage.module.css'

const OPTIONS = [WORK_ORDER_STATUS.ASSIGNED, WORK_ORDER_STATUS.IN_PROGRESS]

/**
 * Status and "Save changes" (PA3 §6.2.5, rows 5–6). The status only moves forward
 * from Assigned to In progress, and Save is disabled until it is changed.
 * @param {(workOrder: object) => void} props.onUpdated
 * @param {() => void} props.onFailed  the work order changed meanwhile, load it again
 */
export function StatusControl({ workOrder, onUpdated, onFailed }) {
  const showFlash = useFlash()
  const id = useId()
  const selectRef = useRef(null)
  const [selected, setSelected] = useState(null) // null = not touched
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState(null)
  const { status } = workOrder
  const value = status === WORK_ORDER_STATUS.ASSIGNED ? (selected ?? status) : status

  const save = async () => {
    if (saving) return
    setSaving(true)
    setError(null)
    try {
      onUpdated(await updateWorkOrderStatus(workOrder.id, value))
      setSelected(null)
      showFlash('Status updated.')
      selectRef.current?.focus() // Save is disabled again
    } catch (failure) {
      if (failure.status === 409 || failure.status === 404) {
        // It was closed, put on hold or given to someone else meanwhile.
        showFlash(failure.message)
        setSelected(null)
        onFailed()
      } else {
        setError('The status could not be saved. Please try again.')
      }
    }
    setSaving(false)
  }

  return (
    <>
      <SectionTitle id={`${id}-label`}>Status</SectionTitle>
      <select
        ref={selectRef}
        className={fields.control}
        value={value}
        onChange={(event) => {
          setSelected(event.target.value)
          setError(null)
        }}
        aria-labelledby={`${id}-label`}
        aria-describedby={`${id}-hint`}
      >
        {OPTIONS.map((option) => (
          <option
            key={option}
            value={option}
            disabled={
              option === WORK_ORDER_STATUS.ASSIGNED && status === WORK_ORDER_STATUS.IN_PROGRESS
            }
          >
            {WORK_ORDER_STATUS_LABELS[option]}
          </option>
        ))}
      </select>
      <p id={`${id}-hint`} className={styles.small}>
        Assigned · In progress
      </p>
      <button
        type="button"
        className={`${buttons.primary} ${styles.wide}`}
        disabled={value === status}
        aria-disabled={saving || undefined}
        onClick={save}
      >
        {saving ? 'Saving…' : 'Save changes'}
      </button>
      <div role="alert">
        <FieldError messages={error ? [error] : undefined} />
      </div>
    </>
  )
}
