import { useEffect, useRef, useState } from 'react'
import { useLocation } from 'react-router-dom'
import styles from './NotificationBell.module.css'
import { NotificationPanel } from './NotificationPanel'

/** The bell in the header, with the list of notifications below it. Not in the wireframes. */
export function NotificationBell({ unreadNotifications, unreadMessages }) {
  const { key } = useLocation()
  const [openedAt, setOpenedAt] = useState(null)
  const open = openedAt === key // so going to another page closes it
  const containerRef = useRef(null)
  const bellRef = useRef(null)
  const unread = unreadNotifications + unreadMessages

  useEffect(() => {
    if (!open) return undefined
    const handleOutside = (event) => {
      if (!containerRef.current.contains(event.target)) setOpenedAt(null)
    }
    const handleKeyDown = (event) => {
      if (event.key !== 'Escape') return
      setOpenedAt(null)
      bellRef.current.focus()
    }
    document.addEventListener('pointerdown', handleOutside)
    document.addEventListener('focusin', handleOutside)
    document.addEventListener('keydown', handleKeyDown)
    return () => {
      document.removeEventListener('pointerdown', handleOutside)
      document.removeEventListener('focusin', handleOutside)
      document.removeEventListener('keydown', handleKeyDown)
    }
  }, [open])

  return (
    <div className={styles.container} ref={containerRef}>
      <button
        type="button"
        ref={bellRef}
        className={styles.bell}
        aria-label={`Notifications, ${unread} unread`}
        aria-expanded={open}
        onClick={() => setOpenedAt(open ? null : key)}
      >
        <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
          <path
            d="M6 16V11a6 6 0 1 1 12 0v5l1.5 2h-15L6 16Zm4 3.5a2 2 0 0 0 4 0"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.6"
            strokeLinejoin="round"
          />
        </svg>
        {unread > 0 && <span className={styles.badge}>{unread > 99 ? '99+' : unread}</span>}
      </button>
      {open && (
        <NotificationPanel
          unreadNotifications={unreadNotifications}
          unreadMessages={unreadMessages}
        />
      )}
    </div>
  )
}
