import { Link, useLocation } from 'react-router-dom'
import { Avatar } from '../../../components/common/Avatar'
import { ImagePlaceholder } from '../../../components/common/ImagePlaceholder'
import { WORK_ORDER_STATUS } from '../../../constants/domain'
import { formatDateTime, timeAgo } from '../../../utils/format'
import styles from './WorkOrderCard.module.css'

function Technicians({ technicians }) {
  const [first, ...rest] = technicians
  return (
    <>
      <span className={styles.avatars}>
        {technicians.slice(0, 2).map((technician) => (
          <Avatar key={technician.id} user={technician} size={26} />
        ))}
      </span>
      <span title={technicians.map((technician) => technician.fullName).join(', ')}>
        {first?.fullName ?? 'Nobody'}
        {rest.length > 0 && ` +${rest.length}`}
      </span>
    </>
  )
}

// One work order card (S08 wireframes). Opens S09. Administrators see who works on
// it, technicians who assigned it.
export function WorkOrderCard({ workOrder, isAdmin }) {
  const { search } = useLocation()
  const { id, title, status, priority, tags, location, technicians, assignedBy, photoCount } =
    workOrder
  const started = status === WORK_ORDER_STATUS.IN_PROGRESS
  const since = (started && workOrder.startedAt) || workOrder.createdAt
  const time = (
    <time dateTime={since} title={formatDateTime(since)}>
      {timeAgo(since)}
    </time>
  )

  return (
    <article className={styles.card} data-priority={priority}>
      <div className={styles.body}>
        <div className={styles.text}>
          <div className={styles.top}>
            <span className={styles.priority}>{priority ?? 'No priority'}</span>
            {tags.map((tag) => (
              <span key={tag} className={styles.tag}>
                {tag}
              </span>
            ))}
            <span className={styles.id}>WO-{id}</span>
          </div>
          <h3 className={styles.title}>{title}</h3>
          <p className={styles.location}>{location.path}</p>
        </div>
        {photoCount > 0 && (
          <ImagePlaceholder
            label={`${photoCount} file${photoCount === 1 ? '' : 's'} attached`}
          />
        )}
      </div>
      <div className={styles.bottom}>
        {isAdmin ? (
          <span className={styles.people}>
            <Technicians technicians={technicians} />
            <span>
              · {started ? 'started' : 'assigned'} {time}
            </span>
          </span>
        ) : (
          <span>
            {started ? 'Started' : 'Assigned'} {time}
            {!started && assignedBy && ` by ${assignedBy.fullName}`}
          </span>
        )}
        {/* backTo: "Back to checklist" returns to the same filters. */}
        <Link
          to={`/work-orders/${id}`}
          state={{ backTo: `/checklist${search}` }}
          className={styles.view}
          aria-label={`View WO-${id}, ${title}`}
        >
          View →
        </Link>
      </div>
    </article>
  )
}
