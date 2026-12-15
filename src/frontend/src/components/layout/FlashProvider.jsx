import { useCallback, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { FlashContext } from '../../context/flashContext'
import styles from './FlashProvider.module.css'

// Holds the message set with useFlash() and shows it above the page (children).
export function FlashProvider({ children }) {
  const { key } = useLocation()
  const [lastKey, setLastKey] = useState(key)
  const [flash, setFlash] = useState(null) // { text, waiting }

  // On every navigation, show the message that waited for it or drop the old one.
  if (key !== lastKey) {
    setLastKey(key)
    setFlash(flash?.waiting ? { ...flash, waiting: false } : null)
  }

  const showFlash = useCallback((text, { afterNavigation = false } = {}) => {
    setFlash({ text, waiting: afterNavigation })
  }, [])

  const visible = flash && !flash.waiting

  return (
    <FlashContext.Provider value={showFlash}>
      {/* Always in the page, so screen readers notice when a message appears. */}
      <div role="status">
        {visible && (
          <div className={styles.flash}>
            <p>{flash.text}</p>
            <button
              type="button"
              className={styles.close}
              onClick={() => setFlash(null)}
              aria-label="Close message"
            >
              ×
            </button>
          </div>
        )}
      </div>
      {children}
    </FlashContext.Provider>
  )
}
