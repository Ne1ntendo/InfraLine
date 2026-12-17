import { Avatar } from '../../../components/common/Avatar'
import badge from '../../../components/report/StatusBadge.module.css'
import { SectionTitle } from '../../../components/report/SectionTitle'
import {
  isOpenWorkOrder,
  WORK_ORDER_STATUS,
  WORK_ORDER_STATUS_LABELS,
  WORK_ORDER_STATUS_TONES,
} from '../../../constants/domain'
import styles from '../WorkOrderDetailPage.module.css'
import { StatusControl } from './StatusControl'

// Right panel of S09. Technicians see "(you)" next to their own name.
export function WorkOrderSidebar({ workOrder, user, onUpdated, onFailed }) {
  const { status, priority, technicians } = workOrder

  return (
    <aside className={styles.sidebar} aria-label="Work order status">
      <section>
        {isOpenWorkOrder(workOrder) ? (
          <StatusControl workOrder={workOrder} onUpdated={onUpdated} onFailed={onFailed} />
        ) : (
          <>
            <SectionTitle>Status</SectionTitle>
            <span className={badge.badge} data-tone={WORK_ORDER_STATUS_TONES[status]}>
              {WORK_ORDER_STATUS_LABELS[status]}
            </span>
            {status === WORK_ORDER_STATUS.CLOSED && (
              <p className={styles.small}>Closed work orders are kept in History.</p>
            )}
          </>
        )}
      </section>

      <section>
        <SectionTitle>Priority</SectionTitle>
        <strong>{priority ?? 'Not set'}</strong>
      </section>

      <section>
        <SectionTitle>Technician(s)</SectionTitle>
        {technicians.length === 0 ? (
          <p>Nobody</p>
        ) : (
          <ul className={styles.people}>
            {technicians.map((technician) => (
              <li key={technician.id}>
                <Avatar user={technician} size={28} />
                <span>
                  {technician.fullName}
                  {technician.id === user.id && ' (you)'}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </aside>
  )
}
