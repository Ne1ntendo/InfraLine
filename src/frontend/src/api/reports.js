// Forum and report data access. Shapes: src/BACKEND_NOTE.md §6.
import { request, toQuery } from './client'

const MAX_PAGE_SIZE = 100

// The API has no "assigned to me" scope, so for technicians we load every forum
// report that matches the other filters and pick theirs here.
async function getAssignedReports(filters, userId) {
  const load = (page) =>
    request(`/forum/reports${toQuery({ ...filters, page, pageSize: MAX_PAGE_SIZE })}`)
  const first = await load(1)
  const others = await Promise.all(
    Array.from({ length: first.pageCount - 1 }, (_, index) => load(index + 2)),
  )
  return [first, ...others]
    .flatMap((result) => result.items)
    .filter((report) => report.technicianIds.includes(userId))
}

/**
 * @param {object} query
 * @param {'all'|'mine'|'assigned'} query.scope
 * @param {string} [query.category]  tag name
 * @param {'assigned'|'in_progress'|'pending'|'rejected'|''} [query.status]
 * @param {string} [query.campus]  campus location id
 * @param {string} [query.search]
 * @param {'newest'|'oldest'|'priority'} query.sort
 * @param {number} query.page  1-based
 * @param {number} query.pageSize
 * @param {object} user  the logged-in user
 * @returns {Promise<{items: object[], total: number, page: number, pageCount: number}>}
 */
export async function getForumReports({ scope, page, pageSize, ...filters }, user) {
  if (scope !== 'assigned') {
    return request(`/forum/reports${toQuery({ scope, page, pageSize, ...filters })}`)
  }
  const reports = await getAssignedReports(filters, user.id)
  const pageCount = Math.max(1, Math.ceil(reports.length / pageSize))
  const safePage = Math.min(page, pageCount)
  return {
    items: reports.slice((safePage - 1) * pageSize, safePage * pageSize),
    total: reports.length,
    page: safePage,
    pageCount,
  }
}

/**
 * Numbers next to the sidebar entries, for the current search and campus.
 * `personalScope` is 'mine', 'assigned' or null (administrators).
 */
export async function getForumSidebarCounts({ search, campus }, personalScope, user) {
  const filters = { search, campus }
  const countPersonal = {
    mine: async () =>
      (await request(`/forum/counts${toQuery({ ...filters, scope: 'mine' })}`)).total,
    assigned: async () => (await getAssignedReports(filters, user.id)).length,
  }[personalScope]

  const [all, personal] = await Promise.all([
    request(`/forum/counts${toQuery(filters)}`),
    countPersonal?.(),
  ])
  return { categories: all.byCategory, personal }
}

/** Badge numbers: { unreadNotifications, pendingReviews, unreadMessages }. */
export function getHeaderCounts() {
  return request('/header-counts')
}

function toReportForm({ title, description, locationId, tagIds, files }) {
  const form = new FormData()
  form.append('title', title)
  form.append('description', description)
  form.append('locationId', locationId)
  tagIds.forEach((id) => form.append('tagIds', id))
  files.forEach((file) => form.append('files', file))
  return form
}

/** Sends a new report for review (S02). `files` are File objects. */
export function createReport(values) {
  return request('/reports', { method: 'POST', body: toReportForm(values) })
}

/**
 * Sends an edit for review (S04). Takes all fields, changed or not, plus the ids
 * of the existing attachments to remove. Returns the updated report detail.
 */
export function submitReportEdit(id, values) {
  const form = toReportForm(values)
  values.removeAttachmentIds.forEach((fileId) => form.append('removeAttachmentIds', fileId))
  return request(`/reports/${id}/revisions`, { method: 'POST', body: form })
}

/** Report detail. Throws a 404 ApiError when it is missing or hidden from the user. */
export function getReport(id) {
  return request(`/reports/${encodeURIComponent(id)}`)
}

/** Administrators only. Returns the updated report detail. */
export function setReportPriority(id, priority) {
  return request(`/reports/${id}/priority`, { method: 'PATCH', body: { priority } })
}
