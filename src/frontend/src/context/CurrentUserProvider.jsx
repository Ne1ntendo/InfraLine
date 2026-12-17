import { useCallback, useEffect, useMemo, useState } from 'react'
import * as authApi from '../api/auth'
import { onSessionExpired } from '../api/session'
import { CurrentUserContext } from './currentUserContext'

// Holds the logged-in user. After a refresh the saved token is checked first:
//   status 'loading' -> 'ready' (user may be null) or 'error' (server not reached)
export function CurrentUserProvider({ children }) {
  const [session, setSession] = useState({ status: 'loading', user: null })
  // True after "Log out", so the next person does not land on the last page.
  const [loggedOut, setLoggedOut] = useState(false)

  const restore = useCallback(
    () =>
      authApi.getSavedUser().then(
        (user) => setSession({ status: 'ready', user }),
        (error) => setSession({ status: error.status === 401 ? 'ready' : 'error', user: null }),
      ),
    [],
  )

  useEffect(() => {
    restore()
    return onSessionExpired(() => setSession({ status: 'ready', user: null }))
  }, [restore])

  const retry = useCallback(() => {
    setSession({ status: 'loading', user: null })
    restore()
  }, [restore])

  const login = useCallback(async (identifier, password, role) => {
    const user = await authApi.login(identifier, password, role)
    setLoggedOut(false)
    setSession({ status: 'ready', user })
  }, [])

  const logout = useCallback(() => {
    authApi.logout()
    setLoggedOut(true)
    setSession({ status: 'ready', user: null })
  }, [])

  const updateProfile = useCallback(async (values) => {
    const user = await authApi.updateProfile(values)
    // Ignore the answer if somebody logged out, or in as somebody else, meanwhile.
    setSession((current) => (current.user?.id === user.id ? { ...current, user } : current))
    return user
  }, [])

  const value = useMemo(
    () => ({ ...session, loggedOut, login, logout, retry, updateProfile }),
    [session, loggedOut, login, logout, retry, updateProfile],
  )

  return <CurrentUserContext.Provider value={value}>{children}</CurrentUserContext.Provider>
}
