import { useEffect } from 'react'
import { sendMessage } from '../../../api/chat'
import { Avatar } from '../../../components/common/Avatar'
import buttons from '../../../components/common/buttons.module.css'
import { ROLE_LABELS, ROLES } from '../../../constants/domain'
import { useMessages } from '../../../hooks/useMessages'
import page from '../MessagesPage.module.css'
import { ChatReportCard } from './ChatReportCard'
import styles from './ChatThread.module.css'
import { MessageInput } from './MessageInput'
import { MessageList } from './MessageList'

function getReadOnlyText(reason, counterpart) {
  if (reason !== 'technician_unassigned') {
    return 'This work order is closed, so the chat is read-only.'
  }
  return counterpart.role === ROLES.TECHNICIAN
    ? `${counterpart.fullName} is no longer assigned to this report, so the chat is read-only.`
    : 'You are no longer assigned to this report, so the chat is read-only.'
}

/**
 * Right column: one chat. Use the conversation id as `key`.
 * @param {() => void} props.onActivity  messages were read, received or sent
 */
export function ChatThread({ conversation, onActivity }) {
  const { id, counterpart, report } = conversation
  const { chat, error, refresh, loadOlder, addMessage } = useMessages(id)

  const isLoaded = chat !== null
  const lastId = chat?.items.at(-1)?.id
  useEffect(() => {
    if (isLoaded) onActivity()
  }, [isLoaded, lastId, onActivity])

  const handleSend = async (content) => {
    try {
      addMessage(await sendMessage(id, content))
    } catch (failure) {
      if (failure.code === 'conversation_read_only') await refresh() // now shows why
      throw failure
    }
  }

  return (
    <>
      <header className={styles.header}>
        <Avatar user={counterpart} size={40} />
        <div>
          <h2>{counterpart.fullName}</h2>
          <p>{ROLE_LABELS[counterpart.role]} · private chat</p>
        </div>
      </header>

      {/* key: the report has a new status when the chat becomes read-only. */}
      <ChatReportCard key={String(chat?.readOnly ?? false)} report={report} />

      {chat && <MessageList chat={chat} counterpart={counterpart} onLoadOlder={loadOlder} />}
      {!chat && !error && (
        <p className={page.message} role="status">
          Loading messages…
        </p>
      )}
      {!chat && error && (
        <div className={page.message} role="alert">
          <p>The messages could not be loaded. Please try again.</p>
          <button type="button" className={buttons.secondary} onClick={refresh}>
            Try again
          </button>
        </div>
      )}

      {chat && (
        <footer className={styles.footer}>
          {chat.readOnly ? (
            <p role="status">{getReadOnlyText(chat.readOnlyReason, counterpart)}</p>
          ) : (
            <MessageInput onSend={handleSend} />
          )}
        </footer>
      )}
    </>
  )
}
