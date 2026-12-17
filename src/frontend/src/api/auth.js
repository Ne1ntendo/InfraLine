import { request } from './client'
import { getToken, setToken } from './session'

/** Logs in with an email or username and returns the user. */
export async function login(identifier, password) {
  const { token, user } = await request('/auth/login', {
    method: 'POST',
    body: { identifier, password },
  })
  setToken(token)
  return user
}

export async function logout() {
  // Start the request first: it reads the token before we forget it.
  const revoked = request('/auth/logout', { method: 'POST' })
  setToken(null)
  // Logging out works on this computer even when the server cannot be reached.
  await revoked.catch(() => {})
}

/** `values`: fullName and/or email. Returns the updated user. */
export function updateProfile(values) {
  return request('/auth/me', { method: 'PATCH', body: values })
}

/** The user of the saved token, or null when nobody is logged in. */
export async function getSavedUser() {
  return getToken() ? request('/auth/me') : null
}
