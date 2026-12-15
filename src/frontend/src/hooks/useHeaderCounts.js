import { useEffect } from 'react'
import { getHeaderCounts } from '../api/reports'
import { useAsyncData } from './useAsyncData'

const POLL_MS = 30_000

const listeners = new Set()

/** Updates the numbers now, after an action that changes them. */
export function refreshHeaderCounts() {
  listeners.forEach((listener) => listener())
}

/** Header badge numbers, refreshed every 30 s while the tab is visible. */
export function useHeaderCounts() {
  const { data, reload } = useAsyncData(getHeaderCounts)

  useEffect(() => {
    const reloadIfVisible = () => {
      if (!document.hidden) reload()
    }
    const timer = setInterval(reloadIfVisible, POLL_MS)
    listeners.add(reload)
    document.addEventListener('visibilitychange', reloadIfVisible)
    return () => {
      clearInterval(timer)
      listeners.delete(reload)
      document.removeEventListener('visibilitychange', reloadIfVisible)
    }
  }, [reload])

  return data
}
