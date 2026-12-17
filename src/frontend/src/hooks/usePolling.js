import { useEffect } from 'react'

/** Calls `callback` every `ms` while the tab is visible, and when it becomes visible again. */
export function usePolling(callback, ms) {
  useEffect(() => {
    const runIfVisible = () => {
      if (!document.hidden) callback()
    }
    const timer = setInterval(runIfVisible, ms)
    document.addEventListener('visibilitychange', runIfVisible)
    return () => {
      clearInterval(timer)
      document.removeEventListener('visibilitychange', runIfVisible)
    }
  }, [callback, ms])
}
