// Forum and report data access. Shapes: src/BACKEND_NOTE.md §6.
import { request, toQuery } from './client'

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
 * @returns {Promise<{items: object[], total: number, page: number, pageCount: number}>}
 */
export function getForumReports(query) {
  return request(`/forum/reports${toQuery(query)}`)
}

/**
 * Numbers next to the sidebar entries, for the current search and campus.
 * `personalScope` is 'mine', 'assigned' or null (administrators).
 */
export async function getForumSidebarCounts({ search, campus }, personalScope) {
  const count = (scope) => request(`/forum/counts${toQuery({ search, campus, scope })}`)
  const [all, personal] = await Promise.all([count('all'), personalScope && count(personalScope)])
  return { categories: all.byCategory, personal: personal?.total }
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

/** Replaces all tags without a review. Returns the updated report detail. */
export function setReportTags(id, tagIds) {
  return request(`/reports/${id}/tags`, { method: 'PUT', body: { tagIds } })
}

/** Administrators only. Returns the updated report detail. */
export function setReportPriority(id, priority) {
  return request(`/reports/${id}/priority`, { method: 'PATCH', body: { priority } })
}
