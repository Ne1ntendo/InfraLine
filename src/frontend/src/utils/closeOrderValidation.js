// Checks made when a work order is closed (PA3 §6.2.6). The texts are the same
// as the backend's, which checks everything again.
// Reuses countCharacters, checkFile and MAX_FILES from reportValidation.js (made for reports).
import { checkFile, countCharacters, MAX_FILES } from './reportValidation'

export const REASON_MAX = 500

/**
 * Returns { reason?: [messages], files?: [messages] }. Empty when valid.
 * Files are always checked; at least one is needed only when `resolved` is true.
 */
export function validateCloseOrder({ reason, resolved, files }) {
  const errors = {}

  const reasonLength = countCharacters(reason)
  if (reasonLength === 0) errors.reason = ['Please enter a reason.']
  else if (reasonLength > REASON_MAX) {
    errors.reason = [`The reason is too long (max ${REASON_MAX} characters).`]
  }

  const fileErrors = files.map(checkFile).filter(Boolean)
  if (files.length > MAX_FILES) fileErrors.push(`You can attach at most ${MAX_FILES} files.`)
  if (fileErrors.length > 0) errors.files = [...new Set(fileErrors)]
  else if (resolved && files.length === 0) {
    errors.files = ['Please attach at least one file as proof of the fix.']
  }

  return errors
}
