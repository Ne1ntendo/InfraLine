import { useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { Avatar } from '../../../components/common/Avatar'
import buttons from '../../../components/common/buttons.module.css'
import fields from '../../../components/common/fields.module.css'
import { formatDateTime, formatShortTime } from '../../../utils/format'
import styles from './ChatList.module.css'

function ChatRow({ conversation, isSelected }) {
  const { state } = useLocation()
  const { id, counterpart, report, lastMessage } = conversation
  const unread = isSelected ? 0 : conversation.unreadCount // the open chat is being read

  return (
    <Link
      to={`/messages?chat=${id}`}
      state={state}
      replace
      className={styles.row}
      aria-current={isSelected || undefined}
    >
      <Avatar user={counterpart} size={40} />
      <span className={styles.text}>
        <span className={styles.top}>
          <strong>{counterpart.fullName}</strong>
          {lastMessage && (
            <time dateTime={lastMessage.sentAt} title={formatDateTime(lastMessage.sentAt)}>
              {formatShortTime(lastMessage.sentAt)}
            </time>
          )}
        </span>
        <span className={styles.report}>Re: {report.title}</span>
        <span className={styles.bottom}>
          <span className={styles.last}>{lastMessage?.content ?? 'No messages yet'}</span>
          {unread > 0 && (
            <span className={styles.unread}>
              {unread}
              <span className="visually-hidden"> unread</span>
            </span>
          )}
        </span>
      </span>
    </Link>
  )
}

// Left column: all chats, with a search in names, report titles and last messages.
export function ChatList({ conversations, error, onRetry, selectedId }) {
  const [search, setSearch] = useState('')
  const text = search.trim().toLowerCase()

  // A chat exists as soon as somebody opens it. Leave it out until a message is sent.
  const started = conversations?.filter(
    (conversation) => conversation.lastMessage || conversation.id === selectedId,
  )
  const found = started?.filter(({ counterpart, report, lastMessage }) =>
    [counterpart.fullName, report.title, lastMessage?.content ?? ''].some((value) =>
      value.toLowerCase().includes(text),
    ),
  )

  let content
  if (!conversations) {
    content = error ? (
      <div className={styles.message} role="alert">
        <p>The chats could not be loaded.</p>
        <button type="button" className={buttons.secondary} onClick={onRetry}>
          Try again
        </button>
      </div>
    ) : (
      <p className={styles.message}>Loading chats…</p>
    )
  } else if (found.length === 0) {
    content = (
      <p className={styles.message}>
        {started.length === 0 ? 'You have no chats yet.' : 'No chats match your search.'}
      </p>
    )
  } else {
    content = (
      <ul className={styles.list}>
        {found.map((conversation) => (
          <li key={conversation.id}>
            <ChatRow conversation={conversation} isSelected={conversation.id === selectedId} />
          </li>
        ))}
      </ul>
    )
  }

  return (
    <div className={styles.column}>
      <header className={styles.header}>
        <h1>Messages</h1>
        <input
          type="search"
          className={fields.control}
          aria-label="Search chats"
          placeholder="Search chats"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </header>
      {content}
    </div>
  )
}
