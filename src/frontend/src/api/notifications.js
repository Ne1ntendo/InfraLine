import { request, toQuery } from './client'

/** Your newest notifications: { items, total }. `count` can be at most 100. */
export function getNotifications(count) {
  return request(`/notifications${toQuery({ pageSize: count })}`)
}

/** Marks all your unread ones as read. */
export function markAllNotificationsRead() {
  return request('/notifications/read-all', { method: 'POST' })
}

/** Marks one as read. Returns the updated notification. */
export function markNotificationRead(id) {
  return request(`/notifications/${id}/read`, { method: 'POST' })
}
