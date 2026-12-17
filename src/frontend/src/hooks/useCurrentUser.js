import { useContext } from 'react'
import { CurrentUserContext } from '../context/currentUserContext'

/** { user, status, loggedOut, login, logout, retry, updateProfile }. `user` is set on every
    guarded page. */
export function useCurrentUser() {
  const context = useContext(CurrentUserContext)
  if (!context) {
    throw new Error('useCurrentUser must be used inside <CurrentUserProvider>')
  }
  return context
}
