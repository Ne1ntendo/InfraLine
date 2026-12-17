// Values mirror the backend (src/BACKEND_NOTE.md §6).

// apps/accounts/models.py -> UserRole
export const ROLES = {
  REQUESTER: 'REQUESTER',
  TECHNICIAN: 'TECHNICIAN',
  ADMINISTRATOR: 'ADMINISTRATOR',
}

export const ROLE_LABELS = {
  [ROLES.REQUESTER]: 'Requester',
  [ROLES.TECHNICIAN]: 'Technician',
  [ROLES.ADMINISTRATOR]: 'Administrator',
}

// Reports.status (PA3 §5.2)
export const REPORT_STATUS = {
  PENDING: 'pending',
  APPROVED: 'approved',
  REJECTED: 'rejected',
  ARCHIVED: 'archived',
  CLOSED: 'closed',
}

// Work_Orders.status (PA3 §5.2). Only ASSIGNED and IN_PROGRESS show on the forum.
export const WORK_ORDER_STATUS = {
  ASSIGNED: 'assigned',
  IN_PROGRESS: 'in_progress',
  CLOSED: 'closed',
  HALTED: 'halted',
  ARCHIVED: 'archived',
}

export const WORK_ORDER_STATUS_LABELS = {
  [WORK_ORDER_STATUS.ASSIGNED]: 'Assigned',
  [WORK_ORDER_STATUS.IN_PROGRESS]: 'In progress',
  [WORK_ORDER_STATUS.CLOSED]: 'Closed',
  [WORK_ORDER_STATUS.HALTED]: 'Halted',
  [WORK_ORDER_STATUS.ARCHIVED]: 'Archived',
}

/** Colours (`data-tone`, see index.css). The label is always shown too. */
export const WORK_ORDER_STATUS_TONES = {
  [WORK_ORDER_STATUS.ASSIGNED]: 'blue',
  [WORK_ORDER_STATUS.IN_PROGRESS]: 'amber',
  [WORK_ORDER_STATUS.CLOSED]: 'green',
  [WORK_ORDER_STATUS.HALTED]: 'purple',
  [WORK_ORDER_STATUS.ARCHIVED]: 'gray',
}

export const PRIORITY_TONES = { Low: 'gray', Medium: 'amber', High: 'red' }

/** Open work orders can change status, be closed and be reassigned. */
export function isOpenWorkOrder({ status }) {
  return [WORK_ORDER_STATUS.ASSIGNED, WORK_ORDER_STATUS.IN_PROGRESS].includes(status)
}

export const PRIORITIES = ['Low', 'Medium', 'High']

/** The status text of a report, as shown on cards and badges. */
export function getStatusLabel(report) {
  if (report.status === REPORT_STATUS.PENDING) {
    return report.isEdited ? 'Edit under review' : 'Pending review'
  }
  if (report.status === REPORT_STATUS.REJECTED) return 'Rejected'
  return WORK_ORDER_STATUS_LABELS[report.workOrderStatus] ?? 'Approved'
}

/** The colour that goes with `getStatusLabel`. */
export function getStatusTone(report) {
  if (report.status === REPORT_STATUS.PENDING) return 'gray'
  if (report.status === REPORT_STATUS.REJECTED) return 'red'
  return WORK_ORDER_STATUS_TONES[report.workOrderStatus] ?? 'blue'
}

/** The author can edit a report while it is on the forum (BACKEND_NOTE.md §3). */
export function canEditReport(report, user) {
  return (
    report.requesterId === user.id &&
    report.status === REPORT_STATUS.APPROVED &&
    !report.isEdited &&
    [WORK_ORDER_STATUS.ASSIGNED, WORK_ORDER_STATUS.IN_PROGRESS].includes(report.workOrderStatus)
  )
}

// Default tags, shown in the S01 sidebar until the real ones are loaded.
export const CATEGORIES = [
  'Electrical',
  'Mechanical',
  'Plumbing',
  'IT / Network',
  'Furniture',
  'Other',
]
