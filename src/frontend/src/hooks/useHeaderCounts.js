import { useEffect } from 'react'
import { getHeaderCounts } from '../api/reports'
import { useAsyncData } from './useAsyncData'
import { usePolling } from './usePolling'

const POLL_MS = 30_000

const listeners = new Set()

/** Updates the numbers now, after an action that changes them. */
export function refreshHeaderCounts() {
  listeners.forEach((listener) => listener())
}

/** Header badge numbers, refreshed every 30 s while the tab is visible. */
export function useHeaderCounts() {
  const { data, reload } = useAsyncData(getHeaderCounts)
  usePolling(reload, POLL_MS)

  useEffect(() => {
    listeners.add(reload)
    return () => listeners.delete(reload)
  }, [reload])

  return data
}
