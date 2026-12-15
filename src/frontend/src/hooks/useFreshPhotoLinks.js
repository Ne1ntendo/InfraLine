import { useCallback, useEffect, useRef } from 'react'

// Photo links stop working after about 10 minutes, so get new ones before that.
const REFRESH_MS = 8 * 60_000

/**
 * Calls `reload` every 8 minutes. Returns the `onLinkExpired` function for
 * AttachmentList: a photo that fails reloads once; more tries would loop forever.
 */
export function useFreshPhotoLinks(reload) {
  useEffect(() => {
    const timer = setInterval(reload, REFRESH_MS)
    return () => clearInterval(timer)
  }, [reload])

  const retried = useRef(false)
  return useCallback(() => {
    if (retried.current) return
    retried.current = true
    reload()
  }, [reload])
}
