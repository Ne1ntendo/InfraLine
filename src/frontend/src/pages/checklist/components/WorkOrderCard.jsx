import { Link } from 'react-router-dom'
import { Avatar } from '../../../components/common/Avatar'
import { ImagePlaceholder } from '../../../components/common/ImagePlaceholder'
import styles from './WorkOrderCard.module.css'

// One work order card (S08 wireframes). Static: the text is the wireframe's
// placeholder text. When the page is connected, replace it with the work order.
// `status` is 'assigned' or 'in_progress'; `manyTechnicians` adds the "+1".
export function WorkOrderCard({ priority, status, isAdmin, manyTechnicians }) {
  const started = status === 'in_progress'

  let footer
  if (isAdmin) {
    footer = (
      <span className={styles.people}>
        <span className={styles.avatars}>
          <Avatar user={{ fullName: 'T N' }} size={26} />
          {manyTechnicians && <Avatar user={{ fullName: 'T N' }} size={26} />}
        </span>
        [Technician name]
        {manyTechnicians && ' +1'} · {started ? 'started' : 'assigned'} [time ago]
      </span>
    )
  } else {
    footer = <span>{started ? 'Started [time ago]' : 'Assigned [time ago] by [Admin name]'}</span>
  }

  return (
    <article className={styles.card} data-priority={priority}>
      <div className={styles.body}>
        <div className={styles.text}>
          <div className={styles.top}>
            <span className={styles.priority}>{priority}</span>
            <span className={styles.tag}>[Tag]</span>
            <span className={styles.id}>[WO-ID]</span>
          </div>
          <h3 className={styles.title}>[Report title]</h3>
          <p className={styles.location}>[Campus › Block › Floor › Room]</p>
        </div>
        <ImagePlaceholder width={140} height={104} />
      </div>
      <div className={styles.bottom}>
        {footer}
        {/* Static link: S09 is still a placeholder, so the id is a stand-in. */}
        <Link to="/work-orders/1" className={styles.view} aria-label={`View work order, ${priority} priority`}>
          View →
        </Link>
      </div>
    </article>
  )
}
