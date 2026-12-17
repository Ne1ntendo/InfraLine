import { request, toQuery } from './client'

/**
 * Work order detail, for administrators and the assigned technicians; any
 * technician can read a closed one. Throws a 404 ApiError otherwise.
 */
export function getWorkOrder(id) {
  return request(`/work-orders/${encodeURIComponent(id)}`)
}

/** Only from 'assigned' to 'in_progress' (S09). Returns the updated detail. */
export function updateWorkOrderStatus(id, status) {
  return request(`/work-orders/${id}/status`, { method: 'PATCH', body: { status } })
}

const MAX_PAGE_SIZE = 100 // of the API

/**
 * The first `count` open work orders of one checklist column (S08). Technicians
 * get their own, administrators all of them.
 * @param {object} filters
 * @param {'assigned'|'in_progress'} filters.status
 * @param {string} [filters.search]  title, room or work order id
 * @param {string} [filters.technician]  user id, administrators only
 * @param {string} [filters.priority]
 * @param {'priority'|'newest'|'oldest'} filters.sort
 * @returns {Promise<{items: object[], total: number}>}
 */
export async function getChecklist(filters, count) {
  const pageSize = Math.min(count, MAX_PAGE_SIZE)
  const pages = await Promise.all(
    Array.from({ length: Math.ceil(count / pageSize) }, (_, index) =>
      request(`/work-orders${toQuery({ ...filters, page: index + 1, pageSize })}`),
    ),
  )
  // The API answers a page after the last one with the last one again.
  const items = pages.filter((result, index) => result.page === index + 1).flatMap((r) => r.items)
  return { items: items.slice(0, count), total: pages[0].total }
}

/**
 * Closes the work order and its report (S10). `files` are File objects. Returns the
 * detail plus `emailStatus`: 'failed' means closed, but the requester got no email.
 */
export function closeWorkOrder(id, { reason, resolved, files }) {
  const form = new FormData()
  form.append('reason', reason)
  form.append('resolved', resolved)
  files.forEach((file) => form.append('files', file))
  return request(`/work-orders/${id}/close`, { method: 'POST', body: form })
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
 * @param {object} view  { resolved: 'true'|'false'|'', sort: 'newest'|'oldest', page, pageSize }
 */
export function getHistory(filters, view) {
  return request(`/history${toQuery({ ...filters, ...view })}`)
}

/** Numbers for the tabs: { all, resolved, notResolved }. */
export function getHistoryCounts(filters) {
  return request(`/history/counts${toQuery(filters)}`)
}
