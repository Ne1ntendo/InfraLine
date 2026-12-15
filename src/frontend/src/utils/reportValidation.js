// Checks made when a report is submitted (PA3 §6.2.1). The texts are the same
// as the backend's, which checks everything again.

export const TITLE_MAX = 255
export const DESCRIPTION_MAX = 2000
export const MAX_FILES = 10
const MAX_FILE_MB = 10
const FILE_TYPES = ['image/jpeg', 'image/png', 'application/pdf']

/**
 * Length as the backend counts it: without spaces around the text, and with
 * two characters per line break (browsers send "\r\n" in form uploads).
 */
export function countCharacters(text) {
  return [...text.trim().replace(/\r?\n/g, '\r\n')].length
}

/** Error text for one file, or null when it can be uploaded. */
export function checkFile(file) {
  if (file.size === 0) return `${file.name} is empty.`
  if (file.size > MAX_FILE_MB * 1024 * 1024) {
    return `${file.name} is larger than ${MAX_FILE_MB} MB. Please choose a smaller file.`
  }
  if (!FILE_TYPES.includes(file.type)) return `${file.name} is not a JPG, PNG or PDF file.`
  return null
}

/**
 * Returns { field: [messages] }, using the backend's field names. Empty when valid.
 * `keptFileCount` is the number of files the report already has and keeps (S04).
 */
export function validateReport({ title, description, locationId, files }, keptFileCount = 0) {
  const errors = {}

  const titleLength = countCharacters(title)
  if (titleLength === 0) errors.title = ['Please enter a title.']
  else if (titleLength > TITLE_MAX) {
    errors.title = [`The title is too long (max ${TITLE_MAX} characters).`]
  }

  const descriptionLength = countCharacters(description)
  if (descriptionLength === 0) errors.description = ['Please enter a description.']
  else if (descriptionLength > DESCRIPTION_MAX) {
    errors.description = ['The description is too long (max 2,000 characters).']
  }

  const fileErrors = files.map(checkFile).filter(Boolean)
  if (files.length + keptFileCount > MAX_FILES) fileErrors.push(`You can attach at most ${MAX_FILES} files.`)
  if (fileErrors.length > 0) errors.files = [...new Set(fileErrors)]

  if (!locationId) errors.locationId = ['Please select a location.']
  return errors
}
