import { useId, useState } from 'react'
import { Avatar } from '../../../components/common/Avatar'
import buttons from '../../../components/common/buttons.module.css'
import fields from '../../../components/common/fields.module.css'
import badge from '../../../components/report/StatusBadge.module.css'
import { SectionTitle } from '../../../components/report/SectionTitle'
import { WORK_ORDER_STATUS, WORK_ORDER_STATUS_LABELS } from '../../../constants/domain'
import styles from '../WorkOrderDetailPage.module.css'

const OPTIONS = [WORK_ORDER_STATUS.ASSIGNED, WORK_ORDER_STATUS.IN_PROGRESS]

// Status control (PA3 §6.2.5, rows 5–6): the status only moves forward from
// Assigned to In progress, and Save is disabled until it is changed.
function StatusControl({ status, onSave }) {
  const id = useId()
  const [selected, setSelected] = useState(status)
  const changed = selected !== status

  return (
    <>
      <SectionTitle id={`${id}-label`}>Status</SectionTitle>
      <select
        className={fields.control}
        value={selected}
        onChange={(event) => setSelected(event.target.value)}
        aria-labelledby={`${id}-label`}
        aria-describedby={`${id}-hint`}
      >
        {OPTIONS.map((option) => (
          <option
            key={option}
            value={option}
            disabled={option === WORK_ORDER_STATUS.ASSIGNED && status === WORK_ORDER_STATUS.IN_PROGRESS}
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
        disabled={!changed}
        onClick={() => onSave(selected)}
      >
        Save changes
      </button>
    </>
  )
}

// Right panel of S09. Technicians see "(you)" next to their own name; in this
// static page the first technician is the signed-in one.
export function WorkOrderSidebar({ order, isAdmin, status, onSaveStatus }) {
  const isClosed = status === WORK_ORDER_STATUS.CLOSED

  return (
    <aside className={styles.sidebar} aria-label="Work order status">
      <section>
        {isClosed ? (
          <>
            <SectionTitle>Status</SectionTitle>
            <span className={badge.badge}>{WORK_ORDER_STATUS_LABELS[status]}</span>
            <p className={styles.small}>Closed work orders are kept in History.</p>
          </>
        ) : (
          // key: the control starts again from the saved status.
          <StatusControl key={status} status={status} onSave={onSaveStatus} />
        )}
      </section>

      <section>
        <SectionTitle>Priority</SectionTitle>
        <strong>{order.priority}</strong>
      </section>

      <section>
        <SectionTitle>Technician(s)</SectionTitle>
        <ul className={styles.people}>
          {['[Technician name]', '[Technician name]'].map((name, index) => (
            <li key={index}>
              <Avatar user={{ fullName: 'T N' }} size={28} />
              <span>
                {name}
                {!isAdmin && index === 0 && ' (you)'}
              </span>
            </li>
          ))}
        </ul>
      </section>
    </aside>
  )
}
