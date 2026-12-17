import { useCallback, useState } from 'react'
import { getChecklist } from '../../api/workOrders'
import { PRIORITIES, PRIORITY_TONES, ROLES, WORK_ORDER_STATUS } from '../../constants/domain'
import { useAddressFilters } from '../../hooks/useAddressFilters'
import { useAsyncData } from '../../hooks/useAsyncData'
import { useCurrentUser } from '../../hooks/useCurrentUser'
import { ChecklistToolbar } from './components/ChecklistToolbar'
import { StatusColumn } from './components/StatusColumn'
import { WorkOrderCard } from './components/WorkOrderCard'
import styles from './ChecklistPage.module.css'

const LEVELS = [...PRIORITIES].reverse() // highest first
const STEP = 3 // cards per column at first, and added by "Show more"
const DEFAULTS = { search: '', technician: '', priority: '', sort: 'priority' }

// One column: its work orders, and how many of them are shown.
function useColumn(status, { search, technician, priority, sort }) {
  const filterKey = JSON.stringify([search, technician, priority, sort])
  const [shown, setShown] = useState({ filterKey, count: STEP })
  const count = shown.filterKey === filterKey ? shown.count : STEP // new filters start again

  const fetchColumn = useCallback(
    () => getChecklist({ status, search, technician, priority, sort }, count),
    [status, search, technician, priority, sort, count],
  )
  const result = useAsyncData(fetchColumn)
  const showMore = () => setShown({ filterKey, count: count + STEP })
  return { ...result, step: STEP, showMore }
}

// S08 – Maintenance checklist (Wireframe.pdf p.11 administrator, p.17 technician).
// Open work orders only: halted ones are hidden while an edit is reviewed.
export function ChecklistPage() {
  const { user } = useCurrentUser()
  const isAdmin = user.role === ROLES.ADMINISTRATOR
  const { values, setValue, searchInput, setSearchInput } = useAddressFilters(DEFAULTS)
  const assigned = useColumn(WORK_ORDER_STATUS.ASSIGNED, values)
  const inProgress = useColumn(WORK_ORDER_STATUS.IN_PROGRESS, values)

  const isFiltered = Boolean(values.search || values.technician || values.priority)
  const columns = [assigned, inProgress]
  const isReady = columns.every((column) => column.data && !column.error && !column.loading)
  const total = isReady ? assigned.data.total + inProgress.data.total : null

  const toolbar = (
    <ChecklistToolbar
      isAdmin={isAdmin}
      values={values}
      onChange={setValue}
      searchInput={searchInput}
      onSearchInput={setSearchInput}
    />
  )
  const renderCard = (workOrder) => <WorkOrderCard workOrder={workOrder} isAdmin={isAdmin} />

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
          <span key={level} className={styles.level} data-tone={PRIORITY_TONES[level]}>
            {level}
          </span>
        ))}
        <span>
          · Open a work order to{' '}
          {isAdmin ? 'see its details or change its status.' : 'change its status.'}
        </span>
      </p>

      <p className="visually-hidden" role="status">
        {total !== null && `${total} work order${total === 1 ? '' : 's'}`}
      </p>

      {total === 0 ? (
        <p className={styles.empty}>
          {isFiltered
            ? 'No work orders match your filters.'
            : 'You have no work orders at this time.'}
        </p>
      ) : (
        <div className={styles.columns}>
          <StatusColumn
            id="checklist-assigned"
            title="Assigned"
            hint={isAdmin ? 'Not started by the technician yet' : 'Not started yet'}
            column={assigned}
            renderCard={renderCard}
          />
          <StatusColumn
            id="checklist-in-progress"
            title="In progress"
            hint={isAdmin ? 'Being worked on' : 'You are working on these'}
            column={inProgress}
            renderCard={renderCard}
          />
        </div>
      )}
    </section>
  )
}
