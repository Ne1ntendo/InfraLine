import { request, toQuery } from './client'

/** Work order detail, for administrators and the assigned technicians. */
export function getWorkOrder(id) {
  return request(`/work-orders/${id}`)
}

/** Replaces the whole technician list. Returns the updated report detail. */
export function setAssignments(workOrderId, { technicianIds, notes }) {
  return request(`/work-orders/${workOrderId}/assignments`, {
    method: 'PUT',
    body: { technicianIds, notes },
  })
}

/**
 * Closed work orders (S05), one page at a time.
 * @param {object} filters
 * @param {string} [filters.search]  title or work order id
 * @param {string} [filters.campus]  campus location id
 * @param {string} [filters.category]  tag name
 * @param {string} [filters.days]  closed in the last N days
 * @param {object} view  { resolved: 'true'|'false'|'', sort: 'newest'|'oldest', page }
 */
export function getHistory(filters, view) {
  return request(`/history${toQuery({ ...filters, ...view })}`)
}

/** Numbers for the tabs: { all, resolved, notResolved }. */
export function getHistoryCounts(filters) {
  return request(`/history/counts${toQuery(filters)}`)
}
