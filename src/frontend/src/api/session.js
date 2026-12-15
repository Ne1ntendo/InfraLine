// The login token, kept in localStorage so a refresh or a new tab stays logged in.
// Only client.js and auth.js should need this file.
const TOKEN_KEY = 'infraline.token'

let memoryToken = null // used when the browser blocks localStorage

export function getToken() {
  try {
    return localStorage.getItem(TOKEN_KEY) ?? memoryToken
  } catch {
    return memoryToken
  }
}

export function setToken(token) {
  memoryToken = token
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token)
    else localStorage.removeItem(TOKEN_KEY)
  } catch {
    // Storage is blocked: the session lasts until the page is closed.
  }
}

// CurrentUserProvider listens here, so an expired token on any request logs out.
const listeners = new Set()

export function onSessionExpired(listener) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

export function expireSession() {
  setToken(null)
  listeners.forEach((listener) => listener())
}
