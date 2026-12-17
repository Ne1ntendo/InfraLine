// API Client component (PA3 §3.4): the single place that talks to the Django
// backend. Conventions: src/BACKEND_NOTE.md §4.
import { expireSession, getToken } from './session'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000/api'

export class ApiError extends Error {
  /**
   * @param {string} message  text from the backend, safe to show to the user
   * @param {object} info
   * @param {number} info.status  HTTP status, 0 when the server was not reached
   * @param {string} info.code    e.g. 'validation_error', 'report_not_pending'
   * @param {Record<string, string[]>} info.fields  messages per form field
   */
  constructor(message, { status = 0, code = 'error', fields = {} } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.fields = fields
  }
}

// Form-wide errors arrive as `nonFieldErrors`. Backends from before 17/12/2026 send
// `non_field_errors` on login. Pages only need to know the first spelling.
function normalizeFields({ non_field_errors: formErrors, ...fields } = {}) {
  return formErrors ? { ...fields, nonFieldErrors: formErrors } : fields
}

/** '?a=1&b=2', skipping empty values. */
export function toQuery(params) {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== '') query.set(key, value)
  }
  const text = query.toString()
  return text ? `?${text}` : ''
}

/** `body` is a plain object (sent as JSON) or a FormData (sent as multipart). */
export async function request(path, { method = 'GET', body, signal } = {}) {
  const token = getToken()
  const isForm = body instanceof FormData
  const headers = { Accept: 'application/json' }
  if (token) headers.Authorization = `Token ${token}`
  // For FormData the browser must set Content-Type itself.
  if (body !== undefined && !isForm) headers['Content-Type'] = 'application/json'

  let response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers,
      body: isForm || body === undefined ? body : JSON.stringify(body),
      signal,
    })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new ApiError('The server could not be reached. Please try again.', { code: 'network' })
  }

  if (response.status === 204) return null
  const data = await response.json().catch(() => null)
  if (response.ok) return data

  // Ignore late answers for a token that has already been replaced.
  if (response.status === 401 && token && token === getToken()) expireSession()
  const error = data?.error
  throw new ApiError(error?.message ?? 'Something went wrong. Please try again.', {
    status: response.status,
    code: error?.code,
    fields: normalizeFields(error?.fields),
  })
}

/** Every item of a paginated list, for the few places that need them all. */
export async function requestAllItems(path, params) {
  const load = (page) => request(`${path}${toQuery({ ...params, page, pageSize: 100 })}`)
  const first = await load(1)
  const others = await Promise.all(
    Array.from({ length: first.pageCount - 1 }, (_, index) => load(index + 2)),
  )
  return [first, ...others].flatMap((result) => result.items)
}
