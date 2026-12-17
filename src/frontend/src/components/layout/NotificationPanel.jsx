import { useCallback, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  getNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from '../../api/notifications'
import { useAsyncData } from '../../hooks/useAsyncData'
import { refreshHeaderCounts } from '../../hooks/useHeaderCounts'
import { usePolling } from '../../hooks/usePolling'
import { timeAgo } from '../../utils/format'
import styles from './NotificationPanel.module.css'

const STEP = 10 // shown at first, and added by "Show older"
const MAX = 100 // of the API
const POLL_MS = 30_000

// Where a notification leads (BACKEND_NOTE.md §7).
function getTarget({ type, reportId, workOrderId }) {
  switch (type) {
    case 'technician_assigned':
    case 'work_order_halted':
    case 'work_order_restored':
      return workOrderId && `/work-orders/${workOrderId}`
    case 'technician_unassigned':
      return null // they may no longer have access
    default:
      return reportId && `/reports/${reportId}`
  }
}

function NotificationItem({ notification, onRead }) {
  const { title, content, isRead, createdAt } = notification
  const target = getTarget(notification)
  const props = {
    className: styles.item,
    'data-unread': !isRead || undefined,
    onClick: isRead ? undefined : () => onRead(notification),
  }
  const text = (
    <>
      <span className={styles.title}>
        {title}
        {!isRead && <span className="visually-hidden"> (unread)</span>}
      </span>
      {content && <span className={styles.content}>{content}</span>}
      <span className={styles.time}>{timeAgo(createdAt)}</span>
    </>
  )

  if (target) {
    return (
      <Link to={target} {...props}>
        {text}
      </Link>
    )
  }
  // Leads nowhere: a click only marks it as read.
  return isRead ? (
    <div {...props}>{text}</div>
  ) : (
    <button type="button" {...props}>
      {text}
    </button>
  )
}

export function NotificationPanel({ unreadNotifications, unreadMessages }) {
  const [count, setCount] = useState(STEP)
  const fetchNotifications = useCallback(() => getNotifications(count), [count])
  const { data, error, loading, reload, setData } = useAsyncData(fetchNotifications)
  usePolling(reload, POLL_MS)

  const handleRead = ({ id }) => {
    setData({
      ...data,
      items: data.items.map((item) => (item.id === id ? { ...item, isRead: true } : item)),
    })
    // If it fails, it is simply unread again the next time the list loads.
    markNotificationRead(id).then(refreshHeaderCounts, reload)
  }

  const handleReadAll = () => {
    if (data) {
      setData({ ...data, items: data.items.map((item) => ({ ...item, isRead: true })) })
    }
    markAllNotificationsRead().then(refreshHeaderCounts, reload)
  }

  let list
  if (data?.items.length > 0) {
    list = (
      <ul className={styles.list}>
        {data.items.map((notification) => (
          <li key={notification.id}>
            <NotificationItem notification={notification} onRead={handleRead} />
          </li>
        ))}
      </ul>
    )
  } else if (data) {
    list = <p className={styles.message}>No notifications yet.</p>
  } else if (!error) {
    list = (
      <p className={styles.message} role="status">
        Loading notifications…
      </p>
    )
  }

  return (
    <section className={styles.panel} aria-label="Notifications">
      <Link to="/messages" className={styles.messages}>
        <strong>Messages</strong>
        <span>{unreadMessages > 0 ? `${unreadMessages} unread` : 'No unread messages'} →</span>
      </Link>
      <div className={styles.header}>
        <h2 className={styles.heading}>Notifications</h2>
        <button
          type="button"
          className={styles.textButton}
          onClick={handleReadAll}
          disabled={unreadNotifications === 0}
        >
          Mark all as read
        </button>
      </div>
      <div className={styles.scroll}>
        {list}
        {error && (
          <div className={styles.message} role="alert">
            <p>The notifications could not be loaded.</p>
            <button type="button" className={styles.textButton} onClick={reload}>
              Try again
            </button>
          </div>
        )}
        {data && !error && data.total > data.items.length && count < MAX && (
          <button
            type="button"
            className={styles.older}
            aria-disabled={loading || undefined}
            onClick={() => !loading && setCount(count + STEP)}
          >
            Show older
          </button>
        )}
      </div>
    </section>
  )
}
