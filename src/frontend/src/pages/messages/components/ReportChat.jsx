import { useCallback, useEffect, useState } from 'react'
import { openConversation } from '../../../api/chat'
import { getReport } from '../../../api/reports'
import { Avatar } from '../../../components/common/Avatar'
import buttons from '../../../components/common/buttons.module.css'
import { ROLES } from '../../../constants/domain'
import { useAsyncData } from '../../../hooks/useAsyncData'
import { useCurrentUser } from '../../../hooks/useCurrentUser'
import page from '../MessagesPage.module.css'
import styles from './ReportChat.module.css'

const NOT_ALLOWED = 'You cannot open the chat of this report.'

// There is one chat per report and technician. Returns { conversation }, or
// { technicians } when the requester has to choose between several.
async function findChat(reportId, user, technicianId) {
  if (user.role === ROLES.TECHNICIAN) return { conversation: await openConversation(reportId) }
  if (technicianId) return { conversation: await openConversation(reportId, technicianId) }

  const { requesterId, technicians } = await getReport(reportId)
  if (requesterId !== user.id) return { isOther: true }
  if (technicians.length !== 1) return { technicians }
  return { conversation: await openConversation(reportId, technicians[0].id) }
}

/** The reason when trying again does not help, otherwise null. */
function getReason(error) {
  if (error.code === 'chat_not_available') {
    return 'This work order is closed, and nobody sent a message about it.'
  }
  if (error.code === 'validation_error') return Object.values(error.fields).flat().join(' ')
  return error.status === 404 ? NOT_ALLOWED : null
}

/** Opens the chat of a report, after asking for the technician if there are several. */
export function ReportChat({ reportId, onOpened }) {
  const { user } = useCurrentUser()
  const [technicianId, setTechnicianId] = useState(null)
  const fetchChat = useCallback(
    () => findChat(reportId, user, technicianId),
    [reportId, user, technicianId],
  )
  const { data, error, loading, reload } = useAsyncData(fetchChat)

  const conversation = data?.conversation
  useEffect(() => {
    if (conversation) onOpened(conversation)
  }, [conversation, onOpened])

  if (error) {
    const reason = getReason(error)
    return (
      <div className={page.message} role="alert">
        <p>{reason ?? 'The chat could not be opened. Please try again.'}</p>
        {!reason && (
          <button type="button" className={buttons.secondary} onClick={reload}>
            Try again
          </button>
        )}
      </div>
    )
  }
  if (loading || conversation) {
    return (
      <p className={page.message} role="status">
        Opening chat…
      </p>
    )
  }
  if (data.isOther) return <p className={page.message}>{NOT_ALLOWED}</p>
  if (data.technicians.length === 0) {
    return <p className={page.message}>Nobody is assigned to this report yet.</p>
  }
  return (
    <div className={page.message}>
      <h2 className={styles.title}>Who do you want to chat with?</h2>
      <p>Each technician has a separate private chat.</p>
      <ul className={styles.people}>
        {data.technicians.map((technician) => (
          <li key={technician.id}>
            <button
              type="button"
              className={buttons.secondary}
              onClick={() => setTechnicianId(technician.id)}
            >
              <Avatar user={technician} size={28} />
              {technician.fullName}
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}
