import { ApiError, request } from './client'
import { getToken, setToken } from './session'

/**
 * Logs in with an email or username and returns the user. An account with another
 * `role` is refused. Its token is not revoked: the API has one token per account, so
 * that would log the person out on their other devices.
 */
export async function login(identifier, password, role) {
  const { token, user } = await request('/auth/login', {
    method: 'POST',
    body: { identifier, password },
  })
  if (user.role !== role) {
    // The backend's text for a wrong password, so it does not tell that the password
    // was right or which role the account has.
    throw new ApiError('Incorrect email/username or password.', { code: 'wrong_role' })
  }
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
