// Report moderation (S06). Administrators only.
import { request, requestAllItems } from './client'

/** All reports waiting for approval. `sort` is 'oldest' or 'newest'. */
export function getPendingReports(sort) {
  return requestAllItems('/moderation/reports', { sort })
}

/** Approves a new report or an edit. Leaving `notes` undefined keeps the current ones. */
export function approveReport(id, { priority, technicianIds, notes }) {
  return request(`/reports/${id}/approve`, {
    method: 'POST',
    body: { priority, technicianIds, notes },
  })
}

/** Rejects a new report, or an edit (which brings the old version back). */
export function rejectReport(id, reason) {
  return request(`/reports/${id}/reject`, { method: 'POST', body: { reason } })
}
