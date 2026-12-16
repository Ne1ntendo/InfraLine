import { ROLES } from '../../constants/domain'
import { useCurrentUser } from '../../hooks/useCurrentUser'
import { ChecklistToolbar } from './components/ChecklistToolbar'
import { StatusColumn } from './components/StatusColumn'
import { WorkOrderCard } from './components/WorkOrderCard'
import styles from './ChecklistPage.module.css'

const LEVELS = ['High', 'Medium', 'Low']
// Which card shows two technicians in the administrator wireframe.
const TWO_TECHNICIANS = { assigned: 'High', in_progress: 'Medium' }

// S08 – Maintenance checklist (S08 wireframes, PA3 §6.1). STATIC: it shows the
// wireframe with placeholder text and makes no API calls. The role only picks
// the technician or administrator version.
export function ChecklistPage() {
  const { user } = useCurrentUser()
  const isAdmin = user.role === ROLES.ADMINISTRATOR
  const toolbar = <ChecklistToolbar isAdmin={isAdmin} />

  const cards = (status) =>
    LEVELS.map((priority) => (
      <li key={priority}>
        <WorkOrderCard
          priority={priority}
          status={status}
          isAdmin={isAdmin}
          manyTechnicians={TWO_TECHNICIANS[status] === priority}
        />
      </li>
    ))

  return (
    <section aria-labelledby="checklist-title">
      <header className={styles.heading}>
        <div>
          <h1 id="checklist-title">Maintenance checklist</h1>
          <p>
            {isAdmin
              ? 'Every open work order in the system, grouped by status. Closed work orders are in History.'
              : 'Work orders assigned to you, grouped by status.'}
          </p>
        </div>
        {!isAdmin && toolbar}
      </header>
      {isAdmin && <div className={styles.adminToolbar}>{toolbar}</div>}

      <p className={styles.legend}>
        {LEVELS.map((level) => (
          <span key={level} className={styles.level} data-priority={level}>
            {level}
          </span>
        ))}
        <span>
          · Open a work order to{' '}
          {isAdmin ? 'see its details or change its status.' : 'change its status.'}
        </span>
      </p>

      <div className={styles.columns}>
        <StatusColumn
          id="checklist-assigned"
          title="Assigned"
          hint={isAdmin ? 'Not started by the technician yet' : 'Not started yet'}
        >
          {cards('assigned')}
        </StatusColumn>
        <StatusColumn
          id="checklist-in-progress"
          title="In progress"
          hint={isAdmin ? 'Being worked on' : 'You are working on these'}
        >
          {cards('in_progress')}
        </StatusColumn>
      </div>
    </section>
  )
}
