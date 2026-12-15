import { request } from './client'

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
