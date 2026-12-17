// Private chat (S11). Requesters and technicians only; administrators get a 403.
import { request, requestAllItems, toQuery } from './client'

/** All chats of the logged-in user, latest activity first. */
export function getConversations() {
  return requestAllItems('/conversations')
}

/**
 * Starts the chat of a report, or returns the one that already exists. Requesters
 * have to say which technician; technicians leave `technicianId` out.
 */
export function openConversation(reportId, technicianId) {
  return request('/conversations', { method: 'POST', body: { reportId, technicianId } })
}

/**
 * The latest 50 messages, or the 50 before message `before`. Oldest first. Marks the
 * other person's messages as read.
 * @returns {Promise<{items: object[], hasMore: boolean, readOnly: boolean, readOnlyReason: string|null}>}
 */
export function getMessages(conversationId, { before } = {}) {
  return request(`/conversations/${conversationId}/messages${toQuery({ before })}`)
}

/** Returns the new message. 409 'conversation_read_only' when the chat was closed. */
export function sendMessage(conversationId, content) {
  return request(`/conversations/${conversationId}/messages`, { method: 'POST', body: { content } })
}
