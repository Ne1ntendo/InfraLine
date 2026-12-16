import { Link } from 'react-router-dom'
import buttons from '../../../components/common/buttons.module.css'
import { WORK_ORDER_STATUS_LABELS } from '../../../constants/domain'
import styles from '../WorkOrderDetailPage.module.css'

// Top of S09: back link, work order id and location, title, chips and the
// Close Work Order button (hidden when `onCloseOrder` is not given).
export function WorkOrderHeader({ workOrder, back, onCloseOrder }) {
  const { id, title, location, status, priority, tags } = workOrder
  return (
    <>
      <Link to={back.to}>← {back.label}</Link>
      <header className={styles.header}>
        <div className={styles.heading}>
          <p className={styles.small}>
            WO-{id} · {location.path}
          </p>
          <h1>{title}</h1>
          <ul className={styles.chips} aria-label="Work order summary">
            <li className={styles.chip}>{WORK_ORDER_STATUS_LABELS[status]}</li>
            {priority && <li className={`${styles.chip} ${styles.priority}`}>{priority}</li>}
            {tags.map((tag) => (
              <li key={tag} className={`${styles.chip} ${styles.tag}`}>
                {tag}
              </li>
            ))}
          </ul>
        </div>
        {onCloseOrder && (
          <div className={styles.action}>
            <button
              type="button"
              className={buttons.primary}
              onClick={onCloseOrder}
              aria-haspopup="dialog"
            >
              Close Work Order
            </button>
          </div>
        )}
      </header>
    </>
  )
}
