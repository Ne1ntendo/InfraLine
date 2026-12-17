import { Fragment, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { Avatar } from '../../../components/common/Avatar'
import buttons from '../../../components/common/buttons.module.css'
import { formatDateTime, formatDay, formatTime } from '../../../utils/format'
import styles from './MessageList.module.css'

const NEAR_BOTTOM_PX = 60

function Message({ message, counterpart, isSeen }) {
  const { isMine, content, sentAt } = message
  return (
    <li className={styles.message} data-mine={isMine || undefined}>
      {!isMine && <Avatar user={counterpart} size={28} />}
      <div className={styles.content}>
        <p className={styles.bubble}>
          <span className="visually-hidden">{isMine ? 'You' : counterpart.fullName}: </span>
          {content}
        </p>
        <p className={styles.time}>
          <time dateTime={sentAt} title={formatDateTime(sentAt)}>
            {formatTime(sentAt)}
          </time>
          {isSeen && ' · Seen'}
        </p>
      </div>
    </li>
  )
}

/** The messages, oldest first, with a line for every new day. */
export function MessageList({ chat, counterpart, onLoadOlder }) {
  const { items, hasOlder } = chat
  const [olderState, setOlderState] = useState(null) // 'loading' | 'failed'
  const listRef = useRef(null)
  const isAtBottom = useRef(true)
  const visibleHeight = useRef(0)
  const shown = useRef({ firstId: undefined, lastId: undefined, height: 0 })

  const firstId = items[0]?.id
  const lastId = items.at(-1)?.id
  const isLastMine = items.at(-1)?.isMine

  // Go to new messages, unless the user is reading older ones. When older ones are
  // added above, stay at the same message.
  useLayoutEffect(() => {
    const list = listRef.current
    const before = shown.current
    if (lastId !== before.lastId) {
      if (isAtBottom.current || isLastMine) list.scrollTop = list.scrollHeight
    } else if (firstId !== before.firstId) {
      list.scrollTop += list.scrollHeight - before.height
    }
    shown.current = { firstId, lastId, height: list.scrollHeight }
  }, [firstId, lastId, isLastMine])

  // The list gets smaller when the report above it loads or the text box grows.
  useEffect(() => {
    const list = listRef.current
    const observer = new ResizeObserver(() => {
      visibleHeight.current = list.clientHeight
      if (isAtBottom.current) list.scrollTop = list.scrollHeight
    })
    observer.observe(list)
    return () => observer.disconnect()
  }, [])

  const handleScroll = () => {
    const { scrollHeight, scrollTop, clientHeight } = listRef.current
    if (clientHeight !== visibleHeight.current) return // the size changed, nobody scrolled
    isAtBottom.current = scrollHeight - scrollTop - clientHeight < NEAR_BOTTOM_PX
  }

  const handleLoadOlder = async () => {
    if (olderState === 'loading') return
    setOlderState('loading')
    try {
      await onLoadOlder()
      setOlderState(null)
      listRef.current?.focus({ preventScroll: true }) // the button may be gone
    } catch {
      setOlderState('failed')
    }
  }

  const lastSeenId = items.findLast((message) => message.isMine && message.readAt)?.id

  return (
    <div
      ref={listRef}
      className={styles.scroll}
      onScroll={handleScroll}
      tabIndex={0}
      role="log"
      aria-label={`Messages with ${counterpart.fullName}`}
    >
      {hasOlder && (
        <div className={styles.older}>
          <button type="button" className={buttons.secondary} onClick={handleLoadOlder}>
            {olderState === 'loading' ? 'Loading…' : 'Show older messages'}
          </button>
          {olderState === 'failed' && (
            <p role="alert">They could not be loaded. Please try again.</p>
          )}
        </div>
      )}
      {items.length === 0 && <p className={styles.empty}>No messages yet.</p>}
      <ul className={styles.list}>
        {items.map((message, index) => {
          const day = formatDay(message.sentAt)
          const isNewDay = index === 0 || day !== formatDay(items[index - 1].sentAt)
          return (
            <Fragment key={message.id}>
              {isNewDay && <li className={styles.day}>{day}</li>}
              <Message
                message={message}
                counterpart={counterpart}
                isSeen={message.id === lastSeenId}
              />
            </Fragment>
          )
        })}
      </ul>
    </div>
  )
}
