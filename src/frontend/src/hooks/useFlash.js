import { useContext } from 'react'
import { FlashContext } from '../context/flashContext'

/**
 * Returns showFlash(text, { afterNavigation }). Shows a short message such as
 * "Your report was sent for review." at the top of the page until it is closed
 * or the user opens another page. Use `afterNavigation: true` right before
 * navigate(), so the message shows on the next page instead of this one.
 */
export function useFlash() {
  const showFlash = useContext(FlashContext)
  if (!showFlash) throw new Error('useFlash must be used inside <FlashProvider>')
  return showFlash
}
